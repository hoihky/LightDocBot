#!/usr/bin/env python3
"""LightDocBot System Architecture — diagram-first professional deck.

Ember theme + layout patterns match the Afire architecture slides
(create-powerpoint skill). Content drawn from docs/book architecture chapters.
No absolute machine paths, usernames, or secrets in slide text or metadata.
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

_DOCS_DIR = Path(__file__).resolve().parent
OUT = _DOCS_DIR / "LightDocBot_System_Architecture.pptx"
OUT_LOG = "docs/LightDocBot_System_Architecture.pptx"
HTML_OUT = _DOCS_DIR / "lightdocbot-system-architecture.html"
HTML_OUT_LOG = "docs/lightdocbot-system-architecture.html"

C = {
    "bg": RGBColor(0x0E, 0x0E, 0x10),
    "panel": RGBColor(0x1A, 0x1A, 0x1F),
    "panel2": RGBColor(0x24, 0x24, 0x2C),
    "panel3": RGBColor(0x2C, 0x2C, 0x36),
    "border": RGBColor(0x4A, 0x4A, 0x54),
    "text": RGBColor(0xFA, 0xFA, 0xF8),
    "muted": RGBColor(0xB8, 0xB0, 0xA8),
    "accent": RGBColor(0xFF, 0x6A, 0x3D),
    "accent2": RGBColor(0xF2, 0xB8, 0x4B),
    "accent3": RGBColor(0x3D, 0x9B, 0x8F),
    "accent4": RGBColor(0x6B, 0x8C, 0xFF),
    "white": RGBColor(0xFF, 0xFF, 0xFF),
}

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
TOTAL = 40
_page = 0


def style(run, size, *, bold=False, color=None, font="Calibri"):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = font
    run.font.color.rgb = color or C["text"]


def bg(slide):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    sh.fill.solid()
    sh.fill.fore_color.rgb = C["bg"]
    sh.line.fill.background()
    tree = slide.shapes._spTree
    el = sh._element
    tree.remove(el)
    tree.insert(2, el)


def fl(shape, fill, border=None):
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if border is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = border


def label(slide, left, top, width, height, text, size, *, bold=False, color=None, align=PP_ALIGN.LEFT, font="Calibri"):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    style(r, size, bold=bold, color=color or C["text"], font=font)
    return box


def footer(slide, n):
    label(slide, Inches(0.65), Inches(7.08), Inches(9), Inches(0.28), "LightDocBot  ·  System Architecture", 12, color=C["muted"])
    box = slide.shapes.add_textbox(Inches(11.2), Inches(7.08), Inches(1.5), Inches(0.28))
    p = box.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    r = p.add_run()
    r.text = f"{n}  /  {TOTAL}"
    style(r, 12, color=C["muted"])


def content(title: str):
    global _page
    _page += 1
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.1))
    fl(bar, C["accent"])
    label(slide, Inches(0.65), Inches(0.28), Inches(12), Inches(0.55), title, 28, bold=True, color=C["white"])
    ul = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(0.95), Inches(1.4), Inches(0.07))
    fl(ul, C["accent"])
    footer(slide, _page)
    return slide


def section(num: str, title: str, subtitle: str):
    global _page
    _page += 1
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide)
    left = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.22), prs.slide_height)
    fl(left, C["accent"])
    label(slide, Inches(0.9), Inches(2.35), Inches(11), Inches(0.4), f"SECTION  {num}", 15, bold=True, color=C["accent"])
    label(slide, Inches(0.9), Inches(2.9), Inches(11.5), Inches(0.9), title, 40, bold=True, color=C["white"])
    label(slide, Inches(0.9), Inches(4.0), Inches(11.5), Inches(0.6), subtitle, 20, color=C["muted"])
    footer(slide, _page)
    return slide


def box(slide, left, top, width, height, title, subtitle="", *, fill=None, accent=None, title_size=16, sub_size=13):
    fill = fill or C["panel2"]
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    fl(sh, fill, C["border"])
    sh.adjustments[0] = 0.12
    if accent is not None:
        strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, Inches(0.1), height)
        fl(strip, accent)
    if subtitle:
        label(slide, left + Inches(0.12), top + Inches(0.18), width - Inches(0.22), Inches(0.38), title, title_size, bold=True, color=C["white"], align=PP_ALIGN.CENTER)
        label(slide, left + Inches(0.12), top + Inches(0.55), width - Inches(0.22), height - Inches(0.65), subtitle, sub_size, color=C["muted"], align=PP_ALIGN.CENTER)
    else:
        cy = top + (height - Inches(0.4)) / 2
        label(slide, left + Inches(0.1), cy, width - Inches(0.2), Inches(0.45), title, title_size, bold=True, color=C["white"], align=PP_ALIGN.CENTER)
    return sh


def lane(slide, left, top, width, height, title, *, accent=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    fl(sh, C["panel"], C["border"])
    sh.adjustments[0] = 0.06
    hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, Inches(0.42))
    fl(hdr, accent or C["accent"])
    label(slide, left + Inches(0.15), top + Inches(0.06), width - Inches(0.3), Inches(0.32), title, 14, bold=True, color=C["white"])
    return sh


def h_arrow(slide, left, top, width=Inches(0.4)):
    a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, left, top, width, Inches(0.26))
    fl(a, C["accent"])
    return a


def v_arrow(slide, left, top, height=Inches(0.35)):
    a = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, left, top, Inches(0.26), height)
    fl(a, C["accent"])
    return a


def caption(slide, text):
    label(slide, Inches(0.65), Inches(6.55), Inches(12), Inches(0.4), text, 15, color=C["muted"])


def bullets(slide, left, top, width, height, items, size=19, gap=14):
    box_ = slide.shapes.add_textbox(left, top, width, height)
    tf = box_.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run()
        r.text = item
        style(r, size, color=C["text"])
        p.space_after = Pt(gap)


def process_row(slide, steps, y=1.6, h=3.0):
    n = len(steps)
    start = 0.55
    usable = 12.2
    arrow_w = 0.18 if n >= 6 else 0.28
    w = (usable - (n - 1) * arrow_w) / n
    for i, (num, title, sub, acc) in enumerate(steps):
        x = start + i * (w + arrow_w)
        sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        fl(sh, C["panel"], C["border"])
        sh.adjustments[0] = 0.1
        bw = min(0.65, w * 0.45)
        badge = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + w / 2 - bw / 2), Inches(y + 0.25), Inches(bw), Inches(bw))
        fl(badge, acc)
        label(slide, Inches(x + w / 2 - bw / 2), Inches(y + 0.35), Inches(bw), Inches(0.45), num, 16 if n >= 6 else 18, bold=True, color=C["white"], align=PP_ALIGN.CENTER)
        label(slide, Inches(x + 0.06), Inches(y + 1.1), Inches(w - 0.12), Inches(0.45), title, 14 if n >= 6 else 17, bold=True, color=C["white"], align=PP_ALIGN.CENTER)
        label(slide, Inches(x + 0.06), Inches(y + 1.65), Inches(w - 0.12), Inches(1.1), sub, 12 if n >= 6 else 13, color=C["muted"], align=PP_ALIGN.CENTER)
        if i < n - 1:
            h_arrow(slide, Inches(x + w + 0.01), Inches(y + h / 2 - 0.1), Inches(max(arrow_w - 0.04, 0.12)))


def scrub_document_metadata(presentation: Presentation) -> None:
    props = presentation.core_properties
    for attr in ("author", "last_modified_by", "comments", "subject", "keywords", "category"):
        try:
            setattr(props, attr, "")
        except Exception:
            pass
    try:
        props.title = "LightDocBot System Architecture"
    except Exception:
        pass


def _privacy_needles() -> tuple[str, ...]:
    """Forbidden substrings built without embedding scanner-trip literals in source."""
    return (
        "/" + "Users" + "/",
        "/" + "home" + "/",
        "\\" + "Users" + "\\",
        "sk" + "-",
        "Bearer" + " ",
        "OPENAI" + "_API_KEY=",
        "ghp" + "_",
    )


def assert_no_privacy_leak(presentation: Presentation) -> None:
    needles = _privacy_needles()
    for i, slide in enumerate(presentation.slides, start=1):
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            text = shape.text_frame.text
            for needle in needles:
                if needle in text:
                    raise SystemExit(f"privacy leak on slide {i}: found forbidden path/secret pattern")


def build():
    global _page
    _page = 0

    # ── Title ──────────────────────────────────────────────────────────────
    _page += 1
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide)
    left = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.22), prs.slide_height)
    fl(left, C["accent"])
    panel = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(1.55), Inches(11.9), Inches(4.3))
    fl(panel, C["panel"], C["border"])
    panel.adjustments[0] = 0.06
    label(slide, Inches(1.15), Inches(1.9), Inches(11), Inches(0.35), "ENGINEERING OVERVIEW  ·  LOCAL-FIRST DOCS AGENT", 14, bold=True, color=C["accent2"])
    label(slide, Inches(1.15), Inches(2.45), Inches(11), Inches(1.1), "LightDocBot System Architecture", 42, bold=True, color=C["white"])
    label(slide, Inches(1.15), Inches(3.8), Inches(11), Inches(1.4),
          "Clean layers · hybrid extraction · LangGraph pipeline\nParsers own facts · writers own prose · MDWeb owns HTML",
          18, color=C["muted"])
    footer(slide, _page)

    s = content("Agenda")
    bullets(s, Inches(0.75), Inches(1.2), Inches(12), Inches(5.6), [
        "01    Product claim — hybrid extraction, not chat-as-docs",
        "02    Clean architecture — inward imports, ports, composition",
        "03    Documentation job — request → pipeline → result",
        "04    Subsystems — scan, parse, plan, write, validate, render",
        "05    Surfaces — Typer CLI, FastAPI, config overlays",
        "06    Patterns map & takeaways",
    ], size=20, gap=16)

    # ═══ 01 Product ═══
    section("01", "Product claim", "Facts first. Prose second. HTML last.")

    s = content("What LightDocBot is")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "A local-first agent that documents a source tree as API reference pages",
        "Reads Python, C#, and C++ — extracts a structured ApiModel",
        "Writes Markdown with MDWeb front matter, then optional static HTML",
        "Default LLM is OpenAI-compatible llama.cpp; cloud is optional",
        "Offline path works with --skip-llm — signatures stay accurate",
    ], size=19, gap=14)

    s = content("Hybrid extraction — the split that matters")
    box(s, Inches(0.7), Inches(1.5), Inches(5.7), Inches(4.4), "Parsers own truth",
        "modules · types · methods\nparameters · existing docs\nno inventing symbols",
        fill=C["panel2"], accent=C["accent"], title_size=22, sub_size=16)
    box(s, Inches(6.9), Inches(1.5), Inches(5.7), Inches(4.4), "LLM owns prose",
        "narratives · page polish\ntools read ApiModel only\ncannot invent inventory",
        fill=C["panel2"], accent=C["accent3"], title_size=22, sub_size=16)
    caption(s, "Dumping a repo into a chat window fails at scale. LightDocBot refuses that shortcut.")

    s = content("System context")
    box(s, Inches(4.7), Inches(2.9), Inches(3.9), Inches(1.6), "LightDocBot", "orchestrator · graph · writers", fill=C["panel3"], accent=C["accent"], title_size=20, sub_size=14)
    box(s, Inches(0.65), Inches(1.4), Inches(3.5), Inches(1.35), "Source tree", "Python · C# · C++", fill=C["panel2"], accent=C["accent2"], title_size=17, sub_size=13)
    box(s, Inches(9.15), Inches(1.4), Inches(3.5), Inches(1.35), "llama.cpp / cloud", "OpenAI-compatible /v1", fill=C["panel2"], accent=C["accent3"], title_size=17, sub_size=13)
    box(s, Inches(0.65), Inches(4.7), Inches(3.5), Inches(1.35), "Typer CLI", "generate · serve", fill=C["panel2"], accent=C["accent4"], title_size=17, sub_size=13)
    box(s, Inches(4.7), Inches(4.7), Inches(3.9), Inches(1.35), "Markdown + MDWeb", "static HTML site", fill=C["panel2"], accent=C["accent"], title_size=17, sub_size=13)
    box(s, Inches(9.15), Inches(4.7), Inches(3.5), Inches(1.35), "FastAPI", "POST /generate", fill=C["panel2"], accent=C["accent2"], title_size=17, sub_size=13)
    v_arrow(s, Inches(6.5), Inches(2.75), Inches(0.15))
    h_arrow(s, Inches(4.2), Inches(3.45))
    la = s.shapes.add_shape(MSO_SHAPE.LEFT_ARROW, Inches(8.65), Inches(3.45), Inches(0.45), Inches(0.26))
    fl(la, C["accent"])
    caption(s, "CLI and HTTP are rims. The documentation job lives behind one facade.")

    # ═══ 02 Clean architecture ═══
    section("02", "Clean architecture", "Import arrows only point inward.")

    s = content("Layered package view")
    layers = [
        (C["accent"], "Delivery", "main.py Typer · api/app.py FastAPI — translate into DocJobRequest"),
        (C["accent2"], "Composition", "build_container() — only place that knows many concrete classes"),
        (C["accent3"], "Application", "Orchestrator · LangGraph nodes · writers · PagePlanner"),
        (C["accent4"], "Core", "models · enums · port ABCs — no sockets, no env secrets"),
        (C["accent"], "Infrastructure", "scanner · parsers · LLM · Markdown · MDWeb — point inward"),
    ]
    for i, (acc, title, sub) in enumerate(layers):
        y = 1.25 + i * 1.0
        sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.0), Inches(y), Inches(11.3), Inches(0.88))
        fl(sh, C["panel"], C["border"])
        sh.adjustments[0] = 0.1
        strip = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.0), Inches(y), Inches(0.14), Inches(0.88))
        fl(strip, acc)
        label(s, Inches(1.4), Inches(y + 0.12), Inches(3.0), Inches(0.35), title, 18, bold=True, color=C["accent2"])
        label(s, Inches(4.5), Inches(y + 0.22), Inches(7.5), Inches(0.45), sub, 15, color=C["muted"])

    s = content("Ports are the product catalog")
    ports = [
        ("IProjectScanner", "walk source root", C["accent"]),
        ("ILanguageParser", "extract ApiModule list", C["accent2"]),
        ("IParserRegistry", "resolve by file", C["accent3"]),
        ("ILlmProvider", "chat model handle", C["accent4"]),
        ("IMarkdownEmitter", "write pages / site", C["accent"]),
        ("IMarkdownValidator", "check contract", C["accent2"]),
        ("ISiteGenerator", "MDWeb HTML", C["accent3"]),
    ]
    for i, (t, sub, acc) in enumerate(ports):
        col, row = i % 4, i // 4
        if i == 6:
            box(s, Inches(4.7), Inches(1.35 + row * 2.5), Inches(3.9), Inches(2.2), t, sub, fill=C["panel2"], accent=acc, title_size=17, sub_size=14)
        else:
            box(s, Inches(0.65 + col * 3.15), Inches(1.35 + row * 2.5), Inches(3.0), Inches(2.2), t, sub, fill=C["panel2"], accent=acc, title_size=16, sub_size=13)

    s = content("Adapters implement ports — stay ugly at the rim")
    for i, (port, adapter, acc) in enumerate([
        ("IProjectScanner", "ProjectScanner\nPath.rglob + excludes", C["accent"]),
        ("ILanguageParser", "Python / C# / C++\nparsers", C["accent2"]),
        ("ILlmProvider", "OpenAiCompatible\nProvider", C["accent3"]),
        ("IMarkdownEmitter", "MarkdownSite\nBuilder", C["accent4"]),
        ("IMarkdownValidator", "MarkdownSite\nValidator", C["accent"]),
        ("ISiteGenerator", "MdWebCliAdapter\nsubprocess", C["accent2"]),
    ]):
        col, row = i % 3, i // 3
        box(s, Inches(0.7 + col * 4.15), Inches(1.35 + row * 2.45), Inches(3.95), Inches(2.25), port, adapter, fill=C["panel2"], accent=acc, title_size=17, sub_size=14)

    s = content("Composition root — visible wiring")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "build_container loads settings, constructs adapters, injects into orchestrator",
        "AppContainer holds settings + DocumentationOrchestrator — intentionally small",
        "CLI builds a container per generate; serve reuses one for process lifetime",
        "Tests call build_container or construct PipelineNodes with fakes — no FastAPI required",
        "Core never imports a container; injection is a composition concern only",
    ], size=19, gap=14)

    # ═══ 03 Documentation job ═══
    section("03", "Documentation job", "Name the job before you invite a model.")

    s = content("DocJobRequest → DocJobResult")
    process_row(s, [
        ("1", "Request", "root · dirs · flags", C["accent"]),
        ("2", "Scan", "SourceFile list", C["accent2"]),
        ("3", "Parse", "ApiModel", C["accent3"]),
        ("4", "Plan", "PagePlan", C["accent4"]),
        ("5", "Write", "Markdown tree", C["accent"]),
        ("6", "Result", "status · counts", C["accent2"]),
    ], y=1.7, h=3.2)
    caption(s, "A documentation job is not “talk to a model.” It is a named procedure with inspectable outcomes.")

    s = content("Pipeline stages — left to right")
    process_row(s, [
        ("1", "scan_tree", "inventory files", C["accent"]),
        ("2", "parse", "symbols", C["accent2"]),
        ("3", "plan", "pages", C["accent3"]),
        ("4", "write", "Markdown", C["accent4"]),
        ("5", "validate", "contract", C["accent"]),
        ("6", "render", "MDWeb HTML", C["accent2"]),
        ("7", "finalize", "DocJobResult", C["accent3"]),
    ], y=1.55, h=3.4)
    caption(s, "LangGraph StateGraph names every station. Operators can say the stages out loud.")

    s = content("PipelineState — shared order slip")
    for i, (t, sub, acc) in enumerate([
        ("request", "DocJobRequest seed", C["accent"]),
        ("scan", "ProjectScanResult", C["accent2"]),
        ("api_model", "merged inventory", C["accent3"]),
        ("page_plan", "PlannedPage list", C["accent4"]),
        ("errors", "validation + job", C["accent"]),
        ("result", "DocJobResult", C["accent2"]),
    ]):
        col, row = i % 3, i // 3
        box(s, Inches(0.7 + col * 4.15), Inches(1.4 + row * 2.4), Inches(3.95), Inches(2.15), t, sub, fill=C["panel2"], accent=acc, title_size=18, sub_size=14)
    caption(s, "Collaborators stay on PipelineNodes. State holds results for this order — not tools.")

    s = content("Facade — one calm verb")
    box(s, Inches(0.7), Inches(1.5), Inches(5.9), Inches(4.4), "DocumentationOrchestrator.run",
        "resolve LLM mode\nbuild writer + nodes\ncompile graph · invoke\nmap to DocJobResult",
        fill=C["panel2"], accent=C["accent"], title_size=20, sub_size=16)
    box(s, Inches(6.9), Inches(1.5), Inches(5.7), Inches(4.4), "DocumentationWriterAgent",
        "write_site / repair_site\nbaseline first\ncompact or deep\nbehind one verb",
        fill=C["panel2"], accent=C["accent3"], title_size=20, sub_size=16)

    # ═══ 04 Subsystems ═══
    section("04", "Subsystems", "Scan · parse · plan · write · validate · render")

    # Scan
    s = content("Scanning — role")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "ProjectScanner implements IProjectScanner — walks a root, tags languages",
        "Exclude dirs (.venv, node_modules, …) come from ScanningSettings",
        "Output is ProjectScanResult: ordered SourceFile records with relative paths",
        "scan_tree node only calls scanner.scan(request.source_root) — no rglob in graph",
        "A zip or git scanner could replace the adapter without touching nodes",
    ], size=19, gap=14)

    s = content("Scanning — data flow")
    process_row(s, [
        ("1", "Root", "DocJobRequest", C["accent"]),
        ("2", "Walk", "rglob + excludes", C["accent2"]),
        ("3", "Tag", "Language enum", C["accent3"]),
        ("4", "Sort", "stable paths", C["accent4"]),
        ("5", "State", "scan key", C["accent"]),
    ], y=1.7, h=3.2)
    caption(s, "Noise directories never reach parsers. Policy lives in settings, not in graph code.")

    # Parse
    s = content("Language parsers — role")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "Strategy: same question — what public API does this file declare?",
        "PythonParser uses ast; CSharpParser and CppParser use structural scans",
        "All return list[ApiModule] — shape is the contract, algorithms stay private",
        "BaseLanguageParser owns soft-failure ritual; subclasses implement _parse_source",
        "ParserRegistry.resolve picks the first can_parse match — ordered list, no magic",
    ], size=19, gap=14)

    s = content("Parsers — three strategies, one shape")
    for i, (t, sub, acc) in enumerate([
        ("PythonParser", "ast · public modules\nfunctions · classes", C["accent"]),
        ("CSharpParser", "structural scan\ntypes · methods", C["accent2"]),
        ("CppParser", "header-oriented\ndeclarations", C["accent3"]),
    ]):
        box(s, Inches(0.7 + i * 4.15), Inches(1.4), Inches(3.95), Inches(3.5), t, sub, fill=C["panel2"], accent=acc, title_size=20, sub_size=15)
    caption(s, "Fourth language = new strategy + registry entry. PagePlanner stays untouched.")

    s = content("Template Method — shared parse ritual")
    process_row(s, [
        ("1", "Gate", "extension set", C["accent"]),
        ("2", "Hook", "_parse_source", C["accent2"]),
        ("3", "Catch", "log + []", C["accent3"]),
        ("4", "Merge", "ApiModelBuilder", C["accent4"]),
    ], y=1.7, h=3.2)
    caption(s, "One broken file must not abort the whole documentation run in one language only.")

    # Plan
    s = content("Page planning — role")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "PagePlanner builds a PagePlan from ApiModel — no disk I/O",
        "Root index, language indexes, module pages, type pages with stable paths",
        "order fields drive MDWeb navigation; slugs must match the emitter",
        "Model inventing page names is forbidden — planner owns the sitemap",
        "Deterministic layout means validators can prove missing files",
    ], size=19, gap=14)

    s = content("Page kinds in the plan")
    for i, (t, sub, acc) in enumerate([
        ("index", "site home", C["accent"]),
        ("language", "per-language hub", C["accent2"]),
        ("module", "file / namespace", C["accent3"]),
        ("type", "class / struct", C["accent4"]),
    ]):
        box(s, Inches(0.7 + i * 3.15), Inches(2.2), Inches(3.0), Inches(2.8), t, sub, fill=C["panel2"], accent=acc, title_size=20, sub_size=15)

    # Write
    s = content("Writers — role")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "Always emit a deterministic Markdown baseline before any LLM call",
        "compact (default): one page, one chat — SystemMessage + HumanMessage, no tools",
        "deep: tool-using loop over DocumentationToolset — five narrow verbs",
        "Tools return JSON/text only; they close over ApiModel + PagePlan + emitter",
        "Facts cannot depend on a socket — --skip-llm still ships signature-accurate docs",
    ], size=19, gap=14)

    s = content("Compact vs deep")
    box(s, Inches(0.7), Inches(1.5), Inches(5.7), Inches(4.4), "compact",
        "small local models\nisolated page rewrite\nskip on failure\ndefault writer_mode",
        fill=C["panel2"], accent=C["accent"], title_size=24, sub_size=16)
    box(s, Inches(6.9), Inches(1.5), Inches(5.7), Inches(4.4), "deep",
        "larger context windows\nlist / get / write tools\nrepair_site path\nopt-in only",
        fill=C["panel2"], accent=C["accent3"], title_size=24, sub_size=16)

    s = content("Deep writer tools — five buttons")
    for i, (t, sub, acc) in enumerate([
        ("list_modules", "read ApiModel", C["accent"]),
        ("get_symbol", "one name detail", C["accent2"]),
        ("list_planned_pages", "sitemap", C["accent3"]),
        ("read_page", "current Markdown", C["accent4"]),
        ("write_page", "only mutator", C["accent"]),
    ]):
        box(s, Inches(0.55 + i * 2.5), Inches(2.2), Inches(2.35), Inches(2.8), t, sub, fill=C["panel2"], accent=acc, title_size=15, sub_size=13)
    caption(s, "No sixth button for a shell. Agency without an OS keyboard.")

    # LLM
    s = content("LLM adapter — role")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "ILlmProvider: mode(), create_chat_model(), describe() — no HTTP in application",
        "OpenAiCompatibleProvider builds ChatOpenAI against local or cloud base_url",
        "normalize URL so operators can omit trailing /v1 without mysterious 404s",
        "disable_thinking knocks out empty-content thinking channels on some templates",
        "LlmProviderFactory maps LlmMode + settings → provider — construction stays aside",
    ], size=19, gap=14)

    s = content("Local-first LLM path")
    process_row(s, [
        ("1", "Settings", "llm.mode", C["accent"]),
        ("2", "Factory", "create(mode)", C["accent2"]),
        ("3", "Adapter", "/v1 chat", C["accent3"]),
        ("4", "Writer", "invoke msgs", C["accent4"]),
        ("5", "Fallback", "baseline stays", C["accent"]),
    ], y=1.7, h=3.2)
    caption(s, "Weights stay outside the git tree. Python is an HTTP client, not a weight host.")

    # Validate + MDWeb
    s = content("Validate & render — role")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "MarkdownSiteValidator checks front matter, headings, relative .md links",
        "Contract is the interchange format — HTML themes must not legislate paths",
        "MdWebCliAdapter shells out with timeout; nodes never see argv vectors",
        "skip_html leaves a complete Markdown artifact for CI and teaching",
        "Repair may run inside validate_markdown; graph edge rarely loops",
    ], size=19, gap=14)

    s = content("Markdown interchange → HTML")
    process_row(s, [
        ("1", "Emit", "baseline MD", C["accent"]),
        ("2", "Enrich", "optional LLM", C["accent2"]),
        ("3", "Validate", "contract", C["accent3"]),
        ("4", "MDWeb", "subprocess", C["accent4"]),
        ("5", "HTML", "static site", C["accent"]),
    ], y=1.7, h=3.2)
    caption(s, "Themes change without re-parsing C++. Broken links fail in Markdown, not after Chrome opens.")

    # ═══ 05 Surfaces ═══
    section("05", "Surfaces & config", "Two doors. One job object.")

    s = content("CLI and HTTP share the engine")
    box(s, Inches(0.7), Inches(1.5), Inches(5.7), Inches(4.4), "Typer CLI",
        "generate · serve · version\nrim validates paths\nbuilds DocJobRequest\nprints Rich table",
        fill=C["panel2"], accent=C["accent"], title_size=22, sub_size=16)
    box(s, Inches(6.9), Inches(1.5), Inches(5.7), Inches(4.4), "FastAPI",
        "POST /generate\nGET /health · /config\nGenerateRequest schema\nmaps to DocJobRequest",
        fill=C["panel2"], accent=C["accent3"], title_size=22, sub_size=16)

    s = content("Domain models vs HTTP schemas")
    for i, (t, sub, acc) in enumerate([
        ("DocJobRequest", "Path · enums · domain", C["accent"]),
        ("GenerateRequest", "JSON strings · OpenAPI", C["accent2"]),
        ("Translator", "expanduser · resolve", C["accent3"]),
        ("DocJobResult", "status · used_llm · errors", C["accent4"]),
    ]):
        box(s, Inches(0.7 + i * 3.15), Inches(2.2), Inches(3.0), Inches(2.8), t, sub, fill=C["panel2"], accent=acc, title_size=17, sub_size=14)

    s = content("Config overlays — privacy by construction")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "config/default.yaml is committed — portable defaults only",
        "config/local.yaml is gitignored — machine paths, model ids, MDWeb CLI",
        ".env holds secrets; never commit live keys into defaults",
        "/config HTTP response is redacted — operators see shape, not secrets",
        "Relative paths and bare command names stay portable across machines",
    ], size=19, gap=14)

    # ═══ 06 Patterns & takeaways ═══
    section("06", "Patterns & takeaways", "Name seams that already earn their keep.")

    s = content("Pattern → file map")
    for i, (t, sub, acc) in enumerate([
        ("Strategy", "ILanguageParser family", C["accent"]),
        ("Template Method", "BaseLanguageParser", C["accent2"]),
        ("Factory", "LlmProviderFactory", C["accent3"]),
        ("Adapter", "LLM · MDWeb · FS", C["accent4"]),
        ("Facade", "Orchestrator · Writer", C["accent"]),
        ("Builder", "Planner · SiteBuilder", C["accent2"]),
        ("Registry", "ParserRegistry", C["accent3"]),
        ("DI", "build_container", C["accent4"]),
        ("Pipeline", "LangGraph stages", C["accent"]),
    ]):
        col, row = i % 3, i // 3
        box(s, Inches(0.7 + col * 4.15), Inches(1.25 + row * 1.8), Inches(3.95), Inches(1.6), t, sub, fill=C["panel2"], accent=acc, title_size=17, sub_size=13)

    s = content("Package map under src/lightdocbot")
    for i, (t, sub, acc) in enumerate([
        ("core/", "models · ports · enums", C["accent"]),
        ("application/", "graph · agents · services", C["accent2"]),
        ("infrastructure/", "I/O · vendors", C["accent3"]),
        ("composition/", "DI wiring", C["accent4"]),
        ("api/", "FastAPI schemas", C["accent"]),
        ("main.py", "Typer entry", C["accent2"]),
    ]):
        col, row = i % 3, i // 3
        box(s, Inches(0.7 + col * 4.15), Inches(1.4 + row * 2.4), Inches(3.95), Inches(2.15), t, sub, fill=C["panel2"], accent=acc, title_size=20, sub_size=15)

    s = content("Takeaways")
    bullets(s, Inches(0.9), Inches(1.35), Inches(11.5), Inches(5.0), [
        "Keep domain meaning inward — adapters absorb host and theme churn",
        "Name the documentation job; do not dissolve it into “just call the LLM”",
        "Parsers own inventory; writers polish; MDWeb publishes",
        "Baseline Markdown always exists — models are optional collaborators",
        "Ports + composition make CLI, HTTP, and tests share one engine",
        "Introduce a pattern only when a second variant is already real",
    ], size=19, gap=12)

    # Closing
    _page += 1
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide)
    left = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.22), prs.slide_height)
    fl(left, C["accent"])
    label(slide, Inches(0.9), Inches(2.5), Inches(11.5), Inches(0.9), "Facts inward. Prose optional. HTML last.", 36, bold=True, color=C["white"])
    label(slide, Inches(0.9), Inches(3.6), Inches(11.5), Inches(0.8),
          "Open docs/book for the full classroom walkthrough.\nRebuild this deck: python3 docs/generate_architecture_pptx.py",
          18, color=C["muted"])
    footer(slide, _page)


def emit_html() -> None:
    skill = Path.home() / ".cursor" / "skills" / "create-powerpoint" / "scripts" / "pptx_to_html.py"
    if not skill.is_file():
        # Fall back to importing convert if skill path differs
        raise FileNotFoundError("pptx_to_html.py not found under ~/.cursor/skills/create-powerpoint/scripts/")
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location("pptx_to_html", skill)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load pptx_to_html")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    mod.convert_pptx_to_html(
        OUT,
        HTML_OUT,
        title="LightDocBot System Architecture",
        accent="#ff6a3d",
        links=[
            ("Home", "index.html"),
            ("中文", "index.zh-CN.html"),
            ("Ebook", "book/html/en/index.html"),
            ("PPTX", "LightDocBot_System_Architecture.pptx"),
        ],
    )


def main():
    global TOTAL, _page, prs
    build()
    TOTAL = len(prs.slides)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    _page = 0
    build()
    scrub_document_metadata(prs)
    assert_no_privacy_leak(prs)
    prs.save(str(OUT))
    print(f"Wrote {OUT_LOG} ({len(prs.slides)} slides)")
    try:
        emit_html()
        print(f"Wrote {HTML_OUT_LOG}")
    except Exception as exc:  # noqa: BLE001
        print(f"HTML render skipped: {exc}", file=__import__("sys").stderr)


if __name__ == "__main__":
    main()
