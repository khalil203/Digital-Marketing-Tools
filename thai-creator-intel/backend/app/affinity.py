"""Brand Affinity Engine (Phase 4) — transparent, rule-based scoring.

Two strictly separate outputs:
  observed    : facts from evidence (collaborated / follows / mentioned / wishlist)
  predictions : brands that MAY be relevant, each with a score and the reasons behind
                every point. Predictions are never presented as relationships.

Weights are deliberately simple and visible so a human can check every number.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .models import Brand, BrandRelationship, Creator

ACTIVE = ("confirmed", "high_confidence", "needs_review", "unverified")
STRONG = ("confirmed", "high_confidence")

WEIGHTS = {
    "collaborated_same_brand": 35,     # proven working relationship with this brand
    "wishlist_same_brand": 25,         # creator explicitly wants this brand
    "verified_follow": 15,             # consented/licensed follow data only
    "mention_each": 5, "mention_cap": 15,
    "category_match": 20,              # creator category == brand category
    "collab_in_same_category": 10,     # creator worked with other brands in this category
    "thai_market": 5,                  # brand operates in Thailand and creator is in Thailand
}

MIN_PREDICTION_SCORE = 15

# Categories that are close enough to count as a partial match.
RELATED = {
    "Beauty": {"Skincare", "Cosmetics", "Fashion", "Health and wellness"},
    "Skincare": {"Beauty", "Cosmetics", "Health and wellness"},
    "Cosmetics": {"Beauty", "Skincare", "Fashion"},
    "Food and beverages": {"Restaurants", "E-commerce", "Lifestyle", "Travel"},
    "Restaurants": {"Food and beverages", "Travel", "Lifestyle"},
    "Travel": {"Hotels", "Tourism", "Lifestyle", "Restaurants", "Food and beverages"},
    "Hotels": {"Travel", "Tourism", "Luxury"},
    "Tourism": {"Travel", "Hotels"},
    "Fitness": {"Health and wellness", "Fashion", "Lifestyle"},
    "Health and wellness": {"Fitness", "Skincare", "Beauty"},
    "Technology": {"Electronics", "Gaming", "E-commerce"},
    "Electronics": {"Technology", "Gaming"},
    "Gaming": {"Technology", "Electronics", "Entertainment"},
    "Fashion": {"Beauty", "Luxury", "Lifestyle", "Retail"},
    "Lifestyle": {"Fashion", "Travel", "Food and beverages", "Fitness"},
    "Education": {"Technology", "Finance"},
}


def _cat(obj) -> str | None:
    return obj.category.name if getattr(obj, "category", None) else None


def score_pair(creator: Creator, brand: Brand, creator_rels: list[BrandRelationship]) -> dict:
    """Score one creator ↔ brand pair. Returns score (0–100) and reasons (each with points)."""
    reasons: list[dict] = []
    own = [r for r in creator_rels if r.brand_id == brand.id and r.verification_status in ACTIVE]

    def add(points: int, text: str, kind: str):
        reasons.append({"points": points, "reason": text, "basis": kind})

    if any(r.relationship_type == "collaborated" and r.verification_status in STRONG for r in own):
        add(WEIGHTS["collaborated_same_brand"], "Documented collaboration with this brand", "observed")
    if any(r.relationship_type == "wishlist" for r in own):
        add(WEIGHTS["wishlist_same_brand"], "Creator explicitly said they want to work with this brand", "observed")
    if any(r.relationship_type == "follows" and r.verification_status in STRONG for r in own):
        add(WEIGHTS["verified_follow"], "Verified follow (consented / licensed data)", "observed")
    mentions = sum(1 for r in own if r.relationship_type == "mentioned")
    if mentions:
        add(min(mentions * WEIGHTS["mention_each"], WEIGHTS["mention_cap"]), f"Mentioned this brand {mentions} time(s)", "observed")

    cc, bc = _cat(creator), _cat(brand)
    if cc and bc:
        if cc == bc:
            add(WEIGHTS["category_match"], f"Same category: {cc}", "inferred")
        elif bc in RELATED.get(cc, set()):
            add(WEIGHTS["category_match"] // 2, f"Related categories: creator {cc} ↔ brand {bc}", "inferred")

    if bc:
        other = {r.brand_id for r in creator_rels if r.relationship_type == "collaborated"
                 and r.verification_status in STRONG and r.brand_id != brand.id and _cat(r.brand) == bc}
        if other:
            add(WEIGHTS["collab_in_same_category"], f"Has collaborated with {len(other)} other {bc} brand(s)", "inferred")

    if creator.province and (brand.country or "").lower() in ("thailand", "th"):
        add(WEIGHTS["thai_market"], "Brand operates in Thailand; creator is Thailand-based", "inferred")

    return {"score": min(100, sum(r["points"] for r in reasons)), "reasons": reasons}


def creator_affinity(db: Session, creator_id: int, limit: int = 10) -> dict:
    creator = db.scalar(select(Creator).where(Creator.id == creator_id).options(
        selectinload(Creator.category), selectinload(Creator.relationships).selectinload(BrandRelationship.brand)
        .selectinload(Brand.category)))
    if not creator:
        return {}
    rels = [r for r in creator.relationships if r.verification_status in ACTIVE]
    observed = {t: [] for t in ("collaborated", "follows", "mentioned", "wishlist")}
    for r in rels:
        if r.relationship_type == "follows" and r.verification_status not in STRONG:
            continue  # unverified follows are never shown as follows
        observed[r.relationship_type].append({"brand_id": r.brand_id, "brand_name": r.brand.brand_name,
                                              "verification_status": r.verification_status,
                                              "collaboration_kind": r.collaboration_kind, "relationship_id": r.id})
    related_ids = {r.brand_id for r in rels}
    brands = db.scalars(select(Brand).options(selectinload(Brand.category))).all()
    predictions = []
    for b in brands:
        if b.id in related_ids:
            continue  # brands with observed relationships are shown as facts, not predictions
        s = score_pair(creator, b, rels)
        if s["score"] >= MIN_PREDICTION_SCORE:  # a lone "operates in Thailand" point is not a prospect
            predictions.append({"brand_id": b.id, "brand_name": b.brand_name, "category": _cat(b),
                                "data_label": b.data_label, **s, "type": "ai_prediction"})
    predictions.sort(key=lambda p: -p["score"])
    return {"creator_id": creator_id, "observed": observed, "predictions": predictions[:limit],
            "method": "rule-based v1", "weights": WEIGHTS,
            "disclaimer": "Predictions are suggestions for research, not confirmed relationships."}


def brand_prospects(db: Session, brand_id: int, limit: int = 15) -> list[dict]:
    """Creators who may suit a brand (for the brand page). Excludes creators already related."""
    brand = db.scalar(select(Brand).where(Brand.id == brand_id).options(selectinload(Brand.category)))
    if not brand:
        return []
    creators = db.scalars(select(Creator).where(Creator.is_active.is_(True)).options(
        selectinload(Creator.category), selectinload(Creator.social_accounts),
        selectinload(Creator.relationships).selectinload(BrandRelationship.brand).selectinload(Brand.category))).all()
    out = []
    for c in creators:
        rels = [r for r in c.relationships if r.verification_status in ACTIVE]
        if any(r.brand_id == brand_id for r in rels):
            continue
        s = score_pair(c, brand, rels)
        if s["score"] >= MIN_PREDICTION_SCORE:
            out.append({"creator_id": c.id, "creator_name": c.name, "category": _cat(c), "province": c.province,
                        "followers": c.max_followers, "data_label": c.data_label, **s, "type": "ai_prediction"})
    out.sort(key=lambda x: (-x["score"], -x["followers"]))
    return out[:limit]
