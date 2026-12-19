"""OpenAI-compatible chat model provider (local llama.cpp or cloud)."""

from __future__ import annotations

import logging
import os
from typing import Any

from langchain_openai import ChatOpenAI

from lightdocbot.core.enums import LlmMode
from lightdocbot.core.models.config import LlmEndpointSettings, LlmSettings
from lightdocbot.core.ports.llm import ILlmProvider

logger = logging.getLogger(__name__)


def normalize_openai_compatible_base_url(base_url: str) -> str:
    """Ensure the client talks to ``.../v1`` (OpenAI-compatible root)."""
    cleaned = base_url.rstrip("/")
    if cleaned.endswith("/v1"):
        return cleaned
    return f"{cleaned}/v1"


class OpenAiCompatibleProvider(ILlmProvider):
    """Adapter that builds a ChatOpenAI client against any OpenAI-compatible API."""

    def __init__(
        self,
        *,
        mode: LlmMode,
        endpoint: LlmEndpointSettings,
        temperature: float = 0.2,
        max_tokens: int = 512,
    ) -> None:
        self._mode = mode
        self._endpoint = endpoint.model_copy(
            update={"base_url": normalize_openai_compatible_base_url(endpoint.base_url)}
        )
        self._temperature = temperature
        self._max_tokens = max_tokens

    def mode(self) -> LlmMode:
        return self._mode

    def create_chat_model(self) -> Any:
        api_key = self._resolve_api_key()
        base_url = self._endpoint.base_url
        logger.info(
            "Creating chat model mode=%s model=%s base_url=%s max_tokens=%s",
            self._mode.value,
            self._endpoint.model,
            base_url,
            self._max_tokens,
        )
        extra_body: dict = dict(self._endpoint.extra_body or {})
        if self._endpoint.disable_thinking:
            # llama.cpp + Qwen-style thinking models honor this chat template flag.
            template_kwargs = dict(extra_body.get("chat_template_kwargs") or {})
            template_kwargs.setdefault("enable_thinking", False)
            extra_body["chat_template_kwargs"] = template_kwargs

        kwargs: dict = {
            "model": self._endpoint.model,
            "api_key": api_key,
            "base_url": base_url,
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
        }
        if extra_body:
            kwargs["extra_body"] = extra_body
        return ChatOpenAI(**kwargs)

    def describe(self) -> str:
        return (
            f"{self._mode.value} OpenAI-compatible "
            f"model={self._endpoint.model} base_url={self._endpoint.base_url}"
        )

    def _resolve_api_key(self) -> str:
        # Prefer environment variables — never require secrets in committed YAML.
        if self._endpoint.api_key_env:
            value = os.environ.get(self._endpoint.api_key_env)
            if value:
                return value
            if self._mode is LlmMode.CLOUD:
                raise RuntimeError(
                    f"Cloud LLM requires environment variable {self._endpoint.api_key_env}"
                )
        if self._endpoint.api_key:
            return self._endpoint.api_key
        # llama.cpp often ignores the key; provide a non-secret placeholder.
        return "local-unused"


class LlmProviderFromSettings:
    """Helper used by the factory to pick local vs cloud endpoint."""

    @staticmethod
    def build(settings: LlmSettings, mode_override: LlmMode | None = None) -> ILlmProvider:
        mode = mode_override or settings.mode
        endpoint = settings.local if mode is LlmMode.LOCAL else settings.cloud
        return OpenAiCompatibleProvider(
            mode=mode,
            endpoint=endpoint,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
        )
