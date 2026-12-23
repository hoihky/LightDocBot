---
title: FastAPI and Pydantic Tutorial
order: 3
---

# Chapter 3 — FastAPI and Pydantic in LightDocBot

When people say they want to “add an API to their agent,” they often
mean they want a route that dumps a prompt into a model. That is the
wrong first move. The first move is to decide which values are domain
truth and which values are transport convenience. LightDocBot uses
Pydantic for both, and FastAPI only at the rim. This chapter teaches
that split by walking the real modules you would create if you were
building the same system from scratch.

If you are new to AI agents, you may have seen a tutorial that starts
with `FastAPI()` on line one and a chat completion on line twenty. The
demo looks like a product. Then someone posts a mistyped path, a missing
field, or a string where a boolean should be, and the agent fails
forty seconds later inside a writer you cannot see from the HTTP
response. LightDocBot’s HTTP layer exists to prevent that class of
surprise. It is not a chatbot. It is a typed door into a documentation
job that already has a name: `DocJobRequest` in, `DocJobResult` out.

You do not need prior FastAPI experience to follow this chapter. You do
need a willingness to read small Python files slowly. The entire HTTP
surface lives in two modules plus a few domain models they depend on:

- `src/lightdocbot/api/schemas.py` — what JSON may look like
- `src/lightdocbot/api/app.py` — how routes use those shapes
- `src/lightdocbot/core/models/job.py` — what a job means
- `src/lightdocbot/core/models/config.py` — what settings mean
- `src/lightdocbot/composition/container.py` — how the process is wired
- `src/lightdocbot/main.py` — how the CLI starts the same engine

Open those files and keep them nearby. The rest of this chapter is a
guided walk, not a second copy of the repository.

## 3.1 Why Pydantic sits in core models and API schemas

An agent project crosses many boundaries. YAML becomes settings. CLI
flags become a job request. JSON becomes the same job request. Parser
output becomes an `ApiModel`. A finished run becomes a result object
that humans and machines both need to understand. Without a declared
shape at each crossing, you get a fog of dictionaries. Keys appear and
disappear. A path is sometimes a string and sometimes a `Path`. An enum
is sometimes `"local"` and sometimes a typo that only fails inside a
writer forty seconds later.

Pydantic’s value in LightDocBot is not that it is fashionable. Its
value is that every boundary can refuse nonsense early. Inside
`core/models`, models describe what the application means. Inside
`api/schemas.py`, models describe what a client may send and receive
over HTTP. Both layers use the same library, but they answer different
questions. Core asks what a documentation job needs. HTTP asks what is
safe and convenient to serialize.

If you build from scratch, create the domain models before you install
FastAPI. A working `DocJobRequest` that you can construct in a unit
test is more valuable than a `/generate` route that accepts an untyped
dict. Tests in this repository already prove the point:
`tests/test_orchestrator.py` never imports FastAPI. It builds a
container, constructs a `DocJobRequest`, and calls
`orchestrator.run`. The HTTP chapter comes third in this book because
the job object had to exist first.

### 3.1.1 What the HTTP body can and cannot carry

Before Pydantic enters the story, notice what crosses the wire on
`POST /generate`. The body is UTF-8 text that a client serialized. It
is not a Python object. It cannot contain a `pathlib.Path`, a live
enum class, an open file handle, or any other in-process handle. It
can only carry nested maps, lists, text, numbers, booleans, and a
null marker. That limitation is why LightDocBot keeps a separate HTTP
schema: the wire language is poorer than the domain language, and the
route must translate deliberately.

A request that means “document this tree, skip HTML, skip the model”
might look like this on the wire:

```json
{
  "source_root": "samples/python_toy",
  "markdown_dir": "docs_out/markdown",
  "skip_html": true,
  "skip_llm": true,
  "project_name": "python_toy"
}
```

That payload is not a `DocJobRequest`. It is not even a Python dict
yet. It is text. FastAPI turns the text into a dict, then asks
Pydantic to build a `GenerateRequest`. Only after that conversion
succeeds does your route function run.

Why does this matter for an agent beginner? Because the language model
is not the only place where structure can be negotiated. The HTTP
boundary also negotiates structure, and it should be stricter than a
chat prompt. A prompt can shrug at a missing field and improvise. A
job API must not.

Another practical detail: the wire format used here does not allow
comments or trailing commas. That is one reason LightDocBot keeps
operator-facing settings in YAML (`config/default.yaml`) while keeping
machine-posted job bodies in this stricter text form. Humans edit
YAML. Programs post job JSON. Do not mash those two habits into one
vague “data blob” in your head.

### 3.1.2 What validation means

Validation, in this chapter, means checking that incoming data matches
a declared shape before the rest of the program treats it as true.
Pydantic validation is not moral judgment and it is not a full business
rule engine. It answers questions like:

- Is `source_root` present?
- Is `skip_html` a boolean?
- Is `llm_mode` one of the allowed strings?
- Are optional fields either omitted, `null`, or the right type?

It does not, by itself, answer:

- Does that directory exist on disk?
- Is the llama.cpp server reachable?
- Will MDWeb succeed?
- Is the project name a good title for humans?

Those later questions need handlers, orchestrators, or adapters. A
common beginner mistake is to believe that “we use Pydantic” means
“invalid jobs cannot happen.” Invalid JSON cannot become a
`GenerateRequest`. An invalid source directory can still arrive as a
perfectly typed string. LightDocBot therefore validates in layers,
which section 3.4 will unpack.

Here is a teaching variant that shows the difference. This is not
repository code. It is the kind of check people accidentally stuff into
the wrong layer:

```python
# teaching variant — do not copy this into core/models/job.py
from pydantic import BaseModel, field_validator
from pathlib import Path


class NaiveGenerateRequest(BaseModel):
    source_root: str

    @field_validator("source_root")
    @classmethod
    def must_exist(cls, value: str) -> str:
        if not Path(value).is_dir():
            raise ValueError("source_root must be a directory")
        return value
```

That validator looks responsible. It also ties a JSON schema to the
machine that happens to be running the API process. A client on another
host cannot send a path that exists on the worker’s disk and have the
schema document that rule honestly. LightDocBot keeps “is this JSON
well typed?” in Pydantic and “does this directory exist here?” in the
route as an `HTTPException`. That split is a design choice, not a
limitation of the library.

### 3.1.3 The dictionary fog, shown rather than preached

Suppose you skipped Pydantic and wrote an agent job as a dict:

```python
# teaching variant — the fog
job = {
    "source": "/tmp/src",
    "skipLlm": True,
    "llm": "loccal",
}
```

A later function might look for `source_root`. Another might look for
`skip_llm`. A third might compare `llm` to `"local"`. None of those
mismatches fail at construction. They fail when a branch is missed.
In an agent, that branch might be “call the model” versus “write
deterministic Markdown,” and the miss might cost a cloud invoice or a
hung local server.

The real domain object refuses some of that fog at construction time.
From `src/lightdocbot/core/models/job.py`:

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

Field names are now part of the type. `llm_mode` cannot be `"loccal"`
because `LlmMode` only knows `"local"` and `"cloud"`. `source_root` is
a `Path`, so later code can call `.resolve()` without guessing. Optional
outputs are `None` rather than missing keys.

Try this in a Python shell from the project environment:

```python
from pathlib import Path
from lightdocbot.core.models.job import DocJobRequest
from lightdocbot.core.enums import LlmMode

DocJobRequest(source_root=Path("/tmp/does-not-need-to-exist-yet"))
```

That constructor succeeds even if the path is missing, because the
domain model does not talk to the filesystem. Then try:

```python
from pydantic import ValidationError

try:
    DocJobRequest(source_root=Path("."), llm_mode="loccal")  # type: ignore[arg-type]
except ValidationError as exc:
    print(exc)
```

You should see a validation error naming `llm_mode`. That is the early
refusal this chapter keeps celebrating. Notice you did not start
uvicorn. You did not import FastAPI. Domain validation is useful
without a web server.

### 3.1.4 Two neighborhoods, one library

Pydantic is a single toolkit used in two neighborhoods.

The core neighborhood (`core/models/job.py`, `core/models/config.py`,
and related files) models meaning. Paths are `Path`. Nested settings
are nested models. Defaults describe product behavior: local LLM,
compact writer, Markdown under `docs_out/markdown`. These objects are
imported by the orchestrator, the CLI, tests, and the API mapper. They
must not import FastAPI.

The HTTP neighborhood (`api/schemas.py`) models transport. Paths are
`str`. Responses include only fields a client should see. Descriptions
on `Field(...)` become OpenAPI documentation. These objects may import
enums from core, because an enum is meaning that happens to serialize
as a string. They should not import scanners, writers, or LangGraph.

A teaching variant of the wrong neighborhood mix looks like this:

```python
# teaching variant — a core model that knows too much
from fastapi import Query
from pydantic import BaseModel


class CoupledJob(BaseModel):
    source_root: str
    pretty: bool = Query(False)  # now the domain depends on FastAPI
```

If application code imports `CoupledJob`, every unit test becomes a
web test. LightDocBot never does this. `DocJobRequest` has no FastAPI
types. `GenerateRequest` has no `Path`. The mapper in `api/app.py`
is the only function that must speak both languages.

### 3.1.5 Misconceptions to drop before the rest of the chapter

Misconception: “Pydantic is the database.” It is not. Nothing in
LightDocBot persists jobs. A `DocJobResult` is a value object for one
run. When the process exits, the result is gone unless a client saved
the JSON. Section 3.10 will force you to feel that gap.

Misconception: “If I annotate a FastAPI route with a dict, I have an
API contract.” You have an untyped hole. OpenAPI will show a generic
object. Clients will invent keys. You will debug them by reading logs.

Misconception: “Settings models and request models should be the same
class so I do not repeat fields.” Repetition at a boundary is cheaper
than coupling YAML knobs to public JSON forever. Writer mode, token
limits, and API keys belong in settings. Source root and skip flags
belong on the job. The overlap you do see (`llm_mode`, output
directories) is overlap of intent, not proof that one class should
serve three masters.

Misconception: “Validation is unfriendly.” Early structured failure is
the friendly option. A 422 with a field location is kinder than a
stack trace from a Markdown writer that assumed a boolean.

Try this as a reading drill, not as a coding drill: skim
`core/models/job.py` and `api/schemas.py` and mark every field that
exists in only one file. You should find `config_path` on the domain
request, `job_id` and counts on the result/response pair, and no
secrets on either public HTTP model. Keep that list. Section 3.2 will
explain each difference instead of treating them as accidents.

## 3.2 Domain models versus HTTP schemas

Open `src/lightdocbot/core/models/job.py` and
`src/lightdocbot/api/schemas.py` side by side. `DocJobRequest` uses
`Path` for `source_root` and for optional output directories. It
carries optional `project_name`, `site_title`, `llm_mode`, and flags
such as `skip_html` and `skip_llm`. There is also a `config_path`
field that the CLI can set. `GenerateRequest` looks similar, but every
path-like field is a `str`, because JSON has no native path type.

That duplication is intentional. The FastAPI handler expands and
resolves strings into `Path` objects, checks that the source root is a
directory, and only then constructs a `DocJobRequest`. On the way out,
`DocJobResult` becomes `GenerateResponse`, with paths turned back into
strings for JSON. The conversion is a firewall. Clients cannot force
the domain to accept a half-parsed path object, and the domain does not
need to freeze HTTP field naming forever.

### 3.2.1 Side by side: the two request types

Here is the HTTP body model, quoted from `api/schemas.py`:

```python
class GenerateRequest(BaseModel):
    """Body for POST /generate."""

    source_root: str = Field(..., description="Path to the project source root")
    markdown_dir: str | None = None
    html_dir: str | None = None
    project_name: str | None = None
    site_title: str | None = None
    llm_mode: LlmMode | None = None
    skip_html: bool = False
    skip_llm: bool = False
```

And here, again, is the domain request from `core/models/job.py`:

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

Read them as a table in your mind.

| Concern            | `GenerateRequest`     | `DocJobRequest`        |
|--------------------|-----------------------|------------------------|
| Source tree        | `str`                 | `Path`                 |
| Markdown output    | `str \| None`         | `Path \| None`         |
| HTML output        | `str \| None`         | `Path \| None`         |
| Project name       | `str \| None`         | `str \| None`          |
| Site title         | `str \| None`         | `str \| None`          |
| LLM mode           | `LlmMode \| None`     | `LlmMode \| None`      |
| Skip HTML          | `bool = False`        | `bool = False`         |
| Skip LLM           | `bool = False`        | `bool = False`         |
| Config path        | absent                | `Path \| None`         |
| OpenAPI description| present on source     | unnecessary            |

The shared fields are the job. The extra domain field is operator
context from the CLI. The extra HTTP metadata is documentation for
generated docs at `/docs`. Same library, different audience.

`Field(...)` on `source_root` means the field is required. In Pydantic
v2, `...` (Ellipsis) is the historical way to say “no default.” A
client who posts `{}` never reaches `generate`. FastAPI returns 422.
The domain constructor also requires `source_root`, but tests pass a
`Path` directly instead of JSON.

### 3.2.2 Why `Path` cannot travel in JSON

JSON strings are just strings. `"~/src"` is not automatically your
home directory. `"docs_out/markdown"` is not automatically relative to
the repository. A Windows-style absolute path string is not automatically a Windows
path object. If you declare `source_root: Path` on a FastAPI body
model, Pydantic can coerce a string into a `Path`, and that sometimes
works in demos. LightDocBot still keeps HTTP fields as `str` and
performs conversion in the handler. The reason is pedagogical and
practical: conversion is a moment where policy lives.

Look at the real mapper in `api/app.py`:

```python
source = Path(body.source_root).expanduser()
if not source.is_dir():
    raise HTTPException(status_code=400, detail=f"source_root not found: {source}")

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

Three policies hide in those few lines.

First, `expanduser()` turns `~/code/foo` into an absolute-ish path
under the worker’s home. That is operator courtesy. It is also a
reminder that the path is interpreted on the server, not on the
client. A CI machine’s `~` is not your laptop’s `~`.

Second, `is_dir()` is a local filesystem check. A string that looks
like a directory in JSON is not a directory until this process says
so. Failure is HTTP 400, not a failed job object, because no job
began.

Third, `.resolve()` freezes the path after the check. Relative
`markdown_dir` values become absolute against the process current
working directory. The domain then carries `Path` objects so pipeline
nodes never re-parse strings.

Notice what is missing: `config_path=`. The API mapper does not set
it. Settings were loaded when the container was built. The HTTP
request cannot point the process at a different YAML file mid-flight.
The CLI can pass `--config` because the CLI builds the container for
that invocation. Section 3.9 returns to that asymmetry.

### 3.2.3 Side by side: the two result types

The outbound pair is as important as the inbound pair. Domain result
from `core/models/job.py`:

```python
class DocJobResult(BaseModel):
    """Outcome of a documentation generation job."""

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

HTTP response from `api/schemas.py`:

```python
class GenerateResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str | None = None
    markdown_dir: str | None = None
    html_dir: str | None = None
    project_name: str | None = None
    languages: list[str] = Field(default_factory=list)
    module_count: int = 0
    type_count: int = 0
    page_count: int = 0
    errors: list[str] = Field(default_factory=list)
    llm_mode: LlmMode | None = None
```

The domain keeps `source_root` on the result. The HTTP response does
not echo it. That is a small product choice: the client already sent
the source, and echoing server-resolved paths can leak worker layout.
The HTTP response does return output directories as strings, because
the client needs to know where artifacts went on the machine that ran
the job.

`job_id` is required on the response and defaulted on the domain
object. The route copies `result.job_id`. If the orchestrator returns
a result without going through the default factory, the identifier
still has to be a string. Counts default to zero so a failed job can
still serialize without `None` arithmetic.

The mapper on the way out is mechanical and should stay mechanical:

```python
return GenerateResponse(
    job_id=result.job_id,
    status=result.status,
    message=result.message,
    markdown_dir=str(result.markdown_dir) if result.markdown_dir else None,
    html_dir=str(result.html_dir) if result.html_dir else None,
    project_name=result.project_name,
    languages=result.languages,
    module_count=result.module_count,
    type_count=result.type_count,
    page_count=result.page_count,
    errors=result.errors,
    llm_mode=result.llm_mode,
)
```

Resist the urge to write `GenerateResponse.model_validate(result)`.
The types do not match (`Path` versus `str`), and a silent extra field
on the domain object should not appear in JSON just because names
overlap. Hand mapping is the firewall staying awake.

### 3.2.4 What the public body refuses to own

Notice what the API does not expose. Writer mode lives in settings,
not in the public generate body. Token limits live in settings. MDWeb
theme paths live in settings. API keys never appear on any HTTP
schema. Scanning include lists live in YAML.

That is a product choice: the HTTP surface stays small while operators
still tune behavior through configuration. When you design your own
agent API, ask which knobs belong per request and which belong to
deployment. Putting every internal switch on the request schema creates
a false sense of flexibility and a permanent compatibility burden.

A teaching variant of the overloaded body looks like this:

```python
# teaching variant — too many knobs on the public contract
class KitchenSinkGenerateRequest(BaseModel):
    source_root: str
    skip_html: bool = False
    skip_llm: bool = False
    writer_mode: str = "compact"
    temperature: float = 0.2
    max_tokens: int = 512
    openai_key: str | None = None
    exclude_dirs: list[str] = []
    prompt_override: str | None = None
```

Each field is defensible in isolation. Together they turn every client
into a configuration file, freeze names you might want to rename in
YAML, and invite someone to paste a cloud key into an HTTP log. 
LightDocBot’s `GenerateRequest` is boring on purpose. Boring is how
contracts survive.

`llm_mode` is the notable exception. It is optional on both the CLI
and the HTTP body so one invocation can override the configured
default without editing YAML. The orchestrator still does this:

```python
mode = request.llm_mode or self._settings.llm.mode
request = request.model_copy(update={"llm_mode": mode})
```

If the client omits `llm_mode`, settings win. If the client sends
`"cloud"`, the request wins for that run. `model_copy` keeps the rest
of the request intact. You will see that pattern again whenever a
default must be resolved once and then treated as fact.

### 3.2.5 Try this: name every translator

Write, on paper, the two translators LightDocBot already has:

1. Typer flags → `DocJobRequest`
2. `GenerateRequest` → `DocJobRequest`

Then write the two reverse translators:

3. `DocJobResult` → Rich table + exit code
4. `DocJobResult` → `GenerateResponse`

If you cannot fill those four without looking, read `main.py` and
`api/app.py` again before continuing. The architecture of Chapter 2 is
not complete until you can see those four functions as the only places
transport is allowed to matter.

Misconception: “Duplicated fields mean I should use inheritance.”
`class GenerateRequest(DocJobRequest)` would drag `Path` and
`config_path` into JSON. `class DocJobRequest(GenerateRequest)` would
drag HTTP descriptions into the orchestrator. Inheritance is the wrong
tool for a boundary. Mapping is the right tool.

Misconception: “I can share one model if I configure JSON encoders for
`Path`.” You can. You will then spend a year explaining why a POSIX
path string in a log is not the path the client sent. LightDocBot
prefers obvious `str(...)` calls in one function.

## 3.3 Settings models as nested contracts

`AppSettings` in `core/models/config.py` is a tree. `LlmSettings` holds
mode, temperature, `max_tokens`, and nested local/cloud endpoints.
Each endpoint knows a base URL, an optional inline key, an environment
variable name for the real key, a model id, a `disable_thinking` flag,
and an `extra_body` dictionary for vendor-specific chat options.
`MdWebSettings` holds the CLI path, theme path, title, and footer.
`ScanningSettings` lists include extensions and exclude directories.
`OutputSettings` provides default Markdown and HTML directories.
`AgentSettings` chooses writer mode, write retries, and context caps.

Nested models keep YAML readable and validation local. If
`llm.local.base_url` is malformed, you want failure at settings load,
not halfway through MDWeb. LightDocBot loads YAML, merges layers,
applies a few environment overrides by hand, and then calls
`AppSettings.model_validate`. It does not use
`pydantic-settings.BaseSettings` as the primary loader, even though
the dependency may appear in the project. That is worth noticing when
you build your own system: Pydantic validation and “settings from the
environment” are related habits, not one mandatory base class.

### 3.3.1 The root is a composition of defaults

The root model is small because the children do the work:

```python
class AppSettings(BaseModel):
    """Root settings object loaded from config/default.yaml."""

    llm: LlmSettings = Field(default_factory=LlmSettings)
    mdweb: MdWebSettings = Field(default_factory=MdWebSettings)
    scanning: ScanningSettings = Field(default_factory=ScanningSettings)
    output: OutputSettings = Field(default_factory=OutputSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
```

`default_factory=LlmSettings` means “if the YAML omits `llm:`,
construct a fresh `LlmSettings()`.” That is different from sharing one
mutable default object across instances. Beginners coming from bare
Python dataclasses sometimes write `llm: LlmSettings = LlmSettings()`
and then wonder why tests contaminate each other. Pydantic’s
`Field(default_factory=...)` is the safe form for nested models and
for lists.

Try this:

```python
from lightdocbot.core.models.config import AppSettings

empty = AppSettings()
print(empty.llm.mode)
print(empty.llm.local.base_url)
print(empty.output.markdown_dir)
print(empty.agent.writer_mode)
```

You should see the product defaults: local mode, the llama.cpp-style
URL `http://127.0.0.1:8080/v1`, `docs_out/markdown`, and compact
writer mode. Those defaults are not HTTP concerns. They are how the
agent behaves when nobody posted JSON at all.

### 3.3.2 Endpoint settings are nested on purpose

One LLM mode is not one server. LightDocBot always carries both a
local endpoint and a cloud endpoint inside `LlmSettings`, then selects
which one to use:

```python
class LlmEndpointSettings(BaseModel):
    """Connection settings for one OpenAI-compatible endpoint."""

    base_url: str = "http://127.0.0.1:8080/v1"
    api_key: str | None = None
    api_key_env: str | None = None
    model: str = "local-model"
    disable_thinking: bool = False
    extra_body: dict | None = None


class LlmSettings(BaseModel):
    """LLM provider selection and endpoints."""

    mode: LlmMode = LlmMode.LOCAL
    temperature: float = 0.2
    max_tokens: int = 512
    local: LlmEndpointSettings = Field(default_factory=LlmEndpointSettings)
    cloud: LlmEndpointSettings = Field(
        default_factory=lambda: LlmEndpointSettings(
            base_url="https://api.openai.com/v1",
            api_key_env="OPENAI_API_KEY",
            model="gpt-4.1-mini",
        )
    )
```

The cloud factory lambda is a teaching moment. Local defaults and
cloud defaults are different objects. If both used
`default_factory=LlmEndpointSettings`, cloud mode would silently aim
at `127.0.0.1:8080` until an operator noticed. Nested models let each
branch have its own story.

`api_key` may be inline, but the YAML comments and the loader treat
that as a last resort. `api_key_env` names an environment variable.
`/config` will never return either field. The HTTP summary only
returns `local_base_url` and `cloud_base_url`. That is nested
contracts meeting redaction: the settings tree is rich, the public
projection is poor on purpose.

`disable_thinking` and `extra_body` exist because some local models
put useful text in a reasoning channel. They are not FastAPI query
parameters. They are deployment knowledge. If you promoted them onto
`GenerateRequest`, every client would have to understand llama.cpp
chat templates. Keep vendor scars in settings.

### 3.3.3 The other branches of the tree

`MdWebSettings` is how LightDocBot invokes an external static site
generator without pretending MDWeb is a Python library:

```python
class MdWebSettings(BaseModel):
    """How LightDocBot invokes the MDWeb CLI."""

    cli_path: Path = Path("mdweb")
    theme_path: Path | None = None
    site_title: str = "API Reference"
    footer: str | None = "<p>Generated by LightDocBot</p>"
```

`cli_path: Path = Path("mdweb")` is a bare command name, not
necessarily a filesystem path under the repo. The loader special-cases
that pattern so `"mdweb"` can stay on `PATH`. Relative paths that look
like files are resolved against the project root. HTTP never sees this
object whole; `/config` stringifies `cli_path` for operators.

`ScanningSettings` is a list of extensions and a list of directory
names to skip. Those lists are why a generate job does not document
`.venv`. They are not per-request fields. Changing them is a
deployment or repository decision.

`OutputSettings` supplies default directories when a request omits
`markdown_dir` and `html_dir`. The HTTP mapper only resolves paths
when the body provided them. If both are omitted, the orchestrator and
pipeline consult settings. Two layers of defaulting can confuse
beginners: request defaults (`None` meaning “not specified”) versus
settings defaults (actual directories). `None` on the request is not
the same as `Path("docs_out/markdown")` on settings.

`AgentSettings` is the writer personality:

```python
class AgentSettings(BaseModel):
    """Tunables for the documentation writer agent."""

    max_write_retries: int = 2
    skip_llm_on_empty: bool = True
    writer_mode: WriterMode = WriterMode.COMPACT
    max_context_chars: int = 3500
```

This is the cluster of knobs people most often try to put on the HTTP
body after the first demo. Resist. Compact versus deep changes
resource needs. Context caps exist because small local models choke.
Retries are operational. None of that is a source-tree fact.

### 3.3.4 YAML is the human projection of the same tree

`config/default.yaml` is not a second schema. It is the committed,
portable projection of `AppSettings`. A shortened view of the real
file:

```yaml
llm:
  mode: local
  temperature: 0.2
  max_tokens: 512
  local:
    base_url: http://127.0.0.1:8080/v1
    api_key: null
    api_key_env: LIGHTDOCBOT_LOCAL_API_KEY
    model: local-model
    disable_thinking: false
  cloud:
    base_url: https://api.openai.com/v1
    api_key: null
    api_key_env: OPENAI_API_KEY
    model: gpt-4.1-mini

output:
  markdown_dir: docs_out/markdown
  html_dir: docs_out/html

agent:
  writer_mode: compact
  max_context_chars: 3500
```

Pydantic’s `model_validate` accepts this nested dict after YAML load
and after merge. If someone writes `mode: loccal` in YAML, load fails
before `create_app` returns. That is the same enum that protects JSON.
One meaning, two texts.

The loader’s order, from `infrastructure/config_loader.py`, is part of
the contract:

```text
default.yaml → optional --config file → local.yaml → env overlays
then AppSettings.model_validate(raw)
then resolve relative paths against the project root
```

Later layers win among files, and `local.yaml` stays last so a
committed shared file cannot clobber machine secrets. HTTP is not in
this list. Posting JSON does not merge YAML. Posting JSON creates a
job request that uses whatever settings the process already has.

### 3.3.5 Path resolution after validation

Path fields on settings are resolved after validation so relative
values make sense against the project root. That small post-step
prevents a classic agent bug where a config file “works on my machine”
because the process happened to start in the right directory.

The helper in the loader treats three cases:

1. `None` stays `None`.
2. Absolute paths stay absolute.
3. Bare command names such as `mdweb` stay bare so `PATH` works.
4. Other relative paths resolve against the repository root.

That is not Pydantic. That is policy after Pydantic. Beginners often
try to implement (3) as a field validator on `MdWebSettings`. Then
unit tests that construct `MdWebSettings(cli_path=Path("mdweb"))`
suddenly depend on where the test process started. Keep coercion that
needs a project root in the loader that knows the project root.

Try this after reading `load_settings`:

```python
from lightdocbot.infrastructure.config_loader import load_settings

settings = load_settings()
print(type(settings))
print(settings.mdweb.cli_path)
print(settings.output.markdown_dir)
```

You are looking at a validated tree, not a dict from YAML. Attribute
access is the point. `settings["llm"]` should feel like a step
backward.

### 3.3.6 Why the primary loader is not BaseSettings

`BaseSettings` from pydantic-settings is a legitimate tool. It maps
environment variables onto fields with a naming convention. LightDocBot
still loads YAML by hand, merges dicts, applies a few explicit env
keys, and validates once. Reasons that matter for an agent beginner:

- YAML files are nested in a way operators already understand.
- Merge order across three files is easier to see in functions than
  in implicit env alias metadata.
- Only a handful of env vars are honored (`LIGHTDOCBOT_LLM_BASE_URL`,
  `LIGHTDOCBOT_LLM_MODEL`, `LIGHTDOCBOT_MDWEB_CLI`,
  `LIGHTDOCBOT_MDWEB_THEME`, plus keys named by `api_key_env`).
- Secrets should not need a unique env var for every nested field.

You can adopt `BaseSettings` in your own agent. Do it because you
want env-shaped configuration, not because a template imported it.
LightDocBot’s lesson is: `model_validate` is the essential API.
Everything around it is product policy.

Misconception: “Nested models are over-engineering for a small YAML
file.” Flat settings with keys like `llm_local_base_url` become
unreadable at twenty fields and impossible at forty. Nesting is how
the YAML and the Python stay isomorphic.

Misconception: “`AppSettings` should be the FastAPI dependency.” If
routes took `AppSettings` as a request body, clients could overwrite
exclude directories and theme paths per call. The container holds
settings for process lifetime. Routes read `box["container"].settings`
only for `/config`, and they project a redacted summary.

## 3.4 Validation, enums, and defaults

Enums in `core/enums.py` inherit from `str` and `Enum`. `LlmMode` is
`local` or `cloud`. `WriterMode` is `compact` or `deep`. `JobStatus`
includes `pending`, `running`, `succeeded`, `failed`, and `cancelled`.
String enums keep YAML and OpenAPI readable while still rejecting
`"loccal"` at parse time.

Defaults matter as much as validation. `DocJobResult` creates a
`job_id` with a UUID factory and starts at `pending`. In the current
codebase, production paths mainly set `succeeded` or `failed`. The
unused statuses are not wasted theater; they mark room for
asynchronous jobs later without renaming the public contract. When you
teach yourself to design agent APIs, leave honest extension points in
enums rather than inventing a second status vocabulary six months
later.

### 3.4.1 Why `class LlmMode(str, Enum)` looks odd and is correct

```python
class LlmMode(str, Enum):
    """Which LLM backend to use for narrative generation."""

    LOCAL = "local"
    CLOUD = "cloud"
```

Inheriting from `str` and `Enum` means a value is both an enum member
and a string. JSON serialization emits `"local"`, not
`{"LlmMode": "LOCAL"}`. YAML can say `mode: local`. OpenAPI shows a
string enum. Comparisons against the string `"local"` often succeed,
which is convenient and slightly dangerous. Prefer
`LlmMode.LOCAL` in Python and let the boundary serialize.

`JobStatus` is the HTTP-visible lifecycle:

```python
class JobStatus(str, Enum):
    """Lifecycle status for a documentation job."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
```

Synchronous `/generate` will not linger in `running` for a client,
because the response is written after `orchestrator.run` returns. The
enum still includes `running` and `cancelled` so a future queue can
reuse `GenerateResponse.status` without a breaking change. That is
contract design hiding in an enum file.

`WriterMode` is not imported by `api/schemas.py`. Confirm it:

```python
# real imports from api/schemas.py
from lightdocbot.core.enums import JobStatus, LlmMode
```

No `WriterMode`. The public JSON cannot select deep mode. Operators
set it in YAML. If you add it to `GenerateRequest` later, you are
making a product decision that local-first laptops may regret.

### 3.4.2 Default factories versus zero values

Lists and UUIDs must not use mutable or shared defaults casually.

```python
job_id: str = Field(default_factory=lambda: str(uuid4()))
languages: list[str] = Field(default_factory=list)
errors: list[str] = Field(default_factory=list)
```

Each new `DocJobResult()` gets a new id and new lists. Integers can
use `= 0` because `0` is immutable enough to share. Booleans use
`False`. Optional paths use `None`.

Try this:

```python
from lightdocbot.core.models.job import DocJobResult

a = DocJobResult()
b = DocJobResult()
print(a.job_id == b.job_id)
a.errors.append("boom")
print(b.errors)
```

You want `False` on the id comparison and `[]` on `b.errors`. If you
ever write `errors: list[str] = []` on a non-Pydantic class, you may
not get that isolation. Pydantic models copy defaults more carefully,
but `default_factory` is still the habit to learn.

### 3.4.3 Three moments of validation

Validation appears at three moments. Config load turns YAML into
`AppSettings`. HTTP intake turns JSON into `GenerateRequest` and
returns 422 on schema errors automatically through FastAPI. Domain
construction then applies extra rules the schema cannot express alone,
such as “this path must already be a directory.” Keep those extra
rules in the handler or a small mapper. Do not pretend every business
rule belongs inside the Pydantic model if the rule needs filesystem
access.

Moment one — settings:

```python
settings = AppSettings.model_validate(raw)
```

Moment two — HTTP body. You do not call this yourself. FastAPI does,
because the route is typed:

```python
def generate(body: GenerateRequest) -> GenerateResponse:
    ...
```

Moment three — filesystem and mapping:

```python
if not source.is_dir():
    raise HTTPException(status_code=400, detail=f"source_root not found: {source}")
```

A fourth unofficial moment happens inside the orchestrator: exceptions
become `DocJobResult(status=FAILED, errors=[...])`. That is not schema
validation. That is runtime folding. Section 3.8 treats it as error
style, not as Pydantic.

### 3.4.4 OpenAPI, briefly, because the schemas already are a spec

OpenAPI is a machine-readable description of an HTTP API: paths,
methods, request bodies, response bodies, and status codes. FastAPI
builds an OpenAPI document from your route signatures and Pydantic
models. You do not write that document by hand in LightDocBot.

When the server is running, two browser views usually exist:

- `/docs` — Swagger UI generated from the OpenAPI JSON
- `/redoc` — an alternate reader for the same document
- `/openapi.json` — the document itself

`create_app` sets the metadata that appears at the top of that
document:

```python
app = FastAPI(
    title="LightDocBot",
    description="Generate API reference Markdown and HTML from source trees",
    version=__version__,
)
```

`response_model=HealthResponse` tells OpenAPI what `/health` returns.
`body: GenerateRequest` tells OpenAPI what `/generate` accepts.
`Field(..., description="Path to the project source root")` becomes
help text on that property. String enums become enumerated string
types. This is why HTTP schemas exist even when they look like twins
of domain models: the public spec should describe JSON, not Python
`Path` objects.

You do not need to memorize OpenAPI YAML. You need to remember that
every public Pydantic field is a promise to clients you have never
met, including your future self writing a CI script.

### 3.4.5 What a 422 looks like, so it stops feeling mysterious

If a client omits `source_root`, FastAPI never calls `generate`. The
body is a structured error. A typical shape looks like this:

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "source_root"],
      "msg": "Field required",
      "input": {}
    }
  ]
}
```

`loc` is a path into the request. `body` means the JSON body, not a
query string. If `llm_mode` is `"loccal"`, `loc` will name
`llm_mode` and the type will describe an enum parsing failure.

Try this with the in-process test client, which does not need a real
TCP port:

```python
from fastapi.testclient import TestClient
from lightdocbot.api.app import create_app
from lightdocbot.composition.container import build_container

client = TestClient(create_app(build_container()))
print(client.post("/generate", json={}).status_code)
print(client.post("/generate", json={}).json())
```

Expect 422 and a `detail` list. Then try a typed but missing directory:

```python
response = client.post(
    "/generate",
    json={"source_root": "/definitely-not-a-real-light-doc-bot-tree"},
)
print(response.status_code)
print(response.json())
```

Expect 400 and `detail` as a string starting with
`source_root not found`. That difference — list of field errors versus
one handler message — is how you tell moment two from moment three
without reading stack traces.

Misconception: “422 means my route has a bug.” 422 means the client
missed the contract. 500 means you probably have a bug. 400 in this
service means the JSON was typed but unusable on this machine. 200
with `status: failed` means a job ran and reported failure. Learn that
vocabulary; it is most of HTTP debugging for this project.

## 3.5 The FastAPI application factory and `AppContainer`

`create_app` in `api/app.py` accepts an optional `AppContainer`. If
none is provided, it builds one with `build_container()`. The factory
stores the container in a small closure dictionary and defines routes
that read from it. This pattern is humble and testable. Tests can
inject a container. The CLI `serve` command can build a container with
an explicit config path and pass it in. There is no global singleton
that makes import order painful.

Composition itself lives in `composition/container.py`.
`build_container` loads settings, constructs scanners, parser
registries, emitters, validators, MDWeb adapters, and an LLM factory,
then hands those collaborators to `DocumentationOrchestrator`. The API
never sees those collaborators directly. It only needs
`container.settings` for the config summary and
`container.orchestrator` for generate. That narrow view is the point
of a composition root: the HTTP layer should not become a second
wiring map.

### 3.5.1 Why a factory function instead of `app = FastAPI()` at import

Many FastAPI tutorials export a module-level `app` object:

```python
# teaching variant — harder to test and harder to configure
from fastapi import FastAPI

app = FastAPI()
container = build_container()  # runs at import, uses cwd, no tests


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
```

Importing that module starts loading YAML. Tests cannot swap
collaborators without patching globals. Two configs cannot produce two
apps in one process cleanly. LightDocBot uses a factory:

```python
def create_app(container: AppContainer | None = None) -> FastAPI:
    app = FastAPI(
        title="LightDocBot",
        description="Generate API reference Markdown and HTML from source trees",
        version=__version__,
    )
    box = {"container": container or build_container()}
    # route definitions that close over box ...
    return app
```

`create_app` is a function you call after you know which container you
want. `api/__init__.py` re-exports it and nothing else:

```python
"""FastAPI HTTP surface for LightDocBot."""

from lightdocbot.api.app import create_app

__all__ = ["create_app"]
```

The package is a factory, not a running server. uvicorn receives the
object the factory returns. That delay is how CLI `--config` can win.

### 3.5.2 The `box` dictionary is a shared lookup, not a framework

```python
box = {"container": container or build_container()}
```

Route functions are nested inside `create_app`, so they can close over
`box`. A nested function could also close over a local variable named
`container`, and for today’s read-only use that would work. The dict
is a tiny mutable holder: every route looks up the same key, and a
future hot-reload could replace `box["container"]` without redefining
routes. LightDocBot does not hot-reload. The pattern still documents
“there is one process-wide application graph, and routes do not own
it.”

Read a route with that in mind:

```python
@app.get("/config", response_model=ConfigSummaryResponse)
def config_summary() -> ConfigSummaryResponse:
    settings = box["container"].settings
    return ConfigSummaryResponse(
        llm_mode=settings.llm.mode,
        local_base_url=settings.llm.local.base_url,
        cloud_base_url=settings.llm.cloud.base_url,
        mdweb_cli_path=str(settings.mdweb.cli_path),
        markdown_dir=str(settings.output.markdown_dir),
        html_dir=str(settings.output.html_dir),
    )
```

The route does not call `load_settings()`. It does not construct
`LlmProviderFactory`. It projects. If you ever find yourself importing
`ProjectScanner` inside `api/app.py`, you have broken the factory
story.

### 3.5.3 What `build_container` actually constructs

Quoted from `composition/container.py`, slightly compressed:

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

`AppContainer` only exposes two public attributes. Everything else is
captured inside the orchestrator. FastAPI’s world is those two names.
That is extreme narrowing, and it is why this chapter can stay about
HTTP instead of becoming a second architecture chapter.

`config_path` enters at `build_container`, not at `create_app`. The
app factory does not know YAML. The CLI `serve` command knows YAML,
builds the container, and then asks for an app:

```python
container = build_container(config)
api = create_app(container)
uvicorn.run(api, host=host, port=port, log_level="info")
```

Tests do the same without uvicorn:

```python
container = build_container()
client = TestClient(create_app(container))
```

That is the whole dependency injection story for HTTP. No decorator
magic. No global `get_container()`. If this feels too simple, that is
the lesson.

### 3.5.4 How to run uvicorn in your head

Beginners often treat `uvicorn` as a mysterious binary. Mentally it is
a loop:

1. Python starts. The CLI `serve` command runs.
2. `build_container(config)` loads YAML and wires the orchestrator.
3. `create_app(container)` builds a FastAPI object with three routes.
4. `uvicorn.run(api, host="127.0.0.1", port=8000)` binds a TCP port
   and speaks HTTP to that ASGI app.
5. A request arrives. uvicorn calls FastAPI. FastAPI matches the path
   and method.
6. For `POST /generate`, FastAPI reads the body, validates
   `GenerateRequest`, then calls `generate`.
7. `generate` returns a `GenerateResponse`. FastAPI encodes JSON.
8. uvicorn writes the HTTP response.

ASGI, for this chapter, means “a Python callable that understands
HTTP in a standard way.” FastAPI is an ASGI app. uvicorn is a server
that drives it. You do not implement ASGI yourself here.

`127.0.0.1` means only the local machine can connect. That matches a
documentation agent that may point at private source trees. Binding
`0.0.0.0` would listen on every interface. LightDocBot’s CLI default
is the safer one. Change it only when you know who can reach the
port.

`TestClient` skips steps 4 and 8 in the list above. It calls the ASGI
app in process. That is why `tests/test_api.py` can assert JSON
without opening a browser. Use TestClient for contract tests. Use
real uvicorn when you want to see `/docs` or to connect another
program.

Try this mental substitution: every time you read `lightdocbot serve`,
expand it to “load settings, wire orchestrator, build FastAPI, listen
on 8000.” If you cannot expand it, you are not ready to add a fourth
route.

### 3.5.5 Factory misconceptions

Misconception: “I should use FastAPI Depends to inject the
orchestrator.” You can, and larger apps often do. LightDocBot’s three
routes do not justify a dependency tree. A closure over `box` is the
Depends of a small factory. Learn Depends later when many routes share
many resources with overlapping lifetimes.

Misconception: “The container should be a module global so routes can
live at top level.” Then `serve --config` becomes a race with import
order. Factories exist to make construction a verb you call.

Misconception: “`create_app()` without arguments is lazy and bad.” It
is a convenience for experiments. Production CLI always passes a
container. Tests always pass a container. The default argument is a
door, not the preferred door.

## 3.6 Route design: health, config, generate

LightDocBot’s HTTP surface has three routes on purpose.

`GET /health` answers whether the process is alive and which version
it claims. Load balancers and humans both need that boring endpoint.

`GET /config` returns a redacted summary: LLM mode, base URLs, MDWeb
CLI path, default output directories. It does not return API keys.
Teaching yourself to publish configuration safely is part of agent
design. Operators need visibility; attackers and casual logs do not
need secrets.

`POST /generate` is the real work. It accepts `GenerateRequest`,
validates the source root, maps into `DocJobRequest`, calls
`orchestrator.run`, and maps the `DocJobResult` into
`GenerateResponse`. The handler is synchronous. A long documentation
job blocks the worker. There is no background task queue and no
streaming progress channel in this version. That limitation is honest.
If you need async jobs next, you already have `JobStatus` values
waiting, but you should add persistence and a poll endpoint
deliberately rather than pretending `def generate` is already a queue.

### 3.6.1 Health is a contract for “the process started”

```python
@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)
```

`HealthResponse` is almost trivial:

```python
class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
```

It does not check llama.cpp. It does not check MDWeb. It does not
scan a sample tree. A load balancer that wants to know “should I send
traffic to this process?” should not wait on a model. Deep readiness
checks belong on a different path if you add them later, and they
should be named honestly (`/ready` versus `/health`) so nobody
confuses liveness with dependency health.

The test in `tests/test_api.py` asserts the boring truth:

```python
health = client.get("/health")
assert health.status_code == 200
assert health.json()["status"] == "ok"
```

Try this once the server is in your mental model: `GET /health`
should work even if `config/local.yaml` points at a missing model
binary. If it does not, you accidentally coupled health to wiring
that can fail. `create_app` currently builds the container before
serving, so a broken YAML file fails at startup rather than at
`/health`. That is acceptable: the process never became a server.

### 3.6.2 Config is a redacted window, not a settings dump

```python
class ConfigSummaryResponse(BaseModel):
    llm_mode: LlmMode
    local_base_url: str
    cloud_base_url: str
    mdweb_cli_path: str
    markdown_dir: str
    html_dir: str
```

Compare that to `AppSettings` in your mind. Missing on purpose:

- `api_key` and `api_key_env`
- `extra_body`
- `temperature` and `max_tokens`
- `writer_mode` and `max_context_chars`
- scanning include/exclude lists
- MDWeb footer HTML

An operator debugging “why did it call the cloud?” can see `llm_mode`
and both base URLs. An operator debugging “where will Markdown go if I
omit directories?” can see `markdown_dir`. A log scraper cannot pick
up `OPENAI_API_KEY`. If you add fields later, apply the same test:
would I paste this JSON into a public issue tracker? If no, it does
not belong on `/config`.

The test only asserts mode because that is the portable default:

```python
config = client.get("/config")
assert config.status_code == 200
assert config.json()["llm_mode"] == "local"
```

Your machine’s `local.yaml` may change URLs. The committed default
mode is local. That assertion is architecture, not vanity.

### 3.6.3 Generate is the only verb

REST purists sometimes want `POST /jobs`. LightDocBot uses
`POST /generate` because the product verb is generate, and because
there is no job collection to list. Naming the route after a resource
you do not store would lie. When section 3.10 asks you to design
`/job-summary`, you will feel the missing resource.

The real test posts a body that matches how you should first try the
API: skip HTML, skip LLM, point at a toy tree.

```python
response = client.post(
    "/generate",
    json={
        "source_root": str(python_toy),
        "markdown_dir": str(tmp_path / "md"),
        "skip_html": True,
        "skip_llm": True,
        "project_name": "python_toy",
    },
)
assert response.status_code == 200
body = response.json()
assert body["status"] == "succeeded"
assert body["page_count"] > 0
```

HTTP 200 here means “the handler finished and returned a
`GenerateResponse`.” It does not always mean the documentation is
perfect. In this test, the orchestrator reports `succeeded`. In a
messier tree, you could still see 200 with `"status": "failed"` and a
filled `errors` list. Do not treat status codes and job status as one
flag. Section 3.8 is the full argument.

A teaching curl, once uvicorn is running, looks like this:

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/config
curl -s http://127.0.0.1:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"source_root":"samples/python_toy","skip_html":true,"skip_llm":true}'
```

Those commands are not a substitute for tests. They are how you
confirm the mental uvicorn loop with real bytes.

### 3.6.4 Why synchronous blocking generate matters

The handler is declared as a plain function:

```python
@app.post("/generate", response_model=GenerateResponse)
def generate(body: GenerateRequest) -> GenerateResponse:
    ...
    result = box["container"].orchestrator.run(request)
    ...
```

It is `def`, not `async def`. `orchestrator.run` is also synchronous:
it calls `graph.invoke(initial)` and waits. Scanning, parsing, writing
Markdown, optional LLM calls, validation, and MDWeb all happen before
the HTTP response starts.

Why that matters:

- A second `POST /generate` to the same worker waits. There is no
  internal queue in this version.
- A `GET /health` during a long generate may wait too, depending on
  worker and threadpool behavior. Do not assume health stays snappy
  under load just because the handler is tiny.
- Clients must use a timeout larger than a documentation job. A
  twenty-second HTTP client timeout will look like “the API is down”
  when it is merely writing pages.
- You cannot honestly report `JobStatus.RUNNING` to the caller of
  this request, because the caller is blocked until the status is
  terminal.

FastAPI will run `def` routes in a threadpool so an `async def`
health route could theoretically still execute on the event loop.
That is not a promise you should productize. LightDocBot currently
defines all three routes as `def`. Treat one worker as one busy
person doing one job.

A teaching variant people reach for too early:

```python
# teaching variant — this is not how LightDocBot works
@app.post("/generate")
async def generate(body: GenerateRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(run_job, body)
    return {"status": "running"}
```

That snippet creates the illusion of a job queue without persistence,
without a job id lookup, and without cancellation. `JobStatus` already
has `running` and `cancelled` so you can build that system later. Do
not fake it inside `BackgroundTasks` and then discover you cannot
answer “what happened to job X?” Section 3.10 is the exercise that
makes this pain concrete.

When you add async later, the split will look like:

1. `POST /generate` enqueues, returns `job_id` and `pending`.
2. A worker process runs `orchestrator.run`.
3. `GET /jobs/{id}` returns the stored `GenerateResponse`.

That is a different product. The current code is allowed to be the
simple product.

### 3.6.5 Try this: trace one test through the factory

Open `tests/test_api.py` and read it as a story, not as assertions.

```python
def test_health_and_generate(python_toy: Path, tmp_path: Path, repo_root: Path) -> None:
    container = build_container()
    client = TestClient(create_app(container))
    ...
```

`python_toy` is a fixture pointing at a sample tree. `tmp_path` is
pytest’s temporary directory so the test does not write into
`docs_out/` in the repo. `build_container()` loads real YAML from the
project. That means the test is an integration test, not a pure unit
test of the mapper. It is still cheaper than starting uvicorn.

Then the test hits all three routes in one function: health, config,
generate. That is a smoke test of the HTTP surface, not a complete
matrix. Missing cases you can add later for your own agent:

- 422 on empty body
- 400 on missing directory
- 200 with `skip_llm` false if you mock the LLM
- `/config` never contains `api_key`

Try writing those on paper as extra tests. Implementing them is
optional; designing them trains the same muscle as designing
`/job-summary`.

Misconception: “Three routes is too few for an agent.” Agents fail
when they grow surfaces faster than they grow meaning. A chat UI, a
streaming socket, a prompt playground, and a generate route that all
call different functions is how you get four products. Start with
health, a safe config window, and one verb.

## 3.7 Request lifecycle in detail

A client posts JSON. FastAPI parses it into `GenerateRequest`. If
required fields are missing or types are wrong, the framework returns
422 before your code runs. Your handler then expands `source_root`,
checks `is_dir()`, and returns HTTP 400 when the directory is absent.
Optional output directories are resolved if present. The handler
builds `DocJobRequest` without a per-request config path, because
settings were fixed when the container was built.

`DocumentationOrchestrator.run` normalizes `llm_mode`, constructs a
writer and pipeline nodes for this run, compiles the LangGraph, and
invokes it with an initial state. When the graph finishes, a
`DocJobResult` comes back with counts, paths, a status, a message, and
an errors list. The route copies those fields into
`GenerateResponse`, converting paths to strings.

Two failure styles coexist, and you should understand both before
copying the design. A bad source root is an HTTP error: the request
never became a meaningful job. A job that ran, wrote partial Markdown,
and still collected validation errors is usually still HTTP 200 with
`status` set to `failed` and `errors` filled in. The CLI treats
non-success as a nonzero exit. The API treats the JSON body as the
contract. Neither choice is universal. What matters is that you pick
a rule and document it. Silent HTTP 500s for expected documentation
problems are worse than an explicit failed job object.

### 3.7.1 Lifecycle as a numbered walk

Walk this sequence with a successful `skip_llm` / `skip_html` job in
mind, the same shape as the API test.

1. **Bytes arrive.** The HTTP request method is `POST`, the path is
   `/generate`, the header `Content-Type` is `application/json`, and
   the body is UTF-8 JSON.

2. **Routing.** FastAPI matches the decorator
   `@app.post("/generate", response_model=GenerateResponse)`. A `GET`
   to the same path would 405. A typo `/genrate` would 404.

3. **JSON parse.** Invalid JSON (trailing comma, single quotes) fails
   before Pydantic field checks. The client sees an HTTP error about
   JSON, not about `source_root`.

4. **Pydantic `GenerateRequest`.** Fields coerce. `"skip_html": true`
   becomes Python `True`. Missing optionals become `None` or their
   defaults (`skip_html` defaults to `False`). `llm_mode` if present
   must be an `LlmMode`. Failure here is 422 with `detail` as a list.

5. **Handler starts.** Now you are in `generate` in `api/app.py`.
   Logging at this point would already know the typed body.

6. **Path policy.** `Path(body.source_root).expanduser()` then
   `is_dir()`. Failure here is 400 with a string `detail`.

7. **Domain mapping.** `DocJobRequest(...)` with resolved paths and
   without `config_path`. If this constructor raised, you would have a
   bug in the mapper, because the HTTP model already constrained the
   overlapping fields. Treat mapper failures as 500s you should not
   see in normal use.

8. **Facade call.** `box["container"].orchestrator.run(request)`.
   This is the same call the CLI makes. From here until step 11, HTTP
   does not exist.

9. **Mode normalization.**
   `mode = request.llm_mode or self._settings.llm.mode`, then
   `model_copy`. The graph will see a concrete mode.

10. **Graph invoke.** Initial `PipelineState` holds the request, zero
    write attempts, and empty error lists. Nodes scan, parse, plan,
    write, validate, maybe render HTML, and finalize. Chapter 4
    teaches those nodes. For this chapter, treat the graph as a
    function from request to state-with-result.

11. **Result extraction.** If `graph.invoke` raises, the orchestrator
    catches `Exception`, logs, and returns a `DocJobResult` with
    `FAILED`. If the graph returns without `result`, the orchestrator
    synthesizes a failed result. Otherwise it returns
    `final_state["result"]`.

12. **HTTP mapping.** Paths to strings, fields copied, `GenerateResponse`
    constructed.

13. **Serialization.** FastAPI encodes the response model as JSON.
    `JobStatus.SUCCEEDED` becomes `"succeeded"`. Lists become JSON
    arrays. `None` becomes `null`.

14. **HTTP 200.** The status code is success of transport and
    handler, not a duplicate of `body.status`.

Hold that list until it is boring. Agent HTTP bugs are usually “we
skipped a step” bugs: validating disk before JSON, returning domain
objects directly, or treating step 14 as step 11.

### 3.7.2 The orchestrator’s try/except is part of the lifecycle

Quoted from `documentation_orchestrator.py`:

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

The API does not catch these cases itself. It does not need to. A
failed `DocJobResult` still maps to `GenerateResponse`. The client
receives JSON with `status` and `errors`. The process does not crash.
That is why `/generate` can return 200 for a failed job: the HTTP
handler succeeded at asking the facade, and the facade succeeded at
speaking failure in the domain language.

`logger.exception` still writes a stack trace to server logs. Clients
get `str(exc)`, which is thinner. That split is intentional. Logs are
for operators of the process. JSON is for programs.

### 3.7.3 Lifecycle when the directory is missing

Skip steps 8–12. After step 6 fails:

```python
raise HTTPException(status_code=400, detail=f"source_root not found: {source}")
```

FastAPI turns that exception into:

```json
{
  "detail": "source_root not found: /definitely-not-a-real-light-doc-bot-tree"
}
```

No `job_id`. No `errors` list. No `GenerateResponse`. The client must
handle this shape differently from a job result. That is annoying and
correct. You cannot assign a job id to work you refused to start
without also inventing a store for refused work.

### 3.7.4 Lifecycle when JSON is wrong

Skip steps 5–12. FastAPI returns 422. Your function object was never
called. Breakpoints inside `generate` will not hit. Beginners lose
hours here because they debug the handler for a request that never
entered it. If you need to confirm, log at import time or use
middleware; do not sprinkle prints in a function that 422 skipped.

### 3.7.5 Try this: write the lifecycle as a comment in your notes

Copy the fourteen steps into a notebook and annotate each with “HTTP”,
“Pydantic”, “mapper”, or “domain.” You should find that domain owns
the long middle, HTTP owns the rim, and Pydantic appears twice: once
on the way in (`GenerateRequest`) and once on the way out
(`GenerateResponse`), plus whatever the domain models already did.

Misconception: “The graph should return `GenerateResponse` so I can
skip mapping.” Then application code depends on API schemas. Chapter
2 forbade that import direction. Mapping is the price of a clean
rim.

Misconception: “I should stream tokens from `/generate` because
agents stream.” This generate job streams pages to disk, not tokens to
the browser. Streaming HTTP would mix a writer implementation detail
into the public contract. If you want progress, design a job resource
with status, do not bolt Server-Sent Events onto a blocking mapper.

## 3.8 Error surfacing without lying to clients

LightDocBot avoids a giant exception middleware on purpose. Schema
errors are FastAPI’s. Directory mistakes are `HTTPException`. Almost
everything inside the orchestrator is caught and folded into
`DocJobResult`. Uncaught disasters can still escape, but the ordinary
path prefers a structured failure over a stack trace in the client’s
face.

This habit transfers well to other agents. Tool loops fail often.
Model servers flake. Validators disagree with writers. If every flake
becomes an untyped 500, your API consumers cannot automate recovery.
If every flake becomes a typed result with an errors list, they can
retry, skip HTML, or fall back to deterministic mode.

### 3.8.1 A map of error styles

Keep this map nearby while you design your own agent HTTP:

| What happened                         | Mechanism            | HTTP | Body shape              |
|---------------------------------------|----------------------|------|-------------------------|
| Missing JSON field                    | Pydantic / FastAPI   | 422  | `detail` list           |
| `llm_mode: "loccal"`                  | Pydantic enum        | 422  | `detail` list           |
| Source path not a directory           | `HTTPException`      | 400  | `detail` string         |
| Graph raised unexpectedly             | orchestrator except  | 200  | `GenerateResponse` failed |
| Graph finished without `result`       | orchestrator branch  | 200  | `GenerateResponse` failed |
| Validation errors in the site         | result status/errors | 200  | `GenerateResponse` failed |
| Bug in the mapper itself              | uncaught             | 500  | FastAPI default         |

The last row should stay rare. If you see 500s in normal documentation
failures, you leaked an exception that the orchestrator should have
folded.

### 3.8.2 HTTPException is for “this request is not a job”

```python
raise HTTPException(status_code=400, detail=f"source_root not found: {source}")
```

`HTTPException` is FastAPI’s way to stop the handler with a specific
status code. It is not for “MDWeb returned nonzero.” It is not for
“the model timed out.” Those events happen after a job exists. Use
job errors there.

A teaching variant of the wrong use:

```python
# teaching variant — lying with HTTP status
try:
    result = orchestrator.run(request)
except Exception as exc:
    raise HTTPException(status_code=500, detail=str(exc))
```

Now a client that wanted to automate must parse HTML-ish FastAPI
errors instead of `GenerateResponse.errors`. The CLI and the API would
also disagree unless you duplicate the same except in Typer. LightDocBot
puts the except in the orchestrator so both doors stay aligned.

### 3.8.3 Job errors are for “this job happened”

`DocJobResult.errors` is a list of strings. That is intentionally
simple. There is no error code enum yet. There is no structured
`{stage, path, message}` object yet. Beginners over-structure this
list on day one and then never fill it consistently. LightDocBot
fills strings from validation and from exception text. You can wrap
strings later without breaking clients if you add a parallel field;
changing `errors: list[str]` to a list of objects would be a breaking
JSON change.

`status` is the summary. `message` is an optional human sentence.
`errors` is the expandable list. A client should branch on `status`
and only print `errors` when it is not empty. The CLI does exactly
that with Rich.

### 3.8.4 CLI exit codes versus HTTP 200

From `main.py`, after the same `orchestrator.run`:

```python
if result.status is not JobStatus.SUCCEEDED:
    raise typer.Exit(code=1)
```

The CLI asks, “should a shell script continue?” The API asks, “did I
return a typed object?” Those questions are different, so the answers
are allowed to differ. A CI job using the CLI fails the step. A CI
job using HTTP must read JSON `status`. If you wrap the API in a
script that only checks HTTP 200, you will publish failed docs and
call it success.

This is one of the sharpest beginner traps in agent HTTP. Write it on
a sticky note: **200 means the facade answered; `status` means the
job.**

Try this thought experiment: a tree parses, Markdown writes, MDWeb is
skipped, validation finds a broken link, status is `failed`.

- CLI: table prints, errors print in red, process exits 1.
- API: JSON 200, `"status": "failed"`, `"errors": ["..."]`.

Same `DocJobResult`. Two translators. No disagreement about the
domain, only about the transport idiom.

### 3.8.5 What you should not add yet

Do not add a catch-all middleware that converts every exception into
`{"error": "..."}` until you know you have exceptions that escape.
Do not return stack traces in JSON. Do not map `FAILED` to HTTP 500
after the fact; you will break clients who already handle 200 plus
status. Do not hide 422s behind a custom body unless you are ready to
maintain a second error schema.

Misconception: “APIs should use one error format.” Ideal, expensive.
LightDocBot accepts FastAPI’s 422, a 400 string, and a 200 job
object because those three events are not the same kind of event.
Unifying them too early produces a lowest-common-denominator JSON
that is worse at all three jobs.

## 3.9 How Typer CLI and FastAPI share one facade

Open `main.py` and `api/app.py` together. The CLI builds a container,
constructs a `DocJobRequest` from Typer parameters, and calls the
same `orchestrator.run`. The `serve` command builds a container and
passes it into `create_app`, then runs uvicorn. There is no second
documentation engine for HTTP.

That is the pattern you should copy on day one of your own project.
Invent the facade method first: `run(request) -> result`. Then invent
translators. CLI flags are one translator. JSON is another. A future
message queue consumer can be a third. If you let FastAPI call
parsers directly, you will eventually duplicate that logic in the CLI
and regret it.

### 3.9.1 The facade signature is the product

From `DocumentationOrchestrator`:

```python
def run(self, request: DocJobRequest) -> DocJobResult:
    ...
```

Everything about “generate documentation” that is not transport must
fit through that hole. If you need a new behavior, you usually add a
field to `DocJobRequest` or a setting to `AppSettings`, not a new
method on the HTTP app. Methods explode. Fields compose.

The class docstring says it plainly:

```python
class DocumentationOrchestrator:
    """Single entry point used by the CLI and FastAPI layers."""
```

Believe the docstring. When you add a Slack bot later, it should call
`run` too.

### 3.9.2 Two constructions of the same request

CLI construction from `main.py`:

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
```

API construction from `api/app.py` (again, for comparison):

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

The only structural difference is `config_path=config` on the CLI.
Typer also checks `exists=True, file_okay=False` on the source
argument before your code runs, which is why the CLI can skip the
`HTTPException` equivalent. Different translators, same destination
type.

### 3.9.3 `serve` is a translator that does not generate

```python
@app.command("serve")
def serve_cmd(
    host: str = typer.Option("127.0.0.1", help="Bind host"),
    port: int = typer.Option(8000, help="Bind port"),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="YAML config path"),
) -> None:
    """Start the FastAPI HTTP server."""
    container = build_container(config)
    api = create_app(container)
    console.print(f"Serving LightDocBot on http://{host}:{port}")
    uvicorn.run(api, host=host, port=port, log_level="info")
```

`serve` does not construct `DocJobRequest`. It constructs the
process. HTTP clients construct requests later. Settings are frozen at
this moment. Changing `config/local.yaml` on disk will not affect an
already running server until you restart. That is surprising if you
came from web frameworks that reload on every request, and it is
normal for a job worker.

Try this as an operator drill: start `serve`, call `/config`, change
a YAML value, call `/config` again, observe no change, restart, observe
the change. You have just learned process lifetime.

### 3.9.4 Shared facade misconceptions

Misconception: “The CLI should call HTTP locally so there is only one
entry.” Then every local generate needs a running server, tests need
ports, and failures include connection errors. LightDocBot inverts
that: HTTP calls the same function the CLI already called. In-process
is the shared path. Network is optional.

Misconception: “I will put business if-statements in both Typer and
FastAPI.” Example: skipping LLM when a flag is set by branching in
each entrypoint. The orchestrator already receives `skip_llm`. Put
the branch where `run` lives. Entries only translate.

Misconception: “FastAPI is the real product; the CLI is a demo.” For
a documentation agent, the CLI is how developers work. HTTP is how
automation works. Neither is a demo if they share the facade. If they
diverge, both become demos of different bugs.

### 3.9.5 Try this: add a fictional third door on paper

Design a `lightdocbot.mq` module that reads a JSON message from a
queue. What would it do?

```python
# teaching variant — a third translator, not in the repo
def handle_message(payload: dict, container: AppContainer) -> DocJobResult:
    body = GenerateRequest.model_validate(payload)
    source = Path(body.source_root).expanduser()
    if not source.is_dir():
        return DocJobResult(
            status=JobStatus.FAILED,
            message=f"source_root not found: {source}",
            errors=[f"source_root not found: {source}"],
        )
    request = DocJobRequest(
        source_root=source.resolve(),
        skip_html=body.skip_html,
        skip_llm=body.skip_llm,
        project_name=body.project_name,
        llm_mode=body.llm_mode,
    )
    return container.orchestrator.run(request)
```

Notice you might reuse `GenerateRequest` for JSON that did not come
from FastAPI. That is allowed: the HTTP schema is a JSON schema, not
a FastAPI-only object. Notice also that without HTTP, `HTTPException`
is the wrong tool; the teaching variant returns a failed
`DocJobResult` instead. Transport dictates error style. The facade
still returns one result type.

If that exercise feels natural, you understand section 3.9. If you
wanted to import `create_app` inside the queue worker, read this
section again.

## 3.10 Exercise: design a read-only job-summary endpoint

Design, but do not rush to implement, a `GET` endpoint that summarizes
the last completed job or a job id you have stored. Decide what
belongs in the response: counts, paths, status, errors, maybe whether
LLM enrichment was used. Decide what must not belong: raw prompts,
API keys, entire Markdown bodies. Decide whether the endpoint needs a
store, because the current orchestrator returns a result and forgets
it. The point of the exercise is to feel how quickly “just one more
route” forces persistence and lifecycle questions that Chapter 2’s
architecture already anticipated.

When you can explain why `GenerateRequest` is not `DocJobRequest`,
why `/config` is redacted, and why CLI and API share one orchestrator,
you are ready for Chapter 4. There the typed job becomes a graph of
stages, and LangChain appears only where chat messages are actually
required.

### 3.10.1 Start from what the process currently forgets

After `orchestrator.run` returns, LightDocBot has a `DocJobResult` in
memory for the length of the handler. The CLI prints it and exits.
The API serializes it and drops it. `job_id` is a UUID that identifies
nothing stored. That is honest for v1 and incomplete for a summary
endpoint.

So the first design question is not “what JSON fields?” It is “where
does the truth live after the request ends?” Options, from smallest
to largest:

1. **Process memory.** A dict on the container, `job_id` to result.
   Dies on restart. Unsafe with multiple workers unless you never have
   multiple workers. Enough for a local demo.

2. **A JSON file per job.** Simple, inspectable, easy to leak source
   paths if the directory is public. Need retention policy.

3. **A real database.** Too much for this tutorial project unless you
   already needed it.

If you choose (1), `AppContainer` grows a third attribute. That is a
composition change, not an HTTP-only change. The CLI would not record
jobs unless you also teach `generate_cmd` to save. Suddenly the
“HTTP-only” feature wants a domain store. That is the architectural
punchline of the exercise.

### 3.10.2 Sketch a response schema that is not a dump

A teaching variant, not repository code:

```python
# teaching variant — design only
from pydantic import BaseModel, Field
from lightdocbot.core.enums import JobStatus, LlmMode


class JobSummaryResponse(BaseModel):
    job_id: str
    status: JobStatus
    project_name: str | None = None
    languages: list[str] = Field(default_factory=list)
    module_count: int = 0
    type_count: int = 0
    page_count: int = 0
    markdown_dir: str | None = None
    html_dir: str | None = None
    llm_mode: LlmMode | None = None
    used_llm: bool | None = None
    error_count: int = 0
    errors_preview: list[str] = Field(default_factory=list)
```

Compare this to `GenerateResponse`. Differences you should have a
reason for:

- `used_llm` is not on `GenerateResponse` today. Pipeline state has
  `used_llm`. Exposing it requires the result object to carry it, not
  just the graph state. That is a domain change.
- `error_count` plus `errors_preview` avoids returning a thousand
  validation strings to a dashboard widget. Full errors might stay on
  `GET /jobs/{id}` while the summary stays small.
- No `source_root`, same privacy instinct as the current generate
  response.
- No Markdown bodies. A summary that returns `index.md` contents will
  become an accidental file server.

Forbidden fields, say them out loud:

- prompts from `application/agents/prompts.py`
- `api_key`
- `extra_body`
- raw parser dumps of every symbol
- the entire `ApiModel`

If a UI needs a page, the UI should read the Markdown directory on
the worker with operator access, or you should add a dedicated
authenticated artifact endpoint later. Do not smuggle files through
the summary.

### 3.10.3 Choose an URL that admits you have no collection

Candidates:

```text
GET /job-summary
GET /jobs/latest
GET /jobs/{job_id}
```

`GET /job-summary` matches the exercise title and implies a singleton:
the last job this process remembers. That fits in-memory storage and
lies if two generates overlap (they cannot, if generate is blocking
on one worker — another reason the sync design leaks into API shape).

`GET /jobs/{job_id}` is the grown-up resource. It requires a store
keyed by id and a 404 when the id is unknown. 404 is an HTTPException
again: “this request is not a job we know,” which rhymes with 400 on
missing directories.

`GET /jobs/latest` is a convenience alias that still needs a total
order. Timestamps are not on `DocJobResult` today. You would add
`started_at` / `finished_at` on the domain result before you can
define “latest” without a side table.

Pick one and write down the 404/empty behavior. An empty store should
not 500. A 404 with `detail: "no jobs recorded"` is clearer than a
fake succeeded summary.

### 3.10.4 Error style for the new route

Apply section 3.8. Looking up a missing id is HTTP 404, not a
`JobSummaryResponse` with `status=failed`. Failed means a job ran.
Unknown means you have no job. Do not reuse `FAILED` for absence.

If you add `GET /jobs/{job_id}` and the job is still running, then
you have finally used `JobStatus.RUNNING`. That only happens if
generate is no longer blocking the same request. The summary endpoint
therefore pressures you to split enqueue from execute. Notice how a
read-only GET forced a write-path redesign. That is not scope creep.
That is lifecycle becoming visible.

### 3.10.5 A handler sketch that stays a mapper

```python
# teaching variant — design only
@app.get("/job-summary", response_model=JobSummaryResponse)
def job_summary() -> JobSummaryResponse:
    store = box["container"].jobs  # does not exist yet
    latest = store.latest()
    if latest is None:
        raise HTTPException(status_code=404, detail="no jobs recorded")
    return JobSummaryResponse(
        job_id=latest.job_id,
        status=latest.status,
        project_name=latest.project_name,
        languages=latest.languages,
        module_count=latest.module_count,
        type_count=latest.type_count,
        page_count=latest.page_count,
        markdown_dir=str(latest.markdown_dir) if latest.markdown_dir else None,
        html_dir=str(latest.html_dir) if latest.html_dir else None,
        llm_mode=latest.llm_mode,
        error_count=len(latest.errors),
        errors_preview=latest.errors[:5],
    )
```

The handler still does not scan trees. It still does not call LangGraph.
It maps a stored domain object to an HTTP schema. If your sketch
imports `ProjectScanner`, you accidentally designed a second generate.

Saving would happen after `run` in both doors, or inside `run` itself.
Inside `run` keeps CLI and API aligned — same lesson as error folding.
A store write is then part of the facade, not part of FastAPI. That
is the design I hope you circle on the page even if you never code it.

### 3.10.6 Try this: a one-page design review

Answer these questions in writing before you open `app.py` for real:

1. What URL, method, and status codes?
2. Which Pydantic response model, field by field?
3. What is stored, where, and for how long?
4. Who writes the store: orchestrator, CLI, API, or all of them?
5. What is redacted compared to `DocJobResult`?
6. How does this interact with blocking `def generate`?
7. What test would `tests/test_api.py` gain?
8. What must Chapter 4’s graph never import from `api.schemas`?

If question 8 is hard, you are not done. The summary endpoint is still
a rim translator. The graph speaks `DocJobResult` only.

Misconception: “I can reconstruct a summary by reading `docs_out/`.”
Output directories can be reused, overwritten, or pointed at `/tmp`.
Without a job id and a stored result, you are guessing. Files on disk
are artifacts, not the job record.

Misconception: “OpenAPI will design this for me.” OpenAPI will
describe whatever model you type. It will not tell you that you forgot
a store. Schemas are not architecture.

### 3.10.7 What success looks like for the exercise

You succeed at this exercise when you can say, without implementing,
something like:

> I would add a `JobRecord` store on the container, persist
> `DocJobResult` inside `DocumentationOrchestrator.run`, expose
> `GET /jobs/{job_id}` with `JobSummaryResponse`, return 404 when
> missing, never include prompts or keys, and keep `/generate`
> synchronous until I have that store. `/job-summary` would be an
> alias for the most recent id in a single-worker process.

If your answer is “just return the last GenerateResponse from a global
variable in `app.py`,” you have rebuilt the module-global trap from
section 3.5. If your answer is “run the pipeline again to summarize,”
you have designed a destructive GET. Keep going until the summary is
read-only in both HTTP semantics and implementation.

## Closing: the rim is thin on purpose

LightDocBot’s FastAPI layer is short because the domain is long. You
should now be able to open `api/app.py` and see only a factory, three
routes, and two mappings. You should be able to open `api/schemas.py`
and see JSON’s view of a job, not Python’s view of a job. You should
be able to open `core/models/job.py` and `core/models/config.py` and
see meaning that the CLI already uses without a web server.

Pydantic is the language of those views. Validation is the refusal
to pretend a dict is a job. OpenAPI is the brochure FastAPI prints
from the HTTP view. uvicorn is the loop that listens. JSON is the
text on the wire. Synchronous generate is a product limit you should
name rather than hide. The `/job-summary` exercise is how you test
whether you understood the limit.

When those sentences feel obvious, start Chapter 4. The
`DocJobRequest` you mapped so carefully becomes the seed of
`PipelineState`, and the HTTP chapter can stay out of the graph —
which was the entire point of putting FastAPI at the rim.
