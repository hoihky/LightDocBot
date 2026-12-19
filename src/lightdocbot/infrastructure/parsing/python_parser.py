"""Python API extractor using the standard library ``ast`` module."""

from __future__ import annotations

import ast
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


def _annotation_to_str(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _docstring(node: ast.AST) -> str | None:
    return ast.get_docstring(node)


def _visibility(name: str) -> str:
    if name.startswith("__") and not name.endswith("__"):
        return "private"
    if name.startswith("_"):
        return "protected"
    return "public"


def _params_from_args(args: ast.arguments) -> list[ApiParameter]:
    parameters: list[ApiParameter] = []
    positional = list(args.posonlyargs) + list(args.args)
    defaults = list(args.defaults)
    default_offset = len(positional) - len(defaults)

    for index, arg in enumerate(positional):
        if arg.arg in {"self", "cls"}:
            continue
        default_value = None
        is_optional = False
        if index >= default_offset:
            default_node = defaults[index - default_offset]
            try:
                default_value = ast.unparse(default_node)
            except Exception:
                default_value = "..."
            is_optional = True
        parameters.append(
            ApiParameter(
                name=arg.arg,
                type_name=_annotation_to_str(arg.annotation),
                default_value=default_value,
                is_optional=is_optional,
            )
        )

    if args.vararg is not None:
        parameters.append(
            ApiParameter(
                name=f"*{args.vararg.arg}",
                type_name=_annotation_to_str(args.vararg.annotation),
                is_optional=True,
            )
        )

    for arg, default in zip(args.kwonlyargs, args.kw_defaults, strict=False):
        default_value = None
        if default is not None:
            try:
                default_value = ast.unparse(default)
            except Exception:
                default_value = "..."
        parameters.append(
            ApiParameter(
                name=arg.arg,
                type_name=_annotation_to_str(arg.annotation),
                default_value=default_value,
                is_optional=default is not None,
            )
        )

    if args.kwarg is not None:
        parameters.append(
            ApiParameter(
                name=f"**{args.kwarg.arg}",
                type_name=_annotation_to_str(args.kwarg.annotation),
                is_optional=True,
            )
        )
    return parameters


def _function_signature(name: str, node: ast.AsyncFunctionDef | ast.FunctionDef) -> str:
    params = ", ".join(
        p.name
        + (f": {p.type_name}" if p.type_name else "")
        + (f" = {p.default_value}" if p.default_value is not None else "")
        for p in _params_from_args(node.args)
    )
    ret = _annotation_to_str(node.returns)
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    suffix = f" -> {ret}" if ret else ""
    return f"{prefix} {name}({params}){suffix}"


def _parse_function(
    node: ast.AsyncFunctionDef | ast.FunctionDef,
    *,
    kind: SymbolKind,
    source_path: str,
    is_static: bool = False,
) -> ApiFunction:
    return ApiFunction(
        name=node.name,
        kind=kind,
        parameters=_params_from_args(node.args),
        return_type=_annotation_to_str(node.returns),
        doc=_docstring(node),
        is_static=is_static,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        visibility=_visibility(node.name),
        signature=_function_signature(node.name, node),
        line_number=getattr(node, "lineno", None),
        source_path=source_path,
    )


def _parse_class(node: ast.ClassDef, module_name: str, source_path: str) -> ApiType:
    methods: list[ApiFunction] = []
    properties: list[ApiProperty] = []

    for item in node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            is_static = any(
                isinstance(dec, ast.Name) and dec.id == "staticmethod"
                for dec in item.decorator_list
            )
            is_property = any(
                (isinstance(dec, ast.Name) and dec.id == "property")
                or (isinstance(dec, ast.Attribute) and dec.attr == "getter")
                for dec in item.decorator_list
            )
            if is_property:
                properties.append(
                    ApiProperty(
                        name=item.name,
                        type_name=_annotation_to_str(item.returns),
                        kind=SymbolKind.PROPERTY,
                        doc=_docstring(item),
                        visibility=_visibility(item.name),
                        line_number=getattr(item, "lineno", None),
                        is_readonly=True,
                    )
                )
                continue

            kind = SymbolKind.CONSTRUCTOR if item.name == "__init__" else SymbolKind.METHOD
            methods.append(
                _parse_function(
                    item,
                    kind=kind,
                    source_path=source_path,
                    is_static=is_static,
                )
            )
        elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            properties.append(
                ApiProperty(
                    name=item.target.id,
                    type_name=_annotation_to_str(item.annotation),
                    kind=SymbolKind.FIELD,
                    visibility=_visibility(item.target.id),
                    line_number=getattr(item, "lineno", None),
                )
            )
        elif isinstance(item, ast.Assign):
            for target in item.targets:
                if isinstance(target, ast.Name):
                    properties.append(
                        ApiProperty(
                            name=target.id,
                            kind=SymbolKind.FIELD,
                            visibility=_visibility(target.id),
                            line_number=getattr(item, "lineno", None),
                        )
                    )

    bases = []
    for base in node.bases:
        try:
            bases.append(ast.unparse(base))
        except Exception:
            continue

    qualified = f"{module_name}.{node.name}" if module_name else node.name
    return ApiType(
        name=node.name,
        kind=SymbolKind.CLASS,
        qualified_name=qualified,
        doc=_docstring(node),
        bases=bases,
        methods=methods,
        properties=properties,
        visibility=_visibility(node.name),
        source_path=source_path,
        line_number=getattr(node, "lineno", None),
    )


class PythonParser(BaseLanguageParser):
    """Extract modules, classes, and functions from Python source."""

    def __init__(self) -> None:
        super().__init__({".py"})

    @property
    def language(self) -> Language:
        return Language.PYTHON

    def _parse_source(self, path: Path, source: str) -> list[ApiModule]:
        tree = ast.parse(source, filename=str(path))
        module_name = self._module_name(path)
        source_path = str(path)

        types: list[ApiType] = []
        functions: list[ApiFunction] = []

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                types.append(_parse_class(node, module_name, source_path))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(
                    _parse_function(node, kind=SymbolKind.FUNCTION, source_path=source_path)
                )

        return [
            ApiModule(
                name=module_name.split(".")[-1] if module_name else path.stem,
                language=Language.PYTHON,
                qualified_name=module_name or path.stem,
                doc=_docstring(tree),
                source_path=source_path,
                types=types,
                functions=functions,
            )
        ]

    @staticmethod
    def _module_name(path: Path) -> str:
        parts = list(path.with_suffix("").parts)
        # Drop leading absolute roots; keep package-ish tail.
        if parts and parts[0] == "/":
            parts = parts[1:]
        # Prefer leaf package segments after a common samples root if present.
        if "samples" in parts:
            idx = parts.index("samples")
            parts = parts[idx + 1 :]
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
        return ".".join(parts) if parts else path.stem
