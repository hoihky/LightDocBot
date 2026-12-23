---
title: DeepAgents 教程
order: 5
---

# 第 5 章 — LightDocBot 中的 DeepAgents

DeepAgents 刻意很晚才进入 LightDocBot。
到它真正被调用时，仓库已经被扫描、解析、规划，并且磁盘上已经有一份确定性 Markdown 基线。
这个顺序本身就是课。
带工具的智能体，在「对照已知清单改散文」时很强。
同一套智能体，若被要求自己发明清单，就会开始自信地说谎。

本章面向智能体开发初学者。
若你还没见过工具调用、系统提示或多轮历史，请从下面的入门段读起。
若这些词你已经熟悉，也请继续往下：LightDocBot 的设计重点不是「工具更多」，而是「工具很少，并且只住在一个被点名的写作阶段里」。
默认策略是 compact。
deep 是给上下文窗口够大的宿主准备的可选项。

课堂教具是 `samples/python_toy`。
那棵树里只有一个很小的 `calculator` 包：自由函数 `add` 与 `divide`，以及带累加器的 `Calculator`。
本章出现的 JSON、Markdown 草稿、token 估算，都按这棵树和 `src/lightdocbot/core/models/api.py` 里的模型来写。
没有从厂商文档里搬句子。
读完后，你应能只靠本章加上 `application/agents/` 下的四个文件，搭出一个类似的写作者。

那四个文件就是全部写作表面。

`doc_writer.py` 是门面：永远先发射基线，再选择 compact 或 deep，失败时再降级。
`tools.py` 是五个 LangChain 工具，绑定到这一次任务的 `ApiModel`、`PagePlan`、Markdown 目录和发射器。
`prompts.py` 是系统提示，外加写入指令与修复指令。
`compact_writer.py` 是本地友好的默认路径：每一页一次隔离的聊天调用，不用工具。

在打开这四个文件之前，先把四个常被教程跳过的观念讲清楚：什么是工具，什么是工具调用，什么是系统提示，以及多轮历史为什么会把小窗口撑爆。

---

## 入门：工具是什么

**工具是模型被允许请求的函数，不是模型可以偷偷执行的函数。**
整章都建立在这句区分上。

你自己写普通 Python 时，函数由你调用：

```python
from pathlib import Path

text = Path("docs_out/markdown/index.md").read_text(encoding="utf-8")
```

路径是你选的。
代码是你跑的。
运行时做 I/O。
这幅画面里没有模型。

当你把函数交给智能体当工具，函数仍然是你写的。
能碰什么，仍然是你定的。
模型只提出一次调用：一个名字，加上参数。
你的运行时决定要不要执行这个提议、用哪些已绑定的对象执行、把什么字符串送回去。
模型手里没有文件句柄。
它也不能在你的笔记本上 `os.listdir`，除非你把那次遍历包成工具并注册进去。

LightDocBot 的五个工具住在 `application/agents/tools.py` 的 `DocumentationToolset` 上。
它们看起来就是普通方法：

```python
# 来自 src/lightdocbot/application/agents/tools.py（方法签名）
def list_modules(self) -> str: ...
def get_symbol(self, qualified_name: str) -> str: ...
def list_planned_pages(self) -> str: ...
def read_page(self, relative_path: str) -> str: ...
def write_page(self, relative_path: str, content: str) -> str: ...
```

这些方法不是「智能体」。
它们是智能体被允许说的动词。
`list_modules` 只能汇总已经放在 `self._api_model` 里的模块。
它不能再扫描仓库。
`get_symbol` 只能倒出解析器已经抽出的模块或类型。
它不能发明一个叫 `QuantumCalculator` 的类。
`write_page` 只能通过 `IMarkdownEmitter.write_page` 持久化 Markdown。
它不能开 shell，不能 git commit，也不能写 Markdown 目录外面的文件。

初学者可以用「五键电话」来想。
键上有标签。
前台可以按。
总机房没有第六根线接到操作系统。
少一个键，前台会觉得不方便。
多一个键，尤其是接到 `subprocess` 的键，事故会从「写错一页」变成「动了不该动的树」。

工具还应当返回模型吃得下的字符串。
LightDocBot 选择 JSON 文本或原始 Markdown，而不是 Python 对象。
模型看不到你的 Pydantic 实例。
它只能看见你序列化之后的字符。
因此 `get_symbol` 调用 `model_dump_json`。
`list_modules` 自己拼一份更瘦的 payload。
瘦与胖都是设计：观察工具应当够用，但不该把整个仓库倒进上下文。

---

## 入门：工具调用是一次来回，不是魔法

工具调用是一段协议。
模型在补全里声明「我要用这个名字、这些参数」。
运行时执行对应函数，把结果当作下一条消息送回去。
模型再决定是继续调用，还是终于写出页面。

下面这份最小示意只存在于本章。
它不是 DeepAgents 源码，但能让你看见运行时握着方向盘。

```python
"""book_examples/tiny_tool_loop.py
模型提议，运行时执行。"""

from dataclasses import dataclass


@dataclass
class Proposal:
    name: str
    args: dict


def run_one_round(proposal: Proposal, tools: dict[str, object]) -> str:
    func = tools[proposal.name]
    return func(**proposal.args)


def list_modules() -> str:
    return '[{"qualified_name": "calculator.ops", "language": "python"}]'


if __name__ == "__main__":
    tools = {"list_modules": list_modules}
    result = run_one_round(Proposal("list_modules", {}), tools)
    print(result)
```

请注意 `run_one_round` 里没有「让模型直接执行 Python」。
名字必须在字典里。
参数必须是函数能接受的形状。
未知名字会在你的代码里爆掉，而不是在模型的想象里悄悄成功。

真实世界里，这段协议由 LangChain 的 `StructuredTool` 和 DeepAgents 或 `create_react_agent` 的循环来跑。
你在 `DocumentationToolset.as_langchain_tools` 里看到的，就是把五个方法登记成带名字和描述的工具。
描述给模型看。
函数给运行时跑。
两边缺一不可。
没有描述，模型不知道何时该按哪一键。
没有函数，描述只是广告。

初学者误区是把「能调用工具」理解成「模型变聪明了」。
模型没有因此获得新的物理能力。
它只是获得了一张菜单。
菜单由你印。
厨房由你管。
菜上没写的东西，就不该从窗口递出去。

另一处误区是给每个工具写一篇散文当描述。
描述应当像函数文档的第一句：做什么，吃什么，返回什么。
LightDocBot 的描述很短，例如 `get_symbol` 是 “Get JSON details for a module or type by qualified name.”
短描述省 token，也减少模型把描述当成写作风格去模仿的机会。

---

## 入门：系统提示是岗位手册，不是作文

系统提示是写给模型的岗位说明。
它不是用户那一次具体任务，也不是某一页的草稿。
它告诉模型：你是谁、你必须遵守什么、你有哪些工具、完成的定义是什么。

LightDocBot 把这份手册放在 `application/agents/prompts.py` 的 `DOC_WRITER_SYSTEM_PROMPT`。
它要求保留 YAML front matter，禁止捏造 API，使用相对 `.md` 链接，签名必须准确，修复时只修坏掉的部分。
这些句子不是文采。
它们是契约条款。

用户消息才是这一次的工单。
写入工单由 `build_write_instruction` 生成，带上项目名、页数、目录。
修复工单由 `build_repair_instruction` 生成，带上校验器给出的错误列表。
同一本岗位手册，两张不同的工单。
手册不应每页重写一遍。
工单不应把手册里已经说过的规则再抄十次——小窗口付不起这份额外税。

compact 模式另有一份更短的系统消息，写在 `compact_writer.py` 的 `_COMPACT_SYSTEM`。
它甚至不提工具，因为 compact 没有工具。
两种模式各自有一份匹配体重的手册。
不要把 deep 的手册塞进 compact，也不要指望 compact 的短句去约束一次多轮工具循环。

把提示写成「请写得专业、友好、全面」是常见的空话。
空话无法被校验器检查。
LightDocBot 把能检查的部分从提示里拿出来，放进发射器和校验器：front matter、标题、相对链接。
提示只负责那些代码不想用正则去猜的散文质量。
分工清楚，模型才不会既当作者又当立法者。

---

## 入门：多轮历史会生长，直到窗口爆炸

deep 模式不是「一次问答」。
它是一段会变长的对话。
系统提示在最前面。
然后是用户工单。
然后是模型的工具请求。
然后是工具结果。
然后可能又是工具请求。
每一页若都要 `get_symbol` 再 `write_page`，历史就会按页数线性膨胀。

小本地模型常见配置是大约四千 token 的上下文。
工具 schema 本身就要占一块。
系统提示再占一块。
`get_symbol` 若把整个模块的 JSON 漂亮缩进打印出来，一次就能吞掉几百到几千字符。
历史不会在下一页开始时清零——除非你自己做成 compact 那样的隔离调用。

这就是为什么 LightDocBot 默认 compact。
compact 每一页都是一次新的 `invoke`：短系统消息、截断事实、当前草稿。
上一页的工具结果不会混进下一页。
deep 在大窗口上可以很强，因为它能先看站点地图再决定写哪一页。
同一套循环在 0.8B / 4k 的笔记本上，常常在写出第二页之前就已经溢出。

请把「历史会生长」当成物理定律，而不是调参细节。
定律不站在你这边时，换一个更 agentic 的 harness 只会让账单更早到来。

下面用一段刻意夸张的伪历史，帮助初学者看见生长。

```text
round 0  系统提示 + 写入工单
round 1  模型：list_planned_pages
round 1  工具：二十行 JSON
round 2  模型：get_symbol("calculator.ops")
round 2  工具：整模块 JSON（含所有类型与函数）
round 3  模型：write_page("index.md", 很长的正文)
round 3  工具：{"ok": true, ...}
round 4  模型：get_symbol("calculator.ops.Calculator")
... 全部上文仍在窗口里
```

compact 的对应画面只有三行：系统、事实、本页草稿。
写完一页，这三行就丢弃。
两种画面都合法。
合法不等于在同一台机器上同样聪明。

---

## 5.1 DeepAgents 在本项目中的定位（以及它不是什么）

在本项目中，DeepAgents 是可选的长程写作者。
它接收聊天模型、小型工具集，以及禁止捏造 API 的系统提示。
它被邀请走读计划页面、通过工具检查符号，并经由发射器写 Markdown 文件。
它不是扫描器，不是解析器，不是页面规划器，不是 MDWeb，也不是拥有业务流程的那张 LangGraph。

### 5.1.1 写作者为什么必须晚到

若 deep agent 在扫描之前启动，它只能看见操作者输入的路径字符串。
它可能会去「探索」仓库，于是你要么把文件系统工具交给它，要么让它凭训练数据猜。
两条路都把盘点权交了出去。

LightDocBot 把盘点权留在扫描器与解析器。
规划权留在 `PagePlanner`。
发射权的地板留在 `MarkdownSiteBuilder.emit_deterministic`。
写作者接到的是已经存在的 `ApiModel`、`PagePlan` 和基线文件。
它的创造力被关在「如何讲述已知符号」里。
关得越早，文档作为契约才越安全。

晚到还有工程上的好处。
你可以在写作者请假时仍然跑通任务。
CI 可以用 `--skip-llm`。
笔记本在模型服务没开时仍然能交作业。
产品不是「智能体 ramble」，而是「文档流水线」，智能体只是其中一站。

### 5.1.2 它是 harness，不是产品内核

`DocumentationWriterAgent._create_deep_agent` 向 DeepAgents 要的是 `create_deep_agent(model=..., tools=..., system_prompt=...)`。
导入失败或调用失败时，它改用 LangGraph 的 `create_react_agent`，工具与提示意图相同。
操作者仍然选择了 deep 模式。
改变的只是循环的实现。

这种写法在说：harness 可替换。
产品内核是工具、提示、基线发射和降级梯子。
内核写在你自己的仓库里。
DeepAgents 是外购的方向盘，不是整辆车。

从零搭建时，抵制第一天就用深层继承树包装每个厂商助手。
拥有工具与提示。
把 harness 当作可替换件。
厂商升级、改名、换成另一个 react 循环时，你的测试仍应能用假聊天对象跑 compact 路径。

### 5.1.3 一份「它不是什么」的清单

它不是扫描器。
`list_modules` 不会 `rglob`。

它不是解析器。
`get_symbol` 不会 `ast.parse`。

它不是规划器。
`list_planned_pages` 只读 `PagePlan`，不新增页面。

它不是校验器。
校验发生在外层图的 `validate_markdown`。
deep 修复只是接到错误字符串之后的工人。

它不是 MDWeb。
它不生成 HTML，也不知道主题路径。

它不是编排器。
`DocumentationOrchestrator` 不导入 `deepagents`。
流水线节点只调用 `writer.write_site` 与 `writer.repair_site`。

把这些「不是」写进团队文档，能避免一种常见的需求膨胀：
「既然已经有智能体了，让它顺便重构源码吧。」
顺便二字，是架构被拆掉的开始。

### 5.1.4 边界如何保护你

当你搭建自己的智能体时，这条边界会保护你。
若整个应用是「带文件系统工具的一个 deep agent」，每次失败都会变成没有焦点的对话。
日志里是模型在说话，操作者看不出扫描是否成功。
若 deep agent 是命名写作阶段里的工人，你就可以禁用它、替换它或降级，而不必拆掉产品。

保护还有测试上的形状。
`tests/test_compact_writer.py` 用假聊天对象就能断言页面被更新。
它不需要 DeepAgents 安装成功。
deep 路径的失败被设计成可降级，而不是可让整份测试套件变红的硬依赖。
可选能力不应当绑架 CI。

### 5.1.5 先看一个错误设计，再看真的

下面这个错误设计把仓库、提示和工具揉进一次 `invoke`。
它只存在于本章，作为反面教材。

```python
"""book_examples/wrong_deep.py
反面教材：让 deep agent 自己去发现 API。"""

def run_wrong(agent, repo: str) -> None:
    agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": f"阅读 {repo} 并写完整 API 文档，需要时自己开文件。",
                }
            ]
        }
    )
```

对照真实门面。
`write_site` 先 `emit_deterministic`。
然后才把已经存在的模型与计划交给工具集。
用户消息里写的是页数和目录，不是「请自己去发现」。

```python
# 来自 src/lightdocbot/application/agents/doc_writer.py（精神摘录）
self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
toolset = DocumentationToolset(
    api_model=api_model,
    page_plan=page_plan,
    markdown_dir=markdown_dir,
    emitter=self._emitter,
)
agent = self._create_deep_agent(toolset)
agent.invoke({"messages": [{"role": "user", "content": instruction}]})
```

错误设计把盘点外包。
真实设计把盘点当前提。
前提越硬，散文越难把你带沟里。

---

## 5.2 deep 与 compact：各自何时胜出

设置里的 `WriterMode` 选择策略。
默认 compact 用短系统提示与截断事实块逐页增强。
它不用工具。
其上下文压力由 `max_context_chars` 与「每次调用彼此隔离」的纪律所界定。

Deep 模式创建工具型智能体，并给出描述项目、页数与 Markdown 目录的写入指令。
智能体应列出计划页面、按需获取符号，并写入完整页面。
当模型上下文大到能同时容纳工具 schema、系统指令、多轮历史与符号载荷时，deep 胜出。
在小本地模型、离线笔记本，以及可预测性比自主探索更重要的场合，compact 胜出。

### 5.2.1 枚举和 YAML 里的老实话

`WriterMode` 写在 `core/enums.py`：

```python
# 来自 src/lightdocbot/core/enums.py
class WriterMode(str, Enum):
    """How the LLM writer uses context.

    ``compact`` — one small prompt per page (fits local/small context models).
    ``deep`` — deepagents multi-tool loop (needs a larger context window).
    """

    COMPACT = "compact"
    DEEP = "deep"
```

`config/default.yaml` 把默认值钉成 compact，并在注释里写明 deep 需要更大窗口：

```yaml
# 来自 config/default.yaml
agent:
  writer_mode: compact
  max_context_chars: 3500
```

这是产品诚实。
许多演示仓库默认最华丽的模式，只在云端大模型上好看。
本地优先的智能体如果也那样做，操作者第一次就会在溢出错误里认识你的项目。
第一次印象应当是「离线也能出文档」，而不是「请先买一张大上下文的卡」。

`AgentSettings` 里还有 `max_write_retries` 和 `skip_llm_on_empty`。
它们属于外层图与空结果政策，不属于「选 deep 还是 compact」。
不要把所有旋钮都想象成同一层。
写作者模式只决定增强策略。
重试属于校验节点。
跳过空树属于产品礼貌。

### 5.2.2 compact 在 python_toy 上逐步做什么

假设基线已经写好 `python/calculator.ops/types/Calculator.md`。
compact 会读这份草稿，按页面类型准备事实，再发一次聊天。

类型页的事实来自 `api_type.model_dump_json`。
模块页会先把每个类型的 methods 与 properties 截到 8 条，再 dump。
语言页只给模块名列表。
索引页只给 `语言: 限定名` 的行。
所有事实都经 `_truncate(..., max_context_chars)`。

人类消息的骨架来自 `_build_prompt`：

```text
Improve this API reference page (type: Calculator).
Add a short summary where helpful. Keep links and front matter.

## Symbol facts
{截断后的 JSON}

## Current Markdown
{截断后的草稿}
```

系统消息只有四句：为 MDWeb 写短参考、保留 front matter、不发明 API、只回复完整 Markdown。
没有工具列表。
没有上一页的对话。

返回后，`_normalize_output` 会剥代码围栏，必要时补回 front matter，并要求正文里出现 `# `。
若规范化后与草稿相同，不写盘。
若某一页抛异常，记警告并留下基线，站点继续。

这就是 compact「胜出」的现场：有界、隔离、失败局部化。

### 5.2.3 deep 在同一棵树上逐步做什么

deep 不会按 Python `for` 循环走页面。
它收到一份写入指令，大意是：项目叫 python_toy，有若干计划页，请用 `list_planned_pages`，再按需 `get_symbol` / `list_modules`，用 `write_page` 写出带 front matter 的完整页，从 `index.md` 开始。

一次纪律较好的走读可能是：

1. `list_planned_pages`，得到站点地图。
2. `list_modules`，对上模块名。
3. `get_symbol("calculator.ops")`，写模块页。
4. `get_symbol("calculator.ops.Calculator")`，写类型页。
5. `read_page` 抽查，再 `write_page` 修正。

每一步都把字符串追加进历史。
若模型在第 3 步把整个模块 JSON 读进窗口，第 4 步的类型 JSON 其实已经在上文里了——可它未必记得省一次调用。
deep 的优点是能自己决定顺序和重读。
deep 的账单也在这里：自主性按 token 收费。

### 5.2.4 给初学者的选择指南

窗口小于大约 8k，或模型小于大约 3B：选 compact。
你在教课、做 CI、演示离线能力：选 compact。
你需要跨页统一口吻、而且宿主轻松吃下工具 schema：可以选 deep。
你不确定：选 compact，把 deep 留在 `local.yaml` 里当实验。

「胜出」不是文笔竞赛。
对 LightDocBot 而言，胜出首先指：校验能过，签名仍对，任务能结束。
一段更漂亮但捏造了 `multiply` 方法的散文，是失败。
一段平淡但与 `ops.py` 一致的页面，是成功。

compact 的系统提示和 deep 的系统提示都把「不要捏造」写在前面。
真正执行这条禁令的，仍是工具只返回解析器真相，以及基线已经把签名写进了草稿。
提示是提醒。
结构是执法。

### 5.2.5 两种提示各自的工作

compact 的人类提示同时塞进事实和草稿。
模型没有第二次机会去「再问一遍符号」。
所以事实必须在这一次里够用，也必须被截断。

deep 的用户工单几乎不含符号事实。
事实通过工具按需出现。
系统提示必须强调「只文档化工具提供的符号」，否则模型会用训练记忆补全一个更「完整」的计算器。

两种工作都合理。
不要混合成「deep 循环外加每次把全站草稿贴进用户消息」。
那是在付两份税。

---

## 5.3 创建 deep agent：模型、工具、系统提示

`DocumentationWriterAgent._create_deep_agent` 做的事情普通得值得逐行读。
普通是优点。
特殊的 LightDocBot DeepAgents 子类只会把可替换性藏起来。

### 5.3.1 你真正构造的门面

调用方并不自己 `create_deep_agent`。
流水线节点构造也不碰 DeepAgents。
它们只持有 `DocumentationWriterAgent`。
门面的构造函数只要三样东西：

```python
# 来自 src/lightdocbot/application/agents/doc_writer.py
def __init__(
    self,
    *,
    llm_provider: ILlmProvider,
    emitter: IMarkdownEmitter,
    agent_settings: AgentSettings | None = None,
) -> None:
    self._llm_provider = llm_provider
    self._emitter = emitter
    self._agent_settings = agent_settings or AgentSettings()
```

没有 `ApiModel`。
没有路径。
那些是 `write_site` 与 `repair_site` 的参数，因为每一次任务都不同。
门面可复用。
工具集按任务创建。
生命周期分开，测试才好写：你可以构造写作者一次，对两个临时目录各跑一次。

### 5.3.2 第一步：向端口要聊天模型

```python
model = self._llm_provider.create_chat_model()
```

写作者不知道 llama.cpp，不知道 OpenAI，不知道 base URL。
第 5c 章会讲适配器。
这里只要记住：deep 与 compact 走同一端口。
换宿主不应改 `doc_writer.py`。

若你在写作者里直接实例化 `ChatOpenAI`，这一步就已经失败。
失败的症状不是立刻崩溃，而是 `--llm-mode cloud` 变成一次改代码，而不是一次改配置。

### 5.3.3 第二步：把五个工具绑到这一次任务

```python
tools = toolset.as_langchain_tools()
```

`DocumentationToolset` 在构造时吃下 `api_model`、`page_plan`、`markdown_dir`、`emitter`。
工具函数是绑定方法，所以模型看到的是无 `self` 的签名：`get_symbol(qualified_name)`，而不是「请把 ApiModel 传进来」。
这是故意的。
模型不应选择哪一份 ApiModel。
这一次任务只有一份。

`StructuredTool.from_function` 把名字、描述和函数登记进去。
描述是给模型的菜单文字。
函数是厨房。

### 5.3.4 第三步：附上你自己拥有的系统提示

```python
return create_deep_agent(
    model=model,
    tools=tools,
    system_prompt=DOC_WRITER_SYSTEM_PROMPT,
)
```

提示来自你的仓库。
不要把厂商示例提示当产品契约。
示例提示不知道 MDWeb 的 front matter，不知道相对链接，不知道你的校验器会检查什么。

### 5.3.5 第四步：用很普通的 messages 字典调用

```python
agent.invoke(
    {
        "messages": [
            {"role": "user", "content": instruction}
        ]
    }
)
```

没有特殊的 LightDocBot 消息类型。
没有把 `ApiModel` 塞进 state 让 harness「自己看着办」。
工单是字符串。
字符串由 `build_write_instruction` 或 `build_repair_instruction` 生成。
普通，意味着换 harness 时改动面小。

### 5.3.6 第五步：你可能忽略的内层降级

```python
try:
    from deepagents import create_deep_agent
    return create_deep_agent(...)
except Exception as deep_exc:
    from langgraph.prebuilt import create_react_agent
    return create_react_agent(model, tools=tools, prompt=DOC_WRITER_SYSTEM_PROMPT)
```

DeepAgents 包缺失、版本不匹配、构造抛错，都不应当让「操作者选择了 deep」变成一次崩溃。
内层降级换成 react agent，工具与提示仍在。
外层 `_write_deep` 还有第二道：创建或 `invoke` 失败则改走 compact。

两道降级职责不同。
内层是 harness 实现。
外层是写作策略。
请在日志里把它们分开。
否则操作者会以为「compact 失败了」，其实只是 deepagents 没装上。

### 5.3.7 一份可以讲课的最小复刻

下面这份复刻只存在于本章。
它展示创建顺序，并不尝试兼容 DeepAgents 的真实 API 细节。

```python
"""book_examples/create_writer_harness.py
教学复刻：模型、工具、提示、普通 invoke。"""

from dataclasses import dataclass


@dataclass
class FakeAgent:
    model: object
    tools: list
    system_prompt: str

    def invoke(self, payload: dict) -> dict:
        return {"ok": True, "echo": payload["messages"][0]["content"][:40]}


def create_harness(model, tools, system_prompt: str) -> FakeAgent:
    return FakeAgent(model, tools, system_prompt)


def teach() -> None:
    model = object()
    tools = ["list_modules", "write_page"]
    agent = create_harness(model, tools, "Do not invent APIs.")
    print(agent.invoke({"messages": [{"role": "user", "content": "Write index.md"}]}))
```

请把注意力放在参数名单上：模型、工具、提示。
业务含义不在 `FakeAgent` 里。
业务含义在工具背后绑定的 `ApiModel`。

### 5.3.8 `write_site` 在上述任何一步之前做了什么

`write_site` 先 `mkdir`，再 `emit_deterministic`，再看 `use_llm`。
若 `use_llm` 为假，返回 `False`，表示没有 LLM 趟成功跑过——这不是失败，这是诚实。
若模式是 compact，走 `_write_compact`。
否则走 `_write_deep`。

因此 deep 智能体永远面对已经存在的文件。
`read_page` 在幸福路径上不应返回 “Page not found”，除非相对路径写错。
基线既是离线产品，也是 deep 的地板与对照物。

### 5.3.9 拥有工具与提示

从零搭建时，请把这句话写进 README：
我们拥有工具与提示；harness 可替换。
测试应覆盖工具函数本身（给定一个小型 `ApiModel`，`get_symbol` 返回什么），而不是覆盖 DeepAgents 内部如何拼消息。
内部会变。
符号 JSON 的形状不应随 harness 变。

---

## 5.4 让解析器真相领先于发明的工具集设计

`DocumentationToolset` 暴露五个工具。
观察与变更的比例是四比一。
这个比例是教学装置：诚实的文档智能体大部分工作是阅读结构化真相，而不是往文件里喷字。

### 5.4.1 任务级状态，不是全局函数

工具集不是一组模块级函数。
它是绑定了这一次任务的对象。
并发两个文档任务时，不应互相看见对方的 `markdown_dir`。
测试里构造一份只含 `calculator.ops` 的模型，工具就不会「顺便」读到机器上的别的仓库。

初学者若把工具写成读取全局 `CURRENT_JOB`，调试会变成捉鬼。
把状态放进构造函数，鬼就少了。

### 5.4.2 对外目录

五个登记项来自 `as_langchain_tools`：

| 名字 | 作用 | 可变？ |
|------|------|--------|
| `list_modules` | 模块清单：限定名、语言、类型数、函数数 | 否 |
| `get_symbol` | 按限定名返回模块或类型 JSON | 否 |
| `list_planned_pages` | 计划站点地图 | 否 |
| `read_page` | 读已有 Markdown | 否 |
| `write_page` | 经发射器写入相对路径 | 是 |

没有 `scan_repo`。
没有 `run_shell`。
没有 `rewrite_source`。
没有 `add_planned_page`。
目录短，是为了让模型少做梦。

### 5.4.3 `list_modules`：瘦清单

```python
# 来自 src/lightdocbot/application/agents/tools.py
def list_modules(self) -> str:
    payload = [
        {
            "qualified_name": module.qualified_name,
            "language": module.language.value,
            "type_count": len(module.types),
            "function_count": len(module.functions),
        }
        for module in self._api_model.modules
    ]
    return json.dumps(payload, indent=2)
```

对 `python_toy`，形状接近：

```json
[
  {
    "qualified_name": "python_toy.calculator",
    "language": "python",
    "type_count": 0,
    "function_count": 0
  },
  {
    "qualified_name": "python_toy.calculator.ops",
    "language": "python",
    "type_count": 1,
    "function_count": 2
  }
]
```

实际限定名取决于扫描根与 `PythonParser._module_name` 如何修剪路径。
若从 `samples/python_toy` 扫入，`samples` 这一段会被剪掉，叶子更像 `python_toy.calculator.ops` 或 `calculator.ops`。
教学上请以你机器上一次真实 `parse_file` 的打印为准，不要背死这份 JSON。
要点是：清单很瘦。
类型细节要靠 `get_symbol`。
瘦清单让模型先定向，再按需加码。

`__init__.py` 可能贡献一个几乎没有类型的模块。
这不是工具的错。
这是解析器诚实。
工具必须把诚实传出去，而不是帮模型「整理掉看起来没用的包」。

### 5.4.4 `get_symbol`：模块或类型，否则错误对象

```python
def get_symbol(self, qualified_name: str) -> str:
    module = self._api_model.find_module(qualified_name)
    if module is not None:
        return module.model_dump_json(indent=2)
    api_type = self._api_model.find_type(qualified_name)
    if api_type is not None:
        return api_type.model_dump_json(indent=2)
    return json.dumps({"error": f"Symbol not found: {qualified_name}"})
```

查找顺序是先模块后类型。
未知名字不抛异常给 harness，而是返回错误 JSON。
这是给模型看的软错误。
模型应换一个名字，而不是让整次 `invoke` 炸掉。

类型页需要的 `Calculator` payload 会包含 `methods`、`properties`、`doc`、`signature`。
例如属性 `value`、构造 `__init__`、方法 `add` 与 `reset`，都应来自 `ops.py`，而不是来自模型记忆里「计算器通常还有 subtract」。

未知名字的返回应当像：

```json
{"error": "Symbol not found: calculator.ops.QuantumCalculator"}
```

请在自己的工具里保持这种形状。
抛 Python 异常看起来更「正确」，却会把一次拼写错误升级成写作阶段失败，从而触发外层降级。
拼写错误应当留下基线，而不是抹掉整个 deep 趟——除非你明确想要那种严格。

### 5.4.5 `list_planned_pages`：校验器将使用的站点地图

这个工具把 `PlannedPage` 的关键字段序列化：`page_id`、`kind`、`title`、`relative_path`、模块与类型限定名、`outline`。
deep agent 不应当发明 `python/extra.md`。
校验器按计划路径检查文件是否存在。
多写的文件未必让校验失败，但少写的计划页会。
因此站点地图是写作者的待办清单，不是灵感来源。

`outline` 提示类型页预期有 Summary、Properties、Members 这类标题。
提示词要求清晰散文。
大纲把信息架构钉死。
两者一起，页面才不会每次运行都换章节名，导致你无法教同事「打开 Members 这一节」。

### 5.4.6 `read_page`：成功时 Markdown，失败时 JSON

```python
def read_page(self, relative_path: str) -> str:
    path = self._markdown_dir / relative_path
    if not path.is_file():
        return json.dumps({"error": f"Page not found: {relative_path}"})
    return path.read_text(encoding="utf-8")
```

成功时返回原始 Markdown。
失败时返回 JSON。
形状不统一。
这是一处值得直说的尴尬。
未来可以统一成总是 JSON，或总是带前缀的文本。
眼下它提醒你：工具人体工程学也是智能体质量的一部分。
模型若在成功路径上尝试 `json.loads`，会失败。
提示里没有把这件事说死。
小模型尤其容易在这种缝上卡住。

相对路径必须落在 Markdown 目录内。
实现目前是直接拼接。
发射器的 `write_page` 同样拼接。
这依赖外层从不把用户可控的绝对路径当 `relative_path`。
计划里的路径由规划器生成，是相对且安全的。
若你日后让模型自由发明路径，请先加「不得逃出根目录」的护栏。
校验器已经拒绝逃出站点根的链接；写入侧也值得有对等保护。

### 5.4.7 `write_page`：唯一的变更

```python
def write_page(self, relative_path: str, content: str) -> str:
    path = self._emitter.write_page(self._markdown_dir, relative_path, content)
    return json.dumps({"ok": True, "path": str(path)})
```

智能体不能 `Path.write_text`。
它必须走发射器。
今天发射器几乎就是写文件。
明天发射器可以做统一换行、强制结尾换行、记录审计日志。
工具仍然不用改。

返回 `ok` 与路径，让模型知道写成功了。
不要返回整份文件内容，那会再付一次历史税。

### 5.4.8 观察与变更的计数

四个观察，一个变更。
若你的文档智能体工具袋是四个变更、一个观察，方向反了。
先读结构化真相，再偶尔写盘。
写盘是事件。
事件应当少，且可审计。

### 5.4.9 一次纪律良好的 python_toy 走读

教学上可以要求学生把工具调用写成剧本，而不是「让它自己跑着看」。

```text
list_planned_pages
list_modules
get_symbol  →  模块 calculator.ops（或你机器上的真实限定名）
write_page  →  python/.../index.md
get_symbol  →  类型 Calculator
write_page  →  python/.../types/Calculator.md
read_page   →  抽查 index.md
```

剧本能防止两种病。
一种是还没看计划就写。
一种是把 `get_symbol` 对每个名字连打十次，把窗口打爆。

### 5.4.10 智能体不能做的事

不能扫描。
不能解析。
不能改源码。
不能跑测试。
不能提交 git。
不能改配置。
不能调用 MDWeb。
不能新增计划页并指望校验器承认。
不能把 `http://` 写成必须解析的站内链接——校验器会跳过它们，那是另一条故事。

把「不能」列出来，工具袋才算设计完成。
只列「能」，袋子明天就会长出第六个、第七个键。

---

## 5.5 写入与修复的提示词约定

提示是契约，不是诗文。
它们假定确定性基线已存在；假定工具是符号事实的唯一合法来源；假定校验错误具体到足以行动。

### 5.5.1 注解 deep 系统提示

`DOC_WRITER_SYSTEM_PROMPT` 的条款可以逐条翻译成代码责任。

保留 `title` 与 `order`：发射器已经写过，校验器会查 front matter。
不发明 API：工具不返回的符号不存在。
清晰散文：这是模型真正该做的部分。
相对 `.md` 链接：静态站点没有服务端路由。
准确签名：来自结构化模型，而不是记忆。
修复时只修坏的：避免「顺便重写全站」把已经合法的页改坏。
逐页工作直到计划完成：待办清单是 `list_planned_pages`，不是感觉。

### 5.5.2 注解 compact 系统提示

```python
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

最后一句很重要。
小模型喜欢先说「好的，下面是改进后的页面」，再把 Markdown 包进围栏。
`_normalize_output` 会剥围栏，但剥不掉一段长长的客套话——除非客套话碰巧仍让 `# ` 出现。
「只回复完整页面」是在减规范化的负担。

### 5.5.3 注解写入指令

```python
def build_write_instruction(...) -> str:
    return (
        f"Write API reference Markdown for project '{project_name}'.\n"
        f"There are {page_count} planned pages under {markdown_dir}.\n"
        "Use list_planned_pages, then for each page call get_symbol / list_modules "
        "as needed and write_page with complete Markdown including front matter.\n"
        "Start with index.md, then language indexes, modules, and types."
    )
```

它给出数量，是为了让模型知道何时算做完。
它给出顺序，是为了让链接目标在被引用时更可能已经存在——尽管基线其实已经把文件都写好了。
顺序仍有教学价值：从目录走到叶子，符合读者，也符合作者。

### 5.5.4 注解修复指令

```python
def build_repair_instruction(errors: list[str]) -> str:
    joined = "\n".join(f"- {error}" for error in errors)
    return (
        "Validation found issues in the Markdown site. "
        "Fix them using read_page and write_page.\n"
        f"Issues:\n{joined}"
    )
```

工单质量等于校验器质量。
`Missing planned page: python/index.md` 可行动。
`Broken link in index.md: ./python/index.md` 可行动。
`站点质量不佳` 不可行动。
模型不能修你说不清的病。

### 5.5.5 校验器具体性是提示契约的一部分

若校验器只说「站点很糟」，再好的修复提示也救不了你。
若校验器点名缺失文件、缺失标题、缺失 front matter 与断裂的相对链接，修复智能体才有机会。
因此 `MarkdownSiteValidator` 不是「发布前的礼貌检查」，它是修复提示的数据源。
第 5d 章与第 8 章会再打开它。
本章只要记住：提示与校验器必须说同一种法律。

### 5.5.6 写入与修复是同一手册上的两张工单

写入假设基线在，计划在，工具在，请把散文写完。
修复假设错误列表在，请只碰坏掉的文件。
不要在修复工单里再鼓励「趁机润色全站」。
润色是写入阶段的事。
修复阶段越收敛，越不容易把一次缺 front matter 的失败变成一次全站风格重写。

### 5.5.7 compact 的人类提示也是契约

它明确分了 `Symbol facts` 与 `Current Markdown` 两节。
模型被要求改进页面，而不是从零创作。
「Keep links and front matter」把法律再提醒一次。
事实节为空时写 `(none)`，避免模型把「没贴 JSON」理解成「可以自由发挥」。

---

## 5.6 小本地模型上的上下文压力

Deep 模式在小型 Qwen 类本地配置上失败，是出于平常的物理原因。
工具 schema 消耗上下文。
系统提示消耗上下文。
每次工具调用增加历史。
慷慨的 `get_symbol` 载荷能在写出哪怕一页完整内容之前，就把四千 token 窗口推入溢出。

### 5.6.1 本节假定的 0.8B / 4k 场景

想象 `llama-server` 载入一个大约 0.8B 的 GGUF，上下文 4096。
`config/default.yaml` 里 `max_tokens: 512`，是为了给输入留空间。
`max_context_chars: 3500` 约束 compact 的事实与草稿。
deep 没有等价的截断：工具返回什么，历史就吞什么。

### 5.6.2 4096 个 token 必须装下什么

粗略清单：

- 工具 JSON schema（五个函数的名字、参数、描述）
- 系统提示
- 写入工单
- 若干轮工具请求与结果
- 模型自己的思考或角色前缀
- 最后还要留出 `max_tokens` 给补全

输入溢出时，补全侧再大方也救不了。
这是操作者常调反的旋钮：看见截断输出，就把 `max_tokens` 加大，于是输入更挤。

### 5.6.3 字符启发式与一张可重做的表

一个极粗的启发式是：英文大约 4 字符一 token，JSON 与代码更浪费。
3500 字符的事实块，可能已经接近 1000 token。
`indent=2` 的 JSON 比紧凑 JSON 更胖，因为它充满空白与换行。

教学表（数量级，不是实验室测量）：

```text
系统提示                  ~200–400 tokens
五个工具 schema           ~400–800 tokens
list_planned_pages 结果   ~300–600 tokens
一个模块 get_symbol       ~400–1200 tokens
一页 write_page 正文      ~300–800 tokens
四页走下来的历史          轻易超过 4096
```

请在自己的机器上用一次真实日志重做这张表。
不必精确。
精确不是重点。
重点是看见「还没写完站点，窗口已经满了」为什么不神秘。

### 5.6.4 为第一次工具结果付钱

deep 的第一次 `list_planned_pages` 看起来便宜。
紧接着的 `get_symbol(模块)` 往往最贵，因为模块 JSON 含全部类型、方法、参数。
compact 在模块页上会把每个类型的 methods 截到 8 条。
deep 的 `get_symbol` 目前没有做这种截断。
这是你可以在 fork 里收紧的缝：给 deep 一个 `get_symbol_summary`，或让 `get_symbol` 接受 `depth` 参数。
在收紧之前，请承认 deep 默认更饿。

### 5.6.5 漂亮打印的 JSON 为什么伤人

`indent=2` 对人类友好，对小窗口不友好。
人类读工具日志时感谢空白。
模型只需要结构。
若你的本地宿主很紧，这是一处合法的优化：工具返回紧凑 JSON，日志里再 pretty-print。
LightDocBot 当前选择可读性。
选择是显式的，就可以在以后反转。

### 5.6.6 四页历史如何生长

python_toy 的计划页通常包括索引、语言索引、模块页、类型页，还可能加上 `__init__` 模块页。
即便只有四页，若每页都 `get_symbol` + `write_page`，加上开头的两次列表调用，轮次也会到十以上。
每一轮的输入都包含之前所有轮。
这是二次型饥饿：第 n 轮要重新消化前 n-1 轮。

compact 把二次型打回线性：总花费约等于页数乘以单页提示大小。
单页提示还被 `max_context_chars` 封顶。
这就是默认策略的数学。

### 5.6.7 输入溢出与输出截断

输入装不下：服务端或客户端报错，deep 的 `invoke` 抛异常，外层降级 compact。
输出被 `max_tokens` 截断：页面可能缺结尾，校验可能报缺失标题或坏链接，修复路径可能再跑。
两种病的药不同。
先看报错是发生在请求阶段还是补全阶段。
不要两种药一起乱吃。

### 5.6.8 思考型模型的空 `content`

本地思考模板可能把正文放进 `reasoning_content`，让 `content` 为空。
compact 的 `_message_text` 会尝试从 `additional_kwargs` 里抢救。
deep harness 未必走这段抢救。
`disable_thinking` 是更干净的修法：让补全落在 `content`。
若忽略，deep 与 compact 都可能「HTTP 200，页面零更新」。
日志里 compact 会显示 skipped；deep 可能只留下基线，看起来像成功。
成功但零更新，要靠 `used_llm` 与页面 diff 来揭穿。

### 5.6.9 教学寓意

让 harness 重量匹配模型实力。
不要让 README 暗示「更 agentic」总等于「更好」。
更好首先指：在目标宿主上能结束任务，并且不撒谎。

---

## 5.7 降级路径：deep 失败、compact 增强、确定性基线

在初始写入路径上，确定性发射总是先跑。
若禁用 LLM，基线就是产品。
若选择了 deep 且智能体创建或调用失败，LightDocBot 降级到 compact 增强。
若 compact 失败或没有有用更新，基线仍留在磁盘上。
任务仍可继续到校验与 HTML。

### 5.7.1 操作者应背下的梯子

从下往上：

0. 确定性 Markdown。永远有。
1. compact 增强。默认。失败则停在 0。
2. deep 写作。可选。创建或调用失败则落到 1。

梯子的意义是：每一层都可以被抽走，下层仍构成产品。
抽走第 2 层，你得到 LightDocBot 的默认部署。
抽走第 1 层，你得到 `--skip-llm`。
抽走第 0 层，你不再拥有这个产品。

### 5.7.2 第 0 层：确定性基线

`emit_deterministic` 用 `ApiModel` 与 `PagePlan` 写全站。
签名、参数表、文档字符串、相对链接都在。
没有模型也能通过校验。
`tests/test_markdown.py` 就是在断言这件事。

### 5.7.3 第 1 层：compact

`_write_compact` 捕获异常并返回 `False`。
返回值表示「是否有 LLM 趟成功更新了至少一页」。
`False` 不是让编排器崩溃。
节点仍把 `markdown_dir` 写进状态。
finalize 仍能报告成功，只要校验通过。

### 5.7.4 第 2 层：deep，下面垫着 compact

```python
except Exception as exc:
    logger.warning("Could not create deep agent (%s); falling back to compact writer.", exc)
    return self._write_compact(...)
```

`invoke` 失败同样落到 compact。
于是「deep 装不上」对操作者的可见结果常常是：日志里有 warning，页面仍可能被 compact 润色，或者至少有基线。
请读日志。
不要只看退出码。

### 5.7.5 修复的不对称

compact 修复：重新发射基线，再跑 compact。
deep 修复：把错误列表交给工具智能体；失败则只重新发射基线，不降级到 compact。

```python
# repair_site 的 deep 分支精神
try:
    agent.invoke({"messages": [{"role": "user", "content": build_repair_instruction(errors)}]})
except Exception as exc:
    logger.warning("LLM repair pass failed: %s", exc)
    self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
```

这种不对称是你在 fork 里可以收紧的缝。
重要的架构性质是：写作者失败不会抹掉解析器与规划器已经捕获的结构化真相。
修复失败回到基线，可能丢掉一次错误的散文修改，这通常是好事。
坏散文比准基线更危险。

### 5.7.6 流水线重试与写作者降级不是同一件事

`max_write_retries` 活在 `validate_markdown` 节点里。
它决定要不要调用 `repair_site`。
写作者内部的 deep→compact 降级是另一次决策。
两套计数不要在脑子里搅在一起。
一套管「站点还不行，再修」。
一套管「这个 harness 不行，换更轻的」。

### 5.7.7 降级成功仍是成功

磁盘上有合法 Markdown，校验通过，任务就可以是 `SUCCEEDED`。
即使 `used_llm` 为假。
即使你本来想用 deep。
操作者若必须知道「散文有没有被模型碰过」，去看日志与 `used_llm`，不要把这件事偷偷改成失败。
失败应留给真正的结构问题：缺页、缺标题、链接逃逸。

---

## 5.8 把智能体 harness 与业务流水线分开

LangGraph 文档流水线仍是操作规程：扫描、解析、规划、写入、校验、渲染、收尾。
DeepAgents 若被使用，住在 `DocumentationWriterAgent` 的写入与修复方法之下。
编排器不导入 DeepAgents。
流水线节点不注册工具。

### 5.8.1 两张图，两种工作

外层图的节点名字是阶段。
内层循环的节点名字是工具。
只画外层会低估嵌套。
只画工具循环会高估自主性。
两张都画：外面是规程，里面是专家。

### 5.8.2 谁 import 谁

`nodes.py` import `DocumentationWriterAgent`。
`doc_writer.py` 延迟 import `deepagents` 与 `create_react_agent`。
`tools.py` 不 import 图。
`graph.py` 不 import 工具。
这张 import 图比任何幻灯片都更能说明分离。

禁止的边：工具为了「再扫描一次」去 import `ProjectScanner`。
禁止的边：`create_deep_agent` 出现在 `build_documentation_graph`。
禁止的边：解析器为了补文档字符串去构造写作者。

### 5.8.3 两个门面

`DocumentationOrchestrator.run` 是任务门面。
`DocumentationWriterAgent.write_site` 是写作门面。
CLI 与 HTTP 停在第一个。
图节点停在第二个。
DeepAgents 停在第二个门面内部。
门面稳定动词。
内部策略可以换。

### 5.8.4 绿地克隆的建造顺序

先做出 `--skip-llm` 也能工作的流水线。
再加 compact 增强。
最后才加工具型写作者。
每一步都应留下仍可用的产品。
若你颠倒顺序，典型症状是：还没有 `ApiModel` 就在调 `create_deep_agent`。

### 5.8.5 融合失败时的样子

有人把五个工具提成外层图节点，于是每次任务无论是否 deep 都要准备工具 schema。
有人把扫描做成 deep 可调用的工具，于是出现第二套盘点。
有人把校验器错误喂进系统提示而不是修复工单，于是岗位手册每跑一次就变。
融合看起来少一个文件。
账单是再也说不清失败发生在哪一层。

### 5.8.6 用换 harness 来检验分离

若你能在不改 `graph.py`、`nodes.py`、`documentation_orchestrator.py` 的情况下，把 DeepAgents 换成另一个 react 循环，分离就是真的。
当前 `_create_deep_agent` 已经在做这件事。
把这个测试写进你自己项目的验收清单。

---

## 5.9 练习：设计只读审查工具

设计一个类似 `review_page_gaps` 的工具：接受相对路径，读取页面，对照计划大纲与符号事实，返回缺失章节的 JSON 列表，且不写任何东西。
决定 deep agent 是否应在 `write_page` 之前调用它。
决定 compact 模式如何在不用工具的情况下复用同一纯函数。
练习应推动你让变更保持显式，并把审查当作可分离能力。

### 5.9.1 初学者该怎么写规格

输入：相对路径。
输出：JSON 列表，每项含缺失的大纲条目或缺失的符号名。
副作用：无。
数据来源：磁盘上的页面、`PagePlan` 里该页的 `outline` 与 `symbol_refs`、`ApiModel` 里对应符号。
非目标：不改文笔，不写盘，不调用模型。

规格里写「不调用模型」很重要。
审查若再去问一次聊天模型「你觉得缺什么」，你只是把校验器换成了更贵、更不稳的校验器。

### 5.9.2 可以与 compact 共享的纯函数

```python
"""book_examples/review_page_gaps.py
审查是纯函数，工具只是外壳。"""

from __future__ import annotations

import json
from pathlib import Path

from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.pages import PagePlan, PlannedPage


def review_page_gaps(
    *,
    relative_path: str,
    markdown_dir: Path,
    page_plan: PagePlan,
    api_model: ApiModel,
) -> str:
    page = next(
        (p for p in page_plan.pages if p.relative_path == relative_path),
        None,
    )
    if page is None:
        return json.dumps({"error": f"Not a planned page: {relative_path}"})
    path = markdown_dir / relative_path
    if not path.is_file():
        return json.dumps({"error": f"Page not found: {relative_path}"})
    text = path.read_text(encoding="utf-8")
    missing_outline = [item for item in page.outline if item not in text]
    missing_symbols = [
        name for name in page.symbol_refs if name.split(".")[-1] not in text
    ]
    return json.dumps(
        {
            "relative_path": relative_path,
            "kind": page.kind.value,
            "missing_outline": missing_outline,
            "missing_symbols": missing_symbols,
        },
        indent=2,
    )
```

启发式很粗：大纲条目以字面量出现在文件里，符号取限定名最后一段。
粗没关系。
练习的目标是把「看一看」从「写一写」里拆出来。
真产品里你可以用标题正则、可以用签名字符串。
不要在第一版就调用模型。

### 5.9.3 包成第六个观察工具

在 `as_langchain_tools` 里再登记一个 `StructuredTool`，`func=self.review_page_gaps`，描述写成 “Return JSON gaps for a planned page. Does not write files.”
方法内部只调用纯函数。
deep 与 compact 因此共享同一份法律。

### 5.9.4 deep 该不该在 `write_page` 之前调用它

可以建议，不要强制成隐藏写入。
更好的产品设计是：写入后抽查，修复工单引用审查结果。
若在写之前强制审查基线，你会得到「基线缺散文标题」的噪声，因为确定性页面的标题用词未必等于大纲英文词。
先校准启发式，再绑进循环。
否则第六个工具会变成第六个溢出源。

### 5.9.5 compact 如何复用而不用工具

在 `_normalize_output` 成功后、`write_page` 之前，调用同一纯函数。
若 `missing_symbols` 非空，拒绝本次更新并留下基线，打一条 warning。
compact 仍然没有工具循环。
它只是多了一个本地守卫。
守卫属于你的代码，不属于模型的心情。

### 5.9.6 在玩具类型页上的假想结果

若模型把 `Calculator.md` 写成只有一段简介、丢掉 `## Members`，审查应报告大纲缺口。
若模型写了 Members 却漏掉 `reset`，符号列表应能抓到。
若模型发明 `subtract`，这个粗函数抓不住发明——那要靠「只允许出现 symbol_refs 里的名字」的反向检查。
你可以在练习里加反向检查。
反向检查比再写一句「不要捏造」更硬。

### 5.9.7 练习清单

- 纯函数有单测，不启动模型。
- 工具描述标明只读。
- compact 与 deep 调用同一函数。
- 不把审查结果再送进一次聊天去「解释缺口」。
- 量过它对 4k 窗口的 token 成本。

---

## 读完本章你应能做到什么

你应能用自己的话解释：工具是菜单，不是超能力。
你应能画出 deep 与 compact 在 `python_toy` 上的不同走法。
你应能不看代码说出五个工具的名字，并指出唯一的变更点。
你应能解释为何默认是 compact，以及 deep 失败后梯子怎样落到基线。
你应能指出 `DocumentationOrchestrator` 为什么不 import DeepAgents。
你应能设计一个只读审查函数，并说明它怎样同时服务两种写作者。

自检：合上书，在纸上写 `write_site` 的前三件事。
答案必须是：建目录、发射确定性基线、再决定要不要 LLM。
若你写的第一件事是 `create_deep_agent`，请把本章从 5.1 再读一遍。

第 5b 章会离开写作者核心，讲授作为入口适配器的 Typer。
再往后是本地模型宿主与 MDWeb 配置。
写作者是专家。
专家再强，也要有一扇门让操作者走进车间。
那扇门是命令行。
