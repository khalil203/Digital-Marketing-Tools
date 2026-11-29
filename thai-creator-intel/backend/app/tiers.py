"""Creator tiers are CALCULATED from the stored follower count — never stored.

Admins can change the thresholds (Settings -> tier thresholds) and every tier
updates instantly, because nothing was saved as "nano"/"micro" in the database.
"""
from sqlalchemy.orm import Session

from .models import AppSetting

TIER_SETTING_KEY = "tier_thresholds"

# Each tier: inclusive minimum, inclusive maximum (None = no upper limit).
DEFAULT_TIERS: list[dict] = [
    {"tier": "nano", "label": "Nano", "min": 1, "max": 10_000},
    {"tier": "micro", "label": "Micro", "min": 10_001, "max": 100_000},
    {"tier": "mid", "label": "Mid-tier", "min": 100_001, "max": 500_000},
    {"tier": "macro", "label": "Macro", "min": 500_001, "max": 1_000_000},
    {"tier": "mega", "label": "Mega", "min": 1_000_001, "max": None},
]


def validate_tiers(tiers: list[dict]) -> None:
    """Tiers must be in order, contiguous and non-overlapping."""
    if not tiers:
        raise ValueError("At least one tier is required.")
    prev_max = 0
    for i, t in enumerate(tiers):
        if not t.get("tier") or not t.get("label"):
            raise ValueError("Each tier needs 'tier' and 'label'.")
        if t["min"] != prev_max + 1:
            raise ValueError(f"Tier '{t['tier']}' must start at {prev_max + 1}.")
        last = i == len(tiers) - 1
        if t["max"] is None and not last:
            raise ValueError("Only the last tier can have no maximum.")
        if t["max"] is not None and t["max"] < t["min"]:
            raise ValueError(f"Tier '{t['tier']}' max is below its min.")
        if last and t["max"] is not None:
            raise ValueError("The last tier must have no maximum (max = null).")
        prev_max = t["max"] or 0


def get_tiers(db: Session) -> list[dict]:
    row = db.get(AppSetting, TIER_SETTING_KEY)
    if row and isinstance(row.value, dict) and row.value.get("tiers"):
        return row.value["tiers"]
    return DEFAULT_TIERS


def set_tiers(db: Session, tiers: list[dict]) -> list[dict]:
    validate_tiers(tiers)
    row = db.get(AppSetting, TIER_SETTING_KEY)
    if row:
        row.value = {"tiers": tiers}
    else:
        db.add(AppSetting(key=TIER_SETTING_KEY, value={"tiers": tiers}))
    db.commit()
    return tiers


def tier_for(followers: int | None, tiers: list[dict]) -> str | None:
    if not followers or followers < 1:
        return None
    for t in tiers:
        if followers >= t["min"] and (t["max"] is None or followers <= t["max"]):
            return t["tier"]
    return None


def range_for(tier: str, tiers: list[dict]) -> tuple[int, int | None]:
    for t in tiers:
        if t["tier"] == tier:
            return t["min"], t["max"]
    raise ValueError(f"Unknown tier '{tier}'. Valid: {[t['tier'] for t in tiers]}")
