"""C# API extractor using a lightweight structural scanner.

This is intentionally tutorial-friendly: it recognizes common public API
shapes without embedding a full C# grammar.
"""

from __future__ import annotations

import re
from pathlib import Path

from lightdocbot.core.enums import Language, SymbolKind
from lightdocbot.core.models.api import (
    ApiFunction,
    ApiModule,
    ApiParameter,
    ApiProperty,
    ApiType,
)
from lightdocbot.infrastructure.parsing.base import BaseLanguageParser

_NAMESPACE_RE = re.compile(r"\bnamespace\s+([\w.]+)")
_TYPE_RE = re.compile(
    r"(?P<vis>public|internal|protected|private)?\s*"
    r"(?P<mods>(?:static|abstract|sealed|partial|readonly|\s)*)"
    r"(?P<kind>class|interface|struct|enum)\s+(?P<name>\w+)"
    r"(?:\s*:\s*(?P<bases>[^{]+))?"
)
_METHOD_RE = re.compile(
    r"(?P<vis>public|internal|protected|private)?\s*"
    r"(?P<mods>(?:static|virtual|override|async|abstract|sealed|new|\s)*)"
    r"(?P<ret>[\w.<>,\[\]\?]+)\s+(?P<name>\w+)\s*"
    r"\((?P<params>[^)]*)\)\s*(?:\{|;|=>)"
)
_CTOR_RE = re.compile(
    r"(?P<vis>public|internal|protected|private)?\s*"
    r"(?P<name>\w+)\s*\((?P<params>[^)]*)\)\s*(?::\s*[^{]+)?\s*\{"
)
_PROP_RE = re.compile(
    r"(?P<vis>public|internal|protected|private)?\s*"
    r"(?P<mods>(?:static|virtual|override|abstract|new|required|\s)*)"
    r"(?P<type>[\w.<>,\[\]\?]+)\s+(?P<name>\w+)\s*"
    r"\{\s*(?P<accessors>[^}]*)\}"
)
_XML_DOC_RE = re.compile(r"///\s*(?:<summary>)?(?P<body>.*?)(?:</summary>)?\s*$")


def _strip_comments_keep_docs(source: str) -> tuple[str, dict[int, str]]:
    """Return source with block comments removed and line XML docs mapped by line."""
    docs: dict[int, str] = {}
    lines = source.splitlines()
    cleaned: list[str] = []
    pending: list[str] = []
    in_block = False

    for index, line in enumerate(lines, start=1):
        working = line
        if in_block:
            end = working.find("*/")
            if end >= 0:
                working = working[end + 2 :]
                in_block = False
            else:
                cleaned.append("")
                continue

        while True:
            start = working.find("/*")
            if start < 0:
                break
            end = working.find("*/", start + 2)
            if end < 0:
                working = working[:start]
                in_block = True
                break
            working = working[:start] + working[end + 2 :]

        stripped = working.lstrip()
        if stripped.startswith("///"):
            match = _XML_DOC_RE.search(stripped)
            body = (match.group("body") if match else stripped[3:]).strip()
            if body and body not in {"<summary>", "</summary>"}:
                pending.append(body)
            cleaned.append("")
            continue

        if pending and stripped:
            docs[index] = " ".join(pending)
            pending = []

        # Drop single-line // comments but keep strings roughly intact for signatures.
        if "//" in working and not stripped.startswith("///"):
            in_string = False
            result_chars: list[str] = []
            i = 0
            while i < len(working):
                ch = working[i]
                if ch == '"' and (i == 0 or working[i - 1] != "\\"):
                    in_string = not in_string
                if not in_string and working.startswith("//", i):
                    break
                result_chars.append(ch)
                i += 1
            working = "".join(result_chars)

        cleaned.append(working)

    return "\n".join(cleaned), docs


def _parse_params(raw: str) -> list[ApiParameter]:
    parameters: list[ApiParameter] = []
    if not raw.strip():
        return parameters
    for part in raw.split(","):
        piece = part.strip()
        if not piece:
            continue
        default_value = None
        if "=" in piece:
            piece, default_value = [p.strip() for p in piece.split("=", 1)]
        tokens = piece.replace("this ", "").replace("ref ", "").replace("out ", "").split()
        if not tokens:
            continue
        name = tokens[-1]
        type_name = " ".join(tokens[:-1]) if len(tokens) > 1 else None
        parameters.append(
            ApiParameter(
                name=name,
                type_name=type_name or None,
                default_value=default_value,
                is_optional=default_value is not None,
            )
        )
    return parameters


def _find_matching_brace(text: str, open_index: int) -> int:
    depth = 0
    i = open_index
    in_string = False
    in_char = False
    while i < len(text):
        ch = text[i]
        if ch == '"' and not in_char:
            in_string = not in_string
        elif ch == "'" and not in_string:
            in_char = not in_char
        elif not in_string and not in_char:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return len(text) - 1


class CSharpParser(BaseLanguageParser):
    """Extract namespaces, types, methods, and properties from C# source."""

    def __init__(self) -> None:
        super().__init__({".cs"})

    @property
    def language(self) -> Language:
        return Language.CSHARP

    def _parse_source(self, path: Path, source: str) -> list[ApiModule]:
        cleaned, docs = _strip_comments_keep_docs(source)
        namespace_match = _NAMESPACE_RE.search(cleaned)
        namespace = namespace_match.group(1) if namespace_match else path.stem

        types: list[ApiType] = []
        for match in _TYPE_RE.finditer(cleaned):
            brace = cleaned.find("{", match.end())
            if brace < 0:
                continue
            end = _find_matching_brace(cleaned, brace)
            body = cleaned[brace + 1 : end]
            line_number = cleaned[: match.start()].count("\n") + 1
            kind_map = {
                "class": SymbolKind.CLASS,
                "interface": SymbolKind.INTERFACE,
                "struct": SymbolKind.STRUCT,
                "enum": SymbolKind.ENUM,
            }
            name = match.group("name")
            bases_raw = (match.group("bases") or "").strip()
            bases = [b.strip() for b in bases_raw.split(",") if b.strip()]
            qualified = f"{namespace}.{name}"
            api_type = ApiType(
                name=name,
                kind=kind_map[match.group("kind")],
                qualified_name=qualified,
                doc=docs.get(line_number),
                bases=bases,
                methods=self._parse_members(body, name, str(path), docs, line_number),
                properties=self._parse_properties(body, docs, line_number),
                visibility=(match.group("vis") or "public"),
                source_path=str(path),
                line_number=line_number,
            )
            types.append(api_type)

        return [
            ApiModule(
                name=namespace.split(".")[-1],
                language=Language.CSHARP,
                qualified_name=namespace,
                source_path=str(path),
                types=types,
                functions=[],
            )
        ]

    def _parse_members(
        self,
        body: str,
        type_name: str,
        source_path: str,
        docs: dict[int, str],
        type_line: int,
    ) -> list[ApiFunction]:
        methods: list[ApiFunction] = []

        for match in _CTOR_RE.finditer(body):
            if match.group("name") != type_name:
                continue
            line_number = type_line + body[: match.start()].count("\n")
            params = _parse_params(match.group("params"))
            signature = f"{type_name}({', '.join(p.name for p in params)})"
            methods.append(
                ApiFunction(
                    name=type_name,
                    kind=SymbolKind.CONSTRUCTOR,
                    parameters=params,
                    doc=docs.get(line_number),
                    visibility=(match.group("vis") or "public"),
                    signature=signature,
                    line_number=line_number,
                    source_path=source_path,
                )
            )

        for match in _METHOD_RE.finditer(body):
            name = match.group("name")
            if name == type_name:
                continue
            ret = match.group("ret")
            if ret in {"if", "for", "while", "switch", "using", "catch"}:
                continue
            mods = match.group("mods") or ""
            line_number = type_line + body[: match.start()].count("\n")
            params = _parse_params(match.group("params"))
            signature = f"{ret} {name}({', '.join((p.type_name or '') + ' ' + p.name for p in params).strip()})"
            methods.append(
                ApiFunction(
                    name=name,
                    kind=SymbolKind.METHOD,
                    parameters=params,
                    return_type=ret,
                    doc=docs.get(line_number),
                    is_static="static" in mods,
                    is_async="async" in mods,
                    visibility=(match.group("vis") or "public"),
                    signature=signature,
                    line_number=line_number,
                    source_path=source_path,
                )
            )
        return methods

    def _parse_properties(
        self,
        body: str,
        docs: dict[int, str],
        type_line: int,
    ) -> list[ApiProperty]:
        properties: list[ApiProperty] = []
        for match in _PROP_RE.finditer(body):
            accessors = match.group("accessors")
            line_number = type_line + body[: match.start()].count("\n")
            properties.append(
                ApiProperty(
                    name=match.group("name"),
                    type_name=match.group("type"),
                    kind=SymbolKind.PROPERTY,
                    doc=docs.get(line_number),
                    is_static="static" in (match.group("mods") or ""),
                    is_readonly="set" not in accessors,
                    visibility=(match.group("vis") or "public"),
                    line_number=line_number,
                )
            )
        return properties
