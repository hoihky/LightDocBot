---
title: Language Parser Mechanisms
order: 10
---

# Chapter 7 — Language Parser Mechanisms (Python, C#, C++)

Parsers are where LightDocBot earns the right to call itself hybrid. Graphs,
writers, and HTML themes can impress a demo audience, but if the symbol
inventory is wrong, every fluent paragraph becomes a liability. This chapter
walks the shared contract and the three language strategies in enough depth
that you could implement a fourth language without guessing at hidden
assumptions.

Keep the following files open as you read. They are the classroom, not
illustrations of a classroom somewhere else:

- `src/lightdocbot/core/ports/parser.py`
- `src/lightdocbot/core/models/api.py`
- `src/lightdocbot/infrastructure/parsing/base.py`
- `src/lightdocbot/infrastructure/parsing/parser_registry.py`
- `src/lightdocbot/infrastructure/parsing/python_parser.py`
- `src/lightdocbot/infrastructure/parsing/csharp_parser.py`
- `src/lightdocbot/infrastructure/parsing/cpp_parser.py`
- `src/lightdocbot/application/services/api_model_builder.py`
- `samples/python_toy/calculator/ops.py`
- `samples/python_toy/calculator/__init__.py`
- `samples/csharp_toy/Calculator.cs`
- `samples/cpp_toy/include/calculator.hpp`
- `samples/cpp_toy/src/calculator.cpp`
- `tests/test_parsers.py`

If a sentence in this chapter disagrees with one of those files, believe the
file. Parsers change. The book should be re-checked against them.

## 7.1 Why hybrid extraction exists

A language model asked to “document this repository” will invent methods
that feel plausible. On `samples/python_toy` it might add a `subtract`
function because calculators usually subtract. LightDocBot’s parsers exist
so that `subtract` never appears unless it appears in source.

Hybrid means: parsers own facts; the model owns prose that must respect
those facts. Facts are names, signatures, parameters, return types,
docstrings already present in source, visibility heuristics, and source
locations. Prose is the short summary a compact writer might add above a
parameter table. If the model is down, facts still become Markdown through
`MarkdownSiteBuilder.emit_deterministic`. If the model is up, it is not
asked to invent the inventory.

That split only works if parsers are boringly faithful. Faithful does not
mean complete. The C# and C++ scanners in this repository are
tutorial-friendly. They miss exotic syntax on purpose. Completeness is a
later adapter. Faithfulness means: what they emit is actually in the file,
and what they skip is skipped silently rather than guessed.

Beginners sometimes want the parser to “just use the LLM.” That collapses
the hybrid. Once the inventory is generated, you can no longer tell a
documentation error from a source error. LightDocBot refuses that
collapse. Chapter 6 already told you Strategy plus Template Method live
here. This chapter shows the mechanisms those patterns are protecting.

## 7.2 The structured API model is the target language

Every parser’s output is not a string. It is `ApiModule` values that later
merge into `ApiModel`. Open `core/models/api.py` and treat it as the
schema of honesty.

`ApiParameter` holds `name`, optional `type_name`, optional
`default_value`, `is_optional`, and optional `doc`. Python fills type and
default from `ast`. C# and C++ fill them from a split of the parameter
list. None of the parsers currently fill parameter `doc` from source in a
rich way; the field exists so later adapters can.

`ApiProperty` holds `name`, optional `type_name`, a `SymbolKind` that is
usually `PROPERTY` or `FIELD`, optional `doc`, `is_static`, `is_readonly`,
`visibility`, and `line_number`. Python `@property` methods become
properties with `is_readonly=True`. C# `{ get; }` style bodies without
`set` become readonly. C++ fields become `FIELD`.

`ApiFunction` holds `name`, `kind` (function, method, or constructor),
`parameters`, `return_type`, `doc`, `is_static`, `is_async`, `visibility`,
`signature`, `line_number`, and `source_path`. The `signature` string is
what Markdown will show in a fenced block. It is reconstructed by each
parser, not copied blindly from a compiler.

`ApiType` holds `name`, `kind` (class, interface, struct, enum),
`qualified_name`, `doc`, `bases`, `methods`, `properties`, `visibility`,
`source_path`, and `line_number`. Qualified names differ by language:
Python uses dots (`calculator.ops.Calculator`), C# uses dots after
namespace (`LightDocBot.Samples.CSharp.Calculator`), C++ uses `::`
(`lightdocbot::samples::Calculator`).

`ApiModule` holds `name`, `language`, `qualified_name`, optional `doc`,
`source_path`, `types`, and `functions`. Python modules and C++/C#
namespaces all become modules. That aliasing is deliberate. The planner
does not have a separate namespace page kind. One page kind, `MODULE`,
covers all three.

`ApiModel` holds `project_name`, `root`, `modules`, and `languages`. It
offers `find_module`, `find_type`, and `iter_types`. Deep writer tools
call those finders. Parsers never need them. Keep query helpers on the
model, not on the parser.

If you add a fourth language, your success criterion is: can you fill
these models without inventing new fields? If you need a new field, add
it to `core/models/api.py` first, then teach every parser what to do when
the field does not apply (usually `None` or a default). Do not special-case
the planner for one language until the model can hold the fact.

## 7.3 Shared contract and template method

`ILanguageParser` in `core/ports/parser.py` asks two questions: can this
parser handle a given path, and which modules does that file declare?
Implementations live in infrastructure. Application services such as
`ApiModelBuilder` depend only on the port and the registry port.

`BaseLanguageParser.parse_file` is a template method. It checks whether
the file extension is supported via `can_parse` (callers typically check
that first through the registry), reads nothing itself — the builder
reads the text — then calls `_parse_source`, and catches exceptions so
one broken file returns an empty list instead of aborting the job.

```python
def parse_file(self, path: Path, source: str) -> list[ApiModule]:
    try:
        return self._parse_source(path, source)
    except Exception:
        logger.exception("Failed to parse %s with %s", path, type(self).__name__)
        return []
```

Logging happens once, in the base class, with a consistent message shape
that includes the path and the parser class name. Subclasses therefore
spend their complexity budget on language reality rather than on I/O
ceremony.

The constructor stores a lowercased extension set:

```python
def __init__(self, extensions: set[str]) -> None:
    self._extensions = {ext.lower() for ext in extensions}

def can_parse(self, path: Path) -> bool:
    return path.suffix.lower() in self._extensions
```

Python passes `{".py"}`. C# passes `{".cs"}`. C++ passes
`{".h", ".hpp", ".hh", ".cpp", ".cc", ".cxx"}`. Matching is suffix-only.
A file named `ops.py.bak` is not Python to this parser. A file named
`Calculator.CS` is C# because `suffix.lower()` is `.cs`.

Copy this shape when you build from scratch. Teams that let every parser
invent its own try/except end up with three different definitions of
“soft failure.” Soft failure here is: log, return `[]`, let the job
continue.

One subtlety: `parse_file` does not call `can_parse`. The registry does.
If you call `PythonParser().parse_file` on a `.cs` file in a test, the
parser will still try `ast.parse` and, if that throws, return `[]`. The
template does not second-guess the caller. That is acceptable because
production callers always go through `resolve`.

## 7.4 Registry resolution by extension

`ParserRegistry` keeps an ordered list of parsers. `with_defaults`
registers Python, C#, and C++ in that order:

```python
@classmethod
def with_defaults(cls) -> ParserRegistry:
    return cls([PythonParser(), CSharpParser(), CppParser()])
```

`resolve` returns the first parser whose `can_parse` accepts the path:

```python
def resolve(self, source_file: SourceFile) -> ILanguageParser | None:
    for parser in self._parsers:
        if parser.can_parse(source_file.path):
            return parser
    return None
```

Order is policy. If two parsers ever claimed the same extension, the
earlier one would win, so registration order must be deliberate. Today
the extensions are disjoint, which makes order a readability choice:
Python first because it is the teaching default, then C#, then C++.

Files with no parser are skipped at debug log level inside
`ApiModelBuilder.build`:

```python
parser = self._registry.resolve(source_file)
if parser is None:
    logger.debug("No parser for %s", source_file.relative_path)
    continue
```

The documentation job continues. That choice matches the product goal:
document what you can explain, rather than refuse to document anything
because a README or lockfile sat in the tree. The scanner’s exclude
directories already remove many noisy folders; the registry is the
second filter. The scanner itself also filters by
`include_extensions`, so a `.md` file never reaches the registry in a
default scan. The debug skip is still the right posture for a future
scan that is more permissive.

`register` appends. Tests can construct `ParserRegistry([PythonParser()])`
without C# or C++. `all_parsers` returns a copy of the list so callers
cannot mutate the registry by accident through the returned value.

Avoid plugin magic on day one. An explicit list is auditable. Entry-point
discovery can wait until you trust your supply chain story for a tool
that reads private source.

## 7.5 How the scanner and parser meet

Parsers never walk the tree. `ProjectScanner` does. That split is easy to
forget because both live under `infrastructure`. Remember it: scanning
answers “which files matter?”; parsing answers “what does this file
declare?”

The scanner maps extensions to `Language` before any parser runs:

```python
_EXTENSION_LANGUAGE: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".cs": Language.CSHARP,
    ".h": Language.CPP,
    ".hpp": Language.CPP,
    ".hh": Language.CPP,
    ".cpp": Language.CPP,
    ".cc": Language.CPP,
    ".cxx": Language.CPP,
}
```

A `SourceFile` therefore already carries a language guess. The registry
does not have to use `source_file.language`; it uses `can_parse` on the
path. The two should agree. If they ever disagree, you have a settings
bug: `ScanningSettings.include_extensions` listed a suffix no parser
claims, or a parser claims a suffix the scanner does not include.

Default include extensions in `AppSettings` are
`.py`, `.cs`, `.h`, `.hpp`, `.cpp`, `.cc`, `.cxx`. `.hh` is on the C++
parser but not on the default include list. That is a real seam. If you
need `.hh` in a job, add it to scanning settings rather than assuming
the parser’s constructor is enough. The parser cannot parse a file the
scanner never collected.

Exclude directories default to `.git`, `node_modules`, `bin`, `obj`,
`__pycache__`, `.venv`, `venv`, `dist`, `build`, `.idea`, `.vs`. Tests in
`tests/test_scanner.py` prove that `keep.py` is kept and
`.venv/lib/ignored.py` is not. Parsers should never see venv files in a
default run. If they do, you are debugging the scanner, not the parser.

## 7.6 Python parser: `ast` as backbone

`python_parser.py` calls `ast.parse` and walks the tree. It harvests
module docstrings, functions, async functions, classes, methods, and
properties. Assignments that look like fields can appear as properties
when appropriate. Signatures are reconstructed with `ast.unparse` when
possible, which preserves annotations better than hand-rolled string
slicing.

Python is the easiest target because the standard library gives you a
real syntax tree. Use it. Regex parsers for Python are a self-inflicted
wound once your users write decorators, nested classes, or type aliases.

### 7.6.1 Entry: parse the file into one module

```python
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
```

Several design choices hide in this loop.

It walks `tree.body`, not `ast.walk`. Nested classes inside functions
are ignored. Nested classes inside classes are also ignored because
`_parse_class` does not recurse into inner `ClassDef` nodes. The toy
sample has no inner classes, so tests stay green. A real package with
a nested `class Meta` will not document `Meta` until you extend
`_parse_class`. That is a documented limit, not an accident you should
pretend not to see.

Only top-level functions become `ApiFunction` with `SymbolKind.FUNCTION`.
Methods are collected inside `_parse_class`. A module-level `add` in
`ops.py` is a function. `Calculator.add` is a method. The Markdown
emitter will put functions on the module page and methods on the type
page. Mixing those kinds would scramble the site.

`ast.parse` raises `SyntaxError` on broken source. The template method
catches that, logs, and returns `[]`. A file with a syntax error
contributes no module, which means it also contributes no docstring.
Operators see a log line, not a crash.

The method always returns a list of one module. Python files are one
module each. C# files can still be one namespace module containing many
types. The list return type is for languages that might emit more than
one module per file later. Do not change it to a single `ApiModule`
without changing the port.

### 7.6.2 Qualified module names from path parts

```python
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
```

This is a heuristic, and the comments admit it. Absolute Unix paths
start with `/` as a part on some `Path` implementations; that part is
dropped. If the path contains a `samples` segment, everything before
that segment is dropped so
`.../LightDocBot/samples/python_toy/calculator/ops.py` becomes
`python_toy.calculator.ops` rather than a long machine-specific prefix.

`__init__.py` loses its last segment, so
`samples/python_toy/calculator/__init__.py` becomes
`python_toy.calculator`. That matches how Python packages are named.

Those heuristics exist because the toy samples and tests need stable
names. If you scan arbitrary trees outside `samples/`, inspect the
resulting qualified names before you trust links. A project that happens
to contain a directory named `samples` in the middle of its package
path will be truncated. That is a real edge. A future improvement might
take the scan root and compute names relative to it. Today’s parser
does not receive the scan root; it only receives the file path. That is
why the heuristic looks at the path itself.

### 7.6.3 Annotations, docstrings, and visibility

```python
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
```

`ast.unparse` is the right default on modern Python. It turns annotation
nodes back into source-like strings: `float`, `list[str]`,
`dict[str, int]`. If unparse fails, the parser stores `None` rather than
a guessed type. Missing types are honest. Wrong types are not.

`ast.get_docstring` reads the first string literal in a function, class,
or module body. That is how `ops.py`’s `"Return the sum of two numbers."`
becomes `ApiFunction.doc` for `add`. It is also how the module docstring
`"Arithmetic helpers for the Python toy sample."` becomes
`ApiModule.doc`.

Visibility is a name heuristic, not a security mechanism. `_value` on
`Calculator` is a field with visibility `protected` because it starts
with one underscore. `__init__` starts with `__` and ends with `__`, so
it is not treated as private by the first branch; it falls through to
`public` because it does not match the single-underscore rule either.
Dunder methods are therefore public in the inventory, which is what you
want for constructors. A true private name like `__secret` would be
`private`. This matches common Python intent without claiming to enforce
access control. Python does not have access control in the C++ sense.

### 7.6.4 Parameters from `ast.arguments`

`_params_from_args` is the most careful helper in the Python parser. It
has to understand positional-only args, ordinary args, defaults,
`*vararg`, keyword-only args, and `**kwarg`, while skipping `self` and
`cls`.

```python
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
    # ... vararg, kwonly, kwarg ...
```

Defaults in Python align to the right. If a function has three
positional parameters and one default, that default belongs to the third
parameter. `default_offset` encodes that. `Calculator.__init__(self,
initial: float = 0.0)` skips `self`, then records `initial` with type
`float`, default `"0.0"`, and `is_optional=True`.

`*args` becomes a parameter named `*args` with `is_optional=True`.
`**kwargs` becomes `**kwargs`. Keyword-only parameters use
`args.kw_defaults`, which may contain `None` when a keyword-only
argument has no default (the `*` separator case). `is_optional` is then
`default is not None`.

Skipping `self` and `cls` is documentation taste. The Markdown parameter
table would look noisy if every method listed `self`. The signature
reconstructor also uses `_params_from_args`, so `self` is omitted from
the displayed signature as well. That is slightly un-Python (real
signatures include `self`) and slightly more readable in API reference
pages. Know the tradeoff when you document a toy like `Calculator.add`.

### 7.6.5 Function signatures as display strings

```python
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
```

For `add` in `ops.py` this produces something like
`def add(left: float, right: float) -> float`. For `divide` it includes
the same shape. For `Calculator.reset` it produces `def reset()` with no
return annotation because the source says `-> None` actually — wait:
`reset` is annotated `-> None`. `ast.unparse` of `None` as a return
annotation is `"None"`, so the signature should be `def reset() -> None`.
The emitter will show that in a `text` fence.

`_parse_function` packages kind, parameters, return type, docstring,
static flag, async flag, visibility, signature, line number, and source
path. Line numbers come from `node.lineno`. They are useful in future
“view source” links even though the current Markdown emitter does not
print them.

### 7.6.6 Classes, methods, properties, and fields

`_parse_class` walks `node.body` and branches.

Functions and async functions may be static, properties, constructors, or
ordinary methods:

```python
is_static = any(
    isinstance(dec, ast.Name) and dec.id == "staticmethod"
    for dec in item.decorator_list
)
is_property = any(
    (isinstance(dec, ast.Name) and dec.id == "property")
    or (isinstance(dec, ast.Attribute) and dec.attr == "getter")
    for dec in item.decorator_list
)
```

A `@property` (or `.getter`) becomes an `ApiProperty` with
`kind=SymbolKind.PROPERTY`, `is_readonly=True`, and the return annotation
as `type_name`. `Calculator.value` in the toy is this case. The method is
not also listed under methods. That avoids documenting the same member
twice.

`__init__` becomes `SymbolKind.CONSTRUCTOR`. Other functions become
`SymbolKind.METHOD`. `@staticmethod` sets `is_static=True`. The parser
does not currently special-case `@classmethod` beyond skipping `cls` in
parameters. A classmethod will look like a method named normally, which
is usually enough for reference pages.

Annotated assignments become fields:

```python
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
```

Ordinary assignments to names also become fields, without types.
`Calculator.__init__` assigns `self._value`, but that assignment is
inside a function, not in `ClassDef.body`, so it is *not* harvested as a
class field by this loop. The toy’s `_value` therefore does not appear
as a documented field unless you add an annotated class-level
`_value: float`. Tests currently assert the `value` property, not
`_value`. That is consistent with documenting the public surface.

Bases are unparsed:

```python
bases = []
for base in node.bases:
    try:
        bases.append(ast.unparse(base))
    except Exception:
        continue
```

`Calculator` in the toy has no bases, so the list is empty. A class that
inherits `list` would show `list`. Generic bases like `list[int]` survive
`unparse` when the source used that spelling.

Qualified type names are `f"{module_name}.{node.name}"`. For
`ops.py`’s `Calculator` that is `python_toy.calculator.ops.Calculator`
when the samples heuristic applied. Tests look up types by short name
`Calculator`, not by qualified name, so they remain stable even if the
prefix changes.

### 7.6.7 Walking the Python toy as a specification

Here is `samples/python_toy/calculator/ops.py` in full, because this
chapter refuses generic examples:

```python
"""Arithmetic helpers for the Python toy sample."""

from __future__ import annotations


def add(left: float, right: float) -> float:
    """Return the sum of two numbers."""
    return left + right


def divide(numerator: float, denominator: float) -> float:
    """Divide *numerator* by *denominator*.

    Raises:
        ZeroDivisionError: If *denominator* is zero.
    """
    if denominator == 0:
        raise ZeroDivisionError("denominator must not be zero")
    return numerator / denominator


class Calculator:
    """Stateful calculator that tracks the last result."""

    def __init__(self, initial: float = 0.0) -> None:
        self._value = initial

    @property
    def value(self) -> float:
        """Current accumulator value."""
        return self._value

    def add(self, amount: float) -> float:
        """Add *amount* to the accumulator and return the new value."""
        self._value = add(self._value, amount)
        return self._value

    def reset(self) -> None:
        """Reset the accumulator to zero."""
        self._value = 0.0
```

`test_python_parser_extracts_calculator` asserts the following, which you
should be able to predict from the mechanisms above:

- one module
- language is Python
- functions named `add` and `divide` exist
- a type named `Calculator` exists
- methods named `add` and `__init__` exist on that type
- a property named `value` exists

The test does not currently assert `reset`, the module docstring, or
parameter names. That does not mean those facts are absent. It means the
fixture is a smoke test. When you change the parser, add assertions
before you add cleverness.

`calculator/__init__.py` re-exports:

```python
"""Tiny calculator package used as a LightDocBot sample."""

from calculator.ops import Calculator, add, divide

__all__ = ["Calculator", "add", "divide"]
```

The Python parser will see a module docstring and no classes or
functions of its own (imports are not functions). `__all__` is an
assignment; depending on whether it is treated as a field, you might see
a property named `__all__` with visibility public. That is a quirk of
the assignment-harvesting branch. It is a good reminder that “document
everything at class body and module body” is not the same as “document
the public API a human meant.” A future Python parser might skip dunder
assignments at module level. Today’s tests do not fail either way
because they parse `ops.py` directly, not `__init__.py`.

## 7.7 C# parser: structural scan and XML docs

`csharp_parser.py` does not host Roslyn. It performs a structural scan:
namespaces, types, constructors, methods, properties, brace matching,
and `///` XML documentation comments. Ordinary comments are stripped in
a way that tries to keep doc lines associated with the right
declarations.

This will miss exotic syntax, source generators, and clever partial-class
layouts. It will succeed on the straightforward public API shapes that
dominate many internal libraries and teaching samples. The design bet is
explicit: ship a useful scanner behind `ILanguageParser`, tell the truth
about limits, and leave room for a Roslyn-backed adapter later without
changing `ApiModel` or the planners.

When you write your own C# strategy, invest first in declaration
recognition and doc comment association. Fancy type system fidelity can
wait until operators complain about a concrete miss.

### 7.7.1 Regular expressions as a grammar of convenience

The file starts with patterns that are easier to quote than to
romanticize:

```python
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
```

These patterns assume a style close to the toy: types with braces,
methods with parentheses, properties with `{ get; }` or
`=>` expression bodies for `Value`. They will stumble on attributes that
span lines in odd ways, on file-scoped namespaces with different
shapes, and on records. File-scoped `namespace Foo;` may still match
`_NAMESPACE_RE` because it only looks for `namespace Name`. The toy uses
a block namespace.

`_METHOD_RE` requires the parameter list to contain no nested `)`.
Delegates in parameter types can break that. The toy’s `Add(int left,
int right)` is fine.

### 7.7.2 Comment stripping that keeps XML docs

`_strip_comments_keep_docs` is the C# parser’s most important helper. If
docs attach to the wrong line, every summary in Markdown is a lie even
when names are right.

The function walks lines, removes `/* */` blocks (including spanning
lines), collects `///` bodies into a pending list, and when a non-empty
non-doc line arrives, stores `" ".join(pending)` in a dict keyed by that
line’s number. It also strips `//` comments that are not `///`, with a
small state machine that tries not to cut strings.

```python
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
```

Doc lines are replaced with empty strings in the cleaned source so they
do not confuse type and method regexes. Line numbers stay aligned
because empty strings still occupy their rows. That alignment is why
`docs.get(line_number)` later can find the summary for `MathOps.Add`.

The XML regex allows `/// <summary>Adds two integers.</summary>` on one
line, or `/// Adds two integers.` without tags, or a split where
`<summary>` and `</summary>` sit on their own `///` lines and get
dropped as empty markers while the inner text is kept. The toy uses the
split form:

```csharp
/// <summary>
/// Adds two integers.
/// </summary>
public static int Add(int left, int right)
```

Pending becomes `["Adds two integers."]`. The next non-empty line is the
method declaration, and `docs[line_of_method]` gets that sentence.

Block comments inside methods become blank. That is enough for API
extraction because bodies are not semantically interpreted beyond brace
matching at type level.

### 7.7.3 Brace matching for type bodies

```python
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
```

This is not a C# parser. It is a brace counter that ignores braces
inside strings and character literals. Raw string literals, interpolated
strings with nested quotes, and `#if` regions can fool it. The toy
cannot.

Once a type match is found, the parser finds the next `{`, takes the
matching close, and parses the body for members and properties.
Line numbers for the type are computed by counting newlines before the
match start. Member line numbers add the type line to newlines inside
the body before the member match.

### 7.7.4 Namespaces, types, members

```python
def _parse_source(self, path: Path, source: str) -> list[ApiModule]:
    cleaned, docs = _strip_comments_keep_docs(source)
    namespace_match = _NAMESPACE_RE.search(cleaned)
    namespace = namespace_match.group(1) if namespace_match else path.stem
    # ... find types, parse members ...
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
```

C# free functions are not a thing in ordinary C#; top-level statements
exist, but this parser puts `functions=[]` on the module and only
collects types. The toy’s `MathOps` is a static class, not a free
function. `Add` is a method on `MathOps`.

Type kinds map `class`, `interface`, `struct`, `enum` onto `SymbolKind`.
Bases split on commas. Visibility defaults to `"public"` when the regex
group is missing, which is optimistic for C# (class default is
`internal`). The toy specifies `public` explicitly, so tests do not
catch that default.

Constructors use `_CTOR_RE` and require the name to equal the type name.
Methods use `_METHOD_RE` and skip names equal to the type name so
constructors are not double-counted. Return tokens in
`{"if", "for", "while", "switch", "using", "catch"}` are skipped so
control-flow lines that happen to look like methods are ignored.

Properties capture accessor text and set `is_readonly="set" not in
accessors`. The toy’s `public double Value => _value;` may or may not
match `_PROP_RE`, which expects `{ accessors }`. An expression-bodied
property uses `=>`, not braces. That is a real limit: `Value` might be
missing from `ApiProperty` lists depending on whether another regex
path catches it. The C# tests currently assert type names `Calculator`
and `MathOps`, and methods `Add` and `Divide` on `MathOps`. They do not
assert `Value`. If you add a test for `Value` and it fails, you have
found a parser gap worth fixing — or worth documenting as this chapter
does.

Parameters split on commas, strip `this`, `ref`, and `out`, take the
last token as the name and the rest as the type, and treat `=` as a
default. `Calculator(double initial = 0.0)` should yield a parameter
`initial` of type `double` with default `0.0`.

### 7.7.5 Walking the C# toy as a specification

`samples/csharp_toy/Calculator.cs` declares namespace
`LightDocBot.Samples.CSharp`, a static class `MathOps` with `Add` and
`Divide`, and a class `Calculator` with a constructor, `Value`, `Add`,
and `Reset`. XML summaries sit above each public member.

`test_csharp_parser_extracts_types` reads that file, asserts the module
language is C#, asserts type names include `Calculator` and `MathOps`,
asserts `MathOps.kind` is `CLASS`, and asserts methods `Add` and
`Divide`.

When you extend the C# parser, add assertions on `Divide`’s exception
doc only if you start parsing `<exception>` tags. Today `_XML_DOC_RE`
is summary-oriented. The extra `/// <exception ...>` line in the toy
becomes pending text that may concatenate onto the summary for `Divide`.
That concatenation is a quirk: you might see the exception sentence
glued to “Divides two doubles.” It is still better than dropping the
summary.

A Roslyn-backed adapter would replace this file, not `ApiModel`. Keep
the port stable and you can swap mechanisms.

## 7.8 C++ parser: headers as the published surface

`cpp_parser.py` concentrates on headers — `.h`, `.hpp`, and similar —
because C++ libraries usually publish their API through headers. It also
accepts `.cpp`, `.cc`, and `.cxx` because the scanner includes them.
Implementation files may still be scanned depending on configuration,
but overlapping declarations can confuse merge if you are careless.
Prefer documenting the header surface first.

Macros, difficult templates, and overload resolution are outside the
scanner’s ambition. A future clang-based adapter can replace this file
while the rest of the system keeps consuming structured modules. That
replaceability is the reason the parser is an adapter rather than a set
of helpers imported by writers.

### 7.8.1 Patterns and documentation comments

```python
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
```

Namespaces may nest. `_detect_namespace` joins all matches with `::`:

```python
def _detect_namespace(source: str, path: Path) -> str:
    matches = _NAMESPACE_RE.findall(source)
    if matches:
        return "::".join(matches)
    return path.stem
```

The toy header uses `namespace lightdocbot::samples`, which is a single
match containing a colon pair. `findall` returns
`["lightdocbot::samples"]`, and join of one element is that string.
Nested `namespace lightdocbot { namespace samples {` would become
`lightdocbot::samples`. Good.

`_collect_docs` recognizes `///`, `//!`, and `*` continuation lines. It
skips `/**` and `/*!` openers as lines, which means block comments of
that form are only partially harvested unless inner `*` lines match.
The toy uses `///` on free functions and a `/** ... */` block on
`class Calculator`. The class block may therefore attach less
documentation than the free functions. Tests assert type name
`Calculator` and methods, not the class docstring. Honesty again.

`_strip_block_comments` removes `/* */` and `//` while preserving
newlines in block comments so line numbers stay aligned. Docs are
collected from the original source *before* stripping, then lookups use
line numbers computed on the cleaned text. Alignment is the whole game.

### 7.8.2 Classes first, free functions second

`_parse_source` records class body ranges, then skips function matches
that fall inside those ranges so class methods are not also listed as
free functions.

```python
for match in _FUNC_RE.finditer(cleaned):
    start = match.start()
    if any(lo <= start <= hi for lo, hi in class_ranges):
        continue
```

False positives on control-flow are filtered:

```python
if ret.endswith("class") or ret.endswith("struct") or name in {"if", "for", "while"}:
    continue
if ret in {"return", "else"}:
    continue
```

`_FUNC_RE` is greedy in the way regexes are. A line like
`if (denominator == 0.0)` in a `.cpp` file might look like a function
named something unfortunate. The filters exist because the parser is
also run on `.cpp` files. The header toy is mostly declarations ending
in `;`, which the regex accepts.

### 7.8.3 Access labels inside class bodies

C++ default visibility is `private` for `class` and `public` for
`struct`. This parser starts at `private` for every class body it walks,
including structs — another approximation. It then rewrites each line
with a visibility prefix:

```python
current_visibility = "private"
# ...
if stripped.startswith("public:"):
    current_visibility = "public"
    rebuilt.append("")
    continue
# protected / private similarly
rebuilt.append(f"{current_visibility}||{line}")
```

Access labels become empty lines. Member lines become
`public||    double add(double amount);`. Function matching then reads
the prefix back off. Fields use a dedicated regex:

```python
field_re = re.compile(
    r"(?P<vis>public|protected|private)\|\|"
    r"\s*(?P<type>[\w:<>,\s\*&]+?)\s+(?P<name>\w+)\s*;"
)
```

`double value_;` under `private:` becomes a field named `value_` with
visibility private. The toy documents the public methods, not the
private field; the field still enters `ApiProperty` with
`kind=FIELD`. The emitter will list it under Properties if it lists all
properties. That may be more private surface than a human writer would
show. Hybrid extraction currently prefers extra structure over guessed
omission. You can later filter on `visibility == "public"` in the
emitter without changing the parser.

Constructors are names equal to the type name. Destructors
`~Calculator` are `SymbolKind.METHOD` in this code, not a dedicated
destructor kind. `SymbolKind` has no `DESTRUCTOR` value. That is a model
limit, not a regex limit.

Parameters split on commas, treat `void` as empty, split `*`, `&`, and
`&&` with spaces to isolate the name, then rejoin type tokens. It is
rough and good enough for `double add(double left, double right)`.

### 7.8.4 Walking the C++ toy as a specification

Header `samples/cpp_toy/include/calculator.hpp`:

```cpp
#pragma once

namespace lightdocbot::samples {

/// Adds two floating point numbers.
double add(double left, double right);

/// Divides numerator by denominator.
/// @throws std::invalid_argument when denominator is zero.
double divide(double numerator, double denominator);

/**
 * Stateful calculator that tracks an accumulator.
 */
class Calculator {
public:
    /// Construct with an optional starting value.
    explicit Calculator(double initial = 0.0);

    /// Current accumulator value.
    double value() const;

    /// Add amount to the accumulator and return the new value.
    double add(double amount);

    /// Reset the accumulator to zero.
    void reset();

private:
    double value_;
};

}  // namespace lightdocbot::samples
```

`test_cpp_parser_extracts_header` parses this header, asserts language
CPP, free functions `add` and `divide`, type `Calculator`, methods
`add` and `reset`.

The `.cpp` file repeats definitions. If you scan the whole `cpp_toy`
tree, `ApiModelBuilder` will merge by language plus qualified name
`lightdocbot::samples` and *extend* type and function lists. You can
get `add` twice: once from the header, once from the source. The
builder’s conservatism is discussed next. For clean C++ docs, scan
headers only, or add dedupe later. The default include list does include
`.cpp`, so the full toy tree can duplicate. Tests parse the header path
directly and avoid that merge.

## 7.9 `ApiModelBuilder` merge rules across files

`ApiModelBuilder` walks the `ProjectScanResult`, asks the registry for a
parser, collects modules, and merges into one `ApiModel`. The merge key
is language plus qualified name.

```python
def build(self, scan: ProjectScanResult, project_name: str | None = None) -> ApiModel:
    modules: list[ApiModule] = []
    for source_file in scan.files:
        parser = self._registry.resolve(source_file)
        if parser is None:
            logger.debug("No parser for %s", source_file.relative_path)
            continue
        try:
            text = Path(source_file.path).read_text(encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not read %s: %s", source_file.path, exc)
            continue
        parsed = parser.parse_file(source_file.path, text)
        modules.extend(parsed)

    merged = self._merge_modules(modules)
    name = project_name or scan.root.name
    return ApiModel(
        project_name=name,
        root=str(scan.root),
        modules=merged,
        languages=list(scan.languages),
    )
```

Read failures are warnings, not crashes. Parse exceptions are already
soft-failed inside the template method. The builder’s extra `try` is
for I/O.

`languages=list(scan.languages)` uses the scanner’s language set, not
the set of languages that successfully parsed. A scan that found C#
files which all failed to parse still reports `csharp` on the model.
The planner will emit a language index that might list no modules. That
is slightly hollow but consistent with “languages present in the tree.”

Merge:

```python
def _merge_modules(self, modules: list[ApiModule]) -> list[ApiModule]:
    by_key: dict[tuple[str, str], ApiModule] = {}
    for module in modules:
        key = (module.language.value, module.qualified_name)
        existing = by_key.get(key)
        if existing is None:
            by_key[key] = module.model_copy(deep=True)
            continue
        existing.types.extend(module.types)
        existing.functions.extend(module.functions)
        if not existing.doc and module.doc:
            existing.doc = module.doc
    return sorted(by_key.values(), key=lambda m: (m.language.value, m.qualified_name))
```

The first non-empty module docstring wins. Type and function lists
append. The builder does not aggressively deduplicate identical
symbols. Two contributions for the same module append. That conservatism
avoids silent deletion, but it means overlapping header and source
parses can double-list a free function.

Modules are sorted by language value then qualified name so output stays
stable across runs. Page order in the planner follows
`api_model.languages` then modules in that model order. Stable sort here
is how `--skip-llm` sites stop reshuffling between CI runs.

Project naming flows from the job request into the builder so the root
model knows what human title it represents. Empty scans produce empty
models; planners then produce minimal sites (an index, maybe no
language pages) rather than crashing.

`parse_symbols` in the pipeline calls this builder and stores the
result. `build_api_model` is a no-op node for graph clarity. Do not
look for a second merge there.

## 7.10 Accuracy limits said out loud

These parsers inventory structure. They do not prove that two signatures
are semantically equivalent. They do not expand macros. They do not
resolve overloads the way a compiler does. They do not track
runtime-registered plugins. They do not replace mypy, Roslyn analyzers,
or clang-tidy.

Python-specific limits:

- Only top-level classes and functions.
- No inner classes.
- No `typing.overload`.
- Decorators other than `staticmethod`, `property`, and `.getter` are
  ignored as classification signals.
- Module-level assignments can become fake fields (`__all__`).
- Qualified names depend on path heuristics, including a `samples`
  segment trim.
- Type aliases (`NewType`, `TypeAlias`) are not types in `ApiType`.

C#-specific limits:

- Not Roslyn. Regex plus braces.
- File-scoped namespaces, records, source generators, partial classes
  across files (merge will list the type twice), expression-bodied
  properties, attributes, generics with nested `>` noise, and
  `#region` tricks can fail.
- Default visibility assumed `public` when omitted.
- `<exception>` and `<param>` tags are not structured fields.

C++-specific limits:

- Not clang. Regex plus braces.
- Templates are only optionally consumed as a prefix on classes, not
  understood.
- Macros can hide declarations or invent false ones.
- Struct default visibility is treated like class (`private` start).
- Destructors are methods.
- Header plus translation unit scans duplicate symbols.
- Overload sets become multiple `ApiFunction` rows with the same name,
  which is actually closer to truth than collapsing them.

They exist so that language models are not asked to invent method lists
from vibes. Baseline Markdown can therefore remain useful when the model
server is down. Say these limits in operator docs. Users forgive
practical parsers. They do not forgive confident fiction dressed as
reference material.

## 7.11 Toy samples as living specifications

`samples/python_toy`, `samples/csharp_toy`, and `samples/cpp_toy` are
tiny on purpose. They implement the same idea in three languages: free
operations `add` and `divide`, a stateful `Calculator` with an
accumulator, a way to read the value, and `reset`.

That parallel is a curriculum device. When you compare parser outputs,
you are comparing mechanisms, not three unrelated domains. Python uses
`@property value`. C# uses `Value`. C++ uses `value() const`. The
documentation site will have three different member names because the
sources do. A model that “normalized” them to one name would be lying.

Fixtures in `tests/conftest.py` expose the sample paths:

```python
REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLES = REPO_ROOT / "samples"

@pytest.fixture
def python_toy() -> Path:
    return SAMPLES / "python_toy"

@pytest.fixture
def csharp_toy() -> Path:
    return SAMPLES / "csharp_toy"

@pytest.fixture
def cpp_toy() -> Path:
    return SAMPLES / "cpp_toy"
```

When you add a language, add a toy sample the same day and a fixture the
same day. A parser without a fixture becomes folklore that only works on
the author’s laptop. A toy sample also becomes the first demo you show
when teaching the agent, which forces the parser to stay understandable.

`tests/test_orchestrator.py` has a mixed-tree test that copies
`ops.py` and `Calculator.cs` into one temporary root and runs skip-llm
generate. It asserts both `python` and `csharp` appear in
`result.languages`. That test is your proof that Strategy plus merge
works across languages in one job. C++ is not in that mixed test. You
could add it the same way.

## 7.12 How a fourth language should look

Suppose you wanted Go. The work is mechanical if you respect the seams.

1. Add `Language.GO = "go"` to `core/enums.py`.
2. Add `.go` to `ProjectScanner`’s `_EXTENSION_LANGUAGE` and to default
   `include_extensions`.
3. Create `infrastructure/parsing/go_parser.py` subclassing
   `BaseLanguageParser` with `{".go"}`.
4. Implement `_parse_source` that returns `ApiModule` lists. Start with
   package name, exported funcs (`Add` with capital letter), and types.
   Use Go’s own `go/parser` via a subprocess if you must, or a limited
   regex scan like C#. Do not call an LLM.
5. Register `GoParser()` in `ParserRegistry.with_defaults`.
6. Add `samples/go_toy` with `add`, `divide`, and `Calculator`.
7. Add `test_go_parser_extracts_calculator`.
8. Run generate `--skip-llm --skip-html` on that toy.
9. Confirm planner paths like `go/index.md` appear without planner
   edits.

If you skip step 2, the scanner never hands files to the registry. If
you skip step 5, `resolve` returns `None` and the builder logs a debug
skip. If you skip step 7, the parser will rot.

Do not add `GoModule` as a new Pydantic type. `ApiModule` is enough.
Do not add a `go` page kind. `PageKind.LANGUAGE` plus `Language.GO` is
enough.

## 7.13 Beginner laboratory: parse without the graph

You do not need the orchestrator to learn parsers. A mental (or actual)
REPL session looks like this.

Load `ops.py` as text. Call `PythonParser().parse_file(path, text)`.
Print `module.qualified_name`, `[t.name for t in module.types]`,
`[f.name for f in module.functions]`. Find `Calculator` and print
method names and the `value` property.

Repeat with `Calculator.cs` and `CSharpParser`. Repeat with
`calculator.hpp` and `CppParser`.

Then construct `ParserRegistry.with_defaults()`, wrap a `SourceFile`,
and call `resolve`. Confirm the class name you get.

Then scan `python_toy` with `ProjectScanner()`, build with
`ApiModelBuilder(registry).build(scan, "python_toy")`, and print
`len(api_model.modules)` and `api_model.iter_types()`.

That laboratory is exactly what `tests/test_parsers.py` plus
`tests/test_markdown.py` already automate. Reading those tests after
this chapter should feel like reading a summary of what you just did.

## 7.14 What the parsers must never do

They must not import FastAPI, Typer, or LangGraph.

They must not construct an `ILlmProvider` to “ask what this function
means.”

They must not write Markdown.

They must not plan pages.

They must not catch exceptions in three different ways after the base
class already catches them — extra catches inside `_parse_source` are
for local recoveries like a failed `unparse`, not for replacing the
template.

They must not mutate global registries on import.

They must not read files themselves in `_parse_source`; they receive
`source: str`. The builder reads. If a parser starts opening paths, you
will double-read and you will skip the builder’s encoding policy
(`utf-8`).

These negatives keep Strategy honest. A parser that writes Markdown is
no longer a parser.

## 7.15 Package exports and import paths

`infrastructure/parsing/__init__.py` re-exports
`CppParser`, `CSharpParser`, `ParserRegistry`, and `PythonParser`.
Tests often import parsers from their modules directly. Application
code should prefer ports: `ApiModelBuilder` takes `IParserRegistry`.
Composition imports `ParserRegistry` from
`infrastructure.parsing.parser_registry`.

Beginners sometimes import `PythonParser` into a pipeline node “just
this once.” That would freeze the node to one language and skip the
registry. Do not.

## 7.16 Encoding, line numbers, and Windows paths

The builder reads with `encoding="utf-8"`. Samples in this repo are
ASCII-safe. If you parse a C# file saved as UTF-16, the read may throw,
the builder logs a warning, and that file contributes nothing. That is
better than decoding garbage into regexes.

Line numbers are 1-based, from `lineno` on AST nodes or from newline
counts. They are stored on symbols and currently unused by the emitter.
Keep filling them. A future “edit this page” link needs them.

The scanner normalizes `relative_path` with forward slashes. Parsers
receive `path: Path` for the real filesystem path. Qualified names
should not include backslashes; the Python `_module_name` joins with
dots, C# uses namespace dots, C++ uses `::`. Windows developers should
still get the same qualified names as Unix developers for the same
relative tree. The `samples` trim helps the toys; relative-to-root
naming would help everything else.

## 7.17 Reading order inside the parsing package

If you are implementing a fourth language, read in this order:

1. `core/models/api.py` — what you must fill.
2. `core/ports/parser.py` — the methods you must implement.
3. `base.py` — the template you must not bypass.
4. `python_parser.py` — the gold standard of using a real tree.
5. `csharp_parser.py` — how far a structural scan can go.
6. `cpp_parser.py` — headers, access labels, free functions.
7. `parser_registry.py` — how to register.
8. `api_model_builder.py` — how merge will treat your modules.
9. `samples/*_toy` — the size your first fixture should be.
10. `tests/test_parsers.py` — the assertions that define “done.”

Skip compact writer prompts until those ten stops are done. Prompts
cannot fix a missing method.

## 7.18 Chapter close

You now have the shared contract, the template method, the registry,
the Python `ast` walk including parameters and properties, the C#
structural scan including XML doc attachment, the C++ header walk
including access labels and free functions, the merge rules that can
duplicate split declaration files, the accuracy limits said out loud,
and the toys as living specifications.

Chapter 8 takes the `ApiModel` those parsers produce and follows it
through planning, baseline emission, enrichment, validation, and HTML
on `python_toy`. If a type page is missing `divide`, you now know to
blame the parser or the merge, not the theme, and not Qwen.
)
