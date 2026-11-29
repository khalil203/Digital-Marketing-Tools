"""Dashboard statistics, reference lists, categories and settings."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from .. import constants as C
from ..auth import CurrentUser, get_current_user, require
from ..database import get_db
from ..models import AuditLog, Brand, BrandRelationship, Category, Creator, SocialAccount, utcnow
from ..reference.thailand import PROVINCES
from ..schemas import CategoryIn, CategoryOut, TierDef
from ..tiers import get_tiers, set_tiers, tier_for

router = APIRouter(prefix="/api", tags=["dashboard & settings"])


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "role": user.role}


@router.get("/dashboard/stats")
def dashboard_stats(db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    tiers = get_tiers(db)
    active = Creator.is_active.is_(True)

    per_creator = db.execute(
        select(Creator.id, func.coalesce(func.max(SocialAccount.follower_count), 0))
        .outerjoin(SocialAccount, SocialAccount.creator_id == Creator.id).where(active).group_by(Creator.id)
    ).all()
    tier_counts = {t["tier"]: 0 for t in tiers}
    for _, followers in per_creator:
        t = tier_for(followers, tiers)
        if t:
            tier_counts[t] += 1

    platform_counts = dict(db.execute(
        select(SocialAccount.platform, func.count(func.distinct(SocialAccount.creator_id)))
        .join(Creator).where(active).group_by(SocialAccount.platform)).all())

    def rel_count(rtype: str, statuses: list[str]) -> int:
        return db.scalar(select(func.count()).where(BrandRelationship.relationship_type == rtype,
                                                    BrandRelationship.verification_status.in_(statuses))) or 0

    by_region = dict(db.execute(select(Creator.region, func.count()).where(active, Creator.region.is_not(None))
                                .group_by(Creator.region)).all())
    by_category = dict(db.execute(select(Category.name, func.count()).join(Creator, Creator.category_id == Category.id)
                                  .where(active).group_by(Category.name)).all())
    by_label = dict(db.execute(select(Creator.data_label, func.count()).where(active)
                               .group_by(Creator.data_label)).all())

    return {
        "total_creators": len(per_creator),
        "creators_by_platform": {p: platform_counts.get(p, 0) for p in C.PLATFORMS if p != "other"},
        "creators_by_tier": tier_counts,
        "tiers": tiers,
        "total_brands": db.scalar(select(func.count(Brand.id))) or 0,
        "confirmed_collaborations": rel_count("collaborated", ["confirmed"]),
        "verified_follows": rel_count("follows", ["confirmed", "high_confidence"]),
        "wishlist_relationships": rel_count("wishlist", ["confirmed", "high_confidence", "needs_review", "unverified"]),
        "new_creators_30d": db.scalar(select(func.count()).where(
            active, Creator.created_at >= utcnow() - timedelta(days=30))) or 0,
        "pending_verification": db.scalar(select(func.count()).where(
            BrandRelationship.verification_status.in_(["needs_review", "unverified"]))) or 0,
        "creators_by_region": by_region,
        "creators_by_category": by_category,
        "creators_by_data_label": by_label,
    }


@router.get("/reference/provinces")
def provinces():
    return {"regions": C.REGIONS, "provinces": PROVINCES}


@router.get("/reference/vocabularies")
def vocabularies():
    """All allowed values, so the dashboard's dropdowns always match the database."""
    return {
        "platforms": C.PLATFORMS, "data_labels": C.DATA_LABELS, "relationship_types": C.RELATIONSHIP_TYPES,
        "verification_statuses": C.VERIFICATION_STATUSES, "collaboration_kinds": C.COLLABORATION_KINDS,
        "evidence_types": C.EVIDENCE_TYPES, "contact_types": C.CONTACT_TYPES,
        "permission_statuses": C.PERMISSION_STATUSES,
        "allowed_evidence_for_relationship": {k: sorted(v) for k, v in C.ALLOWED_EVIDENCE_FOR_RELATIONSHIP.items()},
    }


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(kind: str | None = None, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    stmt = select(Category).order_by(Category.name)
    if kind:
        stmt = stmt.where(Category.kind == kind)
    return db.scalars(stmt).all()


@router.post("/categories", response_model=CategoryOut, status_code=201)
def add_category(payload: CategoryIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    cat = Category(name=payload.name.strip(), kind=payload.kind)
    db.add(cat)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This category already exists")
    audit.log(db, user, "create", "category", cat.id, {"name": cat.name, "kind": cat.kind})
    db.commit()
    return cat


@router.get("/settings/tiers")
def read_tiers(db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    return {"tiers": get_tiers(db)}


@router.put("/settings/tiers")
def update_tiers(tiers: list[TierDef], db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    data = [t.model_dump() for t in tiers]
    try:
        saved = set_tiers(db, data)
    except ValueError as e:
        raise HTTPException(422, str(e))
    audit.log(db, user, "update", "settings", "tier_thresholds", {"tiers": data})
    db.commit()
    return {"tiers": saved}


@router.get("/audit-logs")
def audit_logs(limit: int = 100, db: Session = Depends(get_db), _: CurrentUser = Depends(require("admin"))):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(min(limit, 500))).all()
    return [{"id": r.id, "user_id": r.user_id, "action": r.action, "entity_type": r.entity_type,
             "entity_id": r.entity_id, "details": r.details, "timestamp": r.timestamp} for r in rows]
