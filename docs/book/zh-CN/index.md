---
title: LightDocBot 设计电子书
order: -1
---

# LightDocBot 设计电子书（简体中文）

本站点是 LightDocBot 设计电子书的 HTML 版。若你是 AI 智能体开发初学者，请按顺序阅读。把仓库开在书旁，并先用 `--skip-llm` 跑通 `samples/python_toy`，再接入模型服务。

## 目录

1. [前置内容](00-front-matter.md) — 阅读方法、智能体入门、约定
2. [LightDocBot 概览](01-overview.md) — 问题、目标、技术栈、仓库地图
3. [高层架构](02-architecture.md) — 整洁架构、端口、流水线、配置
4. [FastAPI 与 Pydantic](03-fastapi-pydantic.md) — 类型边界与 HTTP 表面
5. [LangChain 与 LangGraph](04-langchain-langgraph.md) — 聊天模型与工作流图
6. [DeepAgents](05-deepagents.md) — 可选工具型写作者与降级
7. [Typer CLI](06-typer-cli.md) — 编排器上的薄 CLI 适配器
8. [llama.cpp 与 OpenAI 兼容 LLM](07-llamacpp-llm.md) — 本地优先模型宿主
9. [MDWeb 与安全配置](08-mdweb-config.md) — Markdown 站点、隐私、合并顺序
10. [架构模式与编排](09-patterns-orchestration.md) — 模式到真实模块的映射
11. [语言解析器](10-language-parsers.md) — Python / C# / C++ 抽取
12. [API 文档如何生成](11-doc-generation.md) — `python_toy` 端到端走读
13. [附录](99-back-matter.md) — 术语表、文件索引、练习项目

英文版位于 `docs/book/en/`（构建后的 HTML 在兄弟目录 `../en/`）。
