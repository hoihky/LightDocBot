---
title: LangChain 与 LangGraph 教程
order: 4
---

# 第 4 章 — LightDocBot 中的 LangChain 与 LangGraph

LangChain 与 LangGraph 很容易被当成同一个东西。它们名字共享前缀，
安装时也常常一起出现，教程里还喜欢把“链”和“图”混在一次演示里。
LightDocBot 故意把它们拆开。LangChain 帮助项目与聊天模型对话。
LangGraph 帮助项目把文档流程跑成一张有名字的阶段图。若模糊两者，
你要么做出说不清步骤的聊天式工作流，要么做出假装每个阶段都需要
提示词的僵硬流水线。

本章通过 `application/pipeline/` 下的真实流水线，以及真正发送
`SystemMessage` 与 `HumanMessage` 的 compact 写作者，来讲授这种
拆分。请同时打开 `infrastructure/llm/openai_compatible.py` 与
`application/services/documentation_orchestrator.py`。读完后你应能
指出：哪些节点根本不该调用模型，状态里每个键是谁写入的，以及
为何 compact 增强是一次调用而不是一个子图。

## 4.1 先在纸上写下阶段，再决定要不要框架

从零搭建时，请在导入任一库之前先把阶段列表写在纸上。LightDocBot
的清单几乎就是操作者的心智清单：扫描源码树、解析符号、形成 API
模型、规划页面、写入 Markdown、校验、渲染 HTML、收尾。只有“写入”
这一阶段可能需要语言模型，而且它可以完全跳过。

若某阶段不需要提示词，就不要为了看起来现代而把它变成一条 chain。
扫描器用文件系统走路。解析器用 AST 或文本规则。规划器用嵌套循环。
校验器用正则与路径运算。这些步骤从 LangChain 得不到好处，却会从
“每个节点都是 LLM”的幻觉里得到伤害：更贵、更慢、更难复现。

框架的正当角色是两件小事。第一件：给聊天模型一个稳定的调用形状，
好让本地 llama.cpp 与云端 OpenAI 兼容接口看起来像同一个对象。
第二件：给阶段一个可运行的名字，好让分支、重试与失败故事写在图上，
而不是藏进两百行 `if`。LightDocBot 让 LangChain 承担第一件，让
LangGraph 承担第二件。其余业务含义——什么是模块、什么是页面、
什么算校验失败——全部留在自己的模型与节点里。

下面这个最小图只存在于本章。它故意不含语言模型，用来证明
LangGraph 可以编排纯函数。若你还没安装过这些库，先看懂结构，
再回到仓库里的真实图。

```python
from typing import TypedDict

from langgraph.graph import END, StateGraph


class TinyState(TypedDict, total=False):
    text: str
    words: int
    label: str


def split_words(state: TinyState) -> TinyState:
    text = state["text"]
    return {"words": len(text.split())}


def label_length(state: TinyState) -> TinyState:
    n = state["words"]
    return {"label": "short" if n < 8 else "long"}


graph = StateGraph(TinyState)
graph.add_node("split_words", split_words)
graph.add_node("label_length", label_length)
graph.set_entry_point("split_words")
graph.add_edge("split_words", "label_length")
graph.add_edge("label_length", END)
app = graph.compile()
print(app.invoke({"text": "scan parse plan write validate"}))
```

运行后你会得到 `words` 与 `label`。没有提示词，没有 API 密钥。
图在这里只是一张碰巧能跑的示意图。LightDocBot 的文档流水线，
精神上就是把这个玩具换成八个真实节点。

## 4.2 分工：聊天模型适配器与工作流运行时

聊天模型适配器回答一个狭窄问题：给定消息列表，返回补全，使用
你配置的宿主。在 LightDocBot 里，该适配器是
`OpenAiCompatibleProvider`。它实现 `ILlmProvider` 端口：`mode()`、
`create_chat_model()`、`describe()`。Compact 增强直接调用返回的
聊天模型。Deep 模式也接收同一模型对象，再包进工具 harness。
两种写作者都不自己拼 HTTP。它们只认识“能 `invoke` 消息的对象”。

工作流运行时回答另一个问题：给定文档请求，哪些阶段以何顺序运行、
共享什么状态、校验后如何分支。该运行时是 LangGraph 的 `StateGraph`。
图的节点调用扫描器、解析器、规划器、写作者、校验器与 MDWeb。
节点函数签名统一为 `PipelineState -> 部分更新`。LangGraph 把返回的
小 dict 合并进共享状态。

请把这两句话读到能背。聊天适配器不知道页面计划。图运行时不知道
Qwen 的思考通道。谁越界，谁就会把可替换的缝合点焊死。第 2 章的
端口规则在这里具体化：`ILlmProvider` 挡住了 LangChain 的具体类，
`PipelineNodes` 挡住了文件系统与子进程。图文件本身几乎没有业务，
它只登记名字与边。

编排器是两者相遇的地方，但相遇方式很克制。
`DocumentationOrchestrator.run` 先解析 `llm_mode`，向工厂要一个
提供者，用它构造 `DocumentationWriterAgent`，再把写作者放进
`PipelineNodes`，最后 `build_documentation_graph(nodes)` 并
`graph.invoke(initial)`。编排器导入 LangGraph 的构建函数，不导入
`ChatOpenAI`。写作者导入消息类型，不导入 `StateGraph`。这种互不
进口是刻意的。测试 compact 写作者时，不必编译整张图。测试图的
路由函数时，不必启动模型。

## 4.3 OpenAI 兼容的 ChatOpenAI 与思考型模型旋钮

`infrastructure/llm/openai_compatible.py` 里的
`OpenAiCompatibleProvider` 构建 `langchain_openai.ChatOpenAI` 实例。
这是仓库里 LangChain 最“库”的一处。读它的时候，请把注意力放在
适配器补上的那些本地优先细节，而不是放在 ChatOpenAI 的全部参数
清单上。

它首先规范化 base URL，使本地 llama.cpp 服务以 `/v1` 结尾。
操作者经常把 `http://127.0.0.1:8080` 写进 YAML。OpenAI 兼容客户端
实际要打到 `.../v1/chat/completions`。少了 `/v1`，你会得到令人
困惑的 404，并误以为模型没启动。`normalize_openai_compatible_base_url`
就是为这一类疲惫而写的。

```python
def normalize_openai_compatible_base_url(base_url: str) -> str:
    cleaned = base_url.rstrip("/")
    if cleaned.endswith("/v1"):
        return cleaned
    return f"{cleaned}/v1"
```

它从端点设置读取模型 id，应用 `LlmSettings` 上的温度与
`max_tokens`，并在云端模式需要时从环境变量解析 API 密钥。本地
模式若没有密钥，就使用占位字符串 `"local-unused"`，因为许多本地
服务并不校验它。云端模式若声明了 `api_key_env` 却读不到值，则
抛出 `RuntimeError`。失败发生在创建模型时，而不是发生在写了半个
站点之后。这与第 3 章“进门就失败”的精神一致。

微妙之处在于 `extra_body` 与 `disable_thinking`。某些 Qwen 风格
模型会把补全花在推理通道上，并在你通过 chat-template kwargs 关闭
思考之前留下空的 `content`。LightDocBot 复制端点的 `extra_body`，
并在配置要求时把 `chat_template_kwargs.enable_thinking` 设为 false。
Compact 写作者在解析响应时也会把 `reasoning_content` 当作最后手段。
双重防御存在的原因是：空增强看起来像成功，直到你打开 Markdown
才发现什么都没变。

```python
# 教学摘录：create_chat_model 的思考关闭逻辑
extra_body: dict = dict(self._endpoint.extra_body or {})
if self._endpoint.disable_thinking:
    template_kwargs = dict(extra_body.get("chat_template_kwargs") or {})
    template_kwargs.setdefault("enable_thinking", False)
    extra_body["chat_template_kwargs"] = template_kwargs
```

`setdefault` 值得注意。若操作者已经在 `extra_body` 里显式打开或
关闭思考，适配器尊重那份显式。只有未设置时才写入 false。配置的
分层再次出现：端点对象是契约，适配器是最后一公里的解释器。

工厂很薄。`LlmProviderFactory.create` 把模式交给
`LlmProviderFromSettings.build`，后者按 `local` 或 `cloud` 选出
嵌套端点，再构造 `OpenAiCompatibleProvider`。测试
`tests/test_llm_factory.py` 只断言默认是 local、覆盖云端时
`describe()` 含对应词。它不真正发 HTTP。那是正确的测试重量：
工厂的职责是选端点，不是证明 llama.cpp 活着。

若你组装自己的本地优先智能体，请把“模型返回 200 但有用文本在
别处”当作一等集成风险，而不是事后补丁。把它写进适配器与写作者
两处。只写一处时，另一条路径总会忘。

## 4.4 PipelineState：节点之间流动什么

`application/pipeline/state.py` 里的 `PipelineState` 是键均可选的
`TypedDict`。`total=False` 表示类型检查器允许缺失键。这与 Pydantic
的 `BaseModel` 很不同。图状态必须能从几乎空白长到完整，因为入口
节点运行时，扫描结果还不存在。用 Pydantic 强求所有字段，会迫使
你发明大量假占位，或在每个节点里与校验器搏斗。

编排器用四样东西播种状态：`request`、`write_attempts=0`、空的
`errors`、空的 `validation_errors`。后续节点加入 `scan`、`api_model`、
`page_plan`、`markdown_dir`、`html_dir`、`used_llm`，最终是 `result`。
`extras` 字段保留且未使用。那种空虚比垃圾抽屉更健康。若你发现自己
把无关袋子塞进 `extras`，停下来问问是否在生长第二套未文档化协议。

```python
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

由于类型层面键可选，运行时顺序就重要。`parse_symbols` 必须在
`plan_pages` 之前读取 `state["scan"]`。`write_markdown` 必须在
`validate_markdown` 之前写入 `markdown_dir`。LangGraph 把每个节点
返回的部分 dict 合并进共享状态。LightDocBot 没有定义花哨的
reducer。返回 `validation_errors` 的节点会整体替换该字段，而不是
把列表追加到旧列表。这是一个需要记住的默认行为。若你想累积，
必须在节点内部先读旧值再写回。`finalize` 正是这么对待 `errors` 与
`validation_errors` 的：它拷贝两者，再拼接。

路径在状态里以字符串保存。`write_markdown` 返回
`"markdown_dir": str(markdown_dir)`。`render_html` 同样把 HTML 目录
变成字符串。原因实际而无聊：图状态要可序列化，字符串比 `Path`
更少让检查点或日志吃惊。`finalize` 再把它们转回 `Path` 放进
`DocJobResult`。第 3 章的防火墙在图内部又出现了一次：传输用字符串，
领域结果用路径。

这个状态对象是流水线的教学心脏。它让依赖可见。打开 `state.py`
就能回答“HTML 目录是谁决定的”：不是规划器，而是 `render_html`
或跳过 HTML 时显式写入的 `None`。可见性比注释更可靠。

## 4.5 构建图：节点、边与条件路由

`build_documentation_graph` 接受已经构造好的 `PipelineNodes`，登记
八个节点，连边，然后 `compile()`。图文件不构造扫描器。图文件不
读取设置。它只回答“名字如何连接”。请把这种薄当作优点。当有人
问 HTML 在哪里发生，你指向 `render_html` 这个名字，而不是在编排器
里滚动。

```python
def build_documentation_graph(nodes: PipelineNodes) -> Any:
    graph: StateGraph = StateGraph(PipelineState)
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
    graph.add_edge("render_html", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()
```

大多数边是线性的。校验之后出现唯一的条件边。路由器
`route_after_validate` 查看校验错误与写入次数。在设想的故事里，
尚无写入次数的失败校验会回到写作。在实现路径上，`write_markdown`
通常已把 `write_attempts` 加一，因此图边很少循环。真正的修复发生
在 `validate_markdown` 内部：它可以调用 `repair_site` 并再次校验，
同时尊重 `max_write_retries`。

这种不一致值得研究而不是隐藏。图让控制策略可见，包括不完整的
策略。朴素脚本会把同样的困惑藏进嵌套条件。在这里你能同时看见边
与节点内修复，然后决定在自己的智能体里如何收紧：要么让条件边
成为真正的重试机制，要么删掉它并保持修复局部。LightDocBot 把两种
半成品都留在树上，因为教学仓库的诚实比“看起来完美的拓扑”更有用。

`compile()` 返回可 `invoke` 的可运行对象。此版本不传入 checkpointer，
不启用流式。每次任务都是一次从初始状态到 `result` 的完整旅行。
编排器为每个任务编译新图，而不是缓存全局图。原因是节点闭包捕获了
本次运行的写作者与 LLM 模式。缓存一张绑死旧提供者的图，会让
`--llm-mode` 覆盖失效。短任务上的编译成本可以忽略。若你日后把图
做成服务级单例，必须把“每任务协作者”从闭包里赶出去，改成从状态
读取。当前设计选择闭包，是因为教学更直接：节点就是普通方法。

## 4.6 节点如何闭包协作者

`PipelineNodes` 是一个普通类。构造函数接收设置、扫描器、API 模型
构建器、页面规划器、写作者、发射器、校验器、站点生成器，并把它们
存成私有字段。每个节点方法只从 `state` 读取自己需要的键，只返回
自己拥有的更新。这是“一个类，多个函数”的分组，不是面向对象的
表演。若把八个函数散落在模块顶层，你就要用一打参数或全局变量
传递协作者。类在这里是闭包的语法糖。

请注意发射器同时出现在构造函数与写作者内部。节点的
`write_markdown` 并不直接调用 `emitter.emit_deterministic`。它调用
`writer.write_site`。写作者自己会先发射确定性基线。节点持有
`emitter` 字段，却把写作委托出去。当前代码里节点层的 `emitter`
几乎是备用缝合点。这种略微多余提醒你：当闭包变大时，要定期问
每个字段是否仍有读者。未使用的协作者会变成错误的依赖暗示。

节点方法返回的 dict 不必包含全部状态。`scan_tree` 只返回
`{"scan": scan}`。LangGraph 负责合并。返回 `{}` 表示“我什么都不
改”。`build_api_model` 正是如此。返回 `{"html_dir": None}` 在类型
上让检查器皱眉，所以源码里有一条 `# type: ignore`。跳过 HTML 时
必须显式写入空，否则 `finalize` 可能读到上一次任务残留的键——在
当前每任务新状态里这不太会发生，但显式仍然更安全。

下面用一个教学类模仿这种闭包。它不出现在仓库里，只帮助你在离开
文档流水线后仍能复现模式。

```python
class TwoNodes:
    def __init__(self, scanner, planner) -> None:
        self._scanner = scanner
        self._planner = planner

    def scan(self, state: dict) -> dict:
        return {"scan": self._scanner.scan(state["request"].source_root)}

    def plan(self, state: dict) -> dict:
        return {"page_plan": self._planner.plan(state["api_model"])}
```

把扫描器换成假对象，你就能测 `scan` 而不碰磁盘。LightDocBot 的
节点测试较少，因为编排器测试已经覆盖 `skip_llm` 路径。若你要为
某个节点写单测，构造 `PipelineNodes` 时注入假端口即可。不必 mock
LangGraph。图只是调用这些方法的外壳。

## 4.7 scan_tree：还没有文档，只有清单

`scan_tree` 从状态取出 `request`，把 `request.source_root` 交给
`IProjectScanner.scan`，返回 `{scan}`。它不打开文件内容，不猜测
语言细节以外的事，不创建输出目录。失败若发生在扫描器内部，会作为
异常冒泡到编排器的 `try/except`，变成失败的 `DocJobResult`。节点
自己不捕捉。这是一条有用的默认：能恢复的失败在节点内变成状态；
不能恢复的失败让图崩溃，由门面折叠成结果对象。

扫描结果的形状在第 3 章已经见过。这里要强调的是图语义。此节点
是入口。没有它，后面所有 `state["scan"]` 都会 `KeyError`。把入口
设成 `scan_tree` 而不是 `parse_symbols`，等于用拓扑表达“没有清单
就没有符号”。线性脚本也能做到，但脚本不会在对象上留下名字。

教学上，请用 `samples/python_toy` 想象返回值。你会得到至少一个
`SourceFile`，语言为 `python`，相对路径含 `calculator/ops.py`。
`skipped_dirs` 可能为空，因为玩具目录很干净。真实仓库里这个列表
会告诉你为何某个包“没被文档化”：它住在 `build/` 或 `.venv` 里，
扫描器按设置排除了它。图日志若只打印节点名，你还看不到这些。
日后加指标节点时，`scan.file_count` 是最便宜的第一批数字。

## 4.8 parse_symbols 与那个空的 build_api_model

`parse_symbols` 取出请求与扫描结果，调用
`ApiModelBuilder.build(scan, project_name=...)`。项目名来自请求，
缺省则用 `scan.root.name`。构建器对每个源文件向解析器注册表
`resolve`，读文本，`parse_file`，把模块列表收集起来，再按
`(language, qualified_name)` 合并。合并时类型与函数列表被 extend，
文档字符串在旧模块缺失时才补上。返回的 `ApiModel` 是整次运行的
结构化核心。

尽管相邻节点名叫 `build_api_model`，结构化 API 模型实际在
`parse_symbols` 里出现。`build_api_model` 目前返回空更新。注释写着
规范化已发生在 `ApiModelBuilder`，节点仅为图的清晰而保留。在教学
代码库里留下命名的空操作有争议。LightDocBot 接受争议，因为读者
能看见跨文件清理会落在何处，而不必把每条合并规则永远塞进解析节点。

这个空节点是一次设计对话。一种观点说：删掉它，图更短，名字不再
说谎。另一种观点说：解析是“读文件”，构建是“形成项目级模型”，
将来你可能在这里排序、过滤内部符号、或合并多根仓库。现在删掉，
将来就会把新逻辑塞回解析节点，使它再次变胖。当前选择是保留名字、
保持空实现、用注释承认现实。读到此处的你，应当自己站队，并在
自己的智能体里选一边。不要同时保留空节点又在三个地方做规范化。

`ApiModelBuilder` 对读文件失败选择 `continue` 并打警告，而不是让
整张图死亡。单个无法解码的文件不应杀死整个文档任务。解析器返回
空列表时，构建器也只是少合并一点。最终 `ApiModel.modules` 可能
为空。后续规划器仍会至少产生索引页。校验器可能发现页面很空，但
那是后话。流水线偏好“带着警告前进”，直到校验阶段再把质量问题
变成错误列表。

## 4.9 plan_pages：模型不发明站点地图

`plan_pages` 取出 `api_model`，标题来自 `request.site_title` 或
设置里的 `mdweb.site_title`，然后
`PagePlanner.plan(api_model, site_title=title)`。规划是确定性的。
没有提示词。没有“请为这个仓库想一个信息架构”。

规划器先写索引页 `index.md`，大纲为 Overview、Languages、Modules。
再为每种语言写 `python/index.md` 这样的语言页。再为每个模块写
`{language}/{slug}/index.md`，大纲为 Types 与 Functions。再为每个
类型写 `{language}/{slug}/types/{TypeName}.md`，大纲为 Summary、
Properties、Members。`page_id` 使用稳定前缀：`index`、`lang:`、
`module:`、`type:`。相对路径里的 slug 把 `::`、斜杠与空格变成点或
下划线，以免文件系统与 C++ 限定名打架。

这份计划是发射器、写作者、校验器的共同法律。compact 写作者按
`page_plan.pages` 逐页循环。deep 工具 `list_planned_pages` 返回同一
列表。校验器按同一列表检查文件是否存在。若有人让模型“再写一页
快速入门”，那一页对校验器不可见，对 MDWeb 的导航也可能不可见。
站点地图属于规划器。散文属于写作者。混淆两者，智能体就会一边
发明文件一边发明 API。

规划节点只返回 `{page_plan}`。它不创建目录。创建目录是写作节点与
发射器的事。这种推迟是对的：计划可以在测试里被检查，而不必碰磁盘。
你可以为规划器写纯函数测试：给一个含两个模块的 `ApiModel`，断言
页数、相对路径、order 递增。LightDocBot 目前更依赖端到端测试。
规划器仍然足够纯，随时可以补上。

## 4.10 write_markdown：确定性基线，然后可选增强

`write_markdown` 是第一个可能接触 LLM 的节点，也是仍然可以完全
不接触 LLM 的节点。它解析 Markdown 目录：请求里有则用请求，否则
用设置默认值，并 `resolve()`。写入次数取状态中的值再加一。
`use_llm = not request.skip_llm`。然后调用
`writer.write_site(..., use_llm=use_llm)`。返回目录字符串、新的
次数、是否真正用了 LLM，以及把 `validation_errors` 清空。

清空校验错误很重要。若这是一次重写，旧错误不应继续毒害 `finalize`。
新的校验节点会重新填写。`used_llm` 是写作者的布尔回报：compact
路径上表示至少一页被更新；deep 路径上表示智能体调用没有立刻失败。
它目前没有进入 `DocJobResult`。第 3 章练习里“要不要暴露 used_llm”
正对应这里。状态里已经有这个键。结果对象还没有。扩展时先问产品
句子，再改 schema。

写作者内部的顺序是本章必须记住的纪律。`write_site` 先
`mkdir`，再 `emit_deterministic`，再视标志与模式决定是否增强。
确定性发射使用 `ApiModel` 与 `PagePlan` 渲染带 front matter、标题、
签名、参数表与相对链接的完整站点。即便模型稍后把散文写坏，磁盘
上先有一份签名准确的基线。`--skip-llm` 时，基线就是产品。

节点不知道 compact 与 deep 的区别。那是写作者门面的事。节点只知道
`use_llm` 布尔。把模式判断下推，图才能在增加第三种写作者时保持
稳定。图应当稳定。写作者策略应当可替换。这是第 5 章的前奏。

若 `write_site` 抛出未捕获异常，图会失败，编排器把它变成结果对象。
compact 增强内部对单页失败选择记录警告并继续。那一层更软。节点
层更硬。软硬分界再次出现：一页写砸不应杀死整站；发射器自己崩溃
则应杀死任务，因为连基线都没有。

## 4.11 validate_markdown：节点内修复与图边修复

`validate_markdown` 取出计划与 Markdown 目录，调用
`IMarkdownValidator.validate`。校验器检查每个计划相对路径：文件
必须存在、必须非空、必须含带 title 的 YAML front matter、必须含
Markdown 标题，且每个相对 `.md` 链接必须落在站点根内并可解析。
绝对 `http(s)` 与 `mailto` 以及页内锚点被跳过。失败变成纯字符串
列表。

若列表非空，节点打警告，并在 `write_attempts <= max_write_retries`
时调用 `writer.repair_site`，然后再次校验。第二次错误列表覆盖
第一次。注意比较用的是 `<=`，默认 `max_write_retries` 为 2，而
写作节点通常已经把次数变成 1。因此第一次校验失败时，修复几乎
总会运行。图的条件边则要求 `attempts < 1` 才回到写作。两者叠在
一起，实际效果是：修复主要发生在校验节点内部；整页重写循环几乎
不发生。

Compact 修复会重新发射确定性基线并再次增强。Deep 修复请工具
智能体只修所列问题，失败则退回确定性基线。节点不关心这些细节。
它只提供错误列表与目录。这种无知是边界。校验节点不该拼提示词。

剩余错误留在 `validation_errors`。它们不抛异常。任务继续走向
`render_html`。这意味着 HTML 可能在 Markdown 仍有断链时生成。
这是否可取，是产品决定。LightDocBot 选择前进，让 `finalize` 把
错误拷进结果，并把状态设为 `failed`。CLI 因此以非零退出。API
以 200 加失败状态返回。站点文件可能已经在磁盘上。操作者可以打开
它们，同时知道任务并未宣称成功。另一种设计是校验失败就跳过 HTML。
你需要显式选边。当前代码选了“渲染仍发生”。

## 4.12 render_html 与 finalize

`render_html` 若看见 `request.skip_html`，返回 `{"html_dir": None}`。
否则解析 HTML 目录，标题来自请求或计划的 `site_title`，调用
`ISiteGenerator.generate(markdown_dir, html_dir, title=title)`。
MDWeb 适配器在这里以子进程出现。超时、缺失二进制、非零退出都
表现为异常，被编排器折叠。节点本身很短。短是因为脏活在适配器里。

`finalize` 是图的会计。它读取模型、计划、两类错误列表。校验错误
被 extend 进 `errors`。没有错误则为 `SUCCEEDED`，否则 `FAILED`。
它构造 `DocJobResult`：路径从状态转回 `Path`，语言从枚举变成
字符串值，模块数与类型数来自 `ApiModel`，页数来自计划。消息是
两句英文产品句之一。`llm_mode` 从请求拷贝——那是编排器已经规范化
过的请求。最后返回 `{result: result}`。

`finalize` 使用 `state.get` 而不是 `state[]` 去取模型与计划。若图
在早期崩溃，编排器的 except 会先接手，finalize 根本不会跑。若将来
有人从中间节点跳到 finalize，get 能避免二次异常掩盖一次异常。
防御性读取在收尾节点是对的。在 `parse_symbols` 里对 `scan` 使用
`[]` 也是对的：缺扫描是编程错误，应当响亮地炸。

编排器在 `invoke` 之后取出 `final_state["result"]`。若缺失，再造
一个失败对象。于是门面保证：无论图是否礼貌地收尾，调用者都拿到
`DocJobResult`。第 3 章的 HTTP 映射依赖这个保证。图与 HTTP 通过
结果对象握手，而不是通过异常类型握手。

## 4.13 为何用 LangGraph 更利于教学

你也可以在编排器里用连续函数调用实现同样阶段。许多生产系统就是
这么做的。LangGraph 在 LightDocBot 里赢得一席，是因为阶段名变成了
数据。读者打开 `graph.py` 就能看见流程。条件策略有函数名。未来的
指标节点、检查点或流式输出可以挂在同一骨架上，而不必发明私有
回调迷宫。

对一本讲从零构建智能体的书来说，这种可见性比原始吞吐更重要。
你要学的是按阶段思考。图是一张碰巧能跑的示意图。示意图能跑，
评审就能指着边说话。“我们应不应该在校验失败时跳过 HTML”变成
改 `route_after_validate` 或改 `render_html` 的前置 if，而不是改
一篇散文里的语气。

可见性还有测试价值。你可以单独调用 `route_after_validate`：

```python
from lightdocbot.application.pipeline.nodes import route_after_validate


def test_route_skips_loop_after_write():
    assert route_after_validate(
        {"validation_errors": ["missing heading"], "write_attempts": 1}
    ) == "render_html"


def test_route_would_retry_if_never_written():
    assert route_after_validate(
        {"validation_errors": ["missing heading"], "write_attempts": 0}
    ) == "write_markdown"
```

这两则测试不需要模型，不需要磁盘。它们把那条“很少走的边”钉死，
以免有人“清理”条件边时改变语义。教学仓库目前没把它们写进
`tests/`。把它们补上，是很好的读者作业。

若必须，先用脚本做原型。当分支与恢复出现时，再提升为图。
LightDocBot 从图开始，因为恢复第一天就出现了：跳过 LLM、修复
Markdown、跳过 HTML、容忍部分增强。这些恢复若写成嵌套 if，会在
第一次需求变更时缠死。图不会自动让设计变好，但会让坏设计暴露得
更快。

## 4.14 Compact 写作者：LangChain 真正开口之处

打开 `application/agents/compact_writer.py`。对每个计划页面，
compact 写作者构建一条短系统消息，再构建包含页面元数据、截断符号
事实与当前 Markdown 草稿的人类消息。它用这两条消息调用聊天模型，
并规范化回复：去掉代码围栏、必要时恢复 front matter、要求 Markdown
标题，仅在内容有意义变化时写入。

这是经典的 LangChain 消息用法，且故意不是子图。一页、一次调用、
隔离上下文。这正是 LightDocBot 在小本地模型上仍有用的原因。系统
提示短到可以引用：

```python
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

四句话，四条约束：体裁、front matter、不许捏造、只回页面。没有
角色扮演，没有长篇风格指南。小模型在长系统提示里会把约束忘掉。
短约束才能被遵守。人类消息则按页组装：

```python
def _build_prompt(self, page, draft, context) -> str:
    draft_cap = min(len(draft), self._agent_settings.max_context_chars)
    return (
        f"Improve this API reference page ({page.kind.value}: {page.title}).\n"
        "Add a short summary where helpful. Keep links and front matter.\n\n"
        f"## Symbol facts\n{context or '(none)'}\n\n"
        f"## Current Markdown\n{draft[:draft_cap]}\n"
    )
```

上下文按页种类选择。类型页序列化该类型的 JSON。模块页先深拷贝
模块，把每个嵌套类型的方法与属性截到 8 个，再序列化。语言页只给
模块限定名列表。索引页给 `language: qualified_name` 的条目列表。
全部再经 `_truncate` 切到 `max_context_chars`，默认 3500 字符，
并在截断处留下 `...[truncated]...`。截断是产品功能，不是失败。
小窗口必须丢东西。丢东西时要留下痕迹，让模型知道事实不完整，
而不是假装看见了全世界。

调用发生在 `model.invoke([SystemMessage(...), HumanMessage(...)])`。
这是 LangChain 核心消息类。写作者不使用 LCEL 长链，不使用输出
解析器框架，不使用记忆组件。解析是自己写的 `_message_text`：先取
`content` 字符串；若是块列表则拼接 text 块；若仍空，则去
`additional_kwargs` 里找 `reasoning_content` 或 `reasoning`。规范化
是自己写的 `_normalize_output`：剥围栏、补 front matter、没有
`# ` 标题则整页丢弃。丢弃比写入垃圾更安全。基线还在磁盘上。

单页异常被抓住，记警告，继续下一页。整次 `enrich_site` 的异常
被 `DocumentationWriterAgent._write_compact` 再抓一次，回退到
“基线已在”。两层 catch 对应两层失败：一页的模型超时，与提供者
根本创建失败。不要把它们合成一个宽泛的 `except` 放在节点上，否则
你连确定性发射的失败都会吞掉。

`tests/test_compact_writer.py` 用假聊天对象演示这条路径。假对象
忽略提示内容，返回带 front matter 与 `# Fake` 标题的短文。测试先
发射确定性站点，再 enrich，断言至少一页更新，且 `index.md` 含
`"Improved summary"`。这是你应复制的写作者测试：假提供者、真发射器、
真规划器、真玩具仓库。不要在单测里打真实端口。

## 4.15 消息、补全与空内容：把模型输出当成不可靠输入

把模型输出当成不可靠输入，是 compact 写作者的哲学。它做的每一步
规范化都在假设模型会犯规。会加上 ` ```markdown ` 围栏。会丢掉
YAML。会把前言写在页面前面。会把思考过程放进错误的字段。会返回
空白。会原样复述草稿，让你误以为有更新。

针对围栏，正则剥掉开头的语言标记与结尾的反引号。针对缺失 front
matter，从草稿里把原来的 YAML 块粘回去；草稿也没有时，用页标题
与 order 现造一块。针对缺失标题，返回 `None`，调用者不写盘。针对
空内容，尝试 reasoning 字段，仍空则本页跳过。针对无变化，比较
`strip()` 后的文本，相同则不调用 `write_page`，避免无意义的时间戳
变动。

这些规则没有一条需要 LangGraph。它们需要的是对 MDWeb 契约的尊重：
title、order、标题、相对链接。契约住在发射器与校验器里。写作者
只是尽量不破坏它。当 compact 与校验器冲突时，校验器赢。修复路径
会重新发射基线。模型没有最终解释权。

请自己写一个教学用的规范化函数，用它消化几种假补全：

```python
import re

FRONT = re.compile(r"^---\s*\n.*?\n---\s*\n", re.DOTALL)


def normalize(content: str, draft: str, title: str, order: int) -> str | None:
    if not content or not content.strip():
        return None
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:markdown|md)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    if not FRONT.search(text):
        match = FRONT.search(draft)
        text = (match.group(0) if match else f"---\ntitle: {title}\norder: {order}\n---\n\n") + text.lstrip()
    if "# " not in text:
        return None
    return text if text.endswith("\n") else text + "\n"
```

用带围栏的字符串、缺 YAML 的字符串、只有段落没有标题的字符串
各测一次。你会重新发明 compact 写作者的一半。剩下的一半是截断
上下文。两者合起来，才是“在小模型上可用的 LangChain 用法”。

## 4.16 graph.invoke 周围的可观测性与失败

`DocumentationOrchestrator.run` 为每个任务编译新图、调用它并捕获
异常。硬失败变成带异常消息的失败 `DocJobResult`。日志使用
`logger.exception`，因此栈会进日志，而不会进 HTTP 响应。这是第 3
章“不向客户端撒谎”在编排器上的对应：人看日志，机器看结果对象。

Compact 增强内部的软失败会跳过一页并继续。校验发现变成结果错误，
却未必中止 HTML。日志环绕模型创建、校验问题与页面跳过。模型创建
日志包含 mode、model id、base_url、max_tokens。调试本地连接时，
这一行通常比任何提示词都有用。它不打印 API 密钥。

此版本没有检查点，也没有事件流。这保持教学表面小。当你成长到
需要更多时，先在图边界加可观测性：每节点耗时、更新页数、是否
跑过修复。避免把 `print` 洒进解析器当作唯一策略。解析器应保持
可在没有终端的 CI 里运行。指标可以是 `finalize` 前的新节点，也可以
是编排器里包一层计时。练习会要你设计前者。

失败注入是理解图的好方法。把扫描器换成抛错的假对象，你应得到
`status=failed` 且 `errors` 含异常字符串，磁盘上不应有半成品承诺。
把校验器换成永远返回 `["boom"]` 的假对象，你应看到修复被调用，
最终结果仍失败，但 Markdown 目录可能已经存在。把 LLM 提供者换成
在 `invoke` 时抛错的对象且不 `skip_llm`，compact 应留下基线并让
任务继续。把这三种注入写成测试，比画一张更漂亮的图更接近生产。

## 4.17 朴素脚本、链与图：三种写法对照

用脚本写，LightDocBot 会像这样：

```python
def run_script(request, deps):
    scan = deps.scanner.scan(request.source_root)
    api_model = deps.builder.build(scan, request.project_name)
    plan = deps.planner.plan(api_model, site_title=request.site_title)
    markdown_dir = request.markdown_dir or deps.settings.output.markdown_dir
    deps.writer.write_site(api_model, plan, markdown_dir, use_llm=not request.skip_llm)
    errors = deps.validator.validate(markdown_dir, plan)
    if errors and deps.settings.agent.max_write_retries:
        deps.writer.repair_site(api_model, plan, markdown_dir, errors)
        errors = deps.validator.validate(markdown_dir, plan)
    html_dir = None
    if not request.skip_html:
        html_dir = deps.site.generate(markdown_dir, request.html_dir, title=plan.site_title)
    return make_result(request, api_model, plan, markdown_dir, html_dir, errors)
```

这段脚本能工作。许多内部工具就该停在这里。它的问题是：阶段名
只存在于局部变量；分支策略没有函数名；测试必须运行整段；插入
“指标”要改函数中部。图把同一动词变成节点。链（LangChain LCEL）
则是第三种写法，适合“消息进、消息出”的变换，不适合“扫描目录树”。
LightDocBot 因此不用一条大链表达整个产品。它只用消息对象表达
写作步骤，用图表达产品步骤。

对照的目的不是羞辱脚本。是让你能选择。原型用脚本。当出现第二处
分支、第一次可恢复失败、第一个需要单独测试的阶段时，提升为图。
当某阶段确实只是消息变换时，用链或直接 `model.invoke`。compact
写作者选择了直接 invoke。它不需要链。少一个抽象，就少一个失败点。

## 4.18 从零搭建一条迷你文档图

下面把玩具项目缩得更小：不解析真实语言，只按文件名规划一页，
可选地调用假模型改标题。完成后对照真实图，检查你是否仍把 LLM
关在单一节点里。

```python
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, StateGraph
from langchain_core.messages import HumanMessage, SystemMessage


class MiniState(TypedDict, total=False):
    root: str
    files: list[str]
    pages: list[str]
    used_llm: bool
    report: str


class MiniNodes:
    def __init__(self, model=None) -> None:
        self._model = model

    def scan(self, state: MiniState) -> MiniState:
        root = Path(state["root"])
        files = [p.name for p in root.glob("*.py")]
        return {"files": files}

    def plan(self, state: MiniState) -> MiniState:
        pages = ["index.md"] + [f.replace(".py", ".md") for f in state["files"]]
        return {"pages": pages}

    def write(self, state: MiniState) -> MiniState:
        used = False
        if self._model is not None:
            msg = self._model.invoke(
                [
                    SystemMessage(content="Reply with OK."),
                    HumanMessage(content=f"pages={state['pages']}"),
                ]
            )
            used = bool(getattr(msg, "content", ""))
        return {"used_llm": used}

    def finalize(self, state: MiniState) -> MiniState:
        return {
            "report": f"{len(state.get('files') or [])} files, "
            f"{len(state.get('pages') or [])} pages, llm={state.get('used_llm')}"
        }


def build_mini(nodes: MiniNodes):
    g = StateGraph(MiniState)
    g.add_node("scan", nodes.scan)
    g.add_node("plan", nodes.plan)
    g.add_node("write", nodes.write)
    g.add_node("finalize", nodes.finalize)
    g.set_entry_point("scan")
    g.add_edge("scan", "plan")
    g.add_edge("plan", "write")
    g.add_edge("write", "finalize")
    g.add_edge("finalize", END)
    return g.compile()
```

把 `model=None` 跑一遍，相当于 `--skip-llm`。再注入一个假聊天对象，
相当于 compact。不要把扫描写成提示词。不要让 finalize 调用模型。
这些“不要”比任何库特性都更接近 LightDocBot 的设计。

把迷你图接到第 3 章的迷你 FastAPI 上：HTTP 映射出 `root`，编排器
`invoke` 图，再映射 `report`。你会得到一个三章合体的玩具。玩具
不是产品，但它会暴露真实问题：状态键拼错、忘了 compile、把 Path
放进需要 JSON 的地方。这些问题出现在玩具里，代价是五分钟；出现
在真实仓库里，代价是一次失败的发布。

## 4.19 常见错误

把整个产品写成一条 LangChain 链。链擅长变换。产品需要阶段、端口、
文件系统。用错工具会让人在 PromptTemplate 里解析 C++。

让每个节点都接收聊天模型“以防万一”。模型会变成全局香烟：谁都
可以抽一口。很快解析器就开始“问模型这是不是公共 API”。公共 API
应由解析规则决定。

在图状态里塞入 ChatOpenAI 实例。状态应当可理解、尽量可序列化。
协作者放进节点闭包。运行时数据放进状态。

忽略 `total=False` 的含义，在第一个节点就读取 `result`。你会得到
运行时 KeyError，并误以为 LangGraph 坏了。其实是你自己的拓扑错了。

用 reducer 累积错误却忘记清空。修复成功后旧错误仍在，任务永远
失败。LightDocBot 的写作节点清空 `validation_errors`，正是怕这个。

把 compact 写作者做成子图，每页一个节点动态添加。页数来自仓库，
图结构会变成数据。LangGraph 能做动态图，但小模型与教学都不需要。
循环写在 Python for 里即可。

相信 `response.content` 一定是字符串。多模态块、空字符串、reasoning
字段都会出现。写一个 `_message_text`，并测试它。

在节点里 `print` 大段 JSON 当作可观测性。日志会淹没，密钥可能
混入。用 logger 的级别，打印计数与路径，不打印提示词全文。

缓存编译后的图却仍在闭包里捕获每任务写作者。模式覆盖会失效。
要么每任务编译，要么把写作者放进状态或工厂。

把 `build_api_model` 空节点当成可以随便删的无用代码，同时把新的
合并规则写进三个解析器。空节点是缝。缝被拆掉后，逻辑会渗进错误
的地方。

## 4.20 练习

练习一。设计一个紧挨在 `finalize` 之前运行的指标节点，记录扫描
文件数、模块数、页数、校验错误数、是否跑过 LLM 增强，以及若你
把时间戳穿进状态则还有耗时。决定指标属于 `DocJobResult`、旁路
日志，还是两者都要。决定该节点是否可以让任务失败。练习应推动你
有意地扩展 `PipelineState`，而不是把字符串塞进 `message` 过载使用。

练习二。改 `route_after_validate`，使校验失败且尚未耗尽重试时
真正回到 `write_markdown`。同时删掉校验节点内部的 `repair_site`
调用。列出这会破坏哪些测试与哪些降级路径。不要急着改仓库。先写
一段“行为变化说明”，像给代码评审看一样。

练习三。为 compact 写作者增加一种页：`PageKind.LANGUAGE` 目前只
提供模块名列表。改成同时提供每模块的类型计数。保持截断。写一个
假模型测试，断言人类消息里出现计数。不要把整个 `ApiModel` JSON
塞进语言页。那会打爆本地上下文。

练习四。给 `OpenAiCompatibleProvider` 写一个不发网络的测试：构造
带 `disable_thinking=True` 的端点，mock `ChatOpenAI` 构造器，断言
传入的 `extra_body` 含 `enable_thinking is False`。再测一次操作者
已经在 `extra_body` 里设置了该键的情况，断言不被覆盖。

练习五。用迷你图测量一次 `invoke` 里各节点耗时，把数字打印成表。
然后在真实编排器外围做同样的事，不要改节点代码。比较两种侵入性。
选侵入性更低的方案，写成你自己项目的惯例。

练习六。解释为什么 `parse_symbols` 用 `state["scan"]` 而 `finalize`
用 `state.get("api_model")`。写四句话。若你写不出，把两个节点再
读一遍。这个区别是图状态设计的微积分：哪些缺失是 bug，哪些缺失
是允许的部分执行。

## 4.21 与第 3 章类型边界的汇合

第 3 章把 HTTP 变成 `DocJobRequest`。本章把 `DocJobRequest` 放进
`PipelineState["request"]`，并在 `finalize` 里变回 `DocJobResult`。
Pydantic 模型在图的两端。中间的 TypedDict 是可变的工作台。不要
让 TypedDict 泄漏到 FastAPI。不要让 `GenerateRequest` 进入节点。
三层形状，三层问题。

LLM 模式的规范化发生在图启动之前。节点读取的请求已经带有具体
枚举值。`ChatOpenAI` 的构造发生在写作者真正需要模型时，或在
编排器为写作者创建提供者时——当前实现是编排器一开始就
`_create_provider`。即便 `skip_llm=True`，提供者对象也会被创建，
只是不用于生成。这是一处可以变懒的缝。它今天无害，因为创建客户端
不发聊天请求。若将来创建会去探活网络，就应推迟到 `use_llm` 为真。
把这种“过早创建”记在你的架构笔记里。教学仓库也有不完美的顺序。

配置中的 `max_tokens`、`temperature`、`max_context_chars` 在本章
全部变成了具体数字行为。它们不是装饰。512 个补全 token 决定了
compact 页面必须短。3500 字符决定了模块 JSON 必须截断。0.2 温度
决定了文档语气偏稳。把这些数字改成“看起来更智能”的值之前，先
在 `samples/python_toy` 上用本地模型看一眼输出。图不会阻止你改坏
配置。它只会忠实地执行。

## 4.22 用 python_toy 把图画成一条时间线

抽象节点名在第一次阅读时容易滑过去。请用 `samples/python_toy`
把一次 `--skip-llm --skip-html` 运行写成时间线。假设你从仓库根
调用编排器，源码根指向玩具目录，Markdown 写到临时文件夹。

时刻零，编排器规范化模式，创建提供者与写作者，编译图，播种状态。
状态里只有请求、零次写入、两份空错误列表。还没有扫描，没有模型，
没有计划。

时刻一，`scan_tree` 走路。玩具很小，你会得到 `calculator/__init__.py`
与 `calculator/ops.py` 这类文件，语言列表含 `python`。返回值合并后，
状态第一次拥有 `scan`。

时刻二，`parse_symbols` 读这两个文件。`ops.py` 贡献模块级函数
`add`、`divide` 与类型 `Calculator`。`__init__.py` 可能贡献很少或
空模块，取决于解析器如何对待它。构建器按限定名合并。状态拥有
`api_model`。此时仍无 Markdown 文件。

时刻三，`build_api_model` 返回空 dict。时间线上这是一次心跳，不是
一次变换。状态表面不变。读者却被提醒：项目级规范化有一个名字。

时刻四，`plan_pages` 写出索引、语言索引、模块页、类型页。页数大于
零。`relative_path` 已经是发射器将要使用的路径。状态拥有
`page_plan`。

时刻五，`write_markdown` 创建目录，发射确定性基线，因为 `skip_llm`
为真而跳过增强，返回 `used_llm=False`、`write_attempts=1`、清空的
校验错误。磁盘上现在有 `index.md` 以及 `python/...` 下的页面。
每页含 YAML front matter 与至少一个标题。`Calculator` 页含属性
`value` 与方法签名。这些文字来自发射器，不来自模型。

时刻六，`validate_markdown` 按计划核对文件、front matter、标题、
相对链接。玩具基线通常能通过。错误列表为空。条件边走向
`render_html`。

时刻七，`render_html` 看见 `skip_html`，写入 `html_dir=None`。
时刻八，`finalize` 计数模块与类型，状态为 succeeded，消息为
Documentation generated。编排器取出结果。CLI 或 FastAPI 把它翻译
给人类或 JSON。

把这条时间线写在纸上。然后把 `skip_llm` 改成 false，在时刻五插入
compact 循环：对每一页一次 `invoke`。再把写作者模式改成 deep，
时刻五变成一次可能包含多轮工具调用的 `agent.invoke`。图的其他
时刻不变。这就是“工具循环只是写作节点内部策略”的证据。时间线
不会因为 harness 变强而重排。

## 4.23 状态合并：默认替换，而不是隐式累积

LangGraph 默认把节点返回的键写进状态，覆盖同名旧值。LightDocBot
依赖这个默认，没有注册自定义 reducer。初学者常假设列表会自动
extend、数字会自动相加。它们不会。

写作节点返回 `write_attempts: attempts`，其中 `attempts` 是读旧值
再加一。加法发生在 Python 里，不发生在图运行时里。若有人写成
`return {"write_attempts": 1}`，次数将永远是 1，重试预算会失真。
校验节点返回全新的 `validation_errors` 列表。它不把新错误追加到
旧错误后面。写作节点甚至主动把该键写成 `[]`，以免旧错误穿越一次
重写。

`errors` 键更安静。大多数节点不碰它。`finalize` 读取它，再把校验
错误 extend 进去。当前幸福路径上，`errors` 在播种时是 `[]`，中间
一直为空，收尾时才可能变长。若某个未来节点想报告非校验问题——
例如“某语言解析器不可用”——它应读取旧列表、拷贝、append、写回。
忘记拷贝就会原地变异共享列表。TypedDict 不会保护你。Pydantic
模型也不会自动出现在图中间。纪律是手工的。

教学上，把合并规则写成三条。节点返回的键会覆盖。节点没返回的键
会保留。想累积就自己读-改-写。把这三条贴在 `state.py` 顶部当注释
也可以。代码评论目前只说 extras 是不透明袋子。合并规则写在书里。
读图的人需要两者。

## 4.24 ILlmProvider：让 LangChain 停在端口之后

`core/ports/llm.py` 里的 `ILlmProvider` 只有三个方法。它返回的
聊天模型类型是 `Any`。核心层故意不 import `langchain_core`。这是
一处务实的裂缝：端口无法在不依赖 LangChain 的前提下精确描述
`BaseChatModel`。教学仓库接受 `Any`，换来 `core` 不直接依赖聊天
SDK。静态类型在这里让路给依赖规则。第 2 章会同意这次让路。

Compact 写作者依赖的实际形状是“对象有 `invoke(messages)`，返回
对象有 `content`”。测试里的 `_FakeChat` 只提供这些。Deep 写作者
把同一对象交给 `create_deep_agent` 或 `create_react_agent`。Harness
需要的方法可能更多——绑定工具、流式——但那是 harness 与 LangChain
之间的事。端口仍然只承诺创建。创建之后的世界，属于 application
层。

这种分层让你能在没有密钥的机器上测写作策略。假提供者返回假聊天
对象。假聊天对象返回带标题的 Markdown。发射器真的写文件。断言读
磁盘。没有一处需要 `ChatOpenAI`。等你要测 URL 规范化或思考关闭，
再单测基础设施适配器。把两种测试混在一起，失败时你分不清是提示
词问题还是 base_url 问题。

请写一个最小假提供者，放进你的笔记仓库，而不是复制生产代码：

```python
from lightdocbot.core.enums import LlmMode
from lightdocbot.core.ports.llm import ILlmProvider


class SilentProvider(ILlmProvider):
    """教学用：任何 invoke 都返回空 content，迫使写作者保留基线。"""

    def mode(self) -> LlmMode:
        return LlmMode.LOCAL

    def describe(self) -> str:
        return "silent"

    def create_chat_model(self):
        class _Empty:
            def invoke(self, messages):
                return type("R", (), {"content": "", "additional_kwargs": {}})()

        return _Empty()
```

用它跑 compact 增强，断言更新页数为 0，基线文件仍在。空补全不是
异常。它是一种合法的模型行为。写作者必须把它当成“本页跳过”，
而不是当成“把空字符串写进 index.md”。后者会让校验器报告空页或
缺失标题，修复路径再去收拾本可避免的残局。

## 4.25 本章小结，以及通向第 5 章的桥

本章的中心句同样很短。LangChain 负责说话。LangGraph 负责按阶段
做事。Compact 写作者是两者之间的窄桥：它用消息说话，却被图里的
一个节点调用。扫描、解析、规划、校验、渲染都不说话。它们读写
类型化状态。

请确认你能用自己的话讲清这些事实：`PipelineState` 为何 `total=False`；
八个节点各自返回什么；为何 `build_api_model` 是空的；条件边为何
很少循环；修复为何发生在校验节点内；ChatOpenAI 如何补 `/v1` 与
关闭思考；compact 如何截断上下文、剥围栏、补 YAML、忽略空补全；
编排器如何把图异常变成 `DocJobResult`。

第 5 章留在写作阶段，并提出更难的问题：多工具智能体何时值得
上下文成本，以及当它不值得时如何降级。DeepAgents 不会接管这张图。
它只能被写作者门面请进来，而且随时可以被请出去。图继续从扫描
走到收尾。工具循环只是 `write_markdown` 内部的一种策略。把这句话
带到下一章。若哪段文字开始让你觉得“整个应用就是一个 agent”，
停下来，回到 `graph.py` 看那八个名字。
)
