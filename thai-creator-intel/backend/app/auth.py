"""Authentication and role-based permissions.

AUTH_MODE=dev       Local development only: you are a Super Admin automatically.
AUTH_MODE=supabase  The dashboard sends the Supabase Auth access token
                    ("Authorization: Bearer <token>"). We verify its signature —
                    with Supabase's public keys (JWKS) or the legacy shared secret —
                    and look up the user's role in the app_users table.

We never handle or store anyone's Instagram/social-media passwords.
"""
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import AppUser, UserInvitation, utcnow

# What each role may do. Super Admin can do everything ("*").
PERMISSIONS: dict[str, set[str]] = {
    "super_admin": {"*"},
    "researcher": {"read", "write_research", "verify", "ai"},
    "marketing_manager": {"read", "write_campaigns", "reports", "crm", "ai"},
    "viewer": {"read"},
    "creator": {"self"},  # can only see/claim their own profile (Phase 7)
}


@dataclass
class CurrentUser:
    id: str
    email: str
    role: str

    def can(self, permission: str) -> bool:
        allowed = PERMISSIONS.get(self.role, set())
        return "*" in allowed or permission in allowed


DEV_USER = CurrentUser(id="dev-super-admin", email="dev@localhost", role="super_admin")


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{url.rstrip('/')}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=3600)


def decode_supabase_token(token: str) -> dict:
    s = get_settings()
    try:
        alg = jwt.get_unverified_header(token).get("alg", "")
        if alg == "HS256":
            if not s.supabase_jwt_secret:
                raise jwt.InvalidTokenError("HS256 token but no SUPABASE_JWT_SECRET configured")
            key = s.supabase_jwt_secret
        elif alg in ("RS256", "ES256"):
            if not s.supabase_url:
                raise jwt.InvalidTokenError("Asymmetric token but no SUPABASE_URL configured")
            key = _jwks_client(s.supabase_url).get_signing_key_from_jwt(token).key
        else:
            raise jwt.InvalidTokenError(f"Unsupported algorithm {alg!r}")
        return jwt.decode(token, key, algorithms=[alg], audience="authenticated")
    except (jwt.PyJWTError, jwt.PyJWKClientError) as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from e


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> CurrentUser:
    settings = get_settings()
    if settings.auth_mode == "dev":
        if settings.is_production:  # belt and braces — startup also refuses this
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Dev auth is disabled in production")
        return DEV_USER

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    claims = decode_supabase_token(authorization.split(" ", 1)[1])
    sub, email = claims.get("sub"), (claims.get("email") or "").lower()

    user = db.get(AppUser, sub)
    if user is None and email and settings.bootstrap_admin_email and email == settings.bootstrap_admin_email.lower():
        # First-ever sign-in of the owner: become Super Admin, but only if no Super Admin exists yet.
        if not db.scalar(select(AppUser).where(AppUser.role == "super_admin")):
            user = AppUser(id=sub, email=email, role="super_admin")
            db.add(user)
            db.commit()
    if user is None and email:
        inv = db.scalar(select(UserInvitation).where(UserInvitation.email == email, UserInvitation.accepted_at.is_(None)))
        if inv:  # invited teammate signing in for the first time
            user = AppUser(id=sub, email=email, role=inv.role)
            inv.accepted_at = utcnow()
            db.add(user)
            db.commit()
    if user is None and email and claims.get("role") == "authenticated":
        # Anyone else who signs up becomes a "creator" account: it can ONLY use the creator portal
        # (claim and manage their own profile). An admin can change the role in Settings → Team.
        user = AppUser(id=sub, email=email, role="creator")
        db.add(user)
        db.commit()
    if not user or not user.is_active:
        # Signed in with Supabase, but an admin has not granted platform access yet.
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your account has not been given access yet. Ask an administrator.")
    return CurrentUser(id=user.id, email=user.email, role=user.role)


def require(permission: str):
    """Use as: Depends(require('write_research'))"""
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.can(permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Your role ({user.role}) cannot do this")
        return user
    return checker
