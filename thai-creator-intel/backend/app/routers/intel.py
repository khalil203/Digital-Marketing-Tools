"""Brand Intelligence (Phase 4) and AI analysis (Phase 5) endpoints, plus notes & saved lists."""
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .. import ai, audit, billing
from .. import constants as C
from ..affinity import brand_prospects, creator_affinity
from ..auth import CurrentUser, require
from ..database import get_db
from ..models import (AIOutput, Brand, BrandRelationship, Creator, CreatorNote, ResearchFinding, SavedList,
                      SavedListItem)
from ..research import ResearchError, fetch_page, find_brand_mentions
from ..schemas import EvidenceIn, RelationshipIn
from ..services import creator_summary, get_or_404, relationship_out
from ..tiers import get_tiers
from .relationships import create_relationship

router = APIRouter(prefix="/api", tags=["brand intelligence & AI"])


# ---------------------------------------------------------------- affinity

@router.get("/creators/{creator_id}/affinity")
def get_creator_affinity(creator_id: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    get_or_404(db, Creator, creator_id)
    return creator_affinity(db, creator_id)


@router.get("/brands/{brand_id}/prospects")
def get_brand_prospects(brand_id: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    get_or_404(db, Brand, brand_id)
    return {"brand_id": brand_id, "items": brand_prospects(db, brand_id),
            "disclaimer": "Predictions for research — not confirmed relationships."}


@router.get("/opportunities")
def opportunities(min_score: int = 30, limit: int = Query(50, le=200), db: Session = Depends(get_db),
                  _: CurrentUser = Depends(require("read"))):
    """Best predicted creator↔brand pairs across the whole database."""
    out = []
    for cid in db.scalars(select(Creator.id).where(Creator.is_active.is_(True))).all():
        a = creator_affinity(db, cid, limit=3)
        c = db.get(Creator, cid)
        for p in a.get("predictions", []):
            if p["score"] >= min_score:
                out.append({"creator_id": cid, "creator_name": c.name, **p})
    out.sort(key=lambda x: -x["score"])
    return {"items": out[:limit], "disclaimer": "AI/rule-based predictions with reasons — verify before outreach."}


# ---------------------------------------------------------------- instant creator scan

@router.post("/creators/{creator_id}/scan")
def scan_now(creator_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_research"))):
    """Refresh numbers and scan recent public posts now (official APIs only). Findings go to review."""
    from ..scan import scan_creator
    c = get_or_404(db, Creator, creator_id)
    billing.consume(db, "research_fetches")
    res = scan_creator(db, c, user.id)
    audit.log(db, user, "scan", "creator", creator_id, {"findings": res["findings_created"]})
    db.commit()
    return res


# ---------------------------------------------------------------- public web research

class ResearchIn(BaseModel):
    url: HttpUrl
    creator_id: int | None = None
    use_ai: bool = False


def _brand_names(db: Session) -> list[dict]:
    out = []
    for b in db.scalars(select(Brand).options(selectinload(Brand.social_accounts))).all():
        clean = re.sub(r"\s*\[[^\]]*\]\s*$", "", b.brand_name)  # drop "[MOCK]"-style suffixes
        out.append({"id": b.id, "names": [clean] + [f"@{s.username}" for s in b.social_accounts]})
    return out


@router.post("/research/fetch", status_code=201)
def research_fetch(body: ResearchIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_research"))):
    if body.creator_id:
        get_or_404(db, Creator, body.creator_id)
    billing.consume(db, "research_fetches")
    try:
        title, text = fetch_page(str(body.url))
    except ResearchError as e:
        raise HTTPException(422, str(e))
    brands = _brand_names(db)
    candidates = find_brand_mentions(text, brands)
    method = "keyword"
    if body.use_ai and candidates and ai.ai_enabled():
        try:
            res, _model = ai.run("classify_evidence", {"text": text[:12000], "brands": [
                {"brand_id": c["brand_id"], "name": c["matched_name"]} for c in candidates]})
            by_brand = {int(i["brand_id"]): i for i in (res.get("items") or []) if i.get("brand_id")}
            for c in candidates:
                i = by_brand.get(c["brand_id"])
                if i and i.get("type") in C.RELATIONSHIP_TYPES and i.get("type") != "follows":
                    c["suggested_type"] = i["type"]
                    c["suggested_collaboration_kind"] = i.get("collaboration_kind") if i["type"] == "collaborated" else None
                    if i.get("quote"):
                        c["signals"].append(f"AI quote: {i['quote'][:300]}")
            method = "keyword+ai"
        except ai.AIUnavailable:
            pass
    saved = []
    for c in candidates:
        f = ResearchFinding(source_url=str(body.url), page_title=title, creator_id=body.creator_id, brand_id=c["brand_id"],
                            suggested_type=c["suggested_type"], suggested_evidence_type=c["suggested_evidence_type"],
                            suggested_collaboration_kind=c["suggested_collaboration_kind"], excerpt=c["excerpt"],
                            signals=c["signals"], method=method, created_by=user.id)
        db.add(f)
        saved.append(f)
    audit.log(db, user, "research_fetch", "url", None, {"url": str(body.url), "findings": len(saved)})
    db.commit()
    return {"page_title": title, "findings": [_finding_out(db, f) for f in saved],
            "message": f"{len(saved)} brand mention(s) found — review each one before it becomes a relationship."}


def _finding_out(db: Session, f: ResearchFinding) -> dict:
    b, c = db.get(Brand, f.brand_id), db.get(Creator, f.creator_id) if f.creator_id else None
    return {"id": f.id, "source_url": f.source_url, "page_title": f.page_title, "brand_id": f.brand_id,
            "brand_name": b.brand_name if b else None, "creator_id": f.creator_id, "creator_name": c.name if c else None,
            "suggested_type": f.suggested_type, "suggested_evidence_type": f.suggested_evidence_type,
            "suggested_collaboration_kind": f.suggested_collaboration_kind, "excerpt": f.excerpt, "signals": f.signals,
            "method": f.method, "status": f.status, "relationship_id": f.relationship_id, "fetched_at": f.fetched_at}


@router.get("/research/findings")
def list_findings(status: str = "pending", db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    rows = db.scalars(select(ResearchFinding).where(ResearchFinding.status == status)
                      .order_by(ResearchFinding.fetched_at.desc()).limit(200)).all()
    return {"items": [_finding_out(db, f) for f in rows]}


class FindingDecision(BaseModel):
    decision: Literal["accept", "reject"]
    creator_id: int | None = None
    relationship_type: Literal["collaborated", "wishlist", "mentioned"] | None = None
    evidence_type: str | None = None
    collaboration_kind: str | None = None
    confidence: float = Field(0.7, ge=0, le=1)
    verification_status: Literal["confirmed", "high_confidence", "needs_review", "unverified"] = "needs_review"
    excerpt: str | None = None


@router.post("/research/findings/{fid}/decision")
def decide_finding(fid: int, body: FindingDecision, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(require("verify"))):
    f = db.get(ResearchFinding, fid)
    if not f or f.status != "pending":
        raise HTTPException(404, "Pending finding not found")
    if body.decision == "reject":
        f.status = "rejected"
        audit.log(db, user, "reject", "research_finding", fid)
        db.commit()
        return {"status": "rejected"}
    creator_id = body.creator_id or f.creator_id
    if not creator_id:
        raise HTTPException(422, "Choose which creator this finding is about.")
    rtype = body.relationship_type or f.suggested_type or "mentioned"
    payload = RelationshipIn(
        creator_id=creator_id, brand_id=f.brand_id, relationship_type=rtype,
        collaboration_kind=(body.collaboration_kind or f.suggested_collaboration_kind) if rtype == "collaborated" else None,
        confidence=body.confidence, verification_status=body.verification_status, provider_source="public_web_research",
        notes=f"From research finding #{f.id} ({f.method})",
        evidence=EvidenceIn(source_url=f.source_url, source_platform="web", collection_method="public_web_research",
                            evidence_type=body.evidence_type or (f.suggested_evidence_type if rtype != "mentioned" else "tag_or_mention"),
                            evidence_excerpt=body.excerpt or f.excerpt, observed_at=f.fetched_at, permission_status="public"),
    )
    rel = create_relationship(payload, db, user)  # same evidence rules as manual entry
    f = db.get(ResearchFinding, fid)
    f.status, f.relationship_id, f.creator_id = "accepted", rel["id"], creator_id
    db.commit()
    return {"status": "accepted", "relationship": rel}


@router.get("/verification-queue")
def verification_queue(db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    rels = db.scalars(select(BrandRelationship).where(BrandRelationship.verification_status.in_(["needs_review", "unverified"]))
                      .options(selectinload(BrandRelationship.creator), selectinload(BrandRelationship.brand),
                               selectinload(BrandRelationship.evidence))
                      .order_by(BrandRelationship.discovered_at)).all()
    findings = db.scalar(select(func.count()).select_from(ResearchFinding).where(ResearchFinding.status == "pending"))
    return {"relationships": [relationship_out(r) for r in rels], "pending_findings": findings}


# ---------------------------------------------------------------- AI analysis

def _creator_facts(db: Session, c: Creator) -> dict:
    s = creator_summary(c, get_tiers(db))
    aff = creator_affinity(db, c.id, limit=5)
    return {"name": c.name, "username": c.username, "biography": c.biography, "category": s["category"],
            "province": c.province, "region": c.region, "language": c.language, "platforms": s["platforms"],
            "followers": s["followers"], "tier": s["tier"], "engagement_rate_percent": s["engagement_rate"],
            "data_label": c.data_label,
            "relationships": {k: [x["brand_name"] for x in v] for k, v in aff["observed"].items()},
            "affinity_predictions": aff["predictions"]}


def store_ai(db: Session, user: CurrentUser, kind: str, entity_type: str, entity_id, facts: dict) -> dict:
    billing.consume(db, "ai_calls")
    try:
        out, model = ai.run(kind, facts)
    except ai.AIUnavailable as e:
        raise HTTPException(409, str(e))
    row = AIOutput(kind=kind, entity_type=entity_type, entity_id=str(entity_id), model=model, output=out,
                   inputs_used=facts, created_by=user.id)
    db.add(row)
    db.commit()
    return {"id": row.id, "kind": kind, "model": model, "ai_generated": True, "output": out, "created_at": row.created_at,
            "label": "AI-generated from stored facts — review before use" if model != "offline-template"
            else "Generated offline from stored facts (no AI model configured)"}


@router.post("/creators/{creator_id}/ai-summary")
def ai_creator_summary(creator_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("ai"))):
    c = get_or_404(db, Creator, creator_id)
    return store_ai(db, user, "creator_summary", "creator", creator_id, _creator_facts(db, c))


@router.get("/ai-outputs")
def list_ai_outputs(entity_type: str, entity_id: str, kind: str | None = None, db: Session = Depends(get_db),
                    _: CurrentUser = Depends(require("read"))):
    stmt = select(AIOutput).where(AIOutput.entity_type == entity_type, AIOutput.entity_id == entity_id)
    if kind:
        stmt = stmt.where(AIOutput.kind == kind)
    rows = db.scalars(stmt.order_by(AIOutput.created_at.desc()).limit(10)).all()
    return [{"id": r.id, "kind": r.kind, "model": r.model, "output": r.output, "created_at": r.created_at,
             "ai_generated": True} for r in rows]


@router.get("/ai/status")
def ai_status(_: CurrentUser = Depends(require("read"))):
    from ..config import get_settings
    return {"enabled": ai.ai_enabled(), "model": get_settings().openai_model if ai.ai_enabled() else "offline-template"}


# ---------------------------------------------------------------- notes & saved lists

class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


@router.get("/creators/{creator_id}/notes")
def list_notes(creator_id: int, db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    rows = db.scalars(select(CreatorNote).where(CreatorNote.creator_id == creator_id).order_by(CreatorNote.created_at.desc())).all()
    return [{"id": n.id, "author_id": n.author_id, "body": n.body, "created_at": n.created_at} for n in rows]


@router.post("/creators/{creator_id}/notes", status_code=201)
def add_note(creator_id: int, body: NoteIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("write_research"))):
    get_or_404(db, Creator, creator_id)
    n = CreatorNote(creator_id=creator_id, author_id=user.id, body=body.body)
    db.add(n)
    db.commit()
    return {"id": n.id}


class ListIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@router.get("/lists")
def my_lists(db: Session = Depends(get_db), user: CurrentUser = Depends(require("read"))):
    lists = db.scalars(select(SavedList).where(SavedList.owner_id == user.id).order_by(SavedList.name)).all()
    tiers = get_tiers(db)
    out = []
    for lst in lists:
        ids = db.scalars(select(SavedListItem.creator_id).where(SavedListItem.list_id == lst.id)).all()
        creators = db.scalars(select(Creator).where(Creator.id.in_(ids)).options(
            selectinload(Creator.social_accounts), selectinload(Creator.contacts), selectinload(Creator.relationships),
            selectinload(Creator.metrics), selectinload(Creator.category))).all() if ids else []
        out.append({"id": lst.id, "name": lst.name, "creators": [creator_summary(c, tiers) for c in creators]})
    return out


@router.post("/lists", status_code=201)
def create_list(body: ListIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("read"))):
    lst = SavedList(name=body.name, owner_id=user.id)
    db.add(lst)
    db.commit()
    return {"id": lst.id, "name": lst.name}


@router.post("/lists/{list_id}/creators/{creator_id}", status_code=201)
def add_to_list(list_id: int, creator_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("read"))):
    lst = db.get(SavedList, list_id)
    if not lst or lst.owner_id != user.id:
        raise HTTPException(404, "List not found")
    get_or_404(db, Creator, creator_id)
    db.add(SavedListItem(list_id=list_id, creator_id=creator_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return {"ok": True}


@router.delete("/lists/{list_id}/creators/{creator_id}", status_code=204)
def remove_from_list(list_id: int, creator_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("read"))):
    lst = db.get(SavedList, list_id)
    if not lst or lst.owner_id != user.id:
        raise HTTPException(404, "List not found")
    item = db.scalar(select(SavedListItem).where(SavedListItem.list_id == list_id, SavedListItem.creator_id == creator_id))
    if item:
        db.delete(item)
        db.commit()
