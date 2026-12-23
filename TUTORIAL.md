# Building LightDocBot: An AI Agent for API Reference Docs

This tutorial walks through designing and implementing **LightDocBot**, an AI documentation agent that reads a source tree (Python, C#, C++), extracts a structured API model, writes Markdown API references, and renders HTML with **MDWeb**.

We use **Python**, **Pydantic**, **LangChain**, **LangGraph**, **deepagents**, **FastAPI**, **Typer**, and **llama.cpp** (via an OpenAI-compatible HTTP server).

---

## Table of Contents

1. [What We're Building](#1-what-were-building)
2. [Architecture Design](#2-architecture-design)
3. [Development Plan](#3-development-plan)
4. [Step 1: Project Scaffold](#4-step-1-project-scaffold)
5. [Step 2: Core Domain Layer](#5-step-2-core-domain-layer)
6. [Step 3: Scanning & Language Parsers](#6-step-3-scanning--language-parsers)
7. [Step 4: LLM Provider Factory](#7-step-4-llm-provider-factory)
8. [Step 5: LangGraph Pipeline & deepagents Writer](#8-step-5-langgraph-pipeline--deepagents-writer)
9. [Step 6: MDWeb Integration](#9-step-6-mdweb-integration)
10. [Step 7: CLI & FastAPI](#10-step-7-cli--fastapi)
11. [Design Patterns Reference](#11-design-patterns-reference)
12. [Running & Extending](#12-running--extending)

---

## 1. What We're Building

### Goals

| Goal | How we achieve it |
|------|-------------------|
| Read multi-language source trees | `ProjectScanner` + exclude rules |
| Accurate API signatures | Deterministic language parsers (Strategy) |
| Narrative documentation | deepagents writer with tool access to the API model |
| Markdown + HTML output | MDWeb-compatible MD emitter + MDWeb CLI adapter |
| Local-first LLM | OpenAI-compatible llama.cpp endpoint (default) |
| Teachable design | Clean architecture + explicit design patterns |

### High-Level Flow

```mermaid
flowchart LR
    A[Source Tree] --> B[Scan]
    B --> C[Parse Symbols]
    C --> D[Plan Pages]
    D --> E[Write Markdown]
    E --> F[Validate]
    F --> G[MDWeb HTML]
```

### Hybrid extraction (why not LLM-only?)

Feeding an entire tree into a chat window and hoping for accurate docs fails on large repos. LightDocBot keeps **facts** and **wording** on separate tracks:

- Parsers own modules, types, methods, parameters, and existing doc comments.
- The LLM revises explanations and page layout while treating those facts as tools.

With `--skip-llm`, you still get signature-accurate pages from the deterministic track alone.

---

## 2. Architecture Design

Packages depend **inward**. Domain meaning stays in `core`; I/O and frameworks stay outside:

```
┌─────────────────────────────────────────────────────────┐
│                 CLI (Typer) / FastAPI                   │
│                   composition root                       │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                     application                          │
│  Orchestrator, LangGraph pipeline, deepagents writer     │
└────────────────────────┬────────────────────────────────┘
                         │ depends on ports
┌────────────────────────▼────────────────────────────────┐
│                        core                              │
│         models (Pydantic), enums, port ABCs              │
└────────────────────────▲────────────────────────────────┘
                         │ implements
┌────────────────────────┴────────────────────────────────┐
│                   infrastructure                         │
│   scanner, parsers, LLM adapters, markdown, MDWeb CLI    │
└─────────────────────────────────────────────────────────┘
```

**Rule:** `core` never imports infrastructure. Adapters implement ports.

### Package map

```
src/lightdocbot/
  core/             # domain
  application/      # use-cases + graph + agents
  infrastructure/   # I/O + third-party
  composition/      # DI wiring
  api/              # FastAPI
  main.py           # Typer CLI
```

---

## 3. Development Plan

| Phase | Deliverable |
|------|-------------|
| 0 | Scaffold, config, samples |
| 1 | Core models + ports |
| 2 | Scanner + Python/C#/C++ parsers |
| 3 | Local/cloud LLM factory |
| 4 | LangGraph + deepagents writer |
| 5 | MDWeb adapter |
| 6 | CLI + FastAPI |
| 7 | This tutorial |
| 8 | Tests & hardening |

---

## 4. Step 1: Project Scaffold

Create a `src/` layout package with `pyproject.toml`, `config/default.yaml`, and tiny sample projects under `samples/`:

- `python_toy` — `Calculator` + free functions
- `csharp_toy` — `MathOps` / `Calculator`
- `cpp_toy` — header + implementation

These samples are the contract for parser tests and demos.

Configuration defaults to **local LLM** in `config/default.yaml`.
Machine-specific values (port, model id, MDWeb relative paths) go in
**gitignored** `config/local.yaml` (see `config/local.yaml.example`).
API keys go in **gitignored** `.env` via `OPENAI_API_KEY` / `LIGHTDOCBOT_LOCAL_API_KEY`.

```yaml
# config/default.yaml (committed, portable)
llm:
  mode: local
  local:
    base_url: http://127.0.0.1:8080/v1
    model: local-model
```

---

## 5. Step 2: Core Domain Layer

### Enums

`Language`, `LlmMode`, `SymbolKind`, `JobStatus`, `PageKind` live in `core/enums.py`.

### Models

- **Scan:** `SourceFile`, `ProjectScanResult`
- **API:** `ApiParameter`, `ApiFunction`, `ApiProperty`, `ApiType`, `ApiModule`, `ApiModel`
- **Pages:** `PlannedPage`, `PagePlan`
- **Jobs:** `DocJobRequest`, `DocJobResult`
- **Settings:** `AppSettings` and nested LLM / MDWeb / scanning settings

### Ports (interfaces)

| Port | Responsibility |
|------|----------------|
| `IProjectScanner` | Walk source roots |
| `ILanguageParser` / `IParserRegistry` | Extract symbols |
| `ILlmProvider` | Build a chat model |
| `IMarkdownEmitter` / `IMarkdownValidator` | Write & check MD |
| `ISiteGenerator` | Call MDWeb |

Ports are ABCs so tests can substitute fakes and tutorials can explain “depend on abstractions.”

---

## 6. Step 3: Scanning & Language Parsers

### Scanner

`ProjectScanner` recursively walks the tree, applies extension allow-lists, and skips directories like `.git`, `bin`, `obj`, `.venv`.

### Strategy + Template Method

`BaseLanguageParser` implements `can_parse` / safe `parse_file`, and subclasses override `_parse_source`:

| Parser | Technique |
|--------|-----------|
| `PythonParser` | `ast` stdlib |
| `CSharpParser` | structural regex scanner + brace matching |
| `CppParser` | header-oriented structural scanner |

`ParserRegistry.with_defaults()` registers all three. Adding Rust later means one new strategy + one registry line.

### ApiModelBuilder & PagePlanner

After parsing, `ApiModelBuilder` merges modules by `(language, qualified_name)`.
`PagePlanner` creates MDWeb-friendly pages:

```
index.md
python/index.md
python/<module>/index.md
python/<module>/types/<Type>.md
...
```

---

## 7. Step 4: LLM Provider Factory

Both local llama.cpp and cloud providers speak **OpenAI-compatible** HTTP.

```text
LlmProviderFactory
  └─ OpenAiCompatibleProvider (Adapter)
        └─ langchain_openai.ChatOpenAI(base_url=...)
```

- Default mode: `local`
- Cloud mode reads `OPENAI_API_KEY` (or the configured env var)
- CLI/API can override with `--llm-mode` / `llm_mode`

### Starting llama.cpp

```bash
llama-server -m ./models/your-model.gguf --port 8080
```

No model weights are bundled with LightDocBot.

---

## 8. Step 5: LangGraph Pipeline & deepagents Writer

### Why both?

| Layer | Role |
|-------|------|
| **LangGraph** | Explicit, teachable workflow stages |
| **deepagents** | Long-horizon writer with tools for one stage |

### Graph nodes

1. `scan_tree`
2. `parse_symbols`
3. `build_api_model`
4. `plan_pages`
5. `write_markdown`
6. `validate_markdown`
7. `render_html`
8. `finalize`

### Writer tools

The agent receives tools bound to the current job:

- `list_modules`
- `get_symbol`
- `list_planned_pages`
- `read_page`
- `write_page`

### Deterministic baseline

Before calling the LLM, LightDocBot always emits signature-accurate Markdown via `MarkdownSiteBuilder.emit_deterministic`. If llama.cpp is down, `--skip-llm` (or an automatic fallback) still yields a usable site.

---

## 9. Step 6: MDWeb Integration

`MdWebCliAdapter` runs:

```bash
mdweb --source <md> --output <html> --theme <theme> --title "..."
```

Configure paths in `config/default.yaml` to your local MDWeb build. Markdown must include YAML front matter:

```yaml
---
title: Calculator
order: 3
---
```

---

## 10. Step 7: CLI & FastAPI

### CLI

```bash
lightdocbot generate <source> [--skip-llm] [--skip-html] [--llm-mode local|cloud]
lightdocbot serve --port 8000
lightdocbot version
```

### HTTP

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness |
| GET | `/config` | Active settings summary |
| POST | `/generate` | Run a documentation job |

`DocumentationOrchestrator` is the **Facade** both surfaces call.

---

## 11. Design Patterns Reference

| Pattern | LightDocBot example |
|---------|---------------------|
| Strategy | `ILanguageParser` implementations |
| Template Method | `BaseLanguageParser` |
| Factory | `LlmProviderFactory`, `ParserRegistry.with_defaults` |
| Adapter | OpenAI-compatible LLM client, `MdWebCliAdapter` |
| Facade | `DocumentationOrchestrator` |
| Builder | `MarkdownSiteBuilder`, `PagePlanner` |
| Registry | `ParserRegistry` |
| Dependency Injection | `composition/container.py` |
| Pipeline | LangGraph `StateGraph` |

---

## 12. Running & Extending

### Offline smoke test

```bash
pip install -e ".[dev]"
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm
pytest
```

### Full path (LLM + HTML)

1. Start `llama-server` on port 8080
2. Build MDWeb so `mdweb.cli_path` exists
3. Run without `--skip-llm` / `--skip-html`

### Add a language

1. Implement `ILanguageParser` (extend `BaseLanguageParser`)
2. Register it in `ParserRegistry.with_defaults()`
3. Add a `samples/<lang>_toy` fixture and tests
4. Optionally extend `Language` enum

### Swap cloud vendors

Any OpenAI-compatible gateway works: set `llm.cloud.base_url`, `model`, and `api_key_env`.

---

## Closing thoughts

LightDocBot is intentionally small enough to read end-to-end, yet structured like a production agent:

- **Parsers** own facts
- **Graphs** own workflow
- **Agents** own long-horizon writing
- **Adapters** own the outside world

That separation is the main lesson of this tutorial — and the reason the project stays easy to follow and extend.
