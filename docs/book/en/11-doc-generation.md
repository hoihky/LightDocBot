---
title: How API Documentation Is Generated
order: 11
---

# Chapter 8 — How API Documentation Is Generated

This chapter is the vertical slice that proves the rest of the book was not a
pile of disconnected tutorials. You already know the ports, the graph, the
writers, and the parsers. Here you watch them collaborate on one job. Keep
`samples/python_toy` open. Run the commands as you read if you can. The goal
is to internalize a construction order you can repeat on a greenfield agent:
structure first, prose second, site last.

The walkthrough is long on purpose. Each step names a file, an object, and a
check you can perform. If you skip to “just run generate,” you will not know
which layer broke when `index.md` looks empty. If you walk the steps once,
you will debug later jobs in minutes.

## 8.1 The generation contract in one paragraph

A documentation job is a `DocJobRequest` that names a source root and
optional output paths, titles, LLM mode, and skip flags. The orchestrator
turns that request into a `DocJobResult` that names status, artifact
directories, counts, and errors. Between those two objects the system
scans, parses, merges an `ApiModel`, plans a `PagePlan`, emits
deterministic Markdown, optionally enriches with a compact or deep writer,
validates, optionally renders HTML with MDWeb, and finalizes. Nothing in
that sentence is optional conceptually. Flags only skip enrichment or HTML.
They do not skip structure.

## 8.2 From `ApiModel` to `PagePlan`

`PagePlanner.plan` accepts an `ApiModel` and returns a `PagePlan` without
touching disk. It creates a root index, a language index for each language
present, a module page for each module, and a type page for each type.
Paths look like `index.md`, `python/index.md`,
`python/python_toy.calculator.ops/index.md`, and
`python/python_toy.calculator.ops/types/Calculator.md`, with slugs
produced by the same safety rules `MarkdownSiteBuilder` uses.

Open `application/services/page_planner.py`. The planner is a Builder in
the sense of Chapter 6: it accumulates `PlannedPage` objects, increments
`order`, and returns a `PagePlan`.

```python
def plan(self, api_model: ApiModel, site_title: str | None = None) -> PagePlan:
    title = site_title or f"{api_model.project_name} API Reference"
    pages: list[PlannedPage] = []
    order = 0

    pages.append(
        PlannedPage(
            page_id="index",
            kind=PageKind.INDEX,
            title=title,
            relative_path="index.md",
            order=order,
            outline=["Overview", "Languages", "Modules"],
        )
    )
    order += 1
    # ... language, module, type pages ...
    return PagePlan(pages=pages, site_title=title)
```

That slug sharing is not cosmetic. If the planner encodes a path the
emitter does not use, validators report missing files and repair becomes a
mess. Planning is deterministic because the sitemap is not a creative act.
Letting a model invent pages would make links drift every run.

Outlines on planned pages describe the intended headings. The root outline
is `["Overview", "Languages", "Modules"]`. Module outlines are
`["Types", "Functions"]`. Type outlines are
`["Summary", "Properties", "Members"]`. Compact and deep writers may
enrich wording inside that shape; they should not freelance a second
information architecture.

`page_id` values are stable keys: `"index"`, `f"lang:{language.value}"`,
`f"module:{module.qualified_name}"`, `f"type:{api_type.qualified_name}"`.
`PagePlan.by_id` looks them up. Tools do not currently use `by_id`; they
list pages as JSON. The ids exist so a future repair tool can name a page
without a path.

Language pages use `relative_path=f"{language.value}/index.md"`. Module
pages nest under the language and a slug of the qualified name. Type
pages nest under `types/{api_type.name}.md`. Using `api_type.name` rather
than the full qualified name keeps filenames short. Two types with the
same short name in one module would collide. Python rarely has that. If
you document inner classes later, change this encoding on planner *and*
emitter together.

`_safe_slug` replaces `::`, `/`, `\`, and spaces:

```python
def _safe_slug(value: str) -> str:
    return (
        value.replace("::", ".")
        .replace("/", ".")
        .replace("\\", ".")
        .replace(" ", "_")
    )
```

C++ `lightdocbot::samples` becomes `lightdocbot.samples`. Python names
already use dots. The helper is duplicated on `MarkdownSiteBuilder`.
Treat the duplication as a pairing invariant, not as DRY homework.

Site title comes from the argument, which the pipeline fills with
`request.site_title or self._settings.mdweb.site_title`. If both are
unset, settings default to `"API Reference"`. The planner’s own fallback
`f"{api_model.project_name} API Reference"` applies when callers pass
`None` and do not go through that node logic — tests often pass an
explicit title such as `"Python Toy API"`.

`api_model.languages` drives language page creation, not
`{m.language for m in modules}`. Languages that scanned but failed to
parse can still get an empty language index. Modules are filtered with
`m.language is language`. Empty language pages still validate if they
have front matter and a heading, which the emitter will provide.

## 8.3 Planned page fields you should not ignore

`PlannedPage` in `core/models/pages.py` is the sitemap row:

```python
class PlannedPage(BaseModel):
    page_id: str
    kind: PageKind
    title: str
    relative_path: str
    order: int = 0
    language: Language | None = None
    module_qualified_name: str | None = None
    type_qualified_name: str | None = None
    outline: list[str] = Field(default_factory=list)
    symbol_refs: list[str] = Field(default_factory=list)
```

`order` becomes YAML `order:` for MDWeb. Root is 0. Everything else
increments. Do not sort pages by title later or MDWeb navigation will
reshuffle.

`module_qualified_name` and `type_qualified_name` are how the emitter
and compact writer look up symbols. If those strings do not match
`ApiModule.qualified_name` / `ApiType.qualified_name` exactly, the
emitter writes `_Module not found._` or `_Type not found._` and the
compact writer sends `(none)` as symbol facts. Hyphen versus underscore
in a name is enough to miss. Never “pretty” a qualified name in the
planner.

`symbol_refs` currently lists the module or type qualified name. Deep
tools do not read this field; they have `get_symbol`. The field is a
hook for a future “which symbols belong on this page” tool. Leave it
filled.

## 8.4 Deterministic Markdown baseline

`MarkdownSiteBuilder.emit_deterministic` writes every planned page.
Front matter includes `title` and `order`. Body content includes
headings, signatures, parameter tables, return notes when available, and
docstrings harvested by parsers. Relative `.md` links connect indexes to
modules and types.

This baseline is the documentation product under `--skip-llm`. It is also
the substrate under compact and deep enrichment.
`DocumentationWriterAgent.write_site` always emits it first. If you
implement only one writing feature in your own agent, implement this
one. Offline usefulness is the difference between a documentation system
and a demo that dies when the VPN drops.

The port names the three emission verbs:

```python
class IMarkdownEmitter(ABC):
    def emit_scaffold(self, plan: PagePlan, output_dir: Path) -> list[Path]: ...
    def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path: ...
    def emit_deterministic(self, api_model: ApiModel, plan: PagePlan, output_dir: Path) -> list[Path]: ...
```

`write_page` is the atomic primitive. It creates parent directories and
writes UTF-8 text. Compact writer, deep `write_page` tool, scaffold, and
deterministic emit all go through it. That is how you keep one encoding
and one path policy.

`emit_scaffold` writes placeholders: front matter, a title heading, and
`_This page will be filled by LightDocBot._` plus an outline list. The
production path does not use scaffold. Deterministic emit fills real
content. Scaffold exists for experiments and for a future “plan first,
fill later” mode. Do not confuse the two when reading tests:
`test_deterministic_markdown_validates` calls `emit_deterministic`.

Front matter helper:

```python
def _front_matter(title: str, order: int) -> str:
    return f"---\ntitle: {title}\norder: {order}\n---\n\n"
```

There is no YAML library here. Titles that contain colons could confuse
strict YAML parsers. Toy titles do not. If you document a type named
`Foo: Bar`, you will want quoting. Today’s builder does not quote.

### 8.4.1 Index rendering

For `PageKind.INDEX` the emitter writes a heading, a one-line project
sentence, a Languages list linking to `./{language.value}/index.md`, and
a Modules list linking to
`./{language}/{slug}/index.md`.

On `python_toy` with `project_name="python_toy"` you should see a link
to `./python/index.md` and a module link whose slug is the qualified
name of `ops.py`’s module after the samples heuristic.

### 8.4.2 Language index rendering

For `PageKind.LANGUAGE` the emitter writes `# Python API` (title-cased
enum value) and a bullet per module of that language, linking
`./{slug}/index.md` — relative to the language directory, not the site
root. That relative discipline is why validators can resolve links
without a special case for language pages.

### 8.4.3 Module rendering

`_format_module` writes the module name heading, language, qualified
name, docstring, a Types list linking to `./types/{name}.md`, and a
Functions section that inlines `_format_function` for each free
function. On `ops.py` you get `add` and `divide` here, not on the
`Calculator` page.

### 8.4.4 Type rendering

`_format_type` writes kind, qualified name, docstring, bases, a
Properties list, and a Members section of formatted methods. Properties
are bullets: name, optional type, optional doc. Methods get the full
function treatment including parameter tables.

### 8.4.5 Function rendering

```python
def _format_function(func: ApiFunction) -> str:
    parts = [f"### `{func.name}`", ""]
    if func.signature:
        parts.extend([f"```text\n{func.signature}\n```", ""])
    if func.doc:
        parts.extend([func.doc.strip(), ""])
    parts.extend(["**Parameters**", "", _format_params(func), ""])
    if func.return_type:
        parts.extend([f"**Returns:** `{func.return_type}`", ""])
    return "\n".join(parts)
```

Parameter tables always appear, even when `_None_`. That consistency is
easier to validate by eye than optional sections that disappear.

Signatures sit in ` ```text ` fences, not `python` fences, because C# and
C++ signatures are not Python. The compact writer is told to keep
signatures accurate. A model that rewrites the fence as `python` is
usually still valid Markdown; a model that rewrites the signature is
not.

Missing symbols render as `_Module not found._` or `_Type not found._`.
If you see those on a skip-llm run, the planner and model have drifted.
Do not ask the LLM to invent the missing type.

## 8.5 Compact enrichment loop

Compact mode, implemented in `CompactPageWriter`, walks planned pages one
by one. For each page it loads the baseline draft, builds a JSON fact
block for the relevant symbols, truncates according to
`max_context_chars`, and invokes the chat model with a short system
message plus a human message that demands a full Markdown page.
Normalization strips code fences, restores front matter if the model
dropped it, requires a `#` heading, and writes through the emitter only
when content changed.

Failures are local. One bad page logs a warning and leaves the baseline
in place. The site continues. That is how small local models remain
viable: bounded context, no tool schemas, no multi-turn history tax, and
a deterministic floor under every call.

Context selection is kind-aware:

- Type pages dump that type’s JSON.
- Module pages dump a slimmed module JSON (methods and properties cut to
  eight each per nested type) to save tokens.
- Language pages dump qualified names, one per line.
- Index pages dump `- {language}: {qualified_name}` lines.
- Anything else dumps an empty string.

Truncation appends `\n...[truncated]...` after `limit - 20` characters.
Default `max_context_chars` is 3500 in `AgentSettings`. The draft is
also capped by the same limit in `_build_prompt`. A large baseline page
plus a large JSON block can still overflow a 4096-token model once the
chat template and completion budget (`max_tokens: 512`) sit in the same
window. If overflows continue, lower `max_context_chars` before you
raise ambition.

The human prompt shape is fixed:

```text
Improve this API reference page ({kind}: {title}).
Add a short summary where helpful. Keep links and front matter.

## Symbol facts
{context}

## Current Markdown
{draft}
```

`_normalize_output` is the quality gate the model does not get to skip.
Empty content becomes `None` (no write). Leading ` ```markdown ` fences
are stripped. Missing front matter is copied from the draft or
synthesized from `page.title` and `page.order`. Missing `# ` heading
rejects the whole page. A trailing newline is ensured.

`_message_text` reads `response.content` as a string or as a list of
text parts. If that is empty, it looks in `additional_kwargs` for
`reasoning_content` or `reasoning`. That fallback exists because some
local thinking models put prose in the reasoning channel. The better
fix is `disable_thinking: true` so completions land in `content`. The
fallback is a last resort, not a product strategy.

`tests/test_compact_writer.py` uses a `_FakeProvider` whose chat model
returns a tiny improved page. It asserts `updated > 0` and that
`index.md` contains `Improved summary`. That test never starts llama.cpp.
When you change normalization, this is the test that should fail.

## 8.6 Deep write and repair as an optional path

Deep mode builds a `DocumentationToolset`, creates a deep or react agent
with `DOC_WRITER_SYSTEM_PROMPT`, and invokes a write instruction that
tells the agent to work through planned pages using tools. On create or
invoke failure, the write path falls back to compact. Repair mode feeds
validator error strings into a repair instruction. Deep repair failures
re-emit deterministic pages; compact repair re-emits and re-enriches.

Use deep mode when the host context is large enough to hold tools and
history. Keep compact as the default for local-first deployments. Never
make deep mode the only path that can produce docs.

The write instruction from `prompts.py`:

```python
f"Write API reference Markdown for project '{project_name}'.\n"
f"There are {page_count} planned pages under {markdown_dir}.\n"
"Use list_planned_pages, then for each page call get_symbol / list_modules "
"as needed and write_page with complete Markdown including front matter.\n"
"Start with index.md, then language indexes, modules, and types."
```

The system prompt forbids invented APIs, demands YAML front matter,
relative links, and accurate signatures. Rule 6 says that when asked to
repair, fix only what is broken.

Tools, again, because generation depends on them:

- `list_modules` — compact JSON inventory
- `get_symbol` — module or type JSON, or `{"error": ...}`
- `list_planned_pages` — sitemap rows
- `read_page` — raw Markdown or JSON error
- `write_page` — emitter write, JSON `{"ok": true, "path": ...}`

The agent cannot dump the whole repository. It cannot run shell
commands. Observation outnumbers mutation four to one.

`read_page` returning raw Markdown on success and JSON on error is an
awkward edge. A future cleanup could unify those shapes. For now, the
unevenness reminds you that tool ergonomics are part of agent quality.

Deep mode still emits deterministic Markdown first. The agent is
improving pages, not creating a sitemap. If it writes a path that is not
planned, the validator will not require that file, but it also will not
delete it. Keep the agent on planned paths. The instruction says to use
`list_planned_pages`.

## 8.7 Validation rules and repair triggers

`MarkdownSiteValidator` checks that each planned relative path exists
under the Markdown directory, that files are non-empty, that YAML front
matter contains a title, that a Markdown heading exists, and that
relative `.md` links resolve without escaping the site root. HTTP and
mailto links are ignored. Hash-only links are ignored. Non-`.md` links
are ignored.

When errors exist and write attempts remain within `max_write_retries`,
`validate_markdown` asks the writer to repair and validates again inside
the same node. Leftover errors enter finalize and can mark the job
`FAILED` even if HTML generation still ran. Strict status reporting
keeps quality visible in CLI exit codes and API JSON alike.

Write validator messages as if a repair agent will read them. Specific
paths and missing headings are actionable. Vague disappointment is not.
The current messages already follow that rule:

- `Markdown directory does not exist: {path}`
- `Missing planned page: {relative_path}`
- `Empty page: {relative_path}`
- `Missing YAML front matter: {relative_path}`
- `Missing heading: {relative_path}`
- `Link escapes site root in {relative_path}: {target}`
- `Broken link in {relative_path}: {target}`

Front matter detection uses a regex that requires a `title:` line inside
a `---` pair. A page with `---` fences but no title still errors.
Heading detection is the substring `"# "`. An ATX heading without a
space, or a Setext heading of `===`, will not count. The deterministic
emitter always writes `# {title}` or `# {name}`, so skip-llm sites pass.
A model that writes `## Overview` only, without an H1, fails this check.
Normalization in compact mode rejects pages without `"# "` before they
hit disk; deep mode can still write a page that fails and then repair.

Link resolution: `(path.parent / clean).resolve()` then
`relative_to(markdown_dir.resolve())`. `../` that stays inside the site
is allowed. `../` that leaves the site is an error even if the file
exists. That is how you stop a model from linking to `/etc/passwd.md`
as a joke that becomes a validator skip.

`tests/test_markdown.py` is the golden path: scan python_toy, build,
plan with title `"Python Toy API"`, emit deterministic, validate,
assert `errors == []`, assert `index.md` starts with `---` and contains
`title:`.

## 8.8 MDWeb HTML and artifact layout

Unless `skip_html` is set, `render_html` calls `MdWebCliAdapter.generate`
with the Markdown directory, HTML output directory, and site title.
Optional theme and footer settings append when files exist. The
adapter’s timeout (120 seconds) and error surfacing matter in CI, where
hung generators look like frozen pipelines.

Treat Markdown as the auditable artifact and HTML as a projection.
Operators should be able to review `index.md` and understand the site
before opening a browser. If root links are wrong, HTML navigation will
usually be wrong too.

The adapter resolves the CLI from a configured path or `PATH`:

```python
def _resolve_cli(self) -> Path:
    configured = Path(self._settings.cli_path)
    if configured.exists():
        return configured
    which = shutil.which(str(configured))
    if which:
        return Path(which)
    raise FileNotFoundError(...)
```

Default `cli_path` is the bare command `mdweb`. Local machines often set
a repo-relative path in `config/local.yaml` such as
`../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb`. The error message
tells operators about `local.yaml.example` and
`LIGHTDOCBOT_MDWEB_CLI`. That is adapter-layer UX, as Chapter 6
promised.

The command vector is:

```text
mdweb --source <markdown_dir> --output <html_dir> --title <title>
  [--theme <theme_path>] [--footer <html>]
```

Theme is appended only if the path exists. A stale theme path is skipped
rather than failing the job. Footer is appended if the settings string
is truthy. Default footer is `<p>Generated by LightDocBot</p>`.

Non-zero exit becomes `RuntimeError` with stderr or stdout. Timeout
becomes `RuntimeError` naming 120s and the command. Those exceptions
can escape the render node and become the orchestrator’s failed
`DocJobResult`. Markdown remains on disk. Re-run with `--skip-html` to
separate MDWeb failure from documentation failure.

`render_html` respects `request.skip_html` by returning
`{"html_dir": None}` without calling the adapter. Finalize then stores
`html_dir=None` on the result.

## 8.9 Default directories and who wins

`OutputSettings` defaults `markdown_dir` to `docs_out/markdown` and
`html_dir` to `docs_out/html`. The write node resolves
`request.markdown_dir or self._settings.output.markdown_dir`. The render
node does the same for HTML. CLI flags `--markdown-dir` / `--html-dir`
populate the request. If you omit them, artifacts land under
`docs_out/` relative to the process working directory, not necessarily
relative to the source root.

For the python_toy walkthrough below, always pass explicit output
directories so you do not pollute the repo. Tests use `tmp_path`. You
should too, or use a disposable folder you are willing to delete.

## 8.10 End-to-end walkthrough on `samples/python_toy`

The rest of this chapter is a laboratory. Work in order. If a step
fails, stop and fix that layer before continuing. The point is to
separate parser bugs, planner bugs, emitter bugs, validator bugs, MDWeb
bugs, and model bugs.

Assume the repository root is your current working directory. The toy
lives at `samples/python_toy`.

### Step 1 — Read the source you are about to document

Open `samples/python_toy/calculator/ops.py` and
`samples/python_toy/calculator/__init__.py`. You should be able to list
from memory: module docstring on `ops.py`, functions `add` and
`divide`, class `Calculator` with `__init__`, property `value`, methods
`add` and `reset`. `__init__.py` re-exports those names.

If you cannot list those symbols, the rest of the walkthrough will feel
like magic. Write them on paper.

### Step 2 — Confirm fixtures match the tree

Open `tests/conftest.py`. `python_toy` is `SAMPLES / "python_toy"`.
`SAMPLES` is `repo_root / "samples"`. There is no extra nesting. If your
checkout moved samples, tests and this walkthrough both break.

### Step 3 — Scan the tree without the graph

Construct a `ProjectScanner()` (default settings) and call
`scan(python_toy_path)`. You should get `file_count >= 2`,
`Language.PYTHON` in `languages`, and at least one relative path ending
in `ops.py`. `__init__.py` should also appear because `.py` is included.

Confirm excluded directories did not swallow the package. There is no
`.venv` inside the toy. `skipped_dirs` should be empty or unrelated.

If `ops.py` is missing, you are scanning the wrong path.

### Step 4 — Parse `ops.py` in isolation

Run the same assertions as `test_python_parser_extracts_calculator`:
one module, functions `add` and `divide`, type `Calculator`, methods
`add` and `__init__`, property `value`. Print `module.qualified_name`.
Because of the `samples` heuristic, expect a name that starts after
`samples/`, typically `python_toy.calculator.ops`.

Print `Calculator.qualified_name`. Expect
`python_toy.calculator.ops.Calculator`.

Print `add.signature`. Expect a `def add(...)` string with floats.

If `value` is missing, you broke property detection. If `add` appears
twice as a function and a method, that is correct: two different
symbols.

### Step 5 — Parse `__init__.py` in isolation

You should get a module with a docstring and no (or few) functions.
`__all__` might appear as a field. Note it. This file will become a
second module in the merged model, with a different qualified name
(`python_toy.calculator`). The site will have more than one module page.
That surprises people who thought “the toy is one module.”

### Step 6 — Build the `ApiModel`

`ApiModelBuilder(ParserRegistry.with_defaults()).build(scan,
"python_toy")`. Print `project_name` (should be `python_toy`),
`languages` (python), `len(modules)` (at least two if both py files
parsed), `len(list(api_model.iter_types()))` (at least one,
`Calculator`).

Call `api_model.find_type` with the qualified name from Step 4. If you
pass `"Calculator"` only, you get `None`. Qualified names are not short
names. Compact writer and emitter use qualified names from the plan.

### Step 7 — Plan pages and list every `relative_path`

`PagePlanner().plan(api_model, site_title="Python Toy API")`. Print
every `page.relative_path`, `page.kind`, `page.order`, and
`page.page_id`.

You should see:

- `index.md` — INDEX — order 0
- `python/index.md` — LANGUAGE
- one MODULE page per module, under `python/{slug}/index.md`
- one TYPE page `python/{slug}/types/Calculator.md` for the ops module

Count `len(plan.pages)`. The orchestrator test only asserts
`page_count > 0`. You should know the exact number for your tree. If
`__init__.py` produced a module, it has a page even if it has no types.

Confirm module `relative_path` uses `_safe_slug(qualified_name)`. If you
hand-compute a different slug, stop and fix your understanding before
emitting.

### Step 8 — Emit deterministic Markdown into a temporary directory

`MarkdownSiteBuilder().emit_deterministic(api_model, plan, tmp / "md")`.
List files recursively. Every planned relative path should exist.

Open `index.md` first. It should start with:

```yaml
---
title: Python Toy API
order: 0
---
```

Then an H1, a sentence containing `python_toy`, a Languages list, and a
Modules list.

Open `python/index.md`. You should see module links.

Open the `Calculator` type page. You should see **Kind:** `class`, a
qualified name, the class docstring “Stateful calculator that tracks the
last result.”, a Properties bullet for `value`, and Members for
`__init__`, `add`, and `reset` with parameter tables.

Open the `ops` module page. You should see `add` and `divide` with their
docstrings, including `divide`’s Raises section because that text is
part of the function docstring harvested by `ast.get_docstring`.

If signatures are missing, the parser did not fill `signature`. If
parameter tables say `_None_` for `add`, the parser dropped parameters.

### Step 9 — Validate the temporary site

`MarkdownSiteValidator().validate(tmp / "md", plan)` must return `[]`.
If it does not, read each error. Missing page means emit skipped a plan
row. Broken link means slug mismatch between planner and emitter.
Missing heading means a render branch returned something without `# `.

This step is `test_deterministic_markdown_validates`. If that test
passes in pytest and your manual run fails, your paths differ.

### Step 10 — Run the real CLI with skip flags

From the repo root, invoke the Typer app the way operators do. The
package entry is `lightdocbot` if installed, or `python -m lightdocbot`
depending on your environment. Pass:

- source: `samples/python_toy`
- `--markdown-dir` to a disposable folder
- `--name python_toy`
- `--title "Python Toy API"`
- `--skip-llm`
- `--skip-html`

The CLI builds `DocJobRequest` and calls `orchestrator.run`. Rich
prints a table with job_id, status, project, languages, modules, types,
pages, markdown path, html path, message.

Expect `status` succeeded, `languages` containing `python`,
`modules` > 0, `types` > 0, `pages` matching Step 7, html cell empty,
errors absent. If status is failed, print the errors list. Do not enable
the model yet.

Compare `page_count` in the table to `len(plan.pages)` from Step 7. They
should match. If the table’s module_count is less than the number of
module pages, you are counting types versus modules; the table has both
rows.

### Step 11 — Diff CLI output against the laboratory folder

The CLI’s markdown dir should contain the same relative paths as Step 8.
`index.md` titles might differ if you omitted `--title` and settings
supplied `API Reference`. That is a useful experiment: run once without
`--title` and see `mdweb.site_title` win inside `plan_pages`.

### Step 12 — Exercise the HTTP surface on the same toy

`tests/test_api.py` already does this. Mentally replay it: `create_app`
with a container, `GET /health` returns `ok`, `GET /config` returns
`llm_mode` local, `POST /generate` with JSON
`source_root`, `markdown_dir`, `skip_html`, `skip_llm`,
`project_name: python_toy` returns `status: succeeded` and
`page_count > 0`.

Notice the HTTP schema uses strings for paths. The route resolves them
and checks `source.is_dir()`. A typo in `source_root` is HTTP 400, not
a failed job.

CLI and HTTP must not diverge on skip-llm success. If they do, the
facade is no longer the single verb.

### Step 13 — Mixed-language reminder (optional but clarifying)

`test_orchestrator_multi_language_tree` copies `ops.py` and
`Calculator.cs` into one temp root and generates skip-llm docs. Languages
should include `python` and `csharp`. Index.md should link to both
`./python/index.md` and `./csharp/index.md`. You do not need this to
finish python_toy, but it proves the planner loops languages from the
scan, not from a hardcoded Python assumption.

### Step 14 — Add HTML when MDWeb is installed

Remove `--skip-html`. Set `mdweb.cli_path` in `config/local.yaml` if
`mdweb` is not on `PATH`. Pass `--html-dir` to a disposable folder.

On success the Rich table’s html cell is a path. Open the generated
`index.html` (or whatever MDWeb emits as the home page) in a browser.
Confirm navigation reaches the Calculator page. Confirm the footer
contains `Generated by LightDocBot` if you left the default footer.

If MDWeb is missing, the job fails at render with a `FileNotFoundError`
message about `local.yaml`. Markdown from the write node should still
exist. That is the “HTML is a projection” lesson in operational form.

If MDWeb hangs, wait for the 120s timeout. Then fix the CLI, do not
raise the timeout in a hurry. Hung generators in CI are worse than hard
failures.

### Step 15 — Only then enable LLM enrichment

Start your local OpenAI-compatible server. `curl` `GET /v1/models` and
copy the real model id into `config/local.yaml` under `llm.local.model`.
Keep `base_url` at `http://127.0.0.1:8080/v1` or your actual root
ending in `/v1`. Set `disable_thinking: true` if you are serving a
Qwen-style thinking GGUF. Keep `writer_mode: compact`. Keep
`max_tokens: 512` until you have evidence you need more.

Run generate on python_toy without `--skip-llm`, still with explicit
markdown and html dirs (html still skippable). Watch logs for
`Compact writer updated {relative_path}` versus
`Compact writer skipped {relative_path}`.

Open `index.md` after the run. You should still have front matter and
an H1. You may have an extra summary sentence. Links to language and
module pages must still resolve. If the model dropped links, validation
may fail and repair may re-emit baseline plus compact again.

Compare a type page’s signature fence to the skip-llm version. They
must match except for surrounding prose. If `def add` became
`def subtract`, you have a prompt or model failure. Re-run skip-llm to
prove the parser still knows `add`.

### Step 16 — Force a compact skip and confirm the floor

Point `base_url` at a closed port, or set an absurd `model` id. Run
without skip-llm. Compact calls should warn and skip pages. The site
should still validate from the baseline. `used_llm` may be false.
Status may still succeed. That is the product working.

Do not confuse this with MDWeb missing: that fails the job at render
unless you skipped HTML.

### Step 17 — Read `write_attempts` mentally during a failed validation

You cannot see `write_attempts` in the Rich table. You infer it. First
write sets attempts to 1. Validate may repair because `1 <= max_write_retries`
(default 2). After repair, validate again. `route_after_validate` will
not loop because attempts is not `< 1`. Finalize collects leftover
errors.

If you need to see it, add a log line in `validate_markdown` temporarily,
then remove it. Do not add it as a feature without putting it on
`DocJobResult`.

### Step 18 — Stop and name the bug class

When something is wrong, name one of:

- scan miss (file not in `ProjectScanResult`)
- parse miss (symbol absent from `ApiModel`)
- merge duplicate (symbol listed twice)
- plan miss (no `PlannedPage` for a type you parsed)
- emit miss (file missing or `_Type not found._`)
- validate fail (message list)
- compact skip (log warning, baseline remains)
- compact lie (signature changed)
- deep overflow (context errors, fallback to compact)
- MDWeb fail (render exception)
- config miss (wrong model id, thinking channel empty)

This walkthrough is the rehearsal you want every teammate to perform
before changing prompts. Prompts are Step 15, not Step 1.

## 8.11 What python_toy pages should teach you

The index page teaches that project_name flows from the request into
`ApiModel.project_name` into a sentence in Markdown.

The language page teaches that `Language.PYTHON` becomes the directory
`python` and the heading `Python API`.

The ops module page teaches that free functions live with the module,
and that `divide`’s multi-line docstring including `Raises:` is
structure harvested from source, not prose invented by a model.

The Calculator page teaches that `__init__` is a constructor kind in the
model but still formatted like a function; that `value` is a property
bullet, not a member with a parameter table; that `reset` has
`**Returns:** `None`` if the annotation was parsed.

The `__init__.py` module page, if present, teaches that re-export
modules are still modules. You might choose to exclude `__init__.py`
from scanning later. Today you document them.

## 8.12 Operator guide: tuning local LLMs for doc quality

Put a real model id in `local.yaml`. Keep `base_url` at the
OpenAI-compatible root ending in `/v1`. Prefer `writer_mode: compact`
on small contexts. If overflows continue, lower `max_context_chars`
before raising ambition. Set `disable_thinking` for Qwen-style thinking
templates. Watch logs for pages skipped during enrichment; zero updates
with a smiling HTTP 200 usually means empty `content`. Use modest
`max_tokens` so completions fit beside prompts in tiny windows. When
behavior is confusing, regenerate with `--skip-llm` to freeze the
non-model half of the system.

The rest of this section unpacks that paragraph.

### 8.12.1 Model id

`config/default.yaml` uses `model: local-model` as a placeholder.
llama.cpp’s `/v1/models` returns the GGUF’s actual id. If they disagree,
you may get HTTP errors or a silent dummy. Copy the id into
`config/local.yaml`, which merges last. Do not commit that file.

### 8.12.2 Base URL shape

`normalize_openai_compatible_base_url` appends `/v1` if missing. Still
write `/v1` yourself so logs match what you curl. A URL that includes
`/chat/completions` is wrong; the client adds that path.

### 8.12.3 Temperature and max_tokens

Defaults are `temperature: 0.2` and `max_tokens: 512`. Documentation
prose should be dry. Raising temperature makes signatures drift. Raising
`max_tokens` without lowering `max_context_chars` overflows small
windows. If compact output is cut in the middle of a parameter table,
then raise `max_tokens` a little, or accept the baseline table (the
normalizer may reject a truncated page if the heading check still
passes — a truncated page with an H1 can still write; validation then
checks links). Prefer complete baseline tables over truncated “improved”
tables.

### 8.12.4 disable_thinking

`OpenAiCompatibleProvider.create_chat_model` sets
`extra_body.chat_template_kwargs.enable_thinking = False` when
`disable_thinking` is true. Qwen3-style templates otherwise spend the
completion budget on chain-of-thought and leave `content` empty.
Compact’s `_message_text` may salvage `reasoning_content`; do not rely
on that. Set the flag.

`config/local.yaml.example` already sets `disable_thinking: true` with a
comment naming Qwen3/Qwen3.5 thinking GGUFs.

### 8.12.5 writer_mode

`compact` is the default in `default.yaml` and the example local file.
`deep` needs a larger context (the example says 16k+). On a 4k 0.8B
model, deep mode will fail to create or invoke, then fall back to
compact, then perhaps skip pages. You will think deep ran. Logs say
otherwise. Read the warnings.

### 8.12.6 max_context_chars

This cap applies to symbol JSON and to the draft slice in the compact
prompt. 3500 characters is conservative for 4k models after templates.
If type JSON is truncated, the model might omit later methods. The
baseline still has them until the model overwrites the page. If you see
methods disappear after enrichment, lower this value so the model
refuses to rewrite what it cannot see — or skip LLM for type pages by
skipping LLM entirely until you have a bigger window. There is no
per-kind skip flag today.

### 8.12.7 extra_body

`LlmEndpointSettings.extra_body` is an optional dict for vendor-specific
chat options. Use it sparingly. Prefer first-class flags like
`disable_thinking` for behaviors this project already knows.

### 8.12.8 Cloud mode

`llm.mode: cloud` plus `OPENAI_API_KEY` uses
`https://api.openai.com/v1` and `gpt-4.1-mini` by default. The CLI
`--llm-mode cloud` overrides per job. Deep mode is more plausible in
cloud than on a tiny local GGUF, but compact still writes fine docs and
keeps costs and failure domains smaller. Do not switch to cloud to
avoid fixing `disable_thinking`.

### 8.12.9 Logging

`--verbose` sets DEBUG. Compact updates log at INFO:
`Compact writer updated %s`. Skips log at WARNING. Deep create failures
log WARNING and fall back. Orchestrator exceptions log `exception`.
Scan logs file counts. MDWeb logs the command at INFO.

If compact updates are zero and there are no warnings, the model
returned content identical to the draft after strip, or returned
something normalize rejected without throwing. Rejection without throw
happens when `_normalize_output` returns `None` (no heading). That path
does not increment `updated` and does not warn. If you need that
warning, it is a small patch in `enrich_site`. Until then, compare file
mtimes and contents to the skip-llm baseline.

## 8.13 Repair in practice on python_toy

You should not need repair on skip-llm python_toy. To see repair, you
would have to break a page after emit and before validate — the
pipeline does not give you a hook for that. You can still understand
the path:

1. `write_markdown` emits baseline (and maybe enriches).
2. `validate_markdown` finds errors.
3. If `write_attempts <= max_write_retries`, `repair_site` runs.
4. Compact repair re-emits baseline and enriches again.
5. Validate again.
6. Remaining errors go to finalize.

A model that strips front matter from every page will fail validate
(`Missing YAML front matter`). Compact repair re-emits baseline
(front matter restored) and asks the model again. If the model strips
again, errors remain, job fails, baseline from the repair’s first
statement may have been overwritten by the second enrichment. If the
second enrichment fails per page, those pages stay as the re-emitted
baseline. That is why local failures are per-page in compact: they
protect the floor even during repair.

Deep repair is different: it asks the agent to fix listed issues. If
the agent throws, the facade emits deterministic and stops. That
restores the floor in one shot.

## 8.14 Graph timing versus operator time

The graph is not parallel. python_toy is small: two Python files, a
handful of pages, milliseconds for parse/plan/emit. Compact enrichment
is the slow part: one HTTP round trip per page. Four to six pages times
a local model at a second or two each is the wait you feel. Deep mode
can be slower because of tool calls.

`--skip-llm` should feel instant. If skip-llm is slow, you are scanning
too much (wrong root) or MDWeb is on and slow. Skip HTML to isolate.

## 8.15 Mapping pipeline nodes to python_toy artifacts

- `scan_tree` → `ProjectScanResult` with `ops.py`, `__init__.py`
- `parse_symbols` → `ApiModel` named `python_toy`
- `build_api_model` → no new artifact
- `plan_pages` → `PagePlan` in memory
- `write_markdown` → files under markdown_dir
- `validate_markdown` → `validation_errors` list
- `render_html` → files under html_dir or None
- `finalize` → `DocJobResult`

Disk only changes at write (and repair write) and render. You can
delete html_dir and keep Markdown. You cannot delete Markdown and keep
honest HTML without regenerating.

## 8.16 Beginner checklist before changing a prompt

1. pytest `tests/test_parsers.py tests/test_markdown.py tests/test_orchestrator.py tests/test_compact_writer.py`
2. skip-llm generate on python_toy
3. open Calculator.md and confirm `value` and `reset`
4. only then edit `_COMPACT_SYSTEM` or `DOC_WRITER_SYSTEM_PROMPT`
5. re-run compact with a fake provider test
6. re-run a real local model on python_toy
7. diff against the skip-llm tree

If you edit prompts first, you will not know whether a missing method
was yours.

## 8.17 Extending generation without breaking python_toy

New heading in type pages: change `_format_type`, re-run
`test_deterministic_markdown_validates`. If you add a required heading
string, update the compact system prompt so models keep it.

New page kind: add `PageKind`, teach the planner to emit it, teach
`_render_page` to render it, teach compact `_page_context` to supply
facts, teach the validator (probably no change if it already checks
every planned path). Re-run python_toy; old kinds must remain.

New MDWeb flag: add it to `MdWebSettings` and the adapter command list.
python_toy skip-html tests must stay green.

## 8.18 Common generation failures on this sample

Failure: `source_root not found`. You passed a file path, or a relative
path from the wrong cwd. HTTP 400 versus CLI Typer exists check.

Failure: `page_count == 1` only index. Scan found no `.py` files.
Wrong root (the repo root instead of `samples/python_toy` still finds
many `.py` files — too many). If you pointed at `samples/python_toy/calculator`
you still find files. Pointing at `samples/csharp_toy` yields C# only.
Pointing at an empty temp dir yields an index and maybe no languages.

Failure: Calculator page missing. Parser missed the class, or planner
skipped types, or slug path was wrong so you looked in the wrong
folder. List `**/types/*.md`.

Failure: validation broken link to `./types/Calculator.md` from a
module page. Emitter uses `api_type.name` for the filename. If you
changed the planner to use qualified names in the path and forgot the
emitter, this is the symptom.

Failure: job failed but Markdown looks fine. Read `errors`. A leftover
validation warning you do not see in the browser (MDWeb might still
render) still fails `JobStatus`. CLI exit code 1.

Failure: empty HTML dir. skip_html, or render never ran because the
graph threw earlier, or MDWeb wrote somewhere else. Trust `result.html_dir`.

## 8.19 Expected Markdown tree after skip-llm on python_toy

After a successful skip-llm generate, a disposable markdown directory
should look conceptually like this. Exact module folder names follow
`_safe_slug` of each qualified name, so the `ops` folder is the slug of
`python_toy.calculator.ops` rather than the short word `ops`.

```text
<markdown_dir>/
  index.md
  python/
    index.md
    <slug-of-python_toy.calculator>/
      index.md
    <slug-of-python_toy.calculator.ops>/
      index.md
      types/
        Calculator.md
```

If `__init__.py` did not produce a module page in your run, you will
have one fewer directory. If you pointed the job at
`samples/python_toy/calculator` instead of `samples/python_toy`, the
`samples` heuristic in `PythonParser._module_name` still trims at
`samples`, but the scan root name used as a fallback project title
changes. Always pass `--name python_toy` during this laboratory so the
index sentence stays comparable to this chapter.

Open `python/index.md` and count bullets. That count is
`len([m for m in api_model.modules if m.language is Language.PYTHON])`.
If the language index has two bullets and you only opened `ops.py` in
your editor, the second bullet is the package `__init__.py`. That is
not a planner bug.

## 8.20 A worked compact prompt for the Calculator page

It helps to see the compact writer the way the model sees it. After
deterministic emit, `Calculator.md` is the draft. `_page_context` for
a `PageKind.TYPE` page dumps `Calculator`’s JSON, truncated to
`max_context_chars`. The human message then looks like:

```text
Improve this API reference page (type: Calculator).
Add a short summary where helpful. Keep links and front matter.

## Symbol facts
{ ... ApiType JSON for python_toy.calculator.ops.Calculator ... }

## Current Markdown
---
title: Calculator
order: <n>
---

# Calculator
...
```

The system message still says: keep YAML front matter, do not invent
APIs, keep signatures accurate, reply with the full Markdown page
only. A good completion adds a short paragraph under the H1 and
leaves the parameter tables and `def` fences intact. A bad completion
renames `add` to `plus`, drops `reset`, or wraps the page in
` ```markdown ` fences. Normalization strips fences and rejects pages
with no `# ` heading. It cannot restore a deleted method. That is why
the baseline must already contain `reset` before enrichment.

When you tune locally, keep this page as your canary. If Calculator
survives enrichment with `value`, `__init__`, `add`, and `reset`
still present, compact mode is behaving. If any of those disappear,
re-run skip-llm and treat the model as untrustworthy until you lower
`max_context_chars` or enable `disable_thinking`.

## 8.21 Operator decision tree after a failed job

Read `errors` first, then logs, then files.

If errors mention `Missing planned page`, the emitter did not write a
path the planner promised. Compare `PagePlan` relative paths to the
directory tree. Do not restart llama.cpp.

If errors mention `Broken link`, a Markdown file exists but points at
a missing `.md`. Check slug pairing. Do not raise `max_tokens`.

If errors mention `Missing YAML front matter` or `Missing heading`,
enrichment overwrote a good baseline with a bad page. Re-run skip-llm
to restore your understanding of the floor, then inspect compact
normalization. For deep mode, consider that repair may already have
tried.

If errors are empty but CLI exit code is 1, you are looking at an old
table. Re-run.

If the table says succeeded and the browser looks empty, you opened
HTML from a previous `--html-dir` or MDWeb’s index is not `index.html`
at the folder root. Follow `result.html_dir`.

If compact logs no updates and no skips, compare file contents to a
fresh skip-llm tree. Identical files mean the model echoed the draft
or normalize rejected silently. Closed-port runs should skip with
warnings instead.

If MDWeb raises `FileNotFoundError`, Markdown is still the product.
Set `cli_path` or `--skip-html`. Do not mark parsers as broken.

This tree is the operational form of Chapter 8’s layering. Every
arrow points at a file you have now read.

## 8.22 Chapter close

You now have the full construction story: `ApiModel` to `PagePlan`,
deterministic Markdown, compact and deep enrichment, validation and
repair, MDWeb HTML, and a many-step python_toy laboratory that separates
failure classes. You also have operator knobs for local models that
match `config/default.yaml` and `config/local.yaml.example`.

The back matter collects a glossary, a file index into chapters, and
practice projects so the book remains a workshop you can return to
while building your own agent. If you can complete the python_toy
walkthrough without looking at this chapter’s step list, you are ready
to add a language or a graph node without turning LightDocBot into a
prompt pile.
)
