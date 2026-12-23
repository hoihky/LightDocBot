---
title: Back Matter
order: 99
---

# Back Matter

This appendix is a workshop desk, not a decorative index. The chapters
taught in narrative order: what an agent is, how LightDocBot is shaped,
how HTTP and CLI speak, how graphs and writers run, how Markdown and
config stay honest. Here the same ideas sit in lookup form so you can
find them again when a conversation uses a word you almost remember.

Use the **glossary** when a later conversation uses a word this book
already defined and you want a beginner-length explanation, not a
one-line reminder. Use the **file → chapter index** when you remember
a concern (“where is retry policy?”) but not a path. Use the
**practice projects** when you have finished Chapter 8 and want to
prove the architecture is yours rather than a tour you once watched.
Use the **license note** when you copy code or republish teaching
prose.

If a glossary sentence disagrees with source, believe the source. This
book is a classroom built from LightDocBot as it exists in this
repository. The code can move. Update the appendix when you update the
code.

Beginners should not try to memorize this appendix in one sitting.
Read an entry, open the file it names, and only then decide you “know”
the term. Knowing a definition without a path is trivia. Knowing a
path without a definition is grep. This classroom wants both.

---

## How this appendix maps onto the book

The English edition lives under `docs/book/en/`. The parallel
Simplified Chinese edition lives under `docs/book/zh-CN/`. Chapter
numbers on headings are classroom numbers, not always the same as
file prefixes:

| Classroom chapter | File | Topic |
|---|---|---|
| Front matter | `00-front-matter.md` | How to read; what an agent is |
| 1 | `01-overview.md` | Product story of LightDocBot |
| 2 | `02-architecture.md` | Layers, ports, data flow |
| 3 | `03-fastapi-pydantic.md` | Domain models versus HTTP |
| 4 | `04-langchain-langgraph.md` | Graph, compact chat, providers |
| 5 | `05-deepagents.md` | Deep writer harness and tools |
| 5b | `06-typer-cli.md` | CLI `generate` and `serve` |
| 5c | `07-llamacpp-llm.md` | Local OpenAI-compatible LLM |
| 5d | `08-mdweb-config.md` | Markdown sites and safe YAML |
| 6 | `09-patterns-orchestration.md` | Pattern catalog and facade |
| 7 | `10-language-parsers.md` | Python, C#, C++ parsers |
| 8 | `11-doc-generation.md` | One job from scan to HTML |
| A | `99-back-matter.md` | This appendix |

When someone says “Chapter 5d,” they mean MDWeb and configuration,
file `08-mdweb-config.md`. When someone says “Chapter 8,” they mean
the generation walkthrough, file `11-doc-generation.md`. The mismatch
is historical classroom numbering (Part 2 used 5b/5c/5d) and is not a
bug in the table of contents.

---

## Glossary

Entries are alphabetical. Each one is written for a reader who has
never built an agent. After the ordinary-English paragraph you will
find the LightDocBot type or file that makes the word concrete, then
a beginner pitfall. Do not skip the pitfall. Most confusion in this
codebase is two neighboring terms colliding.

---

### Adapter

An adapter is a concrete class that makes an *external* mechanism
satisfy an *internal* promise. The promise is a port. The mechanism
might be the filesystem, HTTP, a subprocess, or a language’s `ast`
module. Application code asks the port a calm question. The adapter
gives an answer that may involve ugly details: timeouts, PATH lookup,
vendor JSON, regexes.

In LightDocBot, adapters live under `src/lightdocbot/infrastructure/`.
`OpenAiCompatibleProvider` adapts HTTP chat completions.
`MdWebCliAdapter` adapts a subprocess. `ProjectScanner` adapts
directory walking. `PythonParser`, `CSharpParser`, and `CppParser`
adapt syntax. `MarkdownSiteBuilder` adapts “write UTF-8 files that
look like an MDWeb site.”

Beginner pitfall: calling every class an adapter. `PagePlanner` is
not an adapter. It does not wrap a vendor. It is an application
service that turns `ApiModel` into `PagePlan`. Adapters face outward.
Planners face inward.

See Chapters 2, 5c, 5d, and 6.

---

### Agent (in this book)

An agent, as this classroom uses the word, is a program that can
accept a goal, observe the world through tools or earlier pipeline
stages, take a sequence of actions, and stop with a result a caller
can inspect. A chatbot that answers once is not yet an agent. A
script that always runs the same five functions is a procedure, which
may be a perfectly good program.

LightDocBot as a whole is an *application* that contains an optional
agent. The application’s goal is “produce an API reference site from
this source tree.” The optional deep writer’s goal is narrower:
“improve already planned Markdown pages without inventing symbols.”
If you call the entire CLI “the agent,” you will be tempted to let
the model invent the sitemap.

Beginner pitfall: treating “agent” as a synonym for “calls an LLM.”
`--skip-llm` still produces a useful site. That run is not an agent
loop. It is the product’s spine.

See the front matter and Chapters 1 and 5.

---

### AgentSettings

`AgentSettings` is the nested Pydantic model on `AppSettings` that
holds tunables for the documentation writer: `max_write_retries`,
`skip_llm_on_empty`, `writer_mode`, and `max_context_chars`. It is
not the LLM URL. It is not the MDWeb path. Those live on other nested
models.

The YAML key is `agent:` in `config/default.yaml`. Compact mode is
the default because small local models cannot host a multi-tool loop
comfortably. `max_write_retries` budgets how often
`validate_markdown` may ask for repair. `max_context_chars` caps how
much symbol JSON and draft text the compact prompt may include.

Beginner pitfall: raising `max_tokens` when the real problem is
`max_context_chars` overflowing a 4k window, or the reverse. They
are different budgets. One is completion. One is prompt stuffing.

File: `src/lightdocbot/core/models/config.py`. Chapters 5d and 8.

---

### ApiFunction

`ApiFunction` is the structured record for a free function, a method,
or a constructor. It carries a name, a `SymbolKind`, parameters,
return type, docstring, flags, a signature string, and a source
location. Parsers fill it. Emitters print it as a heading, a fenced
signature, a parameter table, and a returns line.

It is not a Python `function` object. It is not AST. It is a
language-neutral fact the rest of the pipeline can print without
knowing whether the original file was `.py` or `.cs`.

Beginner pitfall: putting prose quality into `ApiFunction.doc` from
the parser by calling a model. Hybrid extraction forbids that.
Parsers copy doc comments. Writers may later paraphrase pages.

File: `src/lightdocbot/core/models/api.py`. Chapter 7.

---

### ApiModel

`ApiModel` is the merged structured inventory of a source tree: a
project name, a root path, the languages found, and a list of
`ApiModule` objects. Query helpers include `find_module`,
`find_type`, and `iter_types`. This object is the spine of hybrid
extraction. After parse-and-merge, every later stage that needs a
fact should ask `ApiModel`, not re-read source.

Parsers do not return `ApiModel` directly. They return lists of
modules. `ApiModelBuilder` merges those lists. The planner, the
deterministic emitter, the compact writer, and the deep tools all
read the same model.

Beginner pitfall: treating `ApiModel` as “the docs.” Docs are
Markdown. `ApiModel` is the inventory. If the inventory is wrong, the
site will be wrong even with a brilliant model.

File: `src/lightdocbot/core/models/api.py`. Chapters 2, 7, and 8.

---

### ApiModelBuilder

`ApiModelBuilder` is the application service that reads a
`ProjectScanResult`, asks the parser registry for a parser per file,
calls `parse_file`, and merges modules that share a language and
qualified name. Type and function lists append. The first non-empty
module docstring wins.

It lives in application, not infrastructure, because merge policy is
a product decision. The C++ header-plus-source duplication you meet
in Chapter 7 is this class’s conservatism, not a parser bug.

Beginner pitfall: “fixing” duplication by deleting `.cpp` from the
parser instead of deciding a merge rule. Scanning policy and merge
policy are different knobs.

File: `src/lightdocbot/application/services/api_model_builder.py`.
Chapter 7.

---

### ApiModule

`ApiModule` is a documentation unit: a Python module or a C# / C++
namespace treated as one page’s worth of types and free functions.
It holds `name`, `qualified_name`, `language`, optional docstring,
`types`, and `functions`.

The Markdown site gives each module a folder under its language
directory. Free functions stay on the module page. Types get their
own files under `types/`.

Beginner pitfall: assuming one source file equals one `ApiModule`.
A C# file may declare a namespace that also appears in another file.
Merge will combine them. Python `__init__.py` and `ops.py` are
different qualified names, so they do not merge.

File: `src/lightdocbot/core/models/api.py`. Chapter 7.

---

### ApiParameter / ApiProperty / ApiType

These three records are the rest of the inventory.

`ApiParameter` is one parameter: name, optional type name, optional
default, `is_optional`, optional doc. Empty type names stay empty in
Markdown tables. The emitter does not guess `Any`.

`ApiProperty` is a property or field on a type, including visibility
and readonly flags. Python’s `Calculator.value` is a property. C++
`value_` may be harvested as a private field depending on the parser.

`ApiType` is a class, interface, struct, or enum with bases, methods,
and properties. `Calculator` in all three toys is the teaching
`ApiType`.

Beginner pitfall: filtering visibility inside the parser so the
inventory lies. If you want public-only pages, filter at emit time
and keep the model complete. Practice Project E exists for that
taste decision.

File: `src/lightdocbot/core/models/api.py`. Chapters 7 and 8.

---

### AppContainer

`AppContainer` is a tiny dataclass that holds `settings` and
`orchestrator`. `build_container` returns it. FastAPI stores it in a
box. The CLI uses it once per `generate` or `serve`.

It is not a general-purpose IoC framework. It is readable
dependency injection. Process-lifetime objects (settings, scanner
policy, wired orchestrator) live here. Job-lifetime objects (a
writer bound to one LLM client, a compiled graph invoke) are
constructed inside `DocumentationOrchestrator.run`.

Beginner pitfall: hanging extra services on FastAPI `app.state`
instead of the container. Then CLI cannot see them.

File: `src/lightdocbot/composition/container.py`. Chapter 2.

---

### AppSettings

`AppSettings` is the root Pydantic settings tree: `llm`, `mdweb`,
`scanning`, `output`, and `agent`. YAML is merged into a dict, then
`AppSettings.model_validate` is called. Application code depends on
this object, not on `yaml.safe_load`.

Nested models keep related knobs together so a compact writer can
receive `AgentSettings` without seeing MDWeb’s footer HTML.

Beginner pitfall: importing `config_loader` from a core model.
Loader is infrastructure. Shapes are core. That split lets tests
construct `AppSettings(agent=AgentSettings(writer_mode=...))`
without touching disk.

File: `src/lightdocbot/core/models/config.py`. Chapters 3 and 5d.

---

### Baseline (deterministic)

The baseline is signature-accurate Markdown emitted without calling
an LLM. `MarkdownSiteBuilder.emit_deterministic` produces it from
`ApiModel` plus `PagePlan`. `DocumentationWriterAgent.write_site`
always writes it first. `--skip-llm` stops there on purpose.

Baseline is the product guarantee. Enrichment is a guest. If the
model is down, the site still names `add`, `divide`, and
`Calculator`. If enrichment fails, logs warn and the baseline
remains.

Beginner pitfall: calling baseline “stub docs.” Stubs are
`emit_scaffold`. Baseline is complete reference pages with
parameter tables and harvested docstrings.

See Chapters 1, 5d, and 8.

---

### Builder (pattern)

Builder, here, means assemble a product in named steps and only then
hand it over. `PagePlanner` accumulates a `PagePlan`.
`MarkdownSiteBuilder` accumulates a Markdown tree. Neither is a
Factory. A factory returns a ready collaborator. A builder piles up
pieces until the product exists.

Beginner pitfall: naming every function that returns a dataclass a
Builder. If there is no stepwise accumulation, it is just a
constructor.

See Chapter 6.

---

### Compact writer

`CompactPageWriter` enriches one planned page at a time. It sends
an isolated chat: a system message, a human prompt with truncated
symbol facts and the current draft, no tools. If the model returns
different Markdown after normalization, it calls
`IMarkdownEmitter.write_page`. If a page fails, it logs and
continues. The return value is a count of updated pages.

This is the default `writer_mode` because a 0.8B model with a 4k
window can often rewrite one page and cannot reliably run a
multi-tool DeepAgents loop.

Beginner pitfall: judging compact mode by whether every page
changed. Unchanged pages are success when the baseline was already
fine. `used_llm` is true only if at least one page updated.

File: `src/lightdocbot/application/agents/compact_writer.py`.
Chapters 4 and 8.

---

### Composition root

The composition root is the one module allowed to know many
concrete classes at once and wire them to ports. In LightDocBot
that is `build_container` in `composition/container.py`. It loads
settings, constructs scanner, registry, emitter, validator, MDWeb
adapter, LLM factory, and orchestrator, and returns `AppContainer`.

Beginner pitfall: constructing adapters inside graph nodes
“because it is convenient.” Then tests cannot substitute a fake
site generator, and the next theme flag is added in two places.

See Chapters 2 and 6.

---

### Conditional edge

A conditional edge is a LangGraph edge chosen by a function of
state. `route_after_validate` chooses `write_markdown` or
`render_html`. After a normal first write it usually chooses HTML
because `write_attempts` is already at least 1. In-node repair
inside `validate_markdown` is a second mechanism. Chapter 2 calls
this split-brain risk. Chapter 4 shows the code.

Beginner pitfall: adding a third retry path in the writer, the
node, *and* the edge. Budgets only work if they are counted in one
place you can point at.

File: `src/lightdocbot/application/pipeline/nodes.py` and
`graph.py`.

---

### Core

Core is the innermost package: enums, models, ports. It must not
open sockets, parse CLI flags, import FastAPI, or call
`subprocess`. Other packages may import core. Core may import
Pydantic and the standard library. That forbidden-import test is
how you keep meaning from drowning in mechanisms.

Beginner pitfall: putting YAML loading in `core/models/config.py`
because “settings are core.” Shapes are core. Files on disk are
infrastructure.

Package: `src/lightdocbot/core/`. Chapter 2.

---

### Deep writer

The deep writer is an optional tool-using harness. 
`DocumentationWriterAgent` tries to create a DeepAgents agent, or
falls back to LangGraph `create_react_agent`, bound to
`DocumentationToolset`. It needs a larger context window. On
construction or invoke failure it falls back to compact mode, then
to baseline.

Deep mode is for exploration: list modules, get a symbol, read a
page, write a page. It is not the teaching default. Local-first
classrooms should succeed in compact mode first.

Beginner pitfall: enabling deep mode on a tiny GGUF because the
name sounds more “agentic.” You will get empty updates and long
timeouts. Change `writer_mode` only when the model can host tools.

Files: `application/agents/doc_writer.py`, `tools.py`,
`prompts.py`. Chapter 5.

---

### disable_thinking

Some Qwen-style templates spend the completion in a reasoning
channel and leave `content` empty unless thinking is disabled.
`LlmEndpointSettings.disable_thinking` tells
`OpenAiCompatibleProvider` to set
`extra_body.chat_template_kwargs.enable_thinking` to false.

`config/local.yaml.example` sets it true with a comment.
`config/default.yaml` leaves it false because the portable model
id is a placeholder.

Beginner pitfall: treating HTTP 200 with zero compact updates as
“the writer is broken.” Read logs. Empty `content` is a template
issue, not a missing port.

See Chapter 5c.

---

### DocJobRequest / DocJobResult

`DocJobRequest` is the domain input for one generate job: source
root, optional markdown and html directories, project name, site
title, llm mode, skip flags, config path. CLI flags and HTTP JSON
both become this object. The orchestrator should not see Typer or
FastAPI types.

`DocJobResult` is the domain output: job id, status, paths,
language list, module/type/page counts, message, errors, llm mode.
The CLI prints it as a Rich table. The API maps it to
`GenerateResponse`. Finalize builds it.

Beginner pitfall: adding a CLI-only field to `DocJobResult` that
HTTP cannot represent, or the reverse. Delivery translates. The
job objects stay shared.

File: `src/lightdocbot/core/models/job.py`. Chapters 2, 3, 5b, 8.

---

### DocumentationOrchestrator

The orchestrator is a facade whose `run` method is the only verb
CLI and FastAPI should speak for generation. It constructs a
writer and a graph per job, invokes the graph, and maps exceptions
to failed `DocJobResult` objects. Callers do not assemble nodes.

Beginner pitfall: calling `PipelineNodes.write_markdown` from a
new HTTP route because you only wanted Markdown. You wanted
`DocJobRequest(skip_html=True)` instead.

File: `application/services/documentation_orchestrator.py`.
Chapter 6.

---

### DocumentationToolset

The toolset is a stateful bag of five LangChain tools bound to one
job: `list_modules`, `get_symbol`, `list_planned_pages`,
`read_page`, and `write_page`. Only `write_page` mutates, and it
mutates through `IMarkdownEmitter`. There is no shell tool.

Beginner pitfall: adding `run_command` “so the agent can compile
samples.” That would leave the documentation sandbox. Observation
should outnumber mutation.

File: `application/agents/tools.py`. Chapter 5.

---

### DocumentationWriterAgent

The writer facade always emits a deterministic baseline, then
optionally runs compact or deep enrichment. `repair_site` restores
structure (compact re-emits baseline then enriches; deep gets
error strings; failure re-emits baseline). It is the only writer
the graph node should know.

Beginner pitfall: constructing `CompactPageWriter` inside
`write_markdown` and skipping the facade. Then repair policy
forks.

File: `application/agents/doc_writer.py`. Chapters 5, 6, 8.

---

### Emitter

Informal name for `IMarkdownEmitter` and its adapter
`MarkdownSiteBuilder`. Three methods: `emit_scaffold`,
`write_page`, `emit_deterministic`. Production happy path is
deterministic emission. Compact and deep mutation is `write_page`.

Beginner pitfall: emitting from the planner. Planners return
objects. Emitters write bytes.

See Chapter 5d.

---

### Facade

A facade is one calm verb with many collaborators backstage.
`DocumentationOrchestrator.run` hides the graph.
`DocumentationWriterAgent.write_site` hides compact versus deep.
Callers learn the verb, not the cast list.

Beginner pitfall: a facade that still leaks seven constructor
arguments every caller must understand. Then it is a bag, not a
facade.

See Chapter 6.

---

### Factory

A factory is a doorway whose only job is construction.
`LlmProviderFactory.create` returns an `ILlmProvider`.
`ParserRegistry.with_defaults` builds the default parser list.
`create_app` returns a FastAPI app. Factories are not builders;
they do not accumulate pages.

Beginner pitfall: a factory that also runs the job. Construction
and execution stay separate so tests can construct without
scanning a tree.

See Chapter 6.

---

### Finalize node

`finalize` is the last graph node. It merges pipeline errors with
validation errors, chooses `JobStatus.SUCCEEDED` or `FAILED`,
builds `DocJobResult`, and stores it on state as `result`. Counts
come from `ApiModel` and `PagePlan` when present.

Beginner pitfall: treating a failed finalize as “the graph
crashed.” Crash is an exception before finalize. Finalize can
still produce a structured failure the CLI can print.

File: `application/pipeline/nodes.py`. Chapter 4.

---

### Front matter

Front matter is the YAML block at the top of each Markdown page,
fenced by `---` lines, containing at least `title` and, as
LightDocBot writes it, `order`. MDWeb can use those keys for
navigation. `MarkdownSiteValidator` requires a `title:` line
inside the fences via a regex, not a full YAML parse.

Beginner pitfall: letting a model rewrite a page into pure
Markdown headings with no fences. Validation will fail. Repair
should restore fences, not argue about prose.

See Chapter 5d.

---

### GenerateRequest / GenerateResponse

These are HTTP schemas in `api/schemas.py`. Paths are strings
because JSON has no `pathlib.Path`. `create_app` converts them to
and from `DocJobRequest` / `DocJobResult`. They may lag domain
fields; that lag is a review checklist, not a reason to reuse one
Pydantic class on both sides of the process boundary.

Beginner pitfall: returning raw `AppSettings` from `/config`.
`ConfigSummaryResponse` is a redacted summary: modes, URLs,
output dirs, MDWeb path string — not API keys.

See Chapter 3.

---

### Graph (documentation)

The documentation graph is a LangGraph `StateGraph` compiled by
`build_documentation_graph`. Nodes in order: `scan_tree`,
`parse_symbols`, `build_api_model`, `plan_pages`,
`write_markdown`, `validate_markdown`, `render_html`, `finalize`.
A conditional edge sits after validate.

Beginner pitfall: adding business `if` statements to `graph.py`.
That file should read like a table of contents. Policy belongs in
nodes.

File: `application/pipeline/graph.py`. Chapter 4.

---

### Hybrid extraction

Hybrid extraction is the sentence this project is organized
around: parsers own facts; the language model owns prose that must
respect those facts. The source tree is authority for signatures.
The model is a guest writer who must not invent methods.

Every skip-llm success is a demonstration of the hybrid. Every
validator error after a rewrite is the hybrid defending itself.

Beginner pitfall: “the model read the repo, so we do not need
parsers.” Then C# arrives, or the model hallucinates `multiply`,
and you have no inventory to contradict it.

See Chapters 1, 7, and 8.

---

### ILanguageParser / IParserRegistry

`ILanguageParser` is the Strategy port: `language`, `can_parse`,
`parse_file`. Each language gets a class. `IParserRegistry`
registers parsers and resolves a file to the first parser that
claims it.

`ParserRegistry.with_defaults` currently registers Python, C#, and
C++. A fourth language is supposed to be a new class, a registry
line, scanner extensions, tests, and a toy sample — not a planner
change.

Files: `core/ports/parser.py`,
`infrastructure/parsing/parser_registry.py`. Chapters 6 and 7.

---

### ILlmProvider

`ILlmProvider` is the port that creates a LangChain-compatible
chat model and can describe itself. It is not “complete this
prompt.” Writers call `create_chat_model()` and then `invoke`.
The OpenAI-compatible adapter implements the port for both local
llama.cpp and cloud hosts.

Beginner pitfall: importing `ChatOpenAI` inside `compact_writer.py`.
Then compact mode cannot be tested with a fake provider.

File: `core/ports/llm.py`. Chapter 5c.

---

### IMarkdownEmitter / IMarkdownValidator

Two Markdown ports, split on purpose. The emitter writes. The
validator checks. Application repair uses both. A single class
that writes and then always returns `[]` would hide bugs.

See `core/ports/markdown.py` and Chapter 5d.

---

### IProjectScanner

The scanner port is `scan(root) -> ProjectScanResult`. It does not
parse. It inventories files, languages, and skipped directories.
`ProjectScanner` implements it with `rglob`, include extensions,
and exclude dir names.

Beginner pitfall: parsing inside the scanner “to save a pass.”
Then you cannot test scanning without a compiler front end.

File: `core/ports/scanner.py`. Chapter 7.

---

### ISiteGenerator

The HTML port: `generate(source_dir, output_dir, title=None) ->
Path`. MDWeb is the classroom adapter. The port does not mention
argv, themes, or timeouts. Those belong on `MdWebCliAdapter`.

Beginner pitfall: making HTML mandatory so CI fails on machines
without the CLI. `--skip-html` is the honest skip. Missing binary
without skip is a loud error.

File: `core/ports/mdweb.py`. Chapter 5d.

---

### Interchange format

An interchange format is the artifact two subsystems agree to
speak. LightDocBot’s interchange format is Markdown with YAML
front matter, headings, and relative `.md` links under a planned
directory layout. Parsers do not speak it. MDWeb does not speak
`ApiModel`. Markdown sits in the middle so humans, git, models,
and a static generator can all see the same files.

Beginner pitfall: treating HTML as the interchange format. Then
theme changes require Python changes, and models must preserve
tags.

See Chapter 5d.

---

### JobStatus

Enum: `pending`, `running`, `succeeded`, `failed`, `cancelled`.
Finalize currently uses succeeded versus failed based on whether
errors remain. Cancelled exists for a future cooperative cancel
the v1 graph does not fully implement. Do not report cancelled
because a model returned empty content.

File: `core/enums.py`.

---

### Language (enum)

`Language` is `python`, `csharp`, `cpp`, or `unknown`. Markdown
directories use the enum value: `python/`, `csharp/`, `cpp/`.
Unknown files are scanned but should not get a parser that lies.

Beginner pitfall: using pretty names (`C++`) as folder names.
Slashes and plus signs are not a sitemap.

File: `core/enums.py`. Chapter 7.

---

### llama.cpp

llama.cpp (often via `llama-server`) is the typical local host for
an OpenAI-compatible `/v1` HTTP API. LightDocBot talks HTTP. It
does not embed llama.cpp, load GGUF files, or ship weights. The
model id you put in `local.yaml` should match `GET /v1/models`.

Beginner pitfall: pointing `base_url` at the host without `/v1`.
Chapter 5c exists because that slash is a common outage.

See Chapter 5c.

---

### Local-first

Local-first means the committed default is a local
OpenAI-compatible server (`llm.mode: local`,
`http://127.0.0.1:8080/v1`), not a cloud vendor. Cloud is an
override. Teaching, CI with `--skip-llm`, and private repositories
all benefit. Local-first is not a claim that local models write
better prose. It is a claim about default dependency and privacy.

Beginner pitfall: committing a cloud key in `default.yaml` “so
demos work.” Demos should work with `--skip-llm`.

See `config/default.yaml` and Chapter 5c.

---

### MarkdownSiteBuilder

The emitter adapter. Helpers `_front_matter`, `_format_params`,
`_format_function`, `_format_type`, and `_format_module` print
facts. `_render_page` branches on `PageKind`. `_safe_slug` must
stay twin to the planner’s slugger.

See `infrastructure/markdown/site_builder.py` and Chapter 5d.

---

### MarkdownSiteValidator

The validator adapter. Planned files must exist, be non-empty,
include titled YAML front matter, include a `# ` heading, and
keep relative `.md` links inside the site root. External URLs are
skipped. Extra unplanned files are currently ignored.

Error strings are the repair language. Empty list means success.

See `infrastructure/markdown/validator.py` and Chapter 5d.

---

### max_context_chars / max_tokens / max_write_retries

Three budgets beginners conflate.

`max_context_chars` (default 3500) caps symbol JSON and draft
slices in a compact prompt.

`max_tokens` (default 512) caps the completion so a tiny context
window still has room for the prompt.

`max_write_retries` (default 2) caps how often validation may
ask `repair_site` while `write_attempts` is still in budget.

Raise the wrong one and you will think the model is “too dumb”
when you actually overflowed the window or looped repair.

See `AgentSettings`, `LlmSettings`, and Chapter 8.

---

### MDWeb

MDWeb is the external static-site generator this classroom uses to
turn a Markdown folder into HTML. LightDocBot does not import it
as a Python library. `MdWebCliAdapter` builds
`mdweb --source … --output … --title …` with optional `--theme`
and `--footer`, runs it with a 120 second timeout, and raises
`RuntimeError` on nonzero exit or timeout.

`cli_path` defaults to the PATH name `mdweb`. Machine checkouts
belong in gitignored `local.yaml` as repo-relative paths.

Beginner pitfall: treating a missing MDWeb install as a product
crash when you could pass `--skip-html`. Opposite pitfall:
silently skipping HTML when the operator asked for a site.

See Chapter 5d.

---

### MdWebCliAdapter

The subprocess adapter implementing `ISiteGenerator`. It resolves
the CLI via `Path.exists()` then `shutil.which`, builds argv with
absolute source and output paths, and captures stdout/stderr.
Operator errors mention `config/local.yaml` and
`LIGHTDOCBOT_MDWEB_CLI`.

File: `infrastructure/mdweb/cli_adapter.py`.

---

### MdWebSettings

Pydantic slice: `cli_path`, `theme_path`, `site_title`, `footer`.
Wired into `MdWebCliAdapter` at composition time. Job-level
`--title` can override the displayed title without changing the
binary path.

File: `core/models/config.py`.

---

### Merge (config)

Config merge is layered YAML plus env, later wins:
`default.yaml` → optional `--config` → `local.yaml` → environment
overlays → Pydantic → path resolution. `_deep_merge` combines
nested dicts so overlaying `llm.local.model` does not destroy
`base_url`. Lists replace; they do not append.

This order is architecture. Invert it and operators chase ghost
URLs.

File: `infrastructure/config_loader.py`. Chapter 5d.

---

### Merge (modules)

Module merge is `_merge_modules` in `ApiModelBuilder`. The key is
`(language, qualified_name)`. Lists extend. Header plus `.cpp` can
double-list a function until you write a dedupe rule (Practice
Project G).

Do not confuse module merge with config merge. One is symbols.
One is YAML.

---

### PageKind / PagePlan / PagePlanner / PlannedPage

`PageKind` enumerates `index`, `language`, `module`, `type`.

`PlannedPage` is one sitemap row: ids, kind, title,
`relative_path`, order, language, qualified names, outline,
`symbol_refs`.

`PagePlan` is the list of those rows plus `site_title`, with
`by_id` lookup.

`PagePlanner` walks an `ApiModel` and assigns paths such as
`index.md`, `{lang}/index.md`, `{lang}/{slug}/index.md`,
`{lang}/{slug}/types/{TypeName}.md`.

Beginner pitfall: letting the model invent a new `relative_path`.
The validator will say `Missing planned page` for the old one and
may ignore the extra file.

Files: `core/enums.py`, `core/models/pages.py`,
`application/services/page_planner.py`. Chapters 5d and 8.

---

### ParserRegistry

An ordered list of parser strategies. First `can_parse` wins.
`with_defaults` is the stock list. Register more specific parsers
before catch-alls.

Beginner pitfall: registering a wildcard parser first so Python
never runs.

File: `infrastructure/parsing/parser_registry.py`. Chapter 7.

---

### PipelineNodes / PipelineState

`PipelineNodes` is a class whose methods are graph node
callables. They close over scanner, builder, planner, writer,
emitter, validator, site generator, and settings. They return
partial dicts that LangGraph merges into state.

`PipelineState` is a `TypedDict`: request, scan, api_model,
page_plan, directories, validation_errors, write_attempts,
used_llm, result, errors, extras. It is a backpack, not a domain
model you should import from FastAPI.

Beginner pitfall: returning a full replacement of `api_model` by
accident from a metrics node. Return only new keys.

Files: `application/pipeline/nodes.py`, `state.py`. Chapter 4.

---

### Port

A port is an abstract interface in `core/ports` that application
code depends on. Ports name capabilities: scan, parse, chat,
emit Markdown, validate Markdown, generate HTML. Adapters
implement them. Tests fake them.

The seven ports re-exported from `core/ports/__init__.py` are
`ILanguageParser`, `IParserRegistry`, `ILlmProvider`,
`IMarkdownEmitter`, `IMarkdownValidator`, `IProjectScanner`, and
`ISiteGenerator`.

Beginner pitfall: adding a port for every function. Ports are for
replaceable boundaries, not for `PagePlanner`.

See Chapter 2 and 6.

---

### ProjectScanResult / ProjectScanner / SourceFile

`SourceFile` is one scanned file: path, relative path, language,
size. `ProjectScanResult` is the inventory: root, files,
languages, skipped dirs. `ProjectScanner` walks the tree with
include extensions and exclude dir names (`.git`, `node_modules`,
`__pycache__`, `.venv`, and friends).

Beginner pitfall: excluding `include` because the name looks like
C++. Exclude is directory names, not language includes. The C++
toy’s `include/` folder is source.

Files: `core/models/scan.py`,
`infrastructure/scanning/project_scanner.py`. Chapter 7.

---

### Repair

Repair is the writer verb `repair_site` plus the validate node
that calls it when errors exist and attempts remain. Compact
repair re-emits baseline then compact-enriches. Deep repair sends
validator strings as an instruction. Failures re-emit baseline.
Repair is not a style pass. It is how the contract restores
itself.

See `doc_writer.py` and `nodes.py`.

---

### Registry (pattern)

A registry is a collection queried by predicate. Here, parsers by
file. It is not a general plugin framework. You do not need
entry points for three parsers. A list and `can_parse` is a
registry.

See Chapter 6.

---

### Rich table

The CLI presents `DocJobResult` with Rich. Non-success raises
`typer.Exit(1)`. Colors can be disabled with `NO_COLOR`. Practice
Project D asks for a `--json` flag so scripts do not parse tables.

File: `main.py`. Chapter 5b.

---

### Scaffold

`emit_scaffold` writes placeholder pages with front matter, a
title heading, a “will be filled” line, and an outline. Production
jobs use `emit_deterministic` instead. Scaffold is for tests and
future UIs that show intended pages before a long run.

Do not ship empty-lot sites as the product.

See Chapter 5d.

---

### Skip flags

`skip_llm` skips enrichment but never skips baseline.
`skip_html` skips MDWeb and stores `html_dir=None`. Both live on
`DocJobRequest` and on CLI / HTTP. Classroom commands use both so
a fresh clone proves the spine without llama.cpp or MDWeb.

Beginner pitfall: implementing skip by commenting out nodes in
`graph.py`. Flags belong on the request. The graph stays intact.

See Chapters 5b and 8.

---

### Slug

A slug is a filename-safe encoding of a qualified name.
`_safe_slug` replaces `::`, `/`, `\`, and spaces. Planner and
emitter each have a copy. They must stay twins or links break.
C++ names need this more than Python names.

See `page_planner.py` and `site_builder.py`.

---

### Soft failure (parse)

`BaseLanguageParser.parse_file` catches exceptions, logs, and
returns `[]`. One broken file does not abort the job. That is
Template Method’s gift. If you override `parse_file` and skip the
try/except, a bad fixture line fails the whole generate.

See Chapter 7.

---

### Strategy (pattern)

Strategy, in LightDocBot, means one shared question with private
answer sheets. `ILanguageParser` asks “what modules are in this
file?” Python, C#, and C++ each fill their own sheet. The registry
picks which sheet to read.

See Chapter 6 and 7.

---

### Subprocess adapter

A subprocess adapter wraps an external CLI instead of a Python
API. `MdWebCliAdapter` is the example: resolve binary, build
argv, timeout, capture output, map exit codes to exceptions.
Any time you shell out, copy this shape. Hanging workers start
with a missing timeout.

See Chapter 5d.

---

### SymbolKind

Enum of structural kinds: module, namespace, class, interface,
struct, enum, function, method, property, field, constructor.
Markdown type pages print `**Kind:**` from this enum. It is not
Python’s `type()`.

File: `core/enums.py`.

---

### Template Method (pattern)

Shared outer ritual, replaceable inner bite.
`BaseLanguageParser.parse_file` owns the ritual: gate extensions,
call abstract `_parse_source`, catch errors. Language classes
implement only the bite that digests source text.

Beginner pitfall: copying the try/except into every parser
instead of using the base. You will forget it in parser four.

See Chapter 6 and 7.

---

### Tool

A tool is a function exposed to a deep agent with a name and
description, distinct from a chat reply. LightDocBot’s tools are
narrow JSON in, JSON or text out, mostly read-only. Compact mode
uses zero tools.

Beginner pitfall: a tool that returns a 200k dump of the whole
repo. Context windows are budgets. `get_symbol` exists so the
agent asks for one name.

See Chapter 5.

---

### Typer

Typer is the CLI library in `main.py`. Commands: `version`,
`generate`, `serve`. `generate` builds a container, a
`DocJobRequest`, and prints a result table. `serve` builds a
container and hands it to `create_app`. Changing `local.yaml`
requires restarting `serve`.

See Chapter 5b.

---

### used_llm

Pipeline state bool. True when compact updated at least one page
or deep invoke returned. False when `skip_llm` or enrichment
failed. False is not itself a job failure. Operators sometimes
want to know whether prose ran. Status still comes from errors.

See `write_markdown` and `DocJobResult` usage in nodes.

---

### Validator

Informal name for `IMarkdownValidator` /
`MarkdownSiteValidator`. See those entries. Remember: it does not
grade prose. If it complains, a file is missing, empty, untitled,
headingless, or badly linked.

---

### Visibility heuristic (Python)

Names with `__` prefix but not dunder suffix are treated as
private; other `_` prefixes as protected; else public. This is
not security. It is a documentation hint. C# and C++ parsers have
their own visibility reads. Do not pretend a leading underscore
hides a method from attackers.

See Chapter 7.

---

### Writer mode

`WriterMode` is `compact` or `deep`. Settings default to compact.
YAML key `agent.writer_mode`. The writer facade branches. Tests
and `--skip-llm` should not care which mode is default, because
baseline still runs.

See `core/enums.py` and `config/default.yaml`.

---

### write_attempts

Counter incremented in `write_markdown`. Informs in-node repair
and the usually inert graph retry latch. If you add another write
path, decide whether it increments this counter. Budgets without
a counter are wishes.

See `nodes.py`.

---

### YAML overlay / local.yaml / default.yaml / .env

`config/default.yaml` is portable and committed. It must not
contain home-directory paths or real keys.

`config/local.yaml.example` is the committed skeleton. Copy it to
`config/local.yaml`.

`config/local.yaml` is gitignored machine overlay, last among
files in the merge.

`.env` is gitignored secrets. `.env.example` lists names.
`load_dotenv(..., override=False)` so CI-exported variables win.

Beginner pitfall: reverse-copying a working `local.yaml` into
`default.yaml` so “the team has it.” That is how `/Users/` enters
git.

See Chapter 5d and `tests/test_config_loader.py`.

---

## File → chapter index

Paths are relative to the repository root. Each entry says what
the file is *for*, which classroom chapters teach it, and what you
should not use it for. Skim by concern; then open the file.

---

### Book files themselves

**`docs/book/README.md`.** Bilingual chapter map and the one-page
explanation of what this ebook is. Start here if you found the
folder without the front matter. Not a substitute for Chapter 1.

**`docs/book/en/00-front-matter.md`.** Letter to beginners,
conventions, how “from scratch” is meant, success criteria.
Chapter: Intro.

**`docs/book/en/01-overview.md`.** Product story, hybrid
extraction, a job on `python_toy`, what the model may and may not
do. Chapter 1.

**`docs/book/en/02-architecture.md`.** Layers, ports, composition,
data backpack, forbidden imports. Chapter 2.

**`docs/book/en/03-fastapi-pydantic.md`.** Domain models versus
HTTP schemas, `/health`, `/config`, `/generate`. Chapter 3.

**`docs/book/en/04-langchain-langgraph.md`.** Graph assembly,
node contracts, compact chat messages. Chapter 4.

**`docs/book/en/05-deepagents.md`.** Tool-using writer, fallbacks,
prompts. Chapter 5.

**`docs/book/en/06-typer-cli.md`.** `generate`, `serve`, Rich
tables, exit codes. Chapter 5b.

**`docs/book/en/07-llamacpp-llm.md`.** OpenAI-compatible adapter,
keys, thinking flag, `/v1`. Chapter 5c.

**`docs/book/en/08-mdweb-config.md`.** MDWeb contract, emitter,
validator, subprocess, merge order, privacy. Chapter 5d.

**`docs/book/en/09-patterns-orchestration.md`.** Pattern catalog
applied to these files. Chapter 6.

**`docs/book/en/10-language-parsers.md`.** Python, C#, C++
mechanisms and merge. Chapter 7.

**`docs/book/en/11-doc-generation.md`.** Vertical slice from
request to HTML. Chapter 8.

**`docs/book/en/99-back-matter.md`.** This appendix. Chapter A.

**`docs/book/zh-CN/`.** Parallel Simplified Chinese edition with
the same file names. Not a machine-calque substitute for reading
the code.

---

### Core: meaning that must not know I/O

**`src/lightdocbot/__init__.py`.** Package version export.
Chapter 1. Do not hide composition here.

**`src/lightdocbot/core/enums.py`.** `Language`, `LlmMode`,
`SymbolKind`, `JobStatus`, `PageKind`, `WriterMode`. Chapters 2,
6, 7, 8. When you add a language, you start here.

**`src/lightdocbot/core/models/api.py`.** `ApiParameter` through
`ApiModel`. Chapters 7, 8. The inventory schema. Do not put
Markdown strings here as the primary representation.

**`src/lightdocbot/core/models/job.py`.** `DocJobRequest`,
`DocJobResult`. Chapters 2, 3, 6. Shared by CLI and HTTP.

**`src/lightdocbot/core/models/pages.py`.** `PlannedPage`,
`PagePlan`. Chapters 5d, 8. Sitemap objects, not files yet.

**`src/lightdocbot/core/models/scan.py`.** `SourceFile`,
`ProjectScanResult`. Chapter 7. Inventory of paths.

**`src/lightdocbot/core/models/config.py`.** `AppSettings` tree.
Chapters 3, 5d, 8. Shapes only; no YAML.

**`src/lightdocbot/core/ports/parser.py`.** Parser strategy ports.
Chapters 6, 7.

**`src/lightdocbot/core/ports/scanner.py`.** Scanner port.
Chapter 6.

**`src/lightdocbot/core/ports/llm.py`.** LLM provider port.
Chapters 5c, 6.

**`src/lightdocbot/core/ports/markdown.py`.** Emitter and
validator ports. Chapters 5d, 6, 8.

**`src/lightdocbot/core/ports/mdweb.py`.** HTML generator port.
Chapters 5d, 6, 8.

**`src/lightdocbot/core/ports/__init__.py`.** Re-exports the seven
ports. If you add a port, export it here and teach it in Chapter
2’s list.

---

### Application: use cases and procedure

**`application/services/documentation_orchestrator.py`.** Job
facade `run`. Chapter 6. CLI and API should stop here.

**`application/services/api_model_builder.py`.** Parse + merge.
Chapter 7. Dedupe policy, if you add it, lives here.

**`application/services/page_planner.py`.** Sitemap builder.
Chapters 5d, 8. No disk writes.

**`application/pipeline/state.py`.** `PipelineState` TypedDict.
Chapters 4, 6. Graph backpack.

**`application/pipeline/nodes.py`.** Node methods and
`route_after_validate`. Chapters 4, 6, 8. Policy with collaborators.

**`application/pipeline/graph.py`.** `StateGraph` assembly.
Chapters 4, 6. Table of contents, not policy.

**`application/agents/doc_writer.py`.** Writer facade, modes,
repair. Chapters 5, 6, 8.

**`application/agents/compact_writer.py`.** Per-page chat
enrichment. Chapters 4, 8. No tools.

**`application/agents/tools.py`.** Deep toolset. Chapters 5, 6.
Mutation only through the emitter.

**`application/agents/prompts.py`.** System, write, and repair
prompts. Chapters 5, 8. Keep them consistent with the validator.

---

### Infrastructure: messy world

**`infrastructure/config_loader.py`.** YAML layers, dotenv, env
allowlist, path resolution. Chapter 5d. The merge order comment
is specification.

**`infrastructure/scanning/project_scanner.py`.** Filesystem
scan. Chapters 2, 7.

**`infrastructure/parsing/base.py`.** Template Method parser.
Chapters 6, 7.

**`infrastructure/parsing/parser_registry.py`.** Ordered
strategies. Chapters 6, 7.

**`infrastructure/parsing/python_parser.py`.** `ast` extraction.
Chapter 7. Classroom default.

**`infrastructure/parsing/csharp_parser.py`.** Structural C#
scan. Chapter 7. Not Roslyn.

**`infrastructure/parsing/cpp_parser.py`.** Header-oriented C++
scan. Chapter 7. Not a compiler.

**`infrastructure/markdown/site_builder.py`.** Deterministic
Markdown. Chapters 5d, 8.

**`infrastructure/markdown/validator.py`.** Front matter,
headings, links. Chapters 5d, 8.

**`infrastructure/mdweb/cli_adapter.py`.** Subprocess MDWeb.
Chapters 5d, 8.

**`infrastructure/llm/provider_factory.py`.** Factory for
providers. Chapters 5c, 6.

**`infrastructure/llm/openai_compatible.py`.** `ChatOpenAI`
adapter, URL normalize, thinking flag, keys. Chapters 5c, 6, 8.

---

### Composition and delivery

**`composition/container.py`.** `build_container`, `AppContainer`.
Chapters 2, 6. The only place that should import one of every
adapter.

**`main.py`.** Typer CLI. Chapters 5b, 6. Translation from flags
to `DocJobRequest`.

**`api/app.py`.** FastAPI factory, `/health`, `/config`,
`/generate`. Chapters 3, 6. Translation from JSON.

**`api/schemas.py`.** HTTP Pydantic models. Chapter 3. Strings
for paths.

---

### Config, samples, tests, license

**`config/default.yaml`.** Portable committed defaults. Chapters
5c, 5d, 8. Must stay free of `/Users/` and real keys.

**`config/local.yaml.example`.** Machine-local template. Chapter
5d. Relative MDWeb paths, placeholder model id.

**`config/local.yaml`.** Gitignored overrides on your machine.
Not documentation. The example file is.

**`.env.example` / `.env`.** Secret names versus secrets.
Chapter 5c, 5d.

**`.gitignore`.** Ignores `.env`, `config/local.yaml`,
`docs_out/`. Chapter 5d. Privacy’s first mechanical line.

**`samples/python_toy/`.** Python calculator classroom. Chapters
7, 8. Always keep skip-llm generate green.

**`samples/python_toy/calculator/ops.py`.** `add`, `divide`,
`Calculator`. The page you should be able to predict.

**`samples/python_toy/calculator/__init__.py`.** Re-exports.
Different qualified name than `ops`.

**`samples/csharp_toy/Calculator.cs`.** `MathOps` plus
`Calculator`. Chapter 7.

**`samples/cpp_toy/include/calculator.hpp`.** Published C++
surface. Chapter 7.

**`samples/cpp_toy/src/calculator.cpp`.** Definitions. Merge
caution with the header.

**`tests/conftest.py`.** `repo_root` and toy fixtures. Chapters
7, 8.

**`tests/test_scanner.py`.** Scan toys; exclude `.venv`.
Chapter 7.

**`tests/test_parsers.py`.** Symbol smoke tests per language.
Chapter 7.

**`tests/test_markdown.py`.** Deterministic emit + validate.
Chapters 5d, 8.

**`tests/test_orchestrator.py`.** skip-llm job; mixed languages.
Chapters 6, 8.

**`tests/test_compact_writer.py`.** Fake provider enrichment.
Chapter 8.

**`tests/test_api.py`.** Health, config, generate HTTP. Chapters
3, 8.

**`tests/test_mdweb_adapter.py`.** Real MDWeb if installed.
Chapter 5d.

**`tests/test_config_loader.py`.** Privacy strings and merge.
Chapter 5d.

**`tests/test_llm_factory.py`.** Provider factory. Chapter 5c.

**`LICENSE`.** MIT text. See the license note below.

**`pyproject.toml`.** Package metadata, scripts, pytest path,
ruff. Chapter 1’s setup cousin.

---

### Concern → file (when you remember the problem, not the name)

If CLI and API drifted, start at
`documentation_orchestrator.py`, then compare `main.py` with
`api/app.py`.

If retry loops forever, read `route_after_validate` and
`validate_markdown` in `nodes.py`, then `max_write_retries`.

If the model invented a method, believe parsers and
`emit_deterministic` first, prompts second.

If compact updates are zero with HTTP 200, read
`disable_thinking` and `compact_writer._message_text`.

If MDWeb links break, compare planner slug with
`site_builder._safe_slug`, then the validator.

If C++ duplicates `add`, read `ApiModelBuilder._merge_modules`
and whether you scanned both `.hpp` and `.cpp`.

If the Python module name looks wrong, read
`PythonParser._module_name`.

If you do not know where to wire a new parser, the playbook is
`Language` enum, scanner extensions, parser class, 
`ParserRegistry.with_defaults`, tests, toy sample.

If settings seem ignored, print merge order from
`config_loader.py`: is `local.yaml` present? Did you restart
`serve`? Did env overlay win?

If HTML never appears, did you pass `--skip-html`? Is MDWeb on
PATH or in `local.yaml`? Read the `FileNotFoundError` text
before blaming the graph.

If secrets leaked, search git history for `/Users/`, `api_key:`,
and `sk-`. Then read `.gitignore` and
`test_default_config_has_no_absolute_user_paths`.

---

## Further practice projects

These projects are ordered. Each one states the goal, the files
you will touch, beginner pitfalls, and how you know you are done.
Do not skip to a later project until the earlier one’s done
checks pass. All of them must keep `python_toy` skip-llm generate
green unless the project says otherwise.

Work in a branch. Write tests first when the project names them.
Prefer fake providers and `--skip-llm` until a project explicitly
needs a live model.

---

### Project A — Fourth language parser (beginner, core seam)

**Goal.** Teach LightDocBot one new language without changing
planners or writers.

**Why this is first.** Chapter 6’s extensibility playbook and
Chapter 7’s Strategy story are untested in your hands until a
fourth parser exists. The language can be tiny. Go, Java, or even
a fake `.toy` format you invent is fine. Inventing `.toy` is
often better for beginners because you control the grammar.

**Suggested `.toy` grammar (original to this exercise).** One
file `samples/toy_lang/calc.toy` containing lines like:

```text
module calc
doc Tiny toy language for LightDocBot practice.
fn add(left: num, right: num): num
fn divide(numerator: num, denominator: num): num
type Calculator
  method add(amount: num): num
  method reset()
  property value: num
```

You are not copying an internet language. You are inventing a
fixture that your parser can read with `splitlines`.

**Files to touch.**

1. `core/enums.py` — add `Language.TOY = "toy"` (or `GO`, etc.).
2. `ProjectScanner._EXTENSION_LANGUAGE` and `ScanningSettings`
   defaults — add `.toy`.
3. `infrastructure/parsing/toy_parser.py` — subclass
   `BaseLanguageParser`, extensions `{".toy"}`, implement
   `_parse_source` filling `ApiModule` / `ApiType` /
   `ApiFunction`.
4. `ParserRegistry.with_defaults` — append `ToyParser()`.
5. `samples/toy_lang/` — the fixture file.
6. `tests/conftest.py` — `toy_lang` fixture.
7. `tests/test_parsers.py` — assert `add`, `divide`,
   `Calculator`.

**Beginner pitfalls.**

- Adding the parser but not the scanner extension: `resolve`
  never sees the file.
- Returning a custom Pydantic type instead of `ApiModule`: the
  planner will not understand it.
- Calling the LLM from the parser “to explain the toy language.”
  Hybrid extraction forbids this.
- Forgetting Template Method: if you override `parse_file` and
  skip the try/except, a bad fixture line aborts the job.
- Changing `PagePlanner` to special-case `.toy`. The planner
  already walks whatever `ApiModel` contains.

**Done checks.**

- `pytest tests/test_parsers.py` passes including the new test.
- `orchestrator.run` on `samples/toy_lang` with skip_llm and
  skip_html succeeds, `page_count > 0`, a `toy/index.md` exists.
- `python_toy` skip-llm still succeeds. You did not break Python.

**Stretch.** Stop scanning `.cpp` by default and document only
C++ headers; prove `cpp_toy` no longer double-lists `add` if you
had been scanning both.

---

### Project B — Metrics node before finalize (intermediate)

**Goal.** Add an observational graph node that records simple
numbers on `DocJobResult` without changing documentation content.

**Why.** Chapter 6 said a new graph node should not be required
for skip-llm success. Metrics are the safe example of a node that
only watches.

**Suggested metrics.** `scan_file_count`, `parse_module_count`,
`write_attempts`, `validation_error_count`, `used_llm`. Some of
these are already on the result (`module_count`, `page_count`).
Add one that is not, such as `scan_file_count` or
`write_attempts` as a first-class result field.

**Files to touch.**

1. `core/models/job.py` — optional fields on `DocJobResult`.
2. `application/pipeline/state.py` — only if you need a new key.
3. `application/pipeline/nodes.py` — `collect_metrics` that
   reads existing state and returns a small dict, or fold into
   `finalize`.
4. If a real node: `graph.py` — add node and edge before
   `finalize`.
5. `api/schemas.py` — expose the field on `GenerateResponse` if
   HTTP clients should see it.
6. `main.py` — add a Rich table row.
7. Tests in `test_orchestrator.py` — assert
   `scan_file_count >= 2` on python_toy.

**Beginner pitfalls.**

- Putting metrics types in `core` that import LangGraph.
- Failing the job when metrics are missing.
- Changing node return types so LangGraph merge overwrites
  `api_model` by accident. Return only new keys.
- Computing metrics by re-scanning the tree. Read state.

**Done checks.**

- skip-llm python_toy still `SUCCEEDED`.
- The new number matches `len(scan.files)` from Chapter 8.
- `--skip-llm` does not require an LLM to fill metrics.

---

### Project C — Read-only review tool for deep mode (intermediate)

**Goal.** Add a tool that never calls `write_page`, for example
`review_page(relative_path)` that returns JSON with
`relative_path`, `has_front_matter`, `has_heading`, and `length`.

**Why.** Chapters 5 and 6 taught that observation should
outnumber mutation. A review tool makes that lesson tactile.

**Files to touch.**

1. `application/agents/tools.py` — method plus
   `StructuredTool.from_function` entry.
2. `application/agents/prompts.py` — one sentence in
   `DOC_WRITER_SYSTEM_PROMPT` telling the agent it may review
   before write.
3. A unit test that constructs `DocumentationToolset` with a
   python_toy deterministic site and calls
   `review_page("index.md")`.

**Beginner pitfalls.**

- Implementing review by shelling out to `grep`. Stay
  in-process.
- Allowing `relative_path` to escape `markdown_dir`. Reuse the
  validator’s resolve-and-`relative_to` idea, or refuse `..`.
- Making review the only way to validate. The graph validator
  remains the authority.
- Loading this toolset in compact mode “for consistency.”
  Compact has no tools on purpose.

**Done checks.**

- Compact mode unchanged.
- skip-llm tests unchanged.
- The new test does not start a model.

---

### Project D — `--json` CLI flag (beginner-friendly delivery)

**Goal.** Print `DocJobResult` as JSON without Rich formatting,
for scripts.

**Why.** Chapter 3’s lesson that delivery is translation.
Operators and machines want different shapes of the same domain
object.

**Files to touch.**

1. `main.py` — Typer option `--json` on `generate_cmd`. If set,
   skip the table and print `result.model_dump_json()`. Still
   exit 1 on non-success.
2. A test that invokes the Typer app or calls a small
   `format_result(result, as_json: bool)` helper.

**Beginner pitfalls.**

- Forgetting `Path` serialization. Pydantic v2
  `model_dump_json` handles Path. `json.dumps(result.dict())`
  might not.
- Swallowing errors when `--json` is set. Scripts need the exit
  code more than humans do.
- Building a second orchestrator path. Still call `run`.

**Done checks.**

- `generate samples/python_toy --skip-llm --skip-html --json`
  prints one JSON object with `"status": "succeeded"`.
- Without `--json`, the Rich table still appears.

---

### Project E — Public-only filter on the emitter (beginner, product taste)

**Goal.** Optionally hide non-public members on Markdown pages.

**Why.** Chapter 7 noted that C++ `value_` may be harvested as a
private field and currently may appear under Properties. A
filter teaches you to change presentation without changing
parsers.

**Files to touch.**

1. `AgentSettings` or `OutputSettings` — `public_only: bool =
   False`.
2. `MarkdownSiteBuilder._format_type` — skip properties/methods
   whose visibility is not `public` when the flag is true.
3. `config/default.yaml` — document the flag.
4. Tests: parse the C++ header, emit with the flag, assert
   `value_` absent and `add` present.

**Beginner pitfalls.**

- Filtering inside the C++ parser so the `ApiModel` lies. Keep
  the inventory complete; filter at emit.
- Forgetting Python’s heuristic visibilities so `_value`
  disappears from a page that never listed it anyway. Test on
  C++ where the field is real.
- Compact writer still receiving private fields in JSON.
  Optionally slim the compact context the same way. Honesty
  prefers slimming both.

**Done checks.**

- Default flag false: python_toy Markdown unchanged.
- Flag true on cpp header: private field omitted.

---

### Project F — Job store and poll endpoint (advanced, only when needed)

**Goal.** Asynchronous jobs: `POST /generate` returns a job_id
immediately; `GET /jobs/{id}` polls `DocJobResult`.

**Why Chapter 6 and 3 said to wait.** Synchronous `/generate` is
enough while jobs are python_toy sized. A store is justified
when jobs last longer than an HTTP timeout or when you need
history.

**Do this only after you can explain** why the current blocking
route is no longer enough. If you cannot, stay on Project D.

**Sketch, not a mandate.**

1. Port `IJobStore` in `core/ports` with `put` and `get`.
2. Adapter in infrastructure: in-memory dict first, SQLite
   later.
3. Orchestrator stays synchronous; a worker thread or async
   task calls `run` and `put`s the result. Status `RUNNING` then
   `SUCCEEDED` / `FAILED`.
4. FastAPI: return 202 with job_id; poll endpoint reads the
   store.
5. CLI remains synchronous unless you also want `--detach`.

**Beginner pitfalls.**

- Putting the dict on `PipelineState`. That is per invoke, not
  a process store.
- Letting FastAPI import SQLite types into `core`.
- Losing skip-llm testability because the worker never runs in
  tests. Inject a store and a `run_inline=True` for tests.
- Logging entire settings objects from the worker.

**Done checks.**

- Existing `test_api.py` either still passes (compat: wait for
  result in the POST) or you update it deliberately with a poll
  loop.
- python_toy still generates the same Markdown.

---

### Project G — Deduping merge for C++ (intermediate, correctness)

**Goal.** Stop double-listing `add` when both `calculator.hpp`
and `calculator.cpp` parse.

**Why.** Chapter 7 stated the conservatism. You now get to
replace it with a rule you can explain.

**Suggested rule.** When appending functions to an existing
module, if an existing function has the same `name`,
`signature`, and `kind`, skip. Prefer the one that has a
docstring. Prefer the header `source_path` ending in `.hpp` if
both exist.

**Files.** `api_model_builder.py`, a new test that scans whole
`cpp_toy` and asserts a single free `add`.

**Beginner pitfalls.**

- Deduping only by name so overloads collapse. Include
  signature.
- Deduping types by name across languages. Module key must stay
  `(language, qualified_name)`.

**Done checks.**

- Header-only parse counts unchanged.
- Full `cpp_toy` scan has one `add` and one `Calculator.add`.
- python_toy unchanged (`__init__.py` and `ops.py` are
  different qualified names, so they must not merge into one
  module).

---

### Project H — Alternative static-site adapter (intermediate, ports)

**Goal.** Implement a second `ISiteGenerator` that does not call
MDWeb, for example a tiny adapter that copies Markdown to an
output folder wrapping each file in a minimal HTML template, or
a MkDocs wrapper. Keep `MdWebCliAdapter` as default.

**Why.** Chapter 5d claimed the port does not secretly mean
MDWeb. Prove it.

**Files to touch.**

1. New adapter under `infrastructure/` (not in `core`).
2. `MdWebSettings` or a sibling settings model for the new
   binary/template path.
3. `build_container` branch on a setting such as
   `mdweb.engine: mdweb | wrap`.
4. Tests with a fake that writes `marker.html` without
   subprocess, plus an optional skip integration test.

**Beginner pitfalls.**

- Changing emitter Markdown to match the new engine without a
  validator update. Contract first.
- Calling subprocess without a timeout.
- Removing `--skip-html`.

**Done checks.**

- Default still MDWeb.
- skip-html still skips both engines.
- python_toy deterministic Markdown unchanged.

---

### Project I — Closed-world validator (beginner, contract tightness)

**Goal.** Reject extra `.md` files not listed in `PagePlan`, and
optionally reject relative links to non-Markdown secrets such as
`.env` even when they sit inside the site folder.

**Why.** Chapter 5d documented the open-world gap: unplanned
files currently pass. Closing the world is stricter for agents.

**Files.** `validator.py`, `test_markdown.py` with a planted
`notes.md`.

**Beginner pitfalls.**

- Deleting extra files from disk inside the validator. Validators
  report; they do not mutate. Mutation is the emitter’s job.
- Breaking humans who add `README.md` on purpose. If you want
  both, add a setting `allow_extra_markdown: true`.

**Done checks.**

- Deterministic python_toy still validates empty.
- A planted extra file produces a clear error string.

---

### Project J — Teach a friend using only python_toy (beginner, communication)

**Goal.** Without adding code, sit with a classmate and complete
Chapter 8’s walkthrough out loud. You are done when they can
name which file to open for a missing `value` property.

**Why.** This book is a classroom. If you cannot teach the
walkthrough, you do not yet own it.

**Done checks.**

- They run skip-llm generate.
- They open `Calculator.md` and find `value`.
- They answer “parser, planner, or emitter?” for a missing file
  versus a `_Type not found._` page versus a missing method on a
  type page that exists.

---

## How to use the toys as a regression kit

Whenever you finish a practice project, run this kit in order:

1. `pytest` for the tests you already had plus the ones you
   added.
2. skip-llm, skip-html generate on `samples/python_toy`.
3. skip-llm, skip-html generate on `samples/csharp_toy`.
4. skip-llm, skip-html generate on `samples/cpp_toy` (knowing
   merge duplication until Project G).
5. Optional mixed tree as in
   `test_orchestrator_multi_language_tree`.

If step 2 fails, your project is not done, even if the new
language works. The architecture’s promise is that seams extend
without rewriting the classroom demo.

Keep generated `docs_out/` out of git. Compare Markdown in a
temporary directory when you need a diff. Do not “golden file”
HTML themes until you have pinned MDWeb versions; themes change
without your parsers changing.

---

## Reading map for a second pass

First pass of the book is narrative. Second pass is file-driven.

**Day one.** Ports under `core/ports/`, then `container.py`, then
`documentation_orchestrator.py`. Recite the seven ports.

**Day two.** `graph.py`, `nodes.py`, `state.py`,
`route_after_validate` on paper. Draw the backpack.

**Day three.** `python_parser.py` with `ops.py` beside it. List
symbols you expect. Compare to a skip-llm page.

**Day four.** `page_planner.py` and `site_builder.py` with a tmp
markdown dir. Run `test_markdown.py` in your head before pytest.

**Day five.** `compact_writer.py` and
`config/local.yaml.example`. Recite merge order.

**Day six.** `cli_adapter.py` and `validator.py`. Recite the
MDWeb argv and the error strings.

**Day seven.** Pick Project A.

Do not start DeepAgents source-reading until day five. The
harness is optional. The baseline is not.

If you only have one weekend, do days one, three, and four. A
documentation agent you cannot emit deterministically is a chat
demo.

---

## Chapter recap in one breath each

**Front matter.** An agent acts more than once with tools; this
book uses a real repo as the classroom.

**Chapter 1.** Hybrid extraction: parsers own facts, models own
prose; `python_toy` is the grading rubric.

**Chapter 2.** Dependencies point inward; composition wires
adapters; state is a backpack.

**Chapter 3.** Domain models are not HTTP schemas; `/generate`
translates.

**Chapter 4.** LangGraph names stages; compact chat is one page
at a time.

**Chapter 5.** Deep tools are few; mutation is `write_page`;
fallback to compact then baseline.

**Chapter 5b.** Typer translates flags; `serve` is the same
container.

**Chapter 5c.** A model is a `/v1` service; keys stay in env;
thinking templates can look like success with empty content.

**Chapter 5d.** Markdown is the contract; MDWeb is a subprocess;
`local.yaml` merges last among files; privacy is tested.

**Chapter 6.** Facade, ports, registry, factory, template
method: names for files you already have.

**Chapter 7.** Three parsers, one `ApiModel`, merge conservatism
on C++.

**Chapter 8.** One job, start to finish, on disk.

If any recap sentence is mysterious, return to that chapter
before starting Project F.

---

## License note

LightDocBot’s software is MIT-licensed. The `LICENSE` file at
the repository root grants permission to use, copy, modify,
merge, publish, distribute, sublicense, and sell copies of the
Software, subject to keeping the copyright notice and permission
notice in all copies or substantial portions. The software is
provided “as is,” without warranty.

Copyright in that file is attributed to Hoi Kwan Yeung
(hoihky), 2026. `pyproject.toml` lists the package license as
MIT as well. When you fork the agent, keep the notice. When you
extract a single adapter into another project, keep the notice
for substantial portions.

This *book text* under `docs/book/` is teaching prose written to
explain that software. Learn from it. Quote short passages with
attribution. If you republish substantial passages — whole
chapters, the glossary as a standalone article, or a rearranged
calque of the parallel language edition — keep attribution fair.
Do not present machine-translated calques as independent
authorship of the other language edition. The English and
Simplified Chinese books are parallel classrooms, not a license
to launder one into the other under a new byline.

The sample calculators under `samples/` exist to teach parsers.
They are not a numeric library. Do not ship them as production
arithmetic. Do use them as the smallest trees that still
exercise functions, methods, properties, and doc comments in
three languages.

The pattern names in Chapter 6 are ordinary
software-engineering vocabulary applied to this repository.
They are not a claim that LightDocBot invented Strategy or
Facade. They are a claim that these files are where those
decisions live here.

When you build your own agent, you are not required to keep the
package names `core`, `application`, `infrastructure`, and
`composition`. You are required, if you want the same benefits,
to keep the dependency rule those names encode: meaning inward,
I/O outward, wiring in one place, delivery at the rim, and a
language model that is never the only authority for structure.

Generated Markdown and HTML in `docs_out/` are outputs of a
job, not third-party secrets by themselves — until you point
the scanner at a private tree. Then the output may contain
internal names. Do not publish `docs_out/` from a private scan
as if it were this MIT sample. The license on LightDocBot does
not grant you rights to your employer’s code just because a
tool this project inspired printed it.

If you use llama.cpp, MDWeb, FastAPI, LangChain, LangGraph,
DeepAgents, Typer, Pydantic, or other dependencies, those
projects have their own licenses. This appendix does not
relicense them. Read their files before you vendor them.

---

## A last look at the classroom

You now have a glossary that talks at beginner length, a map
from files to chapters, projects that prove seams, and a
license note that distinguishes software, teaching prose, and
generated output.

The test of this appendix is not whether you can recite
`ISiteGenerator`. It is whether tomorrow, when a page is
missing `divide`, you open `ops.py`, then the Python parser,
then the module Markdown, then the compact log, in that order,
without asking a chat model where to look.

If you can do that, the book has done its job. If you cannot,
pick the chapter whose recap sentence felt weakest, keep the
corresponding files open, and come back. The repository will
still be here. The interchange format will still start with
three dashes and a title. The merge order will still be
default, `--config`, local, env. Those sentences are enough to
find the rest.
)
