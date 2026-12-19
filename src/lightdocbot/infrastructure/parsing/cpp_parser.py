"""C++ API extractor focused on headers and simple class/function shapes."""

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

_NAMESPACE_RE = re.compile(r"namespace\s+([\w:]+)\s*\{")
_CLASS_RE = re.compile(
    r"(?:template\s*<[^>]+>\s*)?"
    r"(?P<kind>class|struct)\s+(?P<name>\w+)"
    r"(?:\s*:\s*(?P<bases>[^{]+))?\s*\{"
)
_FUNC_RE = re.compile(
    r"(?P<ret>[\w:<>,\s\*&]+?)\s+(?P<name>~?\w+)\s*"
    r"\((?P<params>[^)]*)\)\s*(?P<qualifiers>(?:const|noexcept|override|final|\s)*)"
    r"(?:=\s*default)?\s*(?:;|\{)"
)
_DOC_LINE_RE = re.compile(r"^\s*(?:///?|/\*+|\*+)\s?(?P<body>.*?)\s*(?:\*/)?$")


def _collect_docs(source: str) -> dict[int, str]:
    docs: dict[int, str] = {}
    pending: list[str] = []
    for index, line in enumerate(source.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("///") or stripped.startswith("//!") or stripped.startswith("*"):
            match = _DOC_LINE_RE.match(line)
            if match:
                body = match.group("body").strip()
                if body and not body.startswith(("/", "*")):
                    pending.append(body)
            continue
        if stripped.startswith("/**") or stripped.startswith("/*!"):
            continue
        if pending and stripped and not stripped.startswith("/*"):
            docs[index] = " ".join(pending)
            pending = []
    return docs


def _strip_block_comments(source: str) -> str:
    result: list[str] = []
    i = 0
    while i < len(source):
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end < 0:
                break
            # Preserve newlines so line numbers stay aligned.
            block = source[i : end + 2]
            result.append("\n" * block.count("\n"))
            i = end + 2
            continue
        if source.startswith("//", i):
            end = source.find("\n", i)
            if end < 0:
                break
            result.append("")
            i = end
            continue
        result.append(source[i])
        i += 1
    return "".join(result)


def _parse_params(raw: str) -> list[ApiParameter]:
    parameters: list[ApiParameter] = []
    if not raw.strip() or raw.strip() == "void":
        return parameters
    for part in raw.split(","):
        piece = part.strip()
        if not piece:
            continue
        default_value = None
        if "=" in piece:
            piece, default_value = [p.strip() for p in piece.split("=", 1)]
        # Rough split: last token is name, possibly with * or & attached.
        tokens = piece.replace("&&", " && ").replace("&", " & ").replace("*", " * ").split()
        if not tokens:
            continue
        name = tokens[-1].strip("*&")
        type_name = " ".join(tokens[:-1]).replace(" &", "&").replace(" *", "*")
        if name in {"const", "volatile"} or not name:
            name = piece
            type_name = None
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
    while i < len(text):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(text) - 1


def _detect_namespace(source: str, path: Path) -> str:
    matches = _NAMESPACE_RE.findall(source)
    if matches:
        return "::".join(matches)
    return path.stem


class CppParser(BaseLanguageParser):
    """Extract namespaces, classes/structs, and functions from C++ sources."""

    def __init__(self) -> None:
        super().__init__({".h", ".hpp", ".hh", ".cpp", ".cc", ".cxx"})

    @property
    def language(self) -> Language:
        return Language.CPP

    def _parse_source(self, path: Path, source: str) -> list[ApiModule]:
        docs = _collect_docs(source)
        cleaned = _strip_block_comments(source)
        namespace = _detect_namespace(cleaned, path)

        types: list[ApiType] = []
        free_functions: list[ApiFunction] = []

        # Track class body ranges so free-function search can skip them.
        class_ranges: list[tuple[int, int]] = []

        for match in _CLASS_RE.finditer(cleaned):
            brace = cleaned.find("{", match.end() - 1)
            if brace < 0:
                continue
            end = _find_matching_brace(cleaned, brace)
            class_ranges.append((match.start(), end))
            body = cleaned[brace + 1 : end]
            line_number = cleaned[: match.start()].count("\n") + 1
            name = match.group("name")
            kind = SymbolKind.CLASS if match.group("kind") == "class" else SymbolKind.STRUCT
            bases_raw = (match.group("bases") or "").strip()
            bases = [b.strip() for b in re.split(r",", bases_raw) if b.strip()]
            qualified = f"{namespace}::{name}" if namespace else name
            methods, properties = self._parse_class_body(
                body, name, str(path), docs, line_number
            )
            types.append(
                ApiType(
                    name=name,
                    kind=kind,
                    qualified_name=qualified,
                    doc=docs.get(line_number),
                    bases=bases,
                    methods=methods,
                    properties=properties,
                    source_path=str(path),
                    line_number=line_number,
                )
            )

        for match in _FUNC_RE.finditer(cleaned):
            start = match.start()
            if any(lo <= start <= hi for lo, hi in class_ranges):
                continue
            ret = " ".join(match.group("ret").split())
            name = match.group("name")
            if ret.endswith("class") or ret.endswith("struct") or name in {"if", "for", "while"}:
                continue
            if ret in {"return", "else"}:
                continue
            line_number = cleaned[:start].count("\n") + 1
            params = _parse_params(match.group("params"))
            signature = f"{ret} {name}({match.group('params').strip()})"
            free_functions.append(
                ApiFunction(
                    name=name,
                    kind=SymbolKind.FUNCTION,
                    parameters=params,
                    return_type=ret,
                    doc=docs.get(line_number),
                    signature=signature,
                    line_number=line_number,
                    source_path=str(path),
                )
            )

        module_name = namespace.split("::")[-1] if namespace else path.stem
        return [
            ApiModule(
                name=module_name,
                language=Language.CPP,
                qualified_name=namespace,
                source_path=str(path),
                types=types,
                functions=free_functions,
            )
        ]

    def _parse_class_body(
        self,
        body: str,
        type_name: str,
        source_path: str,
        docs: dict[int, str],
        type_line: int,
    ) -> tuple[list[ApiFunction], list[ApiProperty]]:
        methods: list[ApiFunction] = []
        properties: list[ApiProperty] = []
        # Default visibility: class -> private; updated by public:/protected:/private: labels.
        current_visibility = "private"

        lines = body.splitlines()
        rebuilt: list[str] = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("public:"):
                current_visibility = "public"
                rebuilt.append("")
                continue
            if stripped.startswith("protected:"):
                current_visibility = "protected"
                rebuilt.append("")
                continue
            if stripped.startswith("private:"):
                current_visibility = "private"
                rebuilt.append("")
                continue
            rebuilt.append(f"{current_visibility}||{line}")

        annotated = "\n".join(rebuilt)

        for match in _FUNC_RE.finditer(annotated):
            prefix, _, _ = match.group(0).partition("||")
            # Recover visibility tag if present on the line.
            line_start = annotated.rfind("\n", 0, match.start()) + 1
            line_prefix = annotated[line_start : match.start()]
            vis = "public"
            for candidate in ("public", "protected", "private"):
                if line_prefix.startswith(f"{candidate}||"):
                    vis = candidate
                    break

            raw_ret = match.group("ret")
            ret = " ".join(raw_ret.replace("public||", "").replace("protected||", "").replace("private||", "").split())
            name = match.group("name")
            line_number = type_line + annotated[: match.start()].count("\n") + 1
            params = _parse_params(match.group("params"))
            kind = SymbolKind.CONSTRUCTOR if name == type_name else SymbolKind.METHOD
            if name == f"~{type_name}":
                kind = SymbolKind.METHOD
            signature = f"{ret} {name}({match.group('params').strip()})"
            methods.append(
                ApiFunction(
                    name=name,
                    kind=kind,
                    parameters=params,
                    return_type=None if kind is SymbolKind.CONSTRUCTOR else ret,
                    doc=docs.get(line_number),
                    visibility=vis,
                    signature=signature,
                    line_number=line_number,
                    source_path=source_path,
                )
            )

        # Simple field detection: type name;
        field_re = re.compile(
            r"(?P<vis>public|protected|private)\|\|"
            r"\s*(?P<type>[\w:<>,\s\*&]+?)\s+(?P<name>\w+)\s*;"
        )
        for match in field_re.finditer(annotated):
            type_name_field = " ".join(match.group("type").split())
            if type_name_field in {"return", "using"}:
                continue
            if "(" in type_name_field:
                continue
            line_number = type_line + annotated[: match.start()].count("\n") + 1
            properties.append(
                ApiProperty(
                    name=match.group("name"),
                    type_name=type_name_field,
                    kind=SymbolKind.FIELD,
                    visibility=match.group("vis"),
                    line_number=line_number,
                )
            )

        return methods, properties
