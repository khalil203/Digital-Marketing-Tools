"""Authentication and role-based permissions.

AUTH_MODE=dev       Local development only: you are a Super Admin automatically.
AUTH_MODE=supabase  The browser sends the Supabase Auth access token
                    ("Authorization: Bearer <token>"); we verify its signature
                    and look up the user's role in the app_users table.

We never handle or store anyone's Instagram/social-media passwords.
"""
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import AppUser

# What each role may do. Super Admin can do everything.
PERMISSIONS: dict[str, set[str]] = {
    "super_admin": {"*"},
    "researcher": {"read", "write_research", "verify"},
    "marketing_manager": {"read", "write_campaigns", "reports"},
    "viewer": {"read"},
    "creator": set(),  # future: own profile only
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
    token = authorization.split(" ", 1)[1]
    try:
        claims = jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

    user = db.get(AppUser, claims.get("sub"))
    if not user or not user.is_active:
        # Signed in with Supabase, but an admin has not granted platform access yet.
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your account has not been given access yet")
    return CurrentUser(id=user.id, email=user.email, role=user.role)


def require(permission: str):
    """Use as: Depends(require('write_research'))"""
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.can(permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Your role ({user.role}) cannot do this")
        return user
    return checker
