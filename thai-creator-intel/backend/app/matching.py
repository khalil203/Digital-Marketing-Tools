"""Campaign Matching Engine (Phase 5–6) — transparent 0–100 score with a line per factor.

Factors and maximum points:
  category 25 · location 20 · follower range 15 · engagement 15 · platform 10 · brand affinity 10 · budget fit 5
A factor with no data scores 0 and says "unknown" — it is never guessed.
"""
from .affinity import RELATED, score_pair
from .models import Brand, Campaign, Creator
from .tiers import tier_for

# Rough fee bands per post in THB by tier — an ESTIMATE used only for budget fit. Editable here.
EST_FEE_THB = {"nano": 3_000, "micro": 15_000, "mid": 50_000, "macro": 150_000, "mega": 400_000}


def _latest_er(c: Creator) -> float | None:
    primary = {a.id for a in c.social_accounts if a.is_primary}
    ms = [m for m in c.metrics if m.engagement_rate is not None]
    m = max(ms, key=lambda m: (m.social_account_id in primary, m.recorded_at, m.id), default=None)
    return m.engagement_rate if m else None


def match(campaign: Campaign, brand: Brand | None, c: Creator, tiers: list[dict], creator_rels) -> dict:
    parts = []

    def add(factor, pts, mx, why):
        parts.append({"factor": factor, "points": pts, "max": mx, "explanation": why})

    cc = c.category.name if c.category else None
    want = campaign.creator_category
    if not want:
        add("category", 12, 25, "Campaign has no category requirement (neutral)")
    elif cc == want:
        add("category", 25, 25, f"Creator category matches: {cc}")
    elif cc and want in RELATED.get(cc, set()):
        add("category", 12, 25, f"Related category: {cc} ↔ {want}")
    else:
        add("category", 0, 25, f"Creator category {cc or 'unknown'} ≠ {want}")

    loc = (campaign.location or "").strip().lower()
    if not loc or loc in ("thailand", "nationwide", "all"):
        add("location", 15 if c.province else 8, 20, "Nationwide campaign" + ("" if c.province else "; creator location unknown"))
    elif loc in {(c.province or "").lower(), (c.region or "").lower(), (c.city or "").lower()}:
        add("location", 20, 20, f"Creator is in {c.city or c.province} ({c.region})")
    else:
        add("location", 0, 20, f"Creator location {c.province or 'unknown'} does not match {campaign.location}")

    f = c.max_followers
    lo, hi = campaign.min_followers, campaign.max_followers
    if not f:
        add("followers", 0, 15, "Follower count unknown")
    elif (lo is None or f >= lo) and (hi is None or f <= hi):
        add("followers", 15, 15, f"{f:,} followers is within the requested range")
    else:
        add("followers", 0, 15, f"{f:,} followers is outside {lo or 0:,}–{hi:,}" if hi else f"{f:,} below minimum {lo:,}")

    er = _latest_er(c)
    if er is None:
        add("engagement", 0, 15, "Engagement unknown")
    else:
        pts = 15 if er >= 6 else 11 if er >= 3 else 7 if er >= 1.5 else 3
        add("engagement", pts, 15, f"Engagement {er}% (≥6% = 15, ≥3% = 11, ≥1.5% = 7)")

    plats = set(campaign.preferred_platforms or [])
    have = {a.platform for a in c.social_accounts}
    if not plats:
        add("platform", 5, 10, "No platform preference (neutral)")
    elif plats & have:
        add("platform", 10, 10, f"Active on {', '.join(sorted(plats & have))}")
    else:
        add("platform", 0, 10, f"Not on {', '.join(sorted(plats))}")

    if brand:
        aff = score_pair(c, brand, creator_rels)
        pts = round(aff["score"] / 10)
        add("brand_affinity", min(pts, 10), 10,
            "; ".join(r["reason"] for r in aff["reasons"]) or "No affinity signals with this brand")
    else:
        add("brand_affinity", 0, 10, "No brand linked to the campaign")

    tier = tier_for(f, tiers)
    if campaign.budget is None or not tier or tier not in EST_FEE_THB:
        add("budget", 0, 5, "Budget or tier unknown")
    else:
        fee = EST_FEE_THB[tier]
        ok = float(campaign.budget) >= fee
        add("budget", 5 if ok else 0, 5, f"Estimated fee for a {tier} creator ≈ ฿{fee:,} (ESTIMATE) vs budget ฿{float(campaign.budget):,.0f}")

    return {"score": sum(p["points"] for p in parts), "factors": parts, "tier": tier, "engagement_rate": er}
