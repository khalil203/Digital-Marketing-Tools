"""Data Providers: status, evaluation checklists, approval, provider search and import.

A provider can be USED only when BOTH are true:
  1. its credentials are present (environment variables), and
  2. a Super Admin has approved it after reviewing its evaluation checklist.
The mock provider is always available in development.
"""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..auth import CurrentUser, require
from ..config import get_settings
from ..database import get_db
from ..models import Category, Creator, CreatorMetric, ProviderSource, SocialAccount, utcnow
from ..providers.base import ProviderNotConfigured, SearchQuery
from ..providers.registry import PROVIDERS, get_provider
from ..reference.thailand import find_province

router = APIRouter(prefix="/api/providers", tags=["data providers"])


def _row(db: Session, name: str) -> ProviderSource | None:
    return db.scalar(select(ProviderSource).where(ProviderSource.provider_name == name))


def provider_usable(db: Session, name: str) -> tuple[bool, str]:
    p = get_provider(name)
    if not p:
        return False, f"Unknown provider '{name}'"
    if name == "mock":
        return (not get_settings().is_production), "Mock provider is disabled in production"
    if not p.is_configured():
        return False, f"{p.display_name}: credentials are not set (see README → Phase 3)."
    row = _row(db, name)
    if not row or row.permission_status != "approved":
        return False, f"{p.display_name} has not been approved yet (Data Providers → Approve)."
    return True, ""


@router.get("")
def list_providers(db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    out = []
    for p in PROVIDERS.values():
        row = _row(db, p.name)
        usable, reason = provider_usable(db, p.name)
        evaluation = p.evaluation()
        if row and row.evaluation:  # admin-recorded answers (with sources) override defaults
            evaluation |= row.evaluation
        out.append({
            "name": p.name, "display_name": p.display_name, "website": p.website,
            "requires_paid_plan": p.requires_paid_plan, "enabled": usable, "disabled_reason": reason or None,
            "credentials_present": getattr(p, "credentials_present", p.is_configured)(),
            "permission_status": row.permission_status if row else ("approved" if p.name == "mock" else "not_evaluated"),
            "configuration_status": "configured" if p.is_configured() else "not_configured",
            "evaluation": evaluation, "last_sync": row.last_sync if row else None,
        })
    return out


class Approval(BaseModel):
    permission_status: Literal["not_evaluated", "evaluating", "approved", "rejected"]
    evaluation: dict[str, dict] | None = None  # {"pricing": {"status":"verified","answer":"...","source":"https://..."}}


@router.put("/{name}/approval")
def set_approval(name: str, body: Approval, db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    p = get_provider(name)
    if not p or name == "mock":
        raise HTTPException(404, "Unknown provider")
    if body.evaluation:
        for k, v in body.evaluation.items():
            if v.get("status") == "verified" and not v.get("source"):
                raise HTTPException(422, f"'{k}' is marked verified but has no source. Every fact needs a source.")
    row = _row(db, name) or ProviderSource(provider_name=name)
    merged = (row.evaluation or {}) | (body.evaluation or {})
    if body.permission_status == "approved" and p.requires_paid_plan:
        # Rule: never pay for a provider based only on marketing claims.
        unverified = [k for k in ("pricing", "commercial_usage_rights", "contractual_restrictions",
                                  "following_lists_available", "thailand_coverage")
                      if merged.get(k, {}).get("status") != "verified"]
        if unverified:
            raise HTTPException(422, f"Paid provider: verify {', '.join(unverified)} (with sources) before approving.")
    row.permission_status = body.permission_status
    row.configuration_status = "configured" if p.is_configured() else "not_configured"
    if body.evaluation:
        row.evaluation = (row.evaluation or {}) | body.evaluation
    db.add(row)
    audit.log(db, user, "provider_approval", "provider", name, {"status": body.permission_status})
    db.commit()
    return {"name": name, "permission_status": row.permission_status}


def _usable_or_409(db: Session, name: str):
    p = get_provider(name)
    if not p:
        raise HTTPException(404, f"Unknown provider '{name}'")
    ok, reason = provider_usable(db, name)
    if not ok:
        raise HTTPException(409, reason)
    return p


@router.get("/{name}/search")
def provider_search(
    name: str, keyword: str | None = None, platform: str = "instagram", location: str | None = None,
    category: str | None = None, min_followers: int | None = Query(None, ge=0),
    max_followers: int | None = Query(None, ge=0), limit: int = Query(25, ge=1, le=50),
    db: Session = Depends(get_db), _: CurrentUser = Depends(require("read")),
):
    """Preview results from a provider. Nothing is saved until you import a result."""
    p = _usable_or_409(db, name)
    try:
        results = p.search_creators(SearchQuery(keyword=keyword, platform=platform, location=location, category=category,
                                                min_followers=min_followers, max_followers=max_followers, limit=limit))
    except ProviderNotConfigured as e:
        raise HTTPException(409, str(e))
    existing = {(a.platform, a.username) for a in db.scalars(select(SocialAccount).where(
        SocialAccount.username.in_([r.username for r in results]))).all()} if results else set()
    return {"provider": name, "items": [r.__dict__ | {"already_in_database": (r.platform, r.username) in existing}
                                        for r in results]}


def upsert_from_provider(db: Session, name: str, r, creator_id: int | None = None) -> Creator:
    """Create (or attach to an existing creator) a social account from a provider result."""
    now = utcnow()
    if creator_id:
        c = db.get(Creator, creator_id)
        if not c:
            raise HTTPException(404, "Creator not found")
    else:
        prov = find_province(r.location)
        cat = db.scalar(select(Category).where(Category.name == r.category, Category.kind == "creator")) if r.category else None
        c = Creator(name=r.display_name or r.username, display_name=r.display_name, username=r.username,
                    biography=r.biography, language=r.language, data_label="mock" if r.data_label == "mock" else "unverified",
                    province=prov["en"] if prov else None, region=prov["region"] if prov else None,
                    category_id=cat.id if cat else None)
        db.add(c)
    acc = SocialAccount(platform=r.platform, username=r.username, profile_url=r.profile_url,
                        profile_picture_url=r.profile_picture_url, follower_count=r.follower_count,
                        following_count=r.following_count, is_primary=not c.social_accounts, last_synced_at=now,
                        provider_source=name, data_label=r.data_label)
    c.social_accounts.append(acc)
    db.flush()
    if r.engagement_rate is not None or r.follower_count is not None:
        db.add(CreatorMetric(creator_id=c.id, social_account_id=acc.id, followers=r.follower_count,
                             engagement_rate=r.engagement_rate, average_views=None, data_source=name,
                             data_label=r.data_label))
    row = _row(db, name)
    if row:
        row.last_sync = now
    return c


@router.post("/{name}/import", status_code=201)
def provider_import(name: str, platform: str, username: str, creator_id: int | None = None,
                    db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_research"))):
    """Save one provider result into the Creator Database, keeping its data label and source.
    Pass creator_id to attach the account to an existing creator (e.g. their YouTube channel)."""
    p = _usable_or_409(db, name)
    if db.scalar(select(SocialAccount).where(SocialAccount.platform == platform, SocialAccount.username == username)):
        raise HTTPException(409, f"@{username} on {platform} is already in the database")
    try:
        r = p.get_profile(platform, username)
    except ProviderNotConfigured as e:
        raise HTTPException(409, str(e))
    if not r:
        raise HTTPException(404, "Provider returned no profile for this account (for Instagram: it must be a professional account)")
    if db.scalar(select(SocialAccount).where(SocialAccount.platform == r.platform, SocialAccount.username == r.username)):
        raise HTTPException(409, f"@{r.username} on {r.platform} is already in the database")
    c = upsert_from_provider(db, name, r, creator_id)
    audit.log(db, user, "import", "creator", c.id, {"provider": name, "platform": platform, "username": username})
    db.commit()
    return {"creator_id": c.id}
