"""Central list of providers known to the platform."""
from .base import CreatorDataProvider
from .external import HypeAuditorProvider, MetaInstagramProvider, ModashProvider, PhylloProvider
from .mock import MockProvider

PROVIDERS: dict[str, CreatorDataProvider] = {
    p.name: p for p in [MockProvider(), MetaInstagramProvider(), ModashProvider(), HypeAuditorProvider(),
                        PhylloProvider()]
}


def get_provider(name: str) -> CreatorDataProvider | None:
    return PROVIDERS.get(name)
