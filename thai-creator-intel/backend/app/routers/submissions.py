"""Phase 3: creator self-submission — the main route for nano and local creators that
data providers miss. Public form (no login), consent required, human review before anything
enters the Creator Database."""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field, HttpUrl
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..auth import CurrentUser, require
from ..config import get_settings
from ..database import get_db
from ..models import (Brand, BrandRelationship, Category, ConsentRecord, Creator, CreatorContact,
                      CreatorSubmission, Evidence, SocialAccount, utcnow)
from ..reference.thailand import find_province

router = APIRouter(tags=["creator submissions"])

PRIVACY_NOTICE_VERSION = "2026-11"
SUBMISSION_CONSENT_SCOPE = "profile_listing_and_brand_matching"


class PastCollab(BaseModel):
    brand: str = Field(min_length=1, max_length=200)
    proof_url: HttpUrl = Field(description="Link to the sponsored post or announcement")
    kind: Literal["paid_partnership", "brand_ambassador", "sponsored_content", "gifted_product", "affiliate", "event_attendance", "campaign"] = "sponsored_content"


class SubmissionIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    business_email: EmailStr
    platform: Literal["instagram", "tiktok", "youtube", "facebook", "x"]
    username: str = Field(min_length=1, max_length=100)
    follower_count: int | None = Field(default=None, ge=0, le=1_000_000_000)
    province: str | None = None
    category: str | None = None
    language: str | None = Field(default=None, max_length=50)
    bio: str | None = Field(default=None, max_length=2000)
    wishlist_brands: str | None = Field(default=None, max_length=1000, description="Brands you'd like to work with")
    past_collaborations: list[PastCollab] = Field(default=[], max_length=20)
    consent: bool = Field(description="Must be true: I agree to the privacy notice")
    website: str | None = Field(default=None, description="Leave empty (anti-spam honeypot)")


@router.post("/api/public/submissions", status_code=201)
def submit(body: SubmissionIn, db: Session = Depends(get_db)):
    if body.website:  # bots fill hidden fields
        return {"status": "received"}
    if not body.consent:
        raise HTTPException(422, "Consent to the privacy notice is required.")
    if body.province and not find_province(body.province):
        raise HTTPException(422, "Unknown Thai province")
    username = body.username.strip().lstrip("@")
    dup = db.scalar(select(func.count()).select_from(CreatorSubmission).where(
        CreatorSubmission.platform == body.platform, CreatorSubmission.username == username,
        CreatorSubmission.status == "pending"))
    if dup:
        return {"status": "received"}  # don't reveal whether a profile is already queued
    data = body.model_dump(mode="json", exclude={"consent", "website", "username"})
    s = CreatorSubmission(**data, username=username,
                          consent_scope=SUBMISSION_CONSENT_SCOPE, consent_given_at=utcnow(),
                          privacy_notice_version=PRIVACY_NOTICE_VERSION)
    db.add(s)
    db.commit()
    return {"status": "received", "message": "Thank you! Our team will review your profile."}


@router.get("/api/submissions")
def list_submissions(status: str = "pending", page: int = Query(1, ge=1), db: Session = Depends(get_db),
                     _: CurrentUser = Depends(require("write_research"))):
    stmt = select(CreatorSubmission).where(CreatorSubmission.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(CreatorSubmission.created_at.desc()).offset((page - 1) * 50).limit(50)).all()
    return {"items": [{c.name: getattr(r, c.name) for c in r.__table__.columns} for r in rows], "total": total}


class Review(BaseModel):
    decision: Literal["approve", "reject"]
    category_id: int | None = None
    create_wishlist_for_brand_ids: list[int] = []  # brands the reviewer matched from the creator's own wishlist text
    accept_collab_indexes: list[int] | None = None  # which self-reported past collaborations to add (default: all)


@router.post("/api/submissions/{sid}/review")
def review(sid: int, body: Review, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_research"))):
    s = db.get(CreatorSubmission, sid)
    if not s or s.status != "pending":
        raise HTTPException(404, "Pending submission not found")
    s.reviewed_by = user.id
    if body.decision == "reject":
        s.status = "rejected"
        audit.log(db, user, "reject", "creator_submission", sid)
        db.commit()
        return {"status": "rejected"}

    prov = find_province(s.province)
    app_url = get_settings().public_app_url.rstrip("/")
    existing = db.scalar(select(SocialAccount).where(SocialAccount.platform == s.platform, SocialAccount.username == s.username))
    if existing:  # creator already in the database (e.g. found by research): attach, don't duplicate
        c = existing.creator
        if not any(k.contact_type == "business_email" and k.contact_value == s.business_email for k in c.contacts):
            c.contacts.append(CreatorContact(contact_type="business_email", contact_value=s.business_email,
                                             source_url=f"{app_url}/submit#submission-{s.id}", verification_status="unverified"))
        db.flush()
    else:
        cat_id = body.category_id
        if cat_id is None and s.category:
            cat = db.scalar(select(Category).where(Category.kind == "creator", Category.name.ilike(s.category)))
            cat_id = cat.id if cat else None
        c = Creator(name=s.name, display_name=s.name, username=s.username, biography=s.bio, language=s.language,
                    province=prov["en"] if prov else None, region=prov["region"] if prov else None,
                    category_id=cat_id, data_label="unverified")
        c.social_accounts.append(SocialAccount(platform=s.platform, username=s.username, follower_count=s.follower_count,
                                               is_primary=True, provider_source="creator_submission", data_label="unverified"))
        c.contacts.append(CreatorContact(contact_type="business_email", contact_value=s.business_email,
                                         source_url=f"{app_url}/submit#submission-{s.id}", verification_status="unverified"))
        db.add(c)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, f"{s.platform} @{s.username} is already in the database")
    collabs = s.past_collaborations or []
    keep = range(len(collabs)) if body.accept_collab_indexes is None else body.accept_collab_indexes
    for i in keep:
        if not 0 <= i < len(collabs):
            raise HTTPException(422, f"No past collaboration #{i}")
        pc = collabs[i]
        name = pc["brand"].strip()
        brand = db.scalar(select(Brand).where(func.lower(Brand.brand_name) == name.lower()))
        if not brand:
            brand = Brand(brand_name=name, data_label="unverified")
            db.add(brand)
            db.flush()
        ev = Evidence(source_url=pc["proof_url"], source_platform="creator_submission", evidence_type="creator_submission",
                      evidence_excerpt=f"Creator reported a {pc['kind'].replace('_', ' ')} with {name}; proof link supplied by the creator.",
                      verification_status="needs_review", collection_method="creator_submission",
                      permission_status="consented", data_label="unverified")
        db.add(ev)
        db.flush()
        db.add(BrandRelationship(creator_id=c.id, brand_id=brand.id, relationship_type="collaborated",
                                 collaboration_kind=pc["kind"], confidence=0.75, verification_status="needs_review",
                                 evidence_id=ev.id, provider_source="creator_submission", permission_status="consented",
                                 notes="Self-reported by the creator — open the proof link to confirm"))
    db.add(ConsentRecord(creator_id=c.id, consent_scope=s.consent_scope, consent_date=s.consent_given_at,
                         expiry_date=s.consent_given_at + timedelta(days=730), source="submission",
                         privacy_notice_version=s.privacy_notice_version))
    for bid in body.create_wishlist_for_brand_ids:
        if not db.get(Brand, bid):
            raise HTTPException(422, f"Brand {bid} not found")
        ev = Evidence(source_url=f"{app_url}/submit#submission-{s.id}", source_platform="creator_submission",
                      evidence_type="creator_submission", evidence_excerpt=f"Creator's own words: {s.wishlist_brands}",
                      verification_status="high_confidence", collection_method="creator_submission",
                      permission_status="consented", data_label="unverified")
        db.add(ev)
        db.flush()
        db.add(BrandRelationship(creator_id=c.id, brand_id=bid, relationship_type="wishlist", confidence=0.9,
                                 verification_status="high_confidence", evidence_id=ev.id,
                                 provider_source="creator_submission", permission_status="consented",
                                 last_verified_at=utcnow()))
    s.status, s.creator_id = "approved", c.id
    audit.log(db, user, "approve", "creator_submission", sid, {"creator_id": c.id})
    db.commit()
    return {"status": "approved", "creator_id": c.id}
