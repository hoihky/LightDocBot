---
title: High-Level Architecture
order: 2
---

# Chapter 2 — High-Level Architecture

Architecture is the set of decisions that remain expensive to reverse after the demo works. In an ordinary web service that sentence is already true. In an AI agent it is louder, because the demo is unusually easy and the maintenance bill is unusually late. You can paste a repository into a chat window, ask for documentation, and watch fluent Markdown appear. That trick feels like a product. It is not a product. It is a conversation that forgot where facts live.

LightDocBot’s architecture is deliberately conservative: keep domain meaning inward, push I/O outward, and make the documentation job visible as a graph of named stages. This chapter is the blueprint you should copy when building a similar agent from scratch. It is written for people who have never shipped an agent before, and for people who have shipped one too quickly. Both groups tend to skip the same step. They skip naming the job.

A documentation job is not “talk to a model.” A documentation job is a request that names a source tree, a pair of output directories, a few policy flags, and a hoped-for result. The request becomes scan data, then parsed modules, then a page plan, then Markdown, then optional HTML, then a result object that tells an operator what happened. If you can hold that sentence while you read, the rest of the chapter is commentary. If you cannot, keep the sentence on a sticky note. Agents become chaotic when the sentence dissolves into “just call the LLM.”

The files you will keep open while reading this chapter live under `src/lightdocbot/`. The inner circle is `core/`. The use-case ring is `application/`. The messy world is `infrastructure/`. The wiring desk is `composition/container.py`. The two front doors are `main.py` and `api/app.py`. You do not need to memorize every class yet. You need to learn which direction imports are allowed to travel.

## 2.1 The clean-architecture dependency rule

Clean architecture is easier to feel than to define. Imagine you are standing in a kitchen. Recipes, ingredient names, and the idea of “a meal” live in the center of the room. Knives, ovens, delivery apps, and the restaurant’s front door live at the edges. If the recipe for soup starts mentioning a particular brand of stove, you can no longer cook the soup in a different kitchen. The recipe has been contaminated by a tool.

Source code has the same contamination problem. A domain model named `ApiType` should know that types have methods, properties, and a qualified name. It should not know that FastAPI exists. A port named `IProjectScanner` should know that scanning a root path returns a `ProjectScanResult`. It should not know that `pathlib.Path.rglob` is how the current scanner walks a disk. Those details belong to an adapter. Adapters may change every year. Domain meaning should not.

Draw a circle. In the center sit entities and ports: `ApiModel`, `PagePlan`, `DocJobRequest`, `ILanguageParser`, `ILlmProvider`, and similar names. Around that center sits application logic: orchestration, pipeline nodes, writers that depend on ports rather than concrete HTTP clients. Outside that layer sit adapters: filesystem scanners, language parsers, llama.cpp clients, MDWeb subprocess wrappers, YAML loaders. At the rim sit delivery mechanisms: Typer and FastAPI.

The rule is simple to state and easy to violate: source code dependencies point inward. A parser may import a core model. A core model must not import a parser. An API route may call an orchestrator. An orchestrator must not import FastAPI types. When you feel tempted to “just import the adapter here,” stop and ask whether you are teaching the domain about a transport detail.

Here is the same idea as concentric rings. The arrows are imports. They only point toward the center.

```text
  +------------------------------------------------------------------+
  | Delivery: Typer CLI (main.py)  |  FastAPI (api/app.py)           |
  |   "translate flags / JSON into DocJobRequest"                    |
  +------------------------------+-----------------------------------+
                                 | imports
                                 v
  +------------------------------------------------------------------+
  | Composition: build_container() in composition/container.py       |
  |   "the only place allowed to know many concrete classes at once" |
  +------------------------------+-----------------------------------+
                                 | constructs
                                 v
  +------------------------------------------------------------------+
  | Application: orchestrator, LangGraph nodes, writers, planners    |
  |   depends on PORTS, not on httpx / subprocess / FastAPI          |
  +------------------------------+-----------------------------------+
                                 | uses
                                 v
  +------------------------------------------------------------------+
  | Core: models, enums, ports, job request/result                   |
  |   no sockets, no env secrets, no Typer, no LangChain clients     |
  +------------------------------------------------------------------+

  Infrastructure adapters sit beside application, pointing INWARD:
    ProjectScanner -> IProjectScanner
    PythonParser   -> ILanguageParser
    OpenAiCompatibleProvider -> ILlmProvider
    MarkdownSiteBuilder -> IMarkdownEmitter
    MdWebCliAdapter -> ISiteGenerator
```

A mermaid version of the same map is useful when you redraw it on a whiteboard. Notice that `core` has no outgoing arrows to the other packages. That emptiness is the architecture.

```mermaid
flowchart TB
    subgraph delivery [Delivery]
        CLI["main.py Typer"]
        API["api/app.py FastAPI"]
    end
    subgraph composition [Composition]
        BUILD["build_container"]
    end
    subgraph application [Application]
        ORCH["DocumentationOrchestrator"]
        GRAPH["LangGraph pipeline"]
        WRITER["DocumentationWriterAgent"]
    end
    subgraph core [Core]
        MODELS["DocJobRequest ApiModel PagePlan"]
        PORTS["IProjectScanner ILanguageParser ILlmProvider ..."]
    end
    subgraph infra [Infrastructure]
        SCAN["ProjectScanner"]
        PARSE["PythonParser CSharpParser CppParser"]
        LLM["OpenAiCompatibleProvider"]
        MD["MarkdownSiteBuilder"]
        WEB["MdWebCliAdapter"]
    end
    CLI --> BUILD
    API --> BUILD
    BUILD --> ORCH
    ORCH --> GRAPH
    GRAPH --> WRITER
    ORCH --> PORTS
    WRITER --> PORTS
    SCAN --> PORTS
    PARSE --> PORTS
    LLM --> PORTS
    MD --> PORTS
    WEB --> PORTS
    PORTS --> MODELS
```

Why bother? Because agent projects churn at the edges. Model hosts change. CLI flags accumulate. HTML generators evolve. If those changes keep bleeding into the center, every experiment becomes a rewrite. The point of the inward-dependency habit in LightDocBot is not to win an aesthetics contest. It is to keep a parser rewrite from forcing a FastAPI rewrite, and a theme rewrite from forcing a prompt rewrite.

Beginners often hear “dependency inversion” and assume they need a framework. You do not. In Python the inversion is mostly an import habit plus constructor arguments. A pipeline node asks for `IProjectScanner`. The composition root hands it a `ProjectScanner`. The node never writes `from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner`. That one missing import is the difference between a stage that can be tested with a fake scanner and a stage that secretly requires a real disk.

A second analogy helps when the kitchen metaphor wears out. Think of a library. The catalog cards in the middle of the building describe books by title and author. They do not describe the brand of the barcode scanner at the front desk. If you print the scanner’s USB protocol onto the catalog card, you will have to reprint every card when the desk hardware changes. `ApiModel` is a catalog card. `OpenAiCompatibleProvider` is desk hardware.

A third analogy is an embassy. Diplomats in the inner courtyard speak in treaties: `DocJobRequest`, `DocJobResult`, `IMarkdownEmitter`. Couriers at the gate speak HTTP, subprocess argv, and YAML. Composition is the receptionist who introduces a courier to a diplomat. If a diplomat starts dialing HTTP themselves, the embassy no longer has a single place to change the phone system.

LightDocBot maps onto those pictures with almost boring honesty. Look at `src/lightdocbot/core/ports/scanner.py`. The port is eight lines of meaning:

```python
class IProjectScanner(ABC):
    """Walks a source root and returns an inventory of parseable files."""

    @abstractmethod
    def scan(self, root: Path) -> ProjectScanResult:
        """Scan *root* and return discovered source files."""
```

That class does not mention `rglob`, exclude directories, or file size. Those details live in `src/lightdocbot/infrastructure/scanning/project_scanner.py`, where `ProjectScanner.scan` walks the tree, skips `.venv` and `__pycache__`, and builds `SourceFile` records. The application layer, in `PipelineNodes.scan_tree`, only says `self._scanner.scan(request.source_root)`. The node could not care less whether the scanner uses `rglob` or a git index.

The same split repeats for every capability. `ILanguageParser.parse_file` returns `list[ApiModule]`. `PythonParser` uses the standard library `ast` module to fill those modules. `ILlmProvider.create_chat_model` returns “a chat model handle.” `OpenAiCompatibleProvider` builds LangChain’s `ChatOpenAI` against llama.cpp or a cloud endpoint. `ISiteGenerator.generate` takes two directories and a title. `MdWebCliAdapter` shells out with a 120 second timeout. In every pair, the inner name is stable and the outer name is allowed to be ugly.

What does “dependencies point inward” mean in actual Python? It means you can draw a forbidden-import test in your head. Open `src/lightdocbot/core/models/api.py`. Its imports are `pydantic` and `lightdocbot.core.enums`. That is legal. If you ever see `from fastapi import HTTPException` in that file, the center has been punctured. Open `src/lightdocbot/application/pipeline/nodes.py`. Its collaborators are typed as `IProjectScanner`, `IMarkdownEmitter`, `IMarkdownValidator`, and `ISiteGenerator`. That is legal. If you ever see `subprocess.run` inside `render_html`, the node has stolen the adapter’s job.

There is a subtle beginner trap here. People copy a tutorial that puts `ChatOpenAI` construction inside the function that writes the prompt. The code works. Then they want a second model host. Then they want tests that do not hit the network. Then they want the CLI and the API to share the client. Each of those wants requires pulling the construction back out. LightDocBot pulls it out on day one by putting `ILlmProvider` in `core/ports/llm.py` and the LangChain import in `infrastructure/llm/openai_compatible.py`.

Another trap is the phrase “the LLM is the architecture.” It is not. The LLM is a collaborator behind a port, and in LightDocBot it is an optional collaborator. `DocumentationWriterAgent.write_site` always emits a deterministic baseline first. Only then does it ask whether `use_llm` is true. That order is an architectural decision. It says: facts are not allowed to depend on a socket to port 8080.

You can practice the dependency rule with a tiny invented agent that is not LightDocBot. Suppose you are building a “summarize this folder” toy. The wrong first file is `openai_client.py`. The right first files are a request object and a port.

```python
# teaching snippet: a toy agent that still obeys the inward rule
from abc import ABC, abstractmethod
from pathlib import Path
from pydantic import BaseModel


class SummarizeRequest(BaseModel):
    root: Path
    skip_llm: bool = False


class SummarizeResult(BaseModel):
    file_count: int
    summary: str
    errors: list[str] = []


class IFolderReader(ABC):
    @abstractmethod
    def list_texts(self, root: Path) -> list[str]:
        raise NotImplementedError
```

Nothing in that snippet knows about OpenAI. A later adapter can read files. A later writer can call a model. A later CLI can build `SummarizeRequest`. That is the whole trick, scaled down until it fits on an index card. LightDocBot is the same trick scaled up until it fills `src/lightdocbot/`.

When you are unsure whether a new class belongs in `core` or `infrastructure`, ask two questions. First: would this name still make sense if we replaced llama.cpp with a different local server, MDWeb with a different static generator, and Typer with a different CLI kit? If yes, it is probably core or application. Second: does this class open a socket, spawn a process, parse a vendor-specific wire format, or read the environment for secrets? If yes, it is infrastructure. Settings models sit in core because they are the vocabulary of configuration, but the YAML loader that fills them sits in infrastructure. That split is visible in `core/models/config.py` versus `infrastructure/config_loader.py`.

A mermaid sequence diagram makes the runtime version of the rule obvious. Delivery never talks to a parser. Parsers never talk to FastAPI. Everyone talks through the job.

```mermaid
sequenceDiagram
    participant User
    participant CLI as Typer CLI
    participant Box as AppContainer
    participant Orch as Orchestrator
    participant Graph as LangGraph
    participant Ports as Ports/Adapters
    User->>CLI: lightdocbot generate samples/python_toy
    CLI->>Box: build_container(config)
    CLI->>CLI: DocJobRequest(...)
    CLI->>Orch: run(request)
    Orch->>Graph: invoke(initial PipelineState)
    Graph->>Ports: scan / parse / emit / validate / generate
    Ports-->>Graph: scan, ApiModel, files, errors
    Graph-->>Orch: state with DocJobResult
    Orch-->>CLI: DocJobResult
    CLI-->>User: Rich table
```

Misconception: “Clean architecture means I cannot use LangChain types anywhere except infrastructure.” Almost. Application writers in LightDocBot do touch LangChain message objects inside `CompactPageWriter`, because that file is the specialist that talks to a chat model handle. The port still returns `Any` from `create_chat_model` so `core` does not import LangChain. The lesson is not “never see a vendor type.” The lesson is “do not let vendor types become the language of the domain.” `ApiFunction.signature` is domain language. `HumanMessage` is not.

Misconception: “If I put interfaces on everything, I am doing architecture.” Empty interfaces that mirror a single class one-to-one are noise. LightDocBot’s ports exist because a second implementation is plausible: a different scanner, a fourth parser, a cloud versus local LLM, a stub site generator in tests. If you will never replace a thing and you will never test it behind a fake, a port is optional. Introduce the port when the seam is real.

Misconception: “The composition root is a layer that other layers may import freely.” Delivery may import composition. Application should not import `build_container` to construct its own friends. If a pipeline node starts calling `build_container()`, you have created a circular life: the graph builds the container that builds the graph. LightDocBot avoids that by constructing `PipelineNodes` inside `DocumentationOrchestrator.run` from already-injected ports.

Exercise 2.1-A. Open `src/lightdocbot/core/models/job.py` and `src/lightdocbot/api/schemas.py`. Write down which fields exist in both `DocJobRequest` and `GenerateRequest`, and which fields exist only on the HTTP schema. Explain in two sentences why the HTTP schema is allowed to use `str` paths while the domain request uses `Path`.

Exercise 2.1-B. On paper, list every `from lightdocbot...` import in `core/`. Confirm that none of them mention `infrastructure`, `application`, `composition`, `api`, or `main`. If you ever find one, you have found a bug in the architecture, not a style nit.

Exercise 2.1-C. Invent a one-page agent that reviews Git diffs. Draw four rings. Place `DiffRequest`, `IDiffReader`, `ReviewOrchestrator`, and `GitCliAdapter` on the drawing. Check that no arrow points outward.

## 2.2 Package responsibilities and the imports you should forbid

A package is a folder with a job. LightDocBot’s jobs are written on the folder names, which is a kindness you should copy. `core` owns meaning. `application` owns procedure. `infrastructure` owns mechanisms. `composition` owns construction. `api` and `main.py` own translation. If you cannot say the job in one verb, the folder is probably two folders.

`core` owns domain models, enums, ports, and exceptions that mean something in the business of documentation. It should not open sockets, read environment variables for secrets, or know about Typer. Walk the files. `core/enums.py` defines `Language`, `LlmMode`, `SymbolKind`, `JobStatus`, `PageKind`, and `WriterMode`. Those names are the dialect of the product. `core/models/api.py` defines the inventory: parameters, properties, functions, types, modules, and the aggregated `ApiModel`. `core/models/scan.py` defines the pre-parse inventory. `core/models/pages.py` defines the site the writer must produce. `core/models/job.py` defines the job contract. `core/models/config.py` defines settings shapes. `core/ports/` defines the verbs the rest of the system is allowed to depend on.

`application` owns use cases and workflow: the orchestrator, LangGraph construction, writer strategies, and validation policies expressed against ports. `DocumentationOrchestrator` is the facade every front door should speak. `PipelineNodes` are the named stages. `build_documentation_graph` is the wiring of those stages into an executable procedure. `ApiModelBuilder` and `PagePlanner` are deterministic application services. `DocumentationWriterAgent` and `CompactPageWriter` are the narration specialists. They may call a chat model through `ILlmProvider`. They must not construct `ChatOpenAI` themselves, and they must not import Typer.

`infrastructure` owns the messy world: filesystem, HTTP, subprocesses, concrete parsers. `ProjectScanner` walks disks. `PythonParser`, `CSharpParser`, and `CppParser` chew source text. `ParserRegistry` chooses a parser. `MarkdownSiteBuilder` prints baseline Markdown. `MarkdownSiteValidator` checks front matter, headings, and relative links. `MdWebCliAdapter` runs an external CLI. `OpenAiCompatibleProvider` wraps LangChain. `config_loader.py` merges YAML and environment variables. Ugly code is allowed here. Leaking that ugliness inward is not.

`composition` is the only place that is allowed to know about many concrete classes at once, because its job is wiring. Read `src/lightdocbot/composition/container.py` as a cast list, not as cleverness. It constructs settings, a scanner, a parser registry, an emitter, a validator, a site generator, an LLM factory, and an orchestrator, then puts the two long-lived objects into `AppContainer`. Tests can ignore this file and build narrower graphs. Production should prefer it, so construction does not fork.

`api` and the CLI entry in `main.py` are translators. The CLI turns flags into `DocJobRequest` and prints `DocJobResult` with Rich. FastAPI turns JSON into the same request and returns a `GenerateResponse`. Neither translator plans pages. Neither translator parses C#. If you catch a route function calling `PythonParser` directly, you have created a second, unofficial engine.

Forbidden imports are more useful than slogans. Do not import `httpx` from `core`. Do not import FastAPI request models from application pipeline nodes. Do not let a language parser construct an LLM client “because it might want to ask a question.” If a parser needs help, that help should still be a parsing concern, not a chat session.

Here is a BAD example invented for teaching. It looks convenient. It is how agent codebases rot.

```python
# BAD: a core model that learned about FastAPI and disk I/O
from fastapi import HTTPException
from pathlib import Path
from pydantic import BaseModel


class ApiType(BaseModel):
    name: str
    qualified_name: str

    def write_as_http(self, output_dir: str) -> None:
        path = Path(output_dir) / f"{self.name}.md"
        if not path.parent.exists():
            raise HTTPException(status_code=500, detail="missing docs dir")
        path.write_text(f"# {self.name}\n")
```

The class can no longer be used in a CLI-only process without dragging FastAPI along. It can no longer be unit-tested without creating directories. It has two jobs: meaning and delivery. Split them.

```python
# GOOD: core stays boring; delivery translates
from pydantic import BaseModel


class ApiType(BaseModel):
    name: str
    qualified_name: str
    methods: list[str] = []
```

A second BAD example lives at the parser boundary. Beginners often “just ask the model” when a regex fails.

```python
# BAD: parser reaches sideways into the LLM adapter
from lightdocbot.infrastructure.llm.openai_compatible import OpenAiCompatibleProvider
from lightdocbot.core.models.api import ApiModule


class ImaginaryRustParser:
    def parse_file(self, path, source: str) -> list[ApiModule]:
        provider = OpenAiCompatibleProvider(...)  # construction + I/O in a parser
        model = provider.create_chat_model()
        guess = model.invoke(f"extract the public API from: {source[:4000]}")
        return []  # plus whatever the model invented
```

The GOOD shape is the one LightDocBot actually uses. `BaseLanguageParser.parse_file` catches exceptions and returns an empty list. `PythonParser._parse_source` uses `ast.parse`. No chat session is involved. Narrative happens later, after `ApiModel` exists, inside the writer.

```python
# GOOD: parser depends only on core models (from BaseLanguageParser)
def parse_file(self, path: Path, source: str) -> list[ApiModule]:
    try:
        return self._parse_source(path, source)
    except Exception:
        logger.exception("Failed to parse %s with %s", path, type(self).__name__)
        return []
```

A third BAD example is an application node that imports FastAPI types “so it can fail with the right status code.”

```python
# BAD: pipeline node speaking HTTP
from fastapi import HTTPException
from lightdocbot.application.pipeline.state import PipelineState


def scan_tree(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    if not request.source_root.exists():
        raise HTTPException(status_code=400, detail="missing source")
    scan = self._scanner.scan(request.source_root)
    return {"scan": scan}
```

The GOOD version in `src/lightdocbot/application/pipeline/nodes.py` lets the scanner raise `FileNotFoundError`, or lets the API layer check the path before the job starts. FastAPI’s `generate` handler already does that check:

```python
# GOOD: HTTP stays in api/app.py
source = Path(body.source_root).expanduser()
if not source.is_dir():
    raise HTTPException(status_code=400, detail=f"source_root not found: {source}")
```

The corresponding CLI path in `main.py` uses Typer’s `exists=True, file_okay=False` on the `source` argument. Same policy, two translators, zero HTTP types in the graph.

Here is a compact table of import permissions. It is not a linter. It is a teaching checklist.

```text
Importer              May import                         Must not import
--------------------  ---------------------------------  ------------------------------
core                  pydantic, stdlib, core.*           infrastructure, application,
                                                         composition, api, typer,
                                                         fastapi, langchain, subprocess

application           core models/ports/enums,           fastapi, typer, httpx,
                      other application modules,         subprocess, yaml loaders,
                      langgraph (workflow runtime)       ChatOpenAI construction

infrastructure        core, vendor libs, stdlib          fastapi routes, typer.Typer,
                                                         application.pipeline.graph
                                                         (no re-entering the outer graph)

composition           application + infrastructure       (this is the messy-on-purpose
                      + core                             exception: wiring may see all)

api / main.py         composition, core job models,      language parsers, ChatOpenAI,
                      their own framework                MDWeb argv details
```

LightDocBot is mostly faithful to that table. One honest seam is worth naming so you do not pretend the repository is a temple. `DocumentationOrchestrator` in `application/services/documentation_orchestrator.py` type-hints `llm_factory: LlmProviderFactory` and imports that factory from infrastructure. A stricter design would place a tiny `ILlmProviderFactory` port in `core` and keep the concrete factory name out of application. The current code is still far better than constructing `ChatOpenAI` in a node. Treat the seam as a place you could tighten later, not as permission to import adapters everywhere.

Another seam: `CompactPageWriter` imports `langchain_core.messages`. That file is an application specialist that already received an `ILlmProvider`. The vendor type is local to the specialist. The planner and the scanner never see it. That locality is the habit to copy.

Package `__init__.py` files in this repository re-export a few names for convenience. Convenience re-exports are fine when they do not create import cycles. They become harmful when `core/__init__.py` starts importing infrastructure “so callers can write one import.” Do not flatten the architecture into a single barrel file. Beginners love barrel files because they reduce typing. They also hide the dependency rule until a cycle appears at runtime.

When you add a feature, choose a home by asking which sentence from Chapter 1 owns it. “Support Rust public modules” is a parser plus a registry entry, which means infrastructure and a core enum value. “Make the docs funnier” is a writer prompt, which means application agents. “Change the sidebar theme” is MDWeb settings, which means configuration and the site-generator adapter. “Expose a new HTTP field” is `api/schemas.py` plus a translator into `DocJobRequest`. Features that seem to need all four homes at once are usually four features pretending to be one.

A teaching snippet for your own agent’s package tree can be tiny. Resist the urge to create twenty folders.

```text
myagent/
  core/
    models/job.py
    ports/reader.py
  application/
    orchestrator.py
  infrastructure/
    git_reader.py
  composition/
    container.py
  main.py
```

That skeleton is enough to practice forbidden imports. It is closer to LightDocBot than a single `agent.py` file, and closer to shippable than a hexagonal-architecture starter kit with forty empty interfaces.

Misconception: “`infrastructure` is a junk drawer, so any new file can go there.” If the new file contains a policy such as “always emit a baseline before calling the model,” that policy is application. Infrastructure implements how Markdown bytes hit the disk. Application decides when.

Misconception: “Application may import infrastructure as long as I only import factories.” Factories are still concrete. Prefer a port. LightDocBot’s orchestrator currently takes the concrete `LlmProviderFactory`; you can do better in your own agent by declaring `create(mode) -> ILlmProvider` on a port.

Misconception: “Tests justify any import.” Tests may import anything because they are not a runtime layer. Production modules do not inherit that freedom. A unit test that constructs `PythonParser` directly is fine. `PagePlanner` constructing `PythonParser` is not.

Exercise 2.2-A. Write a fake `IProjectScanner` in a test file that returns one `SourceFile`. Run the mental experiment: which production modules can accept your fake without changing their source? The answer should include `PipelineNodes` and `DocumentationOrchestrator`, not `ProjectScanner`.

Exercise 2.2-B. For each of the following one-line ideas, name the package that should own the first file you would create: (1) add `.rs` to include extensions, (2) add a `/jobs/{id}` HTTP route, (3) add a `--json` CLI flag, (4) add a prompt sentence forbidding invented methods, (5) add a 60s timeout around llama.cpp. There is a right-enough answer for each.

Exercise 2.2-C. Invent BAD and GOOD import lists for a “meeting notes agent.” The BAD list should include `openai` inside a Pydantic entity. The GOOD list should put the entity in core and the client in infrastructure.

## 2.3 End-to-end data flow from source root to `DocJobResult`

A job begins as a `DocJobRequest`. That object carries the source root, output roots, project title, LLM mode, and flags such as whether to skip LLM enrichment or HTML generation. The request is domain-shaped. It does not know whether it arrived from a CLI flag set or a JSON body. That ignorance is the point. Two doors, one contract.

Read `src/lightdocbot/core/models/job.py` slowly. Each field is a decision you should make on day one of your own agent.

```python
class DocJobRequest(BaseModel):
    """Input parameters for a documentation generation job."""

    source_root: Path
    markdown_dir: Path | None = None
    html_dir: Path | None = None
    project_name: str | None = None
    site_title: str | None = None
    llm_mode: LlmMode | None = None
    skip_html: bool = False
    skip_llm: bool = False
    config_path: Path | None = None
```

`source_root` is the only required path because you cannot document a tree you have not named. `markdown_dir` and `html_dir` are optional so settings can supply defaults from `AppSettings.output`. `project_name` and `site_title` are optional so the scan root’s folder name and `mdweb.site_title` can fill in. `llm_mode` is optional so the request can defer to `settings.llm.mode`. The two skip flags are first-class policy, not afterthoughts: they are how the architecture encodes degraded success. `config_path` lets an operator point at a YAML file without making the domain parser know about argparse.

The matching result is not a pile of files. It is a structured report.

```python
class DocJobResult(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid4()))
    status: JobStatus = JobStatus.PENDING
    source_root: Path | None = None
    markdown_dir: Path | None = None
    html_dir: Path | None = None
    project_name: str | None = None
    languages: list[str] = Field(default_factory=list)
    module_count: int = 0
    type_count: int = 0
    page_count: int = 0
    message: str | None = None
    errors: list[str] = Field(default_factory=list)
    llm_mode: LlmMode | None = None
```

Counts exist so a Rich table and a JSON response can tell an operator whether the job was empty. `errors` exist so partial work can be reported without pretending success. `job_id` exists so logs and HTTP clients can correlate. `status` uses `JobStatus` from `core/enums.py`: pending, running, succeeded, failed, cancelled. LightDocBot’s current pipeline mainly produces succeeded or failed, but the enumeration is already wide enough for a future queue.

Between request and result sits `PipelineState`. It is the backpack passed from node to node. LangGraph wants a shared state schema. LightDocBot gives it a `TypedDict` in `src/lightdocbot/application/pipeline/state.py`.

```python
class PipelineState(TypedDict, total=False):
    """Mutable graph state passed between pipeline nodes."""

    request: DocJobRequest
    scan: ProjectScanResult
    api_model: ApiModel
    page_plan: PagePlan
    markdown_dir: str
    html_dir: str
    validation_errors: list[str]
    write_attempts: int
    used_llm: bool
    result: DocJobResult
    errors: list[str]
    extras: dict[str, Any]
```

`total=False` means a node may return a partial dictionary. That is how LangGraph reducers typically merge updates: `scan_tree` returns only `{"scan": scan}` and the rest of the backpack remains. Beginners coming from “one big dataclass I mutate in place” need to relearn this. Prefer returning the keys you changed. Do not copy the entire state through every node by habit; it hides what the node owns.

Annotate the backpack field by field, because this is the data flow.

`request` is placed in the initial state by `DocumentationOrchestrator.run`. It never needs to be recomputed. Nodes read it. They should not invent a second request object.

`scan` appears after `scan_tree`. It is a `ProjectScanResult` with `root`, `files`, `languages`, and `skipped_dirs`. Each `SourceFile` has `path`, `relative_path`, `language`, and `size_bytes`. This is not documentation. It is a guest list.

`api_model` appears after `parse_symbols`. Despite the node name, parsing and merging already happen inside `ApiModelBuilder.build`. The model contains `project_name`, `root`, `modules`, and `languages`. Each module contains types and free functions. Each type contains methods and properties. This is the structured heart of the run. If this object is wrong, every later page is theater.

`page_plan` appears after `plan_pages`. `PagePlanner.plan` decides an index page, per-language indexes, per-module pages, and per-type pages. Paths look like `python/python_toy.calculator.ops/types/Calculator.md`. The writer does not decide the sitemap while writing. The plan already exists.

`markdown_dir` and `html_dir` are stored as strings because they are outputs of path resolution, not nested models. `write_markdown` resolves `request.markdown_dir or settings.output.markdown_dir`. `render_html` resolves the HTML directory unless `skip_html` is set.

`validation_errors` is the list returned by `IMarkdownValidator.validate`. Empty means the planned pages look like an MDWeb site: files exist, front matter exists, a heading exists, relative `.md` links resolve. Non-empty may trigger repair.

`write_attempts` starts at 0 in the orchestrator’s initial state. `write_markdown` increments it. The conditional edge `route_after_validate` consults it. Retry policy without a counter is how graphs loop forever.

`used_llm` records whether a writer pass actually talked to a model. Operators debugging `--skip-llm` versus a failed enrichment need that bit.

`result` is written last by `finalize`. If the graph throws before that, the orchestrator catches the exception and builds a failed `DocJobResult` itself.

`errors` is a general bag distinct from `validation_errors`. Finalize concatenates them. Keeping validation separate lets repair logic look at site-rule failures without confusing them with “the scanner raised.”

`extras` is an opaque debug pocket. Use it sparingly. If a value has a real name, give it a real key. Bags that swallow architecture are how TypedDicts become JSON soup.

The transformation along the happy path looks like this.

```text
DocJobRequest
    |  scan_tree
    v
ProjectScanResult          # files + languages
    |  parse_symbols  (ApiModelBuilder + IParserRegistry)
    v
ApiModel                   # modules / types / functions
    |  build_api_model     # currently a clarity no-op
    v
ApiModel (unchanged)
    |  plan_pages
    v
PagePlan                   # PlannedPage list
    |  write_markdown      # baseline + optional LLM
    v
markdown_dir on disk
    |  validate_markdown   # maybe repair_site
    v
validation_errors (hopefully [])
    |  render_html         # unless skip_html
    v
html_dir on disk
    |  finalize
    v
DocJobResult
```

Watch the same flow in the orchestrator, because the backpack is packed there. From `documentation_orchestrator.py`:

```python
def run(self, request: DocJobRequest) -> DocJobResult:
    mode = request.llm_mode or self._settings.llm.mode
    request = request.model_copy(update={"llm_mode": mode})

    llm_provider = self._create_provider(mode)
    writer = DocumentationWriterAgent(
        llm_provider=llm_provider,
        emitter=self._emitter,
        agent_settings=self._settings.agent,
    )
    nodes = PipelineNodes(...)
    graph = build_documentation_graph(nodes)

    initial: PipelineState = {
        "request": request,
        "write_attempts": 0,
        "errors": [],
        "validation_errors": [],
    }
    final_state: PipelineState = graph.invoke(initial)
    return final_state["result"]  # with guards omitted here
```

Notice that LLM mode is resolved before the graph starts. Nodes should not each re-decide local versus cloud. Notice that the writer is constructed per job. A process-wide writer would cache the wrong mode if two HTTP requests disagreed. Notice that initial state is small. Empty lists are present so later `state.get("errors") or []` does not surprise you with `None`.

The CLI packs the request like this, from `main.py`:

```python
request = DocJobRequest(
    source_root=source.resolve(),
    markdown_dir=markdown_dir.resolve() if markdown_dir else None,
    html_dir=html_dir.resolve() if html_dir else None,
    project_name=project_name,
    site_title=site_title,
    llm_mode=llm_mode,
    skip_html=skip_html,
    skip_llm=skip_llm,
    config_path=config,
)
result = container.orchestrator.run(request)
```

The API packs the same object from a JSON body in `api/app.py`. The body’s `source_root` is a string because JSON has no Path type. Translation is the API’s job:

```python
request = DocJobRequest(
    source_root=source.resolve(),
    markdown_dir=Path(body.markdown_dir).resolve() if body.markdown_dir else None,
    html_dir=Path(body.html_dir).resolve() if body.html_dir else None,
    project_name=body.project_name,
    site_title=body.site_title,
    llm_mode=body.llm_mode,
    skip_html=body.skip_html,
    skip_llm=body.skip_llm,
)
```

After `finalize`, the CLI prints a Rich table of `job_id`, `status`, counts, paths, and errors. The API copies the same fields into `GenerateResponse`. If you add a field to the result, you will likely add it in three places: the domain model, the CLI table, and the HTTP schema. That repetition is acceptable. Hiding the domain result behind a private dict is worse.

A miniature teaching pipeline can make LangGraph state less mysterious if you have never used a graph runtime. This invented snippet is not LightDocBot. It shows why returning partial dicts works.

```python
# teaching snippet: a two-node backpack
from typing import TypedDict


class ToyState(TypedDict, total=False):
    text: str
    word_count: int
    summary: str


def count_words(state: ToyState) -> ToyState:
    return {"word_count": len(state["text"].split())}


def fake_summarize(state: ToyState) -> ToyState:
    n = state["word_count"]
    return {"summary": f"{n} words received"}
```

After `count_words`, the backpack has `text` and `word_count`. After `fake_summarize`, it also has `summary`. LightDocBot’s nodes are that pattern with richer types.

What changes at each professional stage, in one sentence each:

Scan turns a directory path into a list of language-tagged files, excluding noise directories listed in `ScanningSettings.exclude_dirs`.

Parse turns each file’s text into `ApiModule` records, swallowing per-file failures so one broken header does not abort the tree.

Merge, inside `ApiModelBuilder._merge_modules`, combines modules that share `(language, qualified_name)` so a C# namespace split across files becomes one module.

Plan turns the merged model into a list of `PlannedPage` objects with stable `relative_path` values that MDWeb can treat as a site.

Write always prints deterministic Markdown first via `IMarkdownEmitter.emit_deterministic`, then optionally enriches page by page.

Validate reads the files back from disk. Disk is the source of truth after writing, not the in-memory string the writer last held.

Render invokes MDWeb only when HTML is requested and Markdown exists.

Finalize counts modules, types, and pages from the in-memory models, not by re-walking the disk, and chooses `SUCCEEDED` or `FAILED` from the combined error lists.

Misconception: “The LLM output is the data flow.” The LLM output is a decoration on Markdown files that already had a plan. If you skip the model, the flow still completes. That is why `--skip-llm` is a supported product mode, not a debug hack.

Misconception: “State should include the chat transcript.” A documentation job’s durable artifacts are files and an `ApiModel`. Transcripts are a writer implementation detail. Putting them on `PipelineState` couples the outer procedure to a particular agent harness.

Misconception: “`DocJobResult` should contain the full `ApiModel`.” Maybe later, for an IDE integration. For CLI and HTTP operators, counts and paths are the right bandwidth. Returning the entire model in JSON can be huge and invites clients to depend on parser internals.

Exercise 2.3-A. Starting from `samples/python_toy` in your head, name the `PipelineState` keys that exist after `plan_pages` and the keys that do not exist yet. Then open `nodes.py` and check.

Exercise 2.3-B. Add a fictional field `duration_ms` to a sketched `DocJobResult`. List every file you would touch in LightDocBot to surface it on both CLI and HTTP.

Exercise 2.3-C. Write a ten-line fake `finalize` that marks `FAILED` if `validation_errors` is non-empty even when `html_dir` is set. Compare it with the real `finalize` in `nodes.py`.

## 2.4 LangGraph pipeline nodes at a glance

LightDocBot’s graph is intentionally close to the operator’s mental checklist. A scan node discovers files. A parse node turns files into structured modules. A plan node decides pages. A write node emits Markdown. A validate node checks site rules. A repair path may rewrite when validation fails in a recoverable way. A render node publishes HTML. A finalize node packages outcomes.

The educational value of the graph is not that graphs are fashionable. The value is that each stage has a name, an input expectation, and a failure story. A linear script can do the same work, but it hides branching policy inside nested `if` statements that grow quietly until nobody wants to touch them.

The construction site is `src/lightdocbot/application/pipeline/graph.py`. Rephrased for teaching, the file does four things: it creates a `StateGraph` parameterized by `PipelineState`, it registers node callables by string name, it draws ordinary edges for the linear spine, and it draws one conditional edge after validation.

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

The string names are part of the product language. Logs, diagrams, and future metrics should use these names, not Python function names that might be refactored. `scan_tree` is a better operator word than `_walk`.

A mermaid flowchart of the compiled graph:

```mermaid
flowchart TD
    start([entry]) --> scan_tree
    scan_tree --> parse_symbols
    parse_symbols --> build_api_model
    build_api_model --> plan_pages
    plan_pages --> write_markdown
    write_markdown --> validate_markdown
    validate_markdown -->|"errors and attempts under 1"| write_markdown
    validate_markdown -->|otherwise| render_html
    render_html --> finalize
    finalize --> stop([END])
```

Now walk the callables in `src/lightdocbot/application/pipeline/nodes.py`. They live on a class, `PipelineNodes`, so they can close over collaborators without stuffing those collaborators into graph state. That is an important beginner lesson. If you put the scanner object into `PipelineState`, you will be tempted to serialize it, log it, or send it across a process boundary. Collaborators belong on the node object. Facts belong in state.

The constructor lists the collaborators the stages share:

```python
def __init__(
    self,
    *,
    settings: AppSettings,
    scanner: IProjectScanner,
    api_model_builder: ApiModelBuilder,
    page_planner: PagePlanner,
    writer: DocumentationWriterAgent,
    emitter: IMarkdownEmitter,
    validator: IMarkdownValidator,
    site_generator: ISiteGenerator,
) -> None:
    ...
```

Every parameter except `settings`, `ApiModelBuilder`, `PagePlanner`, and the writer is a port or an application service. The writer is itself a facade over ports. This constructor is the inner cast list. `build_container` is the outer cast list. The orchestrator stands between them and constructs `PipelineNodes` per job so the writer can bind to this job’s LLM mode.

`scan_tree` reads `state["request"]`, calls `self._scanner.scan`, and returns `{"scan": scan}`. If the root does not exist, `ProjectScanner` raises `FileNotFoundError`. That exception bubbles to the orchestrator’s `try/except` around `graph.invoke`.

`parse_symbols` reads the scan and the request, then calls `ApiModelBuilder.build`. The builder resolves a parser per file through `IParserRegistry`, reads UTF-8 text, and extends a module list. Unreadable files are skipped with a warning. Unknown extensions produce no parser and are skipped. The node returns `{"api_model": api_model}`. The name `parse_symbols` is slightly larger than the function body, because the real parsing loop lives in the builder. That is good. Nodes should be thin.

`build_api_model` returns `{}`. The comment in source says normalization already happened in `ApiModelBuilder`. Why keep the node? Graph clarity. Operators and diagrams get a named stage between parse and plan. You can later hang caching, metrics, or a snapshot-to-disk without renaming the surrounding edges. Empty nodes are not always waste. They are sometimes reservations.

`plan_pages` chooses a site title from `request.site_title` or `settings.mdweb.site_title`, then asks `PagePlanner.plan`. The planner is pure with respect to the filesystem: it only looks at `ApiModel`. That purity makes it easy to test with a hand-built model.

`write_markdown` is the first node that creates durable artifacts. It resolves `markdown_dir`, increments `write_attempts`, sets `use_llm = not request.skip_llm`, and calls `DocumentationWriterAgent.write_site`. It then clears `validation_errors` because a fresh write deserves a fresh validation. Returning `used_llm` lets later debugging see whether enrichment ran.

`validate_markdown` calls `IMarkdownValidator.validate`. If there are errors and `write_attempts` is still within `settings.agent.max_write_retries`, it calls `writer.repair_site` and validates again. That means some repair happens inside the node, not only via the conditional edge. Section 2.8 returns to this split-brain risk. For now, learn both mechanisms exist.

`route_after_validate` is the conditional router:

```python
def route_after_validate(state: PipelineState) -> str:
    errors = state.get("validation_errors") or []
    attempts = int(state.get("write_attempts") or 0)
    if errors and attempts < 1:
        return "write_markdown"
    return "render_html"
```

After a normal first write, `attempts` is at least 1, so the edge usually continues to HTML even if errors remain. In-node repair is the primary healer. The edge is a backstop for a write that somehow never incremented attempts. Reading this function carefully is more educational than memorizing “the graph retries.” Always read the router. Graph pictures lie when counters sit in the picture’s blind spot.

`render_html` respects `request.skip_html`. If skipping, it stores `html_dir` as `None`. Otherwise it resolves the output path, chooses a title from the request or the plan, and calls `ISiteGenerator.generate`. Failures here, such as a missing MDWeb binary, become exceptions and then a failed job result.

`finalize` is the accountant. It gathers `errors` and `validation_errors`, sets `JobStatus.SUCCEEDED` only when the combined list is empty, fills counts from `api_model` and `page_plan`, and returns `{"result": result}`. A job can write files and still be `FAILED`. That honesty matters. Operators should not learn that “files appeared” means “rules passed.”

Why LangGraph instead of a `for` loop over steps? Three reasons that survive contact with this codebase. First, the conditional edge is a first-class object, not a comment in a script. Second, node names are data, which helps logging and teaching. Third, you can later replace `graph.invoke` with a checkpointer or a queue without rewriting the stages. You do not need those features on day one. You need the stages to be nameable on day one.

Why not put the LLM tool loop in this outer graph? Because the outer graph is a business procedure with a stable checklist. The inner deep writer is an optional specialist that may not even import successfully. Nesting those concerns would force every `--skip-llm` run to know about tools. LightDocBot keeps the outer graph boring and hides DeepAgents behind `DocumentationWriterAgent._write_deep`.

A teaching graph for a different agent might have fewer nodes. Do not copy eight stages because this chapter has eight stages. Copy the habit of naming.

```python
# teaching snippet: a three-node review agent
graph = StateGraph(ReviewState)
graph.add_node("collect_diff", nodes.collect_diff)
graph.add_node("review", nodes.review)
graph.add_node("finalize", nodes.finalize)
graph.set_entry_point("collect_diff")
graph.add_edge("collect_diff", "review")
graph.add_edge("review", "finalize")
graph.add_edge("finalize", END)
```

If that review step later needs a “human approve” fork, you add a conditional edge. You do not indent another pyramid of `if` in `main`.

Misconception: “More nodes mean more intelligence.” Nodes are procedure. Intelligence, if any, lives in a writer behind a port. An outer graph with thirty micro-nodes is usually an under-abstracted script.

Misconception: “`build_api_model` returning `{}` proves the graph is fake.” It proves the team valued a stable stage name. You may delete it in a fork. You may also put schema migrations there someday.

Misconception: “Conditional edges replace try/except.” They route on state. Exceptions still exist. LightDocBot uses both: routers for expected validation failure, exceptions for unexpected infrastructure failure.

Exercise 2.4-A. Without looking, list the eight node names in order. Then open `graph.py` and grade yourself. The names are the architecture vocabulary; misspelling them in docs is how teams drift.

Exercise 2.4-B. Trace `write_attempts` from initial state `0` through one successful write. What does `route_after_validate` return if validation still has errors? Quote the comparison `attempts < 1` in your answer.

Exercise 2.4-C. Sketch a ninth node `emit_metrics` between `finalize` and `END`. Which state keys would it read? Would it belong in application or infrastructure if it posted HTTP to a metrics vendor? (The node belongs in application; the poster belongs in infrastructure behind a port.)

## 2.5 Ports and adapters as the product catalog

Ports are the vocabulary of replaceable capability. If you cannot name the capability in a short verb phrase, you are not ready to write the adapter. LightDocBot’s catalog is small on purpose. Each port answers one question.

`IProjectScanner` answers “which files matter?” It lives in `src/lightdocbot/core/ports/scanner.py`. The adapter `ProjectScanner` lives in `infrastructure/scanning/project_scanner.py`. Settings tell it which extensions to include and which directory names to skip. The port does not mention settings. Settings are an adapter constructor concern.

`ILanguageParser` answers “what public API does this file declare?” It exposes `language`, `can_parse`, and `parse_file`. `IParserRegistry` answers “which parser should handle this `SourceFile`?” Those two ports live in `core/ports/parser.py`. Adapters include `PythonParser`, `CSharpParser`, `CppParser`, `BaseLanguageParser`, and `ParserRegistry`. The registry’s `with_defaults` factory is how composition avoids listing parsers in every test, while tests may still construct `ParserRegistry([PythonParser()])` for a narrower world.

`ILlmProvider` answers “how do I obtain a chat model handle configured for this deployment?” Methods: `mode`, `create_chat_model`, `describe`. The adapter `OpenAiCompatibleProvider` normalizes base URLs to end in `/v1`, resolves API keys from `api_key_env` first, and optionally sets `enable_thinking` to false for Qwen-style models. The factory `LlmProviderFactory.create` picks local versus cloud endpoints from `LlmSettings`.

`IMarkdownEmitter` answers “how do I write an MDWeb-ready folder?” It can emit a scaffold, write one page, or emit a full deterministic site from `ApiModel` plus `PagePlan`. `IMarkdownValidator` answers “does this folder look like the planned site?” Both live in `core/ports/markdown.py`. Adapters: `MarkdownSiteBuilder`, `MarkdownSiteValidator`.

`ISiteGenerator` answers “how do I turn Markdown into HTML?” Adapter: `MdWebCliAdapter`, which builds an argv list, applies a 120 second timeout, and raises `RuntimeError` on nonzero exit.

When you create your own agent, write the port signatures before the adapters. If you cannot describe the capability without mentioning a vendor library, the port is probably too concrete. `create_chat_model() -> Any` is slightly embarrassing and also honest: the application wants a LangChain-shaped object without putting LangChain in `core`. A stricter typing fan might define a tiny protocol with `invoke`. LightDocBot chose `Any` and moved on. That is an acceptable engineering compromise if the compromise stays behind the port.

Interface sketches you can copy into a notebook:

```python
# catalog card: scanner
class IProjectScanner(ABC):
    def scan(self, root: Path) -> ProjectScanResult: ...


# catalog card: parser
class ILanguageParser(ABC):
    @property
    def language(self) -> Language: ...
    def can_parse(self, path: Path) -> bool: ...
    def parse_file(self, path: Path, source: str) -> list[ApiModule]: ...


# catalog card: registry
class IParserRegistry(ABC):
    def register(self, parser: ILanguageParser) -> None: ...
    def resolve(self, source_file: SourceFile) -> ILanguageParser | None: ...
    def all_parsers(self) -> list[ILanguageParser]: ...


# catalog card: llm
class ILlmProvider(ABC):
    def mode(self) -> LlmMode: ...
    def create_chat_model(self) -> Any: ...
    def describe(self) -> str: ...


# catalog card: markdown
class IMarkdownEmitter(ABC):
    def emit_scaffold(self, plan: PagePlan, output_dir: Path) -> list[Path]: ...
    def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path: ...
    def emit_deterministic(self, api_model: ApiModel, plan: PagePlan, output_dir: Path) -> list[Path]: ...


class IMarkdownValidator(ABC):
    def validate(self, markdown_dir: Path, plan: PagePlan) -> list[str]: ...


# catalog card: html
class ISiteGenerator(ABC):
    def generate(self, source_dir: Path, output_dir: Path, *, title: str | None = None) -> Path: ...
```

Notice what is absent. There is no `IPromptEngine`. Prompts are application strings in `application/agents/prompts.py`, not a replaceable mechanism. There is no `ILogger`. Python logging is enough. There is no `IConfig`. Settings are a Pydantic model loaded by a function. Ports are for things you swap when vendors or mechanisms change.

A fake adapter is the reason ports exist in tests. Here is an invented scanner you could use in a unit test of `scan_tree` without touching disk:

```python
# teaching snippet: in-memory scanner
class FakeScanner(IProjectScanner):
    def __init__(self, files: list[SourceFile]) -> None:
        self._files = files

    def scan(self, root: Path) -> ProjectScanResult:
        languages = sorted({f.language for f in self._files}, key=lambda l: l.value)
        return ProjectScanResult(root=root, files=self._files, languages=languages)
```

A fake LLM provider is even more valuable, because it keeps tests off the network:

```python
# teaching snippet: silent LLM
class SilentProvider(ILlmProvider):
    def mode(self) -> LlmMode:
        return LlmMode.LOCAL

    def create_chat_model(self):
        raise RuntimeError("tests should set skip_llm or stub the writer")

    def describe(self) -> str:
        return "silent"
```

In real LightDocBot tests, `test_orchestrator.py` often runs with `--skip-llm` semantics by constructing a `DocJobRequest(skip_llm=True)` so the writer never calls `create_chat_model`. That is another architectural gift of the skip flag.

Adapters may be ugly. `MdWebCliAdapter._resolve_cli` tries the configured path, then `shutil.which`, then raises a long `FileNotFoundError` telling the operator to set `config/local.yaml` or `LIGHTDOCBOT_MDWEB_CLI`. That message does not belong on `ISiteGenerator`. Ports stay calm. Adapters speak to operators.

`OpenAiCompatibleProvider._resolve_api_key` prefers environment variables, requires a cloud key, and falls back to the placeholder `"local-unused"` for llama.cpp. That policy is infrastructure. `core` only knows that `LlmEndpointSettings` has `api_key` and `api_key_env` fields.

`BaseLanguageParser` is a Template Method adapter helper: it gates on extensions, calls `_parse_source`, and returns `[]` on failure. Subclasses in `python_parser.py`, `csharp_parser.py`, and `cpp_parser.py` implement extraction. The port does not know about the template. The template is an infrastructure convenience for a family of adapters.

When should you add a new port? When a second mechanism arrives, or when tests need to freeze a mechanism. If you add RSS export and you might later add EPUB, you probably want `ISiteExporter`. If you will only ever write Markdown, a function is enough. LightDocBot’s HTML path is a port because MDWeb is an external binary that will not be the last HTML tool in the universe.

Misconception: “Ports must be `Protocol` types.” Abstract base classes are fine. Protocols are fine. Function types are fine for one-method ports. Pick one style and stay readable. LightDocBot uses `ABC`.

Misconception: “Every class needs an `I` prefix.” Prefixing ports is a teaching signal in this repository. Do not prefix `ApiModel` with `I`. Models are data. Ports are verbs.

Misconception: “An adapter may call another adapter directly.” Sometimes, in infrastructure, a factory constructs a provider. Application code should still see ports. `ParserRegistry` constructing default parsers is acceptable because the registry is already infrastructure.

Exercise 2.5-A. Write an `IClock` port and a `SystemClock` adapter that returns `datetime.now(timezone.utc)`. Then explain whether LightDocBot currently needs this port. (It does not. Do not add it. The exercise is to feel the difference between a real seam and a decorative one.)

Exercise 2.5-B. Read `IMarkdownEmitter.emit_deterministic` and `DocumentationWriterAgent.write_site`. In one paragraph, explain why deterministic emission is on the emitter port rather than on the writer. Hint: the writer must still emit a baseline when the model is down, and tests may emit without constructing a writer.

Exercise 2.5-C. Invent a fourth language parser port implementation named `JsonSchemaParser` that reads `.schema.json` files and returns a synthetic `ApiModule`. List the production files you would touch: parser class, registry `with_defaults`, `Language` enum, scanner extensions, tests. That list is the real cost of a new adapter.

## 2.6 Composition root: `build_container` as the wiring map

Dependency injection in LightDocBot is manual and visible. A composition function constructs settings, scanners, parsers, registries, writers’ dependencies, and the orchestrator, then places them in an `AppContainer`. Tests can build a narrower container. The API can hold one container for process lifetime. The CLI can build a container per invocation.

Avoid “magic” DI frameworks at the beginning of an agent project unless your team already depends on them. The wiring map is documentation. A reader who opens the composition module should understand how the system is assembled without chasing decorators across twelve files.

The entire production map fits in `src/lightdocbot/composition/container.py`. That smallness is a feature.

```python
@dataclass
class AppContainer:
    """Hold constructed application services."""

    settings: AppSettings
    orchestrator: DocumentationOrchestrator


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

Read it as a story. First, settings exist, because every adapter that needs a path or a URL should receive configuration rather than rereading YAML. Second, the scanner receives scanning settings only, not the entire world. Third, the registry comes with default language strategies. Fourth, Markdown emission and validation are stateless enough to construct with no arguments. Fifth, MDWeb receives MDWeb settings. Sixth, the LLM factory receives LLM settings but does not yet open a socket. Seventh, the orchestrator receives ports and the factory. Eighth, the container holds what delivery needs: settings for display, orchestrator for work.

The CLI uses the container like a lunchbox:

```python
container = build_container(config)
# ...
result = container.orchestrator.run(request)
```

The HTTP factory can accept an injected container, which is how tests swap fakes without patching globals:

```python
def create_app(container: AppContainer | None = None) -> FastAPI:
    ...
    box = {"container": container or build_container()}
```

The `box` dictionary exists because FastAPI route closures need a mutable slot. It is not a second DI framework. Do not turn it into a service locator that every module imports. Routes may look in the box. Pipeline nodes may not.

A simplified teaching DI example, invented so you can see the pattern without LightDocBot’s full cast:

```python
# teaching snippet: visible wiring, no framework
class App:
    def __init__(self, reader: IFolderReader, summarizer: ISummarizer) -> None:
        self.reader = reader
        self.summarizer = summarizer

    def run(self, request: SummarizeRequest) -> SummarizeResult:
        texts = self.reader.list_texts(request.root)
        if request.skip_llm:
            return SummarizeResult(file_count=len(texts), summary="(skipped)")
        return self.summarizer.summarize(texts)


def build_app() -> App:
    return App(reader=DiskFolderReader(), summarizer=LlmSummarizer())
```

That `build_app` function is a composition root. `main.py` should call it. The summarizer should not call it. If you remember only one DI rule, remember: construction points inward to runtime, never the other way.

Where should per-job objects be built? Not always in the container. LightDocBot’s writer depends on the request’s LLM mode, so `DocumentationOrchestrator.run` builds `DocumentationWriterAgent` and `PipelineNodes` after resolving mode. The container holds long-lived, process-safe objects. The orchestrator holds job-scoped objects. Mixing those lifetimes is how one HTTP request poisons the next.

```text
Process lifetime (AppContainer)
    settings
    scanner
    parser registry
    emitter
    validator
    site generator
    llm factory
    orchestrator

Job lifetime (inside orchestrator.run)
    resolved DocJobRequest (mode filled)
    ILlmProvider for this mode
    DocumentationWriterAgent
    ApiModelBuilder
    PagePlanner
    PipelineNodes
    compiled graph
    PipelineState
```

Compiling the graph per job is simple and currently cheap. If compilation ever becomes expensive, you could compile a graph that closes over ports and pass job data only via state. Do not optimize that until you measure it. Beginners “cache the agent” too early and then cannot change mode per request.

Composition is also where you resist god objects. `AppContainer` has two fields. If you dump every adapter onto the container so routes can pick them, you have created a toolbox that bypasses the facade. Routes should call `orchestrator.run`. They should not call `container.scanner.scan`.

A second teaching example shows the forbidden reverse direction:

```python
# BAD: a node that constructs the world
def scan_tree(self, state: PipelineState) -> PipelineState:
    container = build_container()  # circular life, hidden I/O, wrong settings
    scan = container.orchestrator._scanner.scan(state["request"].source_root)
    return {"scan": scan}
```

The GOOD node, again, already received `IProjectScanner` in `__init__`. Wiring already happened.

Misconception: “I need pytest fixtures that match the production container exactly.” Integration tests may call `build_container()`. Unit tests should construct the one object they are testing. `PagePlanner()` needs no container.

Misconception: “`dataclass` containers are not real DI.” They are the most readable DI. Real is not a synonym for “uses a framework.”

Misconception: “The composition root may include business `if` statements.” A little policy sneaks in, such as `ParserRegistry.with_defaults()`. Heavy policy, such as “if validation fails, repair,” belongs in nodes. Keep `build_container` linear.

Exercise 2.6-A. Draw the process-lifetime versus job-lifetime lists from this section from memory. Check against `container.py` and `documentation_orchestrator.py`.

Exercise 2.6-B. Imagine adding a metrics adapter. Would you put it on `AppContainer`, pass it into the orchestrator, or only into `finalize`? Defend a choice in three sentences. A good answer injects a port into the orchestrator and then into nodes, and does not hang it off FastAPI state.

Exercise 2.6-C. Write a `build_test_container` sketch that uses `FakeScanner` and a site generator that writes a marker file instead of calling MDWeb. You do not need to run it. Feel the value of ports.

## 2.7 Configuration layers and why order matters

Settings arrive in layers. `config/default.yaml` is portable and safe to commit. It should describe behavior without embedding one developer’s absolute paths or API keys. `config/local.yaml` is machine-local, gitignored, and merged for ordinary operator overrides. Environment variables provide the last mile for secrets and CI, especially cloud API keys. An optional `--config` path exists for experiments.

Merge order is part of the architecture. If defaults overwrite local values, operators will believe their local model URL is active while the process silently talks to something else. LightDocBot’s lesson is blunt: portable defaults first, private overrides later, and never commit the private layer.

The loader is `src/lightdocbot/infrastructure/config_loader.py`. The comment in `load_settings` is worth treating as specification:

```python
# Merge order (later wins): default → optional --config → local → env.
# local.yaml stays last among files so machine secrets/paths are never
# overwritten by a committed or shared config file.
raw = _load_yaml(default_config_path())
if config_path is not None:
    raw = _deep_merge(raw, _load_yaml(Path(config_path)))
raw = _deep_merge(raw, _load_yaml(local_config_path()))
raw = _apply_env_overrides(raw)
```

Deep merge means nested dictionaries combine. If `default.yaml` sets `llm.local.base_url` and `max_tokens`, and `local.yaml` only sets `llm.local.model`, the base URL from default survives. A shallow merge would have replaced the entire `llm` object and dropped the URL. `_deep_merge` is the function that makes layered YAML livable.

```python
def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = dict(base)
    for key, value in overlay.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged
```

Walk a concrete example. `config/default.yaml` says:

```yaml
llm:
  mode: local
  max_tokens: 512
  local:
    base_url: http://127.0.0.1:8080/v1
    model: local-model
    disable_thinking: false
agent:
  writer_mode: compact
```

Your gitignored `config/local.yaml`, copied from `config/local.yaml.example`, might say:

```yaml
llm:
  local:
    model: qwen3-0.8b
    disable_thinking: true
mdweb:
  cli_path: ../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb
  theme_path: ../MDWeb/themes/default
```

After merge, mode is still `local`, `max_tokens` is still 512, the model id is now your machine’s real id, thinking is disabled, and MDWeb points at a sibling checkout. Nothing in `default.yaml` needed to know where you keep MDWeb.

Then environment variables may overlay a few well-known keys:

```text
LIGHTDOCBOT_LLM_BASE_URL   -> llm.local.base_url
LIGHTDOCBOT_LLM_MODEL      -> llm.local.model
LIGHTDOCBOT_MDWEB_CLI      -> mdweb.cli_path
LIGHTDOCBOT_MDWEB_THEME    -> mdweb.theme_path
```

Cloud keys are not copied from YAML into process memory as the preferred path. `LlmEndpointSettings.api_key_env` names `OPENAI_API_KEY` or `LIGHTDOCBOT_LOCAL_API_KEY`. `OpenAiCompatibleProvider._resolve_api_key` reads `os.environ` at client construction. `.env` is loaded once in `load_settings` via `load_dotenv(root / ".env", override=False)`, so a developer’s file can populate the environment without committing secrets. `override=False` means a CI-provided environment variable wins over `.env`. That is the correct default for production-like runs.

Path resolution happens after Pydantic validation. Relative paths are resolved against the project root, except bare command names such as `mdweb`, which stay as PATH lookups. That special case is easy to miss and important: if the loader resolved `mdweb` to `<repo>/mdweb`, a binary on PATH would be ignored.

```python
# Prefer PATH-style bare command names (e.g. "mdweb") without resolving.
if path.parent == Path(".") and path.suffix == "" and "/" not in str(value):
    return path
```

Settings shapes live in `core/models/config.py` even though the loader lives in infrastructure. That split lets application code depend on `AppSettings` without importing YAML. Nested models keep related knobs together: `LlmSettings`, `LlmEndpointSettings`, `MdWebSettings`, `ScanningSettings`, `OutputSettings`, `AgentSettings`. Defaults on the Pydantic models match `default.yaml` closely so an empty config still boots.

Why not a single JSON file with everything? Because three audiences share configuration. The repository audience wants safe defaults. The laptop audience wants absolute paths and model ids. The CI audience wants secrets in the environment. One file cannot serve all three without leaking.

Why not only environment variables? Because nested scanning extension lists are miserable as env vars, and because a YAML file is a document you can review in a pull request. LightDocBot uses env for the last mile, not for the whole furniture set.

A teaching snippet of a dangerous reverse merge order:

```python
# BAD: defaults stomp the operator
raw = _load_yaml(local_path)
raw = _deep_merge(raw, _load_yaml(default_path))  # default wins — operator loses
```

The GOOD order is default first, local later, as in `load_settings`.

Another BAD pattern is committing `local.yaml` “just for the team.” Model ids, sibling checkout paths, and leftover keys will fight across machines. The repository already gives you `local.yaml.example` as the documented skeleton. Copy it. Do not add the copy to git.

Misconception: “Pydantic settings with `env_prefix` replace YAML.” Environment maps flatten poorly onto nested structs unless you adopt a strict naming scheme. LightDocBot’s explicit `_apply_env_overrides` is easier to teach and easier to grep.

Misconception: “`--config` should replace `local.yaml`.” Experiments should not delete machine paths. The loader merges `--config` before `local.yaml` so your laptop’s MDWeb path still applies on top of a shared experiment file. Read that twice. It is a product decision.

Misconception: “Putting `api_key` in YAML is fine if the file is gitignored.” It is slightly fine and still worse than `api_key_env`. Keys in files get copied into bug reports. Environment variables at least have a chance of staying in the shell.

Exercise 2.7-A. Predict the merged `llm.local.model` after default `local-model`, `--config` file with `model: experiment`, `local.yaml` with `model: mine`, and env `LIGHTDOCBOT_LLM_MODEL=from-ci`. Check against the loader. The env overlay wins.

Exercise 2.7-B. Open `config/default.yaml` and count how many absolute paths it contains. The educational answer is zero, aside from a localhost URL which is a network default, not a disk path.

Exercise 2.7-C. Add a fictional env var `LIGHTDOCBOT_WRITER_MODE` in a sketch of `_apply_env_overrides`. Decide whether this is a good idea. A cautious answer: maybe not; writer mode is not a secret, and YAML already expresses it well.

## 2.8 Failure modes and graceful fallbacks

Agent architecture that only describes the happy path is fiction. LightDocBot expects several recoverable failures. The model server may be down. A deep agent may overflow a tiny context window. A single page enrichment may return empty content. MDWeb may hang if invoked under a hostile environment. Validation may find broken links after a write pass. A parser may choke on a generated file. A cloud key may be missing.

The responses are deliberate. `--skip-llm` produces deterministic docs. Deep mode can fall back to compact enrichment. Compact failure can fall back to the deterministic baseline. Errors accumulate in the result instead of always crashing the process. HTML generation can be skipped. Timeouts wrap subprocesses. Per-file parse errors become empty module lists. This is not pessimism. It is how you keep a documentation agent useful on ordinary laptops.

Scenario A: llama.cpp is not running. The operator forgot `--skip-llm`. `CompactPageWriter.enrich_site` calls `model.invoke` and the HTTP client raises. The writer’s `_write_compact` catches the exception, logs a warning, and returns `False`. The baseline Markdown from `emit_deterministic` remains on disk. `used_llm` becomes false. The job can still validate and render HTML. The operator gets pages that look like a compiler’s API dump rather than a magazine. That is success with less shine.

The catch lives in `DocumentationWriterAgent._write_compact`:

```python
try:
    updated = writer.enrich_site(...)
    return updated > 0
except Exception as exc:
    logger.warning(
        "Compact LLM writer failed (%s). Keeping deterministic Markdown baseline.",
        exc,
    )
    return False
```

Scenario B: the operator enabled `writer_mode: deep` on a 0.8B model with a 4k context. Tool loops blow the window. `_write_deep` catches the failure and calls `_write_compact`. If compact also fails, the baseline remains. There is even a fallback when `deepagents` cannot be imported: `create_react_agent` from LangGraph. And if constructing the deep agent fails entirely, compact is used. The stack of fallbacks is the architecture.

```text
write_site
  emit_deterministic always
  if skip_llm: stop
  if writer_mode compact: _write_compact
  else _write_deep
       try create_deep_agent
       except: create_react_agent
       if invoke fails: _write_compact
       if compact fails: keep baseline
```

Scenario C: one page’s enrichment returns an empty string or strips YAML front matter. `CompactPageWriter` normalizes output against the draft. If the model answer is unusable, the page is skipped and the baseline copy stays. `skip_llm_on_empty` in `AgentSettings` exists so empty model output does not overwrite good deterministic text. Page-level `try/except` in the enrich loop means one bad page does not abort the site.

Scenario D: validation finds a missing heading. `validate_markdown` may call `repair_site`. In compact mode, repair re-emits deterministic Markdown and re-runs compact enrichment. In deep mode, repair sends `build_repair_instruction(errors)` into the tool-using agent, and on exception re-emits deterministic Markdown. After repair, validation runs again. Remaining errors flow to `finalize`, which marks `FAILED` even if HTML was produced.

Scenario E: MDWeb is missing or hung. `MdWebCliAdapter._resolve_cli` raises `FileNotFoundError` with instructions. `subprocess.run(..., timeout=120)` raises `TimeoutExpired`, wrapped as `RuntimeError`. Those exceptions escape the node, get caught in `DocumentationOrchestrator.run`, and become a `DocJobResult` with `status=FAILED` and `message=str(exc)`. The operator still has Markdown if writing finished before render. The result object may not list `markdown_dir` in the exception path unless the request already carried one; the catch block uses request fields. That is a sharpness you should notice: crash-before-finalize reporting is coarser than finalize reporting. Prefer letting nodes finish with error lists when you can.

Scenario F: the source root does not exist. The CLI never starts the job, because Typer checks `exists=True`. The API returns HTTP 400 before `orchestrator.run`. Defense in depth: delivery validates cheap properties, adapters validate their own preconditions, the orchestrator still catches the rest.

Scenario G: a single C++ header explodes the parser. `BaseLanguageParser.parse_file` logs and returns `[]`. `ApiModelBuilder` continues with the next file. The site is missing that header’s symbols. The job can still succeed. This is a product choice: completeness is best-effort per file, not transactional across the tree. A teaching alternative would fail the job on any parse error. LightDocBot prefers a site with a hole over no site.

Scenario H: cloud mode without `OPENAI_API_KEY`. `_resolve_api_key` raises `RuntimeError` naming the missing variable. That error is louder than local mode’s placeholder key, because a missing cloud key is almost never what the operator wanted. Local llama.cpp often ignores keys entirely.

The orchestrator’s outer shield:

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

And if the graph somehow ends without `result`:

```python
if result is None:
    return DocJobResult(
        status=JobStatus.FAILED,
        source_root=request.source_root,
        message="Pipeline finished without a result",
        errors=["Pipeline finished without a result"],
        llm_mode=mode,
    )
```

Those guards keep FastAPI from turning an internal miss into an unhandled 500 when the exception is already expressed as a domain result. The HTTP layer still can raise for bad input. It should not need to raise for a model outage if the orchestrator already translated the outage.

Timeouts are part of adapter design. MDWeb gets 120 seconds. HTTP clients inherit LangChain/OpenAI defaults unless you configure more. When you build your own agent, never wrap a subprocess without a timeout. Agents that “sometimes hang” are usually missing this one line.

Retry policy deserves a dedicated warning. In-node repair and graph-level loops can fight. LightDocBot’s `route_after_validate` is conservative (`attempts < 1`), while `validate_markdown` already repairs when `attempts <= max_write_retries`. If you copy this graph, pick one primary policy and write it in a comment. Split-brain retries are how bills appear on cloud accounts and how loops appear on laptops.

A tiny invented circuit breaker for teaching, not used in production:

```python
# teaching snippet: fail a specialist, keep the baseline
def enrich_or_keep(draft: str, call_model) -> str:
    try:
        improved = call_model(draft)
    except Exception:
        return draft
    if not improved.strip():
        return draft
    return improved
```

`write_site` is that function at site scale.

Misconception: “Catching `Exception` is always wrong.” In an agent writer, a broad catch around an optional enrichment is a product feature. A broad catch around `scan_tree` would be a bug, because a missing source root should not look like an empty site. Choose the blast radius.

Misconception: “`FAILED` means nothing was written.” In LightDocBot, `FAILED` means errors remain. Files may exist. Read `errors` and look at disk.

Misconception: “Fallbacks hide bugs.” Logs exist. `used_llm` exists. Warnings exist. A fallback that is silent is a bug. A fallback that is loud is operations.

Exercise 2.8-A. Unplug the model in your imagination and run `generate --skip-llm`. Which nodes still run? All of them except the interior of the writer’s LLM branch.

Exercise 2.8-B. Write a sequence of log lines you would expect if deep mode fails, compact mode fails, and baseline remains. Compare with the warning strings in `doc_writer.py`.

Exercise 2.8-C. Decide a policy for “MDWeb failed but Markdown is fine.” Would you mark `SUCCEEDED` with an error note, or `FAILED` with paths filled? LightDocBot currently treats render exceptions as job failure via the orchestrator catch. You might prefer a softer status. Document it if you change it.

## 2.9 Reading the architecture as a story

Picture a vertical slice. A user types a generate command. Typer builds a `DocJobRequest`. The composition root has already wired an orchestrator with ports. The scanner adapter reads the disk. Parsers fill an `ApiModel`. The planner emits a `PagePlan`. Writers produce Markdown under rules that protect signatures. Validators inspect the site. MDWeb may render HTML. The result object returns to the CLI for Rich printing, or to FastAPI for JSON.

If you can redraw that story on a whiteboard without looking at the repository, you are ready to implement Chapter 3’s settings and HTTP surface, because you finally know what those surfaces must not own.

Here is the whiteboard. Copy it with a marker. The boxes are packages. The arrows are the job moving through time, not a complete import graph.

```text
                    LIGHTDOCBOT WHITEBOARD
 ============================================================

  [ operator ]
      |
      |  "document samples/python_toy"
      v
  +-----------+     flags / JSON      +------------------+
  |  Typer    | --------------------> | DocJobRequest    |
  |  FastAPI  |                       |  source_root     |
  +-----------+                       |  skip_llm / html |
      |                               +--------+---------+
      |                                        |
      |  build_container()                     |
      v                                        v
  +---------------------+            +--------------------+
  | AppContainer        |            | Orchestrator.run   |
  |  settings           |            |  resolve llm mode  |
  |  orchestrator       |            |  build writer      |
  +---------------------+            |  compile graph     |
                                     +---------+----------+
                                               |
        +--------------------------------------+
        |
        v
   scan_tree  ->  parse_symbols  ->  build_api_model  ->  plan_pages
        |                |                                   |
        v                v                                   v
   ProjectScan     ApiModel (facts)                    PagePlan (sitemap)
   Result
        |
        +------------> write_markdown  -> validate_markdown -> render_html
                              |                  |                 |
                              v                  v                 v
                         Markdown files     error list          HTML files
                         (baseline first)   maybe repair            |
                              |                                    |
                              +------------------+-----------------+
                                                 v
                                           finalize
                                                 |
                                                 v
                                           DocJobResult
                                                 |
                          +----------------------+------------------+
                          v                                         v
                     Rich table                              JSON response

  INNER RULE: parsers invent nothing.
  OUTER RULE: writers may polish but must not own inventory.
  LAST RULE:  MDWeb publishes; it does not parse Python.
 ============================================================
```

Tell the story out loud once with Python as the sample language. The scanner finds `samples/python_toy/.../*.py` and skips `.venv` if it is there. `PythonParser` uses `ast` to discover `Calculator` and its methods. `ApiModelBuilder` merges modules. `PagePlanner` creates `index.md`, `python/index.md`, module indexes, and type pages. `MarkdownSiteBuilder.emit_deterministic` prints signatures into those paths. If the operator did not pass `--skip-llm`, `CompactPageWriter` rewrites prose page by page with a system prompt that says “Do not invent APIs.” `MarkdownSiteValidator` checks front matter and links. `MdWebCliAdapter` builds HTML under `docs_out/html` unless `--skip-html`. `finalize` reports how many types were documented.

Tell it again with the model unplugged. The same story, minus enrichment. If you cannot tell it the second way, you still think the model is the engine.

Tell it a third time through HTTP. `POST /generate` with `{"source_root": "...", "skip_llm": true}` becomes the same `DocJobRequest`. No Rich table. A `GenerateResponse`. The graph does not know HTTP happened. That ignorance is the whiteboard’s punchline.

### Build-from-scratch order

When you build your own agent, do not start with LangGraph, and do not start with a prompt. Start with a contract, then facts, then a boring writer, then a graph, then an optional model, then delivery.

1. Write `YourJobRequest` and `YourJobResult` with Pydantic. Include skip flags for expensive collaborators.

2. Write one core model that is not prose. For a doc agent, that is `ApiModel`. For a review agent, that might be `DiffHunk`. For a meeting agent, that might be `AgendaItem`. If the model is a string named `content`, you have not started.

3. Write ports as empty ABCs with real return types. Scanner, parser, emitter, whatever your verbs are.

4. Write one adapter that fills the model without an LLM. A parser. A git reader. A CSV loader. Prove you can produce facts offline.

5. Write a deterministic emitter that turns facts into the output format. Markdown is a good format because humans can diff it.

6. Write an orchestrator method `run(request) -> result` that calls the adapter and the emitter in order. No graph yet. A function is enough.

7. Add a CLI that only translates flags into the request. Do not parse source in `main`.

8. Introduce a graph when you have a branch, a retry, or a stage you want to name in logs. Copy LightDocBot’s `PipelineState` habit: facts in state, collaborators on a nodes class.

9. Add `ILlmProvider` and a writer that cannot run until the deterministic baseline exists. Prompt the model to respect facts. Catch failures and keep the baseline.

10. Add a second delivery door (HTTP) only after the CLI uses the orchestrator. Duplicate doors that do not share a facade will drift.

11. Add configuration layers: committed defaults, gitignored local, env for secrets. Merge with later-wins.

12. Add validation as a separate port, not as a regex inside the writer. Writers are optimistic. Validators are rude. You need both.

13. Add timeouts, skip flags, and result error lists before you add more intelligence. Intelligence without failure language is a demo.

14. Only then consider a multi-tool deep agent. Put it behind the same writer facade so the outer graph does not change.

If you reverse this order, you will still get a demo. You will not get a system that survives a second model host.

### Beginner misconceptions, gathered in one place

The model is not the architecture. The job contract is.

A graph is not intelligence. A graph is a named procedure.

Ports are not bureaucracy. Ports are the list of things you expect to replace.

`core` is not “shared utilities.” Utilities that talk to disk are infrastructure. `core` is meaning.

Catching LLM errors is not laziness. It is how you keep facts on disk.

Two front doors are not two engines. They are two translators.

`local.yaml` is not documentation. `local.yaml.example` is.

An empty LangGraph node can still be a valid stage name.

`FAILED` can still include artifacts. Read the result.

If a parser needs a chat model, the parser is underpowered or the problem is mis-scoped.

### Exercises for the whole chapter

Exercise 2.9-A. Whiteboard the vertical slice for `samples/python_toy` with `--skip-llm --skip-html`. Cross out every box that must not run. The LLM provider’s `create_chat_model` should be crossed out. Scan, parse, plan, deterministic write, validate, finalize should remain. Render should skip work.

Exercise 2.9-B. Implement a paper prototype of a “changelog agent” using the build-from-scratch order. Stop after step 6. If you feel the urge to pick a foundation model first, reread step 2.

Exercise 2.9-C. Open `src/lightdocbot/application/pipeline/graph.py` and `nodes.py` side by side. For each `add_node` name, write the state keys the callable reads and the keys it returns. That table is the real data-flow spec. If a key is read before it is written on the happy path, you found a bug.

Exercise 2.9-D. Find the forbidden import you are personally most tempted to make. For many beginners it is `ChatOpenAI` inside a prompt function. Write the GOOD version that takes `ILlmProvider` instead.

Exercise 2.9-E. Explain to an imaginary teammate why `ApiModel` must not import `MarkdownSiteBuilder`. Use the kitchen analogy or the library analogy. If the explanation takes more than a minute, the analogy is doing the work; keep it.

### What you should be able to do now

You should be able to point at `src/lightdocbot/core/` and say “meaning lives here.” You should be able to point at `infrastructure/` and say “mechanisms live here.” You should be able to narrate `DocJobRequest` into `DocJobResult` including the `PipelineState` backpack. You should be able to walk `graph.py` by name. You should be able to list the ports. You should be able to read `build_container` as a cast list. You should be able to explain why `default.yaml` is committed and `local.yaml` is not. You should be able to describe at least three fallbacks. You should be able to redraw the whiteboard.

Chapter 3 will put FastAPI and Pydantic under a microscope. Those tools are delivery and validation of shapes. They are not a license to move `ApiModel` into a route file. If this chapter worked, that sentence already feels obvious.

When you close the book tonight, leave one file open: `src/lightdocbot/composition/container.py`. It is short. It is the map. Tomorrow, when a framework tutorial tells you to construct a chat client next to a prompt, look at the map and put the client behind a port instead. That single act is the beginning of an agent you can still change after the demo.
)
