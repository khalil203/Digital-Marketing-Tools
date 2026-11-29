"""Central list of providers known to the platform."""
from .base import CreatorDataProvider
from .external import HypeAuditorProvider, ModashProvider, PhylloProvider, TikTokProvider
from .meta import MetaInstagramProvider
from .mock import MockProvider
from .youtube import YouTubeProvider

PROVIDERS: dict[str, CreatorDataProvider] = {
    p.name: p for p in [MockProvider(), YouTubeProvider(), MetaInstagramProvider(), TikTokProvider(),
                        ModashProvider(), HypeAuditorProvider(), PhylloProvider()]
}


def get_provider(name: str) -> CreatorDataProvider | None:
    return PROVIDERS.get(name)
