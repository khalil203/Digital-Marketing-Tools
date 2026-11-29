"""Creator Database & Creator Discovery endpoints."""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..auth import CurrentUser, require
from ..database import get_db
from ..models import Category, Creator, CreatorContact, CreatorMetric, SocialAccount, utcnow
from ..reference.thailand import find_province
from ..schemas import (
    ContactIn, ContactOut, CreatorDetail, CreatorIn, CreatorUpdate, MetricIn, MetricOut,
    SocialAccountIn, SocialAccountOut,
)
from ..services import build_creator_query, creator_detail, creator_summary, get_or_404
from ..tiers import get_tiers

router = APIRouter(prefix="/api/creators", tags=["creators"])

MAX_EXPORT_ROWS = 10_000


def _filters(
    q: str | None = None, platform: str | None = None, category_id: int | None = None,
    region: str | None = None, province: str | None = None, city: str | None = None,
    language: str | None = None, tier: str | None = None,
    min_followers: int | None = Query(None, ge=0), max_followers: int | None = Query(None, ge=0),
    min_engagement: float | None = Query(None, ge=0), has_business_contact: bool | None = None,
    brand_id: int | None = None, relationship_type: str | None = None, data_label: str | None = None,
    sort: str = "-followers", nationality: str | None = None, foreign_only: bool | None = None,
) -> dict:
    return dict(locals())


def _normalise_location(data: dict) -> None:
    """Store the official English province name and fill in its region."""
    if data.get("province"):
        p = find_province(data["province"])
        if not p:
            raise HTTPException(422, f"Unknown Thai province '{data['province']}'. See /api/reference/provinces.")
        if data.get("region") and data["region"] != p["region"]:
            raise HTTPException(422, f"{p['en']} is in the {p['region']} region, not {data['region']}.")
        data["province"], data["region"] = p["en"], p["region"]


def _check_category(db: Session, category_id: int | None) -> None:
    if category_id is None:
        return
    cat = db.get(Category, category_id)
    if not cat or cat.kind != "creator":
        raise HTTPException(422, "category_id must be an existing creator category")


@router.get("")
def search_creators(
    filters: dict = Depends(_filters), page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db), _: CurrentUser = Depends(require("read")),
):
    tiers = get_tiers(db)
    stmt = build_creator_query(tiers, **filters)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [creator_summary(c, tiers) for c in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/export.csv")
def export_creators_csv(
    filters: dict = Depends(_filters), db: Session = Depends(get_db), _: CurrentUser = Depends(require("read")),
):
    tiers = get_tiers(db)
    rows = db.scalars(build_creator_query(tiers, **filters).limit(MAX_EXPORT_ROWS)).all()
    buf = io.StringIO()
    buf.write("﻿")  # BOM so Excel shows Thai characters correctly
    w = csv.writer(buf)
    w.writerow(["id", "data_label", "name", "username", "platforms", "category", "region", "province", "city",
                "language", "followers", "tier", "engagement_rate_pct", "brand_relationships",
                "has_public_business_contact", "last_verified_at"])
    for c in rows:
        s = creator_summary(c, tiers)
        w.writerow([s["id"], s["data_label"], s["name"], s["username"], "|".join(s["platforms"]), s["category"],
                    s["region"], s["province"], s["city"], s["language"], s["followers"], s["tier"],
                    s["engagement_rate"], s["relationship_counts"].total, s["has_business_contact"],
                    s["last_verified_at"].isoformat() if s["last_verified_at"] else ""])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": "attachment; filename=creators.csv"})


@router.get("/{creator_id}", response_model=CreatorDetail)
def get_creator(creator_id: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    return creator_detail(get_or_404(db, Creator, creator_id), get_tiers(db))


@router.post("", response_model=CreatorDetail, status_code=201)
def create_creator(payload: CreatorIn, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(require("write_research"))):
    data = payload.model_dump(exclude={"social_accounts"})
    _normalise_location(data)
    _check_category(db, data.get("category_id"))
    creator = Creator(**data)
    for acc in payload.social_accounts:
        creator.social_accounts.append(SocialAccount(**acc.model_dump(mode="json")))
    db.add(creator)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "One of these social accounts (platform + username) already exists")
    audit.log(db, user, "create", "creator", creator.id, {"name": creator.name})
    db.commit()
    db.refresh(creator)
    return creator_detail(creator, get_tiers(db))


@router.patch("/{creator_id}", response_model=CreatorDetail)
def update_creator(creator_id: int, payload: CreatorUpdate, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(require("write_research"))):
    creator = get_or_404(db, Creator, creator_id)
    changes = payload.model_dump(exclude_unset=True)
    if "province" in changes:
        changes.setdefault("region", None)
        _normalise_location(changes)
    _check_category(db, changes.get("category_id"))
    for k, v in changes.items():
        setattr(creator, k, v)
    audit.log(db, user, "update", "creator", creator.id, {"fields": sorted(changes)})
    db.commit()
    db.refresh(creator)
    return creator_detail(creator, get_tiers(db))


@router.delete("/{creator_id}", status_code=204)
def delete_creator(creator_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("delete"))):
    """Permanent deletion (PDPA erasure request). Removes accounts, metrics, contacts and relationships."""
    creator = get_or_404(db, Creator, creator_id)
    audit.log(db, user, "delete", "creator", creator.id, {"reason": "erasure_or_admin_delete"})
    db.delete(creator)
    db.commit()


@router.post("/{creator_id}/social-accounts", response_model=SocialAccountOut, status_code=201)
def add_social_account(creator_id: int, payload: SocialAccountIn, db: Session = Depends(get_db),
                       user: CurrentUser = Depends(require("write_research"))):
    get_or_404(db, Creator, creator_id)
    acc = SocialAccount(creator_id=creator_id, **payload.model_dump(mode="json"))
    db.add(acc)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{payload.platform} account @{payload.username} already exists")
    audit.log(db, user, "create", "social_account", acc.id, {"creator_id": creator_id})
    db.commit()
    return acc


@router.post("/{creator_id}/metrics", response_model=MetricOut, status_code=201)
def add_metric(creator_id: int, payload: MetricIn, db: Session = Depends(get_db),
               user: CurrentUser = Depends(require("write_research"))):
    get_or_404(db, Creator, creator_id)
    data = payload.model_dump()
    if data.get("estimated_reach") is not None and data["data_label"] == "verified":
        raise HTTPException(422, "Estimated reach is an estimate — use data_label 'estimated', not 'verified'.")
    m = CreatorMetric(creator_id=creator_id, **data)
    db.add(m)
    db.flush()
    audit.log(db, user, "create", "creator_metric", m.id, {"creator_id": creator_id})
    db.commit()
    return m


@router.post("/{creator_id}/contacts", response_model=ContactOut, status_code=201)
def add_contact(creator_id: int, payload: ContactIn, db: Session = Depends(get_db),
                user: CurrentUser = Depends(require("write_research"))):
    get_or_404(db, Creator, creator_id)
    data = payload.model_dump(mode="json", exclude={"department"})
    if data["verification_status"] == "verified":
        data["last_verified_at"] = utcnow()
    contact = CreatorContact(creator_id=creator_id, **data)
    db.add(contact)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This contact is already recorded")
    audit.log(db, user, "create", "creator_contact", contact.id, {"creator_id": creator_id})
    db.commit()
    return contact
