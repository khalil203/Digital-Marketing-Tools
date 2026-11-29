"""Brand Relationships: every record must carry evidence that actually supports it."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..auth import CurrentUser, require
from ..database import get_db
from ..models import Brand, BrandRelationship, Creator, Evidence, utcnow
from ..schemas import RelationshipIn, RelationshipOut, RelationshipVerify
from ..services import get_or_404, relationship_out, validate_relationship

router = APIRouter(prefix="/api/relationships", tags=["relationships"])


def _load(db: Session, rel_id: int) -> BrandRelationship:
    r = db.scalar(select(BrandRelationship).where(BrandRelationship.id == rel_id).options(
        selectinload(BrandRelationship.creator), selectinload(BrandRelationship.brand),
        selectinload(BrandRelationship.evidence)))
    if not r:
        raise HTTPException(404, f"Relationship {rel_id} not found")
    return r


@router.get("")
def list_relationships(
    creator_id: int | None = None, brand_id: int | None = None, relationship_type: str | None = None,
    verification_status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db), _: CurrentUser = Depends(require("read")),
):
    stmt = select(BrandRelationship)
    if creator_id:
        stmt = stmt.where(BrandRelationship.creator_id == creator_id)
    if brand_id:
        stmt = stmt.where(BrandRelationship.brand_id == brand_id)
    if relationship_type:
        stmt = stmt.where(BrandRelationship.relationship_type == relationship_type)
    if verification_status:
        stmt = stmt.where(BrandRelationship.verification_status == verification_status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(BrandRelationship.discovered_at.desc(), BrandRelationship.id.desc())
                      .offset((page - 1) * page_size).limit(page_size)
                      .options(selectinload(BrandRelationship.creator), selectinload(BrandRelationship.brand),
                               selectinload(BrandRelationship.evidence))).all()
    return {"items": [relationship_out(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/{rel_id}", response_model=RelationshipOut)
def get_relationship(rel_id: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    return relationship_out(_load(db, rel_id))


@router.post("", response_model=RelationshipOut, status_code=201)
def create_relationship(payload: RelationshipIn, db: Session = Depends(get_db),
                        user: CurrentUser = Depends(require("write_research"))):
    validate_relationship(payload)  # 422 if the evidence doesn't support the claim
    get_or_404(db, Creator, payload.creator_id)
    get_or_404(db, Brand, payload.brand_id)

    ev_data = payload.evidence.model_dump()  # keep datetimes as datetimes
    ev_data["source_url"] = str(ev_data["source_url"])
    if ev_data["observed_at"] is None:
        ev_data.pop("observed_at")
    evidence = Evidence(verification_status=payload.verification_status, **ev_data)
    db.add(evidence)
    db.flush()

    now = utcnow()
    rel = BrandRelationship(
        creator_id=payload.creator_id, brand_id=payload.brand_id,
        relationship_type=payload.relationship_type, collaboration_kind=payload.collaboration_kind,
        confidence=payload.confidence, verification_status=payload.verification_status,
        evidence_id=evidence.id, provider_source=payload.provider_source,
        permission_status=payload.evidence.permission_status, notes=payload.notes,
        last_verified_at=now if payload.verification_status in ("confirmed", "high_confidence") else None,
    )
    db.add(rel)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This relationship with this evidence already exists")
    audit.log(db, user, "create", "brand_relationship", rel.id,
              {"type": rel.relationship_type, "creator_id": rel.creator_id, "brand_id": rel.brand_id})
    db.commit()
    return relationship_out(_load(db, rel.id))


@router.post("/{rel_id}/verify", response_model=RelationshipOut)
def verify_relationship(rel_id: int, payload: RelationshipVerify, db: Session = Depends(get_db),
                        user: CurrentUser = Depends(require("verify"))):
    """Human review step: confirm, downgrade, reject or expire a relationship."""
    rel = _load(db, rel_id)
    confidence = payload.confidence if payload.confidence is not None else rel.confidence
    if payload.verification_status == "confirmed" and confidence < 0.8:
        raise HTTPException(422, "'confirmed' requires confidence of at least 0.8")
    if (rel.relationship_type == "follows" and payload.verification_status in ("confirmed", "high_confidence")
            and rel.permission_status not in ("consented", "licensed_provider")):
        raise HTTPException(422, "A follow can only be confirmed from consented or licensed provider data")
    before = rel.verification_status
    rel.verification_status = payload.verification_status
    rel.confidence = confidence
    rel.evidence.verification_status = payload.verification_status
    if payload.notes:
        rel.notes = payload.notes
    rel.last_verified_at = utcnow()
    audit.log(db, user, "verify", "brand_relationship", rel.id,
              {"from": before, "to": payload.verification_status})
    db.commit()
    return relationship_out(_load(db, rel.id))


@router.delete("/{rel_id}", status_code=204)
def delete_relationship(rel_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("delete"))):
    rel = get_or_404(db, BrandRelationship, rel_id)
    evidence_id = rel.evidence_id
    audit.log(db, user, "delete", "brand_relationship", rel.id)
    db.delete(rel)
    db.flush()
    still_used = db.scalar(select(func.count()).where(BrandRelationship.evidence_id == evidence_id))
    if not still_used:
        db.delete(db.get(Evidence, evidence_id))
    db.commit()
