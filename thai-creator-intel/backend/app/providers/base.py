"""The interface every data provider (Modash, HypeAuditor, Phyllo, Meta, mock...) must implement.

Adding a provider = write one class that implements these methods. Nothing else in the
platform needs to change. Until a provider is evaluated AND approved, it stays disabled.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class ProviderNotConfigured(Exception):
    """Raised when a provider has no approved credentials yet."""


@dataclass
class ProviderCreator:
    """A creator as returned by a provider, before it is saved to our database."""
    platform: str
    username: str
    display_name: str | None = None
    biography: str | None = None
    profile_url: str | None = None
    profile_picture_url: str | None = None
    follower_count: int | None = None
    following_count: int | None = None   # a COUNT only — not a list of followed accounts
    engagement_rate: float | None = None
    location: str | None = None
    language: str | None = None
    category: str | None = None
    data_label: str = "unverified"
    raw: dict = field(default_factory=dict)


@dataclass
class SearchQuery:
    keyword: str | None = None
    platform: str = "instagram"
    location: str | None = None
    min_followers: int | None = None
    max_followers: int | None = None
    category: str | None = None
    limit: int = 25


# The questions we must answer — with a source — before paying for any provider.
EVALUATION_CHECKLIST = [
    "exact_api_endpoints", "fields_returned", "following_lists_available", "public_or_consented_data",
    "thailand_coverage", "nano_influencer_coverage", "minimum_follower_threshold", "data_refresh_frequency",
    "commercial_usage_rights", "data_retention_rules", "rate_limits", "pricing", "contractual_restrictions",
]


class CreatorDataProvider(ABC):
    name: str
    display_name: str
    website: str
    requires_paid_plan: bool = True

    def evaluation(self) -> dict:
        """Facts we have verified about this provider. 'unverified' until checked against docs/contract."""
        return {item: {"status": "unverified", "answer": None, "source": None} for item in EVALUATION_CHECKLIST}

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def search_creators(self, query: SearchQuery) -> list[ProviderCreator]: ...

    @abstractmethod
    def get_profile(self, platform: str, username: str) -> ProviderCreator | None: ...

    def recent_posts(self, platform: str, username: str, limit: int = 12) -> list[dict]:
        """Recent PUBLIC posts as [{"url", "text", "posted_at"}]. Empty when the provider can't supply them."""
        return []
