"""Meta Instagram Graph API — Business Discovery (official).

What it CAN do: look up public data of another Instagram *professional* (business or
creator) account by username — followers_count, follows_count, media_count, biography,
website, recent media with like/comment counts.

What it CANNOT do (and this code never pretends it can):
  * search Instagram by keyword or location — there is no such endpoint;
  * read personal (non-professional) accounts;
  * return the LIST of accounts someone follows. follows_count is only a number.

Enable: you need your own Instagram professional account linked to a Facebook Page and a
Meta app with the instagram_basic permission. Put META_IG_USER_ID and META_ACCESS_TOKEN
in the backend .env, then approve the provider in Data Providers.
"""
import httpx

from ..config import get_settings
from .base import CreatorDataProvider, ProviderCreator, ProviderNotConfigured, SearchQuery

FIELDS = ("username,name,biography,website,profile_picture_url,followers_count,follows_count,media_count,"
          "media.limit(12){caption,like_count,comments_count,timestamp,permalink,media_type}")


class MetaInstagramProvider(CreatorDataProvider):
    name = "meta_instagram"
    display_name = "Meta / Instagram Graph API (Business Discovery)"
    website = "https://developers.facebook.com/docs/instagram-platform"
    requires_paid_plan = False
    env_key = "META_ACCESS_TOKEN"

    def __init__(self, client: httpx.Client | None = None):
        self._client = client

    def credentials_present(self) -> bool:
        s = get_settings()
        return bool(s.meta_access_token and s.meta_ig_user_id)

    def is_configured(self) -> bool:
        return self.credentials_present()

    def evaluation(self) -> dict:
        ev = super().evaluation()
        src = "https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/business_discovery"
        ev["exact_api_endpoints"] = {"status": "verified", "answer": "GET /{your-ig-user-id}?fields=business_discovery.username(X){...}", "source": src}
        ev["fields_returned"] = {"status": "verified", "answer": "followers_count, follows_count, media_count, biography, website, name, profile_picture_url, media", "source": src}
        ev["following_lists_available"] = {"status": "verified", "answer": "No. follows_count is a number only — never a list of followed accounts.", "source": src}
        ev["public_or_consented_data"] = {"status": "verified", "answer": "Public data of professional accounts only; personal accounts are not returned", "source": src}
        ev["nano_influencer_coverage"] = {"status": "verified", "answer": "Any professional account, no follower minimum — but you must already know the username (no keyword search)", "source": src}
        ev["pricing"] = {"status": "verified", "answer": "Free (Meta app + your own professional account)", "source": "https://developers.facebook.com/docs/instagram-platform"}
        ev["rate_limits"] = {"status": "unverified", "answer": "Business Use Case rate limits apply — confirm current numbers", "source": "https://developers.facebook.com/docs/graph-api/overview/rate-limiting"}
        return ev

    def _discover(self, username: str) -> dict | None:
        s = get_settings()
        if not self.credentials_present():
            raise ProviderNotConfigured("META_IG_USER_ID and META_ACCESS_TOKEN are not set.")
        client = self._client or httpx.Client(timeout=15)
        r = client.get(f"https://graph.facebook.com/{s.meta_graph_version}/{s.meta_ig_user_id}",
                       params={"fields": f"business_discovery.username({username}){{{FIELDS}}}",
                               "access_token": s.meta_access_token})
        if r.status_code != 200:
            err = (r.json().get("error") or {}).get("message", r.text[:200]) if r.headers.get("content-type", "").startswith("application/json") else r.text[:200]
            if "not found" in err.lower() or "cannot be found" in err.lower() or r.status_code == 400:
                return None  # not a professional account, or does not exist
            raise ProviderNotConfigured(f"Meta API error {r.status_code}: {err}")
        return r.json().get("business_discovery")

    def search_creators(self, query: SearchQuery) -> list[ProviderCreator]:
        # Business Discovery has no keyword search. A keyword that looks like a username is looked up directly.
        if not query.keyword or " " in query.keyword.strip():
            raise ProviderNotConfigured("Instagram's official API cannot search by keyword or location. "
                                        "Enter an exact Instagram username to look it up.")
        p = self.get_profile("instagram", query.keyword.strip().lstrip("@"))
        return [p] if p else []

    def get_profile(self, platform: str, username: str) -> ProviderCreator | None:
        if platform != "instagram":
            return None
        d = self._discover(username.lstrip("@"))
        if not d:
            return None
        media = (d.get("media") or {}).get("data", [])
        er = None
        if media and d.get("followers_count"):
            avg = sum((m.get("like_count") or 0) + (m.get("comments_count") or 0) for m in media) / len(media)
            er = round(avg / d["followers_count"] * 100, 2)
        return ProviderCreator(
            platform="instagram", username=d.get("username", username), display_name=d.get("name"),
            biography=d.get("biography"), profile_url=f"https://www.instagram.com/{d.get('username', username)}/",
            profile_picture_url=d.get("profile_picture_url"), follower_count=d.get("followers_count"),
            following_count=d.get("follows_count"), engagement_rate=er, data_label="verified",
            raw={"media_count": d.get("media_count"), "website": d.get("website"), "recent_media": media,
                 "engagement_basis": f"average likes+comments of last {len(media)} posts / followers"},
        )

    def recent_posts(self, platform: str, username: str, limit: int = 12) -> list[dict]:
        p = self.get_profile(platform, username)
        if not p:
            return []
        return [{"url": m.get("permalink"), "text": m.get("caption") or "", "posted_at": m.get("timestamp")}
                for m in (p.raw.get("recent_media") or [])[:limit] if m.get("permalink")]
