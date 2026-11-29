"""Campaign Research & Matching (Phase 5–6)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .. import audit, billing, exports
from ..auth import CurrentUser, require
from ..database import get_db
from ..matching import EST_FEE_THB, match
from ..models import Brand, BrandRelationship, Campaign, CampaignCreator, Creator
from ..services import get_or_404
from ..tiers import get_tiers
from .intel import store_ai

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])


class CampaignIn(BaseModel):
    campaign_name: str = Field(min_length=1, max_length=200)
    brand_id: int | None = None
    campaign_objective: str | None = None
    product: str | None = None
    target_audience: str | None = None
    location: str | None = None
    creator_category: str | None = None
    min_followers: int | None = Field(None, ge=0)
    max_followers: int | None = Field(None, ge=0)
    budget: float | None = Field(None, ge=0)
    preferred_platforms: list[Literal["instagram", "tiktok", "youtube", "facebook", "x"]] = []
    required_content: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: Literal["draft", "active", "completed", "cancelled"] = "draft"

    @model_validator(mode="after")
    def check(self):
        if self.min_followers and self.max_followers and self.max_followers < self.min_followers:
            raise ValueError("max_followers must be ≥ min_followers")
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


def _out(db: Session, c: Campaign) -> dict:
    d = {col.name: getattr(c, col.name) for col in c.__table__.columns}
    d["budget"] = float(c.budget) if c.budget is not None else None
    b = db.get(Brand, c.brand_id) if c.brand_id else None
    d["brand_name"] = b.brand_name if b else None
    d["shortlist_count"] = len(db.scalars(select(CampaignCreator.id).where(CampaignCreator.campaign_id == c.id)).all())
    return d


@router.get("")
def list_campaigns(db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    return [_out(db, c) for c in db.scalars(select(Campaign).order_by(Campaign.created_at.desc())).all()]


@router.post("", status_code=201)
def create_campaign(body: CampaignIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_campaigns"))):
    if body.brand_id:
        get_or_404(db, Brand, body.brand_id)
    c = Campaign(**body.model_dump())
    db.add(c)
    db.flush()
    audit.log(db, user, "create", "campaign", c.id, {"name": c.campaign_name})
    db.commit()
    return _out(db, c)


@router.get("/{cid}")
def get_campaign(cid: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    return _out(db, get_or_404(db, Campaign, cid))


@router.put("/{cid}")
def update_campaign(cid: int, body: CampaignIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_campaigns"))):
    c = get_or_404(db, Campaign, cid)
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    audit.log(db, user, "update", "campaign", cid)
    db.commit()
    return _out(db, c)


@router.delete("/{cid}", status_code=204)
def delete_campaign(cid: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_campaigns"))):
    c = get_or_404(db, Campaign, cid)
    audit.log(db, user, "delete", "campaign", cid)
    db.delete(c)
    db.commit()


def _ranked(db: Session, c: Campaign) -> list[dict]:
    brand = db.scalar(select(Brand).where(Brand.id == c.brand_id).options(selectinload(Brand.category))) if c.brand_id else None
    tiers = get_tiers(db)
    creators = db.scalars(select(Creator).where(Creator.is_active.is_(True)).options(
        selectinload(Creator.category), selectinload(Creator.social_accounts), selectinload(Creator.metrics),
        selectinload(Creator.relationships).selectinload(BrandRelationship.brand).selectinload(Brand.category))).all()
    out = []
    for cr in creators:
        m = match(c, brand, cr, tiers, list(cr.relationships))
        out.append({"creator_id": cr.id, "creator_name": cr.name, "username": cr.username,
                    "category": cr.category.name if cr.category else None, "province": cr.province, "region": cr.region,
                    "followers": cr.max_followers, "platforms": sorted({a.platform for a in cr.social_accounts}),
                    "data_label": cr.data_label, **m})
    out.sort(key=lambda x: (-x["score"], -x["followers"]))
    return out


@router.get("/{cid}/matches")
def campaign_matches(cid: int, limit: int = Query(30, le=200), db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    c = get_or_404(db, Campaign, cid)
    shortlisted = set(db.scalars(select(CampaignCreator.creator_id).where(CampaignCreator.campaign_id == cid)).all())
    items = [x | {"shortlisted": x["creator_id"] in shortlisted} for x in _ranked(db, c)[:limit]]
    return {"campaign_id": cid, "items": items, "fee_estimates_thb": EST_FEE_THB,
            "note": "Scores are transparent rule-based estimates. Fee bands are ESTIMATES for budget fit only."}


class ShortlistIn(BaseModel):
    creator_id: int
    status: Literal["shortlisted", "contacted", "confirmed", "declined", "removed"] = "shortlisted"


@router.post("/{cid}/shortlist", status_code=201)
def shortlist(cid: int, body: ShortlistIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_campaigns"))):
    c = get_or_404(db, Campaign, cid)
    get_or_404(db, Creator, body.creator_id)
    row = db.scalar(select(CampaignCreator).where(CampaignCreator.campaign_id == cid, CampaignCreator.creator_id == body.creator_id))
    if body.status == "removed":
        if row:
            db.delete(row)
            db.commit()
        return {"removed": True}
    m = next((x for x in _ranked(db, c) if x["creator_id"] == body.creator_id), None)
    if row:
        row.status = body.status
    else:
        row = CampaignCreator(campaign_id=cid, creator_id=body.creator_id, status=body.status,
                              matching_score=m["score"] if m else None, score_explanation={"factors": m["factors"]} if m else None)
        db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Already shortlisted")
    audit.log(db, user, "shortlist", "campaign", cid, {"creator_id": body.creator_id, "status": body.status})
    db.commit()
    return {"id": row.id, "status": row.status, "matching_score": row.matching_score}


@router.get("/{cid}/shortlist")
def get_shortlist(cid: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    get_or_404(db, Campaign, cid)
    rows = db.scalars(select(CampaignCreator).where(CampaignCreator.campaign_id == cid).order_by(CampaignCreator.matching_score.desc())).all()
    out = []
    for r in rows:
        cr = db.get(Creator, r.creator_id)
        out.append({"id": r.id, "creator_id": r.creator_id, "creator_name": cr.name, "username": cr.username,
                    "followers": cr.max_followers, "province": cr.province, "status": r.status,
                    "matching_score": r.matching_score, "score_explanation": r.score_explanation, "data_label": cr.data_label})
    return out


@router.get("/{cid}/export")
def export_campaign(cid: int, format: Literal["csv", "xlsx", "pdf"] = "xlsx", db: Session = Depends(get_db),
                    _: CurrentUser = Depends(require("read"))):
    c = get_or_404(db, Campaign, cid)
    billing.consume(db, "exports")
    db.commit()
    sl = get_shortlist(cid, db, _)
    headers = ["Creator", "Username", "Followers", "Province", "Score", "Status", "Data label", "Score breakdown"]
    rows = [[s["creator_name"], s["username"], s["followers"], s["province"], s["matching_score"], s["status"], s["data_label"],
             "; ".join(f"{f['factor']} {f['points']}/{f['max']}" for f in (s["score_explanation"] or {}).get("factors", []))]
            for s in sl]
    d = _out(db, c)
    blocks = [{"h": "Campaign"}, {"bullets": [f"Brand: {d['brand_name'] or '—'}", f"Objective: {c.campaign_objective or '—'}",
                                              f"Location: {c.location or 'Nationwide'}", f"Category: {c.creator_category or 'Any'}",
                                              f"Budget: ฿{d['budget']:,.0f}" if d["budget"] is not None else "Budget: —",
                                              f"Dates: {c.start_date or '—'} → {c.end_date or '—'}"]},
              {"h": "Shortlisted creators"},
              {"note": "Scores are transparent estimates. Records labelled 'mock' are fictional test data."}]
    return exports.export(format, f"campaign-{cid}", f"Campaign report — {c.campaign_name}", headers, rows, blocks)


@router.post("/{cid}/proposal")
def proposal(cid: int, format: Literal["json", "pdf"] = "pdf", db: Session = Depends(get_db),
             user: CurrentUser = Depends(require("write_campaigns"))):
    """Brand-facing proposal: AI writes the prose; every number comes from the database."""
    c = get_or_404(db, Campaign, cid)
    d = _out(db, c)
    sl = [s for s in get_shortlist(cid, db, user) if s["status"] != "declined"]
    if not sl:
        raise HTTPException(422, "Shortlist at least one creator first.")
    facts = {"campaign": {k: d[k] for k in ("campaign_name", "brand_name", "campaign_objective", "product",
                                            "target_audience", "location", "creator_category", "required_content")},
             "creator_count": len(sl)}
    ai_res = store_ai(db, user, "proposal", "campaign", cid, facts)
    if format == "json":
        return ai_res | {"shortlist": sl}
    o = ai_res["output"]
    blocks = [{"note": f"Prose: {ai_res['label']} ({ai_res['model']}). Creator figures: from the platform database."},
              {"h": "Introduction"}, {"p": o.get("introduction", "")}, {"h": "Approach"}, {"p": o.get("approach", "")},
              {"h": "Recommended creators"}]
    headers = ["Creator", "Followers", "Province", "Match score", "Data label"]
    rows = [[s["creator_name"], f"{s['followers']:,}", s["province"], s["matching_score"], s["data_label"]] for s in sl]
    tail = [{"h": "Next steps"}, {"bullets": o.get("next_steps") or []}]
    from ..exports import pdf_response
    return pdf_response(f"proposal-{cid}", f"Influencer proposal — {c.campaign_name}", blocks + [{"table": (headers, rows)}] + tail)
