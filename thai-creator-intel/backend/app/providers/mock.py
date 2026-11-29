"""Mock provider for development. Every record it returns is FICTIONAL and labelled 'mock'."""
from .base import CreatorDataProvider, ProviderCreator, SearchQuery

_MOCK_POOL = [
    ProviderCreator("instagram", "mock_isan_streetfood", "[MOCK] Isan Street Food Diary", "Fictional test creator.",
                    "https://example.com/mock/mock_isan_streetfood", None, 4_200, 610, 6.1,
                    "Khon Kaen", "th", "Food and beverages", "mock"),
    ProviderCreator("instagram", "mock_phuket_divelog", "[MOCK] Phuket Dive Log", "Fictional test creator.",
                    "https://example.com/mock/mock_phuket_divelog", None, 38_500, 900, 3.9,
                    "Phuket", "th,en", "Travel", "mock"),
    ProviderCreator("tiktok", "mock_bkk_techreview", "[MOCK] BKK Tech Review", "Fictional test creator.",
                    "https://example.com/mock/mock_bkk_techreview", None, 245_000, 120, 2.7,
                    "Bangkok", "th", "Technology", "mock"),
    ProviderCreator("youtube", "mock_chiangmai_slowlife", "[MOCK] Chiang Mai Slow Life", "Fictional test creator.",
                    "https://example.com/mock/mock_chiangmai_slowlife", None, 720_000, None, 1.8,
                    "Chiang Mai", "th,en", "Lifestyle", "mock"),
]


class MockProvider(CreatorDataProvider):
    name = "mock"
    display_name = "Mock provider (development only)"
    website = "https://example.com"
    requires_paid_plan = False

    def evaluation(self) -> dict:
        ev = super().evaluation()
        ev["following_lists_available"] = {"status": "verified", "answer": "No — mock data only",
                                           "source": "This code"}
        ev["pricing"] = {"status": "verified", "answer": "Free", "source": "This code"}
        return ev

    def is_configured(self) -> bool:
        return True

    def search_creators(self, query: SearchQuery) -> list[ProviderCreator]:
        out = []
        for c in _MOCK_POOL:
            if query.platform and c.platform != query.platform:
                continue
            if query.keyword and query.keyword.lower() not in f"{c.username} {c.display_name} {c.category}".lower():
                continue
            if query.location and (c.location or "").lower() != query.location.lower():
                continue
            if query.min_followers is not None and (c.follower_count or 0) < query.min_followers:
                continue
            if query.max_followers is not None and (c.follower_count or 0) > query.max_followers:
                continue
            out.append(c)
        return out[: query.limit]

    def get_profile(self, platform: str, username: str) -> ProviderCreator | None:
        return next((c for c in _MOCK_POOL if c.platform == platform and c.username == username), None)

    def recent_posts(self, platform: str, username: str, limit: int = 12) -> list[dict]:
        """Fictional posts so the scan feature can be tried in development."""
        base = f"https://example.com/mock/{platform}/{username}/post"
        return [
            {"url": f"{base}/1", "text": "Morning brew ☕ thank you @mock_brand_1 for the gifted beans! #gifted", "posted_at": "2026-11-20"},
            {"url": f"{base}/2", "text": "Paid partnership with Siam Glow Skincare — my skin routine #ad @mock_brand_0", "posted_at": "2026-11-18"},
            {"url": f"{base}/3", "text": "Weekend in Krabi with @someunknownresort and @mock_model_agency", "posted_at": "2026-11-15"},
        ][:limit]
