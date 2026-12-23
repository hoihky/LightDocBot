---
title: Architecture Patterns and Agent Orchestration
order: 9
---

# Chapter 6 — Architecture Patterns and Agent Orchestration

Patterns are useful when they name a decision you already need to make. They are
harmful when they become a scavenger hunt for every textbook label that can be
forced onto a file. LightDocBot uses a small catalog that maps cleanly onto real
modules. This chapter teaches that catalog so you can reproduce the same
decisions when you build an agent from scratch, not so you can recite pattern
names at interviews.

If you are new to software design patterns, do not start by memorizing a
twenty-item list. Start with a practical question: *which part of this program
is allowed to change without rewriting the rest?* LightDocBot’s answer is
visible in the package layout. Language extraction can change. The model host
can change. The HTML generator can change. The documentation job itself — scan,
parse, plan, write, validate, render, finalize — should stay a named procedure.
Every pattern in this chapter exists to keep that procedure stable while the
edges churn.

Keep the repository open beside the book. The files this chapter names are
short enough to read in one sitting. The educational move is to look at a real
class, then ask which decision it encodes. If you cannot point at a file, you
do not yet own the pattern.

## 6.1 What a pattern is, in beginner language

In this book, a “pattern” is not a badge you pin on a class to look
experienced. It is a short name for a collaboration shape you keep
rebuilding. Once the shape has a name, you can point teammates at a
file instead of re-explaining thirty lines of wiring.

When LightDocBot needs several answers to the same question — “what
public API does this file declare?” — and each answer lives in its own
class behind one interface, we call that Strategy. When several parsers
share the same open-file / catch-error ceremony and only the extraction
step differs, we call that Template Method. The names matter only
because they map onto real modules under `src/lightdocbot/`.

Beginners often treat patterns as decorations. They add a `Factory`
class that only constructs one type. They add an `Adapter` that wraps
nothing. They add a `Facade` that is just a longer name for the same
function. LightDocBot tries to avoid that theater. Each pattern in this
codebase has a second variant, a replaceable collaborator, or a seam
that tests already use.

A useful test for any pattern you introduce in your own agent is this:
if you deleted the extra type and inlined the code, would a future
change become harder? If the answer is no, you do not need the pattern
yet. If the answer is yes — because a second language, a second model
host, or a second delivery surface is already real — then name the seam
and keep it thin.

Another beginner habit is to draw UML before writing a port. LightDocBot
reverses that. The ports in `src/lightdocbot/core/ports/` are the
diagrams. `ILanguageParser`, `IParserRegistry`, `IProjectScanner`,
`ILlmProvider`, `IMarkdownEmitter`, `IMarkdownValidator`, and
`ISiteGenerator` are the vocabulary of replaceable work. Read those
files first. They are small. They tell you what the rest of the system
is allowed to depend on.

## 6.2 A pattern catalog mapped to files

The catalog below is the whole set this chapter will keep returning to. Learn
the mapping, then we will unpack each item with original excerpts from this
repository.

Strategy appears as `ILanguageParser` with Python, C#, and C++ implementations
under `infrastructure/parsing/`. Each strategy extracts public surface for one
language family while returning the same module-shaped records. When a fourth
language arrives, you add a strategy; you do not rewrite planners.

Template Method appears in `BaseLanguageParser.parse_file`. The base class
gates extensions, delegates to `_parse_source`, and catches per-file
exceptions. Subclasses implement extraction only. Shared error policy is the
whole point of the template.

Factory appears wherever settings must become a concrete collaborator:
`LlmProviderFactory`, `ParserRegistry.with_defaults`, and `create_app`.
Factories keep construction knowledge out of business methods.

Adapter appears wherever an external mechanism must look like a port.
`OpenAiCompatibleProvider` adapts HTTP chat. `MdWebCliAdapter` adapts a
subprocess. `ProjectScanner` adapts the filesystem. Adapters are allowed to be
ugly; ports stay calm.

Facade appears as `DocumentationOrchestrator` for jobs and as
`DocumentationWriterAgent` for writing. Callers speak one verb.

Builder appears as `PagePlanner` and `MarkdownSiteBuilder`, assembling plans
and Markdown stepwise.

Registry appears as `ParserRegistry`.

Dependency injection appears as visible wiring in `build_container`.

Pipeline and graph appear as LangGraph’s documentation procedure in
`application/pipeline/graph.py` and `application/pipeline/nodes.py`.

Introduce a pattern only when a second variant arrives. One parser does not
need a registry. One model host does not need a factory. Premature pattern
collections are how teaching codebases become unreadable.

## 6.3 Ports as the product catalog

Before Strategy or Adapter mean anything, you need a port. A port is an
abstract interface that describes a capability without describing a vendor.
LightDocBot keeps ports in `core` so application code can depend on them
without importing HTTP clients or subprocess helpers.

Here is the language-parser port from `src/lightdocbot/core/ports/parser.py`.
It asks two questions and nothing else:

```python
class ILanguageParser(ABC):
    """Strategy interface for extracting API symbols from one language."""

    @property
    @abstractmethod
    def language(self) -> Language:
        """Language this parser handles."""

    @abstractmethod
    def can_parse(self, path: Path) -> bool:
        """Return True if this parser should handle *path*."""

    @abstractmethod
    def parse_file(self, path: Path, source: str) -> list[ApiModule]:
        """Parse *source* and return one or more modules/namespaces."""
```

That is Strategy in its thinnest form. The application does not know whether
the implementation uses Python’s `ast` module, a C# regular-expression scan,
or a C++ header walk. It knows that a path plus source text yields a list of
`ApiModule` objects.

The registry port sits beside it in the same file:

```python
class IParserRegistry(ABC):
    """Registry that maps source files to language parsers."""

    @abstractmethod
    def register(self, parser: ILanguageParser) -> None:
        """Register a language parser strategy."""

    @abstractmethod
    def resolve(self, source_file: SourceFile) -> ILanguageParser | None:
        """Find a parser for *source_file*, or None if unsupported."""

    @abstractmethod
    def all_parsers(self) -> list[ILanguageParser]:
        """Return all registered parsers."""
```

Notice what is missing. There is no plugin loader. There is no entry-point
discovery. There is no “auto-register every subclass in this package.” The
port is a list plus a resolve method. Beginners should copy that restraint.
Magic registration looks impressive in a blog post and becomes undebuggable
the first time two parsers claim `.h`.

The scanner port in `core/ports/scanner.py` is even smaller:

```python
class IProjectScanner(ABC):
    """Walks a source root and returns an inventory of parseable files."""

    @abstractmethod
    def scan(self, root: Path) -> ProjectScanResult:
        """Scan *root* and return discovered source files."""
```

The LLM port in `core/ports/llm.py` returns a chat model handle, not a
completion string. That choice matters. Compact writing and deep writing both
need a LangChain-compatible model object. The port therefore answers “give me
a model configured for this deployment,” not “send this prompt.” If the port
had been a `complete(prompt: str) -> str` function, DeepAgents could not have
been plugged in later without rewriting the port.

Markdown ports split emission from validation. `IMarkdownEmitter` can scaffold
placeholders, write a single page, or emit a deterministic site.
`IMarkdownValidator` returns a list of error strings. Those two capabilities
change for different reasons. Emission cares about templates and slugs.
Validation cares about front matter, headings, and relative links. Keeping
them as two ports is a beginner-friendly lesson: if two jobs have different
failure modes, they are not one interface.

`ISiteGenerator` is the MDWeb seam. Application nodes call `generate` with a
Markdown directory, an HTML directory, and a title. They never import
`subprocess`. That is Adapter’s promise: the ugly mechanism lives in
infrastructure; the verb lives on the port.

When you build your own agent, write these port files before you write the
adapters. If you cannot describe the capability without mentioning llama.cpp,
Typer, or MDWeb, the port is still a vendor wrapper wearing an `I` prefix.

## 6.4 Strategy primer: three parsers, one shape

In LightDocBot, Strategy means one shared question with three private
answer sheets. The question is always: what public API does this file
declare? Python fills its sheet with `ast`. C# fills its sheet with a
structural scan. C++ fills its sheet with a header-oriented scan. The
caller only reads the finished sheet shape: `list[ApiModule]`.

`ParserRegistry.with_defaults` is where the strategies are collected:

```python
@classmethod
def with_defaults(cls) -> ParserRegistry:
    return cls([PythonParser(), CSharpParser(), CppParser()])
```

Registration order is policy. `resolve` returns the first parser whose
`can_parse` accepts the path:

```python
def resolve(self, source_file: SourceFile) -> ILanguageParser | None:
    for parser in self._parsers:
        if parser.can_parse(source_file.path):
            return parser
    return None
```

Because Python, C#, and C++ use disjoint extensions in this project, order
is currently a teaching device rather than a conflict resolver. If you
later add a `.h` parser that is more precise than `CppParser`, you must
insert it earlier in the list or `CppParser` will keep winning.

A beginner exercise follows directly from this code. Suppose you wanted a
JSON-schema “language” that extracts object names from `.schema.json` files.
You would subclass `BaseLanguageParser`, claim `.json` or a more specific
suffix, return `ApiModule` records, and call `register`. You would not touch
`PagePlanner`. You would not touch `DocumentationOrchestrator.run`. That is
what Strategy is for.

The tests in `tests/test_parsers.py` treat each strategy as independently
valuable. `test_python_parser_extracts_calculator` never constructs a
registry. `test_csharp_parser_extracts_types` never mentions Python. That
isolation is part of the pattern. A strategy that can only be tested through
the whole pipeline is not a strategy; it is a private helper trapped in a
god class.

## 6.5 Template Method primer: shared parse ceremony

Template Method, in this repository, means the outer parse ritual is shared
and only the language-specific bite is replaceable. `BaseLanguageParser` in
`infrastructure/parsing/base.py` owns that ritual, and it is short enough
to quote in full:

```python
class BaseLanguageParser(ILanguageParser):
    """Shared skeleton: extension gate + safe parse wrapper."""

    def __init__(self, extensions: set[str]) -> None:
        self._extensions = {ext.lower() for ext in extensions}

    @property
    @abstractmethod
    def language(self) -> Language:
        raise NotImplementedError

    def can_parse(self, path: Path) -> bool:
        return path.suffix.lower() in self._extensions

    def parse_file(self, path: Path, source: str) -> list[ApiModule]:
        try:
            return self._parse_source(path, source)
        except Exception:
            logger.exception("Failed to parse %s with %s", path, type(self).__name__)
            return []

    @abstractmethod
    def _parse_source(self, path: Path, source: str) -> list[ApiModule]:
        """Language-specific extraction implemented by subclasses."""
```

Read this as a policy document. Extension gating is shared. Exception
handling is shared. Logging is shared. The hook `_parse_source` is the only
place a language is allowed to be clever. If Python’s `ast.parse` raises, the
job continues with an empty module list for that file. If C#’s scanner
throws, same story. Teams that skip this template end up with three slightly
different definitions of “soft failure,” and then a single broken file aborts
an entire documentation run in one language but not another.

Beginners sometimes copy Template Method by adding six abstract hooks.
Resist that. One hook is enough here because the varying work is one thing:
turn source text into modules. If you later need a second hook — say,
“post-process modules” — add it when two subclasses actually share a
post-process need. Until then, keep the skeleton boring.

`PythonParser`, `CSharpParser`, and `CppParser` all inherit this base. Their
constructors pass the extension set into `super().__init__`. Their
`language` properties return `Language.PYTHON`, `Language.CSHARP`, or
`Language.CPP`. Their `_parse_source` methods do the real work. Chapter 7
walks those methods in depth. This chapter only needs you to see that the
shared ceremony is not duplicated.

## 6.6 Factory primer: construction is a separate skill

Factory, here, is a name for “construction lives in its own doorway.”
LightDocBot opens that doorway wherever settings or mode flags must become
live objects before a stage can run.

`LlmProviderFactory` is the smallest example:

```python
class LlmProviderFactory:
    """Creates ``ILlmProvider`` instances from settings (Factory pattern)."""

    def __init__(self, settings: LlmSettings) -> None:
        self._settings = settings

    def create(self, mode: LlmMode | None = None) -> ILlmProvider:
        return LlmProviderFromSettings.build(self._settings, mode_override=mode)
```

The factory does not chat. It does not write Markdown. It maps `LlmMode` plus
`LlmSettings` onto an `ILlmProvider`. `LlmProviderFromSettings.build` then
picks the local or cloud endpoint and returns `OpenAiCompatibleProvider`.

Why not call `OpenAiCompatibleProvider` from the orchestrator directly?
Because the orchestrator’s job is to run a documentation procedure, not to
know how llama.cpp URLs are normalized. When a second provider class appears
— perhaps a provider that wraps a native llama.cpp binding instead of HTTP —
the factory is the file that changes. `DocumentationOrchestrator.run` keeps
saying `self._create_provider(mode)`.

`ParserRegistry.with_defaults` is a classmethod factory for the default
strategy set. `create_app` in `api/app.py` is a factory for the FastAPI
application: it optionally accepts an `AppContainer`, stores it, and closes
routes over that container. Tests call `create_app(container)` with a
container they built. Production `serve` builds a default container. That is
the Factory Method habit applied to delivery: construction of the app is
separate from definition of the routes.

Beginners overuse factories when construction is trivial. If a class has one
implementation and no settings, `MyThing()` in the composition root is
enough. LightDocBot’s `PagePlanner()` is constructed inline in the
orchestrator for that reason. There is only one planner. A `PagePlannerFactory`
would be costume jewelry.

## 6.7 Adapter primer: making the outside world look like a port

Adapter, in LightDocBot, is the file that teaches a foreign mechanism to
speak a port. llama.cpp’s HTTP server never heard of `ILlmProvider`.
MDWeb’s CLI never heard of `ISiteGenerator`. The filesystem never heard of
`IProjectScanner`. Each adapter is a translator sitting between those
foreign dialects and the inward vocabulary.

`OpenAiCompatibleProvider.create_chat_model` shows the translation work:

```python
def create_chat_model(self) -> Any:
    api_key = self._resolve_api_key()
    base_url = self._endpoint.base_url
    extra_body: dict = dict(self._endpoint.extra_body or {})
    if self._endpoint.disable_thinking:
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
```

The rest of LightDocBot never mentions `ChatOpenAI`, `extra_body`, or
`enable_thinking`. Those names are adapter-private. If LangChain’s OpenAI
wrapper changes its kwargs, this file absorbs the change.

`MdWebCliAdapter` is a subprocess adapter. It resolves a CLI path, builds an
argument list, runs `subprocess.run` with a timeout, and turns non-zero exit
codes into `RuntimeError`. `PipelineNodes.render_html` never sees the command
vector. It calls `self._site_generator.generate(markdown_dir, html_dir,
title=title)`.

`ProjectScanner` adapts `Path.rglob`. It applies include extensions, exclude
directories, language mapping, and stable sort. The scan node in the pipeline
calls `self._scanner.scan(request.source_root)` and stores a
`ProjectScanResult`. If you later scan from a zip file or a git object
database, you write a new adapter and leave the node alone.

Adapters are allowed to be messy. `MdWebCliAdapter._resolve_cli` tries a
configured path, then `shutil.which`, then raises a long `FileNotFoundError`
that tells the operator about `config/local.yaml` and
`LIGHTDOCBOT_MDWEB_CLI`. That message is user experience living in
infrastructure, which is the right layer for it. Do not push those strings
into `core`.

A beginner mistake is to make the adapter smarter than the port. If
`MdWebCliAdapter.generate` started planning pages, you would have fused two
jobs. Keep adapters faithful to one mechanism.

## 6.8 Facade primer: one verb for many collaborators

Facade, here, means callers get one calm verb while many collaborators stay
backstage. LightDocBot keeps two of those verbs especially public.

The job facade is `DocumentationOrchestrator.run`. CLI and HTTP both stop
there. The method resolves LLM mode, constructs a writer, builds
`PipelineNodes`, compiles the graph, invokes it, and maps exceptions or
missing results into `DocJobResult`. Callers do not assemble graphs.

The writer facade is `DocumentationWriterAgent.write_site` (and
`repair_site`). Pipeline nodes do not import `CompactPageWriter` or
`create_deep_agent`. They ask the writer to write or repair. Behind that
verb, compact and deep strategies compete.

Facades stabilize verbs. The temptation, once a facade exists, is to grow
helper methods for every internal knob: `run_scan_only`, `run_without_html`,
`run_with_custom_writer`. LightDocBot instead puts knobs on `DocJobRequest`
(`skip_llm`, `skip_html`, `llm_mode`) and on settings (`writer_mode`). The
facade stays one method. That is a product choice as much as a pattern
choice. If you expose five orchestrator helpers “for flexibility,” you are
usually leaking stages that belong behind the facade.

## 6.9 Builder primer: assembling a site in steps

Builder, in this book, means assemble a product in named steps and only then
hand it over. Two assemblies sit on the documentation path.

`PagePlanner.plan` accepts an `ApiModel` and returns a `PagePlan`. It does
not write files. It creates a root index, a language index for each language,
a module page for each module, and a type page for each type. Paths and
orders are assigned as it walks. The product is a list of `PlannedPage`
objects plus a site title.

`MarkdownSiteBuilder.emit_deterministic` accepts an `ApiModel`, a
`PagePlan`, and an output directory. It walks planned pages, renders each
kind, prepends YAML front matter, and writes files. `write_page` is the
atomic step. `emit_scaffold` is a lighter builder that writes placeholders.
`emit_deterministic` is the builder you want in production.

Builders are not factories. A factory returns a collaborator. A builder
assembles a document or a plan from parts. Mixing the names is how design
conversations become mush. When you say “the planner is a builder,” you mean
it accumulates pages. When you say “the LLM factory is a factory,” you mean
it constructs a provider. Keep those sentences separate.

The slug helper is duplicated on purpose between planner and emitter:

```python
def _safe_slug(value: str) -> str:
    return (
        value.replace("::", ".")
        .replace("/", ".")
        .replace("\\", ".")
        .replace(" ", "_")
    )
```

That duplication is a coupling that tests currently protect. If the planner
encodes a path the emitter does not use, validators report missing files.
Chapter 8 returns to this pairing. The pattern lesson is that two builders
sharing a product language must share encoding rules.

## 6.10 Registry primer: ordered lookup, not plugin magic

A registry is a collection you query by a key or a predicate. LightDocBot’s
`ParserRegistry` is an ordered list of `ILanguageParser` instances.
`register` appends. `resolve` scans. `all_parsers` copies the list.

This is not a service locator for the whole application. Application code
does not ask a global registry for “the emitter” or “the LLM.” Those
collaborators are constructor arguments. The parser registry exists because
the set of languages is open and the lookup key is a file, not a name the
caller already knows.

Beginners sometimes build a registry that maps strings to classes, then
instantiate on lookup. LightDocBot instantiates parsers once in
`with_defaults` and reuses them. Parsers are stateless with respect to a
file: they receive path and source as arguments. Reuse is safe. If you write
a parser that caches the last file on `self`, the registry’s reuse will
surprise you. Keep strategies stateless.

Avoid entry-point discovery on day one. An explicit list in `with_defaults`
is auditable. You can open the file and see Python, C#, C++. You cannot open
an entry-point map and be sure what a user’s environment will load. For a
tool that reads private source, surprise parsers are a supply-chain story
you do not need yet.

## 6.11 Dependency injection primer: visible wiring

Dependency injection, in LightDocBot, is a boring habit: business methods
receive their helpers; they do not build them mid-sentence. The habit is
manual. There is no decorator container, no autowiring, no YAML bean file.
`build_container` in `composition/container.py` is the wiring map:

```python
def build_container(config_path: Path | None = None) -> AppContainer:
    settings = load_settings(config_path)
    scanner = ProjectScanner(settings.scanning)
    registry = ParserRegistry.with_defaults()
    emitter = MarkdownSiteBuilder()
    validator = MarkdownSiteValidator()
    site_generator = MdWebCliAdapter(settings.mdweb)
    llm_factory = LlmProviderFactory(settings.llm)

    orchestrator = DocumentationOrchestrator(
        settings=settings,
        scanner=scanner,
        parser_registry=registry,
        emitter=emitter,
        validator=validator,
        site_generator=site_generator,
        llm_factory=llm_factory,
    )
    return AppContainer(settings=settings, orchestrator=orchestrator)
```

Read this function as architecture documentation. Settings load first.
Adapters are constructed from slices of settings. The orchestrator receives
ports (by type in its constructor) even though the values are concrete
adapters. Tests call `build_container()` and then `orchestrator.run(...)`.
The API can hold one `AppContainer` for process lifetime. The CLI builds a
container per `generate` invocation.

`AppContainer` itself is a tiny dataclass:

```python
@dataclass
class AppContainer:
    """Hold constructed application services."""

    settings: AppSettings
    orchestrator: DocumentationOrchestrator
```

It is not a kitchen sink. Nodes, writers, and parsers are not hanging off
the container for random import. If a test needs a narrower graph, it can
construct `PipelineNodes` directly. The composition root is the default
assembly, not the only assembly.

When you copy this into your own agent, resist the urge to put a service
locator in `core`. Injection is a composition concern. Core should not know
that a container exists.

## 6.12 Pipeline and graph primer: named stages instead of a script

A pipeline, for this job, is a named parade of stages that pass one shared
order slip. A graph is that parade with permission to fork. LightDocBot uses
LangGraph’s `StateGraph` so operators can say the stages out loud:
`scan_tree`, `parse_symbols`, `build_api_model`, `plan_pages`,
`write_markdown`, `validate_markdown`, `render_html`, `finalize`.

`build_documentation_graph` is the assembly:

```python
def build_documentation_graph(nodes: PipelineNodes) -> Any:
    """Create and compile the documentation StateGraph."""
    graph: StateGraph = StateGraph(PipelineState)

    graph.add_node("scan_tree", nodes.scan_tree)
    graph.add_node("parse_symbols", nodes.parse_symbols)
    graph.add_node("build_api_model", nodes.build_api_model)
    graph.add_node("plan_pages", nodes.plan_pages)
    graph.add_node("write_markdown", nodes.write_markdown)
    graph.add_node("validate_markdown", nodes.validate_markdown)
    graph.add_node("render_html", nodes.render_html)
    graph.add_node("finalize", nodes.finalize)

    graph.set_entry_point("scan_tree")
    graph.add_edge("scan_tree", "parse_symbols")
    graph.add_edge("parse_symbols", "build_api_model")
    graph.add_edge("build_api_model", "plan_pages")
    graph.add_edge("plan_pages", "write_markdown")
    graph.add_edge("write_markdown", "validate_markdown")
    graph.add_conditional_edges(
        "validate_markdown",
        route_after_validate,
        {
            "write_markdown": "write_markdown",
            "render_html": "render_html",
        },
    )
    graph.add_edge("render_html", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()
```

A linear script could do this work. The graph’s value is that branching
policy has a name, `route_after_validate`, and that each node returns a
partial state update instead of mutating a global. Beginners should notice
`build_api_model`: the node returns `{}` because merge already happened
inside `ApiModelBuilder`. The node exists for graph clarity. That is an
honest comment in the source. Named no-ops are cheaper than hiding
normalization inside the parse node where readers will not look for it.

`PipelineState` is a `TypedDict` with optional keys. It carries the request,
scan, api model, page plan, directories, validation errors, write attempts,
used-llm flag, result, accumulated errors, and an extras bag. Nodes return
only the keys they own. LangGraph merges those updates into the shared
state.

## 6.13 When not to introduce a pattern

Pattern catalogs become harmful when every file must wear a badge. This
project leaves several things unpatterned on purpose.

`PagePlanner` is a single class with a `plan` method. There is no planner
strategy hierarchy.

`ApiModelBuilder` is a single class. Merge rules live in `_merge_modules`.
There is no `MergePolicy` interface.

`CompactPageWriter` is a concrete loop. It is not hidden behind a
`IPageEnricher` port because the writer facade already branches on
`WriterMode`.

Enums in `core/enums.py` are just enums. They are not a State pattern
machine.

Logging is the standard library. There is no `ILogger` port.

These omissions are as instructive as the patterns you do see. A pattern
without a second variant is premature. Add the seam when the second variant
is real, tested, and forced by a product need.

If a teammate proposes “let’s add a visitor for ApiModel,” ask which
operation currently requires double dispatch. Iteration today is ordinary
Python `for` loops in the planner and emitter. A visitor would add types
without adding flexibility.

## 6.14 The orchestrator as facade, line by line

Open `src/lightdocbot/application/services/documentation_orchestrator.py`.
The class docstring says it is a facade that runs a documentation job
through the LangGraph pipeline. The constructor stores settings and ports.
It does not run anything yet. That split — construct once, run many times —
is why the API can hold an orchestrator on the container while the CLI
builds a fresh container per command.

`run` begins by resolving LLM mode:

```python
def run(self, request: DocJobRequest) -> DocJobResult:
    mode = request.llm_mode or self._settings.llm.mode
    request = request.model_copy(update={"llm_mode": mode})
```

The request that entered may have `llm_mode=None`. After this copy, the
pipeline state always sees an explicit mode. Downstream finalize can put
that mode on `DocJobResult`. CLI and HTTP both benefit: an omitted flag
means “use settings,” not “leave the field mysteriously empty.”

Next, the orchestrator constructs per-job collaborators that depend on
mode:

```python
llm_provider = self._create_provider(mode)
writer = DocumentationWriterAgent(
    llm_provider=llm_provider,
    emitter=self._emitter,
    agent_settings=self._settings.agent,
)
nodes = PipelineNodes(
    settings=self._settings,
    scanner=self._scanner,
    api_model_builder=ApiModelBuilder(self._parser_registry),
    page_planner=PagePlanner(),
    writer=writer,
    emitter=self._emitter,
    validator=self._validator,
    site_generator=self._site_generator,
)
graph = build_documentation_graph(nodes)
```

This is a mini composition root inside the facade. Scanner, registry,
emitter, validator, and site generator were injected at orchestrator
construction because they do not depend on the request’s LLM mode. Writer
and nodes do, so they are built here. `ApiModelBuilder` is also built here
because it is a cheap, stateless wrapper around the registry.

Initial state is deliberately small:

```python
initial: PipelineState = {
    "request": request,
    "write_attempts": 0,
    "errors": [],
    "validation_errors": [],
}
```

Everything else — scan, api model, plan, directories, result — is produced
by nodes. Starting with empty lists for errors means finalize can always
extend them without `None` checks exploding. `write_attempts` starts at
zero so the write node’s increment becomes one on the first pass.

The invoke is wrapped:

```python
try:
    final_state: PipelineState = graph.invoke(initial)
except Exception as exc:
    logger.exception("Documentation job failed")
    return DocJobResult(
        status=JobStatus.FAILED,
        source_root=request.source_root,
        markdown_dir=request.markdown_dir,
        html_dir=request.html_dir,
        project_name=request.project_name,
        message=str(exc),
        errors=[str(exc)],
        llm_mode=mode,
    )
```

This is the last wall between a crashing pipeline and a process that must
print a table or return JSON. Nodes already handle many soft failures.
This `except` is for unexpected exceptions: a missing source root from the
scanner, an MDWeb timeout that was not converted, a bug. The result still
carries paths so operators know where artifacts might have landed.

If the graph finishes without a `result` key, the facade synthesizes
failure:

```python
result = final_state.get("result")
if result is None:
    return DocJobResult(
        status=JobStatus.FAILED,
        source_root=request.source_root,
        message="Pipeline finished without a result",
        errors=["Pipeline finished without a result"],
        llm_mode=mode,
    )
return result
```

That branch exists because `finalize` is the node that is supposed to write
`result`. If someone compiles a graph that forgets `finalize`, the facade
still returns a typed object instead of `None`.

`_create_provider` is a one-liner that keeps the factory behind the
orchestrator:

```python
def _create_provider(self, mode: LlmMode) -> ILlmProvider:
    return self._llm_factory.create(mode)
```

Facades stabilize verbs. Keep `run` boring. The boringness is the feature.

## 6.15 Why CLI and API both stop at `run`

`main.py`’s `generate_cmd` builds a `DocJobRequest` from Typer arguments
and calls `container.orchestrator.run(request)`. It then prints a Rich
table and, if status is not `SUCCEEDED`, raises `typer.Exit(code=1)`.

`api/app.py`’s `generate` route builds a `DocJobRequest` from
`GenerateRequest` and calls the same `orchestrator.run`. It maps
`DocJobResult` into `GenerateResponse`.

Those two translators are allowed to differ. Typer resolves paths and has
`--verbose`. FastAPI checks that `source_root` is a directory and raises
HTTP 400. Neither is allowed to assemble a graph. If the graph gains a
metrics node, neither Typer nor FastAPI needs to know.

This is not laziness. This is how you prevent two subtly different
documentation engines from evolving in parallel. Agent projects that skip
the facade often grow a “CLI pipeline” and an “API pipeline” that share
eighty percent of their bugs and none of their tests.

`tests/test_orchestrator.py` talks to the facade. So does
`tests/test_api.py`, through HTTP. The skip-llm, skip-html job on
`samples/python_toy` is the contract both surfaces must honor. When you
change `run`, those tests are the ones that should fail first.

## 6.16 Collaboration without circular dependencies

Draw the allowed arrows before you add a convenience import.

Core models and ports depend on the standard library, Pydantic, and enums.
They do not import FastAPI, Typer, LangGraph, or parser implementations.

Application services depend on core and on ports. `ApiModelBuilder` depends
on `IParserRegistry`. `DocumentationWriterAgent` depends on `ILlmProvider`
and `IMarkdownEmitter`. `PipelineNodes` depend on application services and
ports. `build_documentation_graph` depends on nodes and state.

Infrastructure adapters depend on core models and ports, plus messy
libraries: `ast`, `httpx` via LangChain, `subprocess`, the filesystem.
Parsers must not import FastAPI. The MDWeb adapter must not import Typer.

Composition depends on everyone because wiring is its job. That is the one
place a cyclic feeling is allowed: it imports concrete adapters and the
orchestrator. Nothing in core should import `composition`.

Delivery mechanisms depend on composition and the facade. `main.py`
imports `build_container` and `DocJobRequest`. `api/app.py` imports
`build_container`, schemas, and `DocJobRequest`. Pipeline nodes must not
import `api.schemas`.

Forbidden edges are the real architecture diagram:

- Parsers must not import FastAPI.
- Writers must not import Typer.
- Core must not open sockets.
- DeepAgents tools must not re-enter the outer LangGraph module to “just
  rescan.”
- Compact writer must not import `create_deep_agent`.
- `ILanguageParser` implementations must not construct an LLM client
  “because they might want to ask a question.”

Cycles begin as conveniences and end as release blockers. When you feel a
convenience import forming, ask which port is missing. Usually the answer
is a narrow query method on an existing model, not a new cross-layer reach.
`ApiModel.find_module` and `ApiModel.find_type` exist so tools.py does not
reach into parser internals.

A practical way to check yourself is to open a file and list its imports.
`python_parser.py` imports `ast`, `Path`, enums, API models, and
`BaseLanguageParser`. That is a healthy adapter. If it imported
`DocumentationOrchestrator`, you would have inverted the system: extraction
would know about jobs.

`tools.py` imports `json`, `Path`, `ApiModel`, `PagePlan`, and
`IMarkdownEmitter`. It does not import `StateGraph`. The deep writer’s
tools are a specialist’s bag, not a back door into the outer procedure.

## 6.17 Nested collaboration: procedure outside, specialist inside

Diagrams that show only the outer graph under-teach this nesting. Diagrams
that show only the tool loop over-teach autonomy. Draw both.

The outer procedure is LangGraph: scan, parse, plan, write, validate,
render, finalize. It is a business checklist. Operators can follow it
without knowing what DeepAgents is.

The inner specialist is the writer. Compact mode iterates planned pages
with isolated chat calls. Deep mode creates a tool-using harness and
invites multi-turn exploration. Both paths live behind
`DocumentationWriterAgent.write_site` and `repair_site`. Both assume
deterministic emission already happened.

Pipeline nodes call the facade and remain ignorant of DeepAgents imports.
That ignorance is a gift when you disable deep mode, when the import fails,
or when you replace DeepAgents with `create_react_agent`. The node still
says `self._writer.write_site(...)`.

If you are building from scratch, implement the outer procedure first with
`--skip-llm` equivalent behavior. Only then add an inner writer. Teams that
start with a tool-using agent and try to “add structure later” usually
discover that the agent has become the architecture, which means there is
no architecture.

## 6.18 Compact loops and deep harnesses behind one writer facade

Open `application/agents/doc_writer.py`. `write_site` is the policy method:

```python
def write_site(
    self,
    *,
    api_model: ApiModel,
    page_plan: PagePlan,
    markdown_dir: Path,
    use_llm: bool = True,
) -> bool:
    """Write Markdown pages. Returns True if an LLM pass ran successfully."""
    markdown_dir.mkdir(parents=True, exist_ok=True)

    # Always emit a deterministic baseline so the pipeline works offline.
    self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)

    if not use_llm:
        logger.info("Skipping LLM writer; deterministic Markdown only.")
        return False

    mode = self._agent_settings.writer_mode
    if mode is WriterMode.COMPACT:
        return self._write_compact(api_model, page_plan, markdown_dir)
    return self._write_deep(api_model, page_plan, markdown_dir)
```

Three decisions are packed here, and you should copy all three.

First: always emit a deterministic baseline. The site exists before any
model is called. Offline demos work. Enrichment failures have a floor.

Second: `use_llm` is a job flag, not a settings surprise. The pipeline node
passes `use_llm = not request.skip_llm`. Operators can freeze the non-model
half of the system.

Third: writer mode chooses compact or deep *after* the baseline. Deep mode
is not a different documentation product. It is a different enrichment
strategy over the same pages.

The return value is a boolean, `used_llm`, stored on pipeline state. It is
not a status enum. Finalize does not currently fail the job just because
enrichment skipped. Baseline success can still be `SUCCEEDED` if validation
passes. That is a product choice: deterministic docs are real docs.

## 6.19 The compact writer loop in orchestration terms

`CompactPageWriter.enrich_site` is a for-loop over `page_plan.pages`. For
each page it loads the baseline draft, builds a JSON or list fact block,
invokes the chat model with `_COMPACT_SYSTEM` plus a human prompt, normalizes
the output, and writes through the emitter only when content changed.

Failures are local:

```python
except Exception as exc:
    logger.warning(
        "Compact writer skipped %s (%s)",
        page.relative_path,
        exc,
    )
```

One bad page does not abort the site. The baseline remains. That is how
small local models remain viable: bounded context, no tool schemas, no
multi-turn history tax, and a deterministic floor under every call.

The compact system prompt is a contract, not a personality:

```python
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

Orchestration lesson: the compact loop is an application strategy that
still depends on ports (`ILlmProvider`, `IMarkdownEmitter`). It does not
depend on LangGraph. You could call `enrich_site` from a test without
compiling a graph, and `tests/test_compact_writer.py` does exactly that
with a `_FakeProvider`.

`_write_compact` on the facade wraps the loop in one more try/except. If
the whole enrich pass throws, the facade logs a warning and returns
`False`. The baseline stays on disk. The outer graph continues to
validation. Compact failure is not job failure unless validation later
finds a broken site, which the baseline should not be.

## 6.20 The deep writer loop in orchestration terms

`_write_deep` builds a `DocumentationToolset`, creates a deep or react
agent, and invokes a write instruction. On create failure it falls back to
compact. On invoke failure it also falls back to compact. Operators still
selected deep mode; only the harness implementation changed.

```python
try:
    agent = self._create_deep_agent(toolset)
except Exception as exc:
    logger.warning(
        "Could not create deep agent (%s); falling back to compact writer.",
        exc,
    )
    return self._write_compact(api_model, page_plan, markdown_dir)
```

`_create_deep_agent` itself has a nested fallback: try `deepagents.create_deep_agent`,
else `langgraph.prebuilt.create_react_agent`. The system prompt is
`DOC_WRITER_SYSTEM_PROMPT` in both cases. Tools come from
`toolset.as_langchain_tools()`.

The toolset is a specialist’s bag bound to one job: one `ApiModel`, one
`PagePlan`, one markdown directory, one emitter. `list_modules`,
`get_symbol`, `list_planned_pages`, and `read_page` are observations.
`write_page` is the only mutation, and it goes through `IMarkdownEmitter`,
not through a raw `Path.write_text` from the model’s imagination of a
filesystem.

Orchestration lesson: the deep loop is nested inside the write node, not
replacing the graph. Do not let a tool call `scan_tree`. Do not give the
agent a shell. Observation tools outnumber mutation tools four to one in
this repository, and that ratio is a teaching device.

Context pressure is an orchestration constraint. Tool schemas, system
prompt, history, and symbol JSON share one window. Compact mode exists
because that window is often too small on local llama.cpp deployments.
`AgentSettings.writer_mode` defaults to `compact` for that reason. Deep
remains available for stronger hosts. Your own agent should make the same
honesty explicit in config comments.

## 6.21 Repair as a second verb on the same facade

`repair_site` is not `write_site` with a different prompt only. Compact
repair re-emits deterministic pages and re-runs compact enrichment. Deep
repair invokes the tool-using agent with `build_repair_instruction(errors)`
and, on failure, re-emits the deterministic baseline.

```python
def repair_site(
    self,
    *,
    api_model: ApiModel,
    page_plan: PagePlan,
    markdown_dir: Path,
    errors: list[str],
) -> None:
    if not errors:
        return
    if self._agent_settings.writer_mode is WriterMode.COMPACT:
        self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
        self._write_compact(api_model, page_plan, markdown_dir)
        return
    # ... deep repair with fallback to emit_deterministic ...
```

Why re-emit on compact repair? The comment in source says validation
usually needs front matter or headings which the deterministic baseline
already satisfies after rewrite. Enrichment is invited again, but the
structural floor is restored first. That ordering matches the product
rule: structure first, prose second.

Deep repair is more surgical in intent. The prompt lists validator error
strings and tells the agent to fix only what is broken by reading and
rewriting pages. That only works if validator messages are specific.
“Missing planned page: python/calculator/index.md” is actionable.
“Site is bad” is not.

The facade returns `None` from repair. Success is defined by the next
`validate` call in the node, not by the writer’s optimism.

## 6.22 State, retries, and repair policy

`PipelineState` carries `write_attempts` and `validation_errors`. The write
node increments attempts and clears validation errors so a fresh write
does not inherit stale complaints:

```python
def write_markdown(self, state: PipelineState) -> PipelineState:
    # ...
    attempts = int(state.get("write_attempts") or 0) + 1
    use_llm = not request.skip_llm
    used = self._writer.write_site(...)
    return {
        "markdown_dir": str(markdown_dir),
        "write_attempts": attempts,
        "used_llm": used,
        "validation_errors": [],
    }
```

`validate_markdown` may call `repair_site` while attempts remain within
`max_write_retries`, then validate again:

```python
errors = self._validator.validate(markdown_dir, plan)
if errors:
    logger.warning("Markdown validation issues: %s", errors)
    max_retries = self._settings.agent.max_write_retries
    attempts = int(state.get("write_attempts") or 0)
    if attempts <= max_retries:
        self._writer.repair_site(...)
        errors = self._validator.validate(markdown_dir, plan)
return {"validation_errors": errors}
```

Default `max_write_retries` is 2 in `AgentSettings`. After a normal first
write, `attempts` is 1, which is `<= 2`, so one in-node repair can run.
That is the real retry in typical jobs.

A conditional edge can send control back to `write_markdown`:

```python
def route_after_validate(state: PipelineState) -> str:
    """Conditional edge: retry write or continue to HTML render."""
    errors = state.get("validation_errors") or []
    attempts = int(state.get("write_attempts") or 0)
    # Nodes already attempted one repair inside validate; only loop for fresh rewrite.
    if errors and attempts < 1:
        return "write_markdown"
    return "render_html"
```

After a normal first write the attempt counter is at least 1, so this edge
is usually inert. The comment in source is the documentation of split
policy: in-node repair is real; graph-loop retry is a leftover latch for
the case where write somehow did not increment attempts.

Split-brain retry is the hazard. Pick an in-node repair policy or a
graph-loop policy and document which one is real. LightDocBot documents
both in comments and in this chapter so you do not “fix” the edge by
making it loop forever. If you change `attempts < 1` to
`attempts < max_retries`, you will re-run the entire `write_site`, which
re-emits the baseline and re-enriches every page, in addition to the
repair already attempted inside validate. That can be expensive and can
fight itself.

Accumulate typed errors as strings for now. Prefer degraded success with
honest status over exceptions that erase partial artifacts operators still
need. Finalize merges errors and marks `FAILED` when any remain, even if
Markdown and HTML exist on disk:

```python
status = JobStatus.SUCCEEDED if not errors else JobStatus.FAILED
```

HTML generation still ran if `skip_html` was false and render did not
throw. The job can therefore produce a browsable site that the result
calls failed. That is strict and intentional. CLI exit code 1 and API
`status: failed` keep quality visible. Operators should read `errors`
before blaming the model.

## 6.23 How `finalize` turns state into a result

`finalize` is the anti-facade inside the graph: it is allowed to know
every state field it needs to report.

```python
def finalize(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    api_model = state.get("api_model")
    plan = state.get("page_plan")
    errors = list(state.get("errors") or [])
    validation = list(state.get("validation_errors") or [])
    if validation:
        errors.extend(validation)

    status = JobStatus.SUCCEEDED if not errors else JobStatus.FAILED
    result = DocJobResult(
        status=status,
        source_root=request.source_root,
        markdown_dir=Path(state["markdown_dir"]) if state.get("markdown_dir") else None,
        html_dir=Path(state["html_dir"]) if state.get("html_dir") else None,
        project_name=api_model.project_name if api_model else request.project_name,
        languages=[lang.value for lang in (api_model.languages if api_model else [])],
        module_count=len(api_model.modules) if api_model else 0,
        type_count=len(api_model.iter_types()) if api_model else 0,
        page_count=len(plan.pages) if plan else 0,
        message="Documentation generated" if status is JobStatus.SUCCEEDED else "Completed with errors",
        errors=errors,
        llm_mode=request.llm_mode,
    )
    return {"result": result}
```

Notice the defensive `get` calls. If the pipeline failed before plan, page
count is zero rather than an exception. The orchestrator’s outer `except`
still exists for true crashes; finalize handles partial state.

`html_dir` can be `None` when `skip_html` is set, because `render_html`
returns `{"html_dir": None}`. The result model accepts optional paths.
CLI prints an empty HTML cell. API serializes `null`. Both are honest.

`job_id` is not set here. `DocJobResult` defaults it with `uuid4`. Each
run gets an id even when the facade synthesizes failure before finalize.
That is why the Rich table always has a job_id row.

## 6.24 Extensibility playbook

The playbook’s spirit outranks the checklist. Extend at seams. Keep
offline demos green. Refuse features that make the language model the
only authority for structure. If a requested feature cannot survive
`--skip-llm` in some degraded form, ask whether it belongs in this agent
at all.

### New language

Subclass `BaseLanguageParser`. Implement `language`, pass extensions to
`super().__init__`, and write `_parse_source`. Register the instance in
`ParserRegistry.with_defaults` or via `register`. Add
`samples/<lang>_toy` with a tiny public API. Add a test in
`test_parsers.py` that asserts recognizable symbols. Run a generate with
`--skip-llm` on that toy. Confirm `PagePlanner` emitted a language index
and module pages without any planner change.

Do not teach the compact writer a new prompt per language. Symbol JSON is
language-agnostic. Do not teach MDWeb about languages. HTML is a
projection of Markdown.

### New writer mode

Branch in `DocumentationWriterAgent.write_site`. Add a value to
`WriterMode`. Add settings. Keep baseline-first semantics. Add a test
that uses a fake provider if the mode is prompt-shaped, or a fake toolset
if it is tool-shaped. Do not add a third code path in `PipelineNodes`.
The node already does not know compact from deep.

### New LLM host

Extend endpoint settings if the host is still OpenAI-compatible. If it is
not, write a new `ILlmProvider` and teach `LlmProviderFactory` / 
`LlmProviderFromSettings` how to choose it. Keep `disable_thinking` as an
endpoint flag rather than a writer flag; it is a host quirk.

### New HTTP field

Update `GenerateRequest` and map it into `DocJobRequest` in `create_app`.
If the CLI needs the same knob, add a Typer option that sets the same
domain field. Do not let FastAPI schemas leak into pipeline nodes.

### New HTML theme

Change MDWeb settings (`theme_path`, `footer`, `site_title`), not prompts.
If the theme file is missing, the adapter already skips `--theme`. Do not
fail the Markdown job because a theme path was stale.

### New validation rule

Add it to `MarkdownSiteValidator.validate` so both compact and deep
output are judged the same way. Write the error string as if a repair
agent will read it: include the relative path and the missing piece.

### New graph node

Add a method on `PipelineNodes`, `add_node` in
`build_documentation_graph`, and edges. If the node is observational
(metrics), it should not be required for `--skip-llm` success. Put
metrics on `DocJobResult` only after you decide they are part of the
facade’s contract.

## 6.25 A worked collaboration walk on `python_toy`

This is the same vertical slice Chapter 8 will expand. Here we care about
who talks to whom.

The operator runs generate with `--skip-llm --skip-html` on
`samples/python_toy`. Typer builds `DocJobRequest` with
`source_root` pointing at the toy, `skip_llm=True`, `skip_html=True`.
`build_container()` wires adapters. `orchestrator.run` sets llm mode from
settings (unused for writing because skip is set), constructs a writer
anyway, builds nodes, compiles the graph, invokes.

`scan_tree` asks `ProjectScanner` to walk the toy. Exclude dirs do not
swallow `calculator/`. `ops.py` and `__init__.py` appear as `SourceFile`
rows with `Language.PYTHON`.

`parse_symbols` asks `ApiModelBuilder` to resolve parsers. Both files go
to `PythonParser`. Modules merge by language plus qualified name.

`build_api_model` is a named no-op.

`plan_pages` asks `PagePlanner` for an index, a python language index, a
module page, and a type page for `Calculator`.

`write_markdown` asks `DocumentationWriterAgent.write_site` with
`use_llm=False`. Deterministic Markdown is emitted. Compact and deep are
not entered.

`validate_markdown` asks `MarkdownSiteValidator`. Front matter, headings,
and relative links should pass. Repair is not needed.

`route_after_validate` returns `render_html`.

`render_html` sees `skip_html` and returns `html_dir=None` without
touching MDWeb.

`finalize` builds a succeeded `DocJobResult` with page_count > 0.
The orchestrator returns it. Typer prints the table.

No pattern in the catalog was optional in that walk. Strategy chose
Python. Template Method kept parse failures local. Factory was idle for
LLM but present. Adapter scanned the filesystem. Facade hid the graph.
Builder planned and emitted. Registry resolved `.py`. Injection wired it.
The graph named the stages. That is the catalog earning its keep on the
smallest demo.

## 6.26 Beginner pattern drills you can do in this repo

These drills are small on purpose. Each one maps to a file you have now
seen.

Drill 1. Add a debug log in `ParserRegistry.resolve` that prints the
winning parser’s class name. Run the python_toy generate. Confirm
`PythonParser` wins for `ops.py`. You just observed Strategy plus
Registry.

Drill 2. Temporarily raise in `PythonParser._parse_source` for
`__init__.py` only. Run generate with skip flags. Confirm the job still
finishes and `ops.py` symbols remain. You just observed Template Method’s
soft-failure policy. Revert the raise.

Drill 3. Point `create_app` at a container you built in a tiny script and
POST `/generate` with `skip_llm` true. You just observed Factory plus
Facade. `tests/test_api.py` is the finished version of this drill.

Drill 4. Read `route_after_validate` and write on paper what happens when
`write_attempts` is 0 versus 1 versus 2, with and without validation
errors. Then read `validate_markdown` again. If your paper and the code
disagree, believe the code and update your paper. That is the retry
lesson.

Drill 5. Count the tools in `DocumentationToolset.as_langchain_tools`.
Write one sentence explaining why `write_page` goes through the emitter.
If your sentence mentions “the model might invent paths,” you are in the
right neighborhood.

Do not start a fourth language until Drill 2 is comfortable. Extensibility
without a feel for soft failure produces parsers that abort jobs.

## 6.27 Pattern names versus file names

Here is a compact map you can photocopy onto a whiteboard. The left column
is the pattern. The right column is the file (or files) in this
repository.

- Strategy: `core/ports/parser.py`, `infrastructure/parsing/*_parser.py`
- Template Method: `infrastructure/parsing/base.py`
- Factory: `infrastructure/llm/provider_factory.py`,
  `ParserRegistry.with_defaults`, `api/app.py` `create_app`
- Adapter: `openai_compatible.py`, `mdweb/cli_adapter.py`,
  `scanning/project_scanner.py`, language parsers
- Facade: `documentation_orchestrator.py`, `doc_writer.py`
- Builder: `page_planner.py`, `markdown/site_builder.py`
- Registry: `parser_registry.py`
- Dependency injection: `composition/container.py`
- Pipeline / graph: `application/pipeline/graph.py`, `nodes.py`, `state.py`

If you cannot remember a definition, open the file. The definition that
matters is the one this codebase actually implemented.

## 6.28 Common misreadings of this architecture

Misreading 1: “LangGraph is the agent.” LangGraph is the documentation
procedure. The optional agent is inside the write node.

Misreading 2: “DeepAgents scans the repo.” DeepAgents receives tools over
an already-built `ApiModel` and `PagePlan`. Scanning already happened.

Misreading 3: “The orchestrator is a God object.” It stores ports and runs
one method. It does not parse C++. It does not format parameter tables. It
does not invoke MDWeb. Nodes and adapters do those jobs.

Misreading 4: “Factory plus Adapter plus Facade means three layers of
useless wrapping.” Each wrapping has a different reason. Factory selects.
Adapter translates a mechanism. Facade hides a cluster. If you collapse
them into one class, you will re-split them the first time you add a
second LLM host.

Misreading 5: “Retry means the graph loops until the site is perfect.”
Read `route_after_validate`. After a normal write, looping is off. Repair
happens inside validate, once, subject to `max_write_retries`.

Misreading 6: “Ports are for testing only.” Tests benefit, but the product
reason is replaceability: MDWeb, llama.cpp, and language families change
faster than `ApiModel`.

## 6.29 Designing your own agent with this catalog

If you are not documenting APIs — say you are writing a local-first
changelog agent — you can still copy the catalog.

Write ports for the capabilities you will replace: source of truth,
planner, emitter, validator, optional model, optional publisher.

Write a composition root that constructs adapters from settings.

Write a facade that takes a request and returns a result.

Write a graph or even a list of named functions for the procedure.

Put any tool-using loop inside one stage, behind a writer-like facade,
after a deterministic baseline.

Keep core free of sockets.

Add Strategy when the second extractor exists, not before.

That paragraph is the whole architecture course this chapter is trying to
leave you with. The LightDocBot files are a worked example, not a tax you
must pay to use LangGraph.

## 6.30 What to read next in the source tree

Read in this order if you want the catalog to stick:

1. `core/ports/*.py` — the vocabulary.
2. `composition/container.py` — the wiring map.
3. `documentation_orchestrator.py` — the job facade.
4. `application/pipeline/graph.py` then `nodes.py` then `state.py`.
5. `doc_writer.py` then `compact_writer.py` then `tools.py`.
6. `parser_registry.py` and `base.py` as a preview of Chapter 7.

Skip HTML and FastAPI until those six stops make sense. Delivery
mechanisms are rim concerns. Patterns live inward of the rim.

## 6.31 Chapter close

You now have a pattern catalog that maps to real files, an orchestrator
that is actually a facade, a collaboration story that forbids the edges
that ruin agent codebases, two writer loops behind one verb, a retry
policy that is easy to misread, and an extensibility playbook that starts
from seams rather than from prompts.

Chapter 7 opens the parser seam in detail. That is where most of the
agent’s honesty is either won or quietly surrendered. If this chapter
taught you to keep planners ignorant of language syntax, the next chapter
teaches the syntax workers how to stay replaceable without lying about
what they can see.
)
