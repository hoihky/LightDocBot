---
title: Typer CLI as an Agent Entry Point
order: 6
---

# Chapter 5b — Typer CLI as an Agent Entry Point

A documentation agent that only exists as a Python import is unfinished.
Operators need a command they can type, script into CI, and teach a
teammate in thirty seconds. LightDocBot uses Typer for that surface, but
the library is not the design lesson. The lesson is that the CLI must
remain a thin translator into `DocJobRequest` and must never become a
second documentation engine with its own parsing shortcuts and prompt
experiments.

If you are building from scratch, treat this chapter as the moment you
finally expose the facade you invented in Chapter 2. Until
`DocumentationOrchestrator.run` works from a unit test, CLI sugar only
hides incomplete architecture. The file you will live in for the next
several sections is `src/lightdocbot/main.py`. It is short on purpose.
Your job as a reader is not to memorize Typer's option types. Your job is
to see how a beginner-friendly command line can still respect ports,
settings, and a single job contract.

This chapter assumes you have never shipped a CLI for an agent before.
That is a good place to start. Many people meet Typer after they have
already stuffed business logic into a `if __name__ == "__main__"` block,
and they treat the framework as a prettier `argparse`. LightDocBot
treats Typer as a translator. The verbs on the command line are
operator verbs. The nouns inside the process are domain objects. Mixing
those two vocabularies is how CLIs become unmaintainable.

## 5b.1 First principles: a command is a translation, not a program

Imagine you sit down at a terminal and type a sentence to a robot:

```text
lightdocbot generate samples/python_toy --skip-llm --name python_toy
```

A beginner often thinks the sentence *is* the program. They picture
`generate` walking the tree, parsing Python, writing Markdown, and
printing a table. That picture is emotionally true — it is what you
observe — and architecturally false. The sentence is an *intent*.
Something must turn that intent into a typed request, hand the request
to a facade that already knows how to run a documentation job, and then
turn the result back into something a human or a shell can use.

That three-step shape is the whole CLI:

1. Parse operator intent into values Typer already validated.
2. Construct a `DocJobRequest` and an `AppContainer`.
3. Project a `DocJobResult` into Rich output and an exit code.

If you keep those three steps and refuse to add a fourth ("also parse
the source tree here because it is convenient"), you will have a CLI
you can still explain a year later. If you add the fourth step, you
will have two products that drift.

Here is a teaching sketch of the same idea without LightDocBot's real
types. It is invented, but it is the shape you should feel in your
hands before we open `main.py`.

```python
# teaching_cli_shape.py — invented sketch, not shipped in LightDocBot
from dataclasses import dataclass
from pathlib import Path


@dataclass
class JobRequest:
    source_root: Path
    skip_llm: bool


@dataclass
class JobResult:
    ok: bool
    message: str


def run_job(request: JobRequest) -> JobResult:
    """Pretend this is DocumentationOrchestrator.run."""
    if not request.source_root.is_dir():
        return JobResult(ok=False, message="missing source")
    return JobResult(ok=True, message=f"documented {request.source_root}")


def generate(source: Path, skip_llm: bool) -> None:
    """CLI adapter: translate flags, call facade, print, exit."""
    request = JobRequest(source_root=source.resolve(), skip_llm=skip_llm)
    result = run_job(request)
    print(result.message)
    raise SystemExit(0 if result.ok else 1)
```

Notice what `generate` does not do. It does not import a parser. It
does not format Markdown. It does not decide which model to load. It
only translates. LightDocBot's real `generate_cmd` is that function
with Typer decorations, Rich output, and a few more fields.

### Misconception: "The CLI is the application"

This misconception is so common it deserves a name. A new agent author
opens a blank repo and writes `cli.py` first because a command feels
like progress. Then the command grows a scanner. Then it grows a
prompt. Then a teammate wants an HTTP API and copies half of `cli.py`
into FastAPI. Now two entry points disagree about exclude directories.

LightDocBot inverts that order. Chapter 2 invented the facade.
Chapter 3 invented HTTP as one translator. This chapter invents the
terminal as another translator. Both translators call
`container.orchestrator.run(request)`. Neither translator owns parsers.

If you catch yourself thinking "I will just parse Python in `main.py`
for a demo," stop. A demo that teaches the wrong seam is worse than no
demo. Write a unit test that constructs `DocJobRequest` by hand and
calls `run`. Then wrap that working call in Typer.

## 5b.2 Why Typer, and what Typer is not

Typer is LightDocBot’s rim translator for the shell. You write an
ordinary Python function with type hints; Typer reads those hints,
builds help text, converts argv strings into `Path`, `bool`, and enum
values, then calls your function. It sits on top of Click. You do not
need to know Click to read LightDocBot, but you should know Typer is not
a workflow engine, not a dependency injection container, and not a
substitute for Pydantic domain models.

A beginner sometimes asks whether they should put *all* validation in
Typer because Typer already validates `exists=True` on a path. The
answer is no. Typer validates *operator input at the rim*. Pydantic
validates *domain meaning inside the process*. FastAPI validates *JSON
at a different rim*. Those three checks overlap on purpose. They are
not competing for a single "validation" trophy.

```python
# rim_versus_domain.py — invented contrast
import typer
from pathlib import Path

app = typer.Typer()


@app.command()
def generate(
    source: Path = typer.Argument(..., exists=True, file_okay=False),
) -> None:
    # Rim: Typer already refused a missing path and a plain file.
    # Domain: the orchestrator still decides what "a documentation job" means.
    print(f"would document {source}")
```

If you later call the orchestrator from a unit test, Typer is not in
the picture. The domain still needs a `Path` that is a directory. The
FastAPI handler in `api/app.py` repeats a directory check because JSON
clients never passed through Typer. Duplicating *rim* checks is
healthy. Duplicating *pipeline* logic is not.

### Try this: feel Typer before you trust it

Create a throwaway file anywhere outside the package, or just read this
snippet and predict the help text. You do not need to install extra
tools. After you install LightDocBot in editable mode, you already
have Typer.

```python
# try_typer_help.py — invented teaching snippet
import typer

app = typer.Typer(help="Tiny demo so you can see help text.")


@app.command()
def ping(name: str = typer.Option("world", "--name", help="Who to greet")) -> None:
    """Print a greeting. Docstrings become command help."""
    print(f"pong {name}")


if __name__ == "__main__":
    app()
```

Run it with `python try_typer_help.py --help` and then
`python try_typer_help.py ping --help`. Notice that the function
docstring became the command description and `--name` appeared with
your help string. LightDocBot's `generate` command is the same trick
at a larger scale. Once you have seen help generated from annotations,
you will stop treating `main.py` as mysterious.

## 5b.3 Walking `main.py` from the first import

Open `src/lightdocbot/main.py`. The module docstring is one sentence:
"Typer CLI entry point for LightDocBot." That sentence is a design
constraint. If you ever feel the urge to add a second paragraph of
module docstring that explains parsers, you are in the wrong file.

The imports split into three groups, and the groups matter.

```python
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from lightdocbot import __version__
from lightdocbot.api.app import create_app
from lightdocbot.composition.container import build_container
from lightdocbot.core.enums import JobStatus, LlmMode
from lightdocbot.core.models.job import DocJobRequest
```

The first group is the language. `logging` is here because the global
`--verbose` flag needs a home. `Path` is here because every serious
CLI argument about files should be a path object, not a raw string you
hope is a path.

The second group is presentation and process hosting. Typer parses.
Rich prints. Uvicorn serves. None of those libraries know what an
`ApiModel` is.

The third group is LightDocBot's own rim. `__version__` is a string in
`lightdocbot/__init__.py`, currently `0.1.0`. `create_app` is the
FastAPI factory from Chapter 3. `build_container` is the composition
root from Chapter 2. `DocJobRequest` is the domain input. `JobStatus`
and `LlmMode` are enums so the CLI cannot invent a fourth mode by
typo.

What is missing from the import list is the real lesson. There is no
`ProjectScanner`. There is no `MarkdownSiteBuilder`. There is no
`ChatOpenAI`. There is no LangGraph. Those absences are the architecture
working. When the pipeline later gains a metrics node or a new
validator rule, this file usually needs no change.

### Misconception: "A short file is an incomplete file"

Beginners pad CLIs because short files feel unfinished. They add
banner art, they add extra subcommands that duplicate settings, they
add a `--debug-dump-ast` flag that pretty-prints parser internals.
Resist that. A 128-line entry point that maps flags to a request is
more professional than a 800-line entry point that reimplements the
product.

LightDocBot's `main.py` is roughly 128 lines including blanks. If your
fork's CLI is three times that size, ask which of the extra lines are
translation and which are a second engine.

## 5b.4 Constructing the Typer application object

The next lines create the application and a Rich console.

```python
app = typer.Typer(
    name="lightdocbot",
    help="Generate API reference docs (Markdown + HTML via MDWeb) from source trees.",
    add_completion=False,
)
console = Console()
```

`name` is what help text calls the program. It should match the
console script in `pyproject.toml`, which we will read later. `help` is
the one-line pitch an operator sees first. `add_completion=False`
keeps the command surface small for a teaching project. Shell
completion is useful in large CLIs; it is noise while you are still
learning how commands map to jobs.

The `Console` is a Rich object. LightDocBot prints through `console`
instead of `print` so tables, colors, and markup work in terminals
that support them and degrade reasonably where they do not. A machine
that must parse output should not scrape this console. We will return
to that contract when we discuss exit codes and a possible `--json`
flag.

Keep one console for the process. Creating a new `Console()` inside
every command works, but a module-level console makes tests easier to
patch and keeps markup style consistent.

```python
# one_console.py — invented habit
from rich.console import Console

console = Console()


def banner(version: str) -> None:
    console.print(f"[bold]LightDocBot[/bold] v{version}")
```

## 5b.5 Global callbacks, logging, and the `--verbose` flag

Before any subcommand runs, Typer can call a callback. LightDocBot
uses that hook to configure logging from a single flag.

```python
def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


@app.callback()
def main_callback(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
) -> None:
    _configure_logging(verbose)
```

This is easy to skip because it looks like plumbing. It is one of the
most operator-friendly lines in the repository. The compact writer
logs when it updates a page. The MDWeb adapter logs the command it
invokes. The OpenAI-compatible provider logs the mode, model, base
URL, and `max_tokens` when it creates a chat model. None of those
messages appear at INFO with enough detail for a tough debug session.
`--verbose` raises the root logger to DEBUG and suddenly the process
narrates itself.

The format string includes time, level, logger name, and message. The
logger name is how you see *which subsystem* spoke:
`lightdocbot.infrastructure.llm.openai_compatible` versus
`lightdocbot.infrastructure.mdweb.cli_adapter`. That is much more
useful than a pile of `print("here")` statements in `main.py`.

### Misconception: "I will add print statements to the CLI instead"

When a job fails, a beginner prints extra fields in `generate_cmd`.
That habit does not scale. The failure is often inside a writer or a
subprocess, not in the adapter. Configure logging once, use loggers in
adapters, and keep the CLI output table stable so humans can scan it.

### Try this: run the same job twice

From the repository root, after installing the package:

```text
lightdocbot generate samples/python_toy --skip-llm --skip-html --name python_toy
lightdocbot --verbose generate samples/python_toy --skip-llm --skip-html --name python_toy
```

Compare the two transcripts. The first should be mostly the banner, a
source line, an LLM mode line, and a result table. The second should
add timestamped DEBUG and INFO lines from named loggers. If `--verbose`
changes the *table*, you have mixed logging with presentation. It
should change the *log stream* only.

Notice the placement of `--verbose`. It is a global option on the
callback, so it comes before the subcommand in the usual Typer style:
`lightdocbot --verbose generate ...`. If you put it after `generate`
and the command does not define its own `--verbose`, Typer will
complain. That is not a LightDocBot quirk. It is how grouped commands
work. Teach yourself the difference now so you do not invent a second
verbose flag on `generate` later.

## 5b.6 The `version` command as a trust check

```python
@app.command("version")
def version_cmd() -> None:
    """Print the package version."""
    console.print(__version__)
```

This looks too small to teach. It is the command you run when two
virtual environments are lying to you. You think you installed your
fork. You actually ran a different `lightdocbot` on `PATH`. Printing
`0.1.0` from `lightdocbot.__version__` is the cheapest way to see
which package Python imported.

The function is named `version_cmd` because `version` is a nice
command name and a slightly awkward Python identifier next to the
dunder. Typer's `@app.command("version")` sets the operator-facing
name independently of the function name. That split is worth copying:
use a legal, clear Python name; use a short verb for the shell.

```text
lightdocbot version
```

If that command ever starts printing git hashes, build dates, and
dependency trees, you have turned a trust check into a novel. Keep it
one line. A future `--json` on `generate` can carry structured
metadata. `version` should stay boring.

## 5b.7 `generate`: the operator verb

`generate` is the command that matters. Its signature is the CLI
contract. Read it slowly.

```python
@app.command("generate")
def generate_cmd(
    source: Path = typer.Argument(..., exists=True, file_okay=False, help="Source project root"),
    markdown_dir: Optional[Path] = typer.Option(
        None, "--markdown-dir", "-m", help="Output directory for Markdown"
    ),
    html_dir: Optional[Path] = typer.Option(
        None, "--html-dir", "-o", help="Output directory for HTML"
    ),
    project_name: Optional[str] = typer.Option(None, "--name", help="Project display name"),
    site_title: Optional[str] = typer.Option(None, "--title", help="MDWeb site title"),
    llm_mode: Optional[LlmMode] = typer.Option(
        None, "--llm-mode", help="Override LLM mode: local or cloud"
    ),
    skip_html: bool = typer.Option(False, "--skip-html", help="Only write Markdown"),
    skip_llm: bool = typer.Option(
        False, "--skip-llm", help="Deterministic docs only (no LLM narrative)"
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", "-c", help="Path to YAML config (default: config/default.yaml)"
    ),
) -> None:
```

Typer distinguishes arguments from options. Arguments are positional.
Options have `--flags`. LightDocBot makes the source tree positional
because you cannot generate documentation without saying *of what*.
Everything else is optional reshaping.

`exists=True` and `file_okay=False` mean Typer will refuse a missing
path and refuse a file. You cannot point `generate` at
`src/lightdocbot/main.py` and hope the scanner treats a single file as
a project. You point it at a directory. That is a product decision
encoded at the rim.

`Optional[Path]` options default to `None`. `None` does not mean "no
output." It means "the orchestrator and settings will choose." That
distinction is easy to miss. A beginner sets `--markdown-dir` in YAML
and also wonders why the CLI flag is optional. The flag is an
*override*. Absence of a flag is not absence of a directory.

Boolean options become `--skip-html` and `--skip-llm`. Typer treats a
`bool` defaulting to `False` as a flag you can pass to turn it on.
You do not write `--skip-llm true` in ordinary use. You write
`--skip-llm`.

`LlmMode` is a `str` enum with values `local` and `cloud`. Typer will
accept those strings and reject `loccal`. That is the same enum the
HTTP schema uses. Sharing enums across rims prevents the CLI from
growing a private vocabulary.

### Annotated call: what happens after Enter

Once Typer has converted the shell strings, `generate_cmd` runs this
body:

```python
    """Scan a source tree and generate API reference documentation."""
    container = build_container(config)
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
    console.print(f"[bold]LightDocBot[/bold] v{__version__}")
    console.print(f"Source: {request.source_root}")
    console.print(f"LLM mode: {llm_mode or container.settings.llm.mode.value}")

    result = container.orchestrator.run(request)
```

Four responsibilities, still no parser.

`build_container(config)` loads YAML layers, constructs scanners,
parsers, emitters, validators, MDWeb adapters, and an LLM factory, and
wraps them in `DocumentationOrchestrator`. Chapter 5d explains the
merge order. For this chapter, treat the container as "the wired
application."

`source.resolve()` turns a relative directory into an absolute one.
That is important because the process may change working directory
later, and because logs should show a path you can copy. Optional
output directories are resolved only when provided. Leaving them as
`None` lets settings supply `docs_out/markdown` and `docs_out/html`.

The pre-run prints are a courtesy. They tell you which package version
is running, which tree you pointed at, and which LLM mode will apply.
The mode line is careful: if you omitted `--llm-mode`, it prints the
settings default rather than the Python value `None`. Operators should
never have to guess whether "blank" meant local or cloud.

Then comes the only call that does product work:
`container.orchestrator.run(request)`. The CLI thread blocks until the
pipeline finishes. There is no spinner beyond whatever logging you
enabled. There is no background job id to poll. That honesty matches
the FastAPI route, which is also synchronous.

## 5b.8 `DocJobRequest` as the CLI's destination

The request model lives in `src/lightdocbot/core/models/job.py`. The
CLI does not define its own request class. That is the point.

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

Every Typer parameter on `generate` maps onto this model. If you want
a new operator flag, the design question is not "can Typer accept it?"
The question is "does this belong on `DocJobRequest`?" If the value is
a per-job intent — skip HTML, override mode, choose an output folder —
it may belong. If the value is a deployment fact — MDWeb theme path,
scanner exclude list, `max_tokens` — it belongs in YAML.

One subtlety deserves an explicit paragraph. `--config` is passed into
`build_container` *and* stored on `DocJobRequest.config_path`.
Effective settings come from container construction. The field on the
request records operator intent for auditing, but the pipeline does
not reload YAML mid-job. The FastAPI generate route does not set
`config_path` at all. That asymmetry is real. Do not pretend every
request carries a private settings universe.

```python
# from api/app.py — the HTTP translator omits config_path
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

Why the difference? HTTP servers load settings at process start. A
per-request YAML path would imply that two concurrent jobs could see
two configuration universes inside one process. LightDocBot does not
promise that. The CLI *can* pass `--config` because a CLI process
usually runs one job. Even then, the YAML is loaded once in
`build_container`, not again inside each pipeline node.

### Try this: construct a request without Typer

In a Python shell with the package installed:

```python
from pathlib import Path
from lightdocbot.core.models.job import DocJobRequest

req = DocJobRequest(
    source_root=Path("samples/python_toy").resolve(),
    skip_llm=True,
    skip_html=True,
    project_name="python_toy",
)
print(req.model_dump())
```

You just built the same object `generate_cmd` builds. If this feels
like cheating, good. It means the CLI is not magical. Tests in
`tests/test_orchestrator.py` and `tests/test_api.py` rely on that
sameness.

## 5b.9 Flags that reshape a job without becoming a second config language

CLI flags are not decoration. Each one exists because an operator
needed to change a *job* without editing a file. The set is small on
purpose.

`--skip-llm` is how you prove the deterministic baseline on a laptop
with no model server, and how you bisect "pipeline bug versus model
bug." If Markdown is wrong with `--skip-llm`, the parser, planner, or
emitter is wrong. If Markdown is only wrong without it, look at the
writer, the model host, or `disable_thinking`.

`--skip-html` is how you iterate on Markdown without waiting on MDWeb.
It is also how CI can assert on `.md` files when the HTML generator is
not installed on that runner.

`--llm-mode` lets one invocation override the configured default
without editing YAML. You can keep `mode: local` in settings and still
run a single cloud experiment.

`--markdown-dir` and `--html-dir` let CI write into ephemeral
workspaces. `--name` and `--title` keep generated sites from being
called "project" forever.

`--config` points at a YAML file that participates in the merge order
described in Chapter 5d.

Equally important is what stays *out* of the CLI. Scanning extensions,
writer mode, token limits, MDWeb theme paths, and `disable_thinking`
live in YAML because they describe a machine or a deployment more
often than a single invocation. If you put every setting on the CLI,
the help text becomes an unmaintained second configuration language,
and operators stop knowing whether the process honored a flag or a
file.

```python
# too_many_flags.py — invented anti-pattern, do not add this to main.py
@app.command()
def generate_overgrown(
    source: Path,
    max_tokens: int = 512,
    temperature: float = 0.2,
    writer_mode: str = "compact",
    exclude_dir: list[str] = [],
    theme_path: Path | None = None,
    disable_thinking: bool = False,
    include_ext: list[str] = [],
) -> None:
    """This help text is already a config file, and a bad one."""
    raise NotImplementedError("do not ship this")
```

The overgrown command feels powerful. It is how you get `--exclude-dir`
passed in CI while `config/default.yaml` still lists different
excludes, and nobody can say which list won without reading code.
LightDocBot's answer is: YAML owns deployment shape; flags own job
shape.

### Misconception: "If it is in YAML, I should also expose it as a flag"

Mirroring every YAML key onto Typer options doubles your surface and
creates precedence puzzles. LightDocBot already has precedence puzzles
enough: default.yaml, optional `--config`, local.yaml, environment
variables. Adding a fifth "flag beats YAML" layer for every key would
make Chapter 5d unreadable. Pick a small flag set. Document it. Stop.

A practical test: if you cannot explain in one sentence when a person
would pass the flag *instead of* editing YAML, the flag should not
exist.

## 5b.10 LLM mode resolution at the rim and in the orchestrator

The CLI prints a mode before the job runs:

```python
    console.print(f"LLM mode: {llm_mode or container.settings.llm.mode.value}")
```

The orchestrator also resolves mode:

```python
# from documentation_orchestrator.py
        mode = request.llm_mode or self._settings.llm.mode
        request = request.model_copy(update={"llm_mode": mode})
```

Those two lines must stay aligned. The print is a preview. The
orchestrator is the truth. If you ever print `request.llm_mode`
without the `or settings` fallback, you will show `None` to operators
while the job quietly uses `local`. LightDocBot avoids that lie.

`--llm-mode` is optional because most days you want the configured
default. The override exists for experiments and for CI matrices:

```text
lightdocbot generate samples/python_toy --skip-html --llm-mode local
lightdocbot generate samples/python_toy --skip-html --llm-mode cloud
```

Invalid values should fail at the rim. Typer plus a `str` enum does
that. You do not need a hand-written allow-list in `generate_cmd`.

```text
# invented session: Typer rejects unknown enum values
$ lightdocbot generate samples/python_toy --llm-mode potato
# Typer error: invalid value for '--llm-mode'
```

## 5b.11 Rich output for humans, structured results for machines

After `run` returns, LightDocBot builds a Rich table.

```python
    table = Table(title="Job Result")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("job_id", result.job_id)
    table.add_row("status", result.status.value)
    table.add_row("project", result.project_name or "")
    table.add_row("languages", ", ".join(result.languages))
    table.add_row("modules", str(result.module_count))
    table.add_row("types", str(result.type_count))
    table.add_row("pages", str(result.page_count))
    table.add_row("markdown", str(result.markdown_dir or ""))
    table.add_row("html", str(result.html_dir or ""))
    table.add_row("message", result.message or "")
    console.print(table)

    if result.errors:
        console.print("[red]Errors:[/red]")
        for error in result.errors:
            console.print(f"  - {error}")
```

The table is a projection of `DocJobResult`. Compare the fields with
the model:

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

The CLI currently omits `source_root` and `llm_mode` from the table
because it already printed source and mode before the job. That is a
presentation choice, not a data loss. The result object still has
those fields. The FastAPI `GenerateResponse` includes `llm_mode`.
Humans scanning a terminal do not need every field twice. Machines
calling HTTP do.

Errors appear as a separate red list rather than a cramped table cell.
Validation failures such as "Broken link in python/index.md: ./nope.md"
are long strings. They deserve their own lines.

A human can scan that table without decoding JSON. A machine should
not scrape it. Machines should call the FastAPI JSON API or, if you
extend the CLI, a future `--json` flag that dumps `DocJobResult`
directly. Scraping Rich tables in CI is how a column rename breaks
your pipeline on a Friday.

### Try this: design `--json` without implementing a second engine

On paper, add a `--json` flag to `generate`. Decide:

1. Does `--json` suppress the table, or print JSON after it?
2. Do you dump `result.model_dump(mode="json")`, or a hand-built dict?
3. Do errors still print in red when JSON mode is on?
4. Does `--verbose` logging still go to stderr so JSON on stdout stays
   parseable?

A reasonable teaching answer: `--json` writes one JSON object to
stdout, logging stays on stderr, the Rich table is skipped, and the
exit code still follows `JobStatus`. You did not need to touch the
orchestrator to design that. That is how you know the adapter is thin.

Here is an invented sketch of the body you might add later. It is not
in the repository today.

```python
# invented future fragment — not in main.py yet
import json

if as_json:
    payload = result.model_dump(mode="json")
    console.print_json(json.dumps(payload))
else:
    console.print(table)
```

Using `model_dump(mode="json")` keeps Path objects from exploding into
non-JSON types. That is Pydantic helping the CLI, not the CLI
redefining the result.

## 5b.12 Exit codes complete the contract

```python
    if result.status is not JobStatus.SUCCEEDED:
        raise typer.Exit(code=1)
```

When status is not `SUCCEEDED`, Typer exits with code 1 even if
Markdown files exist on disk. That matches the stricter question
operators actually ask: "did the documentation job succeed?" rather
than "did any file appear?" LightDocBot treats remaining validation
errors as failure, which pushes quality into the default path instead
of into an optional lint step people forget to run.

`typer.Exit` is the supported way to return a process code without a
traceback. A raw `raise SystemExit(1)` also works, but `typer.Exit`
stays inside the framework's idea of a controlled stop.

Success is implicit: the function returns, Typer exits 0. You do not
need `raise typer.Exit(code=0)`.

```text
# invented shell session
$ lightdocbot generate samples/python_toy --skip-llm --skip-html --name python_toy
$ echo $?
0

# a job with validation errors would print the table, list errors, then:
$ echo $?
1
```

When you design your own agent CLI, decide partial-success semantics
early and keep CLI exit codes aligned with API status fields.
Divergent definitions of success are how CI goes green while the
published site is quietly broken.

The HTTP API in Chapter 3 made a related but not identical choice: a
job that ran and failed validation still returns HTTP 200 with
`status: failed` in the JSON body. The CLI turns that failed status
into a nonzero exit. Both can be right. HTTP 200 means "the server
processed your request and here is the job object." Shell code 1 means
"do not deploy these docs." If you ever make the API return HTTP 500
for validation errors, you will confuse clients that want to read the
errors list. If you ever make the CLI exit 0 whenever files exist, you
will confuse CI.

### Misconception: "Exit 0 if we wrote any Markdown"

Partial output is not success. A missing type page is a failed site.
LightDocBot's validator produces strings the finalize node folds into
`DocJobResult.errors`. Non-empty errors force `FAILED`. The CLI honors
that. Do not special-case "well, index.md exists" in `main.py`.

## 5b.13 `serve`: the same container, a different rim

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

`serve` builds the same kind of container, passes it into `create_app`,
and starts uvicorn. The HTTP API therefore inherits whatever
configuration the CLI process loaded at startup. There is no secret
second wiring path for servers, and there is no per-request YAML
reload. That limitation is easier to teach than a false promise of
total request-local configuration.

Default host `127.0.0.1` is a local-first choice. The process listens
on loopback, not on every interface. If you need a container to accept
traffic, you pass `--host 0.0.0.0` deliberately. Accidental public
binds are how development tools become attack surface.

`create_app(container)` is the factory from Chapter 3. If you omitted
the container, `create_app` would call `build_container()` itself.
Passing the container in keeps `--config` meaningful: the CLI already
loaded settings the way `generate` does.

```python
# from api/app.py
def create_app(container: AppContainer | None = None) -> FastAPI:
    app = FastAPI(
        title="LightDocBot",
        description="Generate API reference Markdown and HTML from source trees",
        version=__version__,
    )
    box = {"container": container or build_container()}
```

The `box` dictionary is a tiny mutable closure so routes can read the
container. Tests inject a container. `serve` injects a container. Import
order does not create a hidden global orchestrator.

### Try this: health-check a served process

In one terminal:

```text
lightdocbot serve --port 8000
```

In another:

```text
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/config
```

You should see JSON with `"status": "ok"` and a redacted config
summary that includes LLM mode and base URLs but not API keys. You
just used the CLI to start the other translator. The documentation
engine is still the orchestrator.

## 5b.14 Console scripts: how `lightdocbot` becomes a command

Typer defines `app`, but the shell does not know that until packaging
says so. `pyproject.toml` contains:

```toml
[project.scripts]
lightdocbot = "lightdocbot.main:app"
```

When you install the package, setuptools creates a command named
`lightdocbot` that loads `lightdocbot.main` and invokes `app`. Typer
applications are callable, which is why the target is `app` and not
`app()`. The generated wrapper is the reason `if __name__ == "__main__"`
is optional for installed use and still useful for
`python -m` style debugging.

```python
if __name__ == "__main__":
    app()
```

That last line means `python src/lightdocbot/main.py` can still work in
a pinch if `PYTHONPATH` includes `src`. Prefer the installed script.
Teaching a teammate to run `lightdocbot version` is easier than
teaching them your `PYTHONPATH`.

### Misconception: "I will tell people to run python main.py forever"

It feels simpler on day one. It collapses as soon as a relative import
or a working directory changes. Console scripts exist so the command
is a product. LightDocBot is a package named `lightdocbot` with a
command of the same name. That match is kindness.

## 5b.15 Composition root: what `build_container` actually builds

The CLI's first real call is `build_container(config)`. You should
know what that spends, even though `main.py` does not import the
collaborators.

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

This is why the CLI can stay thin. Wiring lives here. `generate_cmd`
receives an object with two public attributes it uses:
`container.settings` for the mode preview, and `container.orchestrator`
for the job. If you start unpacking `container` to reach the scanner
"just this once," you are smuggling a second engine into the adapter.

```python
@dataclass
class AppContainer:
    """Hold constructed application services."""

    settings: AppSettings
    orchestrator: DocumentationOrchestrator
```

The container is deliberately small at the rim. Internals are already
inside the orchestrator. Tests that need a full app call
`build_container()`. Tests that need only a builder call that builder.
The CLI should look like the first kind of test, not like a private
tour of infrastructure packages.

## 5b.16 A fat CLI, so you can recognize one

The following invented module is what LightDocBot refuses to become.
Read it as a warning, not as a template.

```python
# fat_cli_warning.py — invented, do not add to the repo
import ast
from pathlib import Path
import typer

app = typer.Typer()


@app.command()
def generate(source: Path) -> None:
    """Looks convenient. Becomes two products."""
    pages = []
    for path in source.rglob("*.py"):
        tree = ast.parse(path.read_text())
        names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        pages.append("# " + path.stem + "\n" + "\n".join(names))
    out = Path("docs_out")
    out.mkdir(exist_ok=True)
    (out / "index.md").write_text("\n\n".join(pages))
    print("wrote docs")
```

What went wrong?

- Parsing lives in the command, so FastAPI cannot reuse it without
  copy-paste.
- There is no `DocJobRequest`, so tests construct paths and hope.
- There is no validator, so broken links never fail CI.
- There is no skip flag, so you cannot bisect model problems.
- Output paths are hardcoded, so CI cannot isolate artifacts.
- Success is "we wrote a file," which we already rejected.

The real `generate_cmd` is longer in line count than this fat command
and infinitely smaller in responsibility. Length is not complexity.
Responsibility is.

## 5b.17 Annotated map of the real `generate` body

Let us put comments on the real body as a study guide. The comments
below are for this book. They are not in the source file, and they
should not be pasted back as noise.

```python
def generate_cmd(...) -> None:
    # 1. Composition. YAML + adapters + orchestrator. Once per process.
    container = build_container(config)

    # 2. Translation. Shell values become a domain object.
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

    # 3. Human preview. Version, path, effective mode. Not the result.
    console.print(f"[bold]LightDocBot[/bold] v{__version__}")
    console.print(f"Source: {request.source_root}")
    console.print(f"LLM mode: {llm_mode or container.settings.llm.mode.value}")

    # 4. Facade. The only product call.
    result = container.orchestrator.run(request)

    # 5. Projection. Domain result -> terminal table.
    table = Table(title="Job Result")
    # ... rows from result fields ...
    console.print(table)

    # 6. Extra projection for long error strings.
    if result.errors:
        console.print("[red]Errors:[/red]")
        for error in result.errors:
            console.print(f"  - {error}")

    # 7. Process contract for shells and CI.
    if result.status is not JobStatus.SUCCEEDED:
        raise typer.Exit(code=1)
```

If you memorize only one thing from this chapter, memorize that
numbering. Every feature request for the CLI should land in one of
those seven buckets. "Add a parser flag" is not a bucket. "Add a
request field and a flag that maps to it" is bucket 2. "Add a table
row" is bucket 5. "Log more" is not even in this function; it is
bucket 0, the callback.

## 5b.18 How `skip_llm` and `skip_html` travel after the CLI

The CLI's job ends when `run` is called, but you should see the next
hop so the flags feel real.

In `application/pipeline/nodes.py`, the write node reads `skip_llm`:

```python
        use_llm = not request.skip_llm
        used = self._writer.write_site(
            api_model=api_model,
            page_plan=plan,
            markdown_dir=markdown_dir,
            use_llm=use_llm,
        )
```

The render node reads `skip_html`:

```python
        if request.skip_html:
            return {"html_dir": None}
```

The CLI did not implement those behaviors. It only carried the booleans.
That is the difference between a flag and a feature. A flag is a field.
A feature is a node that honors the field.

### Try this: bisect with flags

When something looks wrong in generated docs, run this sequence on
`samples/python_toy` or your own tree:

```text
# 1. Deterministic Markdown only. No model, no MDWeb.
lightdocbot generate samples/python_toy --skip-llm --skip-html --name toy

# 2. Deterministic Markdown + HTML. Still no model.
lightdocbot generate samples/python_toy --skip-llm --name toy

# 3. Full job with whatever LLM settings local.yaml provides.
lightdocbot generate samples/python_toy --name toy
```

If step 1 fails, you have a scan/parse/plan/emit/validate problem.
If step 1 works and step 2 fails, you have an MDWeb or path problem.
If steps 1–2 work and step 3 fails or degrades prose, you have a model
or writer problem. This bisect is why the flags exist. Without them,
every failure looks like "the agent is broken."

## 5b.19 Logging as the operator's X-ray

`_configure_logging` uses `logging.basicConfig`. That configures the
root logger. Child loggers in infrastructure modules inherit the
level. Examples of lines you may see with `--verbose`:

```text
# invented but realistic DEBUG/INFO shapes from real modules
2026-12-23 20:15:01 INFO [lightdocbot.infrastructure.llm.openai_compatible] Creating chat model mode=local model=local-model base_url=http://127.0.0.1:8080/v1 max_tokens=512
2026-12-23 20:15:04 INFO [lightdocbot.application.agents.compact_writer] Compact writer updated python/index.md
2026-12-23 20:15:08 INFO [lightdocbot.infrastructure.mdweb.cli_adapter] Invoking MDWeb: /path/to/mdweb --source ... --output ... --title ...
```

The LLM provider is careful: it logs mode, model, base URL, and
`max_tokens`. It does not log API keys. The CLI should never print
keys either. If you add a debug dump of settings, redact
`api_key`. Chapter 5c and 5d return to secrets. The CLI chapter's
rule is simpler: do not get clever with printing the container.

`basicConfig` only takes effect if the root logger was not already
configured. In tests that import the module many times, that can be
surprising. For a CLI process, it is the right default. Do not build a
custom logging dictConfig in `main.py` until you have a real need.
Need looks like "we must write JSON logs to a file in production."
Until then, stderr plus `--verbose` is enough.

## 5b.20 Arguments versus options: teaching the distinction

Beginners mix positional arguments and flags until help text becomes
a riddle. LightDocBot's rule of thumb:

- If the job cannot exist without the value, consider a positional
  argument. `source` qualifies.
- If the value is an override or a switch, use an option.
  `--skip-llm` qualifies.
- If the value is a deployment fact, use YAML, not the CLI.

Positional arguments also have a usability cost: they are easy to
swap. LightDocBot has only one positional, so you cannot swap `source`
with an output directory by mistake. If you add a second positional
for "output," you will regret it. Outputs are optional overrides;
keep them as flags.

```text
# clear
lightdocbot generate ./src --markdown-dir /tmp/md

# invented confusion if outputs were positional
lightdocbot generate ./src /tmp/md /tmp/html
# which path is html? you will check help every time
```

Typer's `exists=True` on `source` does not apply to output directories.
Outputs may not exist yet. The emitter and MDWeb adapter create them.
If you set `exists=True` on `--markdown-dir`, the first run on a clean
machine fails for a silly reason. Match validation to lifetime. Inputs
must exist. Outputs may be created.

## 5b.21 Enums on the command line

`LlmMode` is defined in `core/enums.py`:

```python
class LlmMode(str, Enum):
    """Which LLM backend to use for narrative generation."""

    LOCAL = "local"
    CLOUD = "cloud"
```

Because it subclasses `str` and `Enum`, its value in help text is
`local` or `cloud`, not `LlmMode.LOCAL`. YAML, JSON, and Typer all
speak those strings. That is why LightDocBot uses string enums for
anything that crosses a rim.

`JobStatus` is also a string enum, but it is not a CLI option. Status
is an output. Making it an input would let operators claim a job
succeeded. Do not turn result fields into flags.

```python
class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
```

The CLI only looks at `SUCCEEDED` versus everything else. It does not
try to map `CANCELLED` to a unique exit code. A teaching extension —
not required in the product — would be exit code 2 for cancelled, 1
for failed, 0 for succeeded. Only add that when cancellation exists as
a real operator action. Unused exit codes are trivia.

## 5b.22 Testing a CLI without turning tests into scripts

You can test Typer with `typer.testing.CliRunner`. LightDocBot's
current suite leans on API and orchestrator tests instead, which is
reasonable because the CLI is a thin adapter. If you add `--json` or
a new flag, a runner test is the right extra, not a rewrite of parser
tests.

```python
# invented test sketch
from typer.testing import CliRunner
from lightdocbot.main import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "0.1.0" in result.stdout


def test_generate_rejects_missing_source() -> None:
    result = runner.invoke(app, ["generate", "/no/such/tree"])
    assert result.exit_code != 0
```

Notice what these tests do not do. They do not assert on Markdown
contents. That belongs in `tests/test_markdown.py`. CLI tests assert
on translation: help, validation at the rim, exit codes, and maybe
JSON shape.

`tests/test_api.py` already shows the shared facade:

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

The JSON keys match the CLI flags in spirit: `skip_html`, `skip_llm`,
`project_name`. When you add a flag, add the schema field too, or
decide explicitly that the flag is CLI-only. Silence is how rims
drift.

## 5b.23 Help text is part of the product

Run:

```text
lightdocbot --help
lightdocbot generate --help
lightdocbot serve --help
```

You should see three commands: `generate`, `serve`, `version`. You
should see `--verbose` on the root. You should see source as an
argument on `generate`. If help text starts mentioning LangGraph,
you have leaked internals. Operators need to know they can skip the
LLM. They do not need to know the write node increments
`write_attempts`.

Docstrings on command functions become help. Keep them one sentence
and operator-facing:

- `generate`: "Scan a source tree and generate API reference documentation."
- `serve`: "Start the FastAPI HTTP server."
- `version`: "Print the package version."

A docstring that says "Invoke DocumentationOrchestrator.run after
building an AppContainer" is true and unkind. Save architecture for
this book. Help text is for the person in a hurry.

### Try this: audit help for leaked internals

Read `lightdocbot generate --help` aloud to a teammate who has not
opened the repo. Every word they have to ask about is a candidate for
rewriting. "MDWeb" appears in the app help because it is an operator
visible tool. "LangGraph" should not appear. "DocJobRequest" should
not appear. "Typer" should not appear.

## 5b.24 Working directory, relative paths, and resolve()

`generate_cmd` calls `source.resolve()`. Relative `--markdown-dir`
values also resolve against the current working directory, not against
the source tree. That is a common surprise.

```text
# from repo root
lightdocbot generate samples/python_toy -m docs_out/markdown --skip-llm --skip-html

# from /tmp, the same relative -m means /tmp/docs_out/markdown
cd /tmp
lightdocbot generate /path/to/LightDocBot/samples/python_toy -m docs_out/markdown --skip-llm --skip-html
```

Settings-based output directories are different: Chapter 5d resolves
them against the *project root* of LightDocBot (the repo that contains
`config/default.yaml`), not against the source tree you are
documenting. CLI flags that you pass as paths are operator paths.
They follow the shell's working directory. Mixing those two rules
without noticing is how files appear "in the wrong place."

Print the resolved source immediately, as LightDocBot does. If you add
more path flags, print those too when `--verbose` is on, or add them
to the result table. Silence about paths is expensive.

```python
# invented extra preview — optional in a fork
if markdown_dir:
    console.print(f"Markdown: {markdown_dir.resolve()}")
```

Do not print secrets. Do print paths.

## 5b.25 `Optional` versus `| None` on the rim

`main.py` uses `Optional[Path]` and `from typing import Optional`.
Domain models in `job.py` use `Path | None`. Both mean the same thing
on Python 3.11+. The CLI file is slightly more conservative in
spelling. That is not a second type system. When you edit `main.py`,
either spelling is fine; consistency inside a file is kinder than
purity across files.

Typer needs a default of `None` to make an option optional. A
non-optional `Path` option without a default becomes required, which
is usually worse than a positional argument. LightDocBot's required
path is the argument `source`. Keep it that way.

## 5b.26 What the CLI must never import

Here is a checklist you can paste into a code review.

```text
[ ] main.py imports no parser
[ ] main.py imports no Markdown builder
[ ] main.py imports no MDWeb adapter
[ ] main.py imports no ChatOpenAI
[ ] main.py imports no LangGraph
[ ] main.py constructs DocJobRequest
[ ] main.py calls orchestrator.run
[ ] main.py maps result to output + exit code
[ ] new flags have a home on DocJobRequest or are rejected
[ ] --verbose only changes logging level
```

If a pull request adds `from lightdocbot.infrastructure.parsing...`
to `main.py`, the review is not about style. It is about architecture.

An allowed import list, as of this version:

```text
logging, Path, Optional
typer, uvicorn, rich.console, rich.table
lightdocbot.__version__
lightdocbot.api.app.create_app
lightdocbot.composition.container.build_container
lightdocbot.core.enums.JobStatus
lightdocbot.core.enums.LlmMode
lightdocbot.core.models.job.DocJobRequest
```

That is the whole rim.

## 5b.27 Serve host and port as rim, not as settings

Why are `--host` and `--port` flags instead of YAML keys? Because they
describe *this process's network bind*, not the documentation job.
A settings file that also talks about llama.cpp URLs should not
quietly become a web server config. The `serve` command is a process
launcher. Launchers take bind flags. This matches uvicorn's own
habits and keeps `AppSettings` about the product.

```python
    uvicorn.run(api, host=host, port=port, log_level="info")
```

`log_level="info"` here is uvicorn's access log, not LightDocBot's
`--verbose`. You can run `lightdocbot --verbose serve` and get both:
application DEBUG logs and uvicorn INFO logs. That composition is
good enough for a teaching project. A production fork might add
`--reload` for development. If you add `--reload`, remember it
restarts the process and reloads settings. It still will not reload
YAML per HTTP request.

## 5b.28 A second invented CLI: two commands, one facade

To lock the pattern in, here is a tiny parallel universe. A "count
symbols" agent with HTTP and CLI would still share a facade.

```python
# countbot_cli.py — invented teaching parallel
import typer
from pathlib import Path
from pydantic import BaseModel

app = typer.Typer()


class CountRequest(BaseModel):
    source_root: Path


class CountResult(BaseModel):
    files: int


class Facade:
    def run(self, request: CountRequest) -> CountResult:
        files = list(request.source_root.rglob("*.py"))
        return CountResult(files=len(files))


@app.command()
def count(source: Path = typer.Argument(..., exists=True, file_okay=False)) -> None:
    result = Facade().run(CountRequest(source_root=source.resolve()))
    print(result.files)


@app.command()
def version() -> None:
    print("0.0.0")
```

The invented facade is a toy. The shape is not. Replace `Facade.run`
with `DocumentationOrchestrator.run` and you have LightDocBot's CLI
philosophy. If your own agent CLI cannot be sketched on half a page
this way, the facade is missing.

## 5b.29 Failure modes you will actually hit

Let us name the ordinary CLI failures so they feel expected.

**Missing source directory.** Typer errors before your function runs.
You never built a container. That is good: bad rim input should be
cheap.

**Source is a file.** `file_okay=False` rejects it. Point at a tree.

**MDWeb missing, HTML not skipped.** The job runs until render, then
the adapter raises, the orchestrator catches, and you get a failed
result with a message about the CLI path. Use `--skip-html` or fix
`config/local.yaml` as Chapter 5d describes.

**Model server down, LLM not skipped.** Compact enrichment logs
warnings and may leave the deterministic baseline in place, or the
provider may fail when creating a client. `--skip-llm` is the bisect.

**Wrong package on PATH.** `lightdocbot version` prints a surprise.
Fix the virtual environment.

**Config path does not exist.** `load_settings` treats missing YAML as
empty overlay for `local.yaml`, but an explicit `--config` pointing at
nothing also loads empty. You may think you applied team overrides
when you applied nothing. Check the path. Prefer `--verbose` and a
config summary via `serve` plus `GET /config` if you are unsure.

```python
# from config_loader.py — missing files become {}
def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
```

The CLI cannot distinguish "I forgot --config" from "I pointed at a
missing file" unless you add an exists check on `--config`. That would
be a reasonable rim tightening in a fork:

```python
# invented tightening, not current code
    config: Optional[Path] = typer.Option(
        None, "--config", "-c", exists=True, dir_okay=False,
        help="Path to YAML config",
    )
```

Current LightDocBot is more lenient. Know that, so a typo in `-c`
does not look like a YAML merge bug.

## 5b.30 CI usage: the CLI as a scriptable contract

A documentation agent that cannot run in CI is a laptop toy. The thin
CLI is what makes CI possible. A typical job looks like this invented
workflow:

```yaml
# invented ci snippet — not a shipped workflow file
steps:
  - name: Generate deterministic docs
    run: |
      lightdocbot generate samples/python_toy \
        --skip-llm \
        --skip-html \
        --name python_toy \
        --markdown-dir "$PWD/artifacts/md"
  - name: Fail if the CLI reported failure
    run: echo "typer.Exit already failed the step if status was not succeeded"
```

CI cares about exit codes, isolated output directories, and
`--skip-llm` so runners do not need a GPU. HTML can be a second job
on a runner that has MDWeb. Cloud LLM can be a third job with secrets
in the environment, not in flags. Never pass API keys as CLI options.
There is no `--api-key` in LightDocBot. That absence is a security
feature.

```text
# do not invent this
lightdocbot generate ./src --api-key sk-...
# keys in process lists, shell history, and CI logs
```

If you need cloud mode in CI, set `OPENAI_API_KEY` in the environment
and `--llm-mode cloud` or YAML `mode: cloud`. Chapter 5c explains key
resolution. The CLI chapter's rule is: secrets are not flags.

## 5b.31 Comparing Typer to a hand-rolled parser

You could write `sys.argv` parsing by hand. Here is why LightDocBot
does not.

```python
# handmade.py — invented
import sys
from pathlib import Path

args = sys.argv[1:]
if not args or args[0] != "generate":
    print("usage: ...")
    raise SystemExit(2)
source = Path(args[1])
skip_llm = "--skip-llm" in args
```

Hand-rolled parsers start small and rot. They mishandle option order,
they forget help, they accept `--skip-llm=maybe`. Typer's cost is a
dependency. Its benefit is that `LlmMode`, `Path`, and `bool` behave
like they do in the rest of the typed codebase.

Argparse would also work. Typer is argparse-with-type-hints for people
who already live in annotated Python. The architectural lesson does
not depend on Typer. You could replace Typer with argparse tomorrow
and keep `DocJobRequest`. You could not replace `DocJobRequest` with
`sys.argv` and keep a sane FastAPI layer.

```python
# argparse_still_thin.py — invented equivalent shape
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(prog="lightdocbot")
sub = parser.add_subparsers(dest="cmd", required=True)
gen = sub.add_parser("generate")
gen.add_argument("source", type=Path)
gen.add_argument("--skip-llm", action="store_true")
```

If you understand that argparse sketch, you understand Typer's role.
Typer is not the agent.

## 5b.32 Color, markup, and non-interactive environments

Rich markup such as `[bold]` and `[red]` is helpful in a real
terminal. In CI logs it is usually harmless. If a log system chokes
on ANSI codes, you can construct `Console(force_terminal=False)` or
honor `NO_COLOR`. LightDocBot currently uses a default `Console()`.
That is acceptable for v0.1. A fork that runs in strict log
collectors might do:

```python
# invented hardening
import os
from rich.console import Console

console = Console(no_color=bool(os.environ.get("NO_COLOR")))
```

Do not make color a YAML setting. It is a process environment concern,
like `--host`. Keep `AppSettings` about documentation.

## 5b.33 Exercise 1: add a dry-run flag the right way

Design `--dry-run` for `generate`. The command should construct the
container and the request, print the preview lines, and *not* call
`orchestrator.run`. Decide whether dry-run is a `DocJobRequest` field.

Teaching answer: dry-run is a CLI-only concern. It should not live on
`DocJobRequest`, because the orchestrator should not need to know that
an operator was pretending. Handle it in `generate_cmd`:

```python
# invented exercise solution sketch
    if dry_run:
        console.print("[yellow]Dry run. No job started.[/yellow]")
        console.print(f"Would use markdown_dir={request.markdown_dir}")
        return
    result = container.orchestrator.run(request)
```

If you put `dry_run` on the request, every future rim must decide
what it means, including HTTP. Avoid that. Not every flag is a domain
field. That sentence is the advanced version of "keep the CLI thin."
Some flags terminate in the adapter.

## 5b.34 Exercise 2: print page_count only

Suppose a teammate wants a quiet mode for scripts:

```text
lightdocbot generate ./src --skip-llm --skip-html --quiet
```

`--quiet` should suppress the table and print `page_count` as a
single integer. Sketch the branch. Do not suppress errors. Do not
change exit codes.

```python
# invented
    if quiet:
        console.print(str(result.page_count))
    else:
        console.print(table)
    if result.errors:
        console.print("[red]Errors:[/red]")
        for error in result.errors:
            console.print(f"  - {error}")
    if result.status is not JobStatus.SUCCEEDED:
        raise typer.Exit(code=1)
```

Still no parser. Still one facade call. You are getting it if this
exercise feels almost too small.

## 5b.35 Exercise 3: refuse to document the LightDocBot package from inside itself by accident

Operators sometimes run `lightdocbot generate .` from the repo root
and document the agent plus `samples/` plus tests. That can be a
valid choice. It can also be a mistake. Design a warning, not a
hard block:

```python
# invented warning
    if (source / "pyproject.toml").is_file():
        name = (source / "pyproject.toml").read_text(encoding="utf-8")
        if 'name = "lightdocbot"' in name:
            console.print(
                "[yellow]Warning: source looks like the LightDocBot repo. "
                "Did you mean samples/python_toy?[/yellow]"
            )
```

Whether you add this is a product choice. The exercise is to notice
that warnings are adapter-level UX. They do not belong in the
scanner unless you truly want the scanner to know about this
repository's package name, which you do not.

## 5b.36 Exercise 4: map a new operator need through the seams

A teammate says, "I want `--project-name` instead of `--name`." That
is a rim naming question. `--name` is already the Typer option
`project_name`. You can add a second option name without changing the
domain:

```python
# invented alias
    project_name: Optional[str] = typer.Option(
        None, "--name", "--project-name", help="Project display name"
    ),
```

Typer allows multiple option strings on one parameter. The domain
field stays `project_name`. HTTP stays `project_name`. You did not
rename the world to satisfy one operator's vocabulary.

If the teammate instead says, "I want to skip validation," that is not
an alias. That is a product change. It needs a request field, a node
change, and a serious conversation about CI. The CLI chapter's job is
to make you feel the difference: aliases die in Typer; behaviors
travel through `DocJobRequest`.

## 5b.37 Reading the full `main.py` as one story

You now have the pieces. Read the file top to bottom as a short story.

1. Imports name the rim, not the engine.
2. `app` and `console` are process singletons for this module.
3. `_configure_logging` plus `main_callback` give every command
   `--verbose`.
4. `version` prints the package version.
5. `generate` translates, previews, runs, projects, exits.
6. `serve` translates config into a running FastAPI app.
7. `__main__` supports direct execution.

The story has no plot twist. That is the compliment.

Here is the complete generate signature again, compressed, as a
memory palace:

```text
generate SOURCE
  [--markdown-dir PATH]
  [--html-dir PATH]
  [--name TEXT]
  [--title TEXT]
  [--llm-mode local|cloud]
  [--skip-html]
  [--skip-llm]
  [--config PATH]
```

If you can write that from memory and also write `DocJobRequest`'s
fields from memory, you understand the adapter. If you can only write
the flags, you understand the help text. If you can only write the
model, you understand the domain. You want both.

## 5b.38 Frequently asked beginner questions

**Why not Click directly?** Typer is a typed layer on Click. LightDocBot
already lives in annotated Python. Typer matches that habit. The
architecture would be the same with Click.

**Why not Typer for HTTP too?** HTTP is FastAPI. Different rim, same
facade. Do not unify rims into one framework out of neatness.

**Can I call `generate_cmd` from Python?** You can, but you should not.
Call `orchestrator.run` with a `DocJobRequest`. Functions decorated as
commands are for Typer.

**Why does `serve` not take `--skip-llm`?** Because serving is not a
job. Each HTTP `POST /generate` carries its own skip flags. Process
bind is not job intent.

**Why `add_completion=False`?** Smaller help, fewer teaching
distractions. You can turn it on in a fork when operators ask.

**Where do I put progress bars?** If you add them, keep them in the
CLI adapter and drive them from result data or logs. Do not make
LangGraph nodes print `==== step 4 ====`. Nodes return state. The rim
presents.

**Can the CLI reload YAML between jobs?** This CLI process runs one
`generate` job or a long-lived `serve`. `generate` loads once.
`serve` loads once. For a sequence of jobs with different configs,
run the process twice with different `--config` values.

## 5b.39 Common Typer mistakes, with repairs

**Mistake: required option instead of argument.**
`--source ./tree` for the only required path makes every invocation
noisier. Repair: positional `source`.

**Mistake: `Path` as `str`.** Then you call `Path(source)` yourself
and lose Typer's exists checks. Repair: annotate `Path`.

**Mistake: default `[]` for a list option.** Mutable defaults in
Python are a classic bug. Typer has `Option(None)` plus a
`callback`, or you use `default_factory` patterns. LightDocBot avoids
list flags entirely by keeping lists in YAML.

**Mistake: catching all exceptions in `generate_cmd` and printing
"failed."** Then you hide orchestrator messages and always exit 1
without a table. Repair: let `run` return `DocJobResult`. Only
unexpected exceptions should traceback.

**Mistake: importing `app` from `main` in many modules.** That can
run callbacks at import time in some setups and creates cycles.
Repair: only `pyproject.toml`, `__main__`, and tests import `app`.

```python
# invented cycle — avoid
# orchestrator.py
from lightdocbot.main import console  # now infrastructure depends on the rim
```

Presentation objects flow outward, never inward.

## 5b.40 What "thin" allows next

Because the CLI is thin, Chapter 5c can change how models are hosted
without touching `main.py`. Chapter 5d can change YAML merge order
without touching `main.py`. A parser for a new language can land
without a new flag. That is the payoff. Entry points that stay boring
are how systems grow.

If your entrypoint file is where architecture goes to hide, rewrite it
until it is boring again.

## 5b.41 Recap you can say out loud

Say this paragraph without looking:

"LightDocBot's CLI is a Typer app with a verbose callback and three
commands. `version` prints the package version. `generate` builds an
`AppContainer`, maps flags into `DocJobRequest`, calls
`orchestrator.run`, prints a Rich table, and exits 1 unless status is
succeeded. `serve` builds the same container and runs FastAPI with
uvicorn. Flags reshape a job. YAML describes a machine. Secrets are
not flags. The file imports no parsers."

If you can say it, you are ready to add a flag without adding a second
engine.

## 5b.42 Closing: from typed flags to a model host

You now have a way for a human to start a documentation job without
opening Python. The job still needs a language model host when
`--skip-llm` is off. That host is not Typer's problem. It is an HTTP
endpoint that looks like OpenAI's `/v1` and often runs llama.cpp on
localhost.

Chapter 5c turns to that adapter: URL normalization, factory selection
between local and cloud, API keys that stay in the environment, and
the `disable_thinking` knob that keeps empty completions from looking
like success. The CLI will remain in the story only as the operator
who passes `--llm-mode` and `--skip-llm`. The engine behind those
flags lives under `infrastructure/llm/`.
)
