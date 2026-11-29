"""Creator scan: refresh numbers and read recent PUBLIC posts through approved official APIs.

Brand @mentions, tags and sponsorship wording become PENDING research findings (with the post
link as source) — a human accepts them before they become relationships. Unknown @handles are
returned as "brands you may want to add". Following lists are never read: no official API
provides them.
"""
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Brand, BrandSocialAccount, Creator, CreatorMetric, ResearchFinding, utcnow
from .providers.base import ProviderNotConfigured
from .providers.registry import get_provider
from .research import find_brand_mentions

PLATFORM_PROVIDER = {"instagram": "meta_instagram", "youtube": "youtube"}
HANDLE = re.compile(r"(?<![\w.])@([A-Za-z0-9_.]{2,30})")


def _provider_for(db: Session, acc) -> str | None:
    from .routers.providers import provider_usable
    candidates = []
    if acc.provider_source == "mock":
        candidates.append("mock")
    if PLATFORM_PROVIDER.get(acc.platform):
        candidates.append(PLATFORM_PROVIDER[acc.platform])
    for name in candidates:
        if provider_usable(db, name)[0]:
            return name
    return None


def _brand_index(db: Session) -> tuple[list[dict], dict[str, int]]:
    brands = db.scalars(select(Brand)).all()
    names = [{"id": b.id, "names": [re.sub(r"\s*\[[^\]]*\]\s*$", "", b.brand_name)]} for b in brands]
    handles = {s.username.lower(): s.brand_id for s in db.scalars(select(BrandSocialAccount)).all()}
    return names, handles


def scan_creator(db: Session, creator: Creator, actor_id: str | None) -> dict:
    now = utcnow()
    brand_names, brand_handles = _brand_index(db)
    out = {"accounts": [], "posts_scanned": 0, "findings_created": 0, "unknown_handles": []}
    unknown: Counter = Counter()
    for acc in creator.social_accounts:
        name = _provider_for(db, acc)
        if not name:
            out["accounts"].append({"platform": acc.platform, "username": acc.username, "status": "no approved provider"})
            continue
        prov = get_provider(name)
        try:
            prof = prov.get_profile(acc.platform, acc.username)
            posts = prov.recent_posts(acc.platform, acc.username)
        except ProviderNotConfigured as e:
            out["accounts"].append({"platform": acc.platform, "username": acc.username, "status": str(e)[:120]})
            continue
        if prof and prof.follower_count is not None:
            acc.follower_count, acc.following_count, acc.last_synced_at = prof.follower_count, prof.following_count, now
            db.add(CreatorMetric(creator_id=creator.id, social_account_id=acc.id, followers=prof.follower_count,
                                 engagement_rate=prof.engagement_rate, data_source=name, data_label=prof.data_label))
        existing = {(f.source_url, f.brand_id) for f in db.scalars(select(ResearchFinding).where(
            ResearchFinding.creator_id == creator.id)).all()}
        for post in posts:
            out["posts_scanned"] += 1
            text = post["text"] or ""
            hits = {c["brand_id"]: c for c in find_brand_mentions(text, brand_names, window=300)}
            for h in HANDLE.findall(text):
                bid = brand_handles.get(h.lower())
                if bid and bid not in hits:
                    sig = find_brand_mentions(text.replace("@" + h, f"BRAND{bid}"), [{"id": bid, "names": [f"BRAND{bid}"]}], 300)
                    c = sig[0] if sig else {"suggested_type": "mentioned", "suggested_evidence_type": "tag_or_mention",
                                            "suggested_collaboration_kind": None, "signals": []}
                    hits[bid] = c | {"excerpt": text[:600], "signals": [f"tagged @{h}"] + c["signals"][1:]}
                elif not bid:
                    unknown[h.lower()] += 1
            for bid, c in hits.items():
                if (post["url"], bid) in existing:
                    continue
                db.add(ResearchFinding(source_url=post["url"], page_title=f"{acc.platform} post by @{acc.username}",
                                       creator_id=creator.id, brand_id=bid, suggested_type=c["suggested_type"],
                                       suggested_evidence_type=c["suggested_evidence_type"],
                                       suggested_collaboration_kind=c["suggested_collaboration_kind"],
                                       excerpt=c.get("excerpt") or text[:600], signals=c["signals"],
                                       method=f"scan:{name}", created_by=actor_id))
                existing.add((post["url"], bid))
                out["findings_created"] += 1
        out["accounts"].append({"platform": acc.platform, "username": acc.username, "status": "scanned",
                                "provider": name, "posts": len(posts)})
    out["unknown_handles"] = [{"handle": h, "count": n} for h, n in unknown.most_common(15)]
    return out
