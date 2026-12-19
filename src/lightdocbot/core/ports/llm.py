"""Port for obtaining a LangChain-compatible chat model."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from lightdocbot.core.enums import LlmMode


class ILlmProvider(ABC):
    """Creates chat models for local or cloud OpenAI-compatible endpoints."""

    @abstractmethod
    def mode(self) -> LlmMode:
        """Active LLM mode."""

    @abstractmethod
    def create_chat_model(self) -> Any:
        """Return a LangChain BaseChatModel instance."""

    @abstractmethod
    def describe(self) -> str:
        """Human-readable description of the active endpoint."""
