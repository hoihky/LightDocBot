from __future__ import annotations

from lightdocbot.core.enums import LlmMode
from lightdocbot.core.models.config import LlmSettings
from lightdocbot.infrastructure.llm.provider_factory import LlmProviderFactory


def test_factory_defaults_to_local() -> None:
    factory = LlmProviderFactory(LlmSettings())
    provider = factory.create()
    assert provider.mode() is LlmMode.LOCAL
    assert "local" in provider.describe()


def test_factory_cloud_override() -> None:
    factory = LlmProviderFactory(LlmSettings())
    provider = factory.create(LlmMode.CLOUD)
    assert provider.mode() is LlmMode.CLOUD
