# LightDocBot Design Ebook

Bilingual design ebook that teaches beginners how to build a local-first documentation agent from scratch. Chapters are long-form fluent teaching prose with original LightDocBot-based code examples (English and Simplified Chinese are parallel editions).

| Language | Path |
|---|---|
| English | [`en/`](en/) |
| Simplified Chinese | [`zh-CN/`](zh-CN/) |

## Chapter map

| # | Topic | English | Chinese |
|---|---|---|---|
| 0 | Front matter | `00-front-matter.md` | `00-front-matter.md` |
| 1 | Overview | `01-overview.md` | `01-overview.md` |
| 2 | High-level architecture | `02-architecture.md` | `02-architecture.md` |
| 3 | FastAPI & Pydantic | `03-fastapi-pydantic.md` | `03-fastapi-pydantic.md` |
| 4 | LangChain & LangGraph | `04-langchain-langgraph.md` | `04-langchain-langgraph.md` |
| 5 | DeepAgents | `05-deepagents.md` | `05-deepagents.md` |
| 5b | Typer CLI | `06-typer-cli.md` | `06-typer-cli.md` |
| 5c | llama.cpp / OpenAI-compatible LLM | `07-llamacpp-llm.md` | `07-llamacpp-llm.md` |
| 5d | MDWeb & safe configuration | `08-mdweb-config.md` | `08-mdweb-config.md` |
| 6 | Patterns & orchestration | `09-patterns-orchestration.md` | `09-patterns-orchestration.md` |
| 7 | Language parsers | `10-language-parsers.md` | `10-language-parsers.md` |
| 8 | Doc generation walkthrough | `11-doc-generation.md` | `11-doc-generation.md` |
| A | Glossary & practice | `99-back-matter.md` | `99-back-matter.md` |

Each chapter is written for readers new to AI agent development and targets roughly **1000+ lines** of explanation, including annotated original examples drawn from this repository (or tiny teaching snippets authored for the book).

Start with `00-front-matter.md` in your language. Keep the source tree open, and run `samples/python_toy` with `--skip-llm` before involving a model server.

## HTML edition (MDWeb)

Generated sites (code highlighting + Mermaid diagrams):

| Language | Open |
|---|---|
| English | [`html/en/index.html`](html/en/index.html) |
| Simplified Chinese | [`html/zh-CN/index.html`](html/zh-CN/index.html) |

Rebuild after editing Markdown chapters:

```bash
# Uses LIGHTDOCBOT_MDWEB_* or config/local.yaml, with ../MDWeb sibling fallback.
./scripts/build_book.sh
```

The script stages chapter files (excluding `README.md`), runs MDWeb with `--no-fix-markdown-links`, and writes under `docs/book/html/` so source Markdown stays unchanged.
