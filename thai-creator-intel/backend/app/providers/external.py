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


class MetaInstagramProvider(_NotYetIntegrated):
    name, display_name, website = "meta_instagram", "Meta / Instagram Graph API", "https://developers.facebook.com"
    env_key = "META_APP_ID"
    requires_paid_plan = False

    def evaluation(self) -> dict:
        ev = super().evaluation()
        # Stated as a design constraint in the project brief; to be re-confirmed against
        # Meta's current documentation during Phase 3.
        ev["following_lists_available"] = {
            "status": "assumed_no",
            "answer": "Do not assume a following list is available. Business Discovery / follows_count "
                      "give a COUNT, not the list of followed accounts.",
            "source": "Project brief constraint — confirm with Meta docs in Phase 3",
        }
        return ev
