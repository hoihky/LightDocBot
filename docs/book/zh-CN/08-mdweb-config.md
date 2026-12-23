---
title: MDWeb、Markdown 站点与安全配置
order: 8
---

# 第 5d 章 — MDWeb、Markdown 站点构建与安全配置

Markdown 是 LightDocBot 在分析与发布之间的交换格式。
MDWeb 是把 Markdown 文件夹变成静态 HTML 站点的外部程序。
配置是安静的子系统，决定哪些机器特定路径与密钥会碰到那条流水线。
本章把这些关切绑在一起，因为没有「配置卫生」的「文档生成」，正是私有仓库通过绝对路径与已提交密钥泄漏的方式。

若从零搭建，把交换格式与配置分层当作第一天的决定。
主题可以等。
意外把机器本地的家目录绝对路径提交进仓库，不能靠更漂亮的侧边栏撤销。

请把源码树开在书旁。
本章的教室是四个真实位置：

- `src/lightdocbot/infrastructure/markdown/site_builder.py`
- `src/lightdocbot/infrastructure/markdown/validator.py`
- `src/lightdocbot/infrastructure/mdweb/cli_adapter.py`
- `src/lightdocbot/infrastructure/config_loader.py`

对照文件还有 `config/default.yaml`、`config/local.yaml.example`、`core/models/config.py` 里的设置模型，以及 `tests/test_markdown.py`、`tests/test_config_loader.py`、`tests/test_mdweb_adapter.py`。
所有例子都从这些文件里长出来，而不是从网上的静态站点教程里抄来。

读完本章你应能解释四件事。
为什么 Markdown 要在 HTML 之前校验。
为什么 MDWeb 是子进程而不是一个 Python import。
为什么 `local.yaml` 必须被 gitignore。
为什么相对路径、裸命令名和环境变量不能揉成同一种「字符串配置」。

---

## 5d.1 智能体必须遵守的 MDWeb 约定

MDWeb 期望一个带 YAML front matter、可用相对 `.md` 链接导航的 Markdown 源目录。
因此 LightDocBot 把 `title`、`order` 等字段当作产品契约，而不是可选化妆品。
计划页面使用稳定的相对路径。
索引页向下链接。
模块页与类型页用静态生成器无需服务端路由就能解析的目标横向、向上链接。

确定性发射器在任何 LLM 运行之前写入该契约。
校验器在写作者结束后强制同一契约。
若破坏它，HTML 生成仍可能产出令人困惑的站点，或在调用 MDWeb 前校验失败。
无论哪种结果，教训相同：选定交换格式，并在模型不拥有的代码里遵守它。

### 5d.1.1 为什么交换格式要先于主题

主题决定颜色、字体、侧边栏是否折叠。
交换格式决定一页是不是一页。
没有 front matter 的文件，生成器可能用文件名当标题，于是 `Calculator.md` 变成难看得多的标签。
没有相对链接的文件，侧边栏再漂亮也走不到类型页。
先把契约写成发射器与校验器，主题才是投影，而不是立法。

当你为自己的智能体选择不同的静态生成器时，先写下契约——必需元数据、链接形状、目录布局——再按清单实现发射器。
不要先找一个「看起来现代」的主题仓库，再逼解析器去迁就它的文件名规则。

### 5d.1.2 front matter 的最小合法形状

LightDocBot 发射的每一页都以这样的块开头：

```markdown
---
title: Calculator
order: 3
---
```

`site_builder.py` 里的帮手只有几行：

```python
# 来自 src/lightdocbot/infrastructure/markdown/site_builder.py
def _front_matter(title: str, order: int) -> str:
    return f"---\ntitle: {title}\norder: {order}\n---\n\n"
```

校验器不要求 `order`，但要求能匹配到带 `title:` 的 YAML 块：

```python
_FRONT_MATTER_RE = re.compile(
    r"^---\s*\n(?:.*\n)*?title:\s*(?P<title>.+)\n(?:.*\n)*?---\s*\n",
    re.MULTILINE,
)
```

这种不对称是刻意的宽松。
发射器写两个字段。
校验器强制你看得见的那个标题字段。
`order` 给 MDWeb 排序用，缺了也许只是导航顺序难看，不一定让任务失败。
标题缺了，页面在站点里会变成无名孤儿。
法律应写在「读者会迷路」的地方，而不是写在每一个美学旋钮上。

compact 写作者如果丢掉 front matter，`_normalize_output` 会从草稿里抢回来，或按 `page.title` 与 `page.order` 重建。
deep 写作者被系统提示要求保留它。
两道防线背后，仍是发射器先写对。
提示是提醒。
字符串函数是补救。
基线是地板。

### 5d.1.3 相对链接是静态站点的全部路由

索引页这样链到语言页：

```markdown
- [python](./python/index.md)
```

模块页这样链到类型页：

```markdown
- [Calculator](./types/Calculator.md)
```

没有 `/api/calculator` 这种服务端路径。
没有运行时的反向路由表。
浏览器或生成器只认识相对于当前文件的路径。
因此规划器与发射器必须共享同一套 slug 规则。
`PagePlanner` 与 `MarkdownSiteBuilder` 都使用把 `::`、斜杠、反斜杠变成点的 `_safe_slug`。
规则重复写了两次，是为了两边都不依赖对方的私有函数——这也是一处可以在日后抽成共享帮手的缝。
重复比「一边改了另一边忘了」更可见。
可见的重复，好过隐藏的耦合。

校验器解析 Markdown 链接语法 `[](target)`。
`http://`、`https://`、`mailto:`、`#` 开头的目标被跳过。
其余以 `.md` 结尾的目标，相对于当前文件解析，并要求解析结果仍落在站点根内。
逃逸被单独报错，而不是假装成「文件不存在」。
两种错误对修复智能体的含义不同。
文件不存在可能是忘了写。
逃逸可能是模型写了 `../../etc/passwd.md` 这种胡闹。

### 5d.1.4 目录布局即信息架构

python_toy 在幸福路径上大致长这样：

```text
docs_out/markdown/
  index.md
  python/
    index.md
    calculator.ops/
      index.md
      types/
        Calculator.md
```

实际 slug 取决于限定名。
限定名又取决于扫描根。
不要把这份树背死。
要背的是形状：根索引、语言索引、模块索引、类型页。
形状由 `PageKind` 四个枚举值钉死。
MDWeb 不需要知道枚举。
它只需要文件夹和链接。
枚举是圆心的词。
文件夹是交换格式的词。
翻译发生在规划器与发射器，不发生在主题 CSS 里。

### 5d.1.5 契约必须在模型看不见的代码里

若契约只写在提示词里，模型会在某一天「觉得」标题用文件名就够了。
若契约写在发射器里，基线永远合法。
若契约再写在校验器里，增强之后的漂移会被抓回来。
三道写同一部法律。
一部法律，三道执法。
这就是交换格式的全部架构。

---

## 5d.2 `MarkdownSiteBuilder`：把 ApiModel 变成文件夹

`MarkdownSiteBuilder` 实现 `IMarkdownEmitter`。
端口在 `core/ports/markdown.py` 里问三件事：脚手架、单页写入、确定性全站发射。
实现住在基础设施，因为拼字符串、建目录、写 UTF-8 文件都是脏活。
应用层只说「请发射」。

### 5d.2.1 `write_page` 是狭窄的变更 API

```python
def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path:
    target = output_dir / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target
```

compact 增强走这里。
deep 的 `write_page` 工具也走这里。
脚手架和全站发射最终也走这里。
所有写入汇到一个函数，你才有地方统一编码、换行和日后的审计。

请注意它信任 `relative_path`。
信任的前提是调用方来自规划器或已经校验过的工具参数。
不要把 HTTP 客户端的任意字符串直接送进来。
外缘应先把它变成 `DocJobRequest` 里的目录，再让规划器生成相对路径。

### 5d.2.2 `emit_scaffold` 不是幸福路径

脚手架给不完整计划用：front matter、标题、一句占位，外加大纲列表。
文档任务的幸福路径是 `emit_deterministic`。
脚手架提醒你：发射器可以在符号还没齐时先把目录树立起来。
LightDocBot 选择不在主路径上用它，因为半空页面会通过「有标题、有 front matter」的校验，却给读者空洞的承诺。
占位站点适合内部预览。
不适合当产品地板。

### 5d.2.3 `emit_deterministic` 是明星方法

```python
def emit_deterministic(self, api_model, plan, output_dir) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    modules_by_qname = {m.qualified_name: m for m in api_model.modules}
    types_by_qname = {
        t.qualified_name: t for m in api_model.modules for t in m.types
    }
    for page in plan.pages:
        body = self._render_page(page, api_model, modules_by_qname, types_by_qname)
        content = _front_matter(page.title, page.order) + body
        written.append(self.write_page(output_dir, page.relative_path, content))
    return written
```

它先建查找表，再按计划页渲染。
计划是站点地图。
模型是库存。
发射器不做盘点，也不发明页面。
缺少的模块会渲染成 `_Module not found._`。
那是诚实的空洞，而不是假装库存里有货。

### 5d.2.4 四种页面怎样渲染

索引页写下项目名、语言列表、模块列表。
语言链到 `./{language}/index.md`。
模块链到 `./{language}/{slug}/index.md`。

语言页列出该语言下的模块，链接是 `./{slug}/index.md`。
注意相对位置变了。
索引页要从根走进语言目录。
语言页已经在语言目录里。
相对链接的「相对」是相对于当前文件，不是相对于站点根。
这是初学者写静态站点时最常踩的坑。
发射器用不同的前缀，正是因为当前文件的目录不同。

模块页调用 `_format_module`。
它写出语言、限定名、模块文档字符串、类型链接、自由函数的完整签名块。
类型链接是 `./types/{name}.md`。

类型页调用 `_format_type`。
它写出 kind、限定名、基类、属性列表、Members 节里的方法。
方法复用 `_format_function`：标题、签名代码块、文档字符串、参数表、返回类型。

参数表是 Markdown 表格：

```python
def _format_params(func: ApiFunction) -> str:
    if not func.parameters:
        return "_None_"
    rows = ["| Name | Type | Default |", "|---|---|---|"]
    for param in func.parameters:
        rows.append(
            f"| `{param.name}` | `{param.type_name or ''}` | "
            f"`{param.default_value or ''}` |"
        )
    return "\n".join(rows)
```

表格来自结构化字段，不来自模型「觉得参数大概是这些」。
`divide(numerator, denominator)` 的两行必须能在 `--skip-llm` 的站点里对上 `ops.py`。

### 5d.2.5 确定性页面长什么样

下面是为本章写的教学片段，形状模仿发射器对 `Calculator` 类型页的输出，不是一次运行的逐字转储：

```markdown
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
```

散文可以日后被 compact 润色。
表格不应被润色成「通常从零开始」。
数字 `0.0` 是源码里的默认值。
源码变了，下一趟 `--skip-llm` 应换表格，而不是换一段更动人的形容词。

### 5d.2.6 slug 规则

```python
@staticmethod
def _safe_slug(value: str) -> str:
    return (
        value.replace("::", ".")
        .replace("/", ".")
        .replace("\\", ".")
        .replace(" ", "_")
    )
```

C++ 的 `lightdocbot::samples` 会变成带点的目录名，而不是嵌套成真实的多级文件夹。
这是简化。
简化的代价是限定名里的层次被压扁。
好处是路径字符在 Windows 与 POSIX 上都老实。
规划器里有一份同名函数。
改一处忘一处，校验器会用「缺失计划页」或「断裂链接」抓住你。
这正是闭环的价值。

---

## 5d.3 `MarkdownSiteValidator`：同一部法律的第二道执法

校验器实现 `IMarkdownValidator`。
它返回字符串列表。
空列表表示通过。
非空列表会被修复路径展示给写作者或操作者。

### 5d.3.1 逐项检查

目录必须存在。
每个计划相对路径必须是文件。
文件必须非空。
必须匹配 front matter 正则。
必须含有 `"# "`，也就是至少一层 Markdown 标题。
每个相对 `.md` 链接必须解析到站点根内的真实文件。

缺目录时立刻返回，不再假装逐页检查。
缺文件时 `continue`，不再去读。
空文件同样 `continue`。
这些短路让错误列表保持可读：你不会在「文件不存在」之后再看到「缺少标题」。

### 5d.3.2 链接检查的细节

```python
for match in _MD_LINK_RE.finditer(text):
    target = match.group("target").strip()
    if target.startswith(("http://", "https://", "mailto:", "#")):
        continue
    clean = target.split("#", 1)[0]
    if not clean.endswith(".md"):
        continue
    linked = (path.parent / clean).resolve()
    try:
        linked.relative_to(markdown_dir.resolve())
    except ValueError:
        errors.append(f"Link escapes site root in {page.relative_path}: {target}")
        continue
    if not linked.is_file():
        errors.append(f"Broken link in {page.relative_path}: {target}")
```

`resolve()` 会展开 `..`。
因此 `../../secret.md` 即使在磁盘上存在，也会在 `relative_to` 时失败。
这是安全检查，不是美观检查。
静态文档站点被当成发布物时，逃逸链接是事故。

非 `.md` 的相对链接被忽略。
这意味着指向 `.png` 的图链目前不在法律里。
若你日后让写作者插图，请决定要不要把图片也纳入计划。
未纳入计划的文件，校验器看不见。
看不见的东西，修复智能体也不会去补。

### 5d.3.3 错误字符串是修复提示的数据源

请再读这些模板：

- `Missing planned page: python/index.md`
- `Empty page: python/index.md`
- `Missing YAML front matter: python/index.md`
- `Missing heading: python/index.md`
- `Broken link in index.md: ./python/index.md`
- `Link escapes site root in index.md: ../../x.md`

它们都含路径。
它们都不含形容词。
deep 修复指令会把它们原样列成项目符号。
模糊的失望无法变成工具调用。
具体的路径可以。

### 5d.3.4 闭环：发射、检查、按同一法律修复

不要在校验器看不见的提示里发明第二套私有质量标准。
写作者会为提示优化。
操作者会信任校验器。
分歧会产出「模型觉得挺好」的站点。

若你想强制「每个类型页必须有 Examples 节」，请先让规划器把 Examples 写进 `outline`，再让校验器或审查工具去找对应标题。
不要只在系统提示里加一句「请写例子」。
提示里的法律，若没有第二道执法，就只是愿望。

### 5d.3.5 实验室：先发射再故意弄坏

```python
"""book_examples/break_then_validate.py
校验器必须能说出具体路径。"""

from pathlib import Path

from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.infrastructure.markdown.site_builder import MarkdownSiteBuilder
from lightdocbot.infrastructure.markdown.validator import MarkdownSiteValidator
from lightdocbot.infrastructure.parsing.parser_registry import ParserRegistry
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


def laboratory(toy: Path, out: Path) -> list[str]:
    scan = ProjectScanner().scan(toy)
    model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
    plan = PagePlanner().plan(model, site_title="Python Toy API")
    MarkdownSiteBuilder().emit_deterministic(model, plan, out)
    (out / "index.md").write_text("# 没有 front matter 的索引\n", encoding="utf-8")
    return MarkdownSiteValidator().validate(out, plan)
```

你应看到 `Missing YAML front matter: index.md`。
若还看到断裂链接，那是因为你把链接一起删了。
一次只破坏一种法律，错误列表才好读。
这是给修复提示写测试的方法，也是给校验器写测试的方法。

`tests/test_markdown.py` 走幸福路径：发射后错误列表为空，且 `index.md` 以 `---` 开头。
幸福路径测试很短。
你应当再为每一种错误模板补一条。
短测试保护地板。
逐项测试保护法律的措辞。
措辞变了，修复提示就变了。

---

## 5d.4 `MdWebCliAdapter`：子进程、超时、PATH

`MdWebCliAdapter` 实现 `ISiteGenerator`。
端口只问：从源目录生成 HTML 到输出目录，返回输出路径。
它不问主题 DSL，不问 .NET 版本，不问 MDWeb 内部如何解析 front matter。
那些都是外部程序的事。

### 5d.4.1 解析二进制的顺序

```python
def _resolve_cli(self) -> Path:
    configured = Path(self._settings.cli_path)
    if configured.exists():
        return configured
    which = shutil.which(str(configured))
    if which:
        return Path(which)
    raise FileNotFoundError(
        "MDWeb CLI not found at "
        f"'{configured}'. Set a repo-relative path in config/local.yaml "
        "(see config/local.yaml.example), put `mdweb` on PATH, or set "
        "LIGHTDOCBOT_MDWEB_CLI."
    )
```

先看配置路径是否已经指向一个存在的文件。
`local.yaml` 里的 `../MDWeb/.../mdweb` 会在加载设置时被解析成绝对路径，因此 `exists()` 常在这一步成功。
若配置只是裸名 `mdweb`，`exists()` 为假，然后走 `PATH`。
都失败则抛错，并且错误文本告诉操作者三扇门：`local.yaml`、PATH、环境变量。

请把错误文本写得像给疲惫的同事看的。
「file not found」不够。
「去哪改」才够。

### 5d.4.2 命令行形状

```python
command = [
    str(cli),
    "--source", str(source_dir.resolve()),
    "--output", str(output_dir.resolve()),
    "--title", site_title,
]
```

源与输出都 `resolve()` 成绝对路径。
子进程的工作目录不一定是仓库根。
相对路径在子进程里会漂。
绝对路径是跨进程边界的礼貌。

主题路径若配置了且文件存在，追加 `--theme`。
页脚若非空，追加 `--footer`。
不存在的主题被安静跳过，而不是让整次 HTML 失败。
这是一处产品判断：缺主题仍应能出默认 HTML。
缺二进制则不能。

### 5d.4.3 一百二十秒的超时

```python
completed = subprocess.run(
    command,
    capture_output=True,
    text=True,
    check=False,
    timeout=120,
)
```

`TimeoutExpired` 变成带时长和命令文本的 `RuntimeError`。
非零退出带上 stderr。
`check=False` 是为了自己格式化错误，而不是让 `CalledProcessError` 带着原始字节去吓人。

在你第一次 shell out 时就给每个外部工具加超时。
昨天的「通常很快返回」会变成明天永远占着文档任务的卡住 worker。
文档流水线若在 CI 里跑，卡住等于整条管道阻塞。
超时是礼貌，也是隔离。

### 5d.4.4 为什么是子进程而不是 import

MDWeb 可以是另一个语言的程序。
仓库注释里的示例路径指向 `MDWeb.Cli` 的 .NET 构建产物。
把生成器链进 Python 进程，意味着你要在文档智能体的环境里解决另一套运行时。
子进程让两个工具各自升级。
代价是 PATH、绝对路径、超时、退出码。
这些代价被关在适配器里。
规划器和提示词不知道它们。

HTML 生成仍可跳过。
当 MDWeb 不可用时，仅 Markdown 的运行仍是成功的教学与 CI 产物。
`tests/test_mdweb_adapter.py` 在二进制不存在时 `pytest.skip`。
测试套件不因为某台笔记本没装 MDWeb 而全红。
可选能力不绑架 CI。
这句话在 DeepAgents 章出现过。
在这里它再次出现，因为 HTML 与 deep 写作一样，都是可缺席的边缘。

### 5d.4.5 跳过 HTML 时适配器根本不被需要

`PipelineNodes.render_html` 若看到 `request.skip_html`，直接把 `html_dir` 设为 `None`。
适配器的 `generate` 不会被调用。
因此你可以在没有 MDWeb 的容器里跑文档任务。
端口仍然存在。
实现可以缺席。
缺席靠请求上的开关，而不是靠把适配器从组合根里删掉。

---

## 5d.5 配置分层：可移植默认值与机器本地覆盖

配置在 `load_settings` 内按刻意分层加载。
顺序本身就是架构。

### 5d.5.1 `AppSettings` 是圆心能谈论的旋钮

`core/models/config.py` 用 Pydantic 描述旋钮：LLM 端点、MDWeb、扫描扩展名、输出目录、写作者模式。
这些旋钮有领域含义。
加载 YAML 的过程才是基础设施。
含义与加载分开，圆心才能谈论 `writer_mode` 而不谈论磁盘。

```python
class MdWebSettings(BaseModel):
    cli_path: Path = Path("mdweb")
    theme_path: Path | None = None
    site_title: str = "API Reference"
    footer: str | None = "<p>Generated by LightDocBot</p>"
```

默认 `cli_path` 是裸名 `mdweb`。
它不是某位作者家目录里的绝对路径。
这是可移植性的第一颗钉子。

### 5d.5.2 `project_root` 怎样找仓库根

```python
def project_root() -> Path:
    here = Path(__file__).resolve()
    candidate = here.parents[3]
    if (candidate / "pyproject.toml").is_file():
        return candidate
    cwd = Path.cwd()
    if (cwd / "pyproject.toml").is_file():
        return cwd
    return candidate
```

`config_loader.py` 住在 `src/lightdocbot/infrastructure/`。
向上三代到达仓库根。
用 `pyproject.toml` 当路标，而不是用「我猜现在的工作目录就是根」。
路标失败时再退回 cwd。
测试夹具 `repo_root` 与这个函数应对上。
`tests/test_config_loader.py` 断言 `project_root() == repo_root`。

若你把包安装到 site-packages，`parents[3]` 可能不再指向你的 git 仓库。
那时 cwd 后备开始重要。
可编辑安装（`pip install -e .`）是教学仓库的幸福路径。
幸福路径应写进教程，而不应假装任何安装布局都神奇地认识 `config/default.yaml`。

### 5d.5.3 深合并

```python
def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = dict(base)
    for key, value in overlay.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged
```

`local.yaml` 只覆盖 `llm.local.model` 时，不应把整个 `llm` 树换成只剩一个键。
深合并让局部覆盖成为可能。
浅更新会抹掉 `temperature`、`max_tokens`、云端端点。
抹掉之后，操作者会以为自己「只改了模型 id」，实际上把默认温度一起弄丢了。

请写测试覆盖「只改一个叶子」。
配置测试看起来无聊。
配置事故看起来像模型坏了。
无聊的测试能阻止那种鬼。

### 5d.5.4 合并顺序：后来者获胜，但文件之间 local 最后

注释把顺序写死了：

```text
default.yaml → 可选 --config → local.yaml → 环境变量
```

`local.yaml` 在文件之间最后合并，这样共享的 `--config` 不能压过某台笔记本上的 MDWeb 路径。
环境变量再往后，好让 CI 注入密钥和机器路径，而不把密钥写进任何 YAML。

若你把顺序改成 default 最后，操作者会追幽灵：以为本地模型 URL 已生效，进程却连向别处。
顺序是架构。
把它写进函数文档字符串，也写进本章，也写进 `default.yaml` 顶部注释。
三处说同一句话，比一处「优雅得看不懂」的代码更有用。

### 5d.5.5 路径解析：绝对、相对、裸名

```python
def _resolve_path(value: Path | str | None, *, root: Path) -> Path | None:
    if value is None:
        return None
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    if path.parent == Path(".") and path.suffix == "" and "/" not in str(value) and "\\" not in str(value):
        return path
    return (root / path).resolve()
```

绝对路径保持绝对。
`~/...` 先 `expanduser`。
裸名 `mdweb` 不解析，好让适配器去搜 PATH。
带斜杠的相对路径相对项目根 `resolve`。
因此 `../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb` 变成绝对路径，且不依赖启动进程时的 cwd。

这三条规则必须分开讲。
初学者常把它们揉成「配置里的路径都是字符串」。
字符串有三种命运。
命运选错，症状是 `FileNotFoundError`，看起来像没安装 MDWeb。
其实是相对路径相对错了根。

输出目录同样被解析。
`docs_out/markdown` 变成仓库下的绝对路径。
任务请求里的 `markdown_dir` 若由 CLI 传入，则在入口处 `resolve`，不必再走这份配置解析。
两套解析，一个目标：子进程与写盘看到的都是绝对路径。

### 5d.5.6 环境覆盖与空密钥

```python
if os.environ.get("LIGHTDOCBOT_LLM_BASE_URL"):
    local["base_url"] = os.environ["LIGHTDOCBOT_LLM_BASE_URL"]
if os.environ.get("LIGHTDOCBOT_LLM_MODEL"):
    local["model"] = os.environ["LIGHTDOCBOT_LLM_MODEL"]
if os.environ.get("LIGHTDOCBOT_MDWEB_CLI"):
    mdweb["cli_path"] = os.environ["LIGHTDOCBOT_MDWEB_CLI"]
if os.environ.get("LIGHTDOCBOT_MDWEB_THEME"):
    mdweb["theme_path"] = os.environ["LIGHTDOCBOT_MDWEB_THEME"]
```

名单很短。
短是优点。
每个环境变量都应在文档里出现。
不要提供一个能覆盖任意 YAML 叶子的通用 `LIGHTDOCBOT_OVERRIDE_JSON`。
通用覆盖会变成第二份配置语言。

空字符串密钥被清成 `None`，好让真正的密钥来自 `api_key_env` 指出的那个环境变量。
YAML 里写 `api_key: ""` 不应被当成合法密钥。
本地 llama.cpp 常常根本不校验密钥。
云端会。
两端共用同一套「空即无」的礼貌。

`load_dotenv(root / ".env", override=False)` 从项目根加载，且不覆盖已经在 shell 里导出的变量。
CI 导出的值赢。
笔记本 `.env` 填补。
这个方向不要反。

### 5d.5.7 `default.yaml` 里有什么，以及为什么那样写

打开 `config/default.yaml`。
本地 URL 是 `http://127.0.0.1:8080/v1`。
模型 id 是占位符 `local-model`。
`api_key` 是 `null`。
`cli_path` 是 `mdweb`。
输出目录是仓库内相对路径。
`writer_mode` 是 `compact`。
扫描排除 `__pycache__`、`.venv`、`node_modules`、`bin`、`obj` 等噪声。

每一条都在说：这份文件可以进 git。
进 git 的文件里不应出现某个人的家目录，不应出现真实密钥，不应出现只在一台机器上才存在的 Debug 构建路径。

`config/local.yaml.example` 演示机器本地该怎么写：真实模型 id、`disable_thinking: true`、相对的 MDWeb 路径。
示例文件同样禁止 `/Users/`。
`tests/test_config_loader.py` 守卫这件事。

```python
def test_default_config_has_no_absolute_user_paths(repo_root: Path) -> None:
    text = (repo_root / "config" / "default.yaml").read_text(encoding="utf-8")
    assert "/Users/" not in text
    assert "Desktop/" not in text
    assert "api_key: local-unused" not in text
```

测试读的是文件文本，不是解析后的设置。
因为泄漏发生在文本里。
解析之后绝对路径可以合法存在。
那是运行时。
运行时不是 git。

### 5d.5.8 gitignore 是配置架构的一部分

`.gitignore` 含 `config/local.yaml`、`config/*.local.yaml`、`.env`。
没有这几行，再好的示例文件也会在第一次 `git add -A` 时被出卖。
约定与测试与忽略名单，三道闸。
只靠约定，迟早有人把密钥推进 PR。

运行时解析后可以存在绝对路径。
它们不得作为策略进入仓库。
把这句话贴在 `default.yaml` 顶部。
LightDocBot 已经这样做了。

---

## 5d.6 隐私规则：文档智能体特别容易泄漏

文档智能体读取私有源码树。
它的配置还指向模型服务和本机工具。
泄漏有三条常见河床。

第一，YAML 里的绝对家目录。
第二，YAML 里的 API 密钥。
第三，生成的 Markdown 里回声了本机路径。

前两条由加载器、示例和测试共同看守。
第三条要小心：`ApiFunction.source_path` 可能是绝对路径。
确定性发射器目前不把 `source_path` 写进页面正文，这是好事。
若你日后加「在 GitHub 上查看源码」链接，请用仓库内相对路径，不要用家目录绝对路径。
校验器不检查这件事。
法律尚未覆盖的地方，要靠发射器自觉。

下面是反面教材，只存在于本章。

```yaml
# book_examples/bad.local.yaml
# 反面教材：不要把这样的文件提交进 git。
llm:
  local:
    api_key: "<DO_NOT_COMMIT_REAL_KEY>"
    model: "<HOME>/models/qwen.gguf"   # 绝对路径：错误示范
mdweb:
  cli_path: "<HOME>/Desktop/MDWeb/mdweb"  # 绝对路径：错误示范
```

对照 `local.yaml.example`：密钥是 `null`，模型是占位 id，路径是 `../MDWeb/...`。
对照是课堂。
把两份 YAML 并排打出来，比讲十分钟「注意隐私」更有用。

---

## 5d.7 CLI 保持薄，配置保持分层

第 5b 章讲过 Typer 入口。
这里只强调它与配置的接缝。
`generate` 接受可选 `--config`。
它把它交给 `build_container(config)`。
`build_container` 调用 `load_settings(config_path)`。
命令行不自己读 YAML，不自己深合并，不自己解析 MDWeb 路径。

这让 HTTP 入口可以共用同一加载器。
也让测试可以在临时目录里构造设置对象，而不通过 CLI。
薄 CLI 不是审美。
薄 CLI 是为了不出现第二套配置语言。

请求上的 `--markdown-dir` 覆盖输出位置，但不改 YAML 文件。
一次性覆盖走 `DocJobRequest`。
长期覆盖走 `local.yaml` 或环境变量。
三种寿命的配置不要塞进同一个文件。

---

## 5d.8 从 python_toy 走到 HTML 的最小实验室

当 MDWeb 在 PATH 上或 `local.yaml` 指向真实二进制时，你可以在测试之外亲手走一遍。

```python
"""book_examples/mdweb_lab.py
Markdown 先合法，HTML 才值得生成。"""

from pathlib import Path

from lightdocbot.core.models.config import MdWebSettings
from lightdocbot.infrastructure.config_loader import load_settings
from lightdocbot.infrastructure.mdweb.cli_adapter import MdWebCliAdapter
from lightdocbot.infrastructure.markdown.site_builder import MarkdownSiteBuilder
from lightdocbot.infrastructure.markdown.validator import MarkdownSiteValidator
from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.infrastructure.parsing.parser_registry import ParserRegistry
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


def lab(toy: Path, tmp: Path) -> Path:
    settings = load_settings()
    scan = ProjectScanner().scan(toy)
    model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
    plan = PagePlanner().plan(model, site_title="Python Toy API")
    md_dir = tmp / "md"
    html_dir = tmp / "html"
    MarkdownSiteBuilder().emit_deterministic(model, plan, md_dir)
    errors = MarkdownSiteValidator().validate(md_dir, plan)
    if errors:
        raise RuntimeError(errors)
    adapter = MdWebCliAdapter(
        MdWebSettings(
            cli_path=settings.mdweb.cli_path,
            theme_path=settings.mdweb.theme_path,
            site_title="Python Toy API",
            footer=settings.mdweb.footer,
        )
    )
    return adapter.generate(md_dir, html_dir, title="Python Toy API")
```

请注意校验发生在 `generate` 之前。
顺序不要反。
先生成 HTML 再发现 `index.md` 没有标题，你已经在调试两层产物。
先让 Markdown 合法，HTML 只是投影。
投影错了，回到 Markdown。
Markdown 错了，回到规划器或发射器。
模型还没出场。
这正是实验室的意义。

`tests/test_mdweb_adapter.py` 几乎就是这份实验室的正式版。
它还断言输出目录里出现了 `index.html` 或任意 `.html`。
断言宽松，是因为 MDWeb 的具体文件布局属于外部工具。
智能体测试不应锁死外部工具的主题版本。
锁死交换格式即可。

---

## 5d.9 常见事故与该怪哪一层

事故：`MDWeb CLI not found`。
先看 `local.yaml` 的 `cli_path` 是否相对仓库根。
再看 PATH。
再看 `LIGHTDOCBOT_MDWEB_CLI`。
不要先重装 Python 包。

事故：HTML 主题没变。
适配器在主题路径不存在时安静跳过。
检查解析后的绝对路径，而不是检查 YAML 里的相对字符串。

事故：CI 连错模型。
检查合并顺序。
CI 应使用环境变量或独立 `--config`，不要依赖某开发者的 `local.yaml`。
`local.yaml` 根本不应出现在 CI 镜像里。

事故：提交里出现 `/Users/`。
看测试是否红了。
若没红，把新文件加入守卫。
守卫名单应包括 `default.yaml` 与所有 `*.example`。

事故：Markdown 合法，HTML 导航缺页。
那可能是 MDWeb 对链接形状的额外要求。
先在浏览器里打开生成的 HTML，再决定是改发射器还是改主题。
不要先改提示词。
提示词不生成 HTML。

事故：超时。
120 秒对玩具样本过长，对巨大站点可能过短。
超时值目前写死在适配器里。
若你要让它可配置，加在 `MdWebSettings`，不要让流水线节点去抓 `subprocess`。

---

## 5d.10 从零搭建时的配置清单

第一天就创建 `config/default.yaml`，并保证它可提交。
第一天就 gitignore `local.yaml` 与 `.env`。
第一天就写一条测试：默认文件不含家目录。
第一天就决定交换格式的三项法律：front matter、标题、相对 `.md` 链接。
第一天就给外部生成器加超时。
主题、页脚、云端密钥都可以第二天再加。

不要第一天就做「智能配置发现」：自动在家目录搜模型文件、自动下载主题。
发现会把绝对路径写进状态，状态会写进日志，日志会进 CI 产物。
显式的相对路径更丑，也更安全。

---

## 5d.11 读完本章你应能做到什么

你应能在纸上写出合并顺序。
你应能解释裸名 `mdweb` 为什么不被 `resolve` 成 `./mdweb`。
你应能指出发射器与校验器共享的三项法律。
你应能说明为什么 HTML 失败不应否定 Markdown 产物。
你应能列出至少三条隐私规则，并且指出哪条测试在守卫它们。
你应能不启动 LLM，就把 `python_toy` 变成一份通过校验的 Markdown 站点。

自检：合上书，写出 `load_settings` 的四层。
答案是 default、可选 `--config`、local、环境变量。
再写出校验器的六种抱怨。
抱怨里必须出现路径。

当你能解释为何在 HTML 之前校验 Markdown、为何 MDWeb 是子进程、为何需要 `local.yaml`、以及为何 CLI 保持薄时，你就完成了第二部分。
第三部分回到设计：模式目录、喂养 `ApiModel` 的解析器机制，以及在 `samples/python_toy` 上的完整生成走读。
交换格式已经稳定。
配置卫生已经有闸。
现在可以谈模式，而不把模式当成装饰。

---

## 5d.12 包导出与 HTTP 上的配置摘要

`infrastructure/markdown/__init__.py` 只导出发射器与校验器两个类。
`infrastructure/mdweb/__init__.py` 只导出 `MdWebCliAdapter`。
短名单提醒你：站点构建不是「markdown 包里的一堆助手」，而是两个端口实现。
应用层应依赖端口，组合根才 import 这些具体类。

HTTP 的 `/config` 摘要在 `api/schemas.py` 的 `ConfigSummaryResponse` 里只暴露模式、两个 base URL、MDWeb CLI 路径和两个输出目录。
它不暴露 `api_key`。
脱敏是配置卫生在外缘的投影。
若你日后把 `local.yaml` 的绝对路径填进摘要，请确认那条路由不会进公共日志。
路径泄漏与密钥泄漏是两条河，都不要挖到公路边上。

```python
# 来自 src/lightdocbot/api/schemas.py
class ConfigSummaryResponse(BaseModel):
    llm_mode: LlmMode
    local_base_url: str
    cloud_base_url: str
    mdweb_cli_path: str
    markdown_dir: str
    html_dir: str
```

字段少，是优点。
操作者能回答「我连的是哪台模型服务器、HTML 会写到哪」。
操作者不能从这份 JSON 里复制出云端密钥。
那正是薄摘要该做的事。

---

## 5d.13 页脚、主题与「安静跳过」

`MdWebSettings.footer` 默认是一段 HTML 片段：`<p>Generated by LightDocBot</p>`。
适配器仅在 footer 非空时追加 `--footer`。
主题仅在路径存在时追加 `--theme`。
两处都允许缺席。
缺席与失败不同。
缺二进制是失败。
缺主题是降级到生成器默认外观。

安静跳过必须打日志才算礼貌。
当前主题跳过没有单独的 warning。
这是一处可以在 fork 里加一声的缝。
没有日志时，操作者会以为 YAML 已生效。
以为是配置事故的经典心理。
有日志，事故变成「文件不存在，用了默认主题」。

页脚是发布物上的署名，不是交换格式的法律。
校验器不读页脚。
不要把法律写进页脚。
法律写在 Markdown 与校验器里。

读完页脚这一节，回头看 `default.yaml` 里的 `footer` 键。
它是可提交的署名，不是某台机器的绝对路径。
署名可以进 git。
路径与密钥不能。
这一对「能进 / 不能进」，就是配置卫生的最后一道口令。
