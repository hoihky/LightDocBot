---
title: LightDocBot Design Ebook
order: -1
---

# LightDocBot Design Ebook (English)

This site is the HTML edition of the LightDocBot design ebook. Read in order if you are new to AI agent development. Keep the repository open beside the chapters, and run `samples/python_toy` with `--skip-llm` before you involve a model server.

## Chapters

1. [Front Matter](00-front-matter.md) — how to read this book, agent primers, conventions
2. [Overview of LightDocBot](01-overview.md) — problem, goals, stack, repository map
3. [High-Level Architecture](02-architecture.md) — clean architecture, ports, pipeline, config
4. [FastAPI and Pydantic](03-fastapi-pydantic.md) — typed boundaries and the HTTP surface
5. [LangChain and LangGraph](04-langchain-langgraph.md) — chat models versus workflow graphs
6. [DeepAgents](05-deepagents.md) — optional tool-using writer and fallbacks
7. [Typer CLI](06-typer-cli.md) — thin CLI adapter over the orchestrator
8. [llama.cpp and OpenAI-Compatible LLMs](07-llamacpp-llm.md) — local-first model hosting
9. [MDWeb and Safe Configuration](08-mdweb-config.md) — Markdown sites, privacy, merge order
10. [Architecture Patterns](09-patterns-orchestration.md) — patterns mapped to real modules
11. [Language Parsers](10-language-parsers.md) — Python, C#, and C++ extraction
12. [How API Docs Are Generated](11-doc-generation.md) — end-to-end `python_toy` walkthrough
13. [Back Matter](99-back-matter.md) — glossary, file index, practice projects

The Simplified Chinese edition lives under `docs/book/zh-CN/` (HTML: sibling `../zh-CN/` site when built).
