"""Analytics & Reporting (Phase 5–7). Every number is computed from the database."""
from collections import Counter, defaultdict
from datetime import date, datetime, time, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import billing, exports
from ..auth import CurrentUser, require
from ..database import get_db
from ..models import Brand, BrandRelationship, Campaign, CampaignCreator, Creator, Outreach
from ..tiers import get_tiers, tier_for
from .intel import store_ai

router = APIRouter(prefix="/api/reports", tags=["reports"])

REPORTS = {
    "market": "Thailand influencer market overview",
    "province": "Influencers by province",
    "category": "Influencers by category",
    "platform": "Influencers by platform",
    "tier": "Influencers by follower tier",
    "collaborations": "Brand collaboration activity",
    "affinity": "Top brand-affinity opportunities",
    "growth": "Creator discovery growth (by month)",
    "campaigns": "Campaign performance",
}


def _dt(d: date | None, end=False):
    return datetime.combine(d, time.max if end else time.min, tzinfo=timezone.utc) if d else None


def _creators(db, f):
    stmt = select(Creator).where(Creator.is_active.is_(True)).options(
        selectinload(Creator.social_accounts), selectinload(Creator.category), selectinload(Creator.relationships))
    if f["date_from"]:
        stmt = stmt.where(Creator.created_at >= _dt(f["date_from"]))
    if f["date_to"]:
        stmt = stmt.where(Creator.created_at <= _dt(f["date_to"], True))
    if f["category_id"]:
        stmt = stmt.where(Creator.category_id == f["category_id"])
    if f["province"]:
        stmt = stmt.where(Creator.province == f["province"])
    rows = db.scalars(stmt).all()
    if f["platform"]:
        rows = [c for c in rows if any(a.platform == f["platform"] for a in c.social_accounts)]
    if f["brand_id"]:
        rows = [c for c in rows if any(r.brand_id == f["brand_id"] for r in c.relationships)]
    return rows


def build(db: Session, kind: str, f: dict) -> dict:
    tiers = get_tiers(db)
    cs = _creators(db, f)
    if kind in ("province", "category", "platform", "tier"):
        counter: Counter = Counter()
        followers: defaultdict = defaultdict(int)
        for c in cs:
            keys = {"province": [c.province or "Unknown"], "category": [c.category.name if c.category else "Uncategorised"],
                    "platform": sorted({a.platform for a in c.social_accounts}) or ["none"],
                    "tier": [tier_for(c.max_followers, tiers) or "unknown"]}[kind]
            for k in keys:
                counter[k] += 1
                followers[k] += c.max_followers
        rows = [[k, n, followers[k], round(followers[k] / n) if n else 0] for k, n in counter.most_common()]
        if kind == "province":
            region = {c.province: c.region for c in cs}
            rows = [[r[0], region.get(r[0]) or "—"] + r[1:] for r in rows]
            return {"headers": ["Province", "Region", "Creators", "Total followers", "Average followers"], "rows": rows}
        return {"headers": [kind.capitalize(), "Creators", "Total followers", "Average followers"], "rows": rows}

    if kind == "collaborations":
        stmt = select(BrandRelationship).where(BrandRelationship.relationship_type == "collaborated").options(
            selectinload(BrandRelationship.brand), selectinload(BrandRelationship.creator))
        if f["brand_id"]:
            stmt = stmt.where(BrandRelationship.brand_id == f["brand_id"])
        ids = {c.id for c in cs}
        rels = [r for r in db.scalars(stmt).all() if r.creator_id in ids]
        agg: dict = defaultdict(lambda: Counter())
        for r in rels:
            agg[r.brand.brand_name][r.verification_status] += 1
            agg[r.brand.brand_name][f"kind:{r.collaboration_kind}"] += 1
        rows = [[b, sum(v for k, v in c.items() if not k.startswith("kind:")), c["confirmed"], c["high_confidence"],
                 c["needs_review"] + c["unverified"],
                 ", ".join(f"{k[5:]}×{v}" for k, v in c.items() if k.startswith("kind:"))] for b, c in agg.items()]
        rows.sort(key=lambda r: -r[1])
        return {"headers": ["Brand", "Collaborations", "Confirmed", "High confidence", "Pending review", "Kinds"], "rows": rows}

    if kind == "affinity":
        from .intel import opportunities
        items = opportunities(min_score=20, limit=100, db=db, _=None)["items"]
        ids = {c.id for c in cs}
        rows = [[i["creator_name"], i["brand_name"], i["score"], "; ".join(r["reason"] for r in i["reasons"])]
                for i in items if i["creator_id"] in ids]
        return {"headers": ["Creator", "Brand (prediction)", "Score", "Reasons"], "rows": rows,
                "note": "Predictions — not confirmed relationships."}

    if kind == "growth":
        by_month = Counter(c.created_at.strftime("%Y-%m") for c in cs)
        total, rows = 0, []
        for m in sorted(by_month):
            total += by_month[m]
            rows.append([m, by_month[m], total])
        return {"headers": ["Month", "New creators", "Cumulative"], "rows": rows}

    if kind == "campaigns":
        rows = []
        for camp in db.scalars(select(Campaign).order_by(Campaign.created_at.desc())).all():
            if f["brand_id"] and camp.brand_id != f["brand_id"]:
                continue
            sl = db.scalars(select(CampaignCreator).where(CampaignCreator.campaign_id == camp.id)).all()
            outs = db.scalars(select(Outreach).where(Outreach.campaign_id == camp.id)).all()
            st = Counter(o.status for o in outs)
            scores = [s.matching_score for s in sl if s.matching_score is not None]
            rows.append([camp.campaign_name, camp.status, len(sl), round(sum(scores) / len(scores), 1) if scores else None,
                         st["contacted"] + st["replied"] + st["interested"] + st["negotiating"], st["confirmed"], st["declined"],
                         float(camp.budget) if camp.budget is not None else None])
        return {"headers": ["Campaign", "Status", "Shortlisted", "Avg match score", "In conversation", "Confirmed",
                            "Declined", "Budget (THB)"], "rows": rows}

    if kind == "market":
        rels = [r for c in cs for r in c.relationships]
        return {"headers": ["Metric", "Value"], "rows": [
            ["Creators", len(cs)],
            ["Brands", len(db.scalars(select(Brand.id)).all())],
            ["Total followers (max per creator)", sum(c.max_followers for c in cs)],
            ["Confirmed collaborations", sum(1 for r in rels if r.relationship_type == "collaborated" and r.verification_status == "confirmed")],
            ["Verified follows", sum(1 for r in rels if r.relationship_type == "follows" and r.verification_status in ("confirmed", "high_confidence"))],
            ["Wishlist statements", sum(1 for r in rels if r.relationship_type == "wishlist" and r.verification_status not in ("rejected", "expired"))],
            ["Mentions", sum(1 for r in rels if r.relationship_type == "mentioned" and r.verification_status not in ("rejected", "expired"))],
            ["Relationships pending review", sum(1 for r in rels if r.verification_status in ("needs_review", "unverified"))],
            ["Creators labelled mock", sum(1 for c in cs if c.data_label == "mock")],
        ], "by_region": dict(Counter(c.region or "Unknown" for c in cs)),
            "by_category": dict(Counter(c.category.name if c.category else "Uncategorised" for c in cs)),
            "by_tier": dict(Counter(tier_for(c.max_followers, tiers) or "unknown" for c in cs))}
    raise HTTPException(404, "Unknown report")


def _filters(date_from: date | None = None, date_to: date | None = None, category_id: int | None = None,
             province: str | None = None, platform: str | None = None, brand_id: int | None = None) -> dict:
    return dict(locals())


@router.get("")
def list_reports(_: CurrentUser = Depends(require("read"))):
    return [{"kind": k, "title": v} for k, v in REPORTS.items()]


@router.get("/{kind}")
def get_report(kind: str, f: dict = Depends(_filters), db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    if kind not in REPORTS:
        raise HTTPException(404, "Unknown report")
    return {"kind": kind, "title": REPORTS[kind], "filters": f, **build(db, kind, f)}


@router.get("/{kind}/export")
def export_report(kind: str, format: Literal["csv", "xlsx", "pdf"] = "xlsx", with_ai_summary: bool = False,
                  f: dict = Depends(_filters), db: Session = Depends(get_db), user: CurrentUser = Depends(require("reports"))):
    if kind not in REPORTS:
        raise HTTPException(404, "Unknown report")
    billing.consume(db, "exports")
    db.commit()
    r = build(db, kind, f)
    active = {k: str(v) for k, v in f.items() if v}
    blocks = [{"p": "Filters: " + (", ".join(f"{k}={v}" for k, v in active.items()) or "none")}]
    if r.get("note"):
        blocks.append({"note": r["note"]})
    if with_ai_summary and format == "pdf":
        market = build(db, "market", f)
        facts = {"totals": {"creators": market["rows"][0][1], "brands": market["rows"][1][1],
                            "confirmed_collaborations": market["rows"][3][1]},
                 "by_region": market["by_region"], "by_category": market["by_category"], "report_rows": r["rows"][:50],
                 "report_headers": r["headers"]}
        ai_res = store_ai(db, user, "report_narrative", "report", kind, facts)
        o = ai_res["output"]
        blocks += [{"note": f"Narrative: {ai_res['label']} ({ai_res['model']}). Table values come directly from the database."},
                   {"h": "Executive summary"}, {"p": o.get("executive_summary", "")},
                   {"h": "Observations"}, {"bullets": o.get("observations") or []},
                   {"h": "Recommendations"}, {"bullets": o.get("recommendations") or []}, {"h": "Data"}]
    return exports.export(format, f"report-{kind}", REPORTS[kind], r["headers"], r["rows"], blocks)
