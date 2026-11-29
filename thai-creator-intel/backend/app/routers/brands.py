"""Brand Database endpoints. The brand page keeps the four relationship types SEPARATE."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..auth import CurrentUser, require
from ..database import get_db
from ..models import Brand, BrandContact, BrandRelationship, BrandSocialAccount, Category, utcnow
from ..schemas import BrandDetail, BrandIn, BrandUpdate, ContactIn, ContactOut
from ..services import brand_summary, get_or_404, relationship_out

router = APIRouter(prefix="/api/brands", tags=["brands"])


def _check_category(db: Session, category_id: int | None) -> None:
    if category_id is None:
        return
    cat = db.get(Category, category_id)
    if not cat or cat.kind != "brand":
        raise HTTPException(422, "category_id must be an existing brand category")


def _detail(b: Brand) -> dict:
    return brand_summary(b) | {
        "product_category": b.product_category, "description": b.description, "pr_agency": b.pr_agency,
        "social_accounts": b.social_accounts, "contacts": b.contacts,
    }


@router.get("")
def list_brands(
    q: str | None = None, category_id: int | None = None, country: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db), _: CurrentUser = Depends(require("read")),
):
    stmt = select(Brand)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Brand.brand_name.ilike(like), Brand.description.ilike(like),
                              Brand.industry.ilike(like)))
    if category_id:
        stmt = stmt.where(Brand.category_id == category_id)
    if country:
        stmt = stmt.where(Brand.country.ilike(country))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Brand.brand_name).offset((page - 1) * page_size).limit(page_size)
                      .options(selectinload(Brand.relationships), selectinload(Brand.category))).all()
    return {"items": [brand_summary(b) for b in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/{brand_id}", response_model=BrandDetail)
def get_brand(brand_id: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    return _detail(get_or_404(db, Brand, brand_id))


@router.get("/{brand_id}/creators")
def brand_creators(brand_id: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    """All creators linked to a brand, grouped by relationship type — never merged together."""
    get_or_404(db, Brand, brand_id)
    rels = db.scalars(select(BrandRelationship).where(BrandRelationship.brand_id == brand_id)
                      .options(selectinload(BrandRelationship.creator), selectinload(BrandRelationship.evidence),
                               selectinload(BrandRelationship.brand))
                      .order_by(BrandRelationship.confidence.desc())).all()
    groups: dict[str, list] = {"follows": [], "collaborated": [], "wishlist": [], "mentioned": []}
    for r in rels:
        groups[r.relationship_type].append(relationship_out(r))
    return {
        "brand_id": brand_id,
        "observed": groups,
        # Filled by the Brand Affinity Engine in Phase 4/5. Always shown separately from observed facts.
        "ai_recommendations": {"status": "not_available_yet", "items": []},
    }


@router.post("", response_model=BrandDetail, status_code=201)
def create_brand(payload: BrandIn, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(require("write_research"))):
    _check_category(db, payload.category_id)
    data = payload.model_dump(mode="json", exclude={"social_accounts"})
    brand = Brand(**data)
    for s in payload.social_accounts:
        brand.social_accounts.append(BrandSocialAccount(**s.model_dump(mode="json")))
    db.add(brand)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A brand with this name or social account already exists")
    audit.log(db, user, "create", "brand", brand.id, {"brand_name": brand.brand_name})
    db.commit()
    db.refresh(brand)
    return _detail(brand)


@router.patch("/{brand_id}", response_model=BrandDetail)
def update_brand(brand_id: int, payload: BrandUpdate, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(require("write_research"))):
    brand = get_or_404(db, Brand, brand_id)
    changes = payload.model_dump(mode="json", exclude_unset=True)
    _check_category(db, changes.get("category_id"))
    for k, v in changes.items():
        setattr(brand, k, v)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A brand with this name already exists")
    audit.log(db, user, "update", "brand", brand.id, {"fields": sorted(changes)})
    db.commit()
    db.refresh(brand)
    return _detail(brand)


@router.delete("/{brand_id}", status_code=204)
def delete_brand(brand_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("delete"))):
    brand = get_or_404(db, Brand, brand_id)
    audit.log(db, user, "delete", "brand", brand.id, {"brand_name": brand.brand_name})
    db.delete(brand)
    db.commit()


@router.post("/{brand_id}/contacts", response_model=ContactOut, status_code=201)
def add_brand_contact(brand_id: int, payload: ContactIn, db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require("write_research"))):
    get_or_404(db, Brand, brand_id)
    data = payload.model_dump(mode="json")
    if data["verification_status"] == "verified":
        data["last_verified_at"] = utcnow()
    contact = BrandContact(brand_id=brand_id, **data)
    db.add(contact)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This contact is already recorded")
    audit.log(db, user, "create", "brand_contact", contact.id, {"brand_id": brand_id})
    db.commit()
    return contact
