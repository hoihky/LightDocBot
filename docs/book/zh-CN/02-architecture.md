---
title: 高层架构
order: 2
---

# 第 2 章 — 高层架构

架构是那些在演示跑通之后仍然昂贵、难以反转的决定。
选错聊天库，你可以周末换掉。
把符号事实和散文缠进同一次模型调用，你可能要重写产品。
LightDocBot 的架构刻意保守：领域含义向内收，I/O 向外推，并把文档任务呈现为命名清晰的图阶段。
本章是你从零搭建同类智能体时应复制的蓝图。
它面向初学者，因此会把「为什么不能那样 import」讲成事故预防，而不是讲成审美。

读本章时请同时打开三个文件：`composition/container.py`、`application/pipeline/graph.py`、`core/ports/parser.py`。
一张接线图，一张阶段图，一份能力词汇表。
三份文件加起来不过几百行，却已经是整座系统的缩影。

---

## 2.1 整洁架构的依赖规则

画一个圆。
圆心是实体与端口：`ApiModel`、`PagePlan`、`DocJobRequest`、`ILanguageParser`、`ILlmProvider` 等。
圆心外一圈是应用逻辑：编排、流水线节点、依赖端口而非具体 HTTP 客户端的写作者。
再外一圈是适配器：文件系统扫描、语言解析、llama.cpp 客户端、MDWeb 子进程包装、YAML 加载。
最外缘是交付机制：Typer 与 FastAPI。

规则说起来简单，违反起来也容易：import 箭头只准朝圆心走。
解析器可以导入核心模型；核心模型绝不能导入解析器。
API 路由可以调用编排器；编排器绝不能导入 FastAPI 类型。
当你想「在这里直接 import 适配器」时，先停下来问：你是不是在教领域层去关心运输细节。

何必费这个劲？
因为智能体项目在边缘剧烈变化。
模型宿主会变，CLI 开关会堆，HTML 生成器会演化，某个周末你可能想加一种语言。
若这些变化不断渗进圆心，每次实验都变成重写。
LightDocBot 里向内依赖的习惯，不是为了赢审美比赛。
它是为了让解析器重写不必拖垮 FastAPI，让主题重写不必拖垮提示词。
圆心稳定，边缘才有资格活泼。

用 ASCII 把圆画出来，便于抄到笔记里；下面再用 Mermaid 画成可渲染的图，方便在 HTML 站点里查看。

```text
        ┌──────────────────────────────────────────┐
        │  外缘：Typer CLI / FastAPI / 未来的队列   │
        │  ┌────────────────────────────────────┐  │
        │  │  适配器：扫描、解析、LLM、MDWeb     │  │
        │  │  ┌──────────────────────────────┐  │  │
        │  │  │  应用：编排器、图、写作者     │  │  │
        │  │  │  ┌────────────────────────┐  │  │  │
        │  │  │  │ 圆心：模型与端口        │  │  │  │
        │  │  │  └────────────────────────┘  │  │  │
        │  │  └──────────────────────────────┘  │  │
        │  └────────────────────────────────────┘  │
        └──────────────────────────────────────────┘
                     依赖方向：一律向内
```

```mermaid
flowchart TB
    subgraph delivery [交付层]
        CLI["main.py Typer"]
        API["api/app.py FastAPI"]
    end
    subgraph composition [组合根]
        BUILD["build_container"]
    end
    subgraph application [应用层]
        ORCH["DocumentationOrchestrator"]
        GRAPH["LangGraph 流水线"]
        WRITER["DocumentationWriterAgent"]
    end
    subgraph core [核心]
        MODELS["DocJobRequest ApiModel PagePlan"]
        PORTS["IProjectScanner ILanguageParser ILlmProvider"]
    end
    subgraph infra [基础设施]
        SCAN["ProjectScanner"]
        PARSE["PythonParser CSharpParser CppParser"]
        LLM["OpenAiCompatibleProvider"]
        MD["MarkdownSiteBuilder"]
        WEB["MdWebCliAdapter"]
    end
    CLI --> BUILD
    API --> BUILD
    BUILD --> ORCH
    ORCH --> GRAPH
    GRAPH --> WRITER
    ORCH --> PORTS
    GRAPH --> PORTS
    WRITER --> PORTS
    SCAN --> PORTS
    PARSE --> PORTS
    LLM --> PORTS
    MD --> PORTS
    WEB --> PORTS
    PORTS --> MODELS
```

一次任务的时序也可以画成序列图：

```mermaid
sequenceDiagram
    participant User as 用户
    participant CLI as Typer CLI
    participant Box as AppContainer
    participant Orch as 编排器
    participant Graph as LangGraph
    participant Ports as 端口与适配器
    User->>CLI: lightdocbot generate samples/python_toy
    CLI->>Box: build_container(config)
    CLI->>CLI: DocJobRequest(...)
    CLI->>Orch: run(request)
    Orch->>Graph: invoke(initial PipelineState)
    Graph->>Ports: scan / parse / emit / validate / generate
    Ports-->>Graph: scan, ApiModel, files, errors
    Graph-->>Orch: 含 DocJobResult 的状态
    Orch-->>CLI: DocJobResult
    CLI-->>User: Rich 表格
```

初学者误区是把这张图画成「文件夹越多越高档」。
文件夹只是圆的可见投影。
若 `core/models/api.py` 开始 import `langchain_openai`，你的圆已经破了，无论目录树看起来多么整齐。

另一个误区是「先把功能堆进一个文件，以后再分层」。
智能体项目的以后来得很快。
提示词、工具、配置、路由会在第一周缠在一起。
第一天就让依赖向内，成本是多写几个接口；第一周再拆，成本是重写测试和心理建设。

---

## 2.2 各包职责与应禁止的导入

`core` 拥有领域模型、枚举、端口，以及在「写文档」这门业务里有意义的形状。
它不应打开套接字，不应为密钥读环境变量，不应知道 Typer。
它甚至不应知道 YAML 文件长什么样。
`AppSettings` 虽然描述配置，描述的仍是领域里有意义的旋钮，加载过程则属于基础设施。

`application` 拥有用例与工作流：编排器、LangGraph 构建、写作者策略，以及针对端口表达的校验策略。
它可以依赖 `core` 的端口和模型。
它不应依赖 FastAPI 的请求模型，不应直接 `subprocess` 调 MDWeb，不应自己 `rglob` 磁盘——除非你已经决定把某段逻辑降级成临时脚手架，并计划很快把它推到适配器。

`infrastructure` 拥有肮脏的世界：文件系统、HTTP、子进程、具体解析器、YAML 合并。
它可以难看。
难看被限制在适配器里，是整洁架构真正的慈悲。
你不必把 `ast.unparse` 的失败处理写得像教科书，只要端口仍然返回 `list[ApiModule]`。

`composition` 是唯一被允许同时知道许多具体类的地方，因为它的工作就是接线。
`api` 与 `main.py` 里的 CLI 入口是翻译器。
翻译器可以认识 `DocJobRequest` 和 `AppContainer`，不应认识 `PythonParser`。

禁止导入比口号更有用。
不要从 `core` 导入 `httpx`。
不要从应用流水线节点导入 FastAPI 请求模型。
不要让语言解析器「因为也许想问一句」就去构造 LLM 客户端。
若解析器需要帮助，那帮助仍应是解析关切，而不是一次聊天会话。

下面是一份可以贴在代码评审清单上的对照。

```text
允许                                      禁止
PythonParser import ApiModule             ApiModule import PythonParser
PipelineNodes import IProjectScanner      PipelineNodes import FastAPI Request
api/app.py import DocumentationOrchestrator  DocumentationOrchestrator import GenerateRequest
composition import 所有具体适配器          core import composition
MarkdownSiteBuilder import PagePlan       PagePlan import MDWeb CLI 细节
```

若你不确定某次 import 合不合法，问一个具体问题：圆心是否因此必须跟着厂商一起升级？
答案为是，就不要 import。

---

## 2.3 组合根：`build_container` 作为接线图

LightDocBot 的依赖注入是手工且可见的。
打开 `src/lightdocbot/composition/container.py`。
它短到初学者应整文件读完。

```python
# 来自 src/lightdocbot/composition/container.py
@dataclass
class AppContainer:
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

请注意容器对外只露出两样东西。
调用者不需要知道扫描器存在，也能启动一次任务。
测试可以构造更窄的编排器，塞假扫描器和假发射器。
API 可为进程生命周期持有一个容器。
CLI 可按调用构建一次。

除非团队已经依赖「魔法」DI 框架，否则智能体项目开头请避免它们。
接线图本身就是文档。
打开组合模块的读者应能理解系统如何组装，而不必在十二个文件里追逐装饰器。
手工接线的成本是多写几行构造；收益是调试时能指着一个函数说「工人是在这里被雇来的」。

初学者练习：在纸上把 `build_container` 画成盒子和箭头。
每个被构造的对象一盒，箭头指向它被注入的地方。
画完后数一数，有没有箭头从编排器指回 FastAPI？
没有就对了。
若你的草图出现这种箭头，说明你把某段 HTTP 细节想成了领域的一部分。

---

## 2.4 门面方法：先发明动词，再发明车间

`DocumentationOrchestrator.run` 是每个入口表面都应说的那句话。
它从请求或设置解析 LLM 模式，为本次任务构造写作者，构建 `PipelineNodes`，编译图，用初始状态调用，并返回 `DocJobResult`。
异常变成失败结果；缺失的最终结果变成失败占位。

```python
# 来自 src/lightdocbot/application/services/documentation_orchestrator.py（课堂节选）
def run(self, request: DocJobRequest) -> DocJobResult:
    mode = request.llm_mode or self._settings.llm.mode
    request = request.model_copy(update={"llm_mode": mode})

    llm_provider = self._create_provider(mode)
    writer = DocumentationWriterAgent(
        llm_provider=llm_provider,
        emitter=self._emitter,
        agent_settings=self._settings.agent,
    )
    nodes = PipelineNodes(...)
    graph = build_documentation_graph(nodes)
    initial: PipelineState = {
        "request": request,
        "write_attempts": 0,
        "errors": [],
        "validation_errors": [],
    }
    final_state = graph.invoke(initial)
    return final_state.get("result")
```

门面稳定动词。
让 `run` 保持无聊。
若你暴露五个编排器助手「为了灵活」，通常是在泄漏本应藏在门面后的阶段。
CLI 不需要知道图里有没有 `build_api_model` 这个几乎空的节点。
HTTP 不需要知道写作者是 compact 还是 deep。
它们需要知道：给一个请求，还一个结果。

为本书新写一个对照用的「错误门面」，请不要学。

```python
"""book_examples/leaky_facade.py
反面教材：门面把车间工具箱整个递出去。"""

class LeakyOrchestrator:
    def __init__(self, scanner, parser, writer, mdweb) -> None:
        self.scanner = scanner
        self.parser = parser
        self.writer = writer
        self.mdweb = mdweb

    def scan_only(self, root):
        return self.scanner.scan(root)

    def parse_only(self, scan):
        return self.parser.build(scan)

    def write_only(self, model, plan, path):
        return self.writer.write_site(model, plan, path)
```

看起来很灵活。
过两个月，CLI 会调用 `scan_only` 再自己写一段合并逻辑，HTTP 会调用 `write_only` 却忘了校验。
你得到两套微妙不同的文档引擎。
真门面不是不灵活，它把灵活性留在车间内部和配置旋钮上，而不是留在五个半公开方法上。

---

## 2.5 从源码根到 `DocJobResult` 的端到端数据流

任务始于 `DocJobRequest`。
该对象携带源码根、输出根、项目标题、LLM 模式，以及是否跳过 LLM 增强或 HTML 生成等标志。
请求是领域形状的：它不知道自己来自 CLI 参数还是 JSON 体。

编排器接收请求并调用 LangGraph 流水线。
图的共享状态累积扫描结果、解析结果、合并后的 `ApiModel`、`PagePlan`、已写路径、校验发现与错误。
每个节点只返回自己拥有的那一小片更新。
结束时，编排器把流水线状态里的 `result` 取出，变成 CLI 表格或 HTTP JSON。

`PipelineState` 的字段名单值得当契约读。

```python
# 来自 src/lightdocbot/application/pipeline/state.py
class PipelineState(TypedDict, total=False):
    request: DocJobRequest
    scan: ProjectScanResult
    api_model: ApiModel
    page_plan: PagePlan
    markdown_dir: str
    html_dir: str
    validation_errors: list[str]
    write_attempts: int
    used_llm: bool
    result: DocJobResult
    errors: list[str]
    extras: dict[str, Any]
```

`total=False` 表示键是逐步填上的。
扫描节点不应假装自己已经有 `page_plan`。
这种逐步填空，比一个巨大的可变对象上随手设属性更易推理。
`extras` 是给调试用的口袋，正式路径应少用。
口袋一旦成为主通道，类型契约就回到了字典雾。

这对请求/结果契约，是你自己的智能体里应最先发明的东西。
其余一切，都只是如何履行该契约的实现细节。
还没有 `DocJobRequest` 就先画工具循环，顺序反了。

数据流也可以写成一条人话。

```text
DocJobRequest
  → scan: ProjectScanResult
  → parse/build: ApiModel
  → plan: PagePlan
  → write: markdown_dir + used_llm
  → validate: validation_errors
  → render: html_dir（可空）
  → finalize: DocJobResult
```

请大声念一遍。
若中途某步直接跳到「问模型整个仓库是什么」，你又把盘点和叙述粘回去了。

---

## 2.6 LangGraph 流水线节点速览

LightDocBot 的图刻意贴近操作者的心智清单。
打开 `src/lightdocbot/application/pipeline/graph.py`。

```python
# 来自 src/lightdocbot/application/pipeline/graph.py（课堂节选）
graph.add_node("scan_tree", nodes.scan_tree)
graph.add_node("parse_symbols", nodes.parse_symbols)
graph.add_node("build_api_model", nodes.build_api_model)
graph.add_node("plan_pages", nodes.plan_pages)
graph.add_node("write_markdown", nodes.write_markdown)
graph.add_node("validate_markdown", nodes.validate_markdown)
graph.add_node("render_html", nodes.render_html)
graph.add_node("finalize", nodes.finalize)

graph.set_entry_point("scan_tree")
graph.add_edge("scan_tree", "parse_symbols")
graph.add_edge("parse_symbols", "build_api_model")
graph.add_edge("build_api_model", "plan_pages")
graph.add_edge("plan_pages", "write_markdown")
graph.add_edge("write_markdown", "validate_markdown")
graph.add_conditional_edges(
    "validate_markdown",
    route_after_validate,
    {
        "write_markdown": "write_markdown",
        "render_html": "render_html",
    },
)
```

```mermaid
flowchart TD
    start([入口]) --> scan_tree
    scan_tree --> parse_symbols
    parse_symbols --> build_api_model
    build_api_model --> plan_pages
    plan_pages --> write_markdown
    write_markdown --> validate_markdown
    validate_markdown -->|有错误且 attempts 小于 1| write_markdown
    validate_markdown -->|否则| render_html
    render_html --> finalize
    finalize --> stop([结束])
```

扫描节点发现文件。
解析节点把文件变成结构化模块。
`build_api_model` 在当前实现里几乎是空的，因为合并已经发生在 `ApiModelBuilder`。
节点仍然留着，为了让图与心智清单对齐。
这种「为了清晰而留下的名字」对初学者是礼物，对过度优化者是刺。
请先接受礼物。

规划节点决定页面。
写入节点发出确定性 Markdown，并按配置选择是否增强。
校验节点检查站点规则，必要时在节点内部请求修复。
条件边可以把控制送回写入，但当前策略更偏节点内修复，以免图循环与节点内修复打成分裂脑。
收尾节点打包 `DocJobResult`。
HTML 生成挂在发布关切之后，通常发生在 Markdown 已足够可信、可以交给 MDWeb 的时候。

图的教育价值不在于图很时髦，而在于每个阶段都有名字、输入预期与失败故事。
线性脚本能做同样的事，但会把分支策略藏进不断生长的嵌套 `if`，直到没人愿意碰。
名字让你能说：「问题出在校验，不在解析。」
没有名字，日志里只剩一串堆栈。

---

## 2.7 节点怎样只更新自己拥有的切片

打开 `src/lightdocbot/application/pipeline/nodes.py` 的 `scan_tree` 和 `plan_pages`。
它们短，所以适合当教材。

```python
# 来自 src/lightdocbot/application/pipeline/nodes.py（课堂节选）
def scan_tree(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    scan = self._scanner.scan(request.source_root)
    return {"scan": scan}

def plan_pages(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    api_model = state["api_model"]
    title = request.site_title or self._settings.mdweb.site_title
    plan = self._page_planner.plan(api_model, site_title=title)
    return {"page_plan": plan}
```

返回值是一小片字典，不是整个状态的深拷贝。
扫描节点不碰 `page_plan`。
规划节点不重新扫描磁盘。
这种「只交作业里属于自己的那几题」降低了隐式耦合。
若扫描节点开始因为「顺便」去写 Markdown，阶段名字就成了谎言。

`write_markdown` 稍长，因为它要决定输出目录、调用写作者、累计尝试次数。
即便如此，它返回的键仍是自己拥有的那一组。

```python
# 来自 src/lightdocbot/application/pipeline/nodes.py（课堂节选）
return {
    "markdown_dir": str(markdown_dir),
    "write_attempts": attempts,
    "used_llm": used,
    "validation_errors": [],
}
```

写入成功后把 `validation_errors` 清空，是因为旧的校验结论不应污染新的一轮。
这些小决定都属于架构：状态怎样过期，怎样重置，怎样避免上次失败的幽灵。

初学者误区是把整个 `state` 当成全局变量，在节点里直接改传入对象。
LangGraph 的风格更接近「返回补丁」。
补丁让测试可以断言：规划节点的输出里没有意外的 `scan` 键改写。
全局可变状态让这种断言变得尴尬。

---

## 2.8 端口与适配器作为产品目录

端口是可替换能力的词汇表。
`IProjectScanner` 回答「哪些文件重要？」
`ILanguageParser` 回答「这个文件声明了什么公共 API？」
`IParserRegistry` 回答「谁来处理这个文件？」
`ILlmProvider` 回答「如何获得为本次部署配置好的聊天模型句柄？」
`IMarkdownEmitter` 回答「如何把计划和模型变成 Markdown 文件？」
`IMarkdownValidator` 回答「这些文件像不像一个可发布的站点？」
`ISiteGenerator` 回答「如何把 Markdown 变成 HTML？」

适配器用真实机制实现这些端口。
文件系统扫描器遍历目录树。
Python 解析器使用 `ast`。
OpenAI 兼容提供者包装 LangChain 聊天客户端，并做本地 URL 规范化与可选的关闭思考参数。
MDWeb 适配器带超时地拉起子进程。

创建自己的智能体时，先写端口签名，再写适配器。
若你离开某个厂商库就描述不清能力，端口多半太具体了。
「获得聊天模型句柄」是能力。
「构造 `ChatOpenAI`」是厂商细节，应留在适配器。

下面是一个为本书新写的端口形状练习，主题换成「读取测试报告」，但纪律相同。

```python
"""book_examples/ports_for_another_agent.py
先写词汇表，再写实现。"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class IReportParser(ABC):
    @abstractmethod
    def parse(self, path: Path) -> dict[str, Any]:
        """把原始输出变成结构化报告。"""


class IReportPublisher(ABC):
    @abstractmethod
    def publish(self, markdown_dir: Path) -> Path:
        """发布已校验的 Markdown，返回发布位置。"""
```

写完这两个方法名，你已经能测试应用层。
塞一个返回固定字典的假解析器，断言规划后的页面数。
不必等真正的 pytest 日志格式解析写完。
这就是端口给初学者的最大礼物：允许诚实的假对象，而不是允许「等我先接好云端再测」。

---

## 2.9 解析端口如何保护圆心

打开 `src/lightdocbot/core/ports/parser.py`。
策略接口只有三件事：我是哪种语言、我能不能处理这个路径、给我源码还我模块列表。

```python
# 来自 src/lightdocbot/core/ports/parser.py（课堂节选）
class ILanguageParser(ABC):
    @property
    @abstractmethod
    def language(self) -> Language: ...

    @abstractmethod
    def can_parse(self, path: Path) -> bool: ...

    @abstractmethod
    def parse_file(self, path: Path, source: str) -> list[ApiModule]: ...
```

`BaseLanguageParser` 用模板方法补上共享骨架：扩展名门禁、异常捕获、失败时返回空列表。
子类只实现 `_parse_source`。
共享错误策略正是模板的意义：某一语言的怪语法不该炸飞整次任务。

```python
# 来自 src/lightdocbot/infrastructure/parsing/base.py（课堂节选）
def parse_file(self, path: Path, source: str) -> list[ApiModule]:
    try:
        return self._parse_source(path, source)
    except Exception:
        logger.exception("Failed to parse %s with %s", path, type(self).__name__)
        return []
```

返回空列表而不是抛出，是产品决策。
大仓库里总会有一份生成文件或一份编码奇怪的脚本。
让整次文档任务为它殉葬，操作者会关掉工具。
把失败写进日志，继续盘点其余文件，操作者还能得到百分之九十五的站点。
百分之九十五带日志，好过百分之零带堆栈。

注册表把策略收成清单。

```python
# 来自 src/lightdocbot/infrastructure/parsing/parser_registry.py（课堂节选）
@classmethod
def with_defaults(cls) -> ParserRegistry:
    return cls([PythonParser(), CSharpParser(), CppParser()])

def resolve(self, source_file: SourceFile) -> ILanguageParser | None:
    for parser in self._parsers:
        if parser.can_parse(source_file.path):
            return parser
    return None
```

新语言到来时，你加策略并注册，而不是去改规划器和 FastAPI。
这是策略模式的日常形态，不是面试题里的动物叫声。

---

## 2.10 扫描器：无聊的地方必须无聊

`ProjectScanner` 的规则几乎可以当配置朗读：这些扩展名要，这些目录名不要。
无聊是优点。
扫描器一旦开始「聪明地猜测哪份文件像 API」，你又把盘点权交给了启发式，下一步就会有人建议把启发式换成模型。

```python
# 来自 src/lightdocbot/infrastructure/scanning/project_scanner.py（课堂节选）
_EXTENSION_LANGUAGE = {
    ".py": Language.PYTHON,
    ".cs": Language.CSHARP,
    ".h": Language.CPP,
    ".hpp": Language.CPP,
    ".cpp": Language.CPP,
}
```

排除目录来自 `ScanningSettings`：`.git`、`node_modules`、`bin`、`obj`、`__pycache__`、`.venv` 等。
初学者常忘虚拟环境。
忘了的结果是解析器在第三方库里游泳，任务变慢，文档变得既巨大又无用。
默认排除名单是架构，不是运维备忘。

扫描失败的一种合法方式是根目录不存在。
那时抛 `FileNotFoundError` 是合理的，因为任务尚未开始，入口表面应把它翻译成 CLI 报错或 HTTP 400。
另一种失败是单个文件 `stat` 失败，那时记录大小为 0 并继续。
粒度不同，反应不同。
架构要为不同粒度准备不同的失败故事。

练习：给扫描器写一个你自己的排除理由。
例如你打算扫描含有 `generated/` 的仓库。
应改 `ScanningSettings.exclude_dirs`，还是改解析器去跳过生成标记？
优先改排除名单。
解析器应假设送到它面前的文件值得一读。
让解析器承担过滤，会把 I/O 策略泄漏进语言策略。

---

## 2.11 配置分层与顺序为何重要

设置分层到达。
`config/default.yaml` 可移植且可安全提交：描述行为，却不嵌入某个开发者的绝对路径或 API 密钥。
`config/local.yaml` 是机器本地、被 gitignore、在普通操作者覆盖时后合并。
环境变量提供密钥与 CI 的最后一公里，尤其是云端 API 密钥。

打开 `src/lightdocbot/infrastructure/config_loader.py` 的加载顺序注释。
它写得很直白：default → 可选 `--config` → local.yaml → 环境覆盖。
`local.yaml` 在文件层最后出现，是为了避免共享配置把本机模型 URL 盖掉。

```python
# 来自 src/lightdocbot/infrastructure/config_loader.py（课堂节选）
raw = _load_yaml(default_config_path())
if config_path is not None:
    raw = _deep_merge(raw, _load_yaml(Path(config_path)))
raw = _deep_merge(raw, _load_yaml(local_config_path()))
raw = _apply_env_overrides(raw)
settings = AppSettings.model_validate(raw)
return _resolve_settings_paths(settings, root=root)
```

合并顺序是架构的一部分。
若默认值覆盖了本地值，操作者会以为本地模型 URL 已生效，而进程却默默连向别处。
这种 bug 不会抛异常，所以比崩溃更危险。
LightDocBot 的教训很直白：可移植默认在前，私有覆盖在后，永远不要提交私有层。

路径解析同样属于架构。
相对路径相对仓库根展开，而不是相对「你碰巧启动进程的目录」。
否则配置会得上经典病：在我机器上能跑，因为我总是在正确的文件夹里敲命令。
`mdweb` 这种裸命令名保持原样，好走 PATH，这是另一条小缝。

密钥不要写进 YAML 正文。
`api_key_env` 指出变量名，真正的值留在 `.env` 或部署环境。
`GET /config` 返回脱敏摘要，不返回密钥。
能安全公布的配置才是可操作的配置；把密钥打进日志，是智能体项目常见的自伤。

---

## 2.12 失败模式与优雅降级

只描述幸福路径的智能体架构是虚构。
LightDocBot 预期多种可恢复失败。
模型服务可能宕机。
deep agent 可能撑爆极小上下文。
单页增强可能返回空内容。
MDWeb 在恶劣环境下可能挂起。
写入后校验可能发现断链。

应对是刻意的。
`--skip-llm` 产出确定性文档。
deep 可降级到 compact。
compact 失败可降级到确定性基线。
错误累积进结果而不是总让进程崩溃。
HTML 生成可跳过。
子进程包超时。
这不是悲观，而是让文档智能体在普通笔记本上仍然有用的方式。

打开 `finalize` 看产品如何把错误写成状态。

```python
# 来自 src/lightdocbot/application/pipeline/nodes.py（课堂节选）
errors = list(state.get("errors") or [])
validation = list(state.get("validation_errors") or [])
if validation:
    errors.extend(validation)
status = JobStatus.SUCCEEDED if not errors else JobStatus.FAILED
```

磁盘上可能已经有 Markdown 和 HTML，状态仍可能是失败。
这是诚实：产物存在不等于任务完全成功。
CLI 把非成功映射为非零退出码，方便脚本。
HTTP 更倾向返回 200 加上 `status=failed` 和错误列表，因为请求已经变成了有意义的任务。
两种选择都要写进契约，不要让调用者猜。

再看写作者失败时的宪法性语句。

```python
# 来自 src/lightdocbot/application/agents/doc_writer.py（课堂节选）
except Exception as exc:
    logger.warning(
        "Compact LLM writer failed (%s). Keeping deterministic Markdown baseline.",
        exc,
    )
    return False
```

异常被吃掉，基线被保留，布尔值告诉上层「增强没发生」。
初学者会担心「吃掉异常不专业」。
专业与否取决于契约。
若契约说增强是可选装修，那么装修失败就应留下毛坯房，而不是把房子拆了。
若契约说增强是必须，那才应让任务失败。
LightDocBot 明确选择前者。
你的智能体可以选后者，但必须写下来，不能靠情绪决定。

---

## 2.13 把架构读成一个故事

想象一条垂直切片。
用户输入 generate 命令。
Typer 构建 `DocJobRequest`。
组合根已把依赖端口的图节点接到编排器。
扫描适配器读磁盘。
解析器填满 `ApiModel`。
规划器发出 `PagePlan`。
写作者在保护签名的规则下产出 Markdown。
校验器检查站点。
MDWeb 可能渲染 HTML。
结果对象回到 CLI 做 Rich 打印，或回到 FastAPI 变成 JSON。

若你能不看仓库、在白板上重画这个故事，你就准备好实现第 3 章的配置与 HTTP 表面了——因为你终于知道那些表面不该拥有什么。
它们不该拥有解析策略，不该拥有页面计划，不该拥有提示词。
它们只拥有翻译。

把故事写成检查表，便于你带去自己的项目。

```text
1. 谁把外部输入翻译成领域请求？
2. 谁接线，谁被禁止接线？
3. 谁拥有事实，谁拥有散文，谁拥有网站？
4. 阶段有没有名字？
5. 失败是累积还是崩溃？
6. 离线时还有没有产品？
7. 换厂商要改几层？
```

七个问题都能回答，架构就算立住了。
有一个回答成「模型看着办」，那里就是下一处要切开的粘连。

---

## 2.14 反模式目录：请在自己的草稿里对照

反模式一：上帝提示词。
一份覆盖扫描规则、签名格式、主题色彩和幽默口吻的超级提示。
切开它。
规则进配置或解析器，格式进发射器，色彩进 MDWeb，口吻进写作者提示。

反模式二：隐式全局模型客户端。
模块顶层 `chat = ChatOpenAI(...)`，谁想用谁 import。
测试无法替换，配置无法分层，本地与云端缠死。
改成 `ILlmProvider` 并由组合根注入。

反模式三：在解析器里调用模型「补全看不懂的语法」。
这会让解析结果不可复现，并让离线路径瘫痪。
看不懂就返回空，把边界写进文档。

反模式四：校验只靠再问一次模型「你写得对不对」。
模型不适合当自己的审计员。
用计划、front matter、链接和签名存在性做机械校验。

反模式五：为每一种入口复制一套流水线。
CLI 一套，HTTP 一套，以后 Notebook 再来一套。
三套会分叉。
门面必须先于第二扇门出现。

反模式六：把 `core` 建成杂物层。
凡是暂时不知道放哪的工具函数都扔进去，圆心会变成新的全局。
圆心只放领域含义。
字符串处理若只为某个适配器服务，就留在那个适配器。

反模式七：过早引入消息总线、微服务、多进程 worker。
LightDocBot 的 generate 路由是同步的，这是诚实。
需要队列时再加持久化与轮询，并启用已预留的 `JobStatus`。
先把同步门面做对，异步才有稳定的内核可以搬。

---

## 2.15 逐步练习：用假对象跑通「迷你编排」

这个练习不启动 LangGraph，也能让你感受组合根。
目标是：扫描 → 解析 → 渲染基线，全部针对端口，最后用假对象测试。

```python
"""book_examples/mini_orchestrator.py
课堂迷你门面：只有三个工人。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.scan import ProjectScanResult
from lightdocbot.core.ports.parser import IParserRegistry
from lightdocbot.core.ports.scanner import IProjectScanner


@dataclass
class MiniResult:
    module_count: int
    markdown: str


class MiniOrchestrator:
    def __init__(
        self,
        scanner: IProjectScanner,
        registry: IParserRegistry,
        render,
    ) -> None:
        self._scanner = scanner
        self._registry = registry
        self._render = render

    def run(self, root: Path) -> MiniResult:
        scan: ProjectScanResult = self._scanner.scan(root)
        modules = []
        for source_file in scan.files:
            parser = self._registry.resolve(source_file)
            if parser is None:
                continue
            text = Path(source_file.path).read_text(encoding="utf-8")
            modules.extend(parser.parse_file(source_file.path, text))
        model = ApiModel(
            project_name=root.name,
            root=str(root),
            modules=modules,
            languages=list(scan.languages),
        )
        markdown = self._render(model)
        return MiniResult(module_count=len(model.modules), markdown=markdown)
```

然后写一个根本不读盘的扫描器，像前置章里的 `FakeScanner`。
再写一个只认识 `.py`、返回固定模块的假解析器。
测试断言：`module_count == 1`，并且 markdown 里包含你埋下的函数名。
做完这件事，你就已经在架构层面理解了 LightDocBot，尽管还没有图、没有 MDWeb、没有 LLM。

把迷你门面留着。
读到第 3 章时，试着给它加一个 FastAPI 翻译器，仍然不要让路由认识假解析器。
翻译器只认识 `MiniOrchestrator.run`。
若你能做到，第 3 章的主课你已经提前毕业一半。

---

## 2.16 逐步练习：为一次失败选择反应

给出四种失败，请先不看仓库，写下你的反应：崩溃、跳过、降级还是标记失败但仍保留产物。

失败 A：源码根路径指向一个文件而不是目录。
失败 B：一百个文件中有一个编码坏了，读不出来。
失败 C：llama.cpp 连接被拒绝。
失败 D：MDWeb 可执行文件不在 PATH 上，但 Markdown 已写完。

参考答案与 LightDocBot 的精神对齐，细节以代码为准。
A 应在入口拒绝，任务不要开始。
B 应跳过坏文件并继续，日志里留下警告。
C 应留下确定性基线，结果里记录增强失败或直接走 `--skip-llm` 的操作习惯。
D 应允许 `--skip-html`，或在结果里记录发布失败同时保留 Markdown。

若你对 A 选择「让扫描器随便抛，反正有堆栈」，HTTP 客户端会看到 500 而不是 400。
若你对 C 选择「整进程退出」，离线课堂无法进行。
失败反应是架构，不是异常处理点缀。

再补一个容易争论的 E：校验发现两页缺 front matter。
LightDocBot 会尝试修复，仍失败则把校验错误并入结果并标记失败。
产物可能仍在。
这种「失败但可检查」比默默发布坏站点更尊重读者。

---

## 2.17 类比：乐团、海关与电路保险丝

把端口想成乐团声部。
扫描是打击乐，给整个曲子定速度：有哪些文件要处理。
解析是各个乐器组，按谱（语言）演奏，但交出的都是同样格式的音符（`ApiModule`）。
写作者是独唱，允许情感，却不能改谱上已经写死的音高（签名）。
指挥是编排器。
听众入口是两扇门，大厅只有一个。
若独唱开始指挥打击乐，现场会乱。

把依赖规则想成海关。
圆心是国境以内。
适配器是口岸。
厂商库是外国货车，必须在口岸卸货，换成国内的托盘（领域模型）。
允许外国货车直接开到首都（`core`），你就不再拥有海关。

把降级想成电路里的保险丝。
增强回路烧掉时，保险丝断开增强，照明（基线文档）仍在。
没有保险丝的智能体，一次模型故障就会让整栋楼停电。
初学者常把保险丝当成「功能不完整」而拆掉。
请把保险丝当成产品能在笔记本上生存的原因。

三个类比都在说同一件事。
职责要有边界，边界上要有转换，转换失败要有剩下的可用状态。
这就是高层架构。
它比选择 LangGraph 还是纯函数管道更本质。
图只是让边界有名字。

---

## 2.18 从零搭建时建议的发明顺序

请把这个顺序抄下来，哪怕你暂时跳过某些库。

第一，写出 `DocJobRequest` 与 `DocJobResult` 的字段名单。
第二，写出 `ApiModel` 家族。
第三，写出端口方法签名，每个端口不超过三四个方法。
第四，写出一个假扫描器和一个假解析器，用测试锁住规划或渲染。
第五，写出确定性发射器，跑通 `--skip-llm` 的精神，即便命令行还不存在。
第六，写出组合根和门面 `run`。
第七，给门面接上 CLI。
第八，再接 HTTP。
第九，接真实 LLM 适配器，先 compact。
第十，若模型窗口足够，再考虑工具循环。
第十一，接站点生成器。
第十二，才把线性调用换成带名字的图，若线性已经开始分叉。

LightDocBot 仓库呈现的是第十二步之后的样子。
不要误以为作者从第一天就先画了 LangGraph。
课堂展示的是稳定后的结构，不是日记原件。
你从零搭建时，应按发明顺序走，按稳定结构停。
两者并不矛盾。

若你颠倒顺序，典型症状是：还没有 `ApiModel` 就在调 `create_deep_agent`。
那不是先进，那是把作业交给了一个尚未认识题目的学生。

---

## 2.19 初学者问得最多的架构问题

问：我只有一个解析器，还需要注册表吗？
答：一个解析器时，直接注入即可。
第二种语言出现的那一天再引入注册表。
过早的注册表是模式收藏。

问：`build_api_model` 节点几乎是空的，为什么不删？
答：因为图首先是给操作者和未来的你读的。
空节点是对齐心智模型的价签。
若它开始让你痛苦，可以删，但要同时改文档里的阶段名单，避免口头禅和图分叉。

问：应用层能不能 import `ParserRegistry` 具体类？
答：当前仓库里编排器依赖的是 `IParserRegistry` 端口。
组合根才认识 `ParserRegistry.with_defaults()`。
请保持这刀。
应用层一旦认识具体类，测试假对象就要开始伪造实现细节。

问：配置模型为什么放在 `core` 而不是 `infrastructure`？
答：因为旋钮有领域含义：`writer_mode`、`max_context_chars`、扫描扩展名。
加载 YAML 的过程才是基础设施。
含义与加载分开，圆心才能谈论旋钮而不谈论磁盘。

问：我能把写作者直接做成图上的十个节点吗？
答：能，但会把「如何写一页」和「任务阶段」混在一张图上。
LightDocBot 选择外层图管规程，内层 harness 管专家。
两张图都画，比一张超级图更可读。

问：整洁架构是不是太重？
答：对「一个下午的脚本」确实太重。
对「要活过六个月、要有两扇门、要换模型」的智能体，它几乎是最轻的一种活法。
重的不是文件夹，重的是没有边界之后的返工。

---

## 2.20 一张图，两种循环，不要画成一团

外层 LangGraph 是操作规程：扫描、解析、规划、写入、校验、渲染、收尾。
内层 deep 写作者才是工具循环：列出模块、取符号、读页面、写页面。
两层都叫「图」或「循环」，初学者容易把它们画成同一张蜘蛛网。

请强制自己画两张。
第一张用横排箭头，节点是阶段名字，不许出现工具名。
第二张只用在 deep 模式，节点是工具名，并且明确它发生在 `write_markdown` 内部。
compact 模式没有第二张图，只有「对每一页做一次 `invoke`」。

```text
外层：scan → parse → plan → write → validate → render → finalize
                              │
                              ├─ compact：for page in plan: chat(page)
                              └─ deep：agent ⇄ tools（仍在 write 内部）
```

这种画法能防止一种常见返工：有人把 `get_symbol` 提升成外层图节点，于是每次任务无论是否启用 deep 都要准备工具。
工具是专家的扳手，不是车间的传送带。
传送带应在专家请假时仍然运转。
这正是 `--skip-llm` 能成立的几何原因。

练习：假设你要加一个「统计本次解析耗时」的需求。
它应成为外层节点、写作者工具，还是 `finalize` 里的附加字段？
优先考虑状态上的附加字段或日志，而不是新工具。
耗时是任务元数据，不是符号事实，也不是散文。
放错层会逼模型去「感觉一下快不快」。

---

## 2.21 手工依赖注入怎样写测试

组合根可见，测试才好写。
下面是为本书新写的测试草图，展示如何绕过 `build_container`，直接给门面塞假工人。
它不是仓库里现成的测试文件，但精神与 `tests/` 下的编排测试一致。

```python
"""book_examples/test_mini_run.py
绕过真实磁盘与真实模型。"""

from pathlib import Path

from lightdocbot.core.enums import Language
from lightdocbot.core.models.scan import ProjectScanResult, SourceFile
from lightdocbot.core.ports.scanner import IProjectScanner


class OneFileScanner(IProjectScanner):
    def scan(self, root: Path) -> ProjectScanResult:
        rel = "ops.py"
        return ProjectScanResult(
            root=root,
            files=[
                SourceFile(
                    path=root / rel,
                    relative_path=rel,
                    language=Language.PYTHON,
                    size_bytes=10,
                )
            ],
            languages=[Language.PYTHON],
            skipped_dirs=[],
        )


def test_scanner_reports_python(tmp_path: Path) -> None:
    scan = OneFileScanner().scan(tmp_path)
    assert scan.file_count == 1
    assert scan.languages == [Language.PYTHON]
```

请注意测试没有启动 uvicorn，没有加载 `default.yaml`，没有连接 8080 端口。
架构若强迫你启动全世界才能断言「扫描结果包含 Python」，端口就还不够窄。
窄端口让测试便宜。
便宜的测试才会被常常跑。
常常跑的测试才能保护圆心。

初学者误区是先写「端到端启动真模型」的测试，再抱怨测试太慢所以不写了。
请把测试分成三层：端口级假对象、适配器级真实磁盘小夹具、偶尔一次跳过 LLM 的生成。
真模型测试可以存在，但不应成为你唯一的网。
网太贵，就会破着过夜。

---

## 2.22 读完本章你应能做到什么

你应能画出依赖圆，并列出至少五条禁止导入。
你应能解释组合根为什么可以认识具体类，而 `core` 不能。
你应能不看代码说出图上的主要节点顺序。
你应能为源码根不存在、单文件读失败、模型宕机、HTML 工具缺失各选一种失败反应。
你应能用假扫描器和假解析器描述一次测试，而不启动网络。
你应能把「先发明请求/结果契约」说成从零搭建的第一步，而不是把「先接 LangGraph」说成第一步。

自检：合上书，在纸上画从 `lightdocbot generate` 到 `index.md` 的箭头。
箭头上只允许出现对象名：`DocJobRequest`、`ProjectScanResult`、`ApiModel`、`PagePlan`、Markdown 路径、`DocJobResult`。
若你画着画着出现了 `ChatOpenAI`，把它擦掉，问自己它到底属于哪一个端口。
擦得掉，架构就还在。
擦不掉，说明厂商已经坐进了圆心。

第 3 章会打开 FastAPI 与 Pydantic。
那是外缘和圆心共用同一类型工具、却回答不同问题的地方。
你现在已经知道外缘不该拥有解析器。
带着这道禁令去读 HTTP，路由设计会简单得多。

离开本章之前，再把禁止导入读一遍，当作口令。
`core` 不认识 `httpx`。
流水线节点不认识 FastAPI。
解析器不构造聊天客户端。
CLI 不直接 new 一个 C# 解析器。
组合根可以认识大家，但也只负责介绍大家认识，不负责在介绍会上把活干完。
口令能背，蓝图才算带上了身。

---

## 2.23 端口清单：圆心真正对外说的话

第 2 章前半把圆画出来了。
现在把圆心的「开口」点名。
LightDocBot 的端口不多，少到你可以在一张卡片上抄完。
少是优点。
每个端口对应一种外面的脏活，而不是对应一个厂商产品名。

打开 `src/lightdocbot/core/ports/__init__.py`。
导出名单几乎就是产品能力目录：

```python
# 来自 src/lightdocbot/core/ports/__init__.py
from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.core.ports.markdown import IMarkdownEmitter, IMarkdownValidator
from lightdocbot.core.ports.mdweb import ISiteGenerator
from lightdocbot.core.ports.parser import ILanguageParser, IParserRegistry
from lightdocbot.core.ports.scanner import IProjectScanner
```

请用业务语言把每一条读成一句人话。
`IProjectScanner` 问：这棵树里有哪些该解析的文件？
`ILanguageParser` 问：这个文件声明了哪些模块？
`IParserRegistry` 问：谁来处理这个扩展名？
`IMarkdownEmitter` 问：请把页面写进这个目录。
`IMarkdownValidator` 问：计划里的页面是否都合法？
`ISiteGenerator` 问：请把 Markdown 变成 HTML。
`ILlmProvider` 问：请给我一个这次任务能用的聊天模型。

注意它们都不问「怎么实现」。
扫描器内部用 `rglob` 还是用 `os.walk`，圆心不关心。
发射器内部用字符串拼接还是用模板引擎，圆心不关心。
LLM 适配器内部用 `httpx` 还是用官方 SDK，圆心不关心。
圆心只关心答案的形状。
形状稳定，适配器才有资格更脏。

初学者常把端口写成「包一层空壳，里面还是同一个具体类」。
那不是端口，那是改名。
真正的端口要让测试能用十行假对象替代真实磁盘。
若你的假扫描器必须启动真实文件系统才能满足类型，端口就还不够窄。

下面这份教学假对象只存在于本章。
它证明 `IProjectScanner` 可以在内存里回答问题。

```python
"""book_examples/memory_scanner.py
圆心只问清单，不问磁盘。"""

from pathlib import Path

from lightdocbot.core.enums import Language
from lightdocbot.core.models.scan import ProjectScanResult, SourceFile
from lightdocbot.core.ports.scanner import IProjectScanner


class MemoryScanner(IProjectScanner):
    def scan(self, root: Path) -> ProjectScanResult:
        return ProjectScanResult(
            root=root,
            files=[
                SourceFile(
                    path=root / "calculator" / "ops.py",
                    relative_path="calculator/ops.py",
                    language=Language.PYTHON,
                    size_bytes=42,
                )
            ],
            languages=[Language.PYTHON],
            skipped_dirs=[".venv"],
        )
```

假对象返回的是 `ProjectScanResult`，不是 dict。
形状属于圆心。
这就是端口存在的全部理由。

---

## 2.24 失败反应：每种事故该停在哪一层

架构图如果只画幸福路径，它只是一张海报。
真正贵的决定是：出事以后谁负责、产物留不留、状态怎么说。
LightDocBot 把几类事故钉在不同层上。
请把这张表当成从零搭建时的默认政策，而不是事后补丁。

源码根不存在。
扫描器在 `ProjectScanner.scan` 里立刻抛 `FileNotFoundError`。
这不是「软失败」。
没有树，就没有盘点；没有盘点，后面所有阶段都在演戏。
让失败发生在入口，操作者才知道自己把路径写错了。

单个源文件读失败或解析失败。
`ApiModelBuilder` 对读失败记警告并跳过该文件。
`BaseLanguageParser.parse_file` 对解析异常返回空列表。
任务继续。
原因很具体：真实仓库里总会有生成代码、半截草稿、编码奇怪的文件。
让一棵树里的一个坏文件杀死整次文档任务，产品就没法进 CI。

没有解析器认领的文件。
注册表返回 `None`，构建器在 debug 日志里跳过。
README、lockfile、图片都不该让任务失败。
扫描器已经按扩展名滤过一轮；注册表是第二道礼貌的门。

语言模型创建失败或调用失败。
写作者先已经发射了确定性基线。
compact 失败留下基线。
deep 创建或调用失败降级到 compact。
`--skip-llm` 则根本不进写作者的聊天路径。
模型是可选项，不是地板。

校验失败。
`validate_markdown` 在重试预算内调用 `repair_site`，然后再次校验。
残留错误进入 `finalize`。
任务可以带着 Markdown 和 HTML 被标成 `FAILED`。
诚实的失败比假装成功更有用。

MDWeb 二进制缺失或超时。
适配器抛出带操作提示的错误。
操作者可以用 `--skip-html` 把发布从本次任务里拿掉。
Markdown 仍然是产品。

请把这些反应写成你自己智能体的「事故手册」。
手册比口号能活得久。
口号说「要鲁棒」。
手册说「解析失败返回空列表，不要抛到编排器」。

下面这个最小例子只存在于本章，用来把「软失败」写成可运行的直觉。

```python
"""book_examples/soft_parse.py
坏文件不应中止整次任务。"""

from pathlib import Path


def parse_or_skip(path: Path, parse) -> list:
    try:
        return parse(path, path.read_text(encoding="utf-8"))
    except OSError:
        return []
    except SyntaxError:
        return []
```

真实基类比这更完整：它记录异常，返回空列表，并让日志带上解析器类名。
精神相同。
单个文件的语法错误，不是整棵树的死刑判决。

---

## 2.25 用 `python_toy` 看对象如何换手

架构如果不能在玩具样本上走一遍，就还是抽象画。
打开 `samples/python_toy`。
它小到你可以在纸上列出全部公共符号：自由函数 `add`、`divide`，类型 `Calculator`，属性 `value`，方法 `add` 与 `reset`。

一次 `--skip-llm --skip-html` 的任务里，对象按这个顺序换手。

`DocJobRequest` 带着源码根走进编排器。
`IProjectScanner` 交出 `ProjectScanResult`，里面至少有 `calculator/ops.py`。
`ApiModelBuilder` 向注册表要 `PythonParser`，交出 `ApiModel`。
`PagePlanner` 交出 `PagePlan`，相对路径形如 `index.md`、`python/index.md`、`python/calculator.ops/index.md`、`python/calculator.ops/types/Calculator.md`。
`IMarkdownEmitter.emit_deterministic` 把页面写到磁盘。
`IMarkdownValidator` 返回空错误列表。
`finalize` 把计数填进 `DocJobResult`。

请注意这条链上没有聊天模型。
也没有 DeepAgents。
也没有 MDWeb。
这就是「圆心稳定、边缘可缺席」的现场证明。

下面这段实验室代码故意不走 CLI，好让你看见换手而看不见框架。

```python
"""book_examples/toy_handoff.py
不启动图，也能把玩具样本变成 Markdown。"""

from pathlib import Path

from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.infrastructure.markdown.site_builder import MarkdownSiteBuilder
from lightdocbot.infrastructure.markdown.validator import MarkdownSiteValidator
from lightdocbot.infrastructure.parsing.parser_registry import ParserRegistry
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


def emit_toy(root: Path, out: Path) -> list[str]:
    scan = ProjectScanner().scan(root)
    model = ApiModelBuilder(ParserRegistry.with_defaults()).build(
        scan, "python_toy"
    )
    plan = PagePlanner().plan(model, site_title="Python Toy API")
    MarkdownSiteBuilder().emit_deterministic(model, plan, out)
    return MarkdownSiteValidator().validate(out, plan)


if __name__ == "__main__":
    errors = emit_toy(
        Path("samples/python_toy"),
        Path("/tmp/lightdocbot-toy-md"),
    )
    print(errors)
```

若打印出 `[]`，你已经在架构层面证明了产品地板。
图、CLI、HTTP、LLM 都是加在这条链外面的门。
门可以锁上。
链不能断。

把这段代码跑通之后，再去读 `DocumentationOrchestrator.run`。
你会发现编排器并没有发明第二条链。
它只是把同一批工人安排进一张有名字的图，并在末尾把状态折成 `DocJobResult`。
门面的工作是翻译与收口，不是另起炉灶。

---

## 2.26 组合根之外，接线最容易悄悄长出来

`build_container` 短，是因为它拒绝做业务。
危险通常不发生在这个文件里。
危险发生在有人觉得「反正只要再 new 一次」。

典型事故有四种。

第一种：CLI 自己构造 `PythonParser`。
看起来能少一次注入。
结果是命令行与 HTTP 开始分叉。
有一天你给 C++ 加了扩展名，HTTP 路径更新了，CLI 忘了。
组合根存在，就是为了让这种分叉没有地方长。

第二种：写作者直接 import `ChatOpenAI`。
提示词立刻和厂商绑死。
本地 llama.cpp 与云端端点本应只是配置差异，现在变成两套写作者。
端口 `ILlmProvider` 就是为了阻止这件事。

第三种：解析器为了「补一段说明」去调用模型。
盘点与叙述重新粘在一起。
你又回到第 1 章那个会说谎的智能体。
解析器只许返回 `list[ApiModule]`。

第四种：工具函数为了「再确认一遍文件」去重入扫描器。
deep 写作者于是拥有第二条盘点路径。
两条路径会打架。
工具只许读本次任务已经放进 `ApiModel` 与 `PagePlan` 的真相。

下面这份反面教材只存在于本章。
请把它当成代码评审时要拦下来的形状。

```python
"""book_examples/leaky_writer.py
反面教材：写作者自己 new 聊天客户端。"""

from langchain_openai import ChatOpenAI


class LeakyWriter:
    def __init__(self) -> None:
        self._model = ChatOpenAI(
            base_url="http://127.0.0.1:8080/v1",
            model="local-model",
        )
```

对照真实写作者：
`DocumentationWriterAgent` 接收 `ILlmProvider`。
聊天模型在需要时才 `create_chat_model()`。
`--skip-llm` 路径甚至可以不创建。
厂商名字停在基础设施里。

接线只允许在组合根变长。
业务方法里出现 `ChatOpenAI(`、`subprocess.run(`、`yaml.safe_load(`，就要问：这是不是该推回适配器。

---

## 2.27 读完蓝图之后，不要立刻去改提示词

本章结束时，你手里应该是一张图，不是一串框架名。
图上有圆心、应用、适配器、外缘。
图上有禁止导入。
图上有事故手册。
图上有 `python_toy` 的换手顺序。

下一步不是打开 `prompts.py` 把句子写得更漂亮。
下一步是第 3 章：看 FastAPI 与 Pydantic 怎样把外缘的 JSON 翻译成圆心已经认识的 `DocJobRequest`。
提示词要等到解析器、规划器、发射器都已经能在离线模式下交出站点之后，才值得调。

若你现在就去调提示词，你是在给一个还没有地板的房子选窗帘。
窗帘可以很美。
房子仍会漏。

自检题，写在纸上再翻页。

第一题：从 `lightdocbot generate` 到 `index.md`，哪五个对象必须依次出现？
第二题：哪三个失败必须软处理，哪两个失败必须硬停止？
第三题：组合根认识 `MdWebCliAdapter`，编排器为什么只认识 `ISiteGenerator`？
第四题：若你删除整个 `application/agents/` 目录，`--skip-llm` 还应不应该成功？

第四题的答案必须是「应该」。
写作者是专家。
专家可以请假。
车间的传送带不能因为专家请假而停转。
这就是 LightDocBot 高层架构要教给你的最后一句人话。
