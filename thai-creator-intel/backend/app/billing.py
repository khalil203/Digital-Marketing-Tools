"""Billing architecture (Phase 7): plans, monthly usage counters, optional limit enforcement.
No payment provider is connected — nothing here charges money."""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AppSetting, BillingPlan, UsageCounter

DEFAULT_PLANS = [
    {"code": "free", "name": "Free", "monthly_price_thb": 0,
     "limits": {"seats": 2, "exports": 20, "ai_calls": 50, "research_fetches": 100}},
    {"code": "pro", "name": "Pro", "monthly_price_thb": 2990,
     "limits": {"seats": 5, "exports": 500, "ai_calls": 2000, "research_fetches": 3000}},
    {"code": "agency", "name": "Agency", "monthly_price_thb": 9900,
     "limits": {"seats": 25, "exports": None, "ai_calls": 20000, "research_fetches": 30000}},
]


def period() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def ensure_plans(db: Session) -> None:
    if not db.scalar(select(BillingPlan).limit(1)):
        for p in DEFAULT_PLANS:
            db.add(BillingPlan(**p))
        db.flush()


def current_plan(db: Session) -> BillingPlan:
    ensure_plans(db)
    setting = db.get(AppSetting, "billing_plan")
    code = (setting.value or {}).get("code", "free") if setting else "free"
    return db.scalar(select(BillingPlan).where(BillingPlan.code == code)) or db.scalar(
        select(BillingPlan).where(BillingPlan.code == "free"))


def usage(db: Session) -> dict[str, int]:
    rows = db.scalars(select(UsageCounter).where(UsageCounter.period == period())).all()
    return {r.feature: r.count for r in rows}


def consume(db: Session, feature: str, amount: int = 1) -> None:
    """Count usage; when BILLING_ENFORCED=true, refuse once the plan limit is reached."""
    row = db.scalar(select(UsageCounter).where(UsageCounter.period == period(), UsageCounter.feature == feature))
    if get_settings().billing_enforced:
        limit = (current_plan(db).limits or {}).get(feature)
        if limit is not None and (row.count if row else 0) + amount > limit:
            raise HTTPException(402, f"Monthly limit for {feature} reached on your plan ({limit}).")
    if row:
        row.count += amount
    else:
        db.add(UsageCounter(period=period(), feature=feature, count=amount))
