"""Real providers — DISABLED placeholders until Phase 3 evaluation and your approval.

No endpoints, fields or capabilities are assumed here. Each provider's evaluation
checklist starts as 'unverified' and must be filled in from the provider's official
documentation and contract, with the source recorded, before any integration is written.
"""
import os

from .base import CreatorDataProvider, ProviderCreator, ProviderNotConfigured, SearchQuery


class _NotYetIntegrated(CreatorDataProvider):
    env_key: str = ""

    def is_configured(self) -> bool:
        # Even with a key present, the integration code is not written until the provider is approved.
        return False

    def credentials_present(self) -> bool:
        return bool(self.env_key and os.environ.get(self.env_key))

    def search_creators(self, query: SearchQuery) -> list[ProviderCreator]:
        raise ProviderNotConfigured(f"{self.display_name} is not integrated yet (Phase 3, needs approval).")

    def get_profile(self, platform: str, username: str) -> ProviderCreator | None:
        raise ProviderNotConfigured(f"{self.display_name} is not integrated yet (Phase 3, needs approval).")


class ModashProvider(_NotYetIntegrated):
    name, display_name, website, env_key = "modash", "Modash", "https://www.modash.io", "MODASH_API_KEY"


class HypeAuditorProvider(_NotYetIntegrated):
    name, display_name, website, env_key = "hypeauditor", "HypeAuditor", "https://hypeauditor.com", "HYPEAUDITOR_API_KEY"


class PhylloProvider(_NotYetIntegrated):
    name, display_name, website, env_key = "phyllo", "Phyllo", "https://www.getphyllo.com", "PHYLLO_CLIENT_ID"


class TikTokProvider(_NotYetIntegrated):
    """TikTok's official APIs are restricted (research access / creator-authorized login).
    Evaluate eligibility and terms before any integration. No scraping."""
    name, display_name, website, env_key = "tiktok", "TikTok (official APIs — eligibility to evaluate)", "https://developers.tiktok.com", "TIKTOK_CLIENT_KEY"
    requires_paid_plan = False
