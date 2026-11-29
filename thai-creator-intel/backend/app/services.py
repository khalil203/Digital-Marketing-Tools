"""Business rules shared by the API routes."""
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from . import constants as C
from .models import (
    Brand, BrandRelationship, Creator, CreatorContact, CreatorMetric, SocialAccount,
)
from .reference.thailand import find_province
from .schemas import RelationshipCounts, RelationshipIn
from .tiers import range_for, tier_for

# ---------------------------------------------------------------- relationship evidence rules

# Specific evidence implies a specific kind of collaboration, so a gifted product can
# never be recorded as a paid partnership (and so on).
EVIDENCE_TO_COLLAB_KINDS = {
    "gifted_product": {"gifted_product"},
    "affiliate_content": {"affiliate"},
    "event_participation": {"event_attendance"},
    "ambassador_announcement": {"brand_ambassador"},
    "paid_partnership_label": {"paid_partnership", "sponsored_content", "campaign", "brand_ambassador"},
}


def validate_relationship(payload: RelationshipIn) -> None:
    """Raise HTTP 422 if the evidence does not support the claimed relationship."""
    rtype, etype = payload.relationship_type, payload.evidence.evidence_type
    errors: list[str] = []

    if etype not in C.ALLOWED_EVIDENCE_FOR_RELATIONSHIP[rtype]:
        allowed = ", ".join(sorted(C.ALLOWED_EVIDENCE_FOR_RELATIONSHIP[rtype]))
        errors.append(f"Evidence type '{etype}' cannot support a '{rtype}' relationship. Allowed: {allowed}.")

    if rtype == "collaborated":
        if not payload.collaboration_kind:
            errors.append("A collaboration must say what kind it was (paid_partnership, gifted_product, affiliate...).")
        elif etype in EVIDENCE_TO_COLLAB_KINDS and payload.collaboration_kind not in EVIDENCE_TO_COLLAB_KINDS[etype]:
            errors.append(f"Evidence '{etype}' only supports collaboration kind(s): "
                          f"{', '.join(sorted(EVIDENCE_TO_COLLAB_KINDS[etype]))}.")
    elif payload.collaboration_kind:
        errors.append("collaboration_kind is only used for 'collaborated' relationships.")

    if rtype == "follows" and payload.evidence.permission_status not in {"consented", "licensed_provider"}:
        errors.append("A follow can only be recorded from creator-consented data or a licensed provider "
                      "that explicitly returns follow data. A following COUNT is not a following list.")

    if payload.verification_status == "confirmed" and payload.confidence < 0.8:
        errors.append("'confirmed' requires confidence of at least 0.8.")

    if errors:
        raise HTTPException(status_code=422, detail=errors)


# ---------------------------------------------------------------- creator search

def followers_expr():
    return (select(func.coalesce(func.max(SocialAccount.follower_count), 0))
            .where(SocialAccount.creator_id == Creator.id).correlate(Creator).scalar_subquery())


def latest_er_expr():
    """Engagement of the creator's PRIMARY account (latest snapshot); other accounts as fallback."""
    return (select(CreatorMetric.engagement_rate)
            .outerjoin(SocialAccount, SocialAccount.id == CreatorMetric.social_account_id)
            .where(CreatorMetric.creator_id == Creator.id, CreatorMetric.engagement_rate.is_not(None))
            .order_by(func.coalesce(SocialAccount.is_primary, False).desc(), CreatorMetric.recorded_at.desc(),
                      CreatorMetric.id.desc())
            .limit(1).correlate(Creator).scalar_subquery())


THAI_NATIONALITY = ("thai", "thailand")


def build_creator_query(
    tiers: list[dict], *, q: str | None = None, platform: str | None = None, category_id: int | None = None,
    region: str | None = None, province: str | None = None, city: str | None = None,
    language: str | None = None, tier: str | None = None, min_followers: int | None = None,
    max_followers: int | None = None, min_engagement: float | None = None,
    has_business_contact: bool | None = None, brand_id: int | None = None,
    relationship_type: str | None = None, data_label: str | None = None, sort: str = "-followers",
    nationality: str | None = None, foreign_only: bool | None = None,
) -> Select:
    fol, er = followers_expr(), latest_er_expr()
    stmt = select(Creator).where(Creator.is_active.is_(True))

    if q:
        like = f"%{q.strip().lstrip('@')}%"
        stmt = stmt.where(or_(
            Creator.name.ilike(like), Creator.display_name.ilike(like), Creator.username.ilike(like),
            Creator.biography.ilike(like),
            exists().where(SocialAccount.creator_id == Creator.id, SocialAccount.username.ilike(like)),
        ))
    if platform:
        stmt = stmt.where(exists().where(SocialAccount.creator_id == Creator.id, SocialAccount.platform == platform))
    if category_id:
        stmt = stmt.where(Creator.category_id == category_id)
    if region:
        stmt = stmt.where(Creator.region == region)
    if province:
        p = find_province(province)  # accepts "Chiang Mai" or "เชียงใหม่"
        stmt = stmt.where(Creator.province == (p["en"] if p else province))
    if city:
        stmt = stmt.where(Creator.city.ilike(f"%{city}%"))
    if language:
        stmt = stmt.where(Creator.language.ilike(f"%{language}%"))
    if nationality:
        stmt = stmt.where(Creator.nationality.ilike(f"%{nationality}%"))
    if foreign_only:
        stmt = stmt.where(Creator.nationality.is_not(None), func.lower(Creator.nationality).not_in(THAI_NATIONALITY))
    if tier:
        try:
            lo, hi = range_for(tier, tiers)
        except ValueError as e:
            raise HTTPException(422, str(e))
        stmt = stmt.where(fol >= lo)
        if hi is not None:
            stmt = stmt.where(fol <= hi)
    if min_followers is not None:
        stmt = stmt.where(fol >= min_followers)
    if max_followers is not None:
        stmt = stmt.where(fol <= max_followers)
    if min_engagement is not None:
        stmt = stmt.where(er >= min_engagement)
    if has_business_contact is not None:
        has = exists().where(CreatorContact.creator_id == Creator.id)
        stmt = stmt.where(has if has_business_contact else ~has)
    if brand_id or relationship_type:
        conds = [BrandRelationship.creator_id == Creator.id,
                 BrandRelationship.verification_status.notin_(["rejected", "expired"])]
        if brand_id:
            conds.append(BrandRelationship.brand_id == brand_id)
        if relationship_type:
            conds.append(BrandRelationship.relationship_type == relationship_type)
        stmt = stmt.where(exists().where(*conds))
    if data_label:
        stmt = stmt.where(Creator.data_label == data_label)

    sorts = {"followers": fol, "name": Creator.name, "engagement": er, "updated": Creator.updated_at}
    key = sort.lstrip("-")
    if key not in sorts:
        raise HTTPException(422, f"sort must be one of {list(sorts)} (prefix '-' for descending)")
    col = sorts[key]
    stmt = stmt.order_by(col.desc() if sort.startswith("-") else col.asc(), Creator.id)
    return stmt.options(
        selectinload(Creator.social_accounts), selectinload(Creator.contacts),
        selectinload(Creator.relationships), selectinload(Creator.metrics), selectinload(Creator.category),
    )


def count_relationships(rels: list[BrandRelationship]) -> RelationshipCounts:
    counts = RelationshipCounts()
    for r in rels:
        if r.verification_status in ("rejected", "expired"):
            continue
        setattr(counts, r.relationship_type, getattr(counts, r.relationship_type) + 1)
        counts.total += 1
    return counts


def _latest_metric(c: Creator) -> CreatorMetric | None:
    """Same rule as latest_er_expr(): primary account first, then most recent."""
    primary_ids = {a.id for a in c.social_accounts if a.is_primary}
    usable = [m for m in c.metrics if m.engagement_rate is not None]
    return max(usable, key=lambda m: (m.social_account_id in primary_ids, m.recorded_at, m.id), default=None)


def _last_verified(c: Creator) -> datetime | None:
    """Most recent HUMAN/provider verification of a relationship or contact. A data sync is not a verification."""
    dates = [r.last_verified_at for r in c.relationships if r.last_verified_at]
    dates += [x.last_verified_at for x in c.contacts if x.last_verified_at]
    return max(dates, default=None)


def creator_summary(c: Creator, tiers: list[dict]) -> dict:
    primary = next((a for a in c.social_accounts if a.is_primary), c.social_accounts[0] if c.social_accounts else None)
    m = _latest_metric(c)
    followers = c.max_followers
    return {
        "id": c.id, "name": c.name, "display_name": c.display_name, "username": c.username,
        "category": c.category.name if c.category else None,
        "region": c.region, "province": c.province, "city": c.city, "language": c.language,
        "platforms": sorted({a.platform for a in c.social_accounts}),
        "profile_picture_url": primary.profile_picture_url if primary else None,
        "followers": followers, "engagement_rate": m.engagement_rate if m else None,
        "tier": tier_for(followers, tiers),
        "relationship_counts": count_relationships(c.relationships),
        "has_business_contact": bool(c.contacts),
        "last_verified_at": _last_verified(c), "data_label": c.data_label,
        "nationality": c.nationality,
        "socials": [{"platform": a.platform, "username": a.username, "url": a.profile_url, "followers": a.follower_count}
                    for a in sorted(c.social_accounts, key=lambda a: (not a.is_primary, a.platform))],
    }


def creator_detail(c: Creator, tiers: list[dict]) -> dict:
    return creator_summary(c, tiers) | {
        "biography": c.biography, "district": c.district,
        "nationality": c.nationality, "nationality_source": c.nationality_source,
        "social_accounts": c.social_accounts, "contacts": c.contacts,
        "metrics": sorted(c.metrics, key=lambda m: m.recorded_at, reverse=True),
        "created_at": c.created_at, "updated_at": c.updated_at,
    }


def brand_summary(b: Brand) -> dict:
    return {
        "id": b.id, "brand_name": b.brand_name, "category": b.category.name if b.category else None,
        "industry": b.industry, "country": b.country, "website": b.website, "data_label": b.data_label,
        "relationship_counts": count_relationships(b.relationships),
    }


def relationship_out(r: BrandRelationship) -> dict:
    return {
        "id": r.id, "creator_id": r.creator_id, "creator_name": r.creator.name,
        "brand_id": r.brand_id, "brand_name": r.brand.brand_name,
        "relationship_type": r.relationship_type, "collaboration_kind": r.collaboration_kind,
        "confidence": r.confidence, "verification_status": r.verification_status,
        "discovered_at": r.discovered_at, "last_verified_at": r.last_verified_at,
        "provider_source": r.provider_source, "permission_status": r.permission_status,
        "notes": r.notes, "evidence": r.evidence,
    }


def get_or_404(db: Session, model, obj_id):
    obj = db.get(model, obj_id)
    if not obj:
        raise HTTPException(404, f"{model.__name__} {obj_id} not found")
    return obj
