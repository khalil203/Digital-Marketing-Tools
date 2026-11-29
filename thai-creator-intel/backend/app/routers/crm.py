"""Contact Database & Outreach CRM (Phase 6).

No message is ever sent by the platform — there is no bulk DM or email sending.
Drafts must be marked as human-reviewed before an outreach can move to "contacted";
the person then sends it themselves from their own inbox / official account.
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import audit
from .. import constants as C
from ..auth import CurrentUser, require
from ..database import get_db
from ..models import Brand, BrandContact, Campaign, Creator, CreatorContact, Outreach, utcnow
from ..services import get_or_404
from .intel import store_ai

router = APIRouter(prefix="/api", tags=["contacts & outreach"])

AFTER_CONTACT = {"contacted", "replied", "interested", "negotiating", "confirmed", "declined"}


@router.get("/contacts")
def contact_database(q: str | None = None, kind: Literal["all", "creator", "brand"] = "all",
                     verification_status: str | None = None, page: int = Query(1, ge=1),
                     db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    items = []
    if kind in ("all", "creator"):
        stmt = select(CreatorContact, Creator).join(Creator)
        if q:
            stmt = stmt.where(or_(Creator.name.ilike(f"%{q}%"), CreatorContact.contact_value.ilike(f"%{q}%")))
        if verification_status:
            stmt = stmt.where(CreatorContact.verification_status == verification_status)
        for ct, cr in db.execute(stmt).all():
            items.append({"kind": "creator", "owner_id": cr.id, "owner_name": cr.name, "id": ct.id, "contact_type": ct.contact_type,
                          "contact_value": ct.contact_value, "department": None, "source_url": ct.source_url,
                          "verification_status": ct.verification_status, "last_verified_at": ct.last_verified_at})
    if kind in ("all", "brand"):
        stmt = select(BrandContact, Brand).join(Brand)
        if q:
            stmt = stmt.where(or_(Brand.brand_name.ilike(f"%{q}%"), BrandContact.contact_value.ilike(f"%{q}%")))
        if verification_status:
            stmt = stmt.where(BrandContact.verification_status == verification_status)
        for ct, b in db.execute(stmt).all():
            items.append({"kind": "brand", "owner_id": b.id, "owner_name": b.brand_name, "id": ct.id, "contact_type": ct.contact_type,
                          "contact_value": ct.contact_value, "department": ct.department, "source_url": ct.source_url,
                          "verification_status": ct.verification_status, "last_verified_at": ct.last_verified_at})
    items.sort(key=lambda x: x["owner_name"])
    return {"items": items[(page - 1) * 50: page * 50], "total": len(items), "page": page, "page_size": 50}


class ContactVerify(BaseModel):
    verification_status: Literal["verified", "unverified", "needs_review", "invalid"]


@router.post("/contacts/{kind}/{contact_id}/verify")
def verify_contact(kind: Literal["creator", "brand"], contact_id: int, body: ContactVerify, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(require("verify"))):
    model = CreatorContact if kind == "creator" else BrandContact
    ct = get_or_404(db, model, contact_id)
    ct.verification_status = body.verification_status
    ct.last_verified_at = utcnow()
    audit.log(db, user, "verify", f"{kind}_contact", contact_id, {"to": body.verification_status})
    db.commit()
    return {"ok": True}


class OutreachIn(BaseModel):
    creator_id: int | None = None
    brand_id: int | None = None
    campaign_id: int | None = None
    contact_channel: str | None = Field(None, max_length=100)
    subject: str | None = None
    message_draft: str | None = None
    follow_up_date: date | None = None
    internal_notes: str | None = None


class OutreachUpdate(BaseModel):
    status: Literal[tuple(C.OUTREACH_STATUSES)] | None = None  # type: ignore[valid-type]
    subject: str | None = None
    message_draft: str | None = None
    human_reviewed: bool | None = None
    follow_up_date: date | None = None
    internal_notes: str | None = None
    contact_channel: str | None = None


def _o(db: Session, o: Outreach) -> dict:
    d = {c.name: getattr(o, c.name) for c in o.__table__.columns}
    cr = db.get(Creator, o.creator_id) if o.creator_id else None
    b = db.get(Brand, o.brand_id) if o.brand_id else None
    camp = db.get(Campaign, o.campaign_id) if o.campaign_id else None
    return d | {"creator_name": cr.name if cr else None, "brand_name": b.brand_name if b else None,
                "campaign_name": camp.campaign_name if camp else None}


@router.get("/outreach")
def list_outreach(status: str | None = None, campaign_id: int | None = None, due: bool = False,
                  db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    stmt = select(Outreach)
    if status:
        stmt = stmt.where(Outreach.status == status)
    if campaign_id:
        stmt = stmt.where(Outreach.campaign_id == campaign_id)
    if due:
        stmt = stmt.where(Outreach.follow_up_date.is_not(None), Outreach.follow_up_date <= date.today())
    rows = db.scalars(stmt.order_by(Outreach.updated_at.desc())).all()
    counts = dict(db.execute(select(Outreach.status, func.count()).group_by(Outreach.status)).all())
    return {"items": [_o(db, o) for o in rows], "counts": {s: counts.get(s, 0) for s in C.OUTREACH_STATUSES}}


@router.post("/outreach", status_code=201)
def create_outreach(body: OutreachIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("crm"))):
    if not body.creator_id and not body.brand_id:
        raise HTTPException(422, "Choose a creator and/or a brand")
    for model, i in ((Creator, body.creator_id), (Brand, body.brand_id), (Campaign, body.campaign_id)):
        if i:
            get_or_404(db, model, i)
    o = Outreach(**body.model_dump(), status="draft_prepared" if body.message_draft else "not_contacted")
    db.add(o)
    db.flush()
    audit.log(db, user, "create", "outreach", o.id)
    db.commit()
    return _o(db, o)


@router.patch("/outreach/{oid}")
def update_outreach(oid: int, body: OutreachUpdate, db: Session = Depends(get_db), user: CurrentUser = Depends(require("crm"))):
    o = get_or_404(db, Outreach, oid)
    changes = body.model_dump(exclude_unset=True)
    if "message_draft" in changes or "subject" in changes:
        o.human_reviewed, o.reviewed_by = False, None  # edited text needs a fresh review
    if changes.get("human_reviewed"):
        o.reviewed_by = user.id
    new_status = changes.get("status")
    reviewed = changes.get("human_reviewed", o.human_reviewed if "message_draft" not in changes else False)
    if new_status in AFTER_CONTACT and o.status not in AFTER_CONTACT and o.message_draft and not reviewed:
        raise HTTPException(422, "A person must review and approve the message draft before marking it as contacted.")
    for k, v in changes.items():
        setattr(o, k, v)
    if new_status == "contacted" and not o.contacted_at:
        o.contacted_at = utcnow()
    audit.log(db, user, "update", "outreach", oid, {"fields": sorted(changes)})
    db.commit()
    return _o(db, o)


@router.delete("/outreach/{oid}", status_code=204)
def delete_outreach(oid: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("crm"))):
    o = get_or_404(db, Outreach, oid)
    audit.log(db, user, "delete", "outreach", oid)
    db.delete(o)
    db.commit()


@router.post("/outreach/{oid}/ai-draft")
def ai_draft(oid: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("crm"))):
    o = get_or_404(db, Outreach, oid)
    if not (o.creator_id and o.brand_id):
        raise HTTPException(422, "AI drafts need both a creator and a brand")
    cr, b = db.get(Creator, o.creator_id), db.get(Brand, o.brand_id)
    camp = db.get(Campaign, o.campaign_id) if o.campaign_id else None
    facts = {"creator": {"name": cr.name, "display_name": cr.display_name, "category": cr.category.name if cr.category else None,
                         "province": cr.province},
             "brand": {"brand_name": b.brand_name, "industry": b.industry, "description": b.description},
             "campaign": {"campaign_name": camp.campaign_name, "campaign_objective": camp.campaign_objective,
                          "required_content": camp.required_content} if camp else None}
    res = store_ai(db, user, "outreach_draft", "outreach", oid, facts)
    o = db.get(Outreach, oid)
    o.subject, o.message_draft = res["output"].get("subject"), res["output"].get("body")
    o.human_reviewed, o.reviewed_by = False, None
    if o.status == "not_contacted":
        o.status = "draft_prepared"
    db.commit()
    return _o(db, o) | {"ai": {"model": res["model"], "label": res["label"]}}
