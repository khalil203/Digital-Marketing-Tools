"""Data Providers page: status, evaluation checklists, and provider search (mock until approved)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..auth import CurrentUser, require
from ..database import get_db
from ..models import Category, Creator, CreatorMetric, ProviderSource, SocialAccount, utcnow
from ..providers.base import ProviderNotConfigured, SearchQuery
from ..providers.registry import PROVIDERS, get_provider
from ..reference.thailand import find_province

router = APIRouter(prefix="/api/providers", tags=["data providers"])


@router.get("")
def list_providers(db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    saved = {p.provider_name: p for p in db.scalars(select(ProviderSource)).all()}
    out = []
    for p in PROVIDERS.values():
        row = saved.get(p.name)
        out.append({
            "name": p.name, "display_name": p.display_name, "website": p.website,
            "requires_paid_plan": p.requires_paid_plan, "enabled": p.is_configured(),
            "credentials_present": getattr(p, "credentials_present", lambda: p.is_configured())(),
            "permission_status": row.permission_status if row else ("approved" if p.name == "mock" else "not_evaluated"),
            "configuration_status": row.configuration_status if row else ("mock" if p.name == "mock" else "not_configured"),
            "evaluation": (row.evaluation if row and row.evaluation else p.evaluation()),
            "last_sync": row.last_sync if row else None,
        })
    return out


def _provider_or_error(name: str):
    p = get_provider(name)
    if not p:
        raise HTTPException(404, f"Unknown provider '{name}'")
    return p


@router.get("/{name}/search")
def provider_search(
    name: str, keyword: str | None = None, platform: str = "instagram", location: str | None = None,
    min_followers: int | None = Query(None, ge=0), max_followers: int | None = Query(None, ge=0),
    limit: int = Query(25, ge=1, le=100), _: CurrentUser = Depends(require("read")),
):
    """Preview results from a provider. Nothing is saved until you import a result."""
    p = _provider_or_error(name)
    try:
        results = p.search_creators(SearchQuery(keyword=keyword, platform=platform, location=location,
                                                min_followers=min_followers, max_followers=max_followers,
                                                limit=limit))
    except ProviderNotConfigured as e:
        raise HTTPException(409, str(e))
    return {"provider": name, "items": [r.__dict__ for r in results]}


@router.post("/{name}/import", status_code=201)
def provider_import(name: str, platform: str, username: str, db: Session = Depends(get_db),
                    user: CurrentUser = Depends(require("write_research"))):
    """Save one provider result into the Creator Database, keeping its data label and source."""
    p = _provider_or_error(name)
    try:
        r = p.get_profile(platform, username)
    except ProviderNotConfigured as e:
        raise HTTPException(409, str(e))
    if not r:
        raise HTTPException(404, "Provider returned no profile for this account")
    if db.scalar(select(SocialAccount).where(SocialAccount.platform == platform, SocialAccount.username == username)):
        raise HTTPException(409, f"@{username} on {platform} is already in the database")

    prov = find_province(r.location)
    cat = db.scalar(select(Category).where(Category.name == r.category, Category.kind == "creator")) if r.category else None
    now = utcnow()
    c = Creator(name=r.display_name or r.username, display_name=r.display_name, username=r.username,
                biography=r.biography, language=r.language, data_label=r.data_label,
                province=prov["en"] if prov else None, region=prov["region"] if prov else None,
                category_id=cat.id if cat else None)
    acc = SocialAccount(platform=r.platform, username=r.username, profile_url=r.profile_url,
                        profile_picture_url=r.profile_picture_url, follower_count=r.follower_count,
                        following_count=r.following_count, is_primary=True, last_synced_at=now,
                        provider_source=name, data_label=r.data_label)
    c.social_accounts.append(acc)
    db.add(c)
    db.flush()
    if r.engagement_rate is not None:
        db.add(CreatorMetric(creator_id=c.id, social_account_id=acc.id, followers=r.follower_count,
                             engagement_rate=r.engagement_rate, data_source=name, data_label=r.data_label))
    audit.log(db, user, "import", "creator", c.id, {"provider": name, "platform": platform, "username": username})
    db.commit()
    return {"creator_id": c.id}
