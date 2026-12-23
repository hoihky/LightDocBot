---
title: Typer CLI 作为智能体入口
order: 6
---

# 第 5b 章 — Typer CLI 作为智能体入口

只存在于 Python import 里的文档智能体，对同事来说还不存在。
别人没法把它写进 Makefile，也没法在持续集成里跑。
操作者需要一条能输入、能复制、能在三十秒内教会别人的命令。
LightDocBot 把这条命令放在 `src/lightdocbot/main.py`。
它用 Typer 把普通函数变成子命令。
但这不是一堂 Typer 语法课。
真正要学的是：命令行必须保持薄。
它只负责把操作者意图翻译成 `DocJobRequest`。
它永远不该变成第二套文档引擎。

若你从零搭建同类系统，请把本章当作“终于把第 2 章的门面暴露给人类”的时刻。
在单元测试里 `DocumentationOrchestrator.run` 还不能工作之前，
CLI 糖衣只会掩盖未完成的架构。
先让编排器无聊地成功，再给它一条命令。

本章会带着你把 `main.py` 从头读到尾。
我们会对照 `DocJobRequest`、`build_container`、Rich 表格、退出码，
以及 `pyproject.toml` 里那一行入口点。
所有例子都来自本仓库，而不是网上随便搜来的 Typer 教程。

## 5b.1 为什么文档智能体会需要命令行

智能体项目很容易停在笔记本里。
你在一个单元格里构造请求，在下一个单元格里打印结果，演示看起来很漂亮。
可一旦离开那台机器，同事就不知道该运行什么。
命令行把“我会用这个项目”变成一句可传播的话。

对 LightDocBot 来说，那句话是：

```bash
lightdocbot generate samples/python_toy --skip-html --skip-llm
```

这句话里没有提示词，没有模型名称，也没有解析器细节。
它只声明三件事：扫描哪棵源码树、这次要不要 HTML、这次要不要语言模型。
其余一切来自配置与编排器。
这正是入口该有的形状。

命令行还有第二层意义。
它迫使你把任务收成一个对象。
Typer 参数最终会填进 `DocJobRequest`。
FastAPI 的 JSON 体也会填进同一个 `DocJobRequest`。
若 CLI 直接去调 Python 解析器，而 HTTP 去调另一条路径，
六个月后你就会拥有两套对排除目录意见不一致的文档引擎。
薄适配器不是仪式，是防止分叉的工程纪律。

第三层意义是可测试。
CLI 本身几乎没有业务逻辑，所以单元测试可以绕过终端，直接打编排器。
`tests/test_orchestrator.py` 正是这样做的：
构造容器，构造请求，断言 `index.md` 出现。
命令行章要教的，也包括“什么不必测 CLI 本身”。

## 5b.2 打开 main.py：先看它没有什么

请打开 `src/lightdocbot/main.py`。
这个文件大约一百三十行。
请先不要急着记每一个 Typer 装饰器。
先看它没有导入什么。

这个文件没有导入 `PythonParser`。
没有导入 `MarkdownSiteBuilder`。
没有导入 `DOC_WRITER_SYSTEM_PROMPT`。
没有导入 LangGraph 的 `StateGraph`。
没有导入 llama.cpp 客户端。
这些缺席正是架构在工作。

它导入的是入口真正需要的东西：
`typer` 与 `uvicorn` 负责交付表面，
`rich` 负责给人看的表格，
`build_container` 负责接线，
`DocJobRequest` 负责领域形状，
`JobStatus` 与 `LlmMode` 负责枚举，
`create_app` 只在 `serve` 命令里用到。

当你以后给流水线增加指标节点或新的校验规则时，
`main.py` 通常一行都不用改。
当你增加一个操作者真正需要的开关时，
你只加一处字段映射，并保持编排器契约稳定。
这就是薄入口的回报。

要避免的失败模式很熟悉。
有人会说：“完整任务太重了，我先在 Typer 命令里直接调用 Python 解析器，明天再接编排器。”
明天很少到来。
六个月后，CLI 路径会跳过排除目录，HTTP 路径会尊重排除目录，
演示在玩具样本上仍绿，真实仓库上却各说各话。
即使薄显得仪式化，也要保持适配器薄。

## 5b.3 Typer 对初学者意味着什么

Typer 在 LightDocBot 里扮演外壳翻译员：你写带类型注解的普通函数，它读注解、生成帮助、把 argv 字符串转成 `Path`、布尔值和枚举，再调用你的函数。
它不替你生成文档，也不替你调用模型。

LightDocBot 创建应用对象的方式很普通：

```python
app = typer.Typer(
    name="lightdocbot",
    help="Generate API reference docs (Markdown + HTML via MDWeb) from source trees.",
    add_completion=False,
)
```

`name` 出现在帮助标题里。
`help` 是操作者第一次运行 `lightdocbot --help` 时看到的一句话。
`add_completion=False` 关闭 shell 补全安装命令，
因为教程项目不需要把补全脚本当成产品表面。
这些选择都可以改，但改它们不会改变架构。

模块底部还有：

```python
if __name__ == "__main__":
    app()
```

这让你可以用 `python -m lightdocbot.main` 直接跑。
安装包之后，更常见的入口来自 `pyproject.toml`：

```toml
[project.scripts]
lightdocbot = "lightdocbot.main:app"
```

`pip install -e .` 之后，shell 里的 `lightdocbot` 就会指向这个 Typer 应用。
初学者容易混淆三件事：模块路径、控制台脚本名、以及仓库根目录。
请记住：命令名是 `lightdocbot`，源文件是 `src/lightdocbot/main.py`，
工作目录通常是仓库根，因为样本路径写成 `samples/python_toy`。

Typer 的价值在于类型。
`Path` 参数可以要求“必须存在且必须是目录”。
`Optional[LlmMode]` 会拒绝胡乱拼写的 `--llm-mode loccal`。
`bool` 选项变成开关。
这些校验发生在函数体运行之前。
它们替你挡住一类无聊错误，让函数体可以假设输入已经像样。

## 5b.4 全局回调与日志，而不是满地 print

`main.py` 在命令之上挂了一个回调：

```python
@app.callback()
def main_callback(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
) -> None:
    _configure_logging(verbose)
```

这意味着无论你运行 `generate`、`serve` 还是 `version`，
`--verbose` 都可以先把日志级别升到 DEBUG。
实现本身也很短：

```python
def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
```

默认是 INFO。
打开 `-v` 之后，你会看到扫描了多少文件、模型以什么 base URL 创建、
校验出了哪些问题、compact 写作者跳过了哪一页。
实践中这一个开关通常就够用。
你不必把 `print` 洒进应用代码。

这是入口层该做的另一件薄工作：配置观测，而不是自己发明日志框架。
流水线节点已经用 `logging.getLogger(__name__)` 打点。
CLI 只决定级别。
当你在 CI 里重现一次失败时，先加 `-v`，再考虑加断点。

注意回调没有去读 YAML，也没有去创建容器。
日志配置必须在任何子命令之前发生，但容器创建是昂贵的，
而且 `version` 根本不需要容器。
把“全局观测”和“全局接线”分开，是这个短文件里一个安静的好决定。

## 5b.5 version：当两个虚拟环境对你说谎时

```python
@app.command("version")
def version_cmd() -> None:
    """Print the package version."""
    console.print(__version__)
```

`lightdocbot.__version__` 目前是 `"0.1.0"`，定义在 `src/lightdocbot/__init__.py`。
这条命令看起来琐碎，却能在混乱的环境里救命。
你以为自己在可编辑安装里跑新代码，终端却可能指向另一套 site-packages。
先跑 `lightdocbot version`，再争论行为。

它也提醒你：版本号是产品契约的一部分。
FastAPI 应用的 `version=__version__` 与 CLI 打印的是同一个常量。
`GET /health` 同样返回这个版本。
入口表面应当对“我是谁”意见一致。

从零搭建时，请尽早加一条 version 命令。
它比 README 里的安装说明更诚实，因为它读的是正在运行的包。

## 5b.6 generate：操作者动词

`generate` 是这条 CLI 真正的产品动词。
函数签名很长，但每一项都对应 `DocJobRequest` 里的一个字段。
请把 `src/lightdocbot/main.py` 里的 `generate_cmd` 与
`src/lightdocbot/core/models/job.py` 里的 `DocJobRequest` 并排打开。

位置参数只有一个：

```python
source: Path = typer.Argument(..., exists=True, file_okay=False, help="Source project root")
```

`...` 表示必填。
`exists=True` 表示路径必须已经存在。
`file_okay=False` 表示它必须是目录，而不是某个 `.py` 文件。
这很重要。
LightDocBot 扫描的是源码树，不是单文件。
若你把 `ops.py` 传进去，Typer 会在进入函数体之前拒绝你。
教学样本的正确用法是把根指向 `samples/python_toy`。

函数一开始就做四件连续的事。
第一，用可选的 `--config` 构建容器。
第二，把类型化参数填进 `DocJobRequest`。
第三，打印一行即将生效的 LLM 模式，以免静默默认值吓人。
第四，调用 `container.orchestrator.run(request)`。
这四步是整章的骨架。
后面的 Rich 表格只是把结果投影给人类。

请注意：函数体里没有 `if language == "python"`。
没有提示词字符串。
没有对 `PagePlanner` 的直接调用。
扫描、解析、规划、写入、校验、渲染，全部藏在 `run` 后面。
CLI 章之所以能写得长，不是因为 CLI 复杂，
而是因为“保持简单”需要把每条边界讲清楚。

## 5b.7 逐个看选项：哪些属于一次调用

`--markdown-dir` / `-m` 指定 Markdown 输出目录。
若省略，编排器稍后会使用 `settings.output.markdown_dir`，
默认是仓库下的 `docs_out/markdown`。
CI 里你通常会显式传入临时目录，以免污染工作树。
`tests/test_orchestrator.py` 正是把 `tmp_path / "markdown"` 传进请求。

`--html-dir` / `-o` 指定 HTML 输出目录。
若同时设置了 `--skip-html`，这个路径不会被用到。
把“产物位置”和“是否生成该产物”分成两个旋钮，是有意的。
你可以为将来某次运行提前定好 HTML 目录，同时在本次迭代里先跳过渲染。

`--name` 映射到 `project_name`。
它会出现在 `ApiModel.project_name` 和结果表的 `project` 行。
若不传，构建器常用源码根的目录名。
对 `samples/python_toy` 来说，不传就会得到 `python_toy` 之类的名字。
传 `--name calculator-demo` 则让站点标题更像给人类看的产品名。

`--title` 映射到 `site_title`。
页面规划器会用它作为根索引标题，MDWeb 也会用它作为站点标题。
若省略，设置里的 `mdweb.site_title` 默认是 `"API Reference"`。
`--name` 管项目身份，`--title` 管站点牌子。
两者可以不同。
一个内部仓库可以叫 `billing-core`，站点标题却叫 `Billing API`。

`--llm-mode` 的类型是 `Optional[LlmMode]`。
Typer 会接受 `local` 或 `cloud`。
它覆盖的是这一次调用，而不是改写 YAML。
若你不传，编排器会用 `container.settings.llm.mode`。
`generate_cmd` 在调用 `run` 之前会打印：

```text
LLM mode: local
```

或者你覆盖后的值。
这行预告很重要。
操作者最怕的不是失败，而是“我以为连的是本地模型，其实请求打到了云端”。

`--skip-html` 默认 False。
打开它，流水线仍会写 Markdown，但 `render_html` 节点会直接返回空的 HTML 目录。
当你还没编译 MDWeb，或只想看签名是否被解析对时，用这个开关。
`tests/test_orchestrator.py` 与 `tests/test_api.py` 都把它设为 True，
因为单元测试不应依赖一台机器上的外部二进制。

`--skip-llm` 默认 False。
打开它，写作者只发射确定性 Markdown，不创建聊天模型，不发送提示词。
这是本书反复强调的安全路径。
没有模型服务的笔记本上，它必须能成功。
它也是诊断工具：若 `--skip-llm` 失败，问题在扫描、解析、规划或发射；
若只有启用 LLM 才失败，问题才在模型宿主、密钥或写作者。

`--config` / `-c` 指向一份 YAML。
它会传给 `build_container(config)`，也会存进 `request.config_path`。
生效的设置来自容器构建时的加载顺序，而不是任务中途重载。
流水线不会在扫描到一半时再读一次 YAML。
这个限制值得珍惜。
“请求级配置无所不能”听起来灵活，实际上会让一次 CI 运行里出现两套真相。

## 5b.8 路径要 resolve：相对路径的诚实时刻

看构造请求的那几行：

```python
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
```

`source`、`markdown_dir`、`html_dir` 在进入领域对象之前都调用了 `resolve()`。
相对路径会变成绝对路径。
这能避免一种经典缺陷：进程稍后 `chdir`，或某个子进程的工作目录不同，
相对路径就开始指向别处。
文档任务跨越扫描、写入、子进程调用 MDWeb，工作目录并不总是你以为的那个。

`config_path` 没有在这里 resolve。
它首先被 `build_container` 用于加载，加载器内部会按项目根解释相对路径。
请求上保留原始值，更多是为了记录操作者意图。
当前流水线并不会再读这个字段去覆盖设置。
FastAPI 的 `/generate` 甚至根本不设置 `config_path`。
HTTP 进程在启动时已经用 `build_container()` 或 `serve --config` 固定了设置。

请把这种不对称解释给同事听，而不要假装每个请求都携带私有设置宇宙。
CLI 适合“这一次用另一份 YAML 启动整个进程”。
HTTP 适合“这个服务用启动时的配置为所有请求服务”。
两种模型都合理，混用才会让人迷路。

## 5b.9 容器在命令里构建，而不是在模块导入时构建

`generate_cmd` 的第一句有效代码是 `container = build_container(config)`。
`serve_cmd` 同样如此。
`version_cmd` 则完全不构建容器。

这很重要。
若在 `main.py` 模块顶层就调用 `build_container()`，
那么仅仅为了显示帮助或打印版本，你也得加载 YAML、解析路径、准备 MDWeb 设置。
测试导入模块时也会触发副作用。
把构建留在命令函数内部，导入就保持便宜。

`build_container` 定义在 `src/lightdocbot/composition/container.py`。
它加载设置，然后构造扫描器、解析器注册表、Markdown 发射器、校验器、
MDWeb 适配器、LLM 工厂，再把它们交给 `DocumentationOrchestrator`。
CLI 不需要知道这些名字。
它只拿 `container.orchestrator` 和 `container.settings`。
后者仅用于在未指定 `--llm-mode` 时打印将要生效的模式。

从零搭建时，请抵制在 CLI 模块里直接 `ProjectScanner()` 的冲动。
组合根存在的原因，就是让入口保持无知。
无知不是侮辱，而是保护。

## 5b.10 预运行输出：先告诉人你要做什么

在调用 `run` 之前，CLI 打印两行：

```python
console.print(f"[bold]LightDocBot[/bold] v{__version__}")
console.print(f"Source: {request.source_root}")
console.print(f"LLM mode: {llm_mode or container.settings.llm.mode.value}")
```

这不是装饰。
长时间运行的任务开始前，操作者需要确认源码根是不是自己以为的那个目录。
`resolve()` 之后的绝对路径能揭穿“我在错误的工作目录里跑了相对路径”。
LLM 模式那一行能揭穿“YAML 里其实是 cloud”。

Rich 的 `[bold]` 标记只影响终端颜色与字重。
机器不应去刮取这些行。
若你将来添加 `--json`，预运行信息可以变成 JSON 对象的字段，
而不是继续混在人类语句里。

请养成一个习惯：在自己的智能体 CLI 里，先回显关键输入，再开跑。
扫描一千个文件之后再发现源码根指错，代价会高得多。

## 5b.11 一次真实调用：python_toy 上的离线路径

请在仓库根激活虚拟环境，然后运行：

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm \
  --name python_toy \
  --title "Python Toy API"
```

Typer 会确认 `samples/python_toy` 存在且是目录。
容器会加载 `config/default.yaml`，若存在则再合并 `config/local.yaml`。
请求带着绝对源码根和绝对 Markdown 目录进入编排器。
因为 `skip_llm` 为真，写作者只发射确定性页面。
因为 `skip_html` 为真，MDWeb 不会被调用。
成功时，你应在 `docs_out/markdown/index.md` 看到 YAML front matter 和模块列表。

这份样本很小，却足够证明整条离线契约。
`samples/python_toy/calculator/ops.py` 里有自由函数 `add`、`divide`，
以及带 `value` 属性的 `Calculator` 类。
解析器应把它们收进 `ApiModel`。
规划器应至少规划根索引、Python 语言索引、模块页和类型页。
发射器应写出能通过校验器的 Markdown。

若这次运行失败，请先不要去调 llama.cpp。
失败发生在“没有模型也能工作”的半边系统里。
可能是源码根不对，可能是输出目录不可写，也可能是校验器发现了断链。
Rich 表格的 `errors` 列表会告诉你哪一种。

成功之后，你可以去掉 `--skip-html`，前提是本机已经能解析到 `mdweb`。
你也可以去掉 `--skip-llm`，前提是 llama.cpp 服务器已在配置的端口监听。
请按这个顺序加能力，而不是一上来就跑“全开”命令。
全开命令把四种失败叠在一起，初学者很难拆开。

## 5b.12 Rich 表格：给人看，不给机器刮

`run` 返回 `DocJobResult` 之后，CLI 建一张两列表格：

```python
table = Table(title="Job Result")
table.add_column("Field")
table.add_column("Value")
table.add_row("job_id", result.job_id)
table.add_row("status", result.status.value)
table.add_row("project", result.project_name or "")
table.add_row("languages", ", ".join(result.languages))
table.add_row("modules", str(result.module_count))
table.add_row("types", str(result.type_count))
table.add_row("pages", str(result.page_count))
table.add_row("markdown", str(result.markdown_dir or ""))
table.add_row("html", str(result.html_dir or ""))
table.add_row("message", result.message or "")
```

每一行都对应结果对象上的一个字段。
`job_id` 是 UUID，方便你把一次运行和日志对上。
`status` 是 `succeeded` 或 `failed` 这类枚举值。
`languages` 来自扫描到的语言，对 python_toy 通常是 `python`。
计数让你快速判断“是不是什么都没解析到”。
若 `modules` 是 0，多半扫错了树，或扩展名不在扫描设置里。
路径行告诉你产物落在何处。
`message` 是一句人类可读摘要。

若 `result.errors` 非空，CLI 会再打印红色列表。
校验器的缺页、缺标题、断链都会出现在这里。
请把这些字符串当作产品的一部分来设计。
它们既要给操作者看，也要给将来的修复写作者看。

人类可以在终端扫读这张表，不必解码 JSON。
机器不应刮取它。
颜色码、列宽和对齐都会变。
机器应调用 FastAPI 的 JSON API，
或在你扩展 CLI 时使用直接转储 `DocJobResult` 的 `--json` 标志。
当前仓库还没有 `--json`。
这是一个好的练习，而不是一个被藏起来的秘密开关。

## 5b.13 退出码：成功意味着任务成功，不是“写出了文件”

表格打印完后：

```python
if result.status is not JobStatus.SUCCEEDED:
    raise typer.Exit(code=1)
```

这是整条命令的合同最后一句。
即便磁盘上已经有 Markdown，只要状态不是 `SUCCEEDED`，进程仍以码 1 退出。
CI 会因此变红。
这符合操作者真正在问的更严问题：“文档任务成功了吗？”
而不是“是否出现了任何文件？”

LightDocBot 把剩余校验错误当作失败。
`finalize` 节点会把 `validation_errors` 合并进 `errors`，
然后在仍有错误时把状态设为 `FAILED`。
HTML 可能已经生成，Markdown 也可能已经可浏览，
但默认路径仍然拒绝“带着断链发布”。
质量被推进主路径，而不是推进人们忘记运行的可选 lint。

设计自己的智能体 CLI 时，请尽早决定部分成功的语义。
有三种常见政策。
第一种：有任何错误就失败，LightDocBot 接近这种。
第二种：产物可用就算成功，错误只是警告。
第三种：用不同退出码区分“完全失败”和“带警告成功”。
无论选哪一种，CLI 退出码与 API 的 `status` 字段必须对齐。
对成功的分歧定义，是 CI 变绿而发布站点悄悄坏掉的原因。

`typer.Exit` 不同于让异常冒泡。
它是有意的、带码的终止。
未捕获的异常仍会变成非零退出，并打印 traceback。
编排器已经把流水线异常收成失败结果，所以幸福路径上你看到的是表格加退出码，
而不是一堆 Python 栈。
这是门面的又一个好处：入口可以把失败表现成结果，而不是表现成崩溃。

## 5b.14 serve：同一容器，另一种翻译器

```python
@app.command("serve")
def serve_cmd(
    host: str = typer.Option("127.0.0.1", help="Bind host"),
    port: int = typer.Option(8000, help="Bind port"),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="YAML config path"),
) -> None:
    """Start the FastAPI HTTP server."""
    container = build_container(config)
    api = create_app(container)
    console.print(f"Serving LightDocBot on http://{host}:{port}")
    uvicorn.run(api, host=host, port=port, log_level="info")
```

`serve` 不生成文档。
它把已经接好线的容器交给 `create_app`，再交给 uvicorn。
因此 HTTP API 继承的是 CLI 进程启动时加载的配置。
服务器没有秘密的第二套接线路径。
也没有每请求 YAML 重载。

默认绑定 `127.0.0.1:8000`。
这是本地优先产品该有的默认：先只听本机，不把未鉴权的生成接口暴露到局域网。
若你需要给同事试用，再显式改 `host`。
请把这个默认当成安全姿势，而不是网络课疏忽。

`create_app` 在 `src/lightdocbot/api/app.py`。
它注册 `/health`、`/config`、`POST /generate`。
`POST /generate` 把 JSON 映射成 `DocJobRequest`，然后调用同一个 `orchestrator.run`。
CLI 与 HTTP 在这一层会合。
第 3 章已经讲过 Schema；本章要强调的是入口对称。
操作者可以用命令行做的生成，HTTP 也能做，且不会出现“CLI 才尊重 skip_llm”这种裂痕。
`tests/test_api.py` 用 `skip_html` 与 `skip_llm` 证明了这条路径。

`serve` 的 `--config` 与 `generate` 的 `--config` 含义相同：
决定容器加载哪份覆盖文件。
一旦 uvicorn 开始循环，这份设置就冻住了。
若你改了 `config/local.yaml`，需要重启 `serve`。
把这条限制写进操作手册，比实现热重载更有价值。
热重载会让正在跑的任务看到一半旧设置、一半新设置。

## 5b.15 CLI 与 FastAPI 的不对称，请解释而不是抹平

两边都调用 `DocumentationOrchestrator.run`。
两边都能设置源码根、输出目录、项目名、站点标题、LLM 模式、skip 标志。
差异在配置路径。

CLI 的 `generate` 把 `--config` 同时用于构建容器和填写 `config_path`。
HTTP 的 `GenerateRequest` 没有 `config_path` 字段。
服务在 `create_app(container)` 时已经持有容器。
`lightdocbot serve --config some.yaml` 决定的是整个进程，而不是某一个 POST。

另一个差异是路径类型。
CLI 直接得到 `Path`。
HTTP 得到字符串，再在路由里 `Path(...).expanduser()` 并检查 `is_dir()`。
失败时 HTTP 返回 400，CLI 则在 Typer 层就因为 `exists=True` 失败。
错误形状不同，领域对象相同。

第三个差异是输出。
CLI 印 Rich 表格并以退出码说话。
HTTP 返回 `GenerateResponse` JSON，包含同样的计数与错误列表。
不要让 CLI 去打印一份“差不多的 JSON”，也不要让 HTTP 去返回 ANSI 颜色。
每种入口用适合自己观众的语言，翻译的是同一份结果。

## 5b.16 什么不应做成 CLI 标志

标志不是装饰，但标志也不是配置文件的替身。
LightDocBot 把一次性、按任务变化的选择放在 CLI 上：
源码根、输出目录、标题、LLM 模式覆盖、是否跳过 HTML、是否跳过 LLM。
这些是操作者在这一次运行里会改的东西。

下列内容住在 YAML 里，而不是 CLI 上：
扫描扩展名、排除目录、写作者模式、`max_tokens`、`max_context_chars`、
`disable_thinking`、MDWeb 主题路径、温度、云端模型 id。
它们描述机器或部署的频率，高于描述单次调用的频率。
你不会每生成一次文档就换一套排除目录。
你更可能在这台笔记本上固定使用 compact 模式和某个 GGUF。

若把每个设置都放到 CLI 上，帮助文本会变成无人维护的第二配置语言。
操作者也不再知道进程究竟听从了标志还是文件。
覆盖规则会膨胀成一张谁也记不住的表。
LightDocBot 选择少而锋利的标志，把其余旋钮留在分层配置里。
第 5d 章会把配置分层讲完。
本章只要你记住：CLI 是任务语言，YAML 是部署语言。

有一个边界例子值得单独说。
`--llm-mode` 之所以留在 CLI 上，是因为“这一次改用云端试试”确实是任务级选择。
`writer_mode` 之所以不在 CLI 上，是因为它与模型上下文能力绑定，属于部署事实。
你可以不同意这条划分。
但你应当有一条划分，并写在帮助文本与本书这样的地方。
没有划分的 CLI 会无限生长。

## 5b.17 帮助文本也是文档

运行：

```bash
lightdocbot --help
lightdocbot generate --help
lightdocbot serve --help
```

你会看到 Typer 根据函数签名生成的说明。
`generate` 的 docstring 是 “Scan a source tree and generate API reference documentation.”
每个 Option 的 `help=` 会出现在对应标志旁。
请把这些字符串写得像给明天的自己看的。
“Output directory for Markdown” 比 “markdown dir” 更有用。

`add_completion=False` 让帮助里不出现安装补全的子命令，界面更短。
对教程项目来说，短帮助比完整 shell 集成更重要。
若你日后把 LightDocBot 做成团队内部工具，可以再打开补全。
那是交付优化，不是架构。

帮助文本不应承诺 CLI 做不到的事。
当前帮助没有声称“会自动发现 llama.cpp 模型”。
模型 id 在 YAML 里。
这种诚实能减少一次失败的运行。

## 5b.18 日志里你应该能读到什么

不加 `-v` 时，INFO 级别通常包括扫描摘要、跳过 LLM 的说明、
compact 写作者完成了多少页、MDWeb 命令行、校验警告。
加 `-v` 之后，DEBUG 会更吵，包括 MDWeb 的 stdout、
某个文件没有解析器、某一页 compact 调用失败的原因。

请试一次：

```bash
lightdocbot -v generate samples/python_toy --skip-html --skip-llm
```

对照日志与 Rich 表格。
表格是总结，日志是过程。
若模块计数是 0，回看扫描日志里的文件列表。
若状态失败且错误提到 Missing YAML front matter，回看写入日志。
观测路径存在，是为了让你不必在 `main.py` 里加临时 `print`。

日志格式包含时间、级别、记录器名字和消息。
记录器名字通常是模块路径，例如 `lightdocbot.infrastructure.scanning.project_scanner`。
这能帮你判断噪音来自哪一层。
入口自己几乎不打业务日志，这是薄适配器的又一个迹象。

## 5b.19 与测试的关系：测门面，不测终端绘画

`tests/test_orchestrator.py` 不调用 Typer。
它直接 `build_container()`，构造 `DocJobRequest`，调用 `orchestrator.run`。
这不是偷懒。
这是在测真正的产品动词。
CLI 只是把 argv 变成该请求。

`tests/test_api.py` 也不调用 Typer。
它 `create_app(container)`，用 FastAPI 的 `TestClient` POST `/generate`。
两边都设置 `skip_html=True` 和 `skip_llm=True`。
离线契约因此被两条入口共同保护。

你仍然可以写 CLI 测试。
Typer 提供 `CliRunner`，可以在进程内调用 `app`。
适合断言：错误路径时退出码为 1、`--help` 包含某段文字、
不存在的源码根会在进入编排器之前失败。
不要用 CliRunner 去断言 Rich 表格的边框字符。
那些会随终端宽度变化。

从零搭建时，请把测试金字塔写成：
领域与流水线最多，HTTP 其次，CLI 最少。
若 CLI 测试比编排器测试还多，说明逻辑可能漏进了 `main.py`。
把逻辑推回去。

## 5b.20 一条命令在内部走过的路径

把 `generate` 想成接力。
Typer 校验 argv。
回调设置日志。
`build_container` 加载 YAML 并接线。
`DocJobRequest` 接住已 resolve 的路径。
`DocumentationOrchestrator.run` 解析 LLM 模式、创建写作者、编译图、invoke。
图节点依次扫描、解析、规划、写入、校验、可选渲染、收尾。
`DocJobResult` 回到 CLI。
Rich 打印。
非成功则 `typer.Exit(1)`。

你不必在脑子里同时记住每个节点的实现。
你需要记住接力棒是 `DocJobRequest` 和 `DocJobResult`。
入口的工作是填第一棒、展示第二棒。
中间任何一棒的变化，都不应当迫使 Typer 函数学会解析 C++。

这张图也解释了为何 `serve` 看起来那么短。
它只把同一只容器交给另一位翻译官。
uvicorn 负责 HTTP，Typer 负责 argv，门面负责文档。
三种角色不要合并。

## 5b.21 常见失败，以及它们是否属于 CLI

源码路径不存在。
这属于 CLI / Typer。
函数体不会运行。
检查你是否在仓库根，以及 `samples/python_toy` 是否真的在那里。

源码路径指向一个文件。
同样属于 Typer 的 `file_okay=False`。
把目录传进去。

Markdown 目录不可写。
这属于发射器与操作系统，CLI 只负责把路径传下去。
换一个你有权限的目录，或先创建父目录。
发射器会 `mkdir(parents=True)`，但无法越过权限。

`--llm-mode cloud` 却没有 `OPENAI_API_KEY`。
这属于 LLM 提供者。
CLI 已经把模式传进请求。
错误会作为失败结果或异常回来。
第 5c 章解释密钥解析。

MDWeb 二进制找不到。
若你没有 `--skip-html`，这属于 MDWeb 适配器。
CLI 不应在 `generate_cmd` 里自己 `shutil.which`。
让适配器报出那句提到 `config/local.yaml` 与 `LIGHTDOCBOT_MDWEB_CLI` 的错误。

校验失败。
属于校验器与写作者。
CLI 会把错误列表印成红色，并以码 1 退出。
不要在 `main.py` 里尝试“自动修一下链接”。
修复属于流水线。

把失败归类，能阻止入口文件变成万能修理铺。
CLI 只处理翻译期失败。
运行期失败由结果对象带回。

## 5b.22 自己设计智能体 CLI 时的清单

先写下产品动词。
LightDocBot 的动词是 generate、serve、version。
你的智能体可能是 `ingest`、`ask`、`index`。
动词应当少。
每个动词对应一个领域请求对象。

每个标志都要能指出它映射到请求的哪一个字段。
若你加了一个映射不到任何字段的标志，它要么不该存在，
要么说明领域对象漏了。

决定哪些旋钮是任务级，哪些是部署级。
任务级进 CLI 或 HTTP 体。
部署级进 YAML / 环境变量。
把划分写进帮助与 README。

人类输出与机器输出分开。
终端用表格或简洁句子。
脚本用 JSON 或 HTTP。
不要让 grep 成为你的 API。

退出码与状态枚举对齐。
文档任务尤其要定义“部分成功”。
LightDocBot 选择严格：残留校验错误即失败。

保持入口文件短。
`main.py` 现在大约一百三十行，已经接近“再长就会藏逻辑”的边界。
若你发现自己在 CLI 里写循环去处理每个文件，请停下来，把循环推回流水线。

用一条离线命令作为欢迎仪式。
`--skip-llm --skip-html` 就是 LightDocBot 的欢迎仪式。
新同事第一天就能在没有模型、没有 MDWeb 的机器上得到 Markdown。
这条仪式比任何架构图都更能说明产品哲学。

## 5b.23 练习：给 CLI 加一面机器可读的镜子

设计一个 `--json` 标志，仅用于 `generate`。
打开时，不要打印 Rich 表格，而是把 `DocJobResult` 序列化到 stdout。
路径字段转成字符串。
枚举用 `.value`。
错误列表保持为字符串数组。
退出码规则不变：非 `SUCCEEDED` 仍返回 1。

决定 stderr 上是否仍打印预运行的 Source / LLM mode 行。
一种干净的做法是：`--json` 时预运行信息也进入 JSON，
例如 `{"echo": {...}, "result": {...}}`。
另一种做法是预运行继续走 stderr，stdout 保持纯结果。
选一种并写测试。

不要在这个练习里让 CLI 去调用解析器。
练习的目标是投影，不是分叉引擎。
若你同时想支持 `lightdocbot generate ... | jq .page_count`，
请保证 JSON 是最后一段 stdout，前面不要混杂日志。
日志应继续走 logging，默认进 stderr。

第二个练习是更小的。
给 `version` 增加 `--short` 之外的反面：默认已经很短。
改为让 `version` 同时打印 Python 版本与安装路径，仍不要创建容器。
观察自己是否开始把诊断逻辑塞进 CLI。
若超过二十行，考虑一个独立的 `diagnostics` 命令，而不是让 version 变胖。

第三个练习关乎对称。
在 `generate --help` 里用一句话说明：写作者模式不在 CLI 上，而在 `agent.writer_mode`。
帮助文本也是架构文档。
操作者在 `--help` 里找不到的旋钮，应能被指向 YAML。

## 5b.24 把 main.py 再读一遍当作验收

读到这里，请再次打开 `src/lightdocbot/main.py`，从上到下默念职责。
模块 docstring 说这是 Typer 入口。
导入列表没有基础设施实现。
`app` 与 `console` 是交付细节。
`_configure_logging` 是观测。
`main_callback` 绑定 `-v`。
`version_cmd` 打印常量。
`generate_cmd` 翻译、调用、投影、按状态退出。
`serve_cmd` 翻译成 HTTP 进程。
`__main__` 启动应用。

若你能不看仓库、在白板上重画这张清单，
你就已经理解了薄入口。
下一章会离开 argv，进入模型宿主。
那一层更容易让人把密钥、URL 斜杠和思考模板卷进写作者。
CLI 之所以必须先变薄，就是为了让那些脏细节没有地方可藏，
只能老实待在 LLM 适配器里。

## 5b.25 与前面几章如何衔接

第 2 章把 CLI 画在最外圈。
第 3 章让你看到 HTTP Schema 与 `DocJobRequest` 的差异。
本章把 Typer 放进同一张图。
三者共用门面，不共用传输类型。

第 4 章与第 5 章发生在 `run` 之后。
CLI 不知道 compact 与 deep 的区别。
它只知道 `skip_llm`。
写作者模式留在 YAML 的 `agent.writer_mode`。
这种无知是保护：操作者可以在不改命令的情况下切换写作者策略。

第 5c 章会解释 `--llm-mode` 覆盖之后，工厂如何选出本地或云端点。
第 5d 章会解释 `--config` 进入加载器之后，默认、覆盖、本地文件与环境变量如何合并。
你可以先把 CLI 当作遥控器：按键很少，内部电路很多。
遥控器上不该出现电烙铁。

## 5b.26 初学者容易问的几个问题

问：能不能只扫描一个文件？
当前 CLI 不能。
`file_okay=False` 拒绝文件。
产品按源码树思考。
若你需要单文件，做一个只含该文件的临时目录，或扩展扫描器。
不要在 Typer 层用 `if source.is_file()` 走捷径去调用解析器。

问：为什么没有 `lightdocbot parse` 子命令？
因为解析不是产品动词，生成才是。
解析是生成内部的一个阶段。
把内部阶段提升为命令，会诱使人们绕过规划与校验。
需要调试解析时，写测试或一个临时脚本，不要把它变成稳定 CLI。

问：`--verbose` 会不会把 API 密钥打进日志？
提供者在 INFO 里记录 mode、model、base_url、max_tokens，不记录密钥。
这是有意的。
即便如此，也不要在日志里打印整个 settings 对象。
入口层没有这么做。
请保持这个习惯。

问：我能在 Windows 上用同样的命令吗？
路径分隔符会不同，但 Typer 的 `Path` 与 `resolve()` 仍然适用。
样本相对路径写成 `samples/python_toy` 在 PowerShell 里通常也能用。
排除目录名单里既有 `__pycache__` 也有 `bin` 与 `obj`，是为了跨语言仓库。
CLI 本身没有为 Windows 写特殊分支，这是薄适配器的又一个好处。

问：为什么 `serve` 不自动 reload？
因为文档任务可能跑很久，热重载会打断正在运行的生成。
教程默认选择可解释的进程生命周期。
开发 FastAPI 时你可以在 uvicorn 文档里找到 reload 选项；
不要把它默默加进产品命令，除非你能讲清进行中的 `run` 会被怎样取消。

## 5b.27 小结：入口无聊，产品才完整

Typer 在 LightDocBot 里的工作，是把人类的一句命令变成领域请求，
再把领域结果变成人类能扫读、机器能依赖的退出码。
`generate`、`serve`、`version` 三个动词已经覆盖日常。
标志只重塑任务，不重写引擎。
容器按调用构建。
日志按回调配置。
Rich 给人看。
非成功即码 1。

请让 `main.py` 保持无聊。
若它开始变得有趣，多半是逻辑走错了房间。
把有趣的部分——解析、规划、写作、校验——留在它们自己的模块里。

## 5b.28 把同一请求用两种入口说一遍

下面这件事值得动手做一次。
先用 CLI 生成 python_toy 的离线文档：

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir /tmp/ldb-cli-md \
  --skip-html --skip-llm \
  --name python_toy
```

再启动服务：

```bash
lightdocbot serve --host 127.0.0.1 --port 8000
```

在另一个终端发送等价 JSON：

```bash
curl -s http://127.0.0.1:8000/generate \
  -H 'Content-Type: application/json' \
  -d '{
    "source_root": "samples/python_toy",
    "markdown_dir": "/tmp/ldb-http-md",
    "skip_html": true,
    "skip_llm": true,
    "project_name": "python_toy"
  }'
```

比较两份 `index.md`。
除了输出目录不同，模块列表与类型链接应当一致。
这就是“一个门面、两种翻译器”的实证。
若两边对 `Calculator` 的有无意见不一致，问题不在 Typer，而在你是否真的打到了同一个 `orchestrator`。

`GET http://127.0.0.1:8000/health` 应返回与 `lightdocbot version` 相同的版本号。
`GET /config` 会显示进程启动时的 LLM 模式与 MDWeb 路径，但不会显示密钥。
CLI 没有等价的 `config` 子命令。
这不是缺陷。
查看配置是服务运维动作；生成文档才是 CLI 的日常动词。
若你觉得缺一条 `lightdocbot config`，可以加，但请只打印摘要，不要 dump 整个 `AppSettings`。

## 5b.29 几组标志组合，以及它们实际在问什么

只跳过 LLM、仍尝试 HTML：

```bash
lightdocbot generate samples/python_toy --skip-llm
```

你在问：解析与发射是否正确，并且本机 MDWeb 是否可用。
失败时先看错误是 `MDWeb CLI not found` 还是校验问题。

只跳过 HTML、仍尝试 LLM：

```bash
lightdocbot generate samples/python_toy --skip-html
```

你在问：本地或云端模型是否能增强页面。
失败时用 `-v` 看模型创建日志，确认 base URL 与 model id。
若 compact 写作者跳过每一页，第 5c 章的思考模板一节会用得上。

两个都跳过：

```bash
lightdocbot generate samples/python_toy --skip-html --skip-llm
```

你在问：这条流水线作为确定性程序是否成立。
这是提交前最该绿的命令。

覆盖为云端且跳过 HTML：

```bash
lightdocbot generate samples/python_toy --skip-html --llm-mode cloud
```

你在问：环境里的 `OPENAI_API_KEY` 与云端点是否可用。
YAML 里的 `llm.mode` 即使仍是 `local`，这一次也会走云。
预运行那行必须打印 `cloud`。
若它仍打印 `local`，说明标志没有传进去，检查拼写。

指定配置文件：

```bash
lightdocbot generate samples/python_toy --skip-html --skip-llm -c config/default.yaml
```

你在问：加载器是否接受显式路径。
注意 `config/local.yaml` 仍会在其后合并。
第 5d 章会把顺序写成公式。
CLI 章只要你记住：`-c` 不是“只用这一份文件”。

## 5b.30 写给明天的自己：何时才允许 main.py 变长

允许变长的理由很少。
新增一个真正的产品动词，例如 `lightdocbot doctor`，用来检查模型服务与 MDWeb 是否在。
新增 `--json` 投影。
新增一个全局 `--log-format json` 给 CI。
这些都会增加行数，但增加的是入口职责内部的行数。

不允许变长的理由很多。
在 `generate_cmd` 里按扩展名分支。
在 CLI 里读取源码文件。
在 CLI 里拼接提示词。
在 CLI 里 `subprocess.run` 调用 mdweb。
在 CLI 里捕获校验错误并“尝试修复”。
看到这些冲动时，回到 `DocJobRequest`，问缺的是哪个字段或哪个节点。

`main.py` 应当继续读起来像一份菜单，而不是像后厨。
菜单可以增加一道菜名。
后厨的刀工属于解析器与写作者。

下一章我们打开那些模块中最容易让本地优先产品翻车的一层：
llama.cpp 的 OpenAI 兼容 HTTP，以及那个必须规范化的 `/v1`。

