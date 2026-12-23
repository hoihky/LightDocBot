---
title: MDWeb, Markdown Sites, and Safe Configuration
order: 8
---

# Chapter 5d — MDWeb, Markdown Site Building, and Safe Configuration

Markdown is LightDocBot’s interchange format between analysis and
publishing. MDWeb is the external program that turns a folder of
Markdown into a static HTML site. Configuration is the quiet
subsystem that decides which machine-specific paths and secrets ever
touch that pipeline. This chapter ties those three concerns together
because “docs generation” without “config hygiene” is how private
repositories leak through absolute paths and committed keys.

If you are building from scratch, treat interchange format and config
layering as day-one decisions. Themes can wait. Accidental
Machine-local absolute home-directory paths committed by accident cannot be undone by a prettier sidebar.

Keep the source tree open. The files this chapter teaches are not
abstract:

- `src/lightdocbot/core/ports/markdown.py` — emitter and validator
  ports.
- `src/lightdocbot/core/ports/mdweb.py` — HTML generation port.
- `src/lightdocbot/infrastructure/markdown/site_builder.py` — the
  class that writes MDWeb-ready pages.
- `src/lightdocbot/infrastructure/markdown/validator.py` — the class
  that checks those pages after writers finish.
- `src/lightdocbot/infrastructure/mdweb/cli_adapter.py` — the
  subprocess wrapper around the MDWeb CLI.
- `src/lightdocbot/infrastructure/config_loader.py` — merge order,
  dotenv, and path resolution.
- `src/lightdocbot/core/models/config.py` — Pydantic shapes that
  YAML must satisfy.
- `config/default.yaml` — portable committed defaults.
- `config/local.yaml.example` — the skeleton you copy, never commit
  the copy.

Chapter 5c already taught you that a language model is a network
service. This chapter teaches a sibling lesson: a static site
generator is a *process*, not a Python import, and configuration is
a *merge*, not a single file. If you finish the chapter able to
explain those two sentences with file names, you are ready for Part
3.

---

## Primer — What a static documentation site actually is

Beginners sometimes hear “static site” and picture a CMS, a React
app, or a wiki that you log into. MDWeb’s job is smaller and older.
You give it a directory of Markdown files. It writes a directory of
HTML files. There is no database. There is no login. A browser can
open `index.html` from disk. A web server can copy the folder
verbatim.

That smallness is a feature for a documentation agent. The agent’s
truth lives in Markdown. HTML is a rendering. If MDWeb is missing,
the Markdown is still a complete teaching and CI artifact. If a
theme is ugly, you change the theme without re-parsing C++. If a
link is broken, you catch it in Markdown, not after a designer
opens Chrome.

LightDocBot therefore splits three jobs that tutorials often glue
into one function:

1. **Emit** Markdown that obeys a contract.
2. **Validate** that contract against a page plan.
3. **Render** HTML with an external CLI, optionally.

Those jobs have three ports: `IMarkdownEmitter`,
`IMarkdownValidator`, and `ISiteGenerator`. Three adapters make
them real: `MarkdownSiteBuilder`, `MarkdownSiteValidator`, and
`MdWebCliAdapter`. Orchestration calls the ports. Configuration
tells the HTML adapter where the CLI lives. Privacy rules keep that
location out of git.

If you invert the split — if you generate HTML strings inside the
writer, or if you let the model invent file names the planner never
listed — you will spend the rest of the project debugging a site
that only one machine can build.

---

## 5d.1 Why Markdown is the interchange format

An interchange format is the shared dialect between two rooms that
must not share implementation. LightDocBot’s rooms agree on Markdown
with YAML front matter and relative `.md` links — not on Python
objects, and not on HTML tags.

Why not skip Markdown and emit HTML directly from `ApiModel`?
Because HTML is a rendering concern. Themes, footers, and CSS
belong to MDWeb. Signatures, parameter tables, and harvested
docstrings belong to LightDocBot. If the emitter wrote HTML, every
theme change would require a Python change, and every LLM rewrite
would have to preserve tags it does not understand.

Why not emit a JSON API dump and let a frontend consume it? You
could, and some products do. This classroom chose Markdown because
humans can read the intermediate files, git can diff them, and a
small local model can rewrite a page without learning a custom
schema. The validator can check headings and links with regular
expressions. Beginners can open `docs_out/markdown/index.md` after
`--skip-llm --skip-html` and see the product’s opinion about truth.

The interchange format is therefore a product contract. The
deterministic emitter writes it before any LLM runs. The validator
enforces it after writers finish. MDWeb consumes it last, and only
if the operator did not pass `--skip-html`.

When you pick a different static generator for your own agent —
MkDocs, Sphinx, Docusaurus, a homegrown renderer — write the
contract down first: required metadata, link shape, directory
layout. Then implement the emitter against that checklist. Do not
start with a prompt that says “write nice docs.” Nice is not a
contract.

---

## 5d.2 The MDWeb contract the agent must honor

MDWeb, as LightDocBot uses it, expects a source directory of
Markdown files. Each planned page has a stable relative path. Index
pages link downward. Module and type pages link sideways and
upward with targets a static generator can resolve without a
server-side router. YAML front matter at the top of a file carries
at least a `title` (and LightDocBot also writes `order`).

The port comments say this in fewer words. Open
`core/ports/markdown.py`:

```python
class IMarkdownEmitter(ABC):
    """Writes Markdown pages into an MDWeb-ready folder layout."""

    @abstractmethod
    def emit_scaffold(self, plan: PagePlan, output_dir: Path) -> list[Path]:
        """Create directories and placeholder pages from *plan*."""

    @abstractmethod
    def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path:
        """Write a single Markdown page relative to *output_dir*."""

    @abstractmethod
    def emit_deterministic(
        self,
        api_model: ApiModel,
        plan: PagePlan,
        output_dir: Path,
    ) -> list[Path]:
        """Generate complete Markdown without an LLM (signature-accurate baseline)."""


class IMarkdownValidator(ABC):
    """Validates generated Markdown against MDWeb conventions."""

    @abstractmethod
    def validate(self, markdown_dir: Path, plan: PagePlan) -> list[str]:
        """Return a list of validation error messages (empty means success)."""
```

Three emitter methods look redundant until you see who calls them.
`emit_deterministic` is the happy path: given an `ApiModel` and a
`PagePlan`, write a complete baseline site. `write_page` is the
narrow mutation later used by compact enrichment and by the deep
tool named `write_page`. `emit_scaffold` writes placeholders when
you have a plan but not yet a filled model; it is the “empty lots
with street names” helper.

The validator does not return a fancy report object. It returns
`list[str]`. Empty means success. Non-empty strings are what the
repair path shows to a writer or to an operator. That humility is
deliberate. A structured error type would tempt you to couple the
repair prompt to Python enums. Strings travel into logs, HTTP
results, and LLM repair instructions without extra mapping.

The HTML port is even smaller. Open `core/ports/mdweb.py`:

```python
class ISiteGenerator(ABC):
    """Invokes an external static-site generator (MDWeb)."""

    @abstractmethod
    def generate(
        self,
        source_dir: Path,
        output_dir: Path,
        *,
        title: str | None = None,
    ) -> Path:
        """Generate HTML from *source_dir* into *output_dir*; return output path."""
```

Application code never mentions `--theme` or `subprocess`. It
hands two directories and an optional title to a port. The adapter
may be ugly. The port stays calm.

If you are new to ports, reread that last paragraph. The planner
does not know MDWeb’s argv. The compact writer does not know MDWeb’s
argv. The FastAPI schema does not know MDWeb’s argv. Only
`MdWebCliAdapter` and `MdWebSettings` know. That is how you keep a
theme path from leaking into a prompt.

---

## 5d.3 YAML front matter as product law, not cosmetics

Open `site_builder.py` and look at the first helper:

```python
def _front_matter(title: str, order: int) -> str:
    return f"---\ntitle: {title}\norder: {order}\n---\n\n"
```

That is the entire metadata contract LightDocBot writes today.
Two YAML keys between triple-dashed fences, then a blank line,
then Markdown. A generated index page begins like this invented
but faithful fragment:

```markdown
---
title: Python Toy API
order: 0
---

# Python Toy API

API reference for **python_toy**.
```

The validator does not parse YAML with a library. It uses a
regular expression that insists on a `title:` line inside a
front-matter block at the start of the file:

```python
_FRONT_MATTER_RE = re.compile(
    r"^---\s*\n(?:.*\n)*?title:\s*(?P<title>.+)\n(?:.*\n)*?---\s*\n",
    re.MULTILINE,
)
```

That regex is conservative on purpose. It does not try to be a YAML
parser. It asks: did a writer (human, deterministic, or model)
preserve a titled front-matter block? If a compact rewrite drops
the fences, validation fails with
`Missing YAML front matter: python/calculator.ops/index.md`.
Repair can then re-emit the baseline.

`order` is written even though the validator does not currently
require it. MDWeb can use order to sort navigation. LightDocBot
gets order from `PagePlanner`, which increments an integer as it
walks languages, modules, and types. The emitter is not allowed to
invent a different sequence. If you later teach MDWeb extra keys
such as `description` or `draft`, add them to `_front_matter` and
teach the validator the new law in the same commit. Do not add
them only in a prompt.

Beginners often treat front matter as a blog affectation. In this
product it is a machine-readable header that a static generator
and a regex can both see. Cosmetics live in themes. Law lives in
the first three lines of every page.

---

## 5d.4 Relative links, anchors, and the site root

A static generator does not have your FastAPI router. A link like
`/api/modules/calculator` is useless in a folder of HTML files.
LightDocBot therefore writes relative Markdown links that end in
`.md`. The module formatter does it explicitly:

```python
parts.append(f"- [{api_type.name}](./types/{api_type.name}.md)")
```

The index page does it for languages and modules:

```python
for language in api_model.languages:
    lines.append(f"- [{language.value}](./{language.value}/index.md)")
# ...
lines.append(
    f"- [`{module.qualified_name}`](./{module.language.value}/"
    f"{self._safe_slug(module.qualified_name)}/index.md)"
)
```

The validator then treats every Markdown link as a potential disk
path. The link regex is small:

```python
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\((?P<target>[^)]+)\)")
```

For each target it applies a short policy:

1. Skip `http://`, `https://`, `mailto:`, and in-page `#` anchors.
2. Strip a trailing `#fragment` so `./ops.md#add` still checks
   `ops.md`.
3. Ignore non-`.md` relative targets (images, HTML, CSS).
4. Resolve the remaining path against the *page’s parent
   directory*, not against the site root. That is how `./types/X.md`
   from a module index works.
5. Reject anything that escapes the Markdown directory via `..`.
6. Reject anything that does not exist as a file.

The escape check is the privacy-adjacent cousin of broken-link
checking:

```python
linked = (path.parent / clean).resolve()
try:
    linked.relative_to(markdown_dir.resolve())
except ValueError:
    errors.append(
        f"Link escapes site root in {page.relative_path}: {target}"
    )
```

A model that writes `[secrets](../../.env)` will fail validation
even if that file exists. The site root is a sandbox for links,
not merely a folder name.

External URLs are allowed because API docs sometimes cite PEPs or
vendor manuals. The validator does not fetch them. Fetching would
turn a documentation job into a network crawl and would fail CI
offline. Offline-first products check what they own.

If you add image support later, decide whether relative `png`
targets must exist. Today the validator ignores them. That is a
conscious gap, not an accident. Document gaps. Do not let a prompt
quietly promise screenshots the emitter never writes.

---

## 5d.5 Directory layout: `PagePlanner` is the street map

The builder does not invent paths. `PagePlanner` in
`application/services/page_planner.py` decides the sitemap from an
`ApiModel`. The layout is regular enough to memorize:

```
index.md
{language}/index.md
{language}/{module-slug}/index.md
{language}/{module-slug}/types/{TypeName}.md
```

For `samples/python_toy`, language is `python` and the module
qualified name slugs with dots instead of filesystem separators.
A typical tree after `--skip-llm --skip-html` looks like this
invented-but-faithful sketch:

```
docs_out/markdown/
  index.md
  python/
    index.md
    calculator/
      index.md
    calculator.ops/
      index.md
      types/
        Calculator.md
```

The planner builds that map with incrementing `order` values and
`PageKind` tags:

```python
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
```

Language pages use `f"{language.value}/index.md"`. Module pages use
`f"{language.value}/{slug}/index.md"`. Type pages nest under
`types/{api_type.name}.md`. The slug helper is shared in spirit
with the builder:

```python
def _safe_slug(value: str) -> str:
    return (
        value.replace("::", ".")
        .replace("/", ".")
        .replace("\\", ".")
        .replace(" ", "_")
    )
```

C++ `::` and Windows `\` would otherwise create directories the
validator cannot match. Slugging is part of the contract. If the
planner slugs one way and the builder another, links break. The
two copies of `_safe_slug` in this repository are a small
duplication you should notice: planner and builder must stay
twins. A later refactor might lift the helper into `core/`, but
the lesson is the twinship, not the DRY police.

`PlannedPage` also carries `outline` and `symbol_refs`. Scaffold
emission prints the outline as a bullet list. Deterministic
emission mostly ignores outline because it already knows how to
render each `PageKind`. Deep tools see both fields when they call
`list_planned_pages`. The plan is not only a list of files. It is
the job’s map.

---

## 5d.6 `MarkdownSiteBuilder`: three ways to write a page

`MarkdownSiteBuilder` implements `IMarkdownEmitter`. It has no
settings object. It does not know where MDWeb lives. It knows how
to write UTF-8 files under an output directory.

### `write_page` is the mutation primitive

```python
def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path:
    target = output_dir / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target
```

Parents are created as needed. Encoding is always UTF-8. The
return value is the absolute-ish `Path` of the file written. Compact
enrichment calls this after a successful rewrite. The deep tool
`DocumentationToolset.write_page` calls the same method and returns
JSON to the model:

```python
def write_page(self, relative_path: str, content: str) -> str:
    path = self._emitter.write_page(self._markdown_dir, relative_path, content)
    return json.dumps({"ok": True, "path": str(path)})
```

Notice what the tool does *not* do. It does not search the disk. It
does not write outside `markdown_dir`. It does not git commit. The
emitter is the only mutation API the model is allowed to use for
pages. That is how you keep a documentation agent from becoming a
shell agent.

### `emit_scaffold` writes empty lots

```python
def emit_scaffold(self, plan: PagePlan, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for page in plan.pages:
        content = _front_matter(page.title, page.order)
        content += f"# {page.title}\n\n"
        content += "_This page will be filled by LightDocBot._\n"
        if page.outline:
            content += "\n## Outline\n\n"
            for item in page.outline:
                content += f"- {item}\n"
        written.append(self.write_page(output_dir, page.relative_path, content))
    return written
```

Scaffold pages already satisfy the validator’s heading and front
matter checks. They do not yet contain signatures. The documentation
job’s happy path does not use scaffold; it uses full deterministic
emission. Scaffold exists so you can test planning without parsing,
and so a future UI could show “pages we intend to write” before a
long job. Do not ship an empty-lot site as the product.

### `emit_deterministic` is the star method

```python
def emit_deterministic(
    self,
    api_model: ApiModel,
    plan: PagePlan,
    output_dir: Path,
) -> list[Path]:
    """Generate signature-accurate Markdown without calling an LLM."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    modules_by_qname = {m.qualified_name: m for m in api_model.modules}
    types_by_qname = {
        t.qualified_name: t for m in api_model.modules for t in m.types
    }

    for page in plan.pages:
        body = self._render_page(page, api_model, modules_by_qname, types_by_qname)
        content = _front_matter(page.title, page.order) + body
        written.append(self.write_page(output_dir, page.relative_path, content))
    return written
```

Two lookup dictionaries turn qualified names into objects. The
plan is the loop. Each page gets front matter plus a body chosen
by `page.kind`. Missing modules or types produce an honest stub
(`_Module not found._`) rather than a crash. Honesty in stubs is
part of hybrid extraction: the emitter may say “I do not have this
symbol,” but it may not invent one.

`DocumentationWriterAgent.write_site` always calls this method
first:

```python
# Always emit a deterministic baseline so the pipeline works offline.
self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)

if not use_llm:
    logger.info("Skipping LLM writer; deterministic Markdown only.")
    return False
```

That comment is specification. Offline is not a degraded demo. It
is the baseline the product guarantees.

---

## 5d.7 Rendering each `PageKind`

`_render_page` is a four-way branch on `PageKind`. Reading it is
how you learn what “signature-accurate” means in this repository.

### Index pages list languages and modules

```python
if page.kind is PageKind.INDEX:
    lines = [
        f"# {page.title}",
        "",
        f"API reference for **{api_model.project_name}**.",
        "",
        "## Languages",
        "",
    ]
    for language in api_model.languages:
        lines.append(f"- [{language.value}](./{language.value}/index.md)")
    lines.append("")
    lines.append("## Modules")
    lines.append("")
    for module in api_model.modules:
        lines.append(
            f"- [`{module.qualified_name}`](./{module.language.value}/"
            f"{self._safe_slug(module.qualified_name)}/index.md)"
        )
    return "\n".join(lines) + "\n"
```

The index does not paste every function. It is a table of
contents. Project name comes from `ApiModel`, which came from the
job or from the scanned root’s folder name. If you generate
`samples/python_toy` with `--name python_toy`, this heading
narrative will say `python_toy`.

### Language pages list that language’s modules

```python
if page.kind is PageKind.LANGUAGE and page.language is not None:
    lines = [f"# {page.language.value.title()} API", ""]
    for module in api_model.modules:
        if module.language is page.language:
            slug = self._safe_slug(module.qualified_name)
            lines.append(f"- [`{module.qualified_name}`](./{slug}/index.md)")
    return "\n".join(lines) + "\n"
```

Relative links here are `./{slug}/index.md` because the language
page already lives under `{language}/`. The index page had to
include the language segment. Link shape depends on the page’s
directory. That is why the validator resolves against
`path.parent`, not against a global table.

### Module pages use `_format_module`

```python
def _format_module(module: ApiModule) -> str:
    parts = [f"# {module.name}", ""]
    parts.append(f"**Language:** `{module.language.value}`  ")
    parts.append(f"**Qualified name:** `{module.qualified_name}`")
    parts.append("")
    if module.doc:
        parts.extend([module.doc.strip(), ""])
    if module.types:
        parts.extend(["## Types", ""])
        for api_type in module.types:
            parts.append(f"- [{api_type.name}](./types/{api_type.name}.md)")
        parts.append("")
    if module.functions:
        parts.extend(["## Functions", ""])
        for func in module.functions:
            parts.append(_format_function(func))
    return "\n".join(parts).rstrip() + "\n"
```

Free functions stay on the module page. Types get their own files
and appear as links. For `calculator.ops`, `add` and `divide` are
functions; `Calculator` is a type. Harvested docstrings are copied
verbatim. The emitter does not paraphrase them. Paraphrase is the
LLM’s later job, and even then the compact prompt is supposed to
respect facts.

### Type pages use `_format_type`

```python
def _format_type(api_type: ApiType) -> str:
    parts = [f"# {api_type.name}", ""]
    parts.append(f"**Kind:** `{api_type.kind.value}`  ")
    parts.append(f"**Qualified name:** `{api_type.qualified_name}`")
    # ... docstring, bases, properties, members ...
```

Kind comes from `SymbolKind` (`class`, `struct`, `enum`, and so
on). Bases are listed. Properties become a bullet list with
optional types and docs. Methods reuse `_format_function`, which
is why a class method and a module function share a parameter
table shape.

### Function bodies are tables, not prose

```python
def _format_params(func: ApiFunction) -> str:
    if not func.parameters:
        return "_None_"
    rows = ["| Name | Type | Default |", "|---|---|---|"]
    for param in func.parameters:
        rows.append(
            f"| `{param.name}` | `{param.type_name or ''}` | "
            f"`{param.default_value or ''}` |"
        )
    return "\n".join(rows)
```

Empty parameter lists become the Markdown italic `_None_`. Missing
types become empty table cells, not the word “Any” and not a
guess. That emptiness is honesty. A model that later writes
“always takes two floats” on `add` is enriching a table that
already said `left: float`, `right: float`. If the parser missed a
type, the table shows a blank, and a careful writer should not
fill it with fiction.

Signatures, when present, are fenced as `text`, not as Python,
because C# and C++ pages use the same helper:

```python
if func.signature:
    parts.extend([f"```text\n{func.signature}\n```", ""])
```

Fencing as `python` would lie on a `.cs` file. The interchange
format prefers boring truth.

Look at `samples/python_toy/calculator/ops.py` while you reread
these helpers. `add` has two floats. `divide` documents a
`ZeroDivisionError`. `Calculator.value` is a property.
`Calculator.add` is a method. After a deterministic run you should
be able to find each of those facts in Markdown without a model.
If you cannot, the bug is in parsing or emission, not in “the AI.”

---

## 5d.8 `MarkdownSiteValidator`: the law after the writers

The validator implements `IMarkdownValidator`. It is not a linter
for prose quality. It does not care whether a paragraph is
graceful. It cares whether the folder still looks like the planned
MDWeb site.

The method begins with a directory check, then loops planned
pages:

```python
def validate(self, markdown_dir: Path, plan: PagePlan) -> list[str]:
    errors: list[str] = []
    if not markdown_dir.is_dir():
        return [f"Markdown directory does not exist: {markdown_dir}"]

    for page in plan.pages:
        path = markdown_dir / page.relative_path
        if not path.is_file():
            errors.append(f"Missing planned page: {page.relative_path}")
            continue
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            errors.append(f"Empty page: {page.relative_path}")
            continue
        if not _FRONT_MATTER_RE.search(text):
            errors.append(f"Missing YAML front matter: {page.relative_path}")
        if "# " not in text:
            errors.append(f"Missing heading: {page.relative_path}")
        # ... link checks ...
    return errors
```

Walk the failure modes as an operator:

- **Missing directory.** Someone passed a wrong `--markdown-dir`,
  or emission never ran. There is nothing to repair except the
  path.
- **Missing planned page.** A deep writer deleted a file, or
  emission skipped a kind. Repair should recreate the path, not
  invent a new name.
- **Empty page.** A write truncated the file. The heading check
  would also fail; empty is reported first because the code
  `continue`s.
- **Missing front matter.** The most common LLM breakage. Compact
  normalization tries to prevent it; the validator is the backstop.
- **Missing heading.** A page that is only front matter or only a
  table has no `# ` substring. MDWeb still might render it, but
  LightDocBot wants a title heading in the body as well as in YAML.

Link errors accumulate without `continue`ing the whole page, so
one file can report both a missing heading and a broken link.

Unplanned extra files are currently ignored. A writer could drop
`notes.md` in the folder and validation would still pass. That is
another documented gap. If you want a closed world, add a check
that every `.md` file is in the plan. Closed worlds are stricter
for agents; open worlds are kinder to humans who add a README.
LightDocBot chose kindness to the plan, not a full inventory of
the directory. Know which kindness you chose.

The test `tests/test_markdown.py` is the classroom proof:

```python
def test_deterministic_markdown_validates(python_toy: Path, tmp_path: Path) -> None:
    scan = ProjectScanner().scan(python_toy)
    api_model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
    plan = PagePlanner().plan(api_model, site_title="Python Toy API")
    out = tmp_path / "md"
    MarkdownSiteBuilder().emit_deterministic(api_model, plan, out)
    errors = MarkdownSiteValidator().validate(out, plan)
    assert errors == []
    assert (out / "index.md").is_file()
    text = (out / "index.md").read_text(encoding="utf-8")
    assert text.startswith("---")
    assert "title:" in text
```

No LLM. No MDWeb. Scan, parse, plan, emit, validate. Empty error
list. Front matter present. If you change `_front_matter` and
forget the validator regex, this test should fail. If it does not
fail, your contract has two versions.

---

## 5d.9 Emit, validate, repair: a closed loop

Builder and validator form a loop you should copy into any agent
that emits artifacts: emit something lawful, check the law, repair
against the same law. Do not invent a second private quality rubric
inside a prompt that the validator cannot see. Writers will
optimize for the prompt; operators will trust the validator;
divergence produces “it looked fine to the model” sites.

The pipeline node `validate_markdown` in
`application/pipeline/nodes.py` is the loop in production:

```python
def validate_markdown(self, state: PipelineState) -> PipelineState:
    plan = state["page_plan"]
    markdown_dir = Path(state["markdown_dir"])
    errors = self._validator.validate(markdown_dir, plan)
    if errors:
        logger.warning("Markdown validation issues: %s", errors)
        max_retries = self._settings.agent.max_write_retries
        attempts = int(state.get("write_attempts") or 0)
        if attempts <= max_retries:
            self._writer.repair_site(
                api_model=state["api_model"],
                page_plan=plan,
                markdown_dir=markdown_dir,
                errors=errors,
            )
            errors = self._validator.validate(markdown_dir, plan)
    return {"validation_errors": errors}
```

Repair is not a vibe. Compact mode re-emits the deterministic
baseline and optionally re-enriches. Deep mode sends the error
strings into a repair instruction. If the LLM repair throws, the
writer falls back to `emit_deterministic` again:

```python
except Exception as exc:
    logger.warning("LLM repair pass failed: %s", exc)
    self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
```

The graph also has `route_after_validate`, which can send the job
back to `write_markdown` in a narrow case. Nodes already attempted
one repair inside validate. The conditional edge is a second
mechanism. Chapter 2 warned about split-brain routing. For this
chapter, learn the invariant: **HTML render is not supposed to run
on a folder the validator still hates**, except that the current
router is conservative and may proceed to `render_html` after
in-node repair. Read both `validate_markdown` and
`route_after_validate` before you change either.

`max_write_retries` lives in `AgentSettings` and in
`config/default.yaml` as `agent.max_write_retries: 2`. It is a
budget, not a wish. Infinite repair loops turn a bad prompt into a
hung worker.

---

## 5d.10 How writers are allowed to touch Markdown

The compact writer reads a draft from disk, asks the model for a
rewrite, normalizes the output, and writes only if the text
changed:

```python
path = markdown_dir / page.relative_path
if not path.is_file():
    continue
draft = path.read_text(encoding="utf-8")
# ... invoke model ...
markdown = self._normalize_output(content, draft, page)
if markdown and markdown.strip() != draft.strip():
    self._emitter.write_page(markdown_dir, page.relative_path, markdown)
```

If the file is missing, compact mode skips it rather than creating
a rogue page. Deterministic emission already created every planned
path. A missing file here means something deleted it; repair’s
re-emit is the cure.

The deep toolset exposes five tools: `list_modules`, `get_symbol`,
`list_planned_pages`, `read_page`, and `write_page`. Only the last
mutates. `read_page` refuses to wander:

```python
def read_page(self, relative_path: str) -> str:
    path = self._markdown_dir / relative_path
    if not path.is_file():
        return json.dumps({"error": f"Page not found: {relative_path}"})
    return path.read_text(encoding="utf-8")
```

There is no `run_shell` tool. There is no `read_any_file` tool.
The interchange folder is the only filesystem the narrative agent
is supposed to see, plus JSON views of `ApiModel`. That restriction
is part of the Markdown contract as much as front matter is. A
writer that can `cat` `.env` is no longer a documentation writer.

When you build your own agent, list mutations before you list
prompts. LightDocBot’s mutation list for docs is one function
long: `IMarkdownEmitter.write_page`. Everything else is read-only
or happens before the model is invited.

---

## 5d.11 `MdWebCliAdapter`: HTML is someone else’s process

MDWeb is not a Python package in this repository. It is a CLI that
LightDocBot invokes. The adapter implements `ISiteGenerator` and
lives in `infrastructure/mdweb/cli_adapter.py`. Application nodes
call `generate`. The adapter builds argv.

### Resolving the binary

```python
def _resolve_cli(self) -> Path:
    configured = Path(self._settings.cli_path)
    if configured.exists():
        return configured
    # Allow a bare command name from PATH (portable default: "mdweb").
    which = shutil.which(str(configured))
    if which:
        return Path(which)
    raise FileNotFoundError(
        "MDWeb CLI not found at "
        f"'{configured}'. Set a repo-relative path in config/local.yaml "
        "(see config/local.yaml.example), put `mdweb` on PATH, or set "
        "LIGHTDOCBOT_MDWEB_CLI."
    )
```

Three attempts, then a sentence an operator can follow. Ports do
not contain that sentence. Adapters are allowed to be opinionated
toward humans. The default `cli_path` is the bare name `mdweb`.
`config/default.yaml` says so:

```yaml
mdweb:
  # Prefer a binary on PATH, or a repo-relative path in config/local.yaml.
  # Example relative sibling checkout: ../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb
  cli_path: mdweb
  theme_path: null
  site_title: API Reference
  footer: "<p>Generated by LightDocBot</p>"
```

On a laptop that already installed MDWeb globally, PATH is enough.
On a laptop that keeps a sibling checkout of the MDWeb source,
`local.yaml` points at a Debug build. CI can set
`LIGHTDOCBOT_MDWEB_CLI`. None of those strategies belongs in
committed Python.

### Building argv

```python
command = [
    str(cli),
    "--source",
    str(source_dir.resolve()),
    "--output",
    str(output_dir.resolve()),
    "--title",
    site_title,
]
if self._settings.theme_path is not None:
    theme = Path(self._settings.theme_path)
    if theme.exists():
        command.extend(["--theme", str(theme.resolve())])
if self._settings.footer:
    command.extend(["--footer", self._settings.footer])
```

Source and output are resolved to absolute paths before they enter
argv. Relative paths would be interpreted against MDWeb’s working
directory, which is not necessarily the LightDocBot repo. Absolute
paths at the process boundary are a kindness. They are not the
same as committing absolute paths in YAML.

Theme is optional and skipped if the path does not exist. A missing
theme should not fail the whole site if MDWeb can use a built-in
default. Footer is a string, often a scrap of HTML, passed through.
`site_title` comes from the `title=` argument or from settings.

### Subprocess reality

```python
logger.info("Invoking MDWeb: %s", " ".join(command))
try:
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
except subprocess.TimeoutExpired as exc:
    raise RuntimeError(
        f"MDWeb timed out after 120s. Command: {' '.join(command)}"
    ) from exc
if completed.returncode != 0:
    detail = (completed.stderr or completed.stdout or "").strip()
    raise RuntimeError(
        f"MDWeb failed with exit code {completed.returncode}: {detail}"
    )
```

Four details beginners skip, then regret:

1. **`timeout=120`.** Hung generators hold workers forever.
   Yesterday’s “it usually returns quickly” is tomorrow’s stuck
   job. Put a timeout on every external tool the first time you
   shell out.
2. **`check=False` plus a manual raise.** You want the exit code
   and the stderr text in one `RuntimeError`, not a generic
   `CalledProcessError` that hides the command.
3. **`capture_output=True`.** Operators need stderr. You do not
   want MDWeb to print into a TTY the HTTP server does not own.
4. **`text=True`.** Decode as str so logs and exceptions stay
   readable.

`generate` also refuses a missing source directory and creates the
output directory. Failures become exceptions. The `render_html`
node does not catch them; they become a failed job. Missing MDWeb
is a loud failure, not a silent skip. Silent skip is what
`--skip-html` is for. Confusing those two will make CI look green
while HTML never appears.

The integration test skips when the binary is absent:

```python
settings = load_settings()
cli = Path(settings.mdweb.cli_path)
if not cli.exists():
    pytest.skip(f"MDWeb CLI not found at {cli}")
```

That skip is honest. A unit test that mocked `subprocess.run` could
assert argv shape without MDWeb installed. This repository chose an
integration test that produces real `index.html` when the operator
has the tool. Both styles are useful. Do not pretend a skip is a
pass in your head.

---

## 5d.12 `--skip-html` is a product feature

`DocJobRequest.skip_html` exists so Markdown-only runs are first
class. The node is blunt:

```python
def render_html(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    if request.skip_html:
        return {"html_dir": None}
    # ...
    self._site_generator.generate(markdown_dir, html_dir, title=title)
    return {"html_dir": str(html_dir)}
```

The Typer flag is `--skip-html`. The FastAPI body field is
`skip_html`. Classroom commands in earlier chapters used both
`--skip-llm` and `--skip-html` so a fresh clone can prove the
pipeline without llama.cpp and without MDWeb.

HTML generation remains skippable because MDWeb is an optional
publisher, not the source of truth. If you make HTML mandatory in
your own agent, you will block contributors who only wanted to
review Markdown diffs. If you make HTML the only output, you will
lose the interchange format that validators and models share.

Default output directories live in settings:

```yaml
output:
  markdown_dir: docs_out/markdown
  html_dir: docs_out/html
```

`.gitignore` ignores `docs_out/` entirely. Generated sites are not
source. If you commit a rendered tree “so GitHub Pages can see it,”
do that in a release job with a documented exception, not by
accident from a laptop path.

---

## 5d.13 Wiring: the composition root names the adapters

`build_container` is where ports become objects:

```python
def build_container(config_path: Path | None = None) -> AppContainer:
    settings = load_settings(config_path)
    scanner = ProjectScanner(settings.scanning)
    registry = ParserRegistry.with_defaults()
    emitter = MarkdownSiteBuilder()
    validator = MarkdownSiteValidator()
    site_generator = MdWebCliAdapter(settings.mdweb)
    llm_factory = LlmProviderFactory(settings.llm)
    # ...
```

The emitter and validator need no settings. They are pure
conventions. The site generator needs `MdWebSettings` because CLI
path, theme, title, and footer are machine and product knobs. The
scanner needs `ScanningSettings`. The LLM factory needs
`LlmSettings`. Notice the pattern: adapters that talk to the
outside world receive the slice of settings they need, not the
whole `AppSettings` blob, except where convenience wins.

`DocumentationOrchestrator` then receives the ports, not the
classes. Nodes call `self._emitter` and `self._site_generator`.
Tests can pass a fake generator that writes a marker file. That
fake is how you unit-test `render_html` without installing MDWeb.
Exercise 2.6-C in the architecture chapter asked you to feel this.
This chapter is where you see the real constructor.

Never construct `MdWebCliAdapter` inside `render_html`. Never call
`subprocess.run` there. If you do, the node has stolen the
adapter’s job, and the next theme flag will be added in two places.

---

## 5d.14 Settings shapes: YAML must fit Pydantic

`core/models/config.py` holds nested models even though the loader
lives in infrastructure. Application code can depend on
`AppSettings` without importing YAML. That split is the same
inward-dependency rule as the rest of the core.

`MdWebSettings` is small:

```python
class MdWebSettings(BaseModel):
    """How LightDocBot invokes the MDWeb CLI."""

    cli_path: Path = Path("mdweb")
    theme_path: Path | None = None
    site_title: str = "API Reference"
    footer: str | None = "<p>Generated by LightDocBot</p>"
```

`OutputSettings` is smaller:

```python
class OutputSettings(BaseModel):
    """Default output directories for Markdown and HTML."""

    markdown_dir: Path = Path("docs_out/markdown")
    html_dir: Path = Path("docs_out/html")
```

Defaults on the models match `default.yaml` closely so an empty
config still boots. If YAML is missing entirely, `load_settings`
can return `AppSettings()` and the product still has a localhost
LLM URL, a PATH-style `mdweb`, and relative output dirs.

`AgentSettings.max_write_retries` and `writer_mode` are not MDWeb
concerns, but they sit in the same YAML document. Beginners
sometimes split “docs config” from “agent config” into two files
too early. One portable default file with nested keys is easier to
merge. Split files when two teams own them, not because nesting
feels impure.

`LlmEndpointSettings.api_key` defaults to `None` and
`api_key_env` names a variable. Chapter 5c taught the key dance.
This chapter insists the same pattern for any future MDWeb token
you might add: name the env var in committed YAML, keep the secret
out of git.

---

## 5d.15 `config/default.yaml` is a public document

Read the committed default file as policy, not as a dump of
whatever worked on one laptop.

The LLM block is local-first and secret-free:

```yaml
llm:
  mode: local  # local | cloud
  temperature: 0.2
  max_tokens: 512
  local:
    base_url: http://127.0.0.1:8080/v1
    api_key: null
    api_key_env: LIGHTDOCBOT_LOCAL_API_KEY
    model: local-model
    disable_thinking: false
```

`local-model` is a placeholder. Tests later assert that a real
`local.yaml` on a developer machine does *not* still say
`local-model`. The default file is allowed to be a placeholder.
The example file tells you to replace it. Neither file contains a
home directory.

The MDWeb block prefers PATH:

```yaml
mdweb:
  cli_path: mdweb
  theme_path: null
  site_title: API Reference
  footer: "<p>Generated by LightDocBot</p>"
```

Scanning and output blocks use relative names and common exclude
directories. None of them say `/Users/`.

Comments in the file are part of the teaching surface. They tell
operators to copy `local.yaml.example`, to prefer env vars for
keys, and to keep completions short for small context windows. Do
not strip comments to look “professional.” Professionals leave
the next human a trail.

If you add a knob, add it here with a safe default, add it to the
Pydantic model with the same default, and mention it in
`local.yaml.example` only if operators commonly override it.
Three-place consistency is cheaper than a ghost setting that YAML
accepts and Python ignores — Pydantic will ignore extra keys
unless you forbid them, so be explicit in code reviews.

---

## 5d.16 `config/local.yaml.example` is the skeleton, not the secret

The example file is committed. The real `config/local.yaml` is
gitignored. The documented copy command is:

```bash
cp config/local.yaml.example config/local.yaml
```

The example’s MDWeb section is the one operators actually need:

```yaml
mdweb:
  # Repo-relative paths (resolved from the LightDocBot project root).
  cli_path: ../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb
  theme_path: ../MDWeb/themes/default
```

Those paths are relative sibling checkouts. They are not
`<HOME>/Desktop/...` style absolute paths. Runtime resolution will turn
repo-relative values into absolute paths in memory. Git never sees the
absolute form if you follow the example.

The example also sets a fake model id
`your-model-id-from-v1-models` and `disable_thinking: true` with a
comment about Qwen3 GGUFs. That is operator lore that does not
belong in portable defaults. Defaults stay conservative.
Examples stay helpful.

Never reverse-copy a working `local.yaml` into `default.yaml`
“so the team has it.” You will commit a model id that exists on
one GPU box and an MDWeb path that exists on one disk layout.
The merge system exists so you do not need that shortcut.

---

## 5d.17 `load_settings`: merge order is architecture

Open `infrastructure/config_loader.py` and treat the docstring as
law:

```python
def load_settings(config_path: Path | None = None) -> AppSettings:
    """Load settings from default.yaml, then local.yaml, then optional override path.

    Also loads ``.env`` from the project root if present (never committed).
    """
```

The body is more precise than the first sentence of the docstring.
The comment is the specification the rest of the book quotes:

```python
root = project_root()
load_dotenv(root / ".env", override=False)

# Merge order (later wins): default → optional --config → local → env.
# local.yaml stays last among files so machine secrets/paths are never
# overwritten by a committed or shared config file.
raw = _load_yaml(default_config_path())
if config_path is not None:
    raw = _deep_merge(raw, _load_yaml(Path(config_path)))
raw = _deep_merge(raw, _load_yaml(local_config_path()))

raw = _apply_env_overrides(raw)
if not raw:
    return AppSettings()

settings = AppSettings.model_validate(raw)
return _resolve_settings_paths(settings, root=root)
```

Write that order on a sticky note:

1. **`config/default.yaml`** — portable, committed.
2. **Optional `--config` / `-c` file** — shared experiment or team
   overlay, merged *before* local.
3. **`config/local.yaml`** — gitignored, last among files.
4. **Environment overlays** — `LIGHTDOCBOT_*` and cleaned empty
   keys.
5. **Pydantic validation** — dict becomes `AppSettings`.
6. **Path resolution** — relative paths against project root;
   bare command names left for PATH.

If you invert (1) and (3), operators chase ghosts: they edit
`local.yaml`, restart, and still talk to `local-model` because
defaults loaded later. If you merge `--config` after `local.yaml`,
a shared experiment file clobbers a laptop’s MDWeb path and HTML
generation breaks only on that laptop, which is the worst kind of
break. LightDocBot’s order is a product decision. Read it twice.

`project_root()` finds the repo by walking from
`config_loader.py` up to a directory that contains
`pyproject.toml`. If you relocate the file, update `parents[3]`
or the fallback to `cwd`. Tests assert `project_root() ==
repo_root`.

`_load_yaml` returns `{}` for a missing file. Missing
`local.yaml` is normal on a fresh clone. Missing `default.yaml`
is strange but should not crash before Pydantic defaults apply.
A YAML file whose root is a list, not a mapping, raises
`ValueError`. That is nicer than a confusing merge later.

Typer’s `generate` and `serve` both pass `--config` into
`build_container(config)`, which passes it here. A request object
also stores `config_path` for traceability, but the container is
built once per CLI invocation. Changing `local.yaml` on disk does
not affect an already running `serve` process. Restart the server.
This surprise belongs in the operator manual, so here it is.

---

## 5d.18 Deep merge is why nested YAML is livable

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

Walk a concrete merge. `default.yaml` says:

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

Your gitignored `local.yaml` might say:

```yaml
llm:
  local:
    model: qwen3-0.8b
    disable_thinking: true
mdweb:
  cli_path: ../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb
```

After deep merge, mode is still `local`, `max_tokens` is still
512, the model id is now the machine’s real id, thinking is
disabled, and MDWeb points at a sibling checkout. A *shallow*
merge that replaced the entire `llm` object would have dropped
`base_url` and `max_tokens`. Operators would then wonder why the
client lost its URL when they “only changed the model name.”

Lists are not deep-merged. If overlay sets
`scanning.include_extensions`, the whole list replaces the default
list. That is the usual YAML overlay surprise. If you want to
*add* `.rs` without restating `.py`, you would need a custom
combiner. LightDocBot does not have one. Document list
replacement when you teach scanning in Chapter 7.

Non-dict values in overlay always win, including `null`. Setting
`theme_path: null` in local YAML clears a default theme. Setting
`api_key: null` is the committed policy.

---

## 5d.19 Path resolution and the special case of `mdweb`

After Pydantic validation, `_resolve_settings_paths` rewrites a
few fields:

```python
def _resolve_settings_paths(settings: AppSettings, *, root: Path) -> AppSettings:
    mdweb = settings.mdweb.model_copy(
        update={
            "cli_path": _resolve_path(settings.mdweb.cli_path, root=root) or Path("mdweb"),
            "theme_path": _resolve_path(settings.mdweb.theme_path, root=root),
        }
    )
    output = settings.output.model_copy(
        update={
            "markdown_dir": _resolve_path(settings.output.markdown_dir, root=root)
            or settings.output.markdown_dir,
            "html_dir": _resolve_path(settings.output.html_dir, root=root)
            or settings.output.html_dir,
        }
    )
    return settings.model_copy(update={"mdweb": mdweb, "output": output})
```

`_resolve_path` is the interesting function:

```python
def _resolve_path(value: Path | str | None, *, root: Path) -> Path | None:
    if value is None:
        return None
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    # Prefer PATH-style bare command names (e.g. "mdweb") without resolving.
    if path.parent == Path(".") and path.suffix == "" and "/" not in str(value) and "\\" not in str(value):
        return path
    return (root / path).resolve()
```

Four cases:

1. **`None`** stays `None` (optional theme).
2. **Absolute paths** stay absolute. They may exist at runtime
   after a previous resolve, or an operator may have put one in
   gitignored `local.yaml`. They must not appear in committed
   files.
3. **Bare names** such as `mdweb` stay unresolved so
   `shutil.which` can search PATH. If the loader eagerly did
   `(root / "mdweb").resolve()`, it would look for a file named
   `mdweb` inside the repo and fail on machines that installed the
   CLI globally.
4. **Relative paths with a slash**, such as `../MDWeb/.../mdweb`,
   resolve against the project root, not against the process
   working directory. You can invoke the CLI from any cwd.

`expanduser()` means `~/tools/mdweb` works in local YAML. Home
shortcuts are for private files. Do not put them in
`default.yaml`.

`tests/test_config_loader.py` checks the relative MDWeb example
end to end on a machine that has `local.yaml`:

```python
def test_load_settings_merges_local_relative_mdweb(repo_root: Path) -> None:
    settings = load_settings()
    assert project_root() == repo_root
    cli = Path(settings.mdweb.cli_path)
    assert cli.is_absolute()
    assert cli.name == "mdweb"
    assert "MDWeb" in cli.parts
    assert settings.llm.local.model != "local-model"
```

After resolution the path is absolute and still named `mdweb`.
The model id is no longer the placeholder. This test is
environment-sensitive: a fresh clone without `local.yaml` would
keep `cli_path` as `mdweb` and `model` as `local-model`. The test
assumes the author’s machine layout. That is a real tension in
config tests. You may later split “example file is relative” from
“my laptop’s local.yaml resolves.” The example-file test already
stands alone:

```python
def test_local_yaml_example_is_relative(repo_root: Path) -> None:
    text = (repo_root / "config" / "local.yaml.example").read_text(encoding="utf-8")
    assert "/Users/" not in text
    assert "../MDWeb/" in text
```

That test is portable. Guard examples with portable tests. Guard
laptops with optional tests or skips.

---

## 5d.20 Environment overlays, dotenv, and CI

`_apply_env_overrides` copies a small allowlist from `os.environ`
into the merged dict:

```python
if os.environ.get("LIGHTDOCBOT_LLM_BASE_URL"):
    local["base_url"] = os.environ["LIGHTDOCBOT_LLM_BASE_URL"]
if os.environ.get("LIGHTDOCBOT_LLM_MODEL"):
    local["model"] = os.environ["LIGHTDOCBOT_LLM_MODEL"]
if os.environ.get("LIGHTDOCBOT_MDWEB_CLI"):
    mdweb["cli_path"] = os.environ["LIGHTDOCBOT_MDWEB_CLI"]
if os.environ.get("LIGHTDOCBOT_MDWEB_THEME"):
    mdweb["theme_path"] = os.environ["LIGHTDOCBOT_MDWEB_THEME"]
```

It is not `dict(os.environ)`. A stray `MODEL=hello` in the shell
does not silently retarget the agent. Allowlists are part of
privacy: you do not ingest every secret in the process environment
into a settings object that might later be logged.

Empty-string keys in YAML are scrubbed:

```python
for endpoint in (local, cloud):
    if endpoint.get("api_key") in ("", "null", "None"):
        endpoint["api_key"] = None
```

YAML `null`, the string `"null"`, and `""` all become Python
`None` so Pydantic and the LLM provider treat them as “look at
`api_key_env`.”

`.env.example` documents the same names, mostly commented:

```
# LIGHTDOCBOT_LLM_BASE_URL=http://127.0.0.1:8080/v1
# LIGHTDOCBOT_LLM_MODEL=local-model
# LIGHTDOCBOT_MDWEB_CLI=../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb
# LIGHTDOCBOT_MDWEB_THEME=../MDWeb/themes/default
```

`load_dotenv(root / ".env", override=False)` runs first. Already
exported shell variables win over `.env`. CI that injects
`LIGHTDOCBOT_MDWEB_CLI` should not be clobbered by a developer’s
file accidentally copied onto a runner. `override=False` is the
correct default for production-like runs.

Exercise for the sticky note: predict the merged `llm.local.model`
after default `local-model`, a `--config` file with
`model: experiment`, `local.yaml` with `model: mine`, and env
`LIGHTDOCBOT_LLM_MODEL=from-ci`. Check against the loader. The
env overlay wins. Local would have won among files.

---

## 5d.21 Privacy: convention, gitignore, and tests

Privacy rules in this chapter are not a legal appendix. They are
engineering constraints on what may enter the repository.

**Do not commit absolute home-directory paths.** They leak user
names, folder layouts, and sometimes company names. They also
break every other machine.

**Do not commit real API keys.** Keep `api_key: null` and name
`api_key_env`. Prefer `.env` over YAML even for dummy local keys,
because YAML is what people screenshot.

**Do not commit `local.yaml` or `.env`.** `.gitignore` already
lists them:

```
# Secrets & machine-local config (never commit)
.env
.env.*
!.env.example
config/local.yaml
config/*.local.yaml
```

The negation `!.env.example` is easy to drop in a careless copy of
someone else’s gitignore. Without it, the example file itself would
be ignored and newcomers would have no template.

**Do not commit `docs_out/`.** Generated Markdown can contain
internal API names from a private tree you scanned. HTML can too.
The ignore rule is `# Generated docs` / `docs_out/`.

**Absolute paths may exist after runtime resolution.** The process
must open real files. Memory may hold resolved absolute paths at runtime.
Git must not. The distinction is the whole policy.

Tests enforce the committed side:

```python
def test_default_config_has_no_absolute_user_paths(repo_root: Path) -> None:
    text = (repo_root / "config" / "default.yaml").read_text(encoding="utf-8")
    assert "/Users/" not in text
    assert "Desktop/" not in text
    assert "api_key: local-unused" not in text
    assert "9931" not in text
```

Those last two assertions are fossils of a real incident: a
placeholder key and a port that once leaked into a committed file.
Leaving the assertions is cheaper than writing a blog post about
the incident. When you add privacy tests, keep a comment or a
weird string that documents the scar.

The Markdown validator’s “link escapes site root” check is the
runtime cousin of this policy. Config privacy keeps secrets out of
git. Link sandboxing keeps the writer inside the site. Neither
replaces the other.

If you log `AppSettings`, redact keys. If you print MDWeb argv at
INFO, that is acceptable because it contains paths the operator
already configured, not cloud secrets. If you ever add an
authorization header to MDWeb, do not log it. Review log lines the
way you review YAML.

---

## 5d.22 What the CLI and HTTP surfaces pass through

Typer `generate` lets a human override output directories and
skip flags without editing YAML:

```python
markdown_dir: Optional[Path] = typer.Option(
    None, "--markdown-dir", "-m", help="Output directory for Markdown"
)
html_dir: Optional[Path] = typer.Option(
    None, "--html-dir", "-o", help="Output directory for HTML"
)
skip_html: bool = typer.Option(False, "--skip-html", help="Only write Markdown")
config: Optional[Path] = typer.Option(
    None, "--config", "-c", help="Path to YAML config (default: config/default.yaml)"
)
```

`--title` becomes `site_title` on the request, which the planner
and the HTML renderer both consult. `--config` rebuilds the
container. Request-level `markdown_dir` does not rewrite
`settings.output`; the write node chooses
`request.markdown_dir or self._settings.output.markdown_dir`.
Layering again: settings are defaults, the request is the per-job
overlay. That overlay is *not* implemented inside `load_settings`.
It is implemented in nodes. Keep those two overlay systems
straight. One is process configuration. One is job parameters.

FastAPI’s `GenerateRequest` mirrors the same fields as strings.
HTTP clients send JSON paths. The API layer resolves them. The
orchestrator still sees `DocJobRequest`. Chapter 3 taught that
translation. This chapter only needs you to notice that MDWeb
title and skip flags are job-scoped, while `cli_path` is
process-scoped. You do not pass a different MDWeb binary per HTTP
request in v1. If you need that, you have a new product.

---

## 5d.23 Common mistakes (and the files that contradict them)

**Mistake: emit HTML in the writer.** Contradicted by
`ISiteGenerator` and `MdWebCliAdapter`. The writer speaks Markdown.

**Mistake: let the model invent file names.** Contradicted by
`PagePlanner` plus validator “Missing planned page.” Extra files
may currently slip through; planned files may not go missing.

**Mistake: call `subprocess.run` in a graph node.** Contradicted by
`render_html`, which calls a port.

**Mistake: commit `local.yaml` so onboarding is faster.**
Contradicted by `.gitignore` and `local.yaml.example`. Onboarding
is a copy command, not a secret.

**Mistake: put an absolute MDWeb binary path in `default.yaml`.**
Contradicted by `test_default_config_has_no_absolute_user_paths`.

**Mistake: resolve the string `mdweb` against the repo root.**
Contradicted by `_resolve_path`’s bare-name special case and by
`_resolve_cli`’s `shutil.which`.

**Mistake: merge `local.yaml` before `--config`.** Contradicted by
the comment in `load_settings`. Shared experiments must not erase
laptop paths.

**Mistake: `timeout` omitted on `subprocess.run`.** Contradicted by
the 120 second budget and the `TimeoutExpired` handler.

**Mistake: treat validator errors as model poetry critique.** The
validator does not grade prose. If it complains, a file is missing,
empty, untitled, headingless, or badly linked.

**Mistake: assume `--skip-html` is a failure.** It is a successful
Markdown job. `html_dir` is `None` on purpose.

**Mistake: change `local.yaml` and expect a running `serve` to
notice.** `load_settings` runs at container build. Restart.

**Mistake: log `.env` contents in verbose mode.** Nothing in this
chapter’s adapters does that. Do not be the commit that starts.

---

## 5d.24 Building your own generator adapter from scratch

Suppose you do not want MDWeb. You want MkDocs, or a folder of
plain HTML you write yourself. The invention order this book
recommends does not change.

1. Write the interchange contract: front matter keys, link shape,
   directory layout.
2. Implement `IMarkdownEmitter` against that contract.
3. Implement `IMarkdownValidator` against the same contract.
4. Keep `ISiteGenerator.generate(source, output, title=...)`.
5. Put argv, Docker, or an in-process renderer behind the adapter.
6. Add settings fields for binary path and theme.
7. Keep defaults portable; put machine paths in gitignored overlay.
8. Give the subprocess a timeout.
9. Make HTML skippable.
10. Add a test that emits and validates without the generator, and
    an integration test that skips if the generator is missing.

An invented adapter that still honors the port might look like
this:

```python
# invented_mkdocs_adapter.py — teaching sketch, not in this repo
class MkDocsAdapter(ISiteGenerator):
    def __init__(self, settings: MdWebSettings) -> None:
        self._settings = settings

    def generate(self, source_dir: Path, output_dir: Path, *, title: str | None = None) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        command = [
            "mkdocs",
            "build",
            "--site-dir",
            str(output_dir.resolve()),
        ]
        completed = subprocess.run(command, cwd=source_dir, timeout=120, capture_output=True, text=True)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr)
        return output_dir.resolve()
```

You would still need a contract the emitter understands (MkDocs
wants `mkdocs.yml` and a `docs/` folder). The sketch is here to
show that `ISiteGenerator` does not secretly mean “MDWeb.” It means
“turn this Markdown directory into HTML over there.” MDWeb is the
classroom’s choice. The port is the lesson.

---

## 5d.25 A worked operator story

You clone LightDocBot. You copy the example config. You do not
install MDWeb yet. You run:

```bash
cp config/local.yaml.example config/local.yaml
# edit llm.local.model later; leave mdweb paths or comment them
python -m lightdocbot generate samples/python_toy --skip-llm --skip-html
```

`load_settings` merges defaults, then your local file. PATH may
not contain `mdweb`. That is fine because you skipped HTML.
`MarkdownSiteBuilder.emit_deterministic` writes `docs_out/markdown`
(or your `--markdown-dir`). `MarkdownSiteValidator.validate`
returns `[]`. `render_html` stores `html_dir=None`. The Rich table
shows a succeeded job with an empty HTML field.

You open `docs_out/markdown/index.md`. You see front matter, a
languages list, and module links. You open the `Calculator` type
page. You see `value`, `add`, `reset`. You have not used a model.
You have not used MDWeb. You have used the interchange format.

Next you install or build MDWeb. You set `mdweb.cli_path` to a
repo-relative Debug binary as the example shows. You drop
`--skip-html`. `MdWebCliAdapter._resolve_cli` finds the file
because `Path.exists()` succeeds on the resolved absolute path.
Argv includes `--source` and `--output` as absolutes. One hundred
twenty seconds later you have `docs_out/html` and at least one
`.html` file, which is what `test_mdweb_generate_html` asserts.

If the binary is missing, you do not get a quiet Markdown-only
success. You get `FileNotFoundError` mentioning `local.yaml` and
`LIGHTDOCBOT_MDWEB_CLI`. That loudness is kindness. You then
either install the tool or pass `--skip-html` on purpose.

If you next enable the LLM, Chapter 5c’s adapter talks to
llama.cpp. Compact enrichment may rewrite pages. Validation runs
again. If the model drops front matter, repair re-emits. HTML
render still sees a lawful folder, or the job fails with
validation strings in `DocJobResult.errors`.

That story is the chapter in operational order. Files you touched:
example YAML, maybe `.env`, Markdown out, maybe HTML out, never
`default.yaml` with a home path.

---

## 5d.26 Misconceptions this chapter exists to retire

**“Markdown is just for humans.”** Here it is a machine contract
with a regex and a planner.

**“The model should pick the sitemap.”** The planner picks it.
The model fills prose inside planned files.

**“Validation is optional if the model is strong.”** Strong models
still drop fences. Validation is cheap. Regeneration is cheaper
than a broken site.

**“Static generators belong in pip dependencies.”** They can, but
this product treats MDWeb as an operator-installed CLI so Python
packaging does not swallow a .NET tool. The adapter pattern makes
that choice reversible.

**“Config is a startup detail, not architecture.”** Merge order
decides which machine wins. That is architecture. Ghost URLs are
design bugs.

**“gitignore is enough privacy.”** gitignore plus tests plus
allowlisted env overlays plus no keys in YAML. Defense in layers,
like the rest of the agent.

**“I should dump `os.environ` into settings.”** You should not.
Allowlist the names you document in `.env.example`.

**“Relative links are a style choice.”** They are how a folder of
HTML works without a router. Absolute site URLs belong to
publishers, not to the emitter.

---

## Exercises

Exercise 5d-A. Open `samples/python_toy/calculator/ops.py` and
write the relative path you expect for the `Calculator` type page
using the planner rules in this chapter. Then run a deterministic
generate (or read `test_markdown.py`) and check. If you missed
`python/` or `types/`, reread section 5d.5.

Exercise 5d-B. Copy a generated `index.md`, delete the front
matter, and run `MarkdownSiteValidator().validate` in a tiny
Python shell against the existing plan. Confirm the error string
contains `Missing YAML front matter`. Restore the file.

Exercise 5d-C. Predict argv for `MdWebCliAdapter.generate` when
`theme_path` is `None`, footer is the default HTML snippet, and
title is `"Python Toy API"`. Check against `cli_adapter.py`. You
should see `--source`, `--output`, `--title`, `--footer`, and no
`--theme`.

Exercise 5d-D. On paper, merge default `cli_path: mdweb` with
example `cli_path: ../MDWeb/.../mdweb`. Then apply
`_resolve_path` with a fake `root=/repo`. What is the in-memory
path? Why is it absolute when the YAML was relative?

Exercise 5d-E. Explain in four sentences why `--config` merges
before `local.yaml`. Give a failure story where the opposite order
hurts.

Exercise 5d-F. Add, in a sketch only, a validator check that
rejects relative links to `.env`. Would the current escape check
already catch `../../.env`? Would it catch `./.env` inside the
site folder? Decide whether that file, if present, is a docs
problem or a packaging problem.

Exercise 5d-G. Sketch `FakeSiteGenerator` with `generate` writing
`output_dir / "marker.txt"`. Where would you inject it? (Hint:
`build_container` or a test constructor for `PipelineNodes`.)

Exercise 5d-H. Find every `subprocess.run` in `src/`. There should
be one production call in the MDWeb adapter. If you find another,
ask whether it has a timeout.

Exercise 5d-I. Read `_FRONT_MATTER_RE` and `_front_matter` side by
side. Invent a front-matter variant the emitter could write that
the regex would reject. Then decide whether to loosen the regex or
tighten the emitter. Write one sentence defending the choice.

Exercise 5d-J. Tell a rubber duck why `cli_path: mdweb` must not
be resolved as `project_root / "mdweb"`. If the duck is convinced,
you understand PATH versus repo-relative paths.

---

## What you should be able to explain now

You should be able to name the interchange format and list its
laws: YAML `title`, a heading, planned relative paths, relative
`.md` links that stay inside the site root.

You should be able to point at `MarkdownSiteBuilder` and say which
method is the baseline, which is the mutation primitive, and which
is the empty-lot helper.

You should be able to point at `MarkdownSiteValidator` and recite
the error strings it can produce.

You should be able to describe MDWeb as a subprocess with a
timeout, a PATH lookup, and an optional skip.

You should be able to write the merge order from memory:
default → `--config` → local.yaml → env, then Pydantic, then path
resolution with a bare-name exception.

You should be able to explain why `local.yaml` is gitignored, why
`local.yaml.example` exists, why tests forbid `/Users/` in
defaults, and why absolute paths are legal in memory.

You should be able to tell a teammate why Markdown is validated
before HTML, why the CLI stays thin, and why a missing MDWeb
binary is a loud error rather than a silent skip.

When you can do that, you have finished Part 2. Part 3 returns to
design: the pattern catalog, the parser mechanisms that feed
`ApiModel`, and a full generation walkthrough on
`samples/python_toy`. The interchange format you learned here is
the artifact that walkthrough will open on disk.

If you are building from scratch this week, do not start with a
theme. Start with `_front_matter`, a validator regex, a
gitignored overlay, and a subprocess timeout. Those four decisions
survive every fashion in site generators. MDWeb is the classroom’s
publisher. The contract is yours to keep.
)
