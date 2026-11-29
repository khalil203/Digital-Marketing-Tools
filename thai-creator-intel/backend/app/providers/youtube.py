"""YouTube Data API v3 provider — official Google API, public channel data.

Enable: create a key in Google Cloud Console (APIs & Services -> enable "YouTube Data API v3"
-> Credentials -> API key), put it in YOUTUBE_API_KEY, then approve the provider in
Data Providers. Free daily quota; search costs far more quota than channel lookups.

Policy note: YouTube API data must be refreshed or deleted periodically — the platform's
refresh job (Phase 7) re-syncs YouTube accounts so stored statistics never go stale.
"""
import httpx

from ..config import get_settings
from .base import CreatorDataProvider, ProviderCreator, ProviderNotConfigured, SearchQuery

API = "https://www.googleapis.com/youtube/v3"


def _int(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


class YouTubeProvider(CreatorDataProvider):
    name = "youtube"
    display_name = "YouTube Data API v3 (official)"
    website = "https://developers.google.com/youtube/v3"
    requires_paid_plan = False
    env_key = "YOUTUBE_API_KEY"

    def __init__(self, client: httpx.Client | None = None):
        self._client = client

    def credentials_present(self) -> bool:
        return bool(get_settings().youtube_api_key)

    def is_configured(self) -> bool:
        return self.credentials_present()

    def evaluation(self) -> dict:
        ev = super().evaluation()
        src = "https://developers.google.com/youtube/v3/docs"
        ev["exact_api_endpoints"] = {"status": "verified", "answer": "GET /youtube/v3/search (type=channel), GET /youtube/v3/channels", "source": src}
        ev["fields_returned"] = {"status": "verified", "answer": "snippet (title, description, customUrl, country, thumbnails), statistics (subscriberCount unless hidden, viewCount, videoCount)", "source": src}
        ev["following_lists_available"] = {"status": "verified", "answer": "No — subscriptions of a channel are only listed if that channel made them public; not used.", "source": src}
        ev["public_or_consented_data"] = {"status": "verified", "answer": "Public channel data via API key", "source": src}
        ev["minimum_follower_threshold"] = {"status": "verified", "answer": "None — any public channel, including nano", "source": src}
        ev["pricing"] = {"status": "verified", "answer": "Free within daily quota", "source": "https://developers.google.com/youtube/v3/getting-started#quota"}
        ev["rate_limits"] = {"status": "verified", "answer": "Daily quota units; search costs much more than channels.list", "source": "https://developers.google.com/youtube/v3/getting-started#quota"}
        ev["data_retention_rules"] = {"status": "unverified", "answer": "Developer Policies limit how long API data may be stored without refreshing — confirm current wording before go-live", "source": "https://developers.google.com/youtube/terms/developer-policies"}
        return ev

    def _get(self, path: str, params: dict) -> dict:
        key = get_settings().youtube_api_key
        if not key:
            raise ProviderNotConfigured("YOUTUBE_API_KEY is not set.")
        client = self._client or httpx.Client(timeout=15)
        r = client.get(f"{API}/{path}", params=params | {"key": key})
        if r.status_code != 200:
            raise ProviderNotConfigured(f"YouTube API error {r.status_code}: {r.text[:200]}")
        return r.json()

    def _channels(self, ids: list[str]) -> list[ProviderCreator]:
        if not ids:
            return []
        data = self._get("channels", {"part": "snippet,statistics", "id": ",".join(ids[:50])})
        out = []
        for ch in data.get("items", []):
            sn, st = ch.get("snippet", {}), ch.get("statistics", {})
            handle = (sn.get("customUrl") or ch["id"]).lstrip("@")
            out.append(ProviderCreator(
                platform="youtube", username=handle, display_name=sn.get("title"),
                biography=(sn.get("description") or "")[:2000],
                profile_url=f"https://www.youtube.com/{'@' + handle if sn.get('customUrl') else 'channel/' + ch['id']}",
                profile_picture_url=((sn.get("thumbnails") or {}).get("default") or {}).get("url"),
                follower_count=None if st.get("hiddenSubscriberCount") else _int(st.get("subscriberCount")),
                location=sn.get("country"), language=sn.get("defaultLanguage"),
                data_label="verified", raw={"channel_id": ch["id"], "view_count": _int(st.get("viewCount")),
                                            "video_count": _int(st.get("videoCount"))},
            ))
        return out

    def search_creators(self, query: SearchQuery) -> list[ProviderCreator]:
        params = {"part": "snippet", "type": "channel", "maxResults": min(query.limit, 50), "regionCode": "TH",
                  "q": " ".join(filter(None, [query.keyword, query.location, query.category])) or "Thailand"}
        found = self._get("search", params)
        ids = [i["snippet"]["channelId"] for i in found.get("items", []) if i.get("snippet", {}).get("channelId")]
        res = self._channels(ids)
        if query.min_followers is not None:
            res = [r for r in res if (r.follower_count or 0) >= query.min_followers]
        if query.max_followers is not None:
            res = [r for r in res if (r.follower_count or 0) <= query.max_followers]
        return res

    def get_profile(self, platform: str, username: str) -> ProviderCreator | None:
        if platform != "youtube":
            return None
        if username.startswith("UC") and len(username) == 24:
            res = self._channels([username])
        else:
            data = self._get("channels", {"part": "snippet,statistics", "forHandle": "@" + username.lstrip("@")})
            res = self._channels([i["id"] for i in data.get("items", [])])
        return res[0] if res else None

    def recent_posts(self, platform: str, username: str, limit: int = 12) -> list[dict]:
        if platform != "youtube":
            return []
        p = self.get_profile(platform, username)
        if not p:
            return []
        ch = self._get("channels", {"part": "contentDetails", "id": p.raw["channel_id"]})
        items = ch.get("items") or []
        if not items:
            return []
        uploads = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        data = self._get("playlistItems", {"part": "snippet", "playlistId": uploads, "maxResults": min(limit, 50)})
        out = []
        for it in data.get("items", []):
            sn = it.get("snippet", {})
            vid = (sn.get("resourceId") or {}).get("videoId")
            if vid:
                out.append({"url": f"https://www.youtube.com/watch?v={vid}",
                            "text": f"{sn.get('title', '')}\n{sn.get('description', '')}", "posted_at": sn.get("publishedAt")})
        return out
