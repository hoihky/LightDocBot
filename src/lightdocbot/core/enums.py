"""Shared enumerations for LightDocBot."""

from __future__ import annotations

from enum import Enum


class Language(str, Enum):
    """Supported source languages for v1."""

    PYTHON = "python"
    CSHARP = "csharp"
    CPP = "cpp"
    UNKNOWN = "unknown"


class LlmMode(str, Enum):
    """Which LLM backend to use for narrative generation."""

    LOCAL = "local"
    CLOUD = "cloud"


class SymbolKind(str, Enum):
    """Kinds of API symbols extracted from source."""

    MODULE = "module"
    NAMESPACE = "namespace"
    CLASS = "class"
    INTERFACE = "interface"
    STRUCT = "struct"
    ENUM = "enum"
    FUNCTION = "function"
    METHOD = "method"
    PROPERTY = "property"
    FIELD = "field"
    CONSTRUCTOR = "constructor"


class JobStatus(str, Enum):
    """Lifecycle status for a documentation job."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PageKind(str, Enum):
    """Kinds of planned Markdown pages."""

    INDEX = "index"
    LANGUAGE = "language"
    MODULE = "module"
    TYPE = "type"


class WriterMode(str, Enum):
    """How the LLM writer uses context.

    ``compact`` — one small prompt per page (fits local/small context models).
    ``deep`` — deepagents multi-tool loop (needs a larger context window).
    """

    COMPACT = "compact"
    DEEP = "deep"
