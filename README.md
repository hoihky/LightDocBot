# LightDocBot

AI documentation agent that scans a project source tree (**Python**, **C#**, **C++**), extracts a structured API model, writes **Markdown** API reference pages, and renders a static **HTML** site with [MDWeb](../MDWeb).

**Project introduction (HTML):** open [`docs/index.html`](docs/index.html) (English) or [`docs/index.zh-CN.html`](docs/index.zh-CN.html) (Simplified Chinese) in a browser — layout inspired by [LightMapper’s docs site](https://hoihky.github.io/lightmapper/).

Built as a tutorial project for clean-architecture Python agents using:

- **Pydantic** — domain models and settings
- **LangGraph** — documentation pipeline workflow
- **deepagents** — optional long-horizon writer (`writer_mode: deep`)
- **Compact writer** — page-by-page LLM enrichment (default; fits local/small models)
- **LangChain + OpenAI-compatible clients** — local **llama.cpp** (default) or cloud LLMs
- **FastAPI** + **Typer** — HTTP API and CLI

## Docs

| Resource | Description |
|---|---|
| [`docs/index.html`](docs/index.html) | Project overview (English) |
| [`docs/index.zh-CN.html`](docs/index.zh-CN.html) | Project overview (Simplified Chinese) |
| [`docs/lightdocbot-system-architecture.html`](docs/lightdocbot-system-architecture.html) | Architecture slide viewer (Ember theme) |
| [`docs/LightDocBot_System_Architecture.pptx`](docs/LightDocBot_System_Architecture.pptx) | Architecture PowerPoint (regenerate via `docs/generate_architecture_pptx.py`) |
| [`docs/tutorial/tutorial.html`](docs/tutorial/tutorial.html) | Tutorial HTML (generated from `TUTORIAL.md` via MDWeb) |
| [`docs/book/`](docs/book/) | Bilingual design ebook (English + Simplified Chinese) |
| [`TUTORIAL.md`](TUTORIAL.md) | Tutorial Markdown source |
| [`config/default.yaml`](config/default.yaml) | Portable defaults (committed) |
| [`config/local.yaml.example`](config/local.yaml.example) | Machine-local override template (copy → `local.yaml`) |

Regenerate the tutorial HTML after editing `TUTORIAL.md`:

```bash
./scripts/build_docs.sh
```

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp config/local.yaml.example config/local.yaml
# Set llm.local.base_url, model id (from GET /v1/models), and relative MDWeb paths.
# For Qwen3/Qwen3.5 thinking GGUFs, set disable_thinking: true

# Deterministic docs (no LLM, no HTML) — always works offline
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm

# Full pipeline (requires local llama.cpp server + built MDWeb CLI)
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --html-dir docs_out/html
```

### HTTP API

```bash
lightdocbot serve --port 8000
# POST /generate  GET /health  GET /config
```

## Configuration

Portable defaults: [`config/default.yaml`](config/default.yaml)  
Machine-local overrides (gitignored): copy [`config/local.yaml.example`](config/local.yaml.example) → `config/local.yaml`  
Secrets (gitignored): copy [`.env.example`](.env.example) → `.env`

| Key | Default | Meaning |
|---|---|---|
| `llm.mode` | `local` | `local` (llama.cpp) or `cloud` |
| `llm.local.base_url` | `http://127.0.0.1:8080/v1` | Override in `local.yaml` |
| `llm.local.model` | `local-model` | Set to an id from `GET /v1/models` |
| `llm.local.disable_thinking` | `false` | Set `true` for Qwen thinking GGUFs |
| `agent.writer_mode` | `compact` | `compact` (small models) or `deep` |
| `mdweb.cli_path` | `mdweb` | Prefer PATH or a **repo-relative** path in `local.yaml` |

Do **not** commit absolute home paths, API keys, or machine-specific model/port values. Put those in `config/local.yaml` or `.env`.

```bash
cp config/local.yaml.example config/local.yaml
# edit base_url, model, and relative MDWeb paths

lightdocbot generate ./my-project --llm-mode cloud  # needs OPENAI_API_KEY in .env
```

## Local LLM (llama.cpp)

```bash
llama-server -m ./models/your-model.gguf --port 8080
curl -s http://127.0.0.1:8080/v1/models   # copy the model id into config/local.yaml
```

Small local models should keep `agent.writer_mode: compact`. Use `deep` only with a larger context window.

## Architecture

```
CLI / FastAPI
    → DocumentationOrchestrator (Facade)
        → LangGraph pipeline
            scan → parse → plan → write → validate → MDWeb render
```

Language parsers use the **Strategy** pattern (`PythonParser`, `CSharpParser`, `CppParser`). LLM backends use a **Factory** + **Adapter** over OpenAI-compatible HTTP.

See **[docs/index.html](docs/index.html)** / **[docs/index.zh-CN.html](docs/index.zh-CN.html)**, the **[tutorial HTML](docs/tutorial/tutorial.html)**, and **[TUTORIAL.md](TUTORIAL.md)** for the full overview.

## Tests

```bash
pytest
```

## License

MIT
