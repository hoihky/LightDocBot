---
title: API 文档如何生成
order: 11
---

# 第 8 章 — API 文档如何生成

本章是垂直切片。
前面各章分别讲端口、图、写作者、解析器。
这里把它们放进同一次任务里，看它们如何交接。
请把 `samples/python_toy` 开在编辑器旁边。
若环境允许，边读边跑命令。
目标不是背流程图，而是内化一条绿地智能体也能重复的施工顺序：
先结构，再散文，最后站点皮肤。

走读故意写得很长。
每一步都点名一个文件、一个对象、一次你可以亲手做的检查。
若你跳到「直接 generate」，`index.md` 空了你不知道该怪哪一层。
若你把步骤走完一遍，以后排障会以分钟计，而不是以猜提示词计。

命令先记在嘴边，当作本章实验课的签到：

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir /tmp/lightdocbot-toy-md \
  --skip-html --skip-llm \
  --name python_toy \
  --title "Python Toy API"
```

绿了，再谈模型与 HTML。
红了，停在扫描、解析与发射，不要打开提示词。
提示词修不好空站点地图。
站点地图修不好空符号表。
符号表修不好扫错的树。

---

## 8.1 生成契约：一段话钉死

一次文档任务是一份 `DocJobRequest`。
请求里写源码根、可选输出目录、标题、LLM 模式、跳过开关。
编排器把它变成一份 `DocJobResult`。
结果里写状态、产物目录、计数、错误列表。
两份对象之间，系统扫描、解析、合并 `ApiModel`、规划 `PagePlan`、发射确定性 Markdown、可选地用 compact 或 deep 写作者润色、校验、可选地用 MDWeb 渲 HTML、最后 finalize。

这句话里没有任何概念步骤是「可有可无」的。
开关只跳过润色或 HTML。
开关不跳过结构。
结构是地板。
散文是地板上的地毯。
HTML 是地毯的照片。
照片丢了可以再拍。
地板塌了，再漂亮的句子也是负债。

打开 `core/models/job.py`。
请求与结果长这样：

```python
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

`job_id` 是 UUID。
当前没有任务存储，它仍有用：对照日志与终端表。
`status` 成功或失败。
失败时 CLI 退出码为 1。
HTTP 仍可能返回 200 加失败体，那是另一入口的契约，不要和 CLI 混谈。
`errors` 是人话列表。
人话必须能被修复智能体读懂。
本章后半会反复回到这一点。

`main.py` 的 `generate` 命令几乎是把选项原样填进请求：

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
result = container.orchestrator.run(request)
```

Typer 负责「源必须存在且是目录」。
编排器负责「跑完之后发生了什么」。
HTTP 入口同样构造 `DocJobRequest`。
三个入口，一个动词：`run`。
生成章要你看见：文档不是 CLI 特有的魔术，而是一次任务对象的生命周期。

---

## 8.2 从 `ApiModel` 到 `PagePlan`

`PagePlanner.plan` 接受已经合并好的 `ApiModel`，返回 `PagePlan`。
它不碰磁盘。
不调用 LLM。
不读源码。
它只读模块列表、语言列表、类型列表。
规划是纯函数味道的构建器：累加 `PlannedPage`，递增 `order`，交还计划。

打开 `application/services/page_planner.py`。
主循环的骨架如下：

```python
def plan(self, api_model: ApiModel, site_title: str | None = None) -> PagePlan:
    title = site_title or f"{api_model.project_name} API Reference"
    pages: list[PlannedPage] = []
    order = 0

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
    order += 1
    # 随后：每种语言一页，每个模块一页，每个类型一页
    return PagePlan(pages=pages, site_title=title)
```

第一页永远是根索引。
`page_id` 为 `index`。
`kind` 为 `INDEX`。
`relative_path` 为 `index.md`。
`order` 为 0。
`outline` 为 Overview、Languages、Modules。
标题优先用传入的 `site_title`。
缺省则 `f"{api_model.project_name} API Reference"`。
CLI `--title "Python Toy API"` 会走到这里。
若 CLI 也不传，图节点用 `request.site_title or self._settings.mdweb.site_title`。
设置缺省是 `"API Reference"`。
测试经常显式传入 `"Python Toy API"`，为的是断言稳定。

然后按 `api_model.languages` 循环，不是按 `{m.language for m in modules}` 去重。
扫到但解析失败的语言，仍可能得到一张空的语言索引。
模块用 `m.language is language` 过滤。
空语言页只要有 front matter 和标题，校验仍可通过。
发射器会提供这两样。

每种语言一页：`python/index.md`。
`kind` 为 `LANGUAGE`。
`page_id` 为 `lang:python`。
标题是 `f"{language.value.title()} API"`，于是 Python 变成 `Python API`。

每个模块一页：`{language}/{slug}/index.md`。
slug 来自 `_safe_slug(module.qualified_name)`。
`page_id` 为 `module:{qualified_name}`。
`outline` 为 Types、Functions。
`symbol_refs` 记下模块限定名。

每个类型一页：`{language}/{slug}/types/{api_type.name}.md`。
注意文件名用短名 `api_type.name`，不是完整限定名。
`page_id` 为 `type:{qualified_name}`。
`outline` 为 Summary、Properties、Members。
`symbol_refs` 记下类型限定名。
`order` 全程递增，绝不事后按标题排序。
MDWeb 导航吃 YAML 里的 `order:`。
按标题排序会把站点洗牌。

规划必须确定，因为站点地图不是创作行为。
若允许模型发明页面，链接每次运行都会漂移。
校验器会与计划打架。
修复会变成迷宫。
让模型在已规划的格子里写句子。
不要让模型决定格子有几间。

slug 共享不是装饰。
规划器写出的路径，发射器必须原样使用。
两边编码不一致，校验器报缺失文件，修复智能体在错误路径上写文件。
`_safe_slug` 的替换规则：

```python
def _safe_slug(value: str) -> str:
    return (
        value.replace("::", ".")
        .replace("/", ".")
        .replace("\\", ".")
        .replace(" ", "_")
    )
```

C++ 的 `lightdocbot::samples` 变成 `lightdocbot.samples`。
Python 限定名本来就用点，几乎原样通过。
空格变成下划线。
斜杠变成点，避免路径穿越。
这个函数在 `PagePlanner` 与 `MarkdownSiteBuilder` 上各有一份。
把重复当成配对不变量，而不是待办的 DRY 作业。
改一份必须改另一份，并且立刻跑 `test_deterministic_markdown_validates`。

类型文件名用短名，同一模块里两个同名类型会覆盖。
Python 很少出现这种情况。
若你以后要文档化内部类，必须同时改规划器与发射器的编码。
不要只改一边。
不要靠模型给文件改名。
模型一改名，计划与磁盘分裂。

`page_id` 是稳定键。
`PagePlan.by_id` 按它查找。
当前工具并不走 `by_id`，它们把页面列表打成 JSON。
id 存在，是为了将来的修复工具能点名一页而不依赖路径。
现在就把 id 填对。
填对几乎零成本。
填错将来要迁数据。

对 `python_toy`，你至少应看到这些相对路径：

- `index.md`
- `python/index.md`
- `python/<slug-of-python_toy.calculator>/index.md`
- `python/<slug-of-python_toy.calculator.ops>/index.md`
- `python/<slug-of-python_toy.calculator.ops>/types/Calculator.md`

模块 slug 取决于 Python 路径启发式得到的限定名。
第 7 章把限定名钉在纸上了。
用那张纸对照路径。
`python_toy.calculator.ops` 的 slug 仍是带点的限定名，不是短词 `ops`。
初学者常以为文件夹会叫 `ops`。
不会。
文件夹跟符号走，不跟文件名走。

---

## 8.3 不要忽略的 `PlannedPage` 字段

`core/models/pages.py` 里的 `PlannedPage` 是站点地图的一行：

```python
class PlannedPage(BaseModel):
    page_id: str
    kind: PageKind
    title: str
    relative_path: str
    order: int = 0
    language: Language | None = None
    module_qualified_name: str | None = None
    type_qualified_name: str | None = None
    outline: list[str] = Field(default_factory=list)
    symbol_refs: list[str] = Field(default_factory=list)
```

`order` 会变成 YAML 的 `order:`。
根是 0。
其余递增。
这是导航顺序的唯一真相来源。
发射器不重新排序。
校验器不重新排序。
MDWeb 按 front matter 排序。
你在规划器里决定读者先看见什么。

`module_qualified_name` 与 `type_qualified_name` 是发射器与 compact 写作者查找符号的钥匙。
字符串必须与 `ApiModule.qualified_name`、`ApiType.qualified_name` 完全一致。
差一个连字符或下划线就找不到。
找不到时，发射器写 `_Module not found._` 或 `_Type not found._`。
compact 写作者把事实块写成 `(none)`。
永远不要在规划器里「美化」限定名。
美化是破坏查找的最快方法。

`symbol_refs` 目前列出本页绑定的模块或类型限定名。
deep 工具并不读这个字段，它们有 `get_symbol`。
字段是钩子：将来「这一页属于哪些符号」的工具会用它。
现在就填满。
空列表看起来像「这一页没有符号」，对索引页或许成立，对模块页不成立。

`outline` 描述本页打算有的标题形状。
根是 Overview、Languages、Modules。
模块是 Types、Functions。
类型是 Summary、Properties、Members。
compact 与 deep 可以在这个形状里润色措辞。
它们不该私自发明第二套信息架构。
脚手架发射器会把 outline 写成列表。
生产路径的确定性发射器按 kind 写真实内容，不一定逐字复述 outline 英文字符串。
outline 是意图，不是校验器检查的标题白名单。
今天的校验器不读 outline。
它只要求有 `# ` 标题。
不要把「校验通过」理解成「outline 被遵守」。

`PagePlan` 本身很小：

```python
class PagePlan(BaseModel):
    pages: list[PlannedPage] = Field(default_factory=list)
    site_title: str = "API Reference"

    def by_id(self, page_id: str) -> PlannedPage | None:
        for page in self.pages:
            if page.page_id == page_id:
                return page
        return None
```

线性查找够用。
玩具样本只有几页。
中等仓库也很少到需要字典索引的程度。
若你加索引，记得 `page_id` 必须唯一。
当前编码规则保证唯一：`index`、`lang:...`、`module:...`、`type:...`。
自己发明新 kind 时，先保证 id 不撞。

---

## 8.4 确定性 Markdown 基线

`MarkdownSiteBuilder.emit_deterministic` 为计划中的每一页写文件。
Front matter 含 `title` 与 `order`。
正文含标题、签名、参数表、可用时的返回说明、解析器收割的文档字符串。
相对 `.md` 链接把索引连到模块与类型。

这份基线就是 `--skip-llm` 时的文档产品。
它也是 compact 与 deep 润色的底稿。
`DocumentationWriterAgent.write_site` 永远先发射它：

```python
# Always emit a deterministic baseline so the pipeline works offline.
self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)

if not use_llm:
    logger.info("Skipping LLM writer; deterministic Markdown only.")
    return False
```

无论 `use_llm` 真假。
无论 `writer_mode` 是 compact 还是 deep。
离线路径与在线路径共享地板。
若你在自己的智能体里只实现一种写作能力，实现这一种。
离线有用，是文档系统与「VPN 一断就死的演示」之间的差别。

端口给出发射的三个动词：

```python
class IMarkdownEmitter(ABC):
    def emit_scaffold(self, plan: PagePlan, output_dir: Path) -> list[Path]: ...
    def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path: ...
    def emit_deterministic(self, api_model: ApiModel, plan: PagePlan, output_dir: Path) -> list[Path]: ...
```

`write_page` 是原子原语。
它创建父目录，以 UTF-8 写入，返回 `Path`。
compact 写作者、deep 的 `write_page` 工具、脚手架、确定性发射，全部经过它。
这样才只有一种编码、一种路径政策。

```python
def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path:
    target = output_dir / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target
```

没有谁应该 `open(markdown_dir / "extra.md")` 私自加页。
计划外的文件校验器不会检查，也不会出现在契约导航里。
幽灵页对 MDWeb 可能可见，对计划不可见。
禁止幽灵页。
新页必须先进入规划器。

`emit_scaffold` 写占位：front matter、标题、`_This page will be filled by LightDocBot._`，外加 outline 列表。
生产路径不用脚手架。
确定性发射填真实内容。
脚手架留给实验，以及将来可能的「先规划、后填充」模式。
读测试时不要把两者弄混：
`test_deterministic_markdown_validates` 调用的是 `emit_deterministic`。

Front matter 助手没有 YAML 库：

```python
def _front_matter(title: str, order: int) -> str:
    return f"---\ntitle: {title}\norder: {order}\n---\n\n"
```

标题里若有冒号，严格 YAML 解析器可能困惑。
玩具标题没有冒号。
若你文档化一个名叫 `Foo: Bar` 的类型，你会想加引号。
今天的构建器不加引号。
知道这个边界，比假装 YAML 很完整更有用。

### 8.4.1 索引页怎么渲染

对 `PageKind.INDEX`，发射器写一级标题、一句含项目名的介绍、Languages 列表、Modules 列表。
语言链接是 `./{language.value}/index.md`。
模块链接是 `./{language}/{slug}/index.md`。

```python
if page.kind is PageKind.INDEX:
    lines = [
        f"# {page.title}",
        "",
        f"API reference for **{api_model.project_name}**.",
        "",
        "## Languages",
        "",
    ]
    for language in api_model.languages:
        lines.append(f"- [{language.value}](./{language.value}/index.md)")
    # ... Modules 列表使用 language + slug ...
```

对 `python_toy` 且 `project_name="python_toy"`，你应看到指向 `./python/index.md` 的链接，以及指向 `ops.py` 所属模块 slug 的链接。
`__init__.py` 若解析成第二个模块，索引里会有第二颗子弹。
那不是规划器 bug。
那是包就是模块。

### 8.4.2 语言索引怎么渲染

对 `PageKind.LANGUAGE`，发射器写 `# Python API`（枚举值 title case），然后该语言每个模块一颗子弹。
链接是 `./{slug}/index.md`，相对语言目录，不是相对站点根。
相对纪律让校验器解析链接时不必给语言页开特例。

从根索引点进语言页，再点进模块页，路径是一层一层钻下去的。
从模块页链到类型页，再用 `./types/Calculator.md`。
没有人从根索引直接用绝对磁盘路径去链类型。
模型若把链接改成指向站点根之外的绝对路径，校验器会当坏链或逃逸。
基线不会写出那种链接。
若你看见那种链接，那是润色破坏了地板。

### 8.4.3 模块页怎么渲染

`_format_module` 写模块名标题、语言、限定名、文档字符串、Types 列表、Functions 段。
Types 里每项链到 `./types/{name}.md`。
Functions 把每个自由函数内联成 `_format_function`。
在 `ops.py` 上，`add` 与 `divide` 出现在模块页，不出现在 `Calculator` 页。
这是初学者易混的一点：
同名 `add` 在模块里是自由函数，在类里是方法。
两份符号，两处文档。
解析器没有「合并同名」。
发射器也没有。

```python
def _format_module(module: ApiModule) -> str:
    parts = [f"# {module.name}", ""]
    parts.append(f"**Language:** `{module.language.value}`  ")
    parts.append(f"**Qualified name:** `{module.qualified_name}`")
    parts.append("")
    if module.doc:
        parts.extend([module.doc.strip(), ""])
    if module.types:
        parts.extend(["## Types", ""])
        for api_type in module.types:
            parts.append(f"- [{api_type.name}](./types/{api_type.name}.md)")
        parts.append("")
    if module.functions:
        parts.extend(["## Functions", ""])
        for func in module.functions:
            parts.append(_format_function(func))
    return "\n".join(parts).rstrip() + "\n"
```

`ops.py` 顶部的模块 docstring 是 `Arithmetic helpers for the Python toy sample.`
它会出现在模块页正文，不是出现在类型页。
`__init__.py` 的模块 docstring 是 `Tiny calculator package used as a LightDocBot sample.`
它会出现在另一个模块页。
两份 docstring 都来自 `ast.get_docstring`，不是来自模型。

### 8.4.4 类型页怎么渲染

`_format_type` 写 kind、限定名、文档字符串、基类、Properties 列表、Members 段。
属性是项目符号：名字、可选类型、可选文档。
方法得到完整的函数待遇，包括参数表。

```python
def _format_type(api_type: ApiType) -> str:
    parts = [f"# {api_type.name}", ""]
    parts.append(f"**Kind:** `{api_type.kind.value}`  ")
    parts.append(f"**Qualified name:** `{api_type.qualified_name}`")
    parts.append("")
    if api_type.doc:
        parts.extend([api_type.doc.strip(), ""])
    if api_type.bases:
        parts.append("**Bases:** " + ", ".join(f"`{b}`" for b in api_type.bases))
        parts.append("")
    if api_type.properties:
        parts.extend(["## Properties", ""])
        for prop in api_type.properties:
            type_bit = f": `{prop.type_name}`" if prop.type_name else ""
            doc_bit = f" — {prop.doc}" if prop.doc else ""
            parts.append(f"- `{prop.name}`{type_bit}{doc_bit}")
        parts.append("")
    if api_type.methods:
        parts.extend(["## Members", ""])
        for method in api_type.methods:
            parts.append(_format_function(method))
    return "\n".join(parts).rstrip() + "\n"
```

对 `Calculator`，你应看到：

- **Kind:** `class`
- **Qualified name:** `python_toy.calculator.ops.Calculator`
- 类 docstring：`Stateful calculator that tracks the last result.`
- Properties 里的 `value`
- Members 里的 `__init__`、`add`、`reset`

`value` 是属性子弹，不是带参数表的成员。
`__init__` 在模型里可能是构造器 kind，格式上仍按函数输出。
`reset` 若注解解析成功，会有 `**Returns:** `None``。
这些行不在，不要启用 LLM。
地板缺洞时，散文只能把洞盖上，或把洞说成设计。
两种都是假。

### 8.4.5 函数怎么渲染

```python
def _format_function(func: ApiFunction) -> str:
    parts = [f"### `{func.name}`", ""]
    if func.signature:
        parts.extend([f"```text\n{func.signature}\n```", ""])
    if func.doc:
        parts.extend([func.doc.strip(), ""])
    parts.extend(["**Parameters**", "", _format_params(func), ""])
    if func.return_type:
        parts.extend([f"**Returns:** `{func.return_type}`", ""])
    return "\n".join(parts)
```

参数表永远出现，即使内容是 `_None_`。
这种一致性比「没有参数就整段消失」更容易用眼睛校验。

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

签名放在 ` ```text ` 围栏里，不是 `python` 围栏。
因为 C# 与 C++ 的签名不是 Python。
compact 写作者被要求保持签名准确。
模型把围栏改成 `python` 通常仍是合法 Markdown。
模型改写签名本身，则不是。
`divide` 的 Raises 段作为普通文档字符串出现，不是结构化表格。
这是解析器诚实的延续：它收割了 `ast.get_docstring` 的全文，没有再解析 RST 字段。

找不到符号时渲染为 `_Module not found._` 或 `_Type not found._`。
若你在 skip-llm 运行里看见这两句，规划器与模型已经漂移。
不要请 LLM 发明缺失的类型。
先修查找键。

`tests/test_markdown.py` 是金路径：

```python
def test_deterministic_markdown_validates(python_toy: Path, tmp_path: Path) -> None:
    scan = ProjectScanner().scan(python_toy)
    api_model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
    plan = PagePlanner().plan(api_model, site_title="Python Toy API")
    out = tmp_path / "md"
    MarkdownSiteBuilder().emit_deterministic(api_model, plan, out)
    errors = MarkdownSiteValidator().validate(out, plan)
    assert errors == []
    assert (out / "index.md").is_file()
    text = (out / "index.md").read_text(encoding="utf-8")
    assert text.startswith("---")
    assert "title:" in text
```

把这一测试当作「基线合法」的定义。
改发射器后它必须绿。
改校验器后它必须绿。
改规划器路径后它必须绿。
它不启动 llama.cpp。
它不启动 MDWeb。
它只问：扫、析、划、写、校，这一条链是否闭合。

---

## 8.5 Compact 增强循环

Compact 模式实现于 `CompactPageWriter`。
它逐页走计划。
对每一页：读基线草稿，为相关符号构造 JSON 事实块，按 `max_context_chars` 截断，用一条短系统消息加一条人类消息调用聊天模型。
规范化去掉代码围栏，若模型丢掉 front matter 则补回，要求存在 `#` 标题，仅在内容变化时经发射器写回。

失败是局部的。
一页坏了记 warning，留下基线。
站点继续。
这是小本地模型仍然可行的原因：
有界上下文、无工具 schema、无多轮历史税、每一页下面都有确定性地板。

`DocumentationWriterAgent._write_compact` 把循环包起来：

```python
updated = writer.enrich_site(
    api_model=api_model,
    page_plan=page_plan,
    markdown_dir=markdown_dir,
)
logger.info("Compact writer finished (%d pages updated)", updated)
return updated > 0
```

整段 enrich 抛异常时，门面 warning 并返回 False，基线仍在。
返回值 `True` 只表示至少一页被更新。
不要把它理解成「每一页都完美」。
完美是校验器的事。

事实选择按 kind：

- 类型页：该类型的 JSON。
- 模块页：模块的瘦 JSON（嵌套类型的 methods 与 properties 各切到 8 个）以省 token。
- 语言页：限定名，一行一个。
- 索引页：`- {language}: {qualified_name}` 行。
- 其他：空字符串。

截断在 `limit - 20` 个字符后追加 `\n...[truncated]...`。
`AgentSettings` 里默认 `max_context_chars` 为 3500。
草稿在 `_build_prompt` 里用同一上限截。
大基线页加大 JSON 块，再加上聊天模板与补全预算（`max_tokens: 512`），仍可能撑破 4096 token 的模型。
若持续溢出，先降 `max_context_chars`，再谈野心。

人类提示形状固定：

```text
Improve this API reference page ({kind}: {title}).
Add a short summary where helpful. Keep links and front matter.

## Symbol facts
{context}

## Current Markdown
{draft}
```

系统消息同样短：

```python
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

`_normalize_output` 是模型跳不过的质量门。
空内容变成 `None`（不写盘）。
开头的 ` ```markdown ` 围栏被剥掉。
缺失的 front matter 从草稿复制，或按 `page.title` 与 `page.order` 合成。
缺失 `# ` 标题则整页拒绝。
确保末尾换行。

```python
if not content:
    return None
text = content.strip()
if text.startswith("```"):
    text = re.sub(r"^```(?:markdown|md)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text).strip()
if not _FRONT_MATTER_RE.search(text):
    match = _FRONT_MATTER_RE.search(draft)
    if match:
        text = match.group(0) + text.lstrip()
    else:
        text = f"---\ntitle: {page.title}\norder: {page.order}\n---\n\n{text}"
if "# " not in text:
    return None
return text if text.endswith("\n") else text + "\n"
```

规范化能补 front matter。
规范化不能补被删掉的方法。
所以基线必须在润色之前就含 `reset`。
模型删了 `reset`，门卫看不见，因为门卫不核对符号名单。
校验器也不核对符号名单。
符号完整性的守卫是解析器测试与你的眼睛。
眼睛要看 `Calculator.md`。

`_message_text` 读 `response.content`，可以是字符串或文本块列表。
若空，再看 `additional_kwargs` 里的 `reasoning_content` 或 `reasoning`。
这个回退存在，是因为某些本地思考模型把散文放进推理通道。
更好的修法是 `disable_thinking: true`，让补全落在 `content`。
回退是最后手段，不是产品策略。
不要把「偶尔能从 reasoning 里捞到字」当成部署方案。

`tests/test_compact_writer.py` 用 `_FakeProvider`。
假聊天模型返回一小页改进稿。
断言 `updated > 0`，且 `index.md` 含 `Improved summary`。
测试从不启动 llama.cpp。
你改规范化时，应当是这个测试红。
假对象长这样：

```python
class _FakeChat:
    def invoke(self, messages):
        return SimpleNamespace(
            content=(
                "---\ntitle: Fake\norder: 0\n---\n\n"
                "# Fake\n\nImproved summary for the API page.\n"
            ),
            additional_kwargs={},
        )
```

假对象不读草稿。
它每次都写同一页。
这对「循环会写盘」足够。
对「循环会保留签名」不够。
保留签名要靠真模型走读，或靠你以后写更严的假对象。
现在先接受这个粒度：写作逻辑与宿主分离。
分离之后，才能在没有 GPU 的 CI 里测循环。

模块页瘦身发生在喂给模型的副本上，不是磁盘上的 `ApiModel`，也不是基线页面：

```python
slim = module.model_copy(deep=True)
for api_type in slim.types:
    api_type.methods = api_type.methods[:8]
    api_type.properties = api_type.properties[:8]
```

基线仍有全部方法。
模型可能只「看见」前 8 个类型成员，但草稿里后面的方法仍在。
提示要求改善并保留。
风险是模型重写整页时丢掉截断区之外的方法。
`Calculator` 很小，截断从不触发。
真实痛苦在 8 个方法之后。
走读超大仓库时，抽查一个方法很多的类型页，diff 基线。
若成员消失，关 LLM 或跳过该页。
不要让演示仓库的小 Calculator 掩盖这个问题。

---

## 8.6 Deep 写入与修复是可选路径

Deep 模式构建 `DocumentationToolset`，用 `DOC_WRITER_SYSTEM_PROMPT` 创建 deep 或 react 智能体，再 invoke 一条写入指令。
指令要求智能体按计划页使用工具。
创建或 invoke 失败，写入路径降级到 compact。
修复模式把校验器错误字符串喂进修复指令。
Deep 修复失败则重新发射确定性页面。
Compact 修复则重新发射再重新增强。

宿主上下文装得下工具与历史时，才用 deep。
本地优先部署把 compact 当默认。
永远不要让 deep 成为唯一能产出文档的路径。
`config/default.yaml` 的 `writer_mode` 是 `compact`。
这不是谦虚，这是产品。

写入指令来自 `prompts.py`：

```python
f"Write API reference Markdown for project '{project_name}'.\n"
f"There are {page_count} planned pages under {markdown_dir}.\n"
"Use list_planned_pages, then for each page call get_symbol / list_modules "
"as needed and write_page with complete Markdown including front matter.\n"
"Start with index.md, then language indexes, modules, and types."
```

系统提示禁止发明 API，要求 YAML front matter、相对链接、准确签名。
第 6 条说：被要求修复时，只修损坏的部分。

```text
You are LightDocBot's API reference author.

Rules:
1. Keep YAML front matter with `title` and `order` at the top of every page.
2. Do not invent APIs. Only document symbols provided by the tools.
3. Prefer clear, concise technical prose.
4. Use relative `.md` links for internal navigation.
5. Preserve accurate signatures from the structured API model.
6. When asked to repair validation issues, fix only what is broken.
```

工具再列一遍，因为生成依赖它们：

- `list_modules` — 紧凑 JSON 清单
- `get_symbol` — 模块或类型 JSON，或 `{"error": ...}`
- `list_planned_pages` — 站点地图行
- `read_page` — 原始 Markdown，或 JSON 错误
- `write_page` — 经发射器写入，JSON `{"ok": true, "path": ...}`

智能体不能倾倒整个仓库。
不能跑 shell。
观察类工具对写入类工具是四比一。
这是有意的比例：先看，再写。

`read_page` 成功时返回原始 Markdown，失败时返回 JSON。
形状不对称，用起来别扭。
将来可以统一。
现在这份别扭提醒你：工具人体工学也是智能体质量的一部分。

Deep 仍然先发射确定性 Markdown。
智能体是在改善页面，不是在创造站点地图。
若它写了一个未经规划的路径，校验器不会要求那个文件存在，也不会删除它。
让智能体留在计划路径上。
指令说了要用 `list_planned_pages`。
模型偶尔不听话。
不听话的产物叫幽灵页。
幽灵页用 `ls` 能看见，用计划看不见。
看见就删，或下次 generate 覆盖工作目录。

`DocumentationWriterAgent._write_deep` 的降级很明确：

```python
try:
    agent = self._create_deep_agent(toolset)
except Exception as exc:
    logger.warning(
        "Could not create deep agent (%s); falling back to compact writer.",
        exc,
    )
    return self._write_compact(api_model, page_plan, markdown_dir)
```

`_create_deep_agent` 先试 `deepagents.create_deep_agent`，失败再试 `langgraph.prebuilt.create_react_agent`。
两层降级：库不可用降到 react，创建失败降到 compact。
日志会写 falling back。
请读日志。
不要以为配置了 deep 就一定跑了 deep。
4k 窗口的 0.8B 模型上，deep 常常在创建期就失败。
失败后 compact 再对每一页请求。
你以为 deep 跑了。
日志说没有。

修复指令只是把错误列表逐条加上减号：

```python
def build_repair_instruction(errors: list[str]) -> str:
    joined = "\n".join(f"- {error}" for error in errors)
    return (
        "Validation found issues in the Markdown site. "
        "Fix them using read_page and write_page.\n"
        f"Issues:\n{joined}"
    )
```

所以校验器口气就是修复提示词。
改校验器即改修复智能体的输入。
不必同时改 `prompts.py`，除非你要加前言。
这是有意的耦合：执法语言等于修复语言。
模糊失望不可修。
具体路径可修。

何时用 deep：你能解释工具循环装得下，并且第一次仍先对 python_toy，不要对百万行仓库。
何时用 compact：本地小模型、要可预测、默认 YAML。
README 若暗示更 agentic 总更好，请改 README。
生成章不推销智能体。
生成章推销地板。

---

## 8.7 校验规则与修复触发

`MarkdownSiteValidator` 检查：计划中每个相对路径在 Markdown 目录下存在、文件非空、YAML front matter 含 title、存在 Markdown 标题、相对 `.md` 链接能解析且不逃出站点根。
HTTP 与 mailto 忽略。
纯哈希链接忽略。
非 `.md` 链接忽略。

打开 `infrastructure/markdown/validator.py`。
目录不存在时立刻返回，不再逐页检查：

```python
def validate(self, markdown_dir: Path, plan: PagePlan) -> list[str]:
    errors: list[str] = []
    if not markdown_dir.is_dir():
        return [f"Markdown directory does not exist: {markdown_dir}"]
    for page in plan.pages:
        path = markdown_dir / page.relative_path
        if not path.is_file():
            errors.append(f"Missing planned page: {page.relative_path}")
            continue
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            errors.append(f"Empty page: {page.relative_path}")
            continue
        # front matter、标题、链接 ...
    return errors
```

有错误且写入尝试次数仍在 `max_write_retries` 内时，`validate_markdown` 节点请写作者修复，并在同一节点内再校验一次。
剩余错误进入 finalize，即使 HTML 已经生成，任务仍可能标为 `FAILED`。
严格的状态报告让质量同时出现在 CLI 退出码与 API JSON 里。

把校验器消息写成修复智能体要读它们的样子。
具体路径与缺失标题可行动。
模糊失望不可行动。
当前消息已经遵守这条：

- `Markdown directory does not exist: {path}`
- `Missing planned page: {relative_path}`
- `Empty page: {relative_path}`
- `Missing YAML front matter: {relative_path}`
- `Missing heading: {relative_path}`
- `Link escapes site root in {relative_path}: {target}`
- `Broken link in {relative_path}: {target}`

Front matter 检测用正则，要求 `---` 配对内部有 `title:` 行。
有 `---` 围栏但没有 title，仍然报错。
标题检测是子串 `"# "`。
没有空格的 ATX 标题，或 `===` 那种 Setext 标题，都不算。
确定性发射器总是写 `# {title}` 或 `# {name}`，所以 skip-llm 站点能过。
模型若只写 `## Overview` 而没有 H1，这一检查失败。
compact 规范化在落盘前拒绝没有 `"# "` 的页。
deep 仍可能写出失败页，然后进入修复。

链接解析：`(path.parent / clean).resolve()`，再 `relative_to(markdown_dir.resolve())`。
`../` 只要仍在站点内就允许。
`../` 离开站点是错误，即使目标文件真实存在。
这样模型把链接写成 `/etc/passwd.md` 当笑话时，校验器不会装作没看见。

```python
linked = (path.parent / clean).resolve()
try:
    linked.relative_to(markdown_dir.resolve())
except ValueError:
    errors.append(
        f"Link escapes site root in {page.relative_path}: {target}"
    )
    continue
if not linked.is_file():
    errors.append(
        f"Broken link in {page.relative_path}: {target}"
    )
```

图节点 `validate_markdown` 把校验与一次修复焊在一起：

```python
errors = self._validator.validate(markdown_dir, plan)
if errors:
    max_retries = self._settings.agent.max_write_retries
    attempts = int(state.get("write_attempts") or 0)
    if attempts <= max_retries:
        self._writer.repair_site(...)
        errors = self._validator.validate(markdown_dir, plan)
return {"validation_errors": errors}
```

`route_after_validate` 几乎总去 `render_html`。
节点内已经修过一次。
图回边几乎不走，因为 `attempts < 1` 在第一次写入后不再成立。
读代码时别把「写入尝试次数」和「修复调用次数」当成一个计数。
真修复是 `repair_site`。
理解这一点，才能在「为什么没重写整站」时不误怪 LangGraph。

`finalize` 把校验错误并入 `errors`，非空则 `FAILED`：

```python
status = JobStatus.SUCCEEDED if not errors else JobStatus.FAILED
```

HTML 可能已经生成。
退出码仍是 1。
质量在主路径上。
不要因为浏览器里「看起来有网站」就忽略失败状态。
看起来有，和契约通过，不是一回事。

---

## 8.8 MDWeb HTML 与产物布局

除非设置了 `skip_html`，`render_html` 会调用站点生成器，把 Markdown 目录、HTML 输出目录、站点标题交给 MDWeb。
可选主题与页脚仅在文件或设置存在时追加。
适配器的超时（120 秒）与错误上浮在 CI 里很要紧：挂起的生成器看起来像冻住的流水线。

把 Markdown 当可审计产物，HTML 当投影。
操作者应能先打开 `index.md` 理解站点，再打开浏览器。
根链接错，HTML 导航通常也错。
修 Markdown，不要在 HTML 里手工改再被下次 generate 覆盖。
`docs_out/` 应被 gitignore。
生成物不是源。

适配器解析 CLI 的顺序：配置路径若存在则用；否则 `shutil.which`；再否则抛 `FileNotFoundError`。
默认 `cli_path` 是裸命令 `mdweb`。
本机常在 `config/local.yaml` 里写仓库相对路径，例如
`../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb`。
错误消息会提到 `local.yaml.example` 与 `LIGHTDOCBOT_MDWEB_CLI`。
这是适配器层的操作体验。

命令向量概念上是：

```text
mdweb --source <markdown_dir> --output <html_dir> --title <title>
  [--theme <theme_path>] [--footer <html>]
```

主题路径不存在则跳过，而不是让任务失败。
页脚字符串为真才追加。
默认页脚是 `<p>Generated by LightDocBot</p>`。

非零退出变成带 stderr 或 stdout 的 `RuntimeError`。
超时变成点名 120 秒与命令的 `RuntimeError`。
这些异常可以逸出渲染节点，变成编排器失败的 `DocJobResult`。
Markdown 仍在磁盘上。
用 `--skip-html` 重跑，把 MDWeb 失败与文档失败分开。

`render_html` 尊重 `request.skip_html`，直接返回 `{"html_dir": None}`，不调用适配器。
finalize 于是在结果上存 `html_dir=None`。
CLI 表的 html 单元格为空。
空不是错误。
空是你要求的。

`test_mdweb_adapter.py` 在二进制缺失时 skip。
不要把 skip 当成红。
Markdown 测试必绿才是合同。
HTML 是加分项，加分项可以缺席。
缺席时产品仍是 Markdown 站点。

---

## 8.9 默认目录：谁说了算

`OutputSettings` 默认 `markdown_dir` 为 `docs_out/markdown`，`html_dir` 为 `docs_out/html`。
写入节点解析 `request.markdown_dir or self._settings.output.markdown_dir`。
渲染节点对 HTML 做同样的事。
CLI 的 `--markdown-dir` / `--html-dir` 填进请求。
若省略，产物落在进程工作目录下的 `docs_out/`，不一定相对源码根。

下面 python_toy 走读请始终传入显式输出目录，以免污染仓库。
测试用 `tmp_path`。
你也该用，或用一个你愿意删掉的一次性文件夹。

标题的获胜顺序值得单独记：

1. CLI `--title` 或 HTTP `site_title` 进入 `DocJobRequest.site_title`。
2. `plan_pages` 用 `request.site_title or settings.mdweb.site_title`。
3. 规划器若收到 `None`，才用 `f"{project_name} API Reference"`。
4. 图节点通常不会把 `None` 传给规划器，因为设置有缺省 `"API Reference"`。

所以「省略 `--title`」的实验，看到的往往是设置里的 `API Reference`，不是规划器自己的项目名回退。
测试直接调用 `PagePlanner().plan(..., site_title="Python Toy API")`，绕过图节点。
两套路径都合法。
对照时要知道自己走的是哪一套。

项目名的获胜顺序：

1. `--name` / `project_name`。
2. 否则扫描根目录名 `scan.root.name`。
3. 实验室请始终传 `--name python_toy`，让索引那句话可与本章对照。

---

## 8.10 端到端走读：`samples/python_toy`

本章其余部分是实验室。
按顺序做。
某步失败，先修那一层，再继续。
目的是把解析器 bug、规划器 bug、发射器 bug、校验器 bug、MDWeb bug、模型 bug 分开。

假定仓库根是当前工作目录。
玩具在 `samples/python_toy`。

### 第 1 步 — 先读你即将文档化的源码

打开 `samples/python_toy/calculator/ops.py` 与
`samples/python_toy/calculator/__init__.py`。
你应当能凭记忆列出：

- `ops.py` 有模块 docstring。
- 自由函数 `add` 与 `divide`。
- 类 `Calculator`，含 `__init__`、属性 `value`、方法 `add` 与 `reset`。
- `__init__.py` 再导出这些名字，并定义 `__all__`。

源码就在仓库里，很短。
请真的读完，不要只扫一眼类名。

`add` 自由函数：

```python
def add(left: float, right: float) -> float:
    """Return the sum of two numbers."""
    return left + right
```

`divide` 带 Raises：

```python
def divide(numerator: float, denominator: float) -> float:
    """Divide *numerator* by *denominator*.

    Raises:
        ZeroDivisionError: If *denominator* is zero.
    """
    if denominator == 0:
        raise ZeroDivisionError("denominator must not be zero")
    return numerator / denominator
```

`Calculator`：

```python
class Calculator:
    """Stateful calculator that tracks the last result."""

    def __init__(self, initial: float = 0.0) -> None:
        self._value = initial

    @property
    def value(self) -> float:
        """Current accumulator value."""
        return self._value

    def add(self, amount: float) -> float:
        """Add *amount* to the accumulator and return the new value."""
        self._value = add(self._value, amount)
        return self._value

    def reset(self) -> None:
        """Reset the accumulator to zero."""
        self._value = 0.0
```

`__init__.py`：

```python
"""Tiny calculator package used as a LightDocBot sample."""

from calculator.ops import Calculator, add, divide

__all__ = ["Calculator", "add", "divide"]
```

若你列不出这些符号，后面的走读会像魔术。
请写在纸上。
纸上的名单是第 7 章交给本章的路标。
路标来自源码，不是来自 LLM。

注意两处 `add`。
自由函数接受 `left` 与 `right`。
方法接受 `amount`，内部调用自由函数。
文档必须把它们写成两个符号。
合并它们是错误的聪明。

注意 `value` 是 `@property`。
它不是方法。
发射器走属性子弹，不走参数表。
若你在 Members 里看见 `value`，解析器把 property 收成了方法。
那是第 7 章的回归，不是生成章的润色问题。

注意 `reset` 返回 `None`。
注意 `__init__` 的默认值 `0.0`。
这两处是参数表与 Returns 行的金丝雀。

### 第 2 步 — 确认夹具与目录树一致

打开 `tests/conftest.py`。
`python_toy` 是 `SAMPLES / "python_toy"`。
`SAMPLES` 是 `repo_root / "samples"`。
没有额外嵌套。
若你的检出把 samples 挪走了，测试与本章走读会一起坏。

夹具存在，是为了让 pytest 与手工走读指向同一棵树。
你手工扫的路径若与夹具不同，不要拿测试绿当自己也绿。

### 第 3 步 — 不经过图，先扫描

构造 `ProjectScanner()`（默认设置），调用 `scan(python_toy_path)`。
你应得到 `file_count >= 2`，`languages` 含 `Language.PYTHON`，至少一条相对路径以 `ops.py` 结尾。
`__init__.py` 也应出现，因为 `.py` 被包含。

确认排除目录没有吞掉这个包。
玩具里没有 `.venv`。
`skipped_dirs` 应为空或与本题无关。

`tests/test_scanner.py` 已经这样断言：

```python
def test_scan_python_toy(python_toy: Path) -> None:
    result = ProjectScanner().scan(python_toy)
    assert result.file_count >= 2
    assert Language.PYTHON in result.languages
    assert any(f.relative_path.endswith("ops.py") for f in result.files)
```

若 `ops.py` 缺失，你扫错了路径。
常见错法：扫了仓库根，或扫了 `samples/` 而不是 `samples/python_toy`。
扫仓库根会找到太多 `.py`。
那是另一种失败：不是找不到，是找到了整本书的源码。
实验室请对准玩具。

### 第 4 步 — 单独解析 `ops.py`

跑与 `test_python_parser_extracts_calculator` 相同的断言：
一个模块，函数 `add` 与 `divide`，类型 `Calculator`，方法 `add` 与 `__init__`，属性 `value`。
打印 `module.qualified_name`。
因为 `samples` 启发式，期望名字从 `samples/` 之后开始，通常是 `python_toy.calculator.ops`。

打印 `Calculator.qualified_name`。
期望 `python_toy.calculator.ops.Calculator`。

打印 `add.signature`。
期望带 float 的 `def add(...)` 字符串。

```python
path = python_toy / "calculator" / "ops.py"
modules = PythonParser().parse_file(path, path.read_text(encoding="utf-8"))
module = modules[0]
print(module.qualified_name)
print([fn.name for fn in module.functions])
calc = next(t for t in module.types if t.name == "Calculator")
print(calc.qualified_name)
print([m.name for m in calc.methods])
print([p.name for p in calc.properties])
```

若 `value` 缺失，你破坏了属性检测。
若 `add` 既作为函数又作为方法出现，那是正确的：两个不同符号。

把打印结果贴在纸上，紧挨第 1 步的手写名单。
两份必须对得上。
对不上，停。
不要规划。
不要发射。
解析器名单是后面所有路径的种子。

### 第 5 步 — 单独解析 `__init__.py`

你应得到一个带 docstring、函数很少或没有的模块。
`__all__` 可能作为字段出现。
记下它。
这个文件会在合并后的模型里成为第二个模块，限定名不同（`python_toy.calculator`）。
站点会有不止一张模块页。
这会让以为「玩具就是一个模块」的人吃惊。

再导出不是解析器的合并。
解析器看见一个模块文件，就产出一个 `ApiModule`。
`from calculator.ops import Calculator` 不会把 `Calculator` 复制进这个模块的 `types`。
所以 `__init__.py` 的模块页可能没有 Types 段，或 Types 很少。
它仍然配得上自己的一页。
今天的产品选择是：文档化它。
以后你也许会从扫描中排除 `__init__.py`。
那是扫描策略，不是规划器特例。

### 第 6 步 — 构建 `ApiModel`

```python
api_model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
```

打印 `project_name`（应为 `python_toy`）。
打印 `languages`（python）。
打印 `len(modules)`（若两个 py 都解析了，至少为 2）。
打印 `len(list(api_model.iter_types()))`（至少 1，`Calculator`）。

用第 4 步的限定名调用 `api_model.find_type`。
若只传 `"Calculator"`，你得到 `None`。
限定名不是短名。
compact 写作者与发射器使用计划里的限定名。
计划里的限定名必须是模型里的那一个字符串。

图上的 `parse_symbols` 做的就是这次 `build`：

```python
api_model = self._api_model_builder.build(
    scan,
    project_name=request.project_name or scan.root.name,
)
```

`build_api_model` 节点是空的。
规范化已经发生在 `ApiModelBuilder` 里。
节点留下是为了图清晰。
不要在空节点里寻找隐藏逻辑。
没有。

### 第 7 步 — 规划页面，列出每一个 `relative_path`

```python
plan = PagePlanner().plan(api_model, site_title="Python Toy API")
for page in plan.pages:
    print(page.order, page.kind.value, page.page_id, page.relative_path)
```

你应看到：

- `index.md` — INDEX — order 0
- `python/index.md` — LANGUAGE
- 每个模块一张 MODULE 页，位于 `python/{slug}/index.md`
- 一张 TYPE 页 `python/{slug}/types/Calculator.md`，属于 ops 模块

数 `len(plan.pages)`。
编排器测试只断言 `page_count > 0`。
你应当知道自己这棵树的精确数字。
若 `__init__.py` 产出了模块，它就有一页，即使没有类型。

确认模块 `relative_path` 使用 `_safe_slug(qualified_name)`。
若你手算的 slug 不同，停下来，先修正理解，再发射。

手算练习：
`python_toy.calculator.ops` 不含 `::`、斜杠、空格，slug 就是它自己。
路径于是是 `python/python_toy.calculator.ops/index.md`。
类型页是 `python/python_toy.calculator.ops/types/Calculator.md`。
把这两行写在纸上。
发射之后用 `find` 对照。

### 第 8 步 — 把确定性 Markdown 发射到临时目录

```python
out = tmp / "md"
MarkdownSiteBuilder().emit_deterministic(api_model, plan, out)
```

递归列出文件。
每一个计划相对路径都应当存在。

先打开 `index.md`。
它应以这样的 front matter 开头：

```yaml
---
title: Python Toy API
order: 0
---
```

然后是 H1、一句含 `python_toy` 的句子、Languages 列表、Modules 列表。

打开 `python/index.md`。
你应看到模块链接。
数子弹。
子弹数等于 `len([m for m in api_model.modules if m.language is Language.PYTHON])`。
语言索引有两颗子弹，而你编辑器里只打开了 `ops.py`，第二颗就是包的 `__init__.py`。

打开 `Calculator` 类型页。
你应看到 **Kind:** `class`、限定名、类 docstring、`value` 的属性子弹、以及 `__init__`、`add`、`reset` 的 Members，带参数表。

打开 `ops` 模块页。
你应看到 `add` 与 `divide` 及其 docstring，包括 `divide` 的 Raises 段，因为那段文字是函数 docstring 的一部分，由 `ast.get_docstring` 收割。

若签名缺失，解析器没有填 `signature`。
若 `add` 的参数表是 `_None_`，解析器丢掉了参数。
这两类问题回到第 7 章，不在发射器里「补」。

对照 `__init__` 参数表的 Default 列是否为 `0.0`。
对照 `reset` 是否出现 Returns。
对照自由函数 `add` 的参数名是否为 `left` 与 `right`，方法 `add` 是否为 `amount`。
三处对得上，发射器才算诚实。

### 第 9 步 — 校验临时站点

```python
errors = MarkdownSiteValidator().validate(tmp / "md", plan)
assert errors == []
```

若非空，逐条读。
Missing page 表示发射跳过了计划行。
Broken link 表示规划器与发射器 slug 不一致。
Missing heading 表示某条渲染分支返回了没有 `# ` 的东西。

这一步就是 `test_deterministic_markdown_validates`。
若 pytest 里该测试绿、你的手工运行红，路径不同。
`tmp_path` 与你随手建的目录不是一回事。
对照绝对路径。

故意实验（做完删掉）：
把 `index.md` 的 front matter 删掉，再校验，应看到 `Missing YAML front matter: index.md`。
把某条模块链接改成 `./no-such.md`，应看到 `Broken link`。
把某条链接改成 `../../../etc/passwd.md`，应看到 `Link escapes site root`。
然后 `--skip-llm` 重生成，看基线是否恢复。
这是地板弹性实验。
弹性来自确定性发射，不是来自模型道歉。

### 第 10 步 — 用真实 CLI 加跳过开关跑

从仓库根调用 Typer 应用，像操作者那样。
包入口是 `lightdocbot`（若已安装），或 `python -m lightdocbot`，取决于环境。
传入：

- 源：`samples/python_toy`
- `--markdown-dir` 指向一次性文件夹
- `--name python_toy`
- `--title "Python Toy API"`
- `--skip-llm`
- `--skip-html`

CLI 构造 `DocJobRequest` 并调用 `orchestrator.run`。
Rich 打印表：job_id、status、project、languages、modules、types、pages、markdown 路径、html 路径、message。

期望 `status` 为 succeeded，`languages` 含 `python`，`modules` > 0，`types` > 0，`pages` 与第 7 步一致，html 单元格空，错误缺席。
若 status 为 failed，打印 errors 列表。
此时不要启用模型。

对照表里的 `page_count` 与第 7 步的 `len(plan.pages)`。
应当相等。
若表的 module_count 小于模块页数，你可能在把类型与模块数混着看。
表里两行都有。

`tests/test_orchestrator.py` 的金路径：

```python
result = container.orchestrator.run(
    DocJobRequest(
        source_root=python_toy,
        markdown_dir=md_dir,
        project_name="python_toy",
        skip_html=True,
        skip_llm=True,
    )
)
assert result.status is JobStatus.SUCCEEDED
assert result.page_count > 0
assert result.module_count > 0
assert md_dir.joinpath("index.md").is_file()
```

编排器测试不传 `site_title`。
因此 CLI 省略 `--title` 时，标题走设置缺省。
实验室传 `--title`，是为了与第 8 步的手工发射对照。

### 第 11 步 — 把 CLI 产物与实验室文件夹 diff

CLI 的 markdown 目录应含与第 8 步相同的相对路径。
若你省略 `--title`，`index.md` 标题可能变成设置里的 `API Reference`。
这是有用的实验：跑一次不带 `--title`，看 `mdweb.site_title` 在 `plan_pages` 里获胜。

diff 时忽略绝对路径。
比相对路径集合、比 `index.md` 的 title 行、比 `Calculator.md` 是否含 `value` 与 `reset`。
三处一致，入口只是入口，生成器没有分叉。

### 第 12 步 — 在同一玩具上走 HTTP 面

`tests/test_api.py` 已经这样做。
在脑子里重放：用容器 `create_app`，`GET /health` 返回 `ok`，`GET /config` 返回 `llm_mode` local，`POST /generate` 带 JSON
`source_root`、`markdown_dir`、`skip_html`、`skip_llm`、`project_name: python_toy`，返回 `status: succeeded` 且 `page_count > 0`。

```python
response = client.post(
    "/generate",
    json={
        "source_root": str(python_toy),
        "markdown_dir": str(tmp_path / "md"),
        "skip_html": True,
        "skip_llm": True,
        "project_name": "python_toy",
    },
)
```

注意 HTTP schema 用字符串表示路径。
路由负责 resolve，并检查 `source.is_dir()`。
`source_root` 打错是 HTTP 400，不是失败任务。
CLI 则在 Typer 层用 `exists=True, file_okay=False` 挡掉。
入口校验的位置不同，生成器仍然相同。

CLI 与 HTTP 在 skip-llm 成功上不得分叉。
若分叉，门面不再是单一动词。
第 5b 章的不对称在这里再次出现：
改 `local.yaml` 后要重启 serve。
CLI 每次 generate 重新 `build_container`，能看见新 YAML。
这是入口差异，不是生成器差异。
生成器只看见 `DocJobRequest` 与已加载设置。

### 第 13 步 — 混合语言提醒（可选，但能澄清）

`test_orchestrator_multi_language_tree` 把 `ops.py` 与 `Calculator.cs` 拷进同一临时根，再 skip-llm 生成。
语言应含 `python` 与 `csharp`。
`index.md` 应同时链接 `./python/index.md` 与 `./csharp/index.md`。
完成 python_toy 不必做这一步。
它证明规划器按扫描到的语言循环，而不是写死 Python。

```python
assert "python" in result.languages
assert "csharp" in result.languages
```

若你自己做，不要拷整个仓库。
只拷两个源文件就够。
规划器不需要完整包结构也能为 C# 建语言页。
Python 侧限定名可能因缺少 `samples/` 祖先而与玩具仓库不同。
这是启发式的边界，不是规划器 bug。
对照时比语言列表，不必比 Python slug 字符串。

### 第 14 步 — MDWeb 已安装时再加 HTML

去掉 `--skip-html`。
若 `mdweb` 不在 `PATH` 上，在 `config/local.yaml` 设置 `mdweb.cli_path`。
把 `--html-dir` 指向一次性文件夹。

成功时 Rich 表的 html 单元格是路径。
用浏览器打开生成的首页（MDWeb 作为主页发出的那个 HTML）。
确认导航能到达 Calculator 页。
若你保留默认页脚，确认含 `Generated by LightDocBot`。

若 MDWeb 缺失，任务在渲染期因 `FileNotFoundError` 失败，消息提到 `local.yaml`。
写入节点留下的 Markdown 应仍在。
这是「HTML 是投影」的操作课。

若 MDWeb 挂起，等 120 秒超时。
然后修 CLI，不要急着把超时调大。
CI 里挂起的生成器比硬失败更糟。

先 skip-html 保住 Markdown，再单独命令行跑 mdweb，确认是不是真慢。
再谈超时设置化。
一次只动一层。

### 第 15 步 — 这才启用 LLM 润色

启动本地 OpenAI 兼容服务器。
`curl` `GET /v1/models`，把真实模型 id 写入 `config/local.yaml` 的 `llm.local.model`。
`base_url` 保持 `http://127.0.0.1:8080/v1`，或你的实际根，以 `/v1` 结尾。
若在服务 Qwen 风格的思考 GGUF，设 `disable_thinking: true`。
保持 `writer_mode: compact`。
保持 `max_tokens: 512`，直到你有证据需要更多。

对 python_toy 跑 generate，不要 `--skip-llm`，仍用显式 markdown 与 html 目录（html 仍可跳过）。
看日志是 `Compact writer updated {relative_path}` 还是
`Compact writer skipped {relative_path}`。

跑完后打开 `index.md`。
仍应有 front matter 与 H1。
可能多了一句摘要。
指向语言页与模块页的链接仍必须能解析。
若模型丢掉链接，校验可能失败，修复可能重新发射基线再 compact 一次。

把类型页的签名围栏与 skip-llm 版本比较。
除周围散文外必须一致。
若 `def add` 变成 `def subtract`，那是提示词或模型失败。
再跑 skip-llm，证明解析器仍然认识 `add`。

金丝雀页是 `Calculator.md`。
存活标准：`value`、`__init__`、`add`、`reset` 都还在。
任一消失，把模型当成不可信，直到你降低 `max_context_chars` 或打开 `disable_thinking`。

### 第 16 步 — 强迫 compact 跳过，确认地板还在

把 `base_url` 指到关闭的端口，或设一个荒谬的 `model` id。
不要 skip-llm 地跑。
compact 调用应 warning 并跳过页面。
站点仍应从基线通过校验。
`used_llm` 可能为 false。
状态仍可能 succeeded。
这是产品在工作。

不要把这与 MDWeb 缺失弄混：那会在渲染期失败任务，除非你跳过了 HTML。

关闭端口的实验，日志应有 `Compact writer skipped`。
若既无更新也无跳过，规范化可能静默拒绝了空 content。
那条路径今天不一定打 warning。
对照文件内容与 skip-llm 树。
相同则模型回声了草稿，或规范化返回了 `None`。

### 第 17 步 — 在校验失败时在脑子里跟踪 `write_attempts`

Rich 表看不见 `write_attempts`。
你推断它。
第一次写入把 attempts 设为 1。
校验可能修复，因为 `1 <= max_write_retries`（默认 2）。
修复后再校验。
`route_after_validate` 不会回环，因为 attempts 已经不小于 1。
finalize 收集剩余错误。

若你需要看见它，临时在 `validate_markdown` 加一行日志，然后删掉。
不要在没放进 `DocJobResult` 之前把它当功能。

写入节点每次把 attempts 加一，并清空 `validation_errors`：

```python
attempts = int(state.get("write_attempts") or 0) + 1
used = self._writer.write_site(...)
return {
    "markdown_dir": str(markdown_dir),
    "write_attempts": attempts,
    "used_llm": used,
    "validation_errors": [],
}
```

清空是因为即将重新校验。
`used_llm` 记录写作者返回值。
CLI 表格目前不展示它。
日志展示 compact 更新页数或 skip。
若你要在结果里看是否用了模型，把字段映射进 `DocJobResult` 是练习。
现在靠日志。

### 第 18 步 — 停下来，给缺陷分类

出问题时，只点名下面之一：

- 扫描遗漏（文件不在 `ProjectScanResult`）
- 解析遗漏（符号不在 `ApiModel`）
- 合并重复（符号出现两次）
- 规划遗漏（解析到的类型没有 `PlannedPage`）
- 发射遗漏（文件缺失或 `_Type not found._`）
- 校验失败（消息列表）
- compact 跳过（日志 warning，基线仍在）
- compact 说谎（签名被改）
- deep 溢出（上下文错误，降级 compact）
- MDWeb 失败（渲染异常）
- 配置遗漏（错误的模型 id，思考通道为空）

这场走读是同事改提示词之前的彩排。
提示词是第 15 步，不是第 1 步。
彩排把缺陷分开。
分开才能修。
混在一次全开命令里，只会得到「智能体坏了」。
「智能体坏了」不是诊断。
诊断是上面那张名单里的一行。

---

## 8.11 python_toy 各页应当教会你什么

索引页教会：`project_name` 从请求流入 `ApiModel.project_name`，再流入 Markdown 里的一句话。
改 `--name`，那句话变。
不要在发射器里另写一套项目名。

语言页教会：`Language.PYTHON` 变成目录 `python` 与标题 `Python API`。
枚举值是路径的一部分。
路径政策与枚举绑定。
自己加语言时，目录名跟着 `.value` 走。

ops 模块页教会：自由函数跟模块住在一起。
`divide` 的多行 docstring 含 `Raises:`，那是从源码收割的结构，不是模型发明的散文。
模型可以改写周围的句子。
它不该把 Raises 变成它从未见过的异常类型。

Calculator 页教会：`__init__` 在模型里可以是构造器 kind，格式上仍像函数；
`value` 是属性子弹，不是带参数表的成员；
`reset` 若注解被解析，会有 `**Returns:** `None``。
属性与方法分栏，是信息架构，不是审美。

`__init__.py` 模块页若存在，教会：再导出模块仍是模块。
你以后也许选择扫描时排除 `__init__.py`。
今天你文档化它们。
今天的选择让页数比「我只看见 ops.py」多一张。
多一张不是噪声。
多一张是诚实。

把这五课写在卡片上。
卡片比提示词稳。
提示词会变。
这五课是验收口径。

---

## 8.12 操作指南：为文档质量调本地 LLM

把真实模型 id 放进 `local.yaml`。
`base_url` 保持 OpenAI 兼容根并以 `/v1` 结尾。
小上下文优先 `writer_mode: compact`。
若持续溢出，先降 `max_context_chars`，再谈升窗口。
Qwen 风格思考模板设 `disable_thinking`。
观察增强期间被跳过的页；HTTP 200 却零更新，通常是空 `content`。
`max_tokens` 保持克制，让补全能与提示共存于小窗口。
行为令人困惑时，用 `--skip-llm` 重生成，冻结系统里非模型的那一半。

下面把这段话拆开。

### 8.12.1 模型 id

`config/default.yaml` 用 `model: local-model` 当占位。
llama.cpp 的 `/v1/models` 返回 GGUF 的真实 id。
两者不一致时，你可能得到 HTTP 错误，或一个沉默的哑模型。
把 id 拷进 `config/local.yaml`，它最后合并。
不要提交那个文件。

占位 id 能让配置校验通过。
它不能让聊天通过。
「配置加载成功」不等于「模型认识你」。
`curl` 是比 YAML 更早的真相。

### 8.12.2 Base URL 形状

规范化函数会在缺失时追加 `/v1`。
你仍应自己写成 `/v1`，让日志与 curl 一致。
URL 里若已包含 `/chat/completions` 是错的；客户端会再拼那一段。

本机默认是 `http://127.0.0.1:8080/v1`。
端口对不上，compact 会 skip。
skip 时基线仍在。
这是好事。
好事的前提是你看日志，而不是只看浏览器。

### 8.12.3 temperature 与 max_tokens

缺省是 `temperature: 0.2` 与 `max_tokens: 512`。
文档散文应当干。
升高温度会让签名漂移。
升高 `max_tokens` 却不降低 `max_context_chars`，会撑破小窗口。
若 compact 输出在参数表中间被切断，再略微升高 `max_tokens`，或接受基线表
（规范化可能仍接受带 H1 的截断页；校验随后检查链接）。
完整的基线表，优于截断的「改进」表。

不要为了「更有文采」把温度升到 0.8。
文采不是 API 参考的 KPI。
签名在、摘要短、链接活，才是。

512 对单页摘要通常够。
输出被切断再升补全上限。
输入溢出不要升补全上限。
两种溢出的药相反。
吃错药，窗口更惨。

### 8.12.4 disable_thinking

`OpenAiCompatibleProvider.create_chat_model` 在 `disable_thinking` 为真时设置
`extra_body.chat_template_kwargs.enable_thinking = False`。
否则 Qwen3 风格模板会把补全预算花在思维链上，留下空的 `content`。
compact 的 `_message_text` 也许能从 `reasoning_content` 抢救；不要依赖它。
打开开关。

`config/local.yaml.example` 已经设 `disable_thinking: true`，注释点名 Qwen3/Qwen3.5 思考 GGUF。
本机 `local.yaml` 若你跟过示例，也应当是 true。
不要为了「看看模型在想什么」关掉它，除非你在做宿主实验。
宿主实验不是生成走读。

### 8.12.5 writer_mode

`compact` 是 `default.yaml` 与示例本地文件的默认。
`deep` 需要更大上下文（示例写 16k+）。
在 4k 的 0.8B 模型上，deep 模式会在创建或 invoke 时失败，然后降级 compact，然后也许跳过页面。
你以为 deep 跑了。
日志说没有。
读 warning。

deep 更像云上的选项。
不要为了避免修 `disable_thinking` 而切到 cloud。
那是用钱掩盖模板问题。
模板问题用开关就能修。

### 8.12.6 max_context_chars

这个上限同时作用于符号 JSON 与 compact 提示里的草稿切片。
对模板之后的 4k 模型，3500 字符是保守值。
若类型 JSON 被截断，模型可能省略后面的方法。
在模型覆盖该页之前，基线仍有它们。
若增强后方法消失，降低这个值，让模型拒绝改写它看不见的东西；
或者在你拥有更大窗口之前整站 skip LLM。
今天没有按 kind 跳过的开关。

降低上限的直觉：宁可模型少写一句摘要，也不要它在看不见 `reset` 时重写整页。
看不见却重写，是 compact 最贵的失败。
贵在校验器仍可能绿。
绿的失败比红的失败难发现。
所以金丝雀页要用人眼看。

### 8.12.7 extra_body

`LlmEndpointSettings.extra_body` 是可选字典，给厂商特定的聊天选项。
少用。
本项目已经认识的行为，优先用一等开关，例如 `disable_thinking`。
把思考开关塞进 extra_body 再自己拼键名，是重复发明，且绕过设置的注释。

### 8.12.8 云模式

`llm.mode: cloud` 加上 `OPENAI_API_KEY`，默认使用
`https://api.openai.com/v1` 与 `gpt-4.1-mini`。
CLI `--llm-mode cloud` 按任务覆盖。
deep 在云上比在微小本地 GGUF 上更说得通，但 compact 仍能写出好文档，并把成本与失败域保持更小。

云不是质量开关。
云是宿主开关。
宿主更大，deep 才可能。
compact 在云上仍然合法。
合法而且便宜。
便宜的路径应是默认。

### 8.12.9 日志

`--verbose` 把级别设为 DEBUG。
compact 更新在 INFO：`Compact writer updated %s`。
跳过在 WARNING。
deep 创建失败 WARNING 并降级。
编排器异常打 `exception`。
扫描记录文件数。
MDWeb 在 INFO 记录命令。

若 compact 更新为零且没有 warning，模型可能在去空白后返回了与草稿相同的内容，或返回了规范化拒绝却不抛的东西。
无标题时 `_normalize_output` 返回 `None`。
那条路径不增加 `updated`，也不 warning。
若你需要那条 warning，它是 `enrich_site` 里的一小块补丁。
在此之前，比较文件的 mtime 与内容和 skip-llm 基线。

`main.py` 的日志配置很短：

```python
def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
```

生成走读请加 `-v`。
不加也能看见 INFO 的 updated。
加了才能看见扫描与适配器细节。
细节在排障时比漂亮表更有用。

---

## 8.13 在 python_toy 上实际理解修复

skip-llm 的 python_toy 不应当需要修复。
要看见修复，你得在发射之后、校验之前弄坏一页——流水线不给你这个钩子。
你仍可以理解路径：

1. `write_markdown` 发射基线（也许还增强）。
2. `validate_markdown` 发现错误。
3. 若 `write_attempts <= max_write_retries`，跑 `repair_site`。
4. Compact 修复重新发射基线并再次增强。
5. 再次校验。
6. 剩余错误去 finalize。

模型若从每一页剥掉 front matter，校验会失败（`Missing YAML front matter`）。
Compact 修复重新发射基线（front matter 恢复），再问模型一次。
若模型再次剥掉，错误留下，任务失败；修复里第一次语句留下的基线，可能已被第二次增强覆盖。
若第二次增强按页失败，那些页停在重新发射的基线。
这就是 compact 局部失败的价值：即使在修复期间也保护地板。

```python
def repair_site(...):
    if not errors:
        return
    if self._agent_settings.writer_mode is WriterMode.COMPACT:
        self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
        self._write_compact(api_model, page_plan, markdown_dir)
        return
    # deep：把错误列表交给智能体；失败则只确定性重发射
```

Deep 修复不同：它请智能体修复列出的问题。
若智能体抛错，门面发射确定性然后停止。
那一枪恢复地板。

不对称要记住：
compact 修复 = 地板 + 再问模型。
deep 修复失败 = 只地板。
deep 修复成功 = 模型按错误列表打补丁，可能只改坏页。
「只改坏页」是系统提示第 6 条。
模型不一定遵守。
不遵守时，校验器再说话。
说话仍可能 FAILED。
FAILED 比静默写坏整站好。

故意弄坏一页 front matter 的实验，请在流水线外做：
先 skip-llm 生成到临时目录，手工删掉某页 `---`，直接调用 `MarkdownSiteValidator().validate`，看字符串。
再调用 `repair_site` 或干脆重新 generate。
不要在生产配置里留一个「修复演示开关」。
演示用玩具目录。

---

## 8.14 图上的时间与操作者等待的时间

图不是并行的。
python_toy 很小：两个 Python 文件，寥寥几页，解析、规划、发射是毫秒级。
Compact 增强才是慢的部分：每页一次 HTTP 往返。
四到六页，本地模型每页一两秒，就是你感觉到的等待。
Deep 模式可能更慢，因为有工具调用。

`--skip-llm` 应当感觉即时。
若 skip-llm 很慢，你扫得太多（根不对），或 MDWeb 开着且慢。
跳过 HTML 以隔离。

等待时看日志，不要看旋转的心情。
INFO 的 `Compact writer updated` 一行一页。
停在某一页很久，多半是那一页的上下文太大，或宿主卡住。
卡住先 ctrl-c，再 skip-llm 确认地板，再降 `max_context_chars`。
不要先升超时。

扫描大仓库时，排除目录必须工作。
玩具没有 `.venv`，所以你在玩具上感觉不到排除的价值。
对真实项目，扫进虚拟环境会让解析器吃上千份第三方 `.py`。
页数爆炸。
compact 一页一次 HTTP，等待变成不可用。
那不是写作者慢。
那是扫描根错了。
生成章把这条归到扫描层，避免你去调 `max_tokens`。

---

## 8.15 把流水线节点映射到 python_toy 产物

- `scan_tree` → 含 `ops.py`、`__init__.py` 的 `ProjectScanResult`
- `parse_symbols` → 名为 `python_toy` 的 `ApiModel`
- `build_api_model` → 没有新产物
- `plan_pages` → 内存中的 `PagePlan`
- `write_markdown` → markdown_dir 下的文件
- `validate_markdown` → `validation_errors` 列表
- `render_html` → html_dir 下的文件，或 None
- `finalize` → `DocJobResult`

磁盘只在写入（以及修复写入）和渲染时变化。
你可以删 html_dir，保留 Markdown。
你不能删 Markdown 却保留诚实的 HTML，除非重新生成。

`PipelineNodes` 把协作器闭包进节点。
节点函数返回状态补丁，不是对象。
`scan_tree` 只返回 `{"scan": scan}`。
`plan_pages` 只返回 `{"page_plan": plan}`。
补丁很小。
很小才好调试。
调试时打印补丁的键，不要打印整个 state。

`page_count` 来自 `len(plan.pages)`，不是来自磁盘上的文件数。
计划外的幽灵页不计入。
计划内缺失的页会让校验失败，但 `page_count` 仍是计划数。
所以表上的 pages 很大、磁盘上却缺文件，是发射问题，不是计数问题。
计数忠于计划。
磁盘忠于发射。
两者吵架，校验器当裁判。

---

## 8.16 改提示词之前的初学者清单

1. 跑 pytest：`tests/test_parsers.py tests/test_markdown.py tests/test_orchestrator.py tests/test_compact_writer.py`
2. 对 python_toy 做 skip-llm generate
3. 打开 Calculator.md，确认 `value` 与 `reset`
4. 这才编辑 `_COMPACT_SYSTEM` 或 `DOC_WRITER_SYSTEM_PROMPT`
5. 用假提供者测试再跑 compact
6. 用真实本地模型再跑 python_toy
7. 对 skip-llm 树做 diff

若你先改提示词，你将不知道缺失的方法到底是不是你的责任。

清单是顺序，不是菜单。
不要只做第 6 步。
第 6 步在没有第 2 步对照时没有意义。
diff 需要两棵树。
两棵树需要两次 generate。
两次都很便宜。
便宜来自玩具很小。
很小是设计。
设计让本章可以在一堂课里跑完。

再加一条操作纪律：
一次只改一类东西。
提示词、YAML、校验器、发射器，不要同一天全动。
python_toy 是实验动物，不是生产牲口。
在它身上一次一层，代价小。

---

## 8.17 扩展生成而不把 python_toy 弄坏

类型页要新标题：改 `_format_type`，再跑 `test_deterministic_markdown_validates`。
若你增加必填标题字符串，更新 compact 系统提示，让模型保留它。

新的页面 kind：增加 `PageKind`，教规划器发出它，教 `_render_page` 渲染它，教 compact `_page_context` 提供事实，教校验器
（若它已经检查每一条计划路径，可能不必改）。
再跑 python_toy；旧 kind 必须仍在。

新的 MDWeb 标志：加到 `MdWebSettings` 与适配器命令列表。
python_toy 的 skip-html 测试必须保持绿。

新的参数表列：改 `_format_params` 与解析器字段一起改。
只改表格、不改模型，列会空。
空列比没有更难看。
难看会引诱模型「填点什么」。
模型填的不是解析器知道的东西。
不要制造这种诱惑。

把 `_safe_slug` 抽成一处：这是安全的重构，前提是测试仍绿。
抽完之后，规划器与发射器必须 import 同一函数。
不要抽完又各写各的包装。

给 compact 增加「类型方法数 > N 则跳过 LLM」：这是防御，不是功能炫耀。
默认 N 很大，等于当前行为。
测试用假提供者统计 invoke 次数。
python_toy 的 Calculator 方法很少，应当仍被增强。
用一个假的大类型夹具测跳过。
不要在 python_toy 上硬塞二十个假方法到源码里。
源码是教材。
教材保持短。

---

## 8.18 这个样本上的常见生成失败

失败：`source_root not found`。
你传了文件路径，或从错误 cwd 传了相对路径。
HTTP 400 对 CLI Typer 的存在性检查。

失败：`page_count == 1`，只有索引。
扫描没找到 `.py` 文件。
根不对（指向仓库根而不是 `samples/python_toy` 仍会找到许多 `.py`——太多）。
若你指向 `samples/python_toy/calculator` 仍会找到文件。
指向 `samples/csharp_toy` 只有 C#。
指向空的临时目录得到索引，也许没有语言。

失败：Calculator 页缺失。
解析器错过了类，或规划器跳过了类型，或 slug 路径错了让你看错文件夹。
列出 `**/types/*.md`。

失败：模块页上到 `./types/Calculator.md` 的校验坏链。
发射器用 `api_type.name` 做文件名。
若你改规划器在路径里用限定名却忘了发射器，症状就是这个。

失败：任务失败但 Markdown 看起来很好。
读 `errors`。
你在浏览器里看不见的残留校验警告（MDWeb 可能仍渲染）仍会使 `JobStatus` 失败。
CLI 退出码 1。

失败：HTML 目录空。
skip_html，或因为图更早抛错渲染从未运行，或 MDWeb 写到了别处。
相信 `result.html_dir`。

失败：skip-llm 成功，启用 LLM 后校验失败。
模型丢掉标题或链接。
规范化应补 front matter。
补不了标题则 skip 该页，基线应仍合法。
若整站失败，看是否 deep 覆盖了多页。
compact 单页 skip 不应毁掉其他页。
deep 一次 write 可能写坏。
关 deep。

失败：两者都失败，错误是 Missing planned page。
规划器与发射器 slug 分歧，或写到了错误根目录。
看 `result.markdown` 是否你以为的目录。
resolve 后的绝对路径会揭穿 cwd 问题。

失败：成功但模块数为 0。
扫错树。
源码根指向空目录或只有 README。
表格比漂亮 HTML 更早告诉你。

失败：MDWeb 超时。
skip-html 仍应能成功。
先保住 Markdown。
单独命令行跑 mdweb 看是否真慢。
再谈超时设置化。

这些失败都把责任放在具体层。
生成章的修养就是分层归责。
归责之后才改那一层。

---

## 8.19 skip-llm 之后 python_toy 应有的 Markdown 树

一次成功的 skip-llm generate 之后，一次性 markdown 目录在概念上应如下。
确切的模块文件夹名跟随每个限定名的 `_safe_slug`，因此 ops 文件夹是 `python_toy.calculator.ops` 的 slug，而不是短词 `ops`。

```text
<markdown_dir>/
  index.md
  python/
    index.md
    <slug-of-python_toy.calculator>/
      index.md
    <slug-of-python_toy.calculator.ops>/
      index.md
      types/
        Calculator.md
```

若你的运行里 `__init__.py` 没有产出模块页，你会少一个目录。
若你把任务指向 `samples/python_toy/calculator` 而不是 `samples/python_toy`，
`PythonParser._module_name` 里的 `samples` 启发式仍会在 `samples` 处裁切，
但作为回退项目标题的扫描根名字会变。
实验室期间始终传 `--name python_toy`，让索引那句话可与本章对照。

打开 `python/index.md` 数子弹。
那一计数就是 Python 模块数。
两颗子弹不是规划器 bug。

`index.md` 的 Modules 列表用从站点根出发的链接。
`python/index.md` 的列表用从语言目录出发的链接。
同一模块，两种相对前缀。
校验器从文件所在目录 resolve。
两种都对。
模型若把语言页里的链接改成根相对却忘了 `../`，坏链。
基线不会犯这个错。
diff 时盯住链接前缀。

---

## 8.20 Calculator 页上一条实际的 compact 提示

有帮助的做法是：像模型那样看见 compact 写作者。
确定性发射之后，`Calculator.md` 是草稿。
`PageKind.TYPE` 页的 `_page_context` 倾倒 `Calculator` 的 JSON，截到 `max_context_chars`。
人类消息于是形如：

```text
Improve this API reference page (type: Calculator).
Add a short summary where helpful. Keep links and front matter.

## Symbol facts
{ ... ApiType JSON for python_toy.calculator.ops.Calculator ... }

## Current Markdown
---
title: Calculator
order: <n>
---

# Calculator
...
```

系统消息仍然说：保留 YAML front matter，不发明 API，签名准确，只回复整页 Markdown。
好的补全在 H1 下加一段短文，并留下参数表与 `def` 围栏。
坏的补全把 `add` 改名为 `plus`，丢掉 `reset`，或把整页包进 ` ```markdown ` 围栏。
规范化剥围栏，拒绝没有 `# ` 标题的页。
它不能恢复被删的方法。
所以基线必须在增强之前就含 `reset`。

本地调参时，把这一页当金丝雀。
若 Calculator 在增强后仍有 `value`、`__init__`、`add`、`reset`，compact 模式表现正常。
若其中任何一个消失，再跑 skip-llm，并在降低 `max_context_chars` 或启用 `disable_thinking` 之前把模型当成不可信。

你可以在纸上模拟一次坏补全：
删掉 Members 里的 `reset`，保留 H1 与 front matter。
规范化会接受它，因为它有 `# `。
校验器也会接受它，因为文件存在、非空、有 title、有标题、链接仍指向存在的页。
三道门都绿，文档却少了一个方法。
这就是为什么金丝雀是人眼，不是校验器。
校验器守契约。
契约不是符号完整性。
符号完整性是解析器测试加抽查。

好的补全应当长什么样？
H1 下两到四句，说明 Calculator 是有状态累加器，`value` 读当前值，`add` 累加，`reset` 清零。
不发明 `subtract`。
不把自由函数 `add` 写进类型页。
不改签名围栏语言标记，或改了也不改围栏内文本。
front matter 的 title 仍是 `Calculator`，order 仍是数字。
链接若本页没有，不要为了「丰富」去链到不存在的 `./types/Math.md`。

---

## 8.21 任务失败后的操作者决策树

先读 `errors`，再读日志，再读文件。

若错误提到 `Missing planned page`，发射器没有写出规划器许诺的路径。
对照 `PagePlan` 相对路径与目录树。
不要重启 llama.cpp。

若错误提到 `Broken link`，Markdown 文件存在，但指向缺失的 `.md`。
检查 slug 配对。
不要升高 `max_tokens`。

若错误提到 `Missing YAML front matter` 或 `Missing heading`，增强用坏页覆盖了好基线。
再跑 skip-llm 以恢复你对地板的理解，然后检查 compact 规范化。
对 deep 模式，考虑修复可能已经试过。

若错误为空但 CLI 退出码为 1，你在看一张旧表。
重跑。

若表说 succeeded 而浏览器看起来空，你打开了先前 `--html-dir` 的 HTML，或 MDWeb 的首页不是文件夹根上的 `index.html`。
跟随 `result.html_dir`。

若 compact 日志既无更新也无跳过，把文件内容与新鲜的 skip-llm 树比较。
文件相同意味着模型回声了草稿，或规范化静默拒绝。
关闭端口的运行应当以 warning 跳过，而不是沉默。

若 MDWeb 抛 `FileNotFoundError`，Markdown 仍是产品。
设置 `cli_path` 或 `--skip-html`。
不要把解析器标成坏的。

这棵树是第 8 章分层在操作上的形状。
每一支箭头都指向你现在已经读过的文件。

再补几支常见误判：

表上 languages 为空：扫描或解析没认出语言。
先看 `ProjectScanResult.languages`，再看 `ApiModel.languages`。
两者都空，不是写作者的事。

表上 types 为 0 但你看见了 Calculator 源码：解析遗漏。
回到第 4 步的孤立解析。
不要在规划器里「手动加一页」。

日志有 updated 但 diff 显示签名变了：compact 说谎。
关 LLM，降温度，收紧系统提示，或换更听话的小模型。
不要用 deep 去「修」说谎。
deep 更会说谎，只是工具更多。

`used_llm` 为 true 但页面与基线相同：模型回声。
回声不是失败。
回声浪费时间。
浪费可以接受，只要地板还在。
若你讨厌浪费，那是调 `max_tokens` 与是否 skip 的产品问题，不是正确性问题。

---

## 8.22 初学者误区

误区一：让模型先规划再写。
规划应由符号集合机械派生。
模型规划会漂移。
漂移杀死链接。
`PagePlanner` 不到一百行。
一百行决定整站形状。
请爱这一百行，然后才爱提示词。
提示词很长，也没有这一百行稳。

误区二：基线已经能用，为什么还要 LLM。
因为文档字符串可能空，摘要可能有助于新人。
LLM 是加分。
加分失败应退回及格分。
及格分是基线。
没有基线的加分，是演示。
演示不能 `--skip-llm`。
能 skip 的才是产品。

误区三：能只增强类型页、不碰索引吗？
能，那是写作者循环里的过滤。
当前对所有计划页循环。
索引事实块很小，增强通常便宜。
过滤是优化，不是架构。
先让循环正确，再让循环挑剔。

误区四：HTML 与 Markdown 哪个是源？
Markdown。
永远 Markdown。
HTML 可删可重建。
把 HTML 当源，下次 generate 会覆盖你的手工劳动。
劳动覆盖之后，你不会怪自己，会怪工具。
工具是对的。
源认错了。

误区五：`job_id` 有什么用？
对照日志与结果表。
当前无任务存储，id 仍有助于一次运行的人话。
异步化以后它会变成主键。
现在已经生成 UUID，成本可忽略。
不要因为「现在没用」就删掉它。

误区六：deep 更智能，所以默认应该是 deep。
智能不是默认值的理由。
默认值的理由是失败域小、可离线、可预测。
compact 满足这三条。
deep 在小窗口上常常根本跑不起来，然后假装自己跑了。
假装是最贵的智能。

误区七：校验通过等于 API 写对了。
校验通过等于契约页存在、有 title、有 H1、链接不逃逸。
它不等于 `reset` 还在。
它不等于签名没被改名。
把校验当烟雾报警器。
烟雾报警器不检查你是否还在呼吸。
呼吸靠金丝雀页。

误区八：`_Module not found._` 是模型没发挥好。
那是查找键漂了。
skip-llm 也会写这句话。
看见它，先打印 `page.type_qualified_name` 与 `api_model` 里的键。
两个字符串必须逐字符相同。
美化限定名的人，会在这里付出一下午。

误区九：页数少了就加提示词「请写全」。
页数来自规划器。
规划器来自模型里的模块与类型。
类型来自解析器。
解析器来自扫描到的文件。
「写全」不能创造文件。
从扫描开始数。

误区十：CLI 绿了，HTTP 一定绿。
入口校验位置不同。
配置生命周期不同。
skip-llm 成功应当一致。
配置改动后 HTTP 需要重启。
不要用一套入口的记忆去解释另一套入口的现象。

误区十一：温度越高，文档越「专业」。
专业在 API 参考里是克制。
克制靠低温度、短补全、短事实块。
升高温度是给签名掷骰子。
骰子不该进入参考手册。

误区十二：规范化会替我盯着符号。
规范化盯着围栏、front matter、H1、换行。
符号名单不在它的视野里。
不要把门卫没看见的东西当成门卫批准的东西。

误区十三：修复会越修越好。
Compact 修复是重铺地板再请模型。
模型若稳定地剥 front matter，修复只是把失败延后一次。
延后一次之后任务仍可能 FAILED。
把修复当安全带，不当永动机。

误区十四：`build_api_model` 节点一定做了重要的事。
它返回空补丁。
重要的事在 `ApiModelBuilder.build`。
图上的空节点是注释。
注释可以留。
不要在注释里找 bug。

误区十五：自己的仓库太大，所以先改提示词适应它。
先对 python_toy 得到可重复的成功。
再对真实仓库扫对根、排除虚拟环境。
再看页数。
页数可接受，再开 compact。
倒过来，你会在工具循环里调试 slug。
那是最贵的教室。
请用便宜教室。
便宜教室是 `test_markdown.py`。

---

## 8.23 练习

练习必须动手。
只读不算完成。
python_toy 很小，动手的成本是有意压低的。

### 练习 A — 计划快照

打印 `PagePlan` 为 JSON，提交一份 python_toy 的计划快照测试。
相对路径变化时快照红。
这比只测校验通过更早抓住 slug 漂移。

提示：对每个 `PlannedPage` 只序列化 `kind`、`relative_path`、`page_id`、`order`。
不要把 outline 英文字符串当成不可变教条，除非你想连文案重构也锁死。

### 练习 B — 大类型跳过 LLM

给 compact 增加「若类型方法数 > N 则跳过 LLM」的设置。
默认 N 很大，等于当前行为。
测试用假提供者统计 invoke 次数。
python_toy 不应跳过 Calculator。
另造一个测试夹具模块，塞进超过 N 个方法。

### 练习 C — 把 used_llm 升到结果

给 `DocJobResult` 增加 `used_llm` 与 `updated_pages`。
CLI 表格加两行。
HTTP Schema 同步加字段。
编排器测试在 skip-llm 时断言 `used_llm` 为假。

今天这两样只活在图状态与日志里。
升到结果，操作者就不必读日志猜。

### 练习 D — deep 失败也降级 compact

把 repair 的 deep 失败路径改为也降级 compact，或写清为什么不。
加测试用会抛的假 deep 创建函数。
当前创建在门面内部，测试可能要小重构。
重构属于门面，不属于节点。

写清「为什么不」也是合格答案。
不对称可能是有意的：deep 修复失败时，立刻回到地板，避免再付一轮 HTTP。
有意就要写进注释。
不写，后人会当成疏忽。

### 练习 E — 三种语言各 generate 一次

对 `csharp_toy` 与 `cpp_toy` 各跑一次 skip_llm generate。
确认三种语言的 Calculator 都在各自语言目录下。
这是第 7 章名单在生成侧的验收。

C++ 的 slug 会把 `::` 变点。
链接里看到点，模型里仍可能是 `::`。
`get_symbol` 必须传入模型里的那个字符串，不是路径里的 slug。
把这个差别写进你自己的笔记。
生成章再钉一次：路径是文件，限定名是符号。

### 练习 F — 手工走完第 1 步到第 9 步

不调用 CLI，在 REPL 或短脚本里：scan、parse、build、plan、emit、validate。
把打印输出贴进笔记。
然后才跑第 10 步的 CLI。
CLI 只应复现你已经看见的数字，不应当是你第一次看见数字的地方。

不要把这个练习写成仓库里的生成器去「写书」。
书已经在写你该看的文件。
练习是读文件、跑对象、看产物。

### 练习 G — 关闭端口确认地板

第 16 步不是可选的。
把 `base_url` 指到未监听的端口，去掉 skip-llm。
确认 warning、确认校验可通过、确认签名仍在。
把日志里的 skip 行保存下来，当作「产品仍在」的证据。

### 练习 H — 金丝雀 diff

保存一次 skip-llm 的 `Calculator.md`。
再跑一次 compact。
diff。
允许 H1 下多段落。
不允许 `reset` 消失。
不允许 `def add` 改名。
不允许 front matter 丢失。
把这三条写成你自己的验收口径。
口径比感觉稳。

### 练习 I — 从零搭建时的生成顺序

先规划器纯函数测试。
再发射器加校验器测试。
再编排器 skip_llm 测试。
再 CLI 走读。
再假提供者 compact 测试。
再真模型对玩具样本。
再 MDWeb。
再考虑 deep。
倒过来从 deep 开始，你会在工具循环里调试 slug。
请用便宜教室。
便宜教室是 `test_markdown.py`。
它不说话。
它只红或绿。
绿了，生成故事才成立。
成立之后，散文才有资格进门。
进门之后，仍随时可以被 `--skip-llm` 赶出去。
赶出去后，站点还在。
这就是本章要证明的产品。

---

## 8.24 写作者系统提示实际在禁止什么

回到 `DOC_WRITER_SYSTEM_PROMPT` 六条，用生成路径的语言再讲一遍。

front matter 的 title 与 order 不是装饰。
MDWeb 用它们排序与命名。
丢掉它们，校验失败，修复被触发。
修复不是免费的。

不发明，只文档化工具提供的符号。
工具提供的符号来自 `ApiModel`。
`ApiModel` 来自解析器。
解析器来自源码。
发明是对源码撒谎。
读者会信散文。
撒谎的散文比空文档更贵。

清晰短散文，说明目的、参数、返回。
不是写博客。
不是写教程。
API 参考的句子围着名单转。
名单来自第 7 章。

相对 `.md` 链接。
绝对磁盘路径会逃逸或在别人机器上断裂。
HTTP 链接校验器忽略，但也不要靠它们导航内部页。

保留结构化模型里的签名。
签名是合同。
合同被改写成「更可读」的伪代码，读者会把伪代码复制进生产。
那是事故。

修复时只修损坏。
不要借修复之机重写整站文风。
文风是另一次任务。
另一次任务应有自己的 skip 开关。

compact 系统消息更短，精神相同。
两条提示都假定基线已在磁盘。
假定事实来自模型或工具。
假定校验器会检查契约。
若你改提示允许发明「常见辅助方法」，混合抽取解体。
解体后，`--skip-llm` 与启用 LLM 的站点会说出不同的 API。
那是最贵的分叉。
比 CLI 与 HTTP 双引擎更贵。
因为读者会信散文。

---

## 8.25 与 HTTP、CLI 走同一切片时的入口差异

`POST /generate` 以 skip_html、skip_llm、project_name、source_root 能复现 CLI 走读。
`tests/test_api.py` 已经这样做。
你在 curl 里重复，应得到相同页数。

配置来自进程启动容器，不是请求体里的 YAML。
改 local.yaml 后要重启 serve。
CLI 每次 generate 重新 `build_container`。

`main.py` 的 serve 命令：

```python
@app.command("serve")
def serve_cmd(
    host: str = typer.Option("127.0.0.1", help="Bind host"),
    port: int = typer.Option(8000, help="Bind port"),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="YAML config path"),
) -> None:
    container = build_container(config)
    api = create_app(container)
    uvicorn.run(api, host=host, port=port, log_level="info")
```

容器建一次。
请求多次。
这是 HTTP 的生命周期。
生成器仍然是 `orchestrator.run`。
不要因为入口不同就怀疑生成器分叉。
先 diff 两份 markdown 树。
树同，入口只是入口。
树不同，再查请求字段是否真的相同。
`skip_llm` 在 JSON 里是布尔。
字符串 `"true"` 可能不会按你想的那样解析。
用真正的 JSON 布尔。
测试已经示范了正确形状。

CLI 失败时 `typer.Exit(code=1)`：

```python
if result.status is not JobStatus.SUCCEEDED:
    raise typer.Exit(code=1)
```

HTTP 失败时看响应体里的 `status` 与 `errors`。
不要只看 HTTP 状态码。
生成失败常常仍是 200 加 FAILED 体，或 400 加入口校验。
两种都要会读。

---

## 8.26 从一次失败任务读回去的分层

假设 CLI 表显示 FAILED，errors 有一条 `Broken link in python/python_toy.calculator.ops/index.md: ./types/Calculator.md`。

不要先改提示词。
打开该模块页，看链接。
看磁盘上是否有 `types/Calculator.md`。
若文件在别的 slug 下，规划器与发射器编码分叉。
若文件不存在，看计划里是否有这条 relative_path。
计划没有，解析器没给出类型。
计划有而磁盘无，发射跳过了或写到了另一个根。

再假设 errors 有 `Missing heading`。
打开该页。
若只有 `##` 没有 `# `，是润色破坏了 H1。
skip-llm 重生成，看基线是否有 `# Calculator`。
基线有，责任在写作者。
基线无，责任在 `_format_type`。

再假设没有 errors，但 Calculator 页没有 `reset`。
校验不会救你。
diff skip-llm 树。
skip-llm 有而 compact 无，模型删了它。
skip-llm 也无，解析器没收割到。
回到 `ops.py` 看 `reset` 是否真的在。
在而不在模型里，第 7 章回归。
不在源码里，你记错了名单。
名单以源码为准。

分层读回去，是本章最有用的习惯。
习惯一旦形成，提示词就不再是第一反应。
第一反应变成：这是哪一层的句子。

---

## 8.27 本章收束

你现在有完整的施工故事：
从 `ApiModel` 到 `PagePlan`，确定性 Markdown，compact 与 deep 增强，校验与修复，MDWeb HTML，以及把失败类别分开的 python_toy 实验室。
你也有与 `config/default.yaml`、`config/local.yaml.example` 对齐的本地模型旋钮。

书后的附录收集词汇表、文件到章节的索引、练习项目，让这本书仍然是一间你可以走回去的工坊。
若你能不看本章步骤清单就完成 python_toy 走读，你就有资格加一种语言或一个图节点，而不把 LightDocBot 变成提示词堆。

时间顺序用七个字就够：扫、析、划、写、校、渲、终。
图节点有九个名字，其中构建模型节点空。
操作者心智用七个字。
够了，就可以收工去附录。

请把那条 generate 命令留在终端历史里。
它是这本书的实验课签到。
签到了，才算读完生成。
没签到，只是读了菜单。
菜单在 `main.py`。
菜在你指定的 markdown 目录。
请去做菜。
菜凉了可以再 generate。
再 generate 是便宜的。
便宜来自玩具样本很小。
很小是设计。
设计让本章可以在一堂课里跑完。
跑完，合上书，去改你自己的智能体。
改的时候记得：先地板，后散文，最后皮肤。
三步颠倒，生成会变成表演。
表演不能 `--skip-llm`。
能 skip 的才是产品。
LightDocBot 能 skip。
你的也能。
若不能，回到规划器，问站点地图是否还在模型手里。
还在，就有救。
不在，先把地图抢回来。
抢回来的动作叫 `PagePlanner`。
动作很短。
`page_planner.py` 不到一百行。
一百行决定整站形状。
请爱这一百行。
然后才爱提示词。
稳的东西先跑。
跑完再让模型说话。
模型说话时，校验器听着。
听着，是生成闭环。
闭环结束本章。
附录见。
)
