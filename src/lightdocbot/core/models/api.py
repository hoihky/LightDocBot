"""Structured API model extracted from source (signatures, not prose)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from lightdocbot.core.enums import Language, SymbolKind


class ApiParameter(BaseModel):
    """A function or method parameter."""

    name: str
    type_name: str | None = None
    default_value: str | None = None
    is_optional: bool = False
    doc: str | None = None


class ApiProperty(BaseModel):
    """A property or field on a type."""

    name: str
    type_name: str | None = None
    kind: SymbolKind = SymbolKind.PROPERTY
    doc: str | None = None
    is_static: bool = False
    is_readonly: bool = False
    visibility: str = "public"
    line_number: int | None = None


class ApiFunction(BaseModel):
    """A free function, method, or constructor."""

    name: str
    kind: SymbolKind = SymbolKind.FUNCTION
    parameters: list[ApiParameter] = Field(default_factory=list)
    return_type: str | None = None
    doc: str | None = None
    is_static: bool = False
    is_async: bool = False
    visibility: str = "public"
    signature: str | None = None
    line_number: int | None = None
    source_path: str | None = None


class ApiType(BaseModel):
    """A class, interface, struct, or enum."""

    name: str
    kind: SymbolKind = SymbolKind.CLASS
    qualified_name: str
    doc: str | None = None
    bases: list[str] = Field(default_factory=list)
    methods: list[ApiFunction] = Field(default_factory=list)
    properties: list[ApiProperty] = Field(default_factory=list)
    visibility: str = "public"
    source_path: str | None = None
    line_number: int | None = None


class ApiModule(BaseModel):
    """A module (Python) or namespace (C#/C++)."""

    name: str
    language: Language
    qualified_name: str
    doc: str | None = None
    source_path: str | None = None
    types: list[ApiType] = Field(default_factory=list)
    functions: list[ApiFunction] = Field(default_factory=list)


class ApiModel(BaseModel):
    """Complete structured API surface for a scanned project."""

    project_name: str
    root: str
    modules: list[ApiModule] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)

    def find_module(self, qualified_name: str) -> ApiModule | None:
        for module in self.modules:
            if module.qualified_name == qualified_name:
                return module
        return None

    def find_type(self, qualified_name: str) -> ApiType | None:
        for module in self.modules:
            for api_type in module.types:
                if api_type.qualified_name == qualified_name:
                    return api_type
        return None

    def iter_types(self) -> list[ApiType]:
        return [api_type for module in self.modules for api_type in module.types]
