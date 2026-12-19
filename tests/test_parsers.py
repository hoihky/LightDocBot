from __future__ import annotations

from pathlib import Path

from lightdocbot.core.enums import Language, SymbolKind
from lightdocbot.infrastructure.parsing.cpp_parser import CppParser
from lightdocbot.infrastructure.parsing.csharp_parser import CSharpParser
from lightdocbot.infrastructure.parsing.python_parser import PythonParser


def test_python_parser_extracts_calculator(python_toy: Path) -> None:
    path = python_toy / "calculator" / "ops.py"
    modules = PythonParser().parse_file(path, path.read_text(encoding="utf-8"))
    assert len(modules) == 1
    module = modules[0]
    assert module.language is Language.PYTHON
    names = {fn.name for fn in module.functions}
    assert "add" in names
    assert "divide" in names
    types = {t.name for t in module.types}
    assert "Calculator" in types
    calc = next(t for t in module.types if t.name == "Calculator")
    method_names = {m.name for m in calc.methods}
    assert "add" in method_names
    assert "__init__" in method_names
    props = {p.name for p in calc.properties}
    assert "value" in props


def test_csharp_parser_extracts_types(csharp_toy: Path) -> None:
    path = csharp_toy / "Calculator.cs"
    modules = CSharpParser().parse_file(path, path.read_text(encoding="utf-8"))
    assert modules
    module = modules[0]
    assert module.language is Language.CSHARP
    type_names = {t.name for t in module.types}
    assert "Calculator" in type_names
    assert "MathOps" in type_names
    math_ops = next(t for t in module.types if t.name == "MathOps")
    assert math_ops.kind is SymbolKind.CLASS
    method_names = {m.name for m in math_ops.methods}
    assert "Add" in method_names
    assert "Divide" in method_names


def test_cpp_parser_extracts_header(cpp_toy: Path) -> None:
    path = cpp_toy / "include" / "calculator.hpp"
    modules = CppParser().parse_file(path, path.read_text(encoding="utf-8"))
    assert modules
    module = modules[0]
    assert module.language is Language.CPP
    free_names = {f.name for f in module.functions}
    assert "add" in free_names
    assert "divide" in free_names
    types = {t.name for t in module.types}
    assert "Calculator" in types
    calc = next(t for t in module.types if t.name == "Calculator")
    method_names = {m.name for m in calc.methods}
    assert "add" in method_names
    assert "reset" in method_names
