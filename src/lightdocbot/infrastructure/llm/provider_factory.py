"""Factory for LLM providers (local llama.cpp or cloud)."""

from __future__ import annotations

from lightdocbot.core.enums import LlmMode
from lightdocbot.core.models.config import LlmSettings
from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.infrastructure.llm.openai_compatible import LlmProviderFromSettings


class LlmProviderFactory:
    """Creates ``ILlmProvider`` instances from settings (Factory pattern)."""

    def __init__(self, settings: LlmSettings) -> None:
        self._settings = settings

    def create(self, mode: LlmMode | None = None) -> ILlmProvider:
        return LlmProviderFromSettings.build(self._settings, mode_override=mode)
