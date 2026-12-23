---
title: 前置内容
order: 0
---

# 构建 LightDocBot：设计一个本地优先的文档智能体

**这是一本写给智能体开发初学者的课堂笔记。**
**课堂不是幻灯片，而是一份可以跑起来的 Python 仓库。**
**你要学的不是背框架名字，而是亲手把「扫描、解析、规划、写作、校验、发布」拆成可替换的零件。**

---

## 这本书要带你去哪里

如果你打开过十篇「用大模型做智能体」的教程，多半见过同一种开场。
作者先 `import` 一个聊天客户端，再注册两三个工具，然后让模型在循环里自己决定下一步。
屏幕上很快出现一段像那么回事的回答，评论区里有人说「原来智能体就是这样」。
三天后你想把这套东西接到自己的代码仓库上，问题才从幕布后面走出来。

仓库里有虚拟环境、构建产物、测试夹具、生成代码和真正的公共 API。
模型会漏掉文件，会把私有方法写成公开接口，会给从不存在的函数编一段信心满满的说明。
你开始往提示词里加「不要编造」，效果却像在雾里喊话。
过不了多久，演示代码和真正要维护的系统之间出现一条深沟。
沟的这边是鼓掌，沟的那边是架构。

LightDocBot 就是为了填这条沟而存在的。
它是一个本地优先的 API 文档智能体：扫描源码树，抽出结构化 API 模型，写出 Markdown 参考页，再交给 MDWeb 生成静态 HTML。
它刻意保持在可以通读的体量，却按照生产系统的方式分层。
核心里放领域模型和端口，基础设施里放文件系统、HTTP 和子进程，应用层里放编排与写作者，最外缘才是 Typer 命令行和 FastAPI。

本书会带着你把这套结构走读一遍。
目标不是让你成为某个库的代言人。
目标是：合上书以后，你能自己搭一个同类项目。
你知道该先发明哪些契约，该把语言模型放在哪一层，该怎样在模型掉线时仍然交出可用文档。

请把这句话贴在显示器边上。
**事实由解析器拥有，散文由写作者拥有，网站由发布器拥有。**
三者可以协作，却不能混成一锅「直接问模型」。

---

## 智能体入门为什么常常停在鼓掌

初学者最容易把「模型会说话」理解成「系统会工作」。
这两者差得很远。
会说话的程序可以在一次聊天里表现聪明；会工作的系统必须在重复运行、错误输入、离线环境和半年后的代码变更里仍然表现稳定。

我们用一个故意写坏的小例子说明问题。
下面这段代码不是 LightDocBot 的一部分，而是本书为课堂新写的反面教材。
它看起来像智能体，实际上把所有困难都塞进了一次提示词。

```python
"""反面教材：把整座仓库塞进一次聊天。"""

from pathlib import Path

from langchain_openai import ChatOpenAI


def naive_document_repo(root: Path, model: ChatOpenAI) -> str:
    blobs: list[str] = []
    for path in root.rglob("*.py"):
        # 虚拟环境、测试缓存、生成代码全都会被扫进来。
        blobs.append(f"# {path}\n{path.read_text(encoding='utf-8')}")
    concatenated = "\n\n".join(blobs)
    prompt = (
        "请给下面这些源码写一份完整的 API 参考文档。"
        "要求准确、详细、专业。\n\n"
        f"{concatenated}"
    )
    reply = model.invoke(prompt)
    return str(reply.content)
```

这段函数有四个立刻能点名的缺陷。
第一，它不知道哪些文件是公共 API，哪些文件只是噪音。
第二，它把「盘点符号」和「写说明文字」绑死在同一次模型调用里。
第三，上下文窗口一满，后半个仓库会消失，而函数不会告诉你消失了什么。
第四，失败时你得不到半成品：要么全文，要么异常。

更隐蔽的问题是不可测试。
你没法单独断言「`Calculator.add` 的签名是否被抽对了」，因为签名和散文缠在一起。
你也没法在没有模型密钥的笔记本上演示产品，于是文档工具变成了「有网才能用的玩具」。

LightDocBot 的选择正好相反。
它先扫描、再解析、再规划页面，然后用确定性模板写出带签名的 Markdown 基线。
语言模型如果在线，就在基线之上润色；如果离线或失败，基线仍然留在磁盘上。
这不是保守，这是把智能体做成产品时必须付的入场费。

初学者常问：「既然模型越来越强，为什么还要解析器？」
答案很具体。
API 参考页上的方法名、参数名、默认值和返回类型，错一个就会害人。
说明文字写得平淡，读者顶多觉得无聊；签名写错，读者会把错的东西拷进生产代码。
不对称性决定了设计：能用确定性手段保证的事实，就不要交给一次补全去赌。

---

## 一个最小的「事实先于散文」实验

在安装任何智能体框架之前，你可以先用标准库体会这种拆分。
下面的小例子仍然是为本书新写的，用来说明 LightDocBot 后文会放大的同一原则。

```python
"""book_examples/facts_before_prose.py
用 ast 抽出函数名，再用一段固定模板生成 Markdown。
这里完全没有 LLM。
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Fact:
    name: str
    args: tuple[str, ...]
    docstring: str | None


def extract_functions(source: str) -> list[Fact]:
    tree = ast.parse(source)
    facts: list[Fact] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            args = tuple(arg.arg for arg in node.args.args)
            facts.append(
                Fact(
                    name=node.name,
                    args=args,
                    docstring=ast.get_docstring(node),
                )
            )
    return facts


def render_markdown(facts: list[Fact]) -> str:
    lines = ["# 模块参考", ""]
    for fact in facts:
        signature = f"{fact.name}({', '.join(fact.args)})"
        lines.append(f"## `{signature}`")
        lines.append("")
        if fact.docstring:
            lines.append(fact.docstring.strip())
        else:
            lines.append("（源码未提供文档字符串。）")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sample = Path("samples/python_toy/calculator/ops.py").read_text(
        encoding="utf-8"
    )
    print(render_markdown(extract_functions(sample)))
```

把这段脚本对 `samples/python_toy/calculator/ops.py` 跑一遍，你会看到 `add`、`divide` 和类外面的自由函数被列出来。
类方法要另写访问器，这正好提醒你：解析器是有边界的。
LightDocBot 的 `PythonParser` 会继续处理类、属性、可见性和限定名。
你现在只需要记住一件事：Markdown 里的函数名来自语法树，不是来自模型的「印象」。

如果你把同一份源码丢给聊天模型并说「随便写文档」，它也可能写出看起来更漂亮的段落。
可一旦你把 `divide` 的参数名改成 `numerator` 和 `denominator`，模板渲染会立刻跟着变。
纯聊天方案却可能继续写「第一个数」和「第二个数」，或者更糟，编出一个旧名字。

这就是全书反复练习的肌肉记忆。
**先抽出不可商量的事实，再允许模型在事实周围说话。**

---

## 谁适合读这本书

本书默认你已经能比较自如地写 Python。
你见过函数、类、模块、虚拟环境和 `pip install`。
你大概知道命令行是什么，也大概知道 HTTP 是客户端对服务器说话的一种方式。
你不必事先做过 LangGraph，不必部署过 llama.cpp，也不必读过整本整洁架构。
这些东西会在 LightDocBot 做过的真实决策里出现，包括失败和降级。

三类读者会特别有收获。

第一类是想做内部文档机器人的工程师。
你可能已经厌倦了「把 README 丢进聊天窗口」。
你需要一套在第一个稍大的仓库上不会塌掉的骨架：扫描规则、解析策略、页面计划、校验和发布。
本书把这套骨架摊开，并告诉你每一层为什么那样切。

第二类是智能体学习者。
你已经玩过 notebook 里的工具调用，却找不到一个「比玩具大、比企业单体小」的完整例子。
LightDocBot 的体量刚好适合通读。
你可以指着一个文件说出它的角色，也可以在测试里替换一个端口而不必启动网站。

第三类是需要向同事讲解设计的维护者。
你可能要加一种语言的解析器，或把模型后端从 llama.cpp 换成别的 OpenAI 兼容服务。
书会把扩展点写成目录，而不是写成口号。

如果你完全没写过 Python，建议先用一两周熟悉函数、模块和虚拟环境，再回来。
本书会解释智能体概念，但不会从 `print("hello")` 教起。
反过来，如果你已经是 LangGraph 老手，也不要把前两章跳掉。
后面的教程假设你接受「领域任务对象先于框架」这一前提。
跳过前提，后面每一章都会变成库清单。

还有一类读者也很常见：你只想「尽快让模型把文档写出来」。
请至少读完本章的「第一小时」和第 1 章的产品目标。
否则你很容易把 LightDocBot 当成又一个包装过的聊天窗口，错过它真正想教的那刀切分。

---

## 你需要提前会什么，以及本书会补什么

下面这份清单不是考试大纲，而是阅读体验的诚实预告。

你最好已经会：打开终端、创建虚拟环境、阅读报错的前三行、在编辑器里跳转到定义。
你会用 `Path` 表示文件路径，知道 JSON 大概长什么样，见过 YAML 的缩进。
你能读懂带类型标注的函数签名，例如 `def scan(self, root: Path) -> ProjectScanResult`。

本书会在上下文里教你：端口与适配器、门面、策略、工厂、组合根、LangGraph 的阶段图、Pydantic 模型、Typer 命令、FastAPI 路由。
这些词第一次出现时会用 LightDocBot 的文件说话，而不是用抽象的 UML 说话。

有一件事本书不会假装教完：怎样训练基础模型、怎样量化 GGUF、怎样给 MDWeb 写一套全新主题。
那些是相邻系统的功课。
LightDocBot 把它们留在缝合点上：模型走 HTTP，主题走 MDWeb 配置。
你会学到怎样对接，而不是怎样重新发明。

初学者有时会焦虑「我是不是要先读完 LangChain 官方文档」。
不必。
把仓库当课堂，把官方文档当词典。
遇到具体 API 再去查，比先吞一整本参考手册更符合这本书的读法。

---

## 练习 0：确认你的 Python 直觉

在继续之前，请打开编辑器，不要先看仓库，自己写一个很小的数据类。
题目如下。

你要描述一次「文档任务请求」。
它至少包含：源码根目录、是否跳过 LLM、是否跳过 HTML、可选的项目名。
然后写一个函数，接受这个请求，返回一句人能读懂的摘要。
不要连接网络，不要调用模型。

下面是一种合理的写法，供你对照，而不是供你抄完就走。

```python
"""book_examples/exercise_0_request.py
练习 0 参考：领域对象先于任何框架。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MiniJobRequest:
    source_root: Path
    skip_llm: bool = False
    skip_html: bool = False
    project_name: str | None = None


def summarize(request: MiniJobRequest) -> str:
    name = request.project_name or request.source_root.name
    facts = "只要事实" if request.skip_llm else "事实加散文"
    site = "只写 Markdown" if request.skip_html else "Markdown 加 HTML"
    return f"将为 {name} 生成文档（{facts}；{site}）。"


if __name__ == "__main__":
    req = MiniJobRequest(
        source_root=Path("samples/python_toy"),
        skip_llm=True,
        skip_html=True,
        project_name="python_toy",
    )
    print(summarize(req))
```

对照仓库里的真东西。
`src/lightdocbot/core/models/job.py` 中的 `DocJobRequest` 是这个练习的长大版本。
它用 Pydantic 而不是 `dataclass`，还带上输出目录、LLM 模式和配置路径。
但形状是同一类想法：入口表面（命令行或 HTTP）必须先翻译成领域请求，再交给引擎。

如果你写练习时已经开始 `import fastapi` 或 `import langchain`，请停下来删掉。
前置内容的第一课就是：**框架是外衣，任务对象是身体。**
外衣可以换，身体形状变了，整件衣服都要重裁。

把你的 `MiniJobRequest` 留着。
读到第 2 章组合根、第 3 章 FastAPI Schema 时，再回来看它缺了哪些字段。
缺字段不是失败，而是你正在把课堂练习升级成产品契约。

---

## 本书如何组织

全书分成三部分。
即使你急着写代码，也请按这个顺序建立心智模型。
后文的库教程都假设你已经同意「先契约、再适配器、再编排、最后入口」。

第一部分是产品和架构。
第 1 章讲 LightDocBot 到底在解决什么问题、一次任务实际做哪些步骤、技术栈为什么那样选。
第 2 章把产品故事变成可实现的蓝图：依赖方向、包职责、数据流、端口目录、配置分层和失败降级。
读完第一部分，你应能在白板上画出从命令行到 HTML 的垂直切片，而不必打开编辑器。

第二部分是技术栈课堂。
第 3 章讲 FastAPI 与 Pydantic，重点是领域模型与 HTTP Schema 为什么要分开。
第 4 章讲 LangChain 与 LangGraph，重点是「对话」和「工作流」不是一回事。
第 5 章讲 DeepAgents，以及为什么默认写作者其实是更朴素的 compact 模式。
随后几章分别打开 Typer CLI、llama.cpp 的 OpenAI 兼容接口、MDWeb 与安全配置。
这些章不是厂商手册的缩写。
它们回答：LightDocBot 在这个缝合点上做了什么决定，初学者若从零搭建该先写哪一个文件。

第三部分回到设计本身。
你将看到模式如何映射到真实模块，各语言解析器如何工作，一次文档任务如何从扫描走到 Markdown 和 HTML。
如果说第二部分是「工具怎么接」，第三部分就是「智能体如何按阶段思考」。

附录提供术语和文件索引。
遇到陌生词，先翻附录，再回正文。
不要在第一遍阅读时试图把所有模式名背下来。
模式是给已经做出的决定命名，不是给尚未存在的代码贴标签。

较短的配套教程在仓库根目录的 `TUTORIAL.md`，项目总览页在 `docs/index.html`。
本书是长篇课堂。
它默认你愿意读流畅段落，愿意对着源码慢慢走，而不是只收集标题。

---

## 章节地图：每一章结束时你应能做什么

读地图时请把它当成能力清单，而不是目录装饰。

第 0 章（本章）结束时，你应已安装可编辑环境，跑通一次 `--skip-llm` 生成，并能用自己的话解释「端口」「基线」「门面」。
第 1 章结束时，你应能叙述一次文档任务，并指出 LLM 允许做什么、不允许做什么。
第 2 章结束时，你应能画出依赖圆，并列出至少五条禁止导入。
第 3 章结束时，你应能说明为什么 JSON 里的路径是字符串，而领域请求里的路径是 `Path`。
第 4 章结束时，你应能区分聊天循环和工作流图，并指出 LightDocBot 的图节点名字。
第 5 章结束时，你应能解释 compact 与 deep 的适用边界，以及小本地模型为什么会在工具循环里溢出。
Typer 章结束时，你应能把一条命令行翻译成 `DocJobRequest`。
llama.cpp 章结束时，你应能对着 `GET /v1/models` 的结果填写 `config/local.yaml`。
MDWeb 章结束时，你应能解释为什么绝对家目录路径不该提交进 git。
模式章结束时，你应能把策略、工厂、门面指到具体文件。
解析器章结束时，你应能说出 Python、C#、C++ 三条策略各自的诚实边界。
生成章结束时，你应能不看笔记，把一次任务从扫描讲到 HTML。

你不必一次读完。
更有效的方法是：读完第 0 到第 2 章，跑样品，再按你当前的痛点跳进对应的技术章。
架构心智模型一旦建立，跳读不会把系统读碎；没有心智模型的跳读，会把系统读成零件摊。

---

## 边读边对照仓库

请把 LightDocBot 源码树开在书的旁边。
章节点名某个模块时，打开那个文件，不要只听书上的转述。
先读模块顶部的文档字符串，再读类型签名，再读函数体里的前二十行。
若某段立刻跳进第三方库的深处，先回到端口定义，问这个函数到底在履行哪一句能力。

`src/lightdocbot/` 下的第一张地图如下。

```text
src/lightdocbot/
  core/             领域模型、枚举、端口（圆心）
  application/      编排、流水线、写作者（用例）
  infrastructure/   扫描、解析、LLM、Markdown、MDWeb（适配器）
  composition/      把实现接到编排器（组合根）
  api/              FastAPI 翻译器
  main.py           Typer 翻译器
```

样品在 `samples/` 下，故意做得很小。

```text
samples/python_toy/     Python 计算器
samples/csharp_toy/     C# 计算器
samples/cpp_toy/        C++ 头文件与实现
```

请先用这些样品建立直觉，再把工具对准你自己的仓库。
大仓库会引入排除规则、生成代码、多包布局和编码问题。
那些是后文的功课。
第一周请对玩具诚实。

测试在 `tests/` 下。
当你改了自己的理解，跑一次 `pytest` 往往比再读一段文字更能揭穿误读。
配置在 `config/default.yaml`，机器本地覆盖在 `config/local.yaml`。
密钥在 `.env`。
这三层不要混着改。

---

## 第一小时：把课堂跑起来

下面的步骤假定你已经克隆了仓库，并且本机有 Python 3.11 或更高版本。
命令在仓库根目录执行。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

`pip install -e ".[dev]"` 以可编辑模式安装包，并带上 pytest 与 ruff。
可编辑的意思是：你改 `src/lightdocbot/` 里的代码，不必反复重装，命令行入口 `lightdocbot` 也会跟着变。
这正适合当课堂。

接下来不要急着启动模型服务。
先让确定性路径变绿。

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm
```

成功时，终端会用表格打印 `job_id`、状态、语言、模块数、类型数和页面数。
打开 `docs_out/markdown/index.md`，你应看到站点标题和指向语言索引的链接。
再打开类型页，例如计算器类对应的 Markdown，确认方法签名来自源码，而不是来自某次「生动的改写」。

若命令找不到，检查虚拟环境是否激活，以及 `pyproject.toml` 里的脚本入口是否为 `lightdocbot = "lightdocbot.main:app"`。
若源码根报错，确认你确实站在仓库根目录，并且 `samples/python_toy` 存在。
若生成了空目录，先看排除规则有没有把样品目录误伤；样品很小，通常不会。

第一小时的合格线只有三条。
环境能装上。
`--skip-llm` 能跑完。
你能指着一篇生成的 Markdown 说出：这段签名即使模型永不启动也该存在。

HTML 和 LLM 都是加分项，不是入场券。
很多人第一天就把时间花在下载 GGUF 和调试端口，结果没见过基线长什么样。
基线没见过，后文所有「降级」「校验」「修复」都会变成抽象词。

---

## 第一小时加餐：对照入口代码

跑通命令之后，打开 `src/lightdocbot/main.py` 里的 `generate_cmd`。
你会看到命令行参数先被收进 `DocJobRequest`，再交给 `container.orchestrator.run(request)`。
这是全书最重要的入口形状之一。
下面摘一段真实代码，注释是为课堂加的。

```python
# 来自 src/lightdocbot/main.py（节选，课堂注释）
container = build_container(config)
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

请注意这里没有出现 Python 解析器，没有出现 llama.cpp，没有出现 MDWeb 命令行。
CLI 作为翻译器，只负责把人类意图变成领域请求。
具体工人由组合根在 `build_container` 里接线。

再打开 `src/lightdocbot/composition/container.py`。
`AppContainer` 只保存两样东西：`settings` 和 `orchestrator`。
扫描器、解析器注册表、发射器、校验器、站点生成器和 LLM 工厂都被塞进编排器，然后从视野里消失。
这就是门面：调用者说一个动词 `run`，不必认识整个车间。

初学者常见误区是「既然 CLI 已经拿到了 `source`，为什么不直接在 `generate_cmd` 里写扫描」。
那样做第一天更快，第六天你会在 FastAPI 里把同一段逻辑再写一遍，第八天两段逻辑开始分叉。
本书反复劝你忍受这一点点「多余」的翻译层。
翻译层是以后所有入口表面的交汇点。

---

## 配置文件的阅读约定

打开 `config/default.yaml`。
这是可提交、可移植的默认行为。
它描述「系统默认怎么做事」，不描述「你这台机器上的绝对路径」或「你的云端密钥」。

打开 `config/local.yaml.example`。
把它复制为 `config/local.yaml`。
后者已被 gitignore，专门放本机的模型 id、llama.cpp 端口、MDWeb 的相对路径。
不要把 `local.yaml` 提交进版本库，也不要把里面的值反向复制进 `default.yaml`「图个方便」。

密钥放进 `.env`。
`.env.example` 告诉你有哪些变量名，例如云端的 `OPENAI_API_KEY`。
真正的值只留在本机。

合并顺序是架构的一部分，不是加载器的实现细节。
后文第 2 章会展开。
此刻只需记住口诀：**可提交的默认在前，本机覆盖在后，环境变量管密钥。**
若你把密钥写进 `default.yaml` 并推送到共享仓库，课堂还没开始，隐私课已经不及格。

下面是一份「只用于课堂演示」的本地覆盖示意，路径请按你的机器改。
不要照抄绝对家目录进 git。

```yaml
# config/local.yaml（本机文件，勿提交）
llm:
  mode: local
  local:
    base_url: http://127.0.0.1:8080/v1
    model: your-model-id-from-v1-models
    disable_thinking: true
agent:
  writer_mode: compact
mdweb:
  cli_path: ../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb
```

若你暂时没有模型服务，也不要为此停住阅读。
`--skip-llm` 足够支撑前两章的全部练习。
有模型之后，再打开增强路径。
这个顺序对应系统自己的安全哲学：事实在前，叙述在后。

---

## 约定：本书里几个反复出现的词

**端口（port）** 指 `src/lightdocbot/core/ports/` 下的抽象接口。
它回答「系统需要哪种能力」，不回答「这能力用哪个库实现」。
例如 `IProjectScanner` 只要求 `scan(root) -> ProjectScanResult`。

**适配器（adapter）** 指 `infrastructure` 下的具体实现。
`ProjectScanner` 用 `pathlib` 走路程，就是扫描端口的适配器。
适配器可以难看，可以跟厂商 API 缠在一起；端口必须保持冷静。

**门面（facade）** 主要指 `DocumentationOrchestrator`。
CLI 与 HTTP 都通过它启动任务。
写作侧还有一个较小的门面 `DocumentationWriterAgent`，对流水线隐藏 compact 与 deep 的分歧。

**确定性基线** 是不调用 LLM 也能产出的、签名准确的 Markdown。
它由 `IMarkdownEmitter.emit_deterministic` 写出。
基线不是「将就」，而是产品在离线时的正餐。

**compact 写作者** 用短提示词逐页改进 Markdown，不走工具循环。
它是本地小模型上的默认策略。

**deep 写作者** 在模型上下文足够大时，使用带工具的 harness 去读符号、写页面。
它更有野心，也更贵，更容易在 4k 窗口上失败。

**组合根** 指 `build_container`。
这是唯一被鼓励同时认识许多具体类的地方。
别处若开始同时 import 解析器和 FastAPI 类型，多半是组合根的职责漏出去了。

**缝合点（seam）** 指你预计会替换的边界。
模型宿主、HTML 渲染器、语言解析器都是缝合点。
`ApiModel` 这个想法通常不是缝合点，它是圆心。

当正文说「从零构建」时，并不要求你在一个下午手打每一个文件。
它的意思是：你应理解这类系统被发明出来的顺序。
先契约与模型，再适配器，再编排，再入口表面。
叙事型 AI 只出现在真正需要散文的地方。

---

## 端口长什么样：先看定义，再看实现

初学者听到「不要依赖实现，要依赖接口」，往往点头，却不知道第一行代码怎么写。
请打开 `src/lightdocbot/core/ports/scanner.py`，它短得可以整段放进课堂。

```python
# 来自 src/lightdocbot/core/ports/scanner.py
from abc import ABC, abstractmethod
from pathlib import Path

from lightdocbot.core.models.scan import ProjectScanResult


class IProjectScanner(ABC):
    """Walks a source root and returns an inventory of parseable files."""

    @abstractmethod
    def scan(self, root: Path) -> ProjectScanResult:
        """Scan *root* and return discovered source files."""
```

这个类不知道 `rglob`，不知道要排除 `.venv`，不知道扩展名表。
它只规定：给我一个根目录，还我一份清单。
实现可以换，测试可以塞一个假扫描器，应用层仍然调用 `scan`。

下面是一个为本书新写的假扫描器。
它不上盘，只返回你在测试里预先准备的文件。
这正是端口存在的日常理由。

```python
"""book_examples/fake_scanner.py
用于测试的扫描适配器：不访问真实磁盘。"""

from pathlib import Path

from lightdocbot.core.enums import Language
from lightdocbot.core.models.scan import ProjectScanResult, SourceFile
from lightdocbot.core.ports.scanner import IProjectScanner


class FakeScanner(IProjectScanner):
    def __init__(self, files: list[SourceFile]) -> None:
        self._files = files

    def scan(self, root: Path) -> ProjectScanResult:
        return ProjectScanResult(
            root=root,
            files=list(self._files),
            languages=sorted({f.language for f in self._files}, key=lambda l: l.value),
            skipped_dirs=[],
        )


def sample_python_only(root: Path) -> FakeScanner:
    return FakeScanner(
        [
            SourceFile(
                path=root / "ops.py",
                relative_path="ops.py",
                language=Language.PYTHON,
                size_bytes=128,
            )
        ]
    )
```

读到第 2 章和第 10 章时，你会看到真扫描器和真解析器。
此刻请只建立感觉：能用十行假对象替换的能力，才叫缝合点。
若某段逻辑离开 `httpx` 就说不清自己在干什么，它还不是端口，它是厂商调用。

---

## 初学者最常见的五种误读

第一种误读：把智能体理解成「一个能调用工具的聊天模型」。
工具循环是一种实现手法，不是产品的定义。
LightDocBot 的产品定义是「把源码树变成可发布的 API 参考」。
工具循环只出现在可选的 deep 写作者里。
没有工具循环，`--skip-llm` 仍然是完整产品路径。

第二种误读：把 LangGraph 理解成必须存在的中心。
图很有用，因为它给阶段起名字。
但图不是圆心。
圆心是 `ApiModel`、`PagePlan`、`DocJobRequest` 这些领域对象。
你可以换一套编排手段，只要对象还在。

第三种误读：把「本地优先」理解成「永远不能用云」。
本地优先说的是默认值和隐私姿态。
云端模式仍然存在，只是必须显式选择。
默认连向本机 `http://127.0.0.1:8080/v1`，是为了让私有代码先留在私有机器上。

第四种误读：把确定性基线理解成「没钱买模型时的可怜替代」。
恰恰相反。
基线是校验器和发布器能够依赖的地板。
模型是地板上的装修。
装修可以失败，地板必须还在。

第五种误读：把整洁架构理解成「文件夹越多越专业」。
文件夹是依赖规则的可见结果，不是装饰。
若你建了 `core` 却从里面 `import httpx`，你只是在用高级词包装混乱。
规则只有一句：import 箭头只准朝圆心走；圆心不认识外缘的运输细节。

遇到这五种误读时，回到样品再跑一次 `--skip-llm`。
身体记忆往往比辩论更有效。
你亲眼看见没有模型也能生成签名页，第五种误读会轻很多。

---

## 三个类比：厨房、图书馆、工地

类比不能代替代码，但能在第一周把角色记住。

把 LightDocBot 想成一间厨房。
扫描器是采购，把能用的食材从市场（源码树）挑回来，烂叶子（`.git`、`node_modules`）丢掉。
解析器是预处理，把食材切成统一形状，装进标了名字的盒子（`ApiModel`）。
规划器是菜单，决定今晚上哪些菜（哪些 Markdown 页）。
确定性发射器是基本功出餐：刀工稳定，味道也许不惊艳，但不会把盐写成糖。
写作者是可以加班的厨师，允许在盘子上写一句漂亮的说明；若厨师没来，餐厅仍然营业。
MDWeb 是前厅摆盘，把后厨已经确认可出的菜端给食客。
CLI 和 HTTP 只是两扇门，厨房只有一间。

再把它想成图书馆。
解析器负责编目，写作者负责导读，MDWeb 负责把导读印成可以外借的小册子。
编目错了，导读写得再美也是在误导读者。
所以编目员不听小说家指挥。

最后把它想成工地。
端口是图纸上的接口尺寸，适配器是可以替换的供应商，组合根是总包交底会。
工地上最贵的返工，往往来自「先把活干了，图纸以后补」。
智能体项目同样如此。
先让模型跑起来再补契约，契约就会变成对模型脾气的事后追认。

三个类比指向同一条纪律。
**先决定谁拥有真相，再决定谁负责表达。**

---

## 学习节奏建议

本书可以按两周节奏读，也可以按六个晚上读。
下面是一种对初学者友好的安排，不是强制课表。

第 1 天：本章 + 安装 + `--skip-llm` 生成 Python 样品。
把生成的 Markdown 读完，不要只看终端表格。

第 2 天：第 1 章。
用自己的话写半页「这次任务做了什么」。
写不出来的地方，就是你还在用框架词代替产品词。

第 3 天：第 2 章。
在纸上画依赖圆和禁止导入。
打开 `composition/container.py` 核对你的圆。

第 4 到第 6 天：按兴趣选技术章。
若你卡在 HTTP，读 FastAPI 章；若你卡在「图是什么」，读 LangGraph 章。

第 7 天：把三个样品都跑一遍确定性生成。
比较 Python、C#、C++ 页面的相同结构与不同边界。

第二周再碰 LLM。
先 compact，再考虑 deep。
若本地模型只有很小的上下文，请把 deep 当作阅读材料，而不是默认开关。

笔记建议用「问题—证据—结论」三行。
问题：CLI 为什么不直接调解析器？
证据：`main.py` 只构造 `DocJobRequest`。
结论：入口必须可替换，领域任务必须稳定。
这种笔记在六个月后仍然有用。
摘抄框架口号的笔记，六天后就会过期。

---

## 如何读一段源码：一个慢动作示范

打开 `src/lightdocbot/core/models/job.py`。
先读文件头文档字符串：它声明这是任务请求与结果模型。
再读 `DocJobRequest` 的字段名单，不要立刻关心 Pydantic 的实现细节。
问自己：如果我是命令行，我会往哪些字段填值？
再读 `DocJobResult`，问：如果我是终端表格或 JSON 响应，我会展示哪些字段？

注意结果里有 `errors: list[str]`。
这不是装饰。
它预先承认：任务可以带着错误列表结束，而不必靠抛异常来表达一切。
第 2 章谈失败模式时会回到这里。
你在第一小时读到这个字段，是为了让后文的降级不显得突然。

再打开 `src/lightdocbot/core/enums.py` 里的 `WriterMode`。
注释写得很直白：compact 适合本地小模型，deep 需要更大窗口。
配置不是中立的数据，配置是产品决策的化石。
读配置模型和读枚举，往往比读 README 更能看清作者怕什么。

这种慢读法请保持到全书结束。
智能体仓库里最值钱的通常不是「调用了哪个明星库」，而是「哪一句注释承认了失败」。

---

## 练习：给自己的智能体画第一张文件夹地图

假设你要做的不是文档机器人，而是「测试报告智能体」：读取 pytest 输出，生成 Markdown 摘要，可选地发给内部站点。
请先不要选框架。
在纸上或空目录里画出与 LightDocBot 同构的文件夹。

一种合理的草图如下。

```text
src/reportbot/
  core/
    models/          测试报告、失败用例、请求与结果
    ports/           IResultParser, ILlmProvider, IPublisher
    enums.py
  application/
    orchestrator.py
    pipeline/
  infrastructure/
    pytest_parser.py
    markdown_emitter.py
    http_publisher.py
  composition/
    container.py
  api/
  main.py
```

然后写三个端口的方法签名，仍然不要写实现。

```python
"""book_examples/reportbot_ports.py
练习：先写能力词汇表。"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class IResultParser(ABC):
    @abstractmethod
    def parse(self, pytest_output: Path) -> dict[str, Any]:
        """把原始测试输出变成结构化报告。"""


class IPublisher(ABC):
    @abstractmethod
    def publish(self, markdown_dir: Path) -> None:
        """把已经校验过的 Markdown 发布到某处。"""
```

练习的验收标准不是「像不像 LightDocBot」，而是你能否讲清：解析测试输出为什么不该由聊天模型独自完成。
pytest 的失败行、文件名和断言差是事实。
「可能是边界条件没测到」才是可以交给模型的叙述。
若你在练习里让模型直接读终端乱码并同时发布网页，你又把沟挖回来了。

把这张地图夹在书里。
读完第 2 章后改一版，读完模式章后再改一版。
三版之间的差异，就是你真正学到的架构，而不是你记住的名词。

---

## 练习：写一条不可谈判的产品约束

请用一句话写出你自己的智能体「绝对不许模型做的事」。
LightDocBot 的那一句是：不许模型成为 API 签名的唯一权威。

测试报告智能体可能是：不许模型修改失败用例的文件名和行号。
代码评审智能体可能是：不许模型在没有 diff 的情况下声称某函数被删除。
客服智能体可能是：不许模型编造订单状态。

然后把这句话写成伪代码里的断言位置。
位置很重要。
若断言写在提示词里，那只是请求；若断言写在解析器或校验器里，那才是约束。

```python
"""book_examples/constraint_check.py
约束要落在代码里，而不是只写在提示词里。"""

from dataclasses import dataclass


@dataclass
class Signature:
    name: str
    params: tuple[str, ...]


def assert_writer_did_not_invent(
    original: Signature,
    written_markdown: str,
) -> None:
    needle = original.name + "("
    if needle not in written_markdown:
        raise AssertionError(
            f"写作者丢掉了事实签名：{original.name}{original.params}"
        )
    for param in original.params:
        if param not in written_markdown:
            raise AssertionError(f"写作者丢掉了参数名：{param}")
```

这段检查并不完美，真实的 LightDocBot 用页面计划和 Markdown 校验器做更细的事。
但它示范了正确的归属：约束是程序，不是礼貌。

---

## 关于原创、边界与诚实

这里的说明都为 LightDocBot 而写。
代码摘录来自本仓库，或为讲清一点而在书中新写的小例子。
新写的例子会尽量标明 `book_examples/` 这样的想象路径，以免你以为仓库里真有那个文件。
仓库里的路径会写成 `src/lightdocbot/...`。

C# 与 C++ 解析器是实用取向，不是完整编译器。
它们理解常见公开声明和文档注释，却会在宏、生成代码、少见语法上认输。
书会直接说边界，而不是装作无所不能。
认输并返回空列表，往往比「猜一个符号」更尊重读者。

本地优先被当作一等需求。
它也包括一个尴尬事实：某些思考型模型在关闭推理通道之前，会把正文留在 `reasoning_content` 里，而把 `content` 留空。
LightDocBot 用 `disable_thinking` 这类配置面对这件事。
教程若隐瞒这类坑，你会以为是自己提示词写得不够文雅。

本书不从互联网粘贴名人语录，也不把英文版逐句译成中文。
两套语言是平行课堂，各自用该语言里自然的讲法。
若你对照英文版，发现比喻和练习次序不同，那是刻意的。

---

## 许可

LightDocBot 使用 MIT 许可。
学习代码、改造架构、把端口思路带到你自己的仓库，都欢迎。
若你大量转载本书正文，请保持合理署名，不要把课堂段落改头换面当成自己的讲义去售卖。

样品代码同样是课堂用具。
你可以扩展 `samples/python_toy` 来做解析器实验，但请保持样品小。
样品一旦长成真实项目，它就不再适合当第一小时的教具。

---

## 读完前置内容后立刻做的五件事

第一，确认虚拟环境已激活，`lightdocbot version` 能打印版本号。
第二，对 `samples/python_toy` 跑一次 `--skip-llm --skip-html`。
第三，打开生成的类型页，把源码 `ops.py` 和 Markdown 并排，用手指点过每一个方法名。
第四，打开 `core/ports/` 目录，把七个端口的名字抄在纸上，并各写半句人话。
第五，用练习 0 的 `MiniJobRequest` 写出你对「一次任务」的第一版定义。

做完这五件，你已经比「先接一个聊天 API 再说」的路线更接近可维护的智能体。
第 1 章会把产品目标展开。
那一章仍然很少谈框架，却会让你看清：后来所有框架选择，都是被产品目标逼出来的，不是被潮流推出来的。

如果你此刻只记住三句话，就记住这三句。

**不要从框架的 import 开始，要从任务的形状开始。**
**不要让模型同时负责盘点和叙述。**
**不要在基线还不存在的时候追求更 agentic。**

---

## 再补一个十分钟练习：给样品写「阅读清单」

打开 `samples/python_toy/calculator/ops.py`。
不要运行任何生成命令，先用眼睛当解析器。
在纸上列出你认为文档页必须出现的符号。

一份合格清单大致如下。

```text
模块：calculator.ops
自由函数：add(left, right)
自由函数：divide(numerator, denominator)
类型：Calculator
属性：value
方法：__init__(initial=0.0)
方法：add(amount)
方法：reset()
```

然后才运行确定性生成，对照类型页和模块页。
若生成结果少了某项，问这是解析器边界还是你的预期过宽。
若生成结果多了某项，问那是不是你不该当成公共 API 的实现细节。

这个十分钟练习会训练全书最重要的阅读姿势：
先有自己的事实清单，再看系统，最后才允许模型说话。
没有清单，你分不清「系统漏了」和「我看走眼了」。

把清单拍照或存进笔记。
读到解析器章时再拿出来，看 Python 策略如何用 `ast` 得到同一份答案。
那时你已经不是在学语法树 API，而是在核对一笔你自己开过的账单。

---

## 常见提问（读前可以先看）

问：我能不能跳过样品，直接扫描公司仓库？
答：可以，但不建议作为第一小时。
公司仓库会把排除规则、编码、生成代码和权限问题一起倒在你身上。
样品先证明管道是通的，再换大树，调试成本会低一个数量级。

问：我没有 GPU，能不能读这本书？
答：能。
前两章和大部分练习只需要 `--skip-llm`。
本地 CPU 上的小模型足够体验 compact 写作者；没有模型也不妨碍你学架构。

问：我需不需要先会 C# 和 C++？
答：不需要先会写。
你需要能认出「这是一个类」「这是一个方法签名」。
解析器章会解释策略如何对待这两种语言，并诚实说出它们不是完整编译器。

问：书里的 `book_examples/` 路径在仓库里找不到，是不是缺文件？
答：不是。
那是课堂里新写的小例子，用来隔离概念。
真正属于仓库的路径都以 `src/`、`samples/`、`config/`、`tests/` 开头。

问：读完这本书我能上线一个文档平台吗？
答：你能得到一套可维护的本地优先骨架，以及把 Markdown 交给 MDWeb 的发布路径。
账号体系、多租户、后台队列、权限审计不在当前版本的范围内。
`JobStatus` 里已经预留了异步任务的词，但预留不是实现。
把范围认清，也是设计课。

---

## 阅读日志模板（可复印到笔记）

每读完一章，用下面六行做一次回收。
不要写成读后感，写成以后能检索的卡片。

```text
日期：
章节：
我能用自己的话复述的产品动词：
我仍会用框架名代替的那个概念：
对照过的仓库文件：
下一步要跑的一条命令或一个练习：
```

例如读完本章，卡片可以是这样。

```text
日期：今天
章节：前置内容
产品动词：扫描、解析、规划、写作、校验、发布
仍会用框架名代替的概念：暂时没有，提醒自己别把 LangGraph 说成心脏
对照文件：main.py、container.py、core/ports/scanner.py
下一步：lightdocbot generate samples/python_toy --skip-html --skip-llm
```

六个月后你不会记得今天的心情，但会记得当时对照过哪一个文件。
卡片就是给未来的自己留的路标。
路标比高亮更有用。

---

## 若安装失败，先不要怀疑架构

环境问题会冒充理解问题。
`pip install -e ".[dev]"` 失败时，先看 Python 版本是否低于 3.11。
命令找不到时，先看虚拟环境提示符是否出现在终端左侧。
生成命令报源码根不存在时，先用 `ls samples/python_toy` 确认你站在仓库根。

只有环境稳定了，架构课才开始。
把安装挫折解释成「这套分层太复杂所以我跑不起来」，通常不公平。
分层还没有机会出场，出场的只是 Python 包装。

确认环境的最小序列如下。

```bash
python3 --version
which python3
source .venv/bin/activate
which lightdocbot
lightdocbot version
ls samples/python_toy/calculator/ops.py
```

每一行都成功，再进入第 1 章。
有一行失败，就停在这一行，不要带着坏环境去读依赖圆。
坏环境会让所有比喻都像空话。

课堂开门了。
请把源码树留在旁边，我们从问题本身讲起。
