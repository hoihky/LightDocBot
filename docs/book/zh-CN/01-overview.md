---
title: LightDocBot 概览
order: 1
---

# 第 1 章 — LightDocBot 概览

若要从零构建一个文档智能体，第一件事不是挑选框架。
第一件事是把问题说清楚，清楚到你能指出：哪些输出错了会害人，哪些输出平淡仍然有用。
框架可以替换，问题边界却很难事后修补。
LightDocBot 存在，正因为 API 参考文档卡在一个尴尬的中间地带：纯手写太重复，把仓库整段塞进聊天模型又太不结构化。

本章面向智能体开发初学者。
它会用产品语言而不是库名来讲 LightDocBot 做什么、不做什么、一次任务怎样流动、技术栈为什么那样选。
读的时候请把 `samples/python_toy` 开在旁边。
样品很小，小到你可以在一页纸上列出全部公共符号。
正是这种小，才适合当第一堂课的教具。

---

## 1.1 API 文档智能体真正要解决的问题

API 参考不是博客，也不是发布会讲稿。
读者打开一页，心里已经有具体问题：这个类型叫什么？有哪些方法？参数叫什么名字？默认值是什么？返回什么？会不会抛错？
签名错了，页面就有害。
说明文字枯燥但准确，页面仍然有用。
这种不对称必须主导设计，否则你会不自觉地去优化「读起来像不像高级文档」，而不是优化「能不能被当成契约来用」。

手写参考在作者细心时可以很准。
问题是代码会变。
今天的 `divide(numerator, denominator)` 明天可能改名，后天可能多一个参数。
跨 Python、C#、C++ 和多个包做纯人工同步，会把团队拖进一场永远打不完的文档战争。
战争的结局通常不是「文档更完美」，而是有人开始在代码评审里假装没看见过期页面。

另一边，让大模型「给这个仓库写文档」听起来诱人。
直到你把真实目录树塞进去。
模型可能漏文件，可能发明从未存在的方法，可能把测试辅助函数写成公共 API，可能把整个上下文窗口花在总结目录名上。
散文再流畅，清单不可信就没用。
更糟的是，这种错误带有自信的语气，初学者不容易察觉。

因此 LightDocBot 把人们常常过早粘在一起的两件事拆开。
第一件事叫盘点：发现代码公开暴露了什么。
第二件事叫叙述：用可读的 Markdown 解释盘点结果，并可选地发布 HTML。
只有第二件事需要语言模型。
第一件事需要扫描器、解析器和稳定的数据模型。

如果你只记住本章一个比喻，请记住这个。
盘点像仓库盘货，叙述像写货架标签。
盘货不能靠一位口才很好的店员凭印象报数。
标签可以写得生动一点，但货号必须来自库存系统。

---

## 1.2 一个会说谎的智能体，和一个会盘点的智能体

下面两段小例子都是为本书新写的。
它们不是 LightDocBot 源码，却能让初学者在十行以内看见分叉点。

先看会说谎的版本。
它把「有哪些函数」这个问题交给一次补全。

```python
"""book_examples/lying_inventory.py
反面教材：让模型同时负责盘点和叙述。"""

from pathlib import Path


def ask_model_to_invent_docs(source: str, chat) -> str:
    prompt = (
        "阅读下面的 Python 源码，列出所有公共 API，"
        "并给每个函数写一段友好说明。\n\n"
        f"{source}"
    )
    return str(chat.invoke(prompt).content)


if __name__ == "__main__":
    text = Path("samples/python_toy/calculator/ops.py").read_text(
        encoding="utf-8"
    )
    # chat 在这里被故意省略：问题不在客户端怎么写，
    # 而在你把事实裁判权交给了补全。
    print("不要在没有解析器的情况下运行这个函数。")
```

这个函数在演示日可能很讨喜。
它的失败模式却很阴险：输出始终「看起来像文档」。
缺少的方法不会留下空位，多出来的方法也不会标成可疑。
你很难写一条单元测试说「必须出现 `divide` 且参数名为 `denominator`」，因为金标准活在模型的心情里。

再看会盘点的版本。
它用标准库 `ast` 抽出自由函数，再用固定模板渲染。

```python
"""book_examples/honest_inventory.py
正面教材：盘点走语法树，叙述走模板。"""

from __future__ import annotations

import ast
from pathlib import Path


def list_top_level_functions(source: str) -> list[str]:
    tree = ast.parse(source)
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            names.append(node.name)
    return names


def render(names: list[str]) -> str:
    lines = ["# 公共函数", ""]
    for name in names:
        lines.append(f"- `{name}`")
    return "\n".join(lines)


if __name__ == "__main__":
    source = Path("samples/python_toy/calculator/ops.py").read_text(
        encoding="utf-8"
    )
    print(render(list_top_level_functions(source)))
```

对 `ops.py` 运行后，你应看到 `add` 和 `divide`。
`Calculator` 是类，不会出现在这个最小清单里。
这不是缺陷，这是边界：你明确知道自己盘到了哪一层。
LightDocBot 的 `PythonParser` 会把类、方法、属性和文档字符串一起收下。
原则已经一样了。

初学者误区是看见第二段「不够智能」，就退回第一段。
请把「不够智能」翻译成「足够可测」。
可测的盘点可以在 CI 里守夜；漂亮的幻觉不能。

---

## 1.3 倒逼架构选择的三项目标

在选定任何包之前，三项目标已经塑造了 LightDocBot。
它们不是事后贴上去的宣传语。
它们会逼你做出分层、逼你写出端口、逼你接受降级。

第一项目标是混合抽取。
确定性语言解析器拥有事实：有哪些模块，模块含哪些类型，类型暴露哪些方法，方法带哪些参数，源码里已有哪些文档注释。
语言模型可以润色措辞，可以重排说明段落，可以补上缺失散文，但绝不能成为符号清单的唯一权威。
即便模型服务离线，系统仍应产出签名准确的页面。
这一点直接决定了写作流水线的顺序：永远先 `emit_deterministic`，再考虑是否增强。

第二项目标是本地优先推理。
许多智能体教程默认你有云端密钥。
这对演示很方便，对私有代码库却很脆弱。
把未脱敏的仓库贴到云端，本身就是一次架构失败，哪怕提示词写得很礼貌。
LightDocBot 默认对接 OpenAI 兼容的本地服务，例如 llama.cpp 的 HTTP 接口。
云端模式仍然可用，但是显式配置选择，而不是未标明的默认路径。
这一目标后来还逼出一条实践教训：小本地模型扛不住重型多工具循环，于是默认写作者变成了逐页增强的 compact 模式。

第三项目标是可教学。
仓库应展示整洁架构与经典模式，却不要建成抽象的大教堂。
读者应能指着一个文件说出它的角色。
这就是为什么端口住在 `core`，适配器住在 `infrastructure`，而 CLI 从不直接构造 C# 解析器。
可教学不是少写代码，而是让每处复杂都有名字、有边界、有失败故事。

合在一起，这些目标意味着：系统在该无聊的地方保持无聊，只在真正需要野心的地方野心勃勃。
扫描规则应当无聊。
签名抽取应当无聊。
页面计划应当无聊。
允许漂亮的地方是说明文字，以及站点主题。
初学者若把野心用错地方，通常会得到一个会讲故事但不会盘货的机器人。

---

## 1.4 样品仓库：请先把它当成规范，而不是玩具

打开 `samples/python_toy/calculator/ops.py`。
它短到可以整文件读完。
请读的时候当规范看：这就是解析器必须看见的最小世界。

```python
# 来自 samples/python_toy/calculator/ops.py（节选）
def add(left: float, right: float) -> float:
    """Return the sum of two numbers."""
    return left + right


def divide(numerator: float, denominator: float) -> float:
    """Divide *numerator* by *denominator*.

    Raises:
        ZeroDivisionError: If *denominator* is zero.
    """
    if denominator == 0:
        raise ZeroDivisionError("denominator must not be zero")
    return numerator / denominator


class Calculator:
    """Stateful calculator that tracks the last result."""

    def __init__(self, initial: float = 0.0) -> None:
        self._value = initial

    @property
    def value(self) -> float:
        """Current accumulator value."""
        return self._value
```

这里有自由函数、有类、有构造方法、有只读属性、有会抛异常的说明。
文档智能体如果连这个世界都盘不清，就不配去碰更大的树。
C# 样品 `samples/csharp_toy/Calculator.cs` 和 C++ 样品 `samples/cpp_toy/include/calculator.hpp` 讲述几乎同一套故事，只是换了语言的衣服。
三套样品并排放，是为了让你看见：领域模型必须跨语言稳定。
`ApiFunction` 不在乎自己来自 `def` 还是来自 `public static int Add`。

初学者误区是嫌样品「不够真实」。
真实仓库会把课上砸。
请先用样品建立金标准：生成页必须出现哪些标题、哪些签名、哪些相对链接。
金标准稳定之后，再把扫描器对准更大的根目录。
那时你能区分「解析器不支持这种语法」和「我的排除规则把源码目录跳过了」。

---

## 1.5 跑一次任务时产品实际做什么

想象你把 LightDocBot 指向 `samples/python_toy`。
下面按时间顺序讲。
每一步都对应仓库里的真实对象。
你可以在脑内播放，也可以对照第 2 章的图节点名字。

程序先扫描目录树。
`ProjectScanner` 收集扩展名感兴趣的文件，并跳过通常充满噪声而非 API 表面的目录：`.git`、虚拟环境、构建产物、`node_modules` 等。
扫描结果是 `ProjectScanResult`：一份候选清单，还不是文档。
清单上的每一项是 `SourceFile`，带路径、相对路径、语言和字节数。

接着，每个候选文件交给一种语言策略。
Python 文件走基于 `ast` 的解析器。
C# 文件走能理解常见公开声明与 `///` 注释的结构扫描。
C++ 头文件走以头文件为中心的抽取。
每个解析器返回一个或多个 `ApiModule`。
`ApiModelBuilder` 再按语言和限定名合并模块，得到整次运行的结构化核心 `ApiModel`。

有了模型之后，`PagePlanner` 决定应存在哪些 Markdown 页：站点索引、语言索引、模块页、类型页。
计划里的每一页是 `PlannedPage`，带相对路径、标题、大纲和符号引用。
只有计划存在之后才开始写作。
这个顺序保护你：写作者不能自由发明站点地图。

写作永远先写确定性基线。
基线已含 YAML front matter、标题、签名、参数表与相对链接。
若启用 LLM 增强，写作者在基线之上改进页面。
若增强失败，基线仍在。
校验检查计划中的页面是否像一个连贯的 MDWeb 站点。
最后，除非跳过 HTML，MDWeb 把 Markdown 目录变成静态 HTML。

同一引擎有两扇门。
Typer CLI 方便本地操作者。
FastAPI 服务方便自动化。
两扇门都创建 `DocJobRequest` 并调用同一个编排器。
避免重复是你搭建自己智能体时应尽早养成的习惯：先决定领域任务对象，再让每个入口表面翻译成它。

把这条流水线写成一张清单并不够。
你还需要知道每一步的失败长什么样。
扫描根目录不存在，任务不该开始。
某个文件读失败，应跳过并记录，而不是让整次运行崩溃。
某个文件语法太怪，解析器应返回空列表。
模型服务宕机，应留下基线。
HTML 工具缺失，应允许 `--skip-html`。
产品是一条能降级的链，不是一座只能全亮或全灭的灯。

---

## 1.6 用代码把「一次任务」钉住

打开 `src/lightdocbot/core/models/job.py`。
`DocJobRequest` 就是入口表面必须翻译成的那句话。

```python
# 来自 src/lightdocbot/core/models/job.py（课堂节选）
class DocJobRequest(BaseModel):
    source_root: Path
    markdown_dir: Path | None = None
    html_dir: Path | None = None
    project_name: str | None = None
    site_title: str | None = None
    llm_mode: LlmMode | None = None
    skip_html: bool = False
    skip_llm: bool = False
    config_path: Path | None = None
```

请注意它不知道自己来自命令行还是 JSON。
`source_root` 是 `Path`，因为领域层要走路程，不是要给浏览器看字符串。
`skip_llm` 和 `skip_html` 是一等字段，因为离线和只出 Markdown 是正式产品路径，不是调试开关私藏。

结果对象同样重要。

```python
# 来自 src/lightdocbot/core/models/job.py（课堂节选）
class DocJobResult(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid4()))
    status: JobStatus = JobStatus.PENDING
    source_root: Path | None = None
    markdown_dir: Path | None = None
    html_dir: Path | None = None
    project_name: str | None = None
    languages: list[str] = Field(default_factory=list)
    module_count: int = 0
    type_count: int = 0
    page_count: int = 0
    message: str | None = None
    errors: list[str] = Field(default_factory=list)
    llm_mode: LlmMode | None = None
```

`errors` 是列表，不是单个异常字符串。
一次文档任务常常「大体成功、局部失败」：写了二十页，有两页链接断开。
把这种事情表示成进程崩溃，操作者只能重来；表示成带错误列表的结果，操作者可以决定是否发布。
`JobStatus` 里还有 `pending`、`running`、`cancelled`，当前主路径主要用成功和失败。
预留不是浪费，是避免六个月后另发明一套词汇。

初学者练习：用自己的语言给每个字段写半句话。
写不出的字段，就是你还没理解的产品决策。
例如 `llm_mode` 为什么可空？
因为请求可以不指定，回退到配置里的默认模式。
这是「请求覆盖配置」的缝，第 2 章会再谈。

---

## 1.7 结构化核心：`ApiModel` 才是心脏

很多人以为智能体的心脏是提示词。
在 LightDocBot 里，心脏是 `ApiModel`。
提示词可以改，心脏形状变了，扫描、规划、写作、工具和校验全部要跟着改。
所以它必须无聊、稳定、跨语言。

打开 `src/lightdocbot/core/models/api.py`。
层次是模块包含类型与自由函数，类型包含方法与属性，函数包含参数。

```python
# 来自 src/lightdocbot/core/models/api.py（课堂节选）
class ApiParameter(BaseModel):
    name: str
    type_name: str | None = None
    default_value: str | None = None
    is_optional: bool = False
    doc: str | None = None


class ApiFunction(BaseModel):
    name: str
    kind: SymbolKind = SymbolKind.FUNCTION
    parameters: list[ApiParameter] = Field(default_factory=list)
    return_type: str | None = None
    signature: str | None = None
    visibility: str = "public"
```

`signature` 字段特别值得停一下。
它是已经格式化好的人读签名，供 Markdown 直接引用。
写作者若需要展示签名，应使用这个字段，而不是自行根据印象拼。
deep 模式的 `get_symbol` 工具返回 JSON，里面同样带着这些字段。
工具不是让模型去「再读一遍源码」，而是让模型去查询已经盘点好的库存。

`ApiModel` 还提供查找方法。

```python
# 来自 src/lightdocbot/core/models/api.py（课堂节选）
def find_module(self, qualified_name: str) -> ApiModule | None:
    for module in self.modules:
        if module.qualified_name == qualified_name:
            return module
    return None

def find_type(self, qualified_name: str) -> ApiType | None:
    for module in self.modules:
        for api_type in module.types:
            if api_type.qualified_name == qualified_name:
                return api_type
    return None
```

查找失败返回 `None`，而不是编造一个空类型。
这又是同一纪律：不知道就说不知道。
你自己写工具时请复制这个习惯。
模型很擅长把「找不到」补成一段听起来合理的 JSON。
端口层必须先拒绝这种补全。

---

## 1.8 页面计划：写作者的地图，不是写作者的灵感

没有计划的写作者会像没有目录的作者，容易写着写着发明新章。
`PagePlanner` 的工作是根据 `ApiModel` 决定站点形状。
站点索引、每种语言一个索引、每个模块一页、每个类型一页。

```python
# 来自 src/lightdocbot/application/services/page_planner.py（课堂节选）
pages.append(
    PlannedPage(
        page_id="index",
        kind=PageKind.INDEX,
        title=title,
        relative_path="index.md",
        order=order,
        outline=["Overview", "Languages", "Modules"],
    )
)
```

`relative_path` 决定 Markdown 落在哪。
`order` 给 MDWeb 一类的站点生成器提供排序。
`outline` 告诉写作者这一页大致该有哪些节。
`symbol_refs` 把页面钉到具体符号上，增强时可以只投喂相关事实，而不是整份 `ApiModel`。

这套计划有一个对初学者很重要的副作用：你可以用计划做校验。
校验器不必理解「文档好不好读」，它只问：计划中的路径是否存在？标题在不在？front matter 还在不在？相对链接是否指向计划内的页面？
能自动问的问题，就不要留给模型去反省。

练习：假设样品里多了一个 `Matrix` 类。
规划器应当多出哪一页？
路径大概是 `python/<module-slug>/types/Matrix.md`。
你若能在不看代码的情况下说出这个答案，说明你已经把「模型决定写什么」从脑子里清出去了。
决定写什么的是计划，决定怎么写得更好读的才是模型。

---

## 1.9 两扇门，一个门面

打开 `src/lightdocbot/main.py` 和 `src/lightdocbot/api/app.py`。
命令行这样翻译：

```python
# 来自 src/lightdocbot/main.py（课堂节选）
request = DocJobRequest(
    source_root=source.resolve(),
    markdown_dir=markdown_dir.resolve() if markdown_dir else None,
    html_dir=html_dir.resolve() if html_dir else None,
    project_name=project_name,
    site_title=site_title,
    llm_mode=llm_mode,
    skip_html=skip_html,
    skip_llm=skip_llm,
    config_path=config,
)
result = container.orchestrator.run(request)
```

HTTP 这样翻译：

```python
# 来自 src/lightdocbot/api/app.py（课堂节选）
request = DocJobRequest(
    source_root=source.resolve(),
    markdown_dir=Path(body.markdown_dir).resolve() if body.markdown_dir else None,
    html_dir=Path(body.html_dir).resolve() if body.html_dir else None,
    project_name=body.project_name,
    site_title=body.site_title,
    llm_mode=body.llm_mode,
    skip_html=body.skip_html,
    skip_llm=body.skip_llm,
)
result = box["container"].orchestrator.run(request)
```

两段代码几乎是双胞胎。
这不是复制粘贴事故，这是设计成功的迹象：差异只发生在「如何把外部世界变成 `Path` 和枚举」，之后动词只有一个 `run`。
HTTP 还多做一件 CLI 用 Typer 帮你做的事：检查 `source_root` 是不是目录，不是则返回 400。
领域引擎不应靠抛文件系统异常来表达「调用者给了错路径」。
那是入口表面的翻译责任。

初学者误区是先做漂亮的 OpenAPI 页面，再倒推领域对象。
请反过来。
先让 CLI 能跑确定性生成，再让 HTTP 说同一句话。
若 HTTP 能做而 CLI 不能做，多半是你把业务逻辑写进了路由。
若 CLI 能做而 HTTP 不能做，多半是 Schema 漏字段。
对齐两扇门，是发现职责泄漏的廉价测试。

---

## 1.10 技术栈：为缝合点而选，不为潮流而选

实现语言选 Python，是因为包装成熟，对目标语言之一有内置 AST，并且围绕类型化配置与智能体运行时的生态足够密。
密不等于必须全用。
LightDocBot 用到的每一块，都对应一个预计会替换或预计会教的缝。

Pydantic 让跨边界的形状尽早失败。
YAML 变成配置，JSON 变成请求，解析输出变成 `ApiModel`，若每次都靠字典的键去碰运气，智能体系统会积累一类「跑了四十秒才发现拼写错」的缺陷。
FastAPI 与 Typer 在这里不是互相竞争的产品身份，而是同一门面上的两个适配器。
你完全可以想象第三扇门：消息队列消费者。
只要它翻译成 `DocJobRequest`，车间不必知道。

LangChain 主要作为聊天模型客户端的便利层出现，尤其方便 OpenAI 兼容端点。
LangGraph 作为让阶段显式化的工作流运行时出现。
DeepAgents 作为可选的长程写作者出现，而不是应用内核。
llama.cpp 通过 HTTP 接入，因此模型权重不必进入 git 仓库。
MDWeb 仍是子进程适配器背后的外部静态站点生成器，避免 LightDocBot 重做主题与导航。

注意这些名字背后的模式。
每个依赖都引入在「很可能被替换」的缝合点。
你可能换模型宿主，可能换 HTML 渲染器，可能加语言。
你不太可能放弃结构化 `ApiModel` 这个想法。
围绕那种稳定性来构建你自己的智能体。

一张给初学者的替换表：

```text
若你想换……          你应该动……                 你不该动……
本地模型宿主          ILlmProvider 适配器         ApiModel 字段
云端厂商              LlmEndpointSettings         解析器
HTML 主题             MDWeb 配置                  提示词
新语言                ILanguageParser 新策略      FastAPI 路由
新入口（例如队列）     新的翻译器                  编排器内部阶段
```

若某次改动迫使你同时修改圆心和外缘，说明缝合点画错了，或者根本还没有缝。

---

## 1.11 仓库布局作为教学地图

在 `src/lightdocbot/` 下你会看到 `core`、`application`、`infrastructure`、`composition`、`api` 与 `main.py`。
依赖规则就是图例。
`core` 从不导入 infrastructure。
应用代码依赖端口。
infrastructure 实现端口。
composition 把实现接到编排器。
API 与 CLI 把用户意图翻译成领域请求。

从零搭建时，请比「感觉有必要」更早地创建这副骨架。
单个 `agent.py` 能很快做出演示，也能更快制造维护问题。
LightDocBot 的布局存在，是为了让解析器变更不必强迫 FastAPI 重写，也让 MDWeb 主题变更不必强迫提示词重写。

初学者常问：空文件夹是不是太夸张？
空文件夹不夸张，空的职责才夸张。
你可以先只放端口和两三个模型，应用层暂时用函数而不是类。
重要的是依赖方向从第一天就指向圆心。
等代码长大再拆目录，目录会带着错误的 import 一起长大。

配套配置与样品同样是地图的一部分。

```text
config/default.yaml           可提交的默认行为
config/local.yaml.example     本机覆盖模板
config/local.yaml             本机覆盖（gitignore）
.env.example / .env           密钥
samples/                      三种语言的最小规范
tests/                        解析、配置、API、写作者
docs/book/                    你正在读的书
TUTORIAL.md                   较短的步骤教程
```

把测试放进地图里，是因为测试也是架构的使用者。
能用假扫描器测规划器，说明端口没有说谎。
只能靠启动 llama.cpp 才能测规划器，说明有人把 I/O 偷偷砌进了圆心。

---

## 1.12 写作者的两种脾气：compact 与 deep

产品在写作层提供两种策略，由 `WriterMode` 选择。
默认是 compact：一页一次小提示，不走工具循环，上下文用 `max_context_chars` 截断。
deep 则创建带工具的 harness，允许模型列出计划页面、按限定名取符号、读写 Markdown。

这个选择被本地优先目标逼出来。
小模型加上工具 schema、系统提示和多轮历史，会在写出第一页之前就把窗口撑满。
教程若把 deep 画成唯一正统，会让只有笔记本的读者以为自己失败了。
其实失败的是「harness 重量与模型实力不匹配」。

无论哪种脾气，顺序不变。
`DocumentationWriterAgent.write_site` 先发射确定性基线。
`use_llm=False` 时直接返回。
compact 失败时留下基线。
deep 创建失败时降级到 compact。
产品承诺不是「每次都妙笔生花」，而是「每次都有可发布的地板」。

```python
# 来自 src/lightdocbot/application/agents/doc_writer.py（课堂节选）
self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)

if not use_llm:
    logger.info("Skipping LLM writer; deterministic Markdown only.")
    return False
```

请把这几行当成产品宪法。
后文所有炫技都站在这几行之上。
删掉它们去追求「更端到端的智能」，你会回到第 1.2 节那个会说谎的函数。

---

## 1.13 应贴在便签上的三句话

读完全书时请抓住三句话。
解析器产出事实。
写作者产出必须尊重那些事实的散文。
MDWeb 从已遵守发布约定的 Markdown 产出网站。
几乎所有后续设计争论，都是在争某一职责该由哪一句话拥有。

若需求是「让文档更有趣」，那属于写作者。
若是「支持 Rust 公共模块」，那属于解析器与注册表。
若是「改侧边栏主题」，那属于 MDWeb 或其适配器设置。
当这些句子坍缩成一团叫「直接问模型」的东西时，智能体就开始乱。

再补一句给初学者的自我检查。
当你准备新加一个功能，先问它在 `--skip-llm` 下是否仍有一种降级形态。
若完全没有，它可能根本不属于这个智能体，或者它把事实藏进了只有模型能看见的地方。
文档机器人可以没有俏皮话；它不能没有签名。

---

## 1.14 本书希望你成为怎样的设计者

本章不只是描述成品工具，也在描述搭建它所需要的设计者气质。
你得愿意写不风光的解析代码。
你得忍住不让模型发明结构。
你得把配置与隐私当作架构的一部分。
你得接受「降级仍算成功」：产出准确但朴素 Markdown 的文档任务，好过因模型上下文溢出而崩溃的任务。

若你是 Python 学习者，LightDocBot 展示包、配置、CLI 与 HTTP 如何共享一个核心。
若你是智能体构建者，它展示 LangGraph 如何编排业务过程，而写作 harness 可以保持可选。
若你是文档工具作者，它展示为何 Markdown 是分析与发布之间有用的交换格式。

气质比技术更难教，但可以用反例逼近。
看到报错就立刻把更多源码贴进提示词，是一种气质。
看到报错先问「这一步的输入契约是什么」，是另一种。
本书站在第二种。
第一种偶尔能救演示，几乎救不了系统。

---

## 1.15 逐步练习：用手指走完一次确定性生成

请实际做，不要只读。

第一步，激活虚拟环境，确认 `lightdocbot version` 能打印 `0.1.0` 或当前版本。

第二步，运行：

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown_overview \
  --skip-html --skip-llm -v
```

第三步，打开 `docs_out/markdown_overview/index.md`。
记下标题和指向 `python/index.md` 的链接。

第四步，打开语言索引和模块页。
确认 `add` 与 `divide` 出现在函数列表里。

第五步，打开类型页。
把 `Calculator` 的方法与 `ops.py` 逐行对照。
`value` 应作为属性出现，`reset` 应作为方法出现。

第六步，故意把 `--skip-llm` 去掉但保持模型服务关闭，再跑一次到另一个目录。
观察任务是失败中止，还是留下基线并在错误列表里记录增强失败。
不同版本的行为细节以你跑到的代码为准；你要训练的是「看结果对象，而不是只看退出码」的习惯。

第七步，把观察写成五句话的实验记录。
记录里不许出现框架名，只许出现产品词：扫描、解析、计划、基线、增强、校验、发布。
若你写着写着只能写出库名，说明心智模型还停在零件摊上。

---

## 1.16 逐步练习：自己合并一份迷你 `ApiModel`

下面这个练习帮助你理解 `ApiModelBuilder` 在做什么，而不必先读完解析器章。
请把两个模块记录合并成一个，注意同一限定名应当合并类型列表。

```python
"""book_examples/merge_modules.py
课堂练习：合并同名模块。"""

from lightdocbot.core.enums import Language, SymbolKind
from lightdocbot.core.models.api import ApiFunction, ApiModule, ApiType


def merge(left: ApiModule, right: ApiModule) -> ApiModule:
    if left.qualified_name != right.qualified_name:
        raise ValueError("只能合并同一限定名")
    merged = left.model_copy(deep=True)
    merged.types.extend(right.types)
    merged.functions.extend(right.functions)
    if not merged.doc and right.doc:
        merged.doc = right.doc
    return merged


mod_a = ApiModule(
    name="ops",
    language=Language.PYTHON,
    qualified_name="calculator.ops",
    types=[
        ApiType(
            name="Calculator",
            kind=SymbolKind.CLASS,
            qualified_name="calculator.ops.Calculator",
        )
    ],
)
mod_b = ApiModule(
    name="ops",
    language=Language.PYTHON,
    qualified_name="calculator.ops",
    functions=[
        ApiFunction(name="add", kind=SymbolKind.FUNCTION),
    ],
)

out = merge(mod_a, mod_b)
assert len(out.types) == 1
assert len(out.functions) == 1
print("合并后类型数", len(out.types), "函数数", len(out.functions))
```

真实的 `ApiModelBuilder._merge_modules` 还按语言组成键，并在最后排序。
你的迷你版已经抓住关键：解析器可以按文件返回碎片，领域层负责变成一张完整地图。
没有这步合并，多文件包会变成一堆互相不认识的小模块，规划器会画出碎站点。

若你把合并做成「后写入的覆盖先写入的」，文档会随扫描顺序抖动。
排序和稳定键是产品细节，也是架构细节。
智能体输出若每次运行都不一样，操作者会失去对基线的信任，进而把希望重新押回模型的口才。
那是一种退步。

---

## 1.17 初学者误区清单（产品层）

误区一：把 README 生成和 API 参考生成当成同一产品。
README 面向项目故事，API 参考面向符号契约。
LightDocBot 站在后者。
用它去写「我们公司的愿景」会用错工具。

误区二：认为多语言支持等于内置三种完整语言前端。
v1 的 C# 与 C++ 解析器是实用扫描，不是编译器。
支持多语言首先等于领域模型不绑死 Python 的 `ast` 形状。
策略可以逐步变聪明，模型应一开始就跨语言。

误区三：认为本地优先只是省钱。
更重要的是默认隐私姿态和可演示性。
没有密钥的笔记本上，`--skip-llm` 仍然能教完架构课。
这一点让本书成为课堂，而不是云厂商的漏斗。

误区四：认为「智能」越多越好。
给写作者无限工具，包括 shell 和任意写盘，会把文档任务变成一次无人值守的事故。
LightDocBot 的 deep 工具集很窄：列出模块、取符号、列出计划页、读页、写页。
窄是功能，不是寒酸。

误区五：认为配置是运维的事，不是设计的事。
`writer_mode` 默认 compact，`llm.mode` 默认 local，都是产品决策写进 YAML。
把危险默认留给「以后再改」，以后通常不会改，直到第一次事故。

误区六：认为只要提示词写「不要编造」就算做了安全设计。
提示词是请求。
解析器、计划和校验器才是约束。
请求可以被忽视，约束会在结果对象里留下证据。

把这份清单在读第 2 章之前再看一遍。
架构章会把这些误区翻译成禁止导入和降级路径。
没有产品层的误区意识，架构规则会像礼仪手册，而不像事故预防。

---

## 1.18 类比加深：车站、菜谱与地图测绘

把一次文档任务想成火车进站。
扫描是检票，只让持有效车票（感兴趣的扩展名）的旅客进站。
解析是安检分拣，把旅客按目的地放入不同车厢（模块与类型）。
规划是排时刻表，决定今天开哪些车。
基线写作是按时刻表发车，不管今天有没有广播员。
LLM 增强是广播员把到站提示说得更清楚。
校验是调度确认车次和站牌一致。
MDWeb 是把时刻表印成旅客手里的小册子。
CLI 和 HTTP 是两个售票窗口，背后同一条铁轨。

再把解析器想成测绘队。
测绘队用仪器量土地，不靠诗人描述「那片地大概有一个湖」。
写作者可以在地图边上写旅游介绍，却不能把湖画到没有水的地方。
MDWeb 是印刷厂，拿已经审核的地图去印。
印刷厂不负责重新测量。

这些画面若显得幼稚，请原谅。
初学者在框架文档里泡久了，会失去对「谁拥有测量权」的直觉。
把测量权还给仪器，智能体项目会立刻安静下来。

---

## 1.19 你现在就可以在自己项目里做的最小移植

不必 fork LightDocBot。
先在自己的仓库里做一个下午就能完成的移植实验。

选定一种你熟悉的输出，例如「把 Python 包的公开函数列成 Markdown」。
创建三个文件：`models.py`、`parse.py`、`render.py`。
禁止第四个文件去调用模型。
用测试锁住：对一份夹具源码，函数名列表必须等于期望值。
渲染必须包含那些名字。

做完之后，再允许第四个文件 `enrich.py` 读取已渲染的 Markdown 和事实 JSON，产出更顺的段落。
`enrich.py` 失败时，主程序仍打印 `render.py` 的结果。
恭喜，你已经移植了混合抽取的精神，尽管还没有端口、图和 HTTP。

然后才考虑是否引入 LightDocBot 那种分层。
分层是为了变化，不是为了第一次打印清单。
但混合抽取必须从第一次打印清单就存在。
顺序颠倒，以后补分层会把提示词里的既成事实一起固化。

```python
"""book_examples/mini_port.py
下午实验的主程序形状。"""

from pathlib import Path


def main(source: Path, enrich) -> str:
    from parse import extract
    from render import to_markdown

    facts = extract(source.read_text(encoding="utf-8"))
    baseline = to_markdown(facts)
    try:
        return enrich(baseline, facts) or baseline
    except Exception:
        return baseline
```

把 `enrich` 做成依赖注入，而不是在 `main` 里写死客户端。
这已经是组合根的胚胎。
第 2 章会把它养大。

---

## 1.20 命令行开关怎样翻译成产品意图

打开 `src/lightdocbot/main.py` 的 `generate` 命令参数列表。
每一个开关都对应上一节某个产品决策，而不是随便堆出来的便利。

`--skip-llm` 说：本次只要事实地板。
`--skip-html` 说：本次停在 Markdown，不叫印刷厂。
`--llm-mode` 说：本次覆盖配置里的本地或云端选择。
`--markdown-dir` 与 `--html-dir` 说：产物放到哪里，别默默写进别人的目录。
`--name` 与 `--title` 说：站点如何自称。
`--config` 说：用哪一份 YAML 当这次运行的底。
`-v` 说：把日志打开，我要看见阶段，不只看见最终表格。

请把这些开关读成产品语言，不要读成「程序员的玩具按钮」。
若某个开关无法用产品语言解释，它可能不该存在，或它泄漏了内部实现。
例如你若添加 `--dump-raw-ast`，那是调试器，应藏在开发文档里，不一定要成为一等 CLI。

对照一次真实调用和它生成的请求对象。

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm --name python_toy
```

对应的领域句子是：
源码根是样品目录，只要 Markdown，不要模型，项目名叫 `python_toy`。
HTML 目录为空，LLM 模式回退配置。
你若能在不看 Typer 的情况下说出这句人话，CLI 对你来说就已经是翻译器，而不再是魔法。

HTTP 的 `POST /generate` 说的是同一句人话，只是衣服换成 JSON。
字段名几乎一一对应，这是刻意的对称，方便你在两扇门之间迁移脚本。

```json
{
  "source_root": "samples/python_toy",
  "markdown_dir": "docs_out/markdown",
  "skip_html": true,
  "skip_llm": true,
  "project_name": "python_toy"
}
```

练习：把上面的 JSON 改成「需要 HTML、使用云端模式」的版本。
你应改 `skip_html` 为 `false`，并加上 `"llm_mode": "cloud"`。
然后问自己：密钥会不会出现在这份 JSON 里？
不应该。
密钥属于环境和配置，不属于每一次任务的公开身体。
把密钥塞进 generate 请求，是把部署秘密当成了业务字段。

---

## 1.21 确定性基线长什么样

只谈论基线而不看基线，容易把它想象成简陋的纯文本。
实际上它已经是一个遵守 MDWeb 约定的小站点。
下面是为课堂手工复刻的类型页骨架，字段来自 `MarkdownSiteBuilder` 的真实格式思路。

````markdown
---
title: Calculator
order: 4
---

# Calculator

**Kind:** `class`
**Qualified name:** `calculator.ops.Calculator`

Stateful calculator that tracks the last result.

## Properties

- `value`: `float` — Current accumulator value.

## Members

### `__init__`

```text
def __init__(initial: float = 0.0)
```

**Parameters**

| Name | Type | Default |
|---|---|---|
| `initial` | `float` | `0.0` |
````

请注意 YAML front matter、标题、种类、限定名、属性列表和参数表。
这些不是模型「觉得看起来专业」才加上的装饰。
它们是发射器按计划与 `ApiType` 填出来的。
LLM 若在增强时删掉 front matter，校验器应当能发现。
LLM 若把 `initial` 改成「起始值 x」，签名准确性就被破坏了。

compact 写作者的系统提示要求保留 front matter、不发明 API、只返回整页 Markdown。
提示是请求。
基线加校验才是约束。
看完基线再去谈提示词，你才知道提示词在保护什么。

练习：在生成目录里故意删掉某页的 `title:` 行，想象校验器应说什么。
合格的校验信息应点名文件和缺失字段，而不是说「文档质量不佳」。
质量是人的判断；缺失字段是机械事实。
智能体项目要把能机械处理的事实从质量讨论里救出来。

---

## 1.22 三种样品，同一份领域语言

Python 样品用 `def` 和 `class`。
C# 样品用 `namespace`、`public class` 和 `///`。
C++ 样品用 `namespace`、头文件和 Doxygen 风注释。
三种衣服底下，领域语言只有一份：模块（或命名空间）、类型、函数、参数。

打开 C++ 头文件的一角。

```cpp
// 来自 samples/cpp_toy/include/calculator.hpp（节选）
class Calculator {
public:
    explicit Calculator(double initial = 0.0);
    double value() const;
    double add(double amount);
    void reset();
private:
    double value_;
};
```

文档页不应把 `value_` 当成公共 API 来吹捧。
可见性是盘点的一部分。
解析器若把私有字段漏到站点上，不是「更完整」，而是更吵。
`ApiProperty.visibility` 和 `ApiFunction.visibility` 存在，就是为了让发射器可以过滤或标记。

初学者误区是要求三种解析器达到相同的完美程度，才肯相信领域模型。
请反过来：领域模型先稳定，解析器可以按语言诚实到不同深度。
Python 走语法树，本来就该更准。
C++ 走实用扫描，本来就会在宏面前认输。
认输写进日志，比假装支持整个预处理器更像工程。

练习：用表格比较三种样品里「加法」这一事实如何出现。
Python 是 `add(left, right)`，C# 是 `MathOps.Add`，C++ 是 `lightdocbot::samples::add`。
限定名不同，参数含义相同。
`ApiFunction` 必须同时装得下这三种写法。
装得下，多语言才是产品；装不下，你只是做了三个互不来往的小工具。

---

## 1.23 读完本章你应能做到什么

你应能用自己的话解释：为何 LightDocBot 拒绝把 LLM 当作 API 签名的唯一来源。
你应能不看代码就叙述一次从扫描到 HTML 的文档任务。
你应知道 CLI 与 HTTP 在何处汇合。
你应知道哪个包拥有领域含义、哪个包拥有 I/O。
你应能指出 `ApiModel` 和提示词谁才是心脏。
最重要的是，你应能在安装任何 AI 框架之前，先草绘出自己智能体的第一批文件夹，并写出一条不可谈判的事实约束。

自检问题如下。
请合上书回答，再翻回本节对照。

一次任务的输入对象叫什么？
一次任务的结构化核心叫什么？
谁决定有哪些 Markdown 页？
没有模型时是否仍有产品？
两扇门共用的动词是什么？
换主题该改提示词吗？
换语言该改 FastAPI 路由吗？

参考答案：`DocJobRequest`；`ApiModel`；`PagePlanner`；是，确定性基线；`orchestrator.run`；不该；不该。

第 2 章会把这篇产品故事变成可实现的架构：依赖规则、数据流、端口、组合、配置分层与失败行为。
那一章仍然面向初学者，但会开始点名 import 纪律。
纪律读起来像约束，用起来像自由：边缘可以狂实验，圆心不必每次陪葬。

若你此刻只想带着三样东西去第 2 章，就带这三样。
样品仓库是规范，不是玩具。
`ApiModel` 是心脏，提示词不是。
没有模型时仍然有产品，那件产品叫确定性基线。
三样齐了，依赖圆才不会画成一张库名海报。
