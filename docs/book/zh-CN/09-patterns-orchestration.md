---
title: 架构模式与组件编排
order: 9
---

# 第 6 章 — 架构模式与智能体编排

模式在给「你本来就需要做的决定」命名时有用。
模式在变成强迫每个文件贴上教材标签的寻宝游戏时有害。
LightDocBot 使用一套能干净映射到真实模块的小目录。
本章讲授这套目录，好让你从零搭建智能体时能复现同样的决定，而不是在面试里背模式名。

请把本章当成第 2 章的施工手册。
第 2 章画圆。
本章给圆上的每个工人发工牌，并演示他们如何在一次任务里交接，而不围成环。
工牌上的名字来自经典设计模式，但例子全部来自本仓库：
`documentation_orchestrator.py`、`pipeline/`、`page_planner.py`、`parser_registry.py`、`composition/container.py`，以及写作者门面。

初学者不需要先读完一本模式大全。
你只需要在「这里出现了第二种做法」时，愿意给做法一个稳定的名字，并愿意把名字钉在一个文件上。
一个解析器不需要注册表。
一个模型宿主不需要工厂。
过早的模式收藏，是教学代码库变得不可读的方式。

---

## 6.1 用初学者的话说，模式是什么

模式不是装饰。
模式是重复出现的协作形状。
形状稳定之后，给它一个短名字，讨论时才不必把三十行代码读出来。

「策略」在本仓库里的意思是：同一张问券，三份私密答卷。
问券永远是「这个文件声明了哪些公共 API」。
Python、C#、C++ 各自填自己的答卷；调用方只读答卷上的统一栏位。

「门面」的意思是：外面只听见一个冷静动词，后台再去叫许多人。
动词是 `run`。
许多人是扫描器、构建器、图、写作者。

「适配器」的意思是：教外来机制说圆心已经认识的端口话。
HTTP 聊天是外来方言。
子进程是外来方言。
文件系统是外来方言。
端口仍然冷静。

若一个形状只出现一次，并且你预期它永远只出现一次，就不必命名。
命名的利息是多一个概念。
概念要靠第二次出现才能赚回来。

下面这份对照只存在于本章，用来防止把文件夹当成模式。

```text
看起来像模式          其实只是文件
再加一个 *_parser.py   这才是策略
把 YAML 读进 Pydantic  这是加载，不必叫「工厂」
PipelineNodes 有八个方法 这是阶段清单，不必叫「命令模式」
```

名字要便宜。
便宜的意思是：听到名字，能走到文件。
走到文件，能看见问句。

---

## 6.2 映射到文件的模式目录

策略表现为 `ILanguageParser`，以及 `infrastructure/parsing/` 下的 Python、C#、C++ 实现。
每种策略为一种语言族抽取公共表面，并返回相同形状的模块记录。
第四种语言到来时，你加策略，而不是重写规划器。

模板方法出现在 `BaseLanguageParser.parse_file`。
基类把关扩展名、读文本、委托 `_parse_source`，并捕获逐文件异常。
子类只实现抽取。
共享错误策略正是模板的全部意义。

工厂出现在设置必须变成具体协作者之处：`LlmProviderFactory`、`ParserRegistry.with_defaults`、`create_app`。
工厂把构造知识挡在业务方法之外。

适配器出现在外部机制必须看起来像端口之处。
`OpenAiCompatibleProvider` 适配 HTTP 聊天。
`MdWebCliAdapter` 适配子进程。
`ProjectScanner` 适配文件系统。
适配器可以丑陋。
端口保持冷静。

门面表现为负责任务的 `DocumentationOrchestrator`，以及负责写作的 `DocumentationWriterAgent`。
调用者说一个动词。

构建者表现为按命名步骤攒出计划与 Markdown 的 `PagePlanner` 与 `MarkdownSiteBuilder`。
注册表表现为 `ParserRegistry`。
依赖注入表现为 `build_container` 里的可见接线。
流水线与图表现为 LangGraph 的文档规程。

仅在出现第二种变体时引入模式。
把这句话当作本章的节拍器。
后面每一节都会再敲一次。

---

## 6.3 端口就是产品目录

第 2 章把端口列成圆心的开口。
编排章要把端口当成产品经理的目录来读。
目录上有七件事，不多。

`IProjectScanner.scan(root) -> ProjectScanResult`
产品语言：盘点文件。

`ILanguageParser.parse_file(path, source) -> list[ApiModule]`
产品语言：抽取符号。

`IParserRegistry.resolve(source_file) -> ILanguageParser | None`
产品语言：选一种语言策略。

`IMarkdownEmitter.emit_deterministic(...) -> list[Path]`
产品语言：写下签名准确的站点。

`IMarkdownValidator.validate(...) -> list[str]`
产品语言：按计划执法。

`ISiteGenerator.generate(...) -> Path`
产品语言：投影成 HTML。

`ILlmProvider.create_chat_model() -> Any`
产品语言：给我一个能聊天的对象。

编排器的构造函数几乎按这份目录接收参数。
这不是巧合。
门面能瘦，是因为目录已经把世界切好了。
若你发现构造函数开始要第十一个具体类，先问缺的是哪一个端口，而不是再加一个参数。

下面是教学用的端口假对象骨架，用来说明「编排不需要真实磁盘」。

```python
"""book_examples/fake_ports.py
门面测试只需要形状。"""

from pathlib import Path

from lightdocbot.core.enums import LlmMode
from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.core.ports.mdweb import ISiteGenerator


class SilentLlm(ILlmProvider):
    def mode(self) -> LlmMode:
        return LlmMode.LOCAL

    def create_chat_model(self):
        raise AssertionError("skip_llm 路径不应创建模型")

    def describe(self) -> str:
        return "silent"


class NoHtml(ISiteGenerator):
    def generate(self, source_dir: Path, output_dir: Path, *, title=None) -> Path:
        raise AssertionError("skip_html 路径不应生成 HTML")
```

假对象比 mock 框架更可读。
它们把「这条路径不该碰到我」写成断言。
编排测试一旦碰到它们，说明开关没生效。
这就是端口作为产品目录的测试形态。

---

## 6.4 策略入门：三个解析器，一种形状

策略模式的调用方依赖接口，不依赖 `if language == "python"`。
`ApiModelBuilder` 向注册表要解析器，然后调用 `parse_file`。
它没有 import `PythonParser`。

```python
# 来自 src/lightdocbot/application/services/api_model_builder.py
parser = self._registry.resolve(source_file)
if parser is None:
    logger.debug("No parser for %s", source_file.relative_path)
    continue
parsed = parser.parse_file(source_file.path, text)
```

新增 Rust 时，这段循环不应改。
改的是新策略类与注册名单。
若你发现自己在构建器里写 `if path.suffix == ".rs"`，策略就已经漏了。
后缀判断属于 `can_parse`。
`can_parse` 属于策略对象。

三种语言的抽取细节完全可以不一样。
Python 用 `ast`。
C# 用正则与花括号匹配。
C++ 偏头文件。
不一样是策略的权利。
相同的是返回值：`list[ApiModule]`。
权利止于形状。

---

## 6.5 模板方法入门：共享的解析仪式

```python
# 来自 src/lightdocbot/infrastructure/parsing/base.py
def parse_file(self, path: Path, source: str) -> list[ApiModule]:
    try:
        return self._parse_source(path, source)
    except Exception:
        logger.exception("Failed to parse %s with %s", path, type(self).__name__)
        return []
```

仪式是：捕获异常、记日志、返回空列表。
子类不许各自发明一种软失败。
有人返回 `None`，有人抛给编排器，有人返回半截模块，任务就会在三种语言上表现三种性格。
模板方法把性格收口。

`can_parse` 也比较模板：只看扩展名集合。
集合在子类构造函数里传入。
Python 传入 `{".py"}`。
C++ 传入一串头文件与源文件后缀。
扩展名策略仍是策略。
I/O 仪式是模板。
两层不要搅在一起。

初学者有时把模板方法理解成「基类里写完所有逻辑」。
那就变成了上帝基类。
LightDocBot 的基类很短。
短，是因为它只拥有错误政策，不拥有 C++ 语法。

---

## 6.6 工厂入门：构造是另一种技能

`LlmProviderFactory.create(mode)` 根据 `LlmMode` 选出端点设置，再交给 `OpenAiCompatibleProvider`。
编排器的 `run` 只说 `_create_provider(mode)`。
它不知道 URL 怎么拼。

`ParserRegistry.with_defaults()` 是另一种工厂：类方法一次性登记三个解析器。
`create_app` 是第三种：把容器变成 FastAPI 应用。

工厂的共同点是把 `if` 藏在构造附近，而不是藏在业务循环里。
业务循环应当已经拿着接口。
若 `write_site` 里出现 `if settings.llm.mode is LOCAL: ChatOpenAI(...)`，工厂就还没上场。
上场晚了，模式名字帮不了你。
先把 `if` 搬到工厂，名字自然成立。

```python
"""book_examples/tiny_factory.py
构造知识离开业务方法。"""

from dataclasses import dataclass


@dataclass
class Endpoint:
    url: str


class ProviderFactory:
    def __init__(self, local: Endpoint, cloud: Endpoint) -> None:
        self._local = local
        self._cloud = cloud

    def create(self, mode: str) -> Endpoint:
        return self._local if mode == "local" else self._cloud
```

教学工厂只有十行。
真实工厂还要处理密钥环境变量和 `disable_thinking`。
那些仍是构造知识。
它们不应漏进 compact 提示。

---

## 6.7 适配器入门：让外面的世界看起来像端口

适配器的外表是端口方法。
内里可以是 `httpx`、`subprocess`、`Path.rglob`、`ast.parse`。
内里允许难看。
难看被限制在适配器文件里，圆心才保持可读。

`MdWebCliAdapter.generate` 必须处理超时、缺失二进制、非零退出。
这些句子若出现在 `PagePlanner.plan` 里，规划器就不再是规划器。
`OpenAiCompatibleProvider` 必须处理 base URL 与思考模板。
这些句子若出现在 `DocumentationWriterAgent` 里，写作者就绑死厂商。

适配器还有一个被低估的职责：把外部错误翻译成操作者听得懂的话。
「MDWeb CLI not found... set local.yaml...」是适配器写的。
编排器不必知道 PATH。
翻译发生在边缘，抱怨才能在边缘被修好。

---

## 6.8 门面入门：一个动词，许多协作者

门面不是「把所有函数塞进一个类」。
门面是外面只听见一个冷静动词，后台再留一长串协作者。
LightDocBot 有两个重要门面。

任务门面：`DocumentationOrchestrator.run(request) -> DocJobResult`。
写作门面：`DocumentationWriterAgent.write_site(...) -> bool`，以及 `repair_site(...)`。

CLI 只说第一个动词。
图节点只说第二个动词。
DeepAgents 连第二个动词的内部都算不上，它只是内部策略。

若你暴露五个编排器助手「为了灵活」，通常是在泄漏本应藏在门面后的阶段。
灵活应来自请求对象上的开关：`skip_llm`、`skip_html`、`llm_mode`。
开关是产品语言。
助手方法是实现语言。
外缘只配说产品语言。

---

## 6.9 构建者入门：按命名步骤攒出站点

`PagePlanner.plan` 不碰磁盘。
它按语言、模块、类型追加 `PlannedPage`，维护递增的 `order`。
`MarkdownSiteBuilder.emit_deterministic` 再按计划页把库存写成文件。

两者都是构建者，攒的东西不同。
规划器攒地图。
发射器攒文件夹。
地图必须先于文件夹，否则发射器不知道写到哪。
模型发明页面之所以危险，是因为它跳过了构建者，直接往文件夹里丢灵感。

按步骤攒，还意味着每一步都可以单独测。
你可以断言 `plan.pages` 里存在 `index.md`，而不写盘。
你可以断言发射后校验器返回空列表，而不启动图。
分步是可测性，不只是面向对象课本上的步骤对象。

---

## 6.10 注册表入门：有序查找，不是插件魔法

```python
def resolve(self, source_file: SourceFile) -> ILanguageParser | None:
    for parser in self._parsers:
        if parser.can_parse(source_file.path):
            return parser
    return None
```

第一个认领的解析器获胜。
因此 `with_defaults` 的登记顺序必须刻意：Python、C#、C++。
当前扩展名集合不相交，顺序看起来无所谓。
一旦有人写一个「全能解析器」认领 `*`，顺序立刻变成政策。

第一天避免入口点发现、动态 import 插件、从用户目录加载 `.py` 解析器。
显式列表可审计。
读取私有源码的工具，供应链故事必须老实。
注册表短，审计才短。

---

## 6.11 依赖注入入门：接线可见

LightDocBot 没有隐式容器魔法。
`build_container` 就是 DI。
它 new 出扫描器、注册表、发射器、校验器、MDWeb 适配器、LLM 工厂，再把它们交给编排器。

可见接线的好处是：读一个文件就知道谁依赖谁。
坏处是：每加一个端口，这个文件就要多两行。
两行很便宜。
隐式注入框架在教学仓库里很贵，因为它把「谁构造了写作者」藏进注解。

测试可以绕过 `build_container`，直接给编排器塞假工人。
也可以走真实容器，加上 `skip_llm` 与临时目录。
`tests/test_orchestrator.py` 选择后者中较真的一种：真实容器，跳过 LLM 与 HTML。
两种都合法。
都比启动 uvicorn 再连 8080 便宜。

---

## 6.12 流水线与图入门：给阶段起名，而不是写长脚本

`build_documentation_graph` 把节点登记进去，再用边连起来。
名字是给操作者和未来的你读的。
`build_api_model` 节点几乎是空的，因为归一化已经发生在构建器里。
空节点是对齐心智模型的价签。
第 2 章讨论过要不要删它。
模式章补充一句：图首先是文档，其次才是调度器。

条件边 `route_after_validate` 看起来像重试循环。
读实现后你会发现，正常路径几乎总是走向 `render_html`，因为节点内部已经尝试过一次修复。
图上的循环和政策上的循环可能不是同一条。
把政策写进节点时，请在图注释里承认。
分裂脑重试是模式用错的典型现场。

---

## 6.13 何时不要引入模式

只有一个解析器：直接注入实例。
只有一种写作者：不必 `WriterMode` 枚举。
只有云端模型：不必工厂，仍建议保留端口，因为测试假对象需要它。
端口比工厂更早值得存在。
工厂比注册表更晚。
注册表比插件系统更晚。

不要为了简历关键词去加抽象工厂、访问者、责任链。
校验器返回字符串列表，不需要责任链。
规划器两层循环，不需要访问者。
模式是沟通工具。
沟通对象是同事与未来的你，不是招聘网站。

---

## 6.14 作为门面的编排器，按执行顺序读

打开 `documentation_orchestrator.py`。
`run` 做的事情几乎无聊。
无聊是门面的美德。

第一步，解析 LLM 模式：请求覆盖设置，再写回请求副本。
一次任务一个明确模式，避免节点各自去猜。

第二步，按模式向工厂要 `ILlmProvider`。
即便 `skip_llm` 为真，当前实现仍会创建提供者对象。
写作者在 `use_llm=False` 时不会 `create_chat_model`。
这是一处可以更懒的缝。
门面已经足够懒：它没有在这里扫描仓库。

第三步，构造 `DocumentationWriterAgent`，把提供者、发射器、agent 设置交给它。
写作者按任务创建，因为设置来自这次容器，模式来自这次请求。

第四步，构造 `PipelineNodes`，把其余工人塞进去。
节点对象是闭包：方法签名只有 `state`，工人活在 `self` 上。
这让图的登记看起来像纯函数名。

第五步，`build_documentation_graph(nodes)` 并 `invoke` 初始状态。
初始状态只有请求、零次写入、两个空错误列表。

第六步，异常变成失败 `DocJobResult`。
缺失的 `result` 也变成失败占位。
门面保证返回值永远是结果对象，而不是抛到 CLI 去打印栈。
CLI 仍会看状态决定退出码。
形状已经先稳了。

```python
# 来自 src/lightdocbot/application/services/documentation_orchestrator.py
try:
    final_state: PipelineState = graph.invoke(initial)
except Exception as exc:
    logger.exception("Documentation job failed")
    return DocJobResult(
        status=JobStatus.FAILED,
        source_root=request.source_root,
        markdown_dir=request.markdown_dir,
        html_dir=request.html_dir,
        project_name=request.project_name,
        message=str(exc),
        errors=[str(exc)],
        llm_mode=mode,
    )
```

请注意失败结果仍尽量填路径。
操作者能看见自己请求了什么。
门面在失败时也不丢上下文。
这是编排，不是「except: pass」。

---

## 6.15 为什么 CLI 与 API 都停在 `run`

Typer 的 `generate` 构造 `DocJobRequest`，调用 `container.orchestrator.run`，再把结果画成 Rich 表。
FastAPI 的 `/generate` 把 HTTP schema 翻译成同一个 `DocJobRequest`，再调用同一个 `run`。
当图增加指标节点时，两边都不必知道。

若 HTTP 开始自己扫仓库「为了快一点返回文件数」，你就有了两套引擎。
两套引擎会在某次解析器修复之后分叉。
分叉的第一周没人注意。
分叉的第一个发布会让你怀疑人生。

门面稳定动词。
让 `run` 保持无聊。
新能力优先变成请求字段或结果字段，而不是变成第二个动词。

---

## 6.16 无环协作

流水线节点依赖端口与应用服务。
写作者依赖发射器与 LLM 提供者。
工具依赖 `ApiModel`、`PagePlan` 与发射器。
解析器依赖核心模型。
组合依赖所有人，因为接线是它的工作。
交付机制依赖组合与门面。

禁止的边才是真正的架构图。

解析器不得导入 FastAPI。
写作者不得导入 Typer。
核心不得打开套接字。
DeepAgents 工具不得重入外层 LangGraph 模块去「再扫描一次」。
扫描器不得调用写作者「顺便给 README 写一句」。
校验器不得调用 MDWeb「看看 HTML 好不好看」。

环从便利开始，以发布阻塞结束。
便利导入的典型内心独白是：「反正这个函数就在隔壁。」
隔壁很快变成楼下，楼下变成另一栋楼。

当你感到便利导入正在形成时，问缺的是哪个端口。
答案通常是现有模型上的狭窄查询方法，而不是新的跨层伸手。
`ApiModel.find_type` 就是这种查询。
工具用它，而不去 import 解析器。

用一张允许的箭头把协作画出来：

```text
cli / api  →  composition  →  orchestrator.run
orchestrator  →  graph  →  nodes
nodes  →  scanner / builder / planner / writer / validator / site generator
writer  →  emitter / llm port / (optional) tools
tools  →  api_model / page_plan / emitter
parsers  →  core models
adapters  →  core ports + 外部世界
```

没有回流到 `core` 的箭头来自 FastAPI。
没有从 `python_parser.py` 指向 `doc_writer.py` 的箭头。
若你在 IDE 里看见这种箭头，先当 bug，再当需求。

---

## 6.17 嵌套协作：外面是规程，里面是专家

只画外层图会低估嵌套。
只画工具循环会高估自主性。
两张都画。

外层：`scan_tree → parse_symbols → build_api_model → plan_pages → write_markdown → validate_markdown → render_html → finalize`。

内层 compact：对每一页 `invoke` 一次。
内层 deep：智能体 ⇄ 五个工具，仍发生在 `write_markdown` 内部。

规程不需要知道专家用不用工具。
专家不需要知道下一站是 HTML。
嵌套让两套生命周期分开：任务以分钟计，工具循环以秒计，聊天调用以毫秒到秒计。
计时不同，日志也应分层。
不要让一次 `get_symbol` 的 debug 输出淹没「scan finished: 2 files」。

---

## 6.18 同一写作者门面后的两类循环

```python
mode = self._agent_settings.writer_mode
if mode is WriterMode.COMPACT:
    return self._write_compact(...)
return self._write_deep(...)
```

分支发生在门面之后。
节点只调用 `write_site`。
因此图不必为两种模式登记两套节点。
新的第三种模式——比如「只给索引页用 LLM」——也应尽量停在门面内。
把模式变成图上的条件边，外层规程会开始长出专家细节。

两类循环共享前提：确定性发射已经发生。
共享结果通道：`write_page` 或发射器自己的写入。
共享失败礼貌：尽量留下基线。
共享越多，模式切换越像旋钮，而不是像换产品。

---

## 6.19 用编排的语言看 compact 循环

compact 循环是普通的 `for page in page_plan.pages`。
它不是 LangGraph 子图。
第 4 章已经强调过这一点。
模式章补充编排含义：这是门面内部的迭代，不进入任务状态机。

状态机若为每一页设一个节点，`PipelineState` 就要开始装当前页下标。
任务状态会与写作状态缠在一起。
缠在一起之后，`--skip-llm` 也要带着页下标走路，尽管它根本不聊天。
所以页循环留在专家内部。

失败局部化也是编排政策。
一页失败不回滚全站。
全站回滚是任务级政策，当前产品没有选择它。
基线已经在磁盘上。
回滚反而更危险。

---

## 6.20 用编排的语言看 deep 循环

deep 循环的调度权交给 harness。
编排器放弃了「下一页是谁」的决定权，换来可能更聪明的阅读顺序。
放弃是有界的：工具袋里没有扫描，没有改计划。
有界的放弃，才是委派。
无界的放弃，是把产品交给对话。

`write_site` 对 deep 的返回值目前在成功 `invoke` 后是 `True`，即使模型其实一页都没写。
这是一处诚实缝。
`used_llm` 表示「趟跑过」，不一定表示「散文变好了」。
编排语言里要分清：阶段完成，与质量完成。
质量由校验器说话。
阶段由节点返回状态说话。

---

## 6.21 修复是同一门面上的第二个动词

`repair_site` 不是新的编排器。
它是写作门面的第二个动词。
校验节点在重试预算内调用它。
调用方仍不关心 compact 还是 deep。

compact 修复选择重新发射再增强，因为校验失败常常是 front matter 与标题——基线本来就会。
deep 修复把错误列表当工单。
失败则回到基线。
第 5 章讨论过不对称。
编排章要说的是：不对称被关在门面里，节点仍然只说 `repair_site`。
政策可以改。
动词不要裂成 `repair_compact` 与 `repair_deep` 两个节点。

---

## 6.22 状态、重试与修复政策

`PipelineState` 是 TypedDict，键包括请求、扫描结果、API 模型、页面计划、两个目录、校验错误、写入次数、是否用过 LLM、最终结果、通用错误袋。

状态是公文包，不是数据库。
一次 `invoke` 一次公文包。
不要把上次任务的页面计划留在全局变量里。

`write_markdown` 把 `write_attempts` 加一，并清空 `validation_errors`。
清空是重要的编排细节。
上一轮的断裂链接不应在这一轮神秘地留下来，除非这一轮又检查到它。

`validate_markdown` 在 `attempts <= max_write_retries` 时修复并再校验。
`route_after_validate` 只有在 `attempts < 1` 且仍有错误时才回到写入节点。
正常的第一次写入之后，attempts 至少是 1，于是条件边失效。
真正的重试发生在节点内部。
图上的边几乎是教学残留。
选定一种策略并写明。
LightDocBot 当前的真话是：节点内修复为主。

累积类型化错误。
偏好带诚实状态的降级成功，而不是抹掉操作者仍需要的部分产物的异常。
Markdown 已经写好、HTML 失败，仍应尽量报告路径。
当前 `render_html` 若抛错，会被编排器的外层 `except` 变成失败结果，Markdown 目录可能已经在状态里——但异常路径构造结果时用的是请求上的目录，不一定是节点解析后的绝对路径。
这是又一处可以收紧的缝。
模式不能替你把缝缝上。
模式只能提醒你：失败结果也是门面契约的一部分。

---

## 6.23 `finalize` 怎样把状态折成结果

```python
status = JobStatus.SUCCEEDED if not errors else JobStatus.FAILED
result = DocJobResult(
    status=status,
    source_root=request.source_root,
    markdown_dir=...,
    html_dir=...,
    project_name=...,
    languages=[...],
    module_count=...,
    type_count=...,
    page_count=...,
    message=...,
    errors=errors,
    llm_mode=request.llm_mode,
)
```

计数来自模型与计划，不来自「模型说我写了几页」。
语言列表来自 `ApiModel`。
校验错误被并入 `errors`。
有错误则失败，即便磁盘上已有产物。
严格的状态报告让质量在 CLI 退出码与 API JSON 中同样可见。

`finalize` 几乎不决策。
它翻译。
决策发生在前面的节点与门面。
翻译者不应当再去调用 LLM「总结一下这次任务」。
总结是计数与错误列表的事。

---

## 6.24 扩展指南

新语言：子类化 `BaseLanguageParser`，注册它，添加 `samples/<lang>_toy`，添加解析器测试，跑一次 `--skip-llm generate`。
不要改规划器，除非新语言需要新的页面种类。
绝大多数语言只是新的模块与类型。

新写作者模式：在写作者门面分支，加设置，保持基线优先语义。
不要给外层图加第三张条件边，除非你真的有新的任务阶段。

新 LLM 宿主：扩展端点设置与工厂选择。
写作者与提示词不应改。

新 HTTP 字段：更新 schema 并映射进 `DocJobRequest`。
若字段没有领域含义，就不要穿过圆心。

新 HTML 主题：改 MDWeb 设置，而不是提示词。

新校验规则：改校验器与测试，再决定要不要让修复提示自动获得新措辞。
通常你什么都不用做，因为修复指令只是把错误列表拼起来。

新图节点：先问它是任务阶段还是专家细节。
耗时统计更像 `finalize` 的附加字段。
「再读一次符号」更像工具。
放错层会逼模型去感觉元数据。

指南的精神重于清单。
在缝合点扩展。
保持离线演示绿色。
拒绝让语言模型成为结构唯一权威的功能。
若某功能无法以某种降级形式在 `--skip-llm` 下存活，问问它是否根本属于这个智能体。

---

## 6.25 在 python_toy 上走一遍协作

假设命令是：

```bash
lightdocbot generate samples/python_toy --skip-html --skip-llm --name python_toy
```

CLI 翻译成 `DocJobRequest`。
组合根已经接好线。
`run` 编译图并 `invoke`。

`scan_tree` 请扫描器走路。
排除目录不应吞掉 `calculator`。
结果里应有 `ops.py`。

`parse_symbols` 请构建器与注册表工作。
Python 策略出场。
`ApiModel` 里应有 `add`、`divide`、`Calculator`。

`build_api_model` 点头通过。

`plan_pages` 请规划器产出相对路径。
你现在可以在日志或调试器里打印每一个 `relative_path`。

`write_markdown` 请写作门面。
`skip_llm` 使门面停在基线。
磁盘上出现 `index.md`。

`validate_markdown` 请校验器。
玩具样本的基线应当是空错误列表。
于是没有 `repair_site`。

`render_html` 看见 skip，返回空 HTML 目录。

`finalize` 交出成功结果。
Rich 表显示模块数与页数。

请注意这条故事里一个模式都不必说出口，协作仍然发生。
模式是复盘时的名字。
运行时是对象换手。
先看见换手，再贴名字，名字才贴得稳。

---

## 6.26 可以在本仓库做的模式操练

操练一：给 `IMarkdownValidator` 写一个更严的实现，拒绝缺少 `order:` 的页面。
不要改端口。
在测试里把新校验器直接注入编排器。
这是策略替换。

操练二：把 `_safe_slug` 抽到一个两边都 import 的帮手。
这不是经典 GoF 模式。
这是去重复。
去重复有时比再引入一个模式更正确。

操练三：增加一个只记录耗时的节点。
把毫秒数放进 `DocJobResult` 的新字段或 `extras`。
观察你是否忍不住让模型去「解释耗时」。
忍住。

操练四：故意从 `python_parser.py` import `DocumentationWriterAgent`，看自己有多难受。
然后删掉。
身体记忆比口令有效。

操练五：用假扫描器让 `run` 在不碰 `samples/` 的情况下仍返回结果。
这是端口的胜利，不是 mock 框架的胜利。

---

## 6.27 模式名与文件名

请建立一张小对照，贴在笔记里。

| 模式 | 文件 |
|------|------|
| 端口 | `core/ports/*.py` |
| 策略 | `infrastructure/parsing/*_parser.py` |
| 模板方法 | `infrastructure/parsing/base.py` |
| 注册表 | `parser_registry.py` |
| 工厂 | `provider_factory.py`、`ParserRegistry.with_defaults` |
| 适配器 | `openai_compatible.py`、`cli_adapter.py`、`project_scanner.py` |
| 门面 | `documentation_orchestrator.py`、`doc_writer.py` |
| 构建者 | `page_planner.py`、`site_builder.py` |
| 依赖注入 | `composition/container.py` |
| 流水线 | `application/pipeline/` |

文件名没有叫做 `strategy.py`。
这是好事。
文件应按职责命名，按模式理解。
反过来，你会得到 `abstract_factory_impl_v2.py`，没有人知道它盘点什么。

---

## 6.28 常见误读

误读：有 LangGraph 就是有智能体。
图上多数节点从不聊天。
智能体若存在，住在写作门面里。

误读：有工具就是 DeepAgents。
compact 没有工具，仍是写作者。
工具是 deep 的菜单，不是产品定义。

误读：整洁架构禁止丑陋。
丑陋属于适配器。
正则解析 C# 可以丑陋。
丑陋不应进入 `ApiModel` 的字段名。

误读：门面很胖所以要拆成微服务。
门面胖的原因若是动词太多，先减动词。
减不成，再谈进程边界。
教学仓库里的门面只有一个 `run`，远远没到那一步。

误读：测试里用了真实 `ParserRegistry` 就不是单元测试。
名字不重要。
重要的是测试有多贵、失败时能否指出那一层。
解析器测试很便宜。
端到端加真模型很贵。
贵的网不能当唯一的网。

---

## 6.29 用这套目录设计你自己的智能体

先写动词：你的产品对外只说哪一句话？
再写公文包：一次任务的状态有哪些键？
再写端口：边缘有哪些脏活？
再写地板：没有模型时仍能交出什么？
最后才写工具袋和系统提示。

若你从工具袋写起，目录会倒过来：每个工具都像一个产品。
产品过多，协作必环。
从动词写起，工具只是专家的扳手。

LightDocBot 的动词是「给这棵源码树生成 API 参考」。
不是「聊天」。
不是「探索仓库」。
不是「发布到互联网」。
动词收得越窄，模式目录越短。
短目录才能教。

---

## 6.30 源码树里下一步读什么

读完编排器之后，按这个顺序打开文件，不要跳去提示词。

1. `application/pipeline/graph.py` — 规程。
2. `application/pipeline/nodes.py` — 阶段怎样碰端口。
3. `application/services/page_planner.py` — 地图怎样从模型长出。
4. `infrastructure/parsing/base.py` — 模板方法。
5. `infrastructure/parsing/python_parser.py` — 第一个策略。
6. `samples/python_toy/calculator/ops.py` — 策略的活规范。

第 7 章会把第 4 到第 6 项展开成机制课。
智能体的诚实大多在那里赢得，或悄悄交出。
编排再漂亮，解析器若把 `divide` 漏掉，散文只能给一个不存在的世界写说明书。

---

## 6.31 读完本章你应能做到什么

你应能把至少六个模式名指到具体文件。
你应能解释为何 CLI 不得成为第二套引擎。
你应能画出无环协作，并指出至少三条禁止的边。
你应能说明 compact 循环为什么不是外层图节点。
你应能讲清节点内修复与图条件边的关系。
你应能在不增加模型调用的前提下，列出三种合法扩展。

自检：用一句话描述 `DocumentationOrchestrator.run`。
若句子里出现了 DeepAgents、FastAPI、Typer、MDWeb 主题，句子就太长。
合适的句子是：把一次文档请求跑过扫描、解析、规划、写入、校验、可选发布，然后交回结果。
模式都藏在这句里。
不必把模式说出来，协作已经发生。

第 7 章详细打开解析器缝合点。
请带着「策略返回同一形状」这句话进去。
形状就是 `ApiModule`。
形状稳，三种语言才能住在同一个站点里。

---

## 6.32 工具集也是一层限制性门面

`DocumentationToolset` 不是教材里的标准名词。
它却做着门面工作：把五个能力收成 `as_langchain_tools()`。
Deep harness 只看见工具函数。
工具函数只看见本任务绑定的 `ApiModel`、`PagePlan`、`markdown_dir` 与发射器。
harness 不能扫描仓库，不能启动 MDWeb，不能改 YAML。
这里的门面是限制，不是方便。

限制属于编排。
外层图只在 deep 写入与 deep 修复时创建工具集。
compact 从不拿到工具集，因此不可能“碰巧”走工具写盘。
它仍调用发射器，但先经过 compact 自己的规范化。
deep 的 `write_page` 把模型文本更直接地交给发射器，所以校验器对 deep 更关键。
每次任务新工具集，没有隐藏的全局 `ApiModel`。
对象寿命是预留的隔离，不是线程池。
当前图仍是同步 `invoke`。

## 6.33 AppContainer 为什么那么瘦

数据类只有 `settings` 与 `orchestrator`。
扫描器、注册表、发射器都不暴露给入口。
`/config` 读设置，`/generate` 与 CLI 读编排器。
入口没有合法途径去“只用一下扫描器”。
想只用扫描器，写测试或设计新动词。
瘦容器强迫入口保持门面语言。

若把所有适配器都挂到容器“以备调试”，那些字段会变成第二 API。
Notebook 里直接 `container` 下钻看起来很快，直到排除目录与 `run` 分叉。
请走 `run`，或走针对单模块的单元测试。
组合根不是瑞士军刀展柜。
展柜吸引便利之手。
便利之手画环。

## 6.34 失败降级是编排政策

Python 里到处都可以 try/except。
本项目只在少数命名位置降级。
解析器模板：文件级返回空列表。
构建器读盘失败：跳过并警告。
compact 写作失败：保留基线。
deep 创建或调用失败：退到 compact。
deep 修复失败：确定性重发射。
MDWeb 失败：变成任务失败结果。
校验失败：字符串列表，由 finalize 定成败。

位置少，政策才可讲。
`--skip-llm` 与 `--skip-html` 是操作者主动降级，不是失败。
主动降级与失败降级都应尽量留下可看的 Markdown。
表格上的 status 决定该不该发布。
磁盘决定还能不能对照。
两份真相都要。
只有磁盘是假装成功。
只有 status 没有文件是空洞失败。

## 6.35 读完后的导航习惯

该打开解析器时，不要打开 Typer。
该打开图时，不要打开提示词。
该打开组合根时，不要在节点里 `new` 客户端。
名字存在，就是为了这种导航。

`container.py` 很短，是最好的模式教材之一。
`graph.py` 也很短。
短文件证明编排层应当安静。
安静把吵闹留给 `infrastructure/parsing/`。
下一章会很吵：AST、正则、花括号、文档注释行号。
吵是策略内部的事。
对外仍要安静地交回 `list[ApiModule]`。
那才是策略模式的终考。
本章只出了考纲：文件表、禁止边、降级表、扩展缝。
四样能复述，就可以进第 7 章。
复述时请指着路径说，不要只挥模式名。
挥名字很容易。
指路径才算读过仓库。
仓库还在。
请打开 `parser_registry.py` 作为下一章的第一扇门。
注册表很短。
短，却决定第一种策略谁先发言。
顺序也是编排。
现在把顺序交给解析器去证明自己。

## 6.36 一句话关门

编排是换手：请求进，结果出，中间只允许端口与命名阶段碰脏活。
模式是给换手起的短名。
短名指向文件。
文件指向测试。
测试指向 `samples/python_toy`。
还指得过去，架构就还活着。
指不过去，先修边，再谈新智能体。
第 7 章从注册表走进三种语言的土法。
请带着无环那张图。
图上没有从解析器指向 FastAPI 的箭头。
请保持没有。
没有，是成就。
不是缺功能。
功能在缝合点添加。
缝合点刚刚列完。
可以翻页了。


