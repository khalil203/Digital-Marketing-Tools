"""Phase 7: team management, billing, scheduled jobs, profile claiming and the creator
consent portal (PDPA data-subject rights)."""
import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, billing
from .. import constants as C
from ..auth import CurrentUser, get_current_user, require
from ..config import get_settings
from ..database import get_db
from ..models import (AppSetting, AppUser, AuditLog, BillingPlan, BrandRelationship, ConsentRecord, Creator,
                      CreatorSubmission, ProfileClaim, RefreshRun, ResearchFinding, SocialAccount, UserInvitation, utcnow)
from ..providers.base import ProviderNotConfigured
from ..providers.registry import get_provider
from ..services import creator_detail, get_or_404, relationship_out
from ..tiers import get_tiers

router = APIRouter(prefix="/api", tags=["team, billing, jobs, creator portal"])


# ---------------------------------------------------------------- team management

class InviteIn(BaseModel):
    email: EmailStr
    role: Literal["super_admin", "researcher", "marketing_manager", "viewer", "creator"]


@router.get("/team")
def team(db: Session = Depends(get_db), _: CurrentUser = Depends(require("admin"))):
    users = db.scalars(select(AppUser).order_by(AppUser.email)).all()
    invites = db.scalars(select(UserInvitation).where(UserInvitation.accepted_at.is_(None))).all()
    return {"users": [{"id": u.id, "email": u.email, "role": u.role, "is_active": u.is_active, "creator_id": u.creator_id}
                      for u in users],
            "invitations": [{"id": i.id, "email": i.email, "role": i.role, "created_at": i.created_at} for i in invites],
            "seat_limit": (billing.current_plan(db).limits or {}).get("seats")}


@router.post("/team/invitations", status_code=201)
def invite(body: InviteIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    email = body.email.lower()
    if db.scalar(select(AppUser).where(AppUser.email == email)):
        raise HTTPException(409, "That person already has access")
    seats = (billing.current_plan(db).limits or {}).get("seats")
    if get_settings().billing_enforced and seats is not None:
        used = len(db.scalars(select(AppUser.id).where(AppUser.is_active.is_(True), AppUser.role != "creator")).all())
        if used >= seats:
            raise HTTPException(402, f"Your plan allows {seats} seats.")
    inv = db.scalar(select(UserInvitation).where(UserInvitation.email == email)) or UserInvitation(email=email, invited_by=user.id, role=body.role)
    inv.role = body.role
    db.add(inv)
    audit.log(db, user, "invite", "user", email, {"role": body.role})
    db.commit()
    return {"email": email, "role": body.role,
            "next_step": "Ask them to sign up / sign in on the dashboard with this email. Their role is applied automatically."}


class UserUpdate(BaseModel):
    role: Literal["super_admin", "researcher", "marketing_manager", "viewer", "creator"] | None = None
    is_active: bool | None = None


@router.patch("/team/users/{uid}")
def update_user(uid: str, body: UserUpdate, db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    u = get_or_404(db, AppUser, uid)
    if uid == user.id and (body.role not in (None, "super_admin") or body.is_active is False):
        raise HTTPException(422, "You cannot remove your own Super Admin access.")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(u, k, v)
    audit.log(db, user, "update", "user", uid, body.model_dump(exclude_unset=True))
    db.commit()
    return {"id": u.id, "role": u.role, "is_active": u.is_active}


@router.delete("/team/invitations/{iid}", status_code=204)
def cancel_invite(iid: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    inv = get_or_404(db, UserInvitation, iid)
    db.delete(inv)
    audit.log(db, user, "cancel_invite", "user", inv.email)
    db.commit()


# ---------------------------------------------------------------- billing (architecture only)

@router.get("/billing")
def billing_overview(db: Session = Depends(get_db), _: CurrentUser = Depends(require("read"))):
    plan = billing.current_plan(db)
    db.commit()
    plans = db.scalars(select(BillingPlan).where(BillingPlan.is_active.is_(True)).order_by(BillingPlan.monthly_price_thb)).all()
    return {"current_plan": plan.code, "enforced": get_settings().billing_enforced, "period": billing.period(),
            "usage": billing.usage(db), "limits": plan.limits,
            "plans": [{"code": p.code, "name": p.name, "monthly_price_thb": float(p.monthly_price_thb), "limits": p.limits} for p in plans],
            "payment_provider": None,
            "note": "No payment provider is connected. Changing plan here only changes limits."}


class PlanIn(BaseModel):
    code: str


@router.put("/billing/plan")
def set_plan(body: PlanIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    billing.ensure_plans(db)
    if not db.scalar(select(BillingPlan).where(BillingPlan.code == body.code)):
        raise HTTPException(404, "Unknown plan")
    row = db.get(AppSetting, "billing_plan") or AppSetting(key="billing_plan", value={})
    row.value = {"code": body.code}
    db.add(row)
    audit.log(db, user, "set_plan", "billing", body.code)
    db.commit()
    return {"current_plan": body.code}


# ---------------------------------------------------------------- scheduled jobs (refresh + retention)

def run_jobs(db: Session) -> dict:
    s = get_settings()
    now = utcnow()
    run = RefreshRun(kind="scheduled", status="running")
    db.add(run)
    db.flush()
    summary = {"refreshed": 0, "refresh_errors": 0, "expired_relationships": 0, "purged_submissions": 0,
               "purged_findings": 0, "consents_expired": 0}

    # 1) Refresh accounts from approved official providers (keeps API data fresh as their terms require).
    from .providers import provider_usable
    stale = db.scalars(select(SocialAccount).where(SocialAccount.provider_source.in_(["youtube", "meta_instagram"]),
                                                   (SocialAccount.last_synced_at.is_(None)) |
                                                   (SocialAccount.last_synced_at < now - timedelta(days=7)))
                       .limit(200)).all()
    for acc in stale:
        ok, _ = provider_usable(db, acc.provider_source)
        if not ok:
            continue
        try:
            p = get_provider(acc.provider_source).get_profile(acc.platform, acc.username)
        except ProviderNotConfigured:
            summary["refresh_errors"] += 1
            continue
        if p:
            acc.follower_count, acc.following_count, acc.last_synced_at = p.follower_count, p.following_count, now
            summary["refreshed"] += 1

    # 1b) Daily scan of recent public posts for creators on approved official providers.
    from ..scan import scan_creator
    summary["creators_scanned"] = summary["scan_findings"] = 0
    ids = {a.creator_id for a in db.scalars(select(SocialAccount).where(
        SocialAccount.provider_source.in_(["youtube", "meta_instagram"]))).all()}
    for cid in list(ids)[:100]:
        c = db.get(Creator, cid)
        if c:
            r = scan_creator(db, c, "daily-job")
            summary["creators_scanned"] += 1
            summary["scan_findings"] += r["findings_created"]

    # 2) Retention / data minimisation.
    cutoff = now - timedelta(days=s.retention_unverified_days)
    for r in db.scalars(select(BrandRelationship).where(BrandRelationship.verification_status.in_(["needs_review", "unverified"]),
                                                        BrandRelationship.discovered_at < cutoff)).all():
        r.verification_status = "expired"
        summary["expired_relationships"] += 1
    old = now - timedelta(days=90)
    for sub in db.scalars(select(CreatorSubmission).where(CreatorSubmission.status == "rejected", CreatorSubmission.created_at < old)).all():
        db.delete(sub)
        summary["purged_submissions"] += 1
    for f in db.scalars(select(ResearchFinding).where(ResearchFinding.status == "rejected", ResearchFinding.fetched_at < old)).all():
        db.delete(f)
        summary["purged_findings"] += 1
    for cr in db.scalars(select(ConsentRecord).where(ConsentRecord.expiry_date.is_not(None), ConsentRecord.expiry_date < now,
                                                     ConsentRecord.withdrawal_date.is_(None))).all():
        cr.withdrawal_date = now  # expired consent is treated as withdrawn
        summary["consents_expired"] += 1
        _apply_withdrawal(db, cr.creator_id)

    run.status, run.finished_at, run.summary = "ok", utcnow(), summary
    db.commit()
    return summary


@router.post("/jobs/run")
def run_jobs_endpoint(x_cron_secret: str | None = Header(default=None), authorization: str | None = Header(default=None),
                      db: Session = Depends(get_db)):
    """Called daily by the Render cron job (X-Cron-Secret header), or manually by a Super Admin."""
    s = get_settings()
    if not (s.cron_secret and x_cron_secret and secrets.compare_digest(x_cron_secret, s.cron_secret)):
        user = get_current_user(authorization, db)
        if not user.can("admin"):
            raise HTTPException(403, "Admins only")
    return run_jobs(db)


@router.get("/jobs/runs")
def job_runs(db: Session = Depends(get_db), _: CurrentUser = Depends(require("admin"))):
    rows = db.scalars(select(RefreshRun).order_by(RefreshRun.started_at.desc()).limit(20)).all()
    return [{"id": r.id, "kind": r.kind, "status": r.status, "started_at": r.started_at, "finished_at": r.finished_at,
             "summary": r.summary} for r in rows]


# ---------------------------------------------------------------- profile claiming

class ClaimIn(BaseModel):
    creator_id: int
    social_account_id: int


@router.post("/claims", status_code=201)
def start_claim(body: ClaimIn, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    acc = get_or_404(db, SocialAccount, body.social_account_id)
    if acc.creator_id != body.creator_id:
        raise HTTPException(422, "That account does not belong to this creator")
    code = "TCI-" + secrets.token_hex(3).upper()
    claim = ProfileClaim(creator_id=body.creator_id, user_id=user.id, social_account_id=acc.id, verification_code=code)
    db.add(claim)
    audit.log(db, user, "claim_start", "creator", body.creator_id)
    db.commit()
    return {"claim_id": claim.id, "verification_code": code,
            "instructions": f"Add {code} to the bio/description of your {acc.platform} account @{acc.username}, then "
                            "press 'Check'. You can remove it after verification."}


class MyClaimIn(BaseModel):
    platform: Literal["instagram", "tiktok", "youtube", "facebook", "x"]
    username: str = Field(min_length=1, max_length=100)


@router.post("/me/claim", status_code=201)
def claim_by_username(body: MyClaimIn, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    """Creator portal: find my account by platform + username and start a claim."""
    acc = db.scalar(select(SocialAccount).where(SocialAccount.platform == body.platform,
                                                SocialAccount.username == body.username.strip().lstrip("@")))
    if not acc:
        raise HTTPException(404, "We don't have that account yet. You can submit your profile at /submit.")
    return start_claim(ClaimIn(creator_id=acc.creator_id, social_account_id=acc.id), db, user)


@router.post("/claims/{claim_id}/check")
def check_claim(claim_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    """Automatic check via an approved official provider (bio contains the code). Otherwise an admin verifies manually."""
    claim = get_or_404(db, ProfileClaim, claim_id)
    if claim.user_id != user.id and not user.can("admin"):
        raise HTTPException(403, "Not your claim")
    acc = db.get(SocialAccount, claim.social_account_id)
    from .providers import provider_usable
    prov = {"youtube": "youtube", "instagram": "meta_instagram"}.get(acc.platform)
    if prov and provider_usable(db, prov)[0]:
        try:
            p = get_provider(prov).get_profile(acc.platform, acc.username)
        except ProviderNotConfigured:
            p = None
        if p and claim.verification_code in (p.biography or ""):
            return _verify_claim(db, claim, "automatic", user)
        return {"status": "pending", "message": "Code not found in the public bio yet. Changes can take a few minutes."}
    return {"status": "pending", "message": "Automatic check is not available for this platform — an administrator will verify it."}


@router.post("/claims/{claim_id}/approve")
def approve_claim(claim_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("admin"))):
    claim = get_or_404(db, ProfileClaim, claim_id)
    return _verify_claim(db, claim, "manual", user)


def _verify_claim(db: Session, claim: ProfileClaim, how: str, actor: CurrentUser) -> dict:
    claim.status, claim.verified_at, claim.verified_by = "verified", utcnow(), actor.id
    u = db.get(AppUser, claim.user_id)
    if u:
        u.creator_id = claim.creator_id
        if u.role == "viewer":
            u.role = "creator"
    audit.log(db, actor, "claim_verified", "creator", claim.creator_id, {"method": how})
    db.commit()
    return {"status": "verified", "creator_id": claim.creator_id}


@router.get("/claims")
def list_claims(status: str = "pending", db: Session = Depends(get_db), _: CurrentUser = Depends(require("admin"))):
    rows = db.scalars(select(ProfileClaim).where(ProfileClaim.status == status)).all()
    out = []
    for c in rows:
        acc = db.get(SocialAccount, c.social_account_id)
        u = db.get(AppUser, c.user_id)
        out.append({"id": c.id, "creator_id": c.creator_id, "user_email": u.email if u else c.user_id,
                    "platform": acc.platform, "username": acc.username, "profile_url": acc.profile_url,
                    "verification_code": c.verification_code, "created_at": c.created_at})
    return out


# ---------------------------------------------------------------- creator portal (PDPA rights)

def _my_creator(db: Session, user: CurrentUser) -> Creator:
    u = db.get(AppUser, user.id)
    if not u or not u.creator_id:
        raise HTTPException(404, "No creator profile is linked to your account yet. Claim your profile first.")
    return get_or_404(db, Creator, u.creator_id)


@router.get("/me/creator")
def my_profile(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    c = _my_creator(db, user)
    consents = db.scalars(select(ConsentRecord).where(ConsentRecord.creator_id == c.id)).all()
    return {"profile": creator_detail(c, get_tiers(db)),
            "relationships": [relationship_out(r) for r in c.relationships],
            "consents": [{"id": x.id, "scope": x.consent_scope, "date": x.consent_date, "expiry": x.expiry_date,
                          "withdrawn": x.withdrawal_date} for x in consents]}


@router.get("/me/creator/export")
def my_data_export(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    """PDPA right of access / portability: everything we hold about the creator, as JSON."""
    data = my_profile(db, user)
    audit.log(db, user, "dsr_access", "creator", data["profile"]["id"])
    db.commit()
    return data


CONSENT_SCOPES = ["profile_listing_and_brand_matching", "share_followed_brands", "share_audience_insights", "contact_for_campaigns"]


class ConsentIn(BaseModel):
    scope: Literal[tuple(CONSENT_SCOPES)]  # type: ignore[valid-type]
    action: Literal["grant", "withdraw"]


def _apply_withdrawal(db: Session, creator_id: int) -> None:
    """When follow-sharing consent ends, consent-based follow relationships are expired."""
    for r in db.scalars(select(BrandRelationship).where(BrandRelationship.creator_id == creator_id,
                                                        BrandRelationship.permission_status == "consented",
                                                        BrandRelationship.relationship_type == "follows")).all():
        r.verification_status = "expired"


@router.post("/me/consents")
def change_consent(body: ConsentIn, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    c = _my_creator(db, user)
    now = utcnow()
    if body.action == "grant":
        db.add(ConsentRecord(creator_id=c.id, consent_scope=body.scope, consent_date=now,
                             expiry_date=now + timedelta(days=730), source="claim", privacy_notice_version="2026-11"))
    else:
        for x in db.scalars(select(ConsentRecord).where(ConsentRecord.creator_id == c.id, ConsentRecord.consent_scope == body.scope,
                                                        ConsentRecord.withdrawal_date.is_(None))).all():
            x.withdrawal_date = now
        if body.scope == "share_followed_brands":
            _apply_withdrawal(db, c.id)
    audit.log(db, user, f"consent_{body.action}", "creator", c.id, {"scope": body.scope})
    db.commit()
    return {"ok": True}


class DeletionRequest(BaseModel):
    confirm: bool = Field(description="Must be true")


@router.post("/me/creator/delete")
def delete_my_profile(body: DeletionRequest, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    """PDPA right to erasure: permanently deletes the creator profile and everything linked to it."""
    if not body.confirm:
        raise HTTPException(422, "Please confirm deletion")
    c = _my_creator(db, user)
    cid = c.id
    audit.log(db, user, "dsr_erasure", "creator", cid)
    db.delete(c)
    u = db.get(AppUser, user.id)
    if u:
        u.creator_id = None
    db.commit()
    return {"deleted": True, "creator_id": cid}


@router.get("/admin/dsr-log")
def dsr_log(db: Session = Depends(get_db), _: CurrentUser = Depends(require("admin"))):
    rows = db.scalars(select(AuditLog).where(AuditLog.action.in_(["dsr_access", "dsr_erasure", "consent_withdraw", "consent_grant"]))
                      .order_by(AuditLog.timestamp.desc()).limit(200)).all()
    return [{"action": r.action, "entity_id": r.entity_id, "user_id": r.user_id, "timestamp": r.timestamp, "details": r.details} for r in rows]


@router.get("/roles")
def roles(_: CurrentUser = Depends(require("read"))):
    from ..auth import PERMISSIONS
    return {r: sorted(p) for r, p in PERMISSIONS.items() if r in C.USER_ROLES}
