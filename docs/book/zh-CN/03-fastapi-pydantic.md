---
title: FastAPI 与 Pydantic 教程
order: 3
---

# 第 3 章 — LightDocBot 中的 FastAPI 与 Pydantic

当你第一次听到“给智能体加一个 API”时，脑海里浮现的往往是
一条 POST 路由：客户端丢进一段提示词，服务端把它转发给模型，
再把补全原样送回去。这个画面很常见，也几乎总是错误的第一步。

真正的第一步不是选框架，而是分清两类值。一类值属于领域真相：
一次文档任务要扫描哪棵源码树、产物写到哪里、要不要调用模型。
另一类值属于传输便利：JSON 里的字符串路径、OpenAPI 里的字段名、
HTTP 状态码。LightDocBot 用 Pydantic 描述这两类值，而 FastAPI
只出现在最外缘，负责把第二类值翻译成第一类值。

本章是本书第二部分的第一课。第 1 章讲过产品目标，第 2 章讲过
整洁架构。现在我们终于打开具体文件，看类型如何把那些抽象决定
钉进代码。请把仓库开在书旁，对照 `src/lightdocbot/core/models/`、
`src/lightdocbot/api/` 与 `src/lightdocbot/composition/container.py`。
读完本章，你应能不看笔记就解释：为什么 `GenerateRequest` 不是
`DocJobRequest`，为什么 `/config` 要脱敏，以及为什么 CLI 与 HTTP
共用一个编排器。

## 3.1 先有形状，再有路由

智能体项目要跨越许多边界。YAML 变成配置。CLI 参数变成任务请求。
JSON 变成同一个任务请求。解析器输出变成 `ApiModel`。一次跑完的
结果又变成人类与机器都要理解的对象。每次跨越都是一次“形状可能
悄悄改变”的机会。

没有声明形状时，你会得到一团字典雾。键时有时无。路径有时是字符串，
有时是 `pathlib.Path`。枚举有时是 `"local"`，有时是拼写错误
`"loccal"`，要到四十秒后写作者里才爆掉。那种延迟失败特别折磨人：
扫描已经结束，解析已经结束，失败却发生在你最不想重跑的地方。

Pydantic 在 LightDocBot 里的价值不是时髦，而是每个边界都能尽早
拒绝胡说。在 `core/models` 里，模型描述应用含义。在 `api/schemas.py`
里，模型描述客户端可通过 HTTP 收发的内容。两层用同一库，却回答
不同问题。核心问文档任务需要什么。HTTP 问什么可安全、方便地序列化。

若从零搭建同类系统，请在安装 FastAPI 之前先创建领域模型。能在
单元测试里构造的 `DocJobRequest`，比一条接受无类型 dict 的
`/generate` 路由更有价值。路由可以明天再加。契约一旦被三个入口
共用，再改就要付兼容税。

下面这个最小例子只存在于本章，用来把“先有形状”说成可运行的
直觉。它不是 LightDocBot 的源码，但故意模仿 `DocJobRequest` 的
精神：必填根路径、可选输出、两个布尔开关。

```python
from pathlib import Path

from pydantic import BaseModel, Field


class MiniJob(BaseModel):
    """教学用的任务请求：先声明形状，再谈路由。"""

    source_root: Path
    markdown_dir: Path | None = None
    skip_llm: bool = False
    project_name: str | None = Field(
        default=None,
        description="显示名；缺省时由扫描根目录名补上",
    )


job = MiniJob(source_root=Path("samples/python_toy"), skip_llm=True)
print(job.source_root.name)  # python_toy
print(job.model_dump())
```

运行这段代码时，请故意传错类型，例如把 `skip_llm` 写成字符串
`"yes"`。Pydantic v2 会尝试合理转换，但无法理解的值会立刻抛出
`ValidationError`。这种“进门就失败”的体验，正是你希望配置加载
与 HTTP 入口拥有的体验。等模型已经写了半个站点再失败，代价高得多。

## 3.2 为什么核心模型与 API Schema 都用 Pydantic

有人会问：既然已经用了 Pydantic，为什么不让 FastAPI 直接吃
`DocJobRequest`？少一层映射，代码更短。LightDocBot 拒绝了这条捷径，
理由很具体，不是仪式。

第一，JSON 没有原生路径类型。HTTP 客户端送来的是字符串。领域层
希望拿到已经 `expanduser`、已经 `resolve` 的 `Path`，并且知道
源码根确实是目录。把这些文件系统规则塞进给 OpenAPI 看的模型里，
会让 schema 承担它看不见的世界。

第二，HTTP 表面应当比领域表面更小。`DocJobRequest` 有 `config_path`，
供 CLI 记录操作者意图。FastAPI 的 generate 路由根本不设置这个字段，
因为进程启动时配置已经固定。若让同一个模型服务两个入口，字段的
“有时有、有时无”会变成文档谎言。

第三，命名可以各自演化。也许将来 HTTP 想把 `source_root` 改成
`repo_path`，以迁就某个前端。领域层不必跟着改。防火墙存在的意义，
就是两边都能改，只要映射函数还认识彼此。

第四，测试想构造领域对象时，不应被迫伪造 HTTP 头或 JSON。
`tests/test_orchestrator.py` 直接 `DocJobRequest(...)` 再调用
`orchestrator.run`。这才是门面的用法：入口可以很多，任务形状只有一个。

请把下面两份真实模型并排打开。左边是领域，右边是传输。注意路径
类型、缺席字段，以及默认值如何对齐却并不等同。

```python
# 领域：src/lightdocbot/core/models/job.py（摘录，教学重排）
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field

from lightdocbot.core.enums import JobStatus, LlmMode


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

```python
# 传输：src/lightdocbot/api/schemas.py（摘录，教学重排）
from pydantic import BaseModel, Field

from lightdocbot.core.enums import JobStatus, LlmMode


class GenerateRequest(BaseModel):
    source_root: str = Field(..., description="Path to the project source root")
    markdown_dir: str | None = None
    html_dir: str | None = None
    project_name: str | None = None
    site_title: str | None = None
    llm_mode: LlmMode | None = None
    skip_html: bool = False
    skip_llm: bool = False


class GenerateResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str | None = None
    markdown_dir: str | None = None
    html_dir: str | None = None
    project_name: str | None = None
    languages: list[str] = Field(default_factory=list)
    module_count: int = 0
    type_count: int = 0
    page_count: int = 0
    errors: list[str] = Field(default_factory=list)
    llm_mode: LlmMode | None = None
```

两份清单看起来像复制粘贴。请把这种相似当作警告，而不是懒惰的证据。
相似是因为它们描述同一次任务；不同是因为它们站在不同边界上。
`GenerateRequest` 没有 `config_path`。所有路径都是 `str`。
`GenerateResponse` 把 `Path` 变回字符串，并把 `source_root` 省略掉——
客户端刚刚才把它送来，再回传一次没有产品价值，却可能泄漏解析后的
绝对路径。LightDocBot 选择不回传源码根。这是一个安静的隐私决定。

## 3.3 十分钟理解 Pydantic v2 的课堂用法

如果你是第一次认真用 Pydantic，不必先读完整本官方文档。对本章
足够的子集很小：`BaseModel`、类型注解、默认值、`Field`、
`model_validate`、`model_dump`、`model_copy`。LightDocBot 几乎只
使用这些。它没有把校验逻辑写成迷宫般的 `@field_validator` 堆。
能用类型系统说清的，就用类型系统说清。

`BaseModel` 子类的每个带注解字段都会参与校验。构造时传入的数据
会被转换成注解类型。缺省值在未提供时填上。`Field(default_factory=list)`
很重要：可变默认值不能写成 `errors: list[str] = []`，否则所有实例
会共享同一个列表。LightDocBot 在 `DocJobResult.errors`、
`GenerateResponse.languages` 等处都遵守这条纪律。

`model_validate` 接受 dict（或已是模型的对象），按注解构造实例。
配置加载走这条路：YAML 先被读成嵌套 dict，再 `AppSettings.model_validate(raw)`。
`model_dump` 反向把实例变成 dict，便于日志或调试。`model_copy(update={...})`
在不破坏原对象的前提下派生新实例。编排器正是用它把解析后的
`llm_mode` 写回请求：

```python
# 教学摘录：DocumentationOrchestrator.run 开头
mode = request.llm_mode or self._settings.llm.mode
request = request.model_copy(update={"llm_mode": mode})
```

这三行值得慢慢看。请求可能没带 `llm_mode`。设置里一定有默认模式。
编排器不修改调用者手里的原对象，而是派生一份已经规范化的请求。
之后流水线状态里保存的是这份规范化请求。测试与日志看到的模式，
就是实际将生效的模式，而不是“未填写”。

再看一个只属于本章的小练习，用来感受嵌套校验。想象你要描述一个
本地模型端点。端点有 URL、模型 id、是否关闭思考。外层设置再嵌套
这个端点。只要内层某个字段类型错了，外层 `model_validate` 也会失败，
并且错误路径会写成 `llm.local.base_url` 这种点号路径。这正是 YAML
出错时你希望看到的信息。

```python
from pydantic import BaseModel, Field, ValidationError


class Endpoint(BaseModel):
    base_url: str = "http://127.0.0.1:8080/v1"
    model: str = "local-model"
    disable_thinking: bool = False


class LlmToy(BaseModel):
    temperature: float = 0.2
    max_tokens: int = 512
    local: Endpoint = Field(default_factory=Endpoint)


try:
    LlmToy.model_validate({"temperature": "hot", "local": {"model": 3}})
except ValidationError as exc:
    print(exc)
```

把这段跑一遍。你会看到不止一处错误被一起报告。配置系统最怕的是
“修完一处再爆下一处”。集中报告能让操作者一次改完 YAML。

## 3.4 领域模型地图：core/models 里住着什么

`src/lightdocbot/core/models/` 不是一个杂物抽屉。它按文档任务的
生命阶段分文件。读目录本身就是在读架构。

`job.py` 描述一次生成任务的输入与输出：`DocJobRequest` 与
`DocJobResult`。CLI 与 FastAPI 都通向这里。这是门面契约。

`config.py` 描述进程级设置：`AppSettings` 及其嵌套的 LLM、MDWeb、
扫描、输出、写作者设置。它不描述某一次任务，而描述这台机器、
这次部署如何做事。

`scan.py` 描述扫描器看见的世界：单个 `SourceFile` 与整棵树的
`ProjectScanResult`。此时还没有 API 符号，只有“哪些文件值得解析”。

`api.py` 描述解析之后的结构化真相：参数、属性、函数、类型、模块，
以及整个项目的 `ApiModel`。写作者可以润色散文，但不能发明这里没有
的名字。

`pages.py` 描述计划中的 Markdown 站点：`PlannedPage` 与 `PagePlan`。
规划器根据 `ApiModel` 决定应存在哪些页。发射器与校验器都服从这份
计划，而不是临时发明文件名。

`__init__.py` 把上述名字再导出一遍，方便 `from lightdocbot.core.models
import DocJobRequest`。它不添加逻辑。这种再导出是包的礼貌，不是
新的抽象层。

从零搭建时，请按这个顺序创建文件：先 `job.py`，再 `config.py`，
再 `scan.py` / `api.py` / `pages.py`。原因很简单。没有任务契约，
你不知道扫描结果要交给谁。没有配置模型，你不知道扫描规则写在哪。
没有 API 模型，页面计划就是空谈。顺序错误时，人会先写路由，再把
dict 一路传到解析器。六个月后你就有了两套互相漂移的字段名。

## 3.5 逐字段阅读 DocJobRequest

`source_root` 是唯一没有默认值的字段。没有源码根，任务不成立。
类型是 `Path`，不是 `str`。这意味着领域层可以立刻调用
`is_dir()`、`iterdir()`、`resolve()`，而不必先猜测分隔符。

`markdown_dir` 与 `html_dir` 可选。缺省时，流水线节点会回退到
`AppSettings.output` 里的默认目录。这种“请求覆盖设置”的层次，
让 CI 能把产物写进临时目录，而不必改 YAML。HTTP 与 CLI 都暴露
这两个旋钮，因为它们属于单次任务，不属于部署。

`project_name` 与 `site_title` 也可选。缺项目名时，解析构建器会用
扫描根目录的名字。缺站点标题时，规划器会用 MDWeb 设置里的标题，
或拼出 `"{project} API Reference"`。可选不是因为它们不重要，而是
因为操作者在赶时间时应能少打几个参数。

`llm_mode` 可选。`None` 表示“听从配置”。编排器会用设置中的
`llm.mode` 填上。CLI 的 Rich 预运行行会打印实际将生效的值，以免
操作者被静默默认惊吓。HTTP 响应也会带回最终的 `llm_mode`。

`skip_html` 与 `skip_llm` 默认 `False`。这是产品默认值：完整任务
会尝试增强与 HTML。教学与 CI 则经常把它们设为 `True`。
`tests/test_orchestrator.py` 与 `tests/test_api.py` 都显式跳过 LLM
与 HTML，因为那些测试要证明的是确定性基线，不是模型服务是否在线。

`config_path` 只由 CLI 填写。它记录操作者传入的 `--config`，但
生效的设置来自 `build_container(config)` 当时加载的 YAML。流水线
不会在任务中途重载配置。FastAPI 路由构造请求时完全不传这个字段，
因此它保持 `None`。解释这种不对称，比假装每个请求都携带私有设置
宇宙更诚实。

请自己在 REPL 里构造两个请求，感受可选字段的默认值：

```python
from pathlib import Path

from lightdocbot.core.models.job import DocJobRequest


cli_like = DocJobRequest(
    source_root=Path("samples/python_toy").resolve(),
    skip_llm=True,
    skip_html=True,
    config_path=Path("config/default.yaml"),
)
http_like = DocJobRequest(
    source_root=Path("samples/python_toy").resolve(),
    project_name="python_toy",
    skip_llm=True,
    skip_html=True,
)
assert cli_like.config_path is not None
assert http_like.config_path is None
print(cli_like.model_dump())
print(http_like.model_dump())
```

这两个对象都能交给同一个 `orchestrator.run`。入口不同，契约相同。
这就是第 2 章所说的门面。

## 3.6 逐字段阅读 DocJobResult

结果对象是任务的对外记忆。它必须同时服务三种读者：终端前的人类、
解析 JSON 的机器、以及六个月后读日志的你。

`job_id` 用 UUID 工厂生成。当前版本并不把任务存进数据库，这个 id
仍然有用：日志、终端表格、HTTP 响应可以对上同一次运行。将来若加
异步队列，id 已经在契约里，不必再发明第二套编号。

`status` 类型是 `JobStatus`。枚举包含 `pending`、`running`、
`succeeded`、`failed`、`cancelled`。生产路径目前主要设置后两个成功
与失败。未使用的状态不是浪费的表演，而是为异步任务预留的词汇。
设计自己的智能体 API 时，宁可在枚举里留诚实的扩展点，也不要六个月
后另发明一套状态词。

路径字段再次使用 `Path`。HTTP 层会把它们转成字符串。计数字段
`module_count`、`type_count`、`page_count` 让调用者不必打开目录
就能知道规模。`languages` 是字符串列表，来自 `ApiModel.languages`
的 `.value`，这样 JSON 里看到的是 `"python"` 而不是枚举对象。

`errors` 是字符串列表，默认空。校验器返回的就是这种纯字符串。
结果对象选择不使用结构化错误码。这是一种教学上的简化：对文档任务
来说，人能读的句子比错误码表更重要。若你的智能体要被另一个程序
自动恢复，可以日后加 `code` 字段，但不要删掉句子。

`message` 是一行摘要。成功时编排器写入 `"Documentation generated"`。
带错完成时写入 `"Completed with errors"`。硬崩溃时编排器捕获异常，
把 `str(exc)` 放进 `message` 与 `errors`。三种情况共用同一形状。
客户端永远知道该读哪些字段。

默认状态是 `pending`。构造空结果时你得到一个尚未运行的任务壳。
流水线的 `finalize` 节点会覆盖它。若图异常退出，编排器会另造一个
`failed` 结果，而不是把半成品 `pending` 对象交出去。调用者不应
看到“说是 pending、其实已经炸了”的含糊状态。

## 3.7 扫描、符号与页面：其余核心模型

任务契约之外，核心还要描述文档任务内部流转的三种中间物。它们同样
是 Pydantic 模型。写作者与 LLM 都不是这些模型的权威。解析器才是。

`SourceFile` 记录一个被发现的文件：绝对路径、相对路径、语言、
字节大小。`ProjectScanResult` 把文件列表、语言列表、跳过的目录
收在一起，并提供 `file_count` 属性。扫描节点只返回 `{scan: ...}`。
此时尚无文档，只有清单。

```python
# 教学摘录：core/models/scan.py
from pathlib import Path

from pydantic import BaseModel, Field

from lightdocbot.core.enums import Language


class SourceFile(BaseModel):
    path: Path
    relative_path: str
    language: Language
    size_bytes: int = 0


class ProjectScanResult(BaseModel):
    root: Path
    files: list[SourceFile] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)
    skipped_dirs: list[str] = Field(default_factory=list)

    @property
    def file_count(self) -> int:
        return len(self.files)
```

`ApiParameter`、`ApiProperty`、`ApiFunction`、`ApiType`、`ApiModule`、
`ApiModel` 组成一棵树。叶子是参数与属性，根是整个项目。字段名字
刻意普通：`name`、`type_name`、`doc`、`visibility`。解析器可以来自
Python AST、C# 文本扫描或 C++ 头文件，但它们必须填进同一形状。
这就是“混合抽取”在类型上的落点。

`ApiModel` 还提供三个查找助手：`find_module`、`find_type`、
`iter_types`。Deep 写作者的 `get_symbol` 工具正是调用前两个。
页面规划器遍历模块与类型来决定站点地图。这些方法很短，却防止每个
调用者自己写一套嵌套循环，并在边界条件下漏掉模块。

`PlannedPage` 描述一页：稳定的 `page_id`、`PageKind`、标题、相对路径、
顺序、可选的语言与符号限定名、大纲、符号引用。`PagePlan` 是页的列表
加上站点标题，并提供 `by_id`。相对路径一旦写入计划，发射器、写作者、
校验器、MDWeb 都必须使用同一路径。模型发明文件名，是文档智能体最
常见的破坏方式之一。LightDocBot 把命名权留在规划器。

请用 `samples/python_toy` 在脑中走一遍这些模型如何接力。扫描得到
`calculator/ops.py`。解析得到模块 `calculator.ops`、函数 `add` 与
`divide`、类型 `Calculator`。规划得到 `index.md`、`python/index.md`、
模块页与类型页。写作先发出带签名的确定性 Markdown。HTTP 结果里的
`module_count` 与 `page_count` 只是这棵接力的摘要。类型从第一秒就
在场，并不是 FastAPI 后加上去的装饰。

## 3.8 作为嵌套契约的配置模型

`AppSettings` 是一棵树，不是一张扁平表。扁平表在二十个键时尚可忍受，
到了本地端点、云端点、MDWeb、扫描排除目录同时出现时，就会变成
“所有键都像全局变量”。嵌套让 YAML 可读，也让校验局部化。
`llm.local.base_url` 有问题时，你希望在加载配置时失败，而不是在
MDWeb 做到一半才失败。

`LlmEndpointSettings` 描述一个 OpenAI 兼容端点：`base_url`、可选的
内联 `api_key`、真正密钥所在的环境变量名 `api_key_env`、模型 id、
`disable_thinking`，以及给厂商特定聊天选项用的 `extra_body`。默认
本地 URL 是 `http://127.0.0.1:8080/v1`。默认模型 id 是占位符
`local-model`。`config/default.yaml` 把真实模型 id 的责任推给
`config/local.yaml`。测试会检查默认文件里没有家目录绝对路径，也没有
把占位密钥写成看起来像真的东西。

`LlmSettings` 持有模式、温度、`max_tokens`，以及 `local` / `cloud`
两个端点。默认模式是 `local`。默认温度 `0.2`，偏保守，适合文档，
不适合故事。`max_tokens` 默认 `512`，因为小 llama.cpp 窗口必须给
提示词留位置。云端端点默认指向 `https://api.openai.com/v1`，并声明
`api_key_env="OPENAI_API_KEY"`。密钥不进 YAML。

`MdWebSettings` 持有 CLI 路径、可选主题路径、站点标题与页脚。
`cli_path` 默认是裸名 `Path("mdweb")`，好让适配器去 `PATH` 里找。
配置加载器对这种裸名不做相对解析。这是一个很小但关键的特例：
把 `mdweb` 解析成项目根下的相对路径，会得到一个并不存在的文件。

`ScanningSettings` 列出包含扩展名与排除目录。默认扩展名覆盖
Python、C# 与常见 C++ 头文件/源文件。排除列表包含 `.git`、
`node_modules`、`bin`、`obj`、`__pycache__`、虚拟环境与构建目录。
这些默认值是产品意见。你的智能体可能要扫 Rust；那是另一份清单，
但仍应作为嵌套模型存在，而不是散落在扫描器常量里。

`OutputSettings` 提供默认 Markdown 与 HTML 目录，相对于项目根。
`AgentSettings` 选择写作者模式、写入重试次数、空响应是否跳过、
以及 compact 提示的上下文字符上限。HTTP generate 体故意不暴露
`writer_mode`。那是部署级选择，不是每次请求的玩具开关。把每个内部
旋钮都放到请求 schema 上，只会制造虚假的灵活性与永久的兼容负担。

配置模型本身不做文件 I/O。加载发生在 `infrastructure/config_loader.py`。
加载器读 YAML、深合并、应用少量环境覆盖，再调用
`AppSettings.model_validate`。它并不把 `pydantic-settings.BaseSettings`
当作主加载器，尽管依赖里可能出现这个包。从零搭建时值得记住：
Pydantic 校验与“从环境读设置”是相关习惯，不是同一个强制基类。
LightDocBot 选择手工分层，因为合并顺序本身就是架构：默认 → 可选
`--config` → `local.yaml` → 环境变量。顺序写错，操作者会追幽灵。

路径字段在校验之后相对项目根解析。这小小的后处理能避免经典缺陷：
配置文件“在我机器上能跑”，只因为进程碰巧在正确目录启动。解析后
可以存在绝对路径；它们不得作为策略进入已提交的 `default.yaml`。

## 3.9 校验、枚举与默认值

`core/enums.py` 里的枚举同时继承 `str` 与 `Enum`。这不是炫技。
字符串枚举在 YAML、JSON、OpenAPI 里都可读，同时在解析时拒绝
拼写错误。`LlmMode` 是 `local` 或 `cloud`。`WriterMode` 是
`compact` 或 `deep`。`JobStatus` 包含五个生命周期值。`Language`
包含 `python`、`csharp`、`cpp`、`unknown`。`PageKind` 包含
`index`、`language`、`module`、`type`。`SymbolKind` 覆盖模块、
命名空间、类、接口、结构体、枚举、函数、方法、属性、字段、构造器。

请看一个教学反例。若你把模式存成自由字符串，下面两行都能通过
Python 类型检查器的某些宽松设置，却会在运行时分叉：

```python
# 反例：不要这样描述模式
payload = {"llm_mode": "loccal"}  # 拼写错误，dict 毫无怨言
```

换成枚举字段后，Pydantic 会在 `model_validate` 时失败。失败发生在
入口，而不是发生在 `OpenAiCompatibleProvider` 已经准备好发 HTTP
的那一刻。把易拼错的词做成枚举，是智能体项目里投资回报最高的
类型工作之一。

校验出现在三个时刻，不要把它们揉成一团。

第一时刻是配置加载。YAML 变成 `AppSettings`。缺节时，嵌套模型的
`default_factory` 会补上。类型错误时，进程在启动就退出。这是你
希望的：错误的本地 URL 不应当等到第一次 generate 才被发现。

第二时刻是 HTTP 入口。JSON 变成 `GenerateRequest`。缺必填字段或
类型无法转换时，FastAPI 自动返回 422，附带 Pydantic 的错误列表。
你的处理器此时尚未运行。不要为了“友好”而关闭这个行为。友好应当
体现在错误字段名清晰，而不是体现在接受胡说。

第三时刻是领域构造之后、编排器之前的额外规则。最典型的一条是
“该路径必须已经是目录”。Schema 无法单独表达它，因为校验模型时
不一定能访问文件系统，也不应当让核心模型去访问文件系统。
LightDocBot 把这条规则放在 FastAPI 处理器里：`Path.expanduser()`，
然后 `is_dir()`，失败则 `HTTPException(400)`。CLI 则靠 Typer 的
`exists=True, file_okay=False` 在更早的地方拦住。同一规则，两处
表达，但都不住在 Pydantic 模型内部。

默认值与校验同样重要。布尔开关默认关闭跳过行为，表示完整任务。
列表默认用 factory 产生空列表，表示“尚无错误”而不是 `None`。
可选路径默认 `None`，表示“请用设置里的默认值”，而不是空字符串。
空字符串是配置系统里特别阴险的值：它在布尔上下文为假，却不是
`None`，路径 API 会对它做出你意料之外的事。加载器会把 YAML 里的
空密钥规范化成 `None`。学习这种卫生。

## 3.10 FastAPI 应用工厂与 AppContainer

`api/app.py` 里的 `create_app` 接受可选的 `AppContainer`。未提供时，
它调用 `build_container()` 自己造一个。工厂把容器放进一个小型闭包
字典 `box`，路由从中读取。这个模式谦逊且可测。

为什么是字典而不是 `app.state`？两者都能用。LightDocBot 选择闭包
字典，是因为路由定义在工厂内部，天然能捕获 `box`。测试可以先构造
容器，再传入。CLI 的 `serve` 可以用显式配置路径构建容器并传入。
没有让导入顺序痛苦的全局单例，也没有在模块顶层创建 FastAPI 实例。
`api/__init__.py` 只导出 `create_app`。导入这个包不会启动服务器，
也不会读 YAML。这是应用工厂模式最容易被忽略的好处。

```python
# 教学摘录：create_app 的骨架
from fastapi import FastAPI

from lightdocbot import __version__
from lightdocbot.composition.container import AppContainer, build_container


def create_app(container: AppContainer | None = None) -> FastAPI:
    app = FastAPI(
        title="LightDocBot",
        description="Generate API reference Markdown and HTML from source trees",
        version=__version__,
    )
    box = {"container": container or build_container()}

    @app.get("/health")
    def health():
        ...

    return app
```

组合本身住在 `composition/container.py`。`AppContainer` 是一个
`@dataclass`，只持有 `settings` 与 `orchestrator`。HTTP 层只需要
这两样：摘要配置，以及运行任务。扫描器、解析器注册表、发射器、
校验器、MDWeb 适配器、LLM 工厂都在 `build_container` 内部构造，
并注入编排器。API 从不直接看见那些协作者。这正是组合根的意义：
HTTP 层不应变成第二张接线图。

请打开 `build_container`，按行读它创建了什么。顺序本身就是文档：
先加载设置，再按设置构造扫描器，再注册默认解析器，再构造与设置
无关的发射器与校验器，再按 MDWeb 设置构造站点生成器，再按 LLM
设置构造工厂，最后把所有协作者交给 `DocumentationOrchestrator`。
若你发现自己想在 `api/app.py` 里 `import ProjectScanner`，停下来。
你正在把组合根拆开，散进传输层。

测试证明这个边界是值得的。`tests/test_api.py` 做的事情几乎像一份
使用说明书：

```python
from fastapi.testclient import TestClient

from lightdocbot.api.app import create_app
from lightdocbot.composition.container import build_container


def test_health_and_generate(python_toy, tmp_path, repo_root):
    container = build_container()
    client = TestClient(create_app(container))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    config = client.get("/config")
    assert config.status_code == 200
    assert config.json()["llm_mode"] == "local"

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
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["page_count"] > 0
```

没有 mock 整个框架。没有启动真实端口。`TestClient` 在进程内调用
ASGI 应用。`skip_llm` 与 `skip_html` 让测试不依赖模型服务与 MDWeb。
这是你为自己的智能体 API 编写的第一类测试：确定性路径必须在没有
网络的情况下为绿。

## 3.11 路由设计：health、config、generate

LightDocBot 的 HTTP 表面故意只有三条路由。小不是因为功能少，而是
因为每个额外端点都会逼出持久化、鉴权、分页或生命周期问题。先把
三条路由做对，比先画一张“未来微服务”蓝图更有用。

`GET /health` 回答进程是否存活，以及它声称的版本。负载均衡需要
这个无聊端点。人类在“服务到底有没有起来”时也需要它。响应模型是
`HealthResponse`：`status` 默认 `"ok"`，`version` 来自
`lightdocbot.__version__`。它不检查模型服务是否在线，也不检查
MDWeb 是否安装。那些检查更重，失败含义也不同。把它们塞进 health
会让编排系统在模型暂时休眠时误杀文档进程。若你需要就绪探针，
请另做 `/ready`，并写清它检查什么。

`GET /config` 返回已脱敏摘要：LLM 模式、本地与云的 base URL、
MDWeb CLI 路径、默认 Markdown 与 HTML 目录。它不返回 API 密钥，
不返回 `api_key_env` 的当前值，不返回 `extra_body`，不返回写作者
系统提示。学会安全地公布配置，是智能体设计的一部分。操作者需要
可见性，以便确认进程连向哪台 llama.cpp。攻击者与随意日志不需要
密钥。实现上它只是把 `box["container"].settings` 的若干字段拷进
`ConfigSummaryResponse`。安全来自白名单，而不是来自“我们记得
删掉密钥”的默契。

`POST /generate` 才是真正的工作。它接受 `GenerateRequest`，校验
源码根，映射为 `DocJobRequest`，调用 `orchestrator.run`，再把
`DocJobResult` 映射为 `GenerateResponse`。处理器是同步的 `def`，
不是 `async def`。长文档任务会阻塞这个 worker。此版本没有后台
任务队列，也没有流式进度通道。这个限制是诚实的。若下一步需要
异步任务，你已有等待中的 `JobStatus` 值，但应有意地加入持久化与
轮询端点，而不是假装 `def generate` 已经是队列。

三条路由都声明了 `response_model`。FastAPI 会用它过滤输出、生成
OpenAPI、并在返回值形状不对时失败。不要把原始 dict 从路由扔出去。
你已经为输出准备了模型，就让框架强制它。

打开浏览器访问 `http://127.0.0.1:8000/docs`（先跑
`lightdocbot serve`）时，你会看到这三条路由的自动文档。这对教学
很友好。请把它当作契约预览，而不是当作产品 UI。真正的调用者是
脚本、CI 与内部工具。它们应当依赖 JSON 形状，而不是依赖 HTML 页面。

## 3.12 一次请求的完整生命周期

我们把 `POST /generate` 从套接字到 JSON 再走一遍。请对照
`api/app.py` 的 `generate` 函数，不要只听叙述。

客户端送来 JSON。也许是这样：

```json
{
  "source_root": "samples/python_toy",
  "markdown_dir": "/tmp/ldb-md",
  "skip_html": true,
  "skip_llm": true,
  "project_name": "python_toy"
}
```

FastAPI 先把它解析为 `GenerateRequest`。若缺 `source_root`，或
`skip_llm` 写成了无法理解的对象，框架在你的代码运行前返回 422。
错误体包含字段位置与失败原因。这是 Pydantic 通过 FastAPI 送给
客户端的礼物。不要在处理器里重复做一遍类型检查。

处理器接着执行 Schema 表达不了的规则。`Path(body.source_root)`
得到一个路径对象，`expanduser()` 让 `~/code/foo` 可用，然后
`is_dir()` 询问文件系统。目录不存在时，抛出 `HTTPException`，
状态码 400，detail 里写明路径。注意这里是 400 而不是 404：对
generate 而言，源码根不是服务器上的 REST 资源，而是请求参数。
400 表示“你的任务描述无效”。404 会让人以为生成结果丢了。

可选输出目录若存在，会被 `Path(...).resolve()` 成绝对路径；若
JSON 里是 `null` 或省略，则保持 `None`，让流水线去用设置默认值。
`project_name`、`site_title`、`llm_mode`、两个 skip 标志原样拷贝。
`config_path` 不出现。

然后发生真正的工作：`box["container"].orchestrator.run(request)`。
编排器规范化 `llm_mode`，为本次运行构造写作者与流水线节点，编译
LangGraph，并用初始状态调用它。图结束时返回带计数、路径、状态、
消息与错误列表的 `DocJobResult`。路由把这些字段拷入
`GenerateResponse`，路径转成字符串，空路径变成 JSON `null`。

成功时 HTTP 200，`status` 为 `succeeded`。校验失败时仍然可能是
HTTP 200，但 `status` 为 `failed`，`errors` 有内容。源码根无效时
根本没有任务对象，只有 HTTP 400。三种结局请在笔记本上画成表。
客户端自动化时，应先看 HTTP 码，再看 `status`，再看 `errors`。
把三者混成“非 200 就是失败”，会漏掉已经写了 Markdown 的部分成功。

下面这段教学代码把映射函数单独写出来。仓库里映射是内联的，因为
只有一处。若你开始有第二处映射（例如队列消费者），就抽出函数，
并给它单测。

```python
from pathlib import Path

from fastapi import HTTPException

from lightdocbot.api.schemas import GenerateRequest, GenerateResponse
from lightdocbot.core.models.job import DocJobRequest, DocJobResult


def to_domain(body: GenerateRequest) -> DocJobRequest:
    source = Path(body.source_root).expanduser()
    if not source.is_dir():
        raise HTTPException(
            status_code=400,
            detail=f"source_root not found: {source}",
        )
    return DocJobRequest(
        source_root=source.resolve(),
        markdown_dir=(
            Path(body.markdown_dir).resolve() if body.markdown_dir else None
        ),
        html_dir=Path(body.html_dir).resolve() if body.html_dir else None,
        project_name=body.project_name,
        site_title=body.site_title,
        llm_mode=body.llm_mode,
        skip_html=body.skip_html,
        skip_llm=body.skip_llm,
    )


def to_http(result: DocJobResult) -> GenerateResponse:
    return GenerateResponse(
        job_id=result.job_id,
        status=result.status,
        message=result.message,
        markdown_dir=str(result.markdown_dir) if result.markdown_dir else None,
        html_dir=str(result.html_dir) if result.html_dir else None,
        project_name=result.project_name,
        languages=result.languages,
        module_count=result.module_count,
        type_count=result.type_count,
        page_count=result.page_count,
        errors=result.errors,
        llm_mode=result.llm_mode,
    )
```

抽出之后，FastAPI 处理器可以瘦到三行：映射、运行、映射。瘦不是
为了好看。瘦是为了让你在代码评审时立刻看见：HTTP 层没有偷偷解析
Python 文件，也没有偷偷拼提示词。

## 3.13 不向客户端撒谎的错误表达

LightDocBot 故意避免巨型异常中间件。Schema 错误归 FastAPI。目录
错误用 `HTTPException`。编排器内部几乎一切都被收拢进 `DocJobResult`。
未捕获的灾难仍可能逸出，变成默认的 500，但寻常路径更偏好结构化
失败，而不是把栈追踪甩到客户端脸上。

这种分层对应三种不同的问题性质。请求根本不成形状，是调用者的错，
用 422。请求形状对、但指向不存在的源码根，仍是调用者的错，用 400。
请求合理、任务跑了、校验发现断链或缺失标题，是文档质量问题，用
200 加 `status=failed`。模型服务崩溃被编排器抓住，也变成失败的
结果对象，而不是未处理异常。只有真正出乎意料的 bug——例如组合根
漏接了依赖——才应当变成 500，因为那时候再假装“任务失败”会掩盖
编程错误。

CLI 的语义与 HTTP 略有不同。Typer 在 `result.status` 不是
`SUCCEEDED` 时以退出码 1 离开，即便磁盘上已有 Markdown。CI 问的是
“文档任务成功了吗？”，不是“是否出现了任何文件？”。HTTP 选择把
JSON 体当作契约，让调用者自己决定是否把 `failed` 当成硬错误。
两种选择都不是普世真理。重要的是选定规则并写清楚。对预期中的
文档问题默默返回 HTTP 500，比显式的失败任务对象更糟。

工具循环常常失败。模型服务会抖。校验器会与写作者争论。若每次抖动
都变成无类型 500，API 消费者无法自动恢复。若每次抖动都变成带错误
列表的类型化结果，他们可以重试、跳过 HTML，或退回确定性模式。
LightDocBot 把这条习惯写进编排器：`graph.invoke` 包在 `try/except`
里，异常变成 `DocJobResult(status=FAILED, errors=[str(exc)])`。
图若跑完却没有 `result` 键，同样制造一个失败对象，消息为
`"Pipeline finished without a result"`。调用者永远拿到同一类型。

请自己写一个会失败的请求，观察分层。把 `source_root` 指向一个
不存在的目录，你应得到 400。把 JSON 里的 `skip_llm` 改成列表，
你应得到 422。指向真实玩具项目但故意破坏输出目录权限，你更可能
得到 200 加失败状态或 500，取决于异常是否在编排器边界被捕获。
把观察到的状态码记下来。这比背诵框架文档更能建立直觉。

## 3.14 Typer CLI 与 FastAPI 如何共用一个门面

把 `main.py` 与 `api/app.py` 一起打开。CLI 的 `generate` 构建容器，
从 Typer 参数构造 `DocJobRequest`，调用同一个 `orchestrator.run`，
再用 Rich 表格打印 `DocJobResult`。`serve` 命令构建容器，传入
`create_app`，再跑 uvicorn。HTTP 没有第二套文档引擎。配置来自
启动 `serve` 时的 YAML，而不是来自每个请求。

这是你自己项目第一天就应复制的模式。先发明门面方法：
`run(request) -> result`。再发明翻译器。CLI 参数是一种翻译。JSON
是另一种。未来的消息队列消费者可以是第三种。若让 FastAPI 直接调用
解析器，你最终会在 CLI 里重复那套逻辑并后悔。

有一处不对称值得再写一遍。CLI 把 `--config` 同时传给
`build_container` 与 `DocJobRequest.config_path`。HTTP 的 generate
不接收配置路径。若你想为每个 HTTP 请求换一套 YAML，当前架构会拒绝
你。拒绝是对的。每请求换配置意味着每请求重建扫描器、解析器、LLM
客户端，也意味着 `/config` 摘要不再代表“这个进程的设置”。想要
多租户配置时，应显式设计配置对象的生命周期，而不是把路径塞进
generate 体权当解决方案。

CLI 章会详细讲 Typer。本章只需记住：两个入口的厚度应当相近。
谁变得更聪明，谁就在偷走编排器的职责。若你发现 `generate` 路由里
出现了提示词字符串，或 CLI 里出现了 `ast.parse`，架构已经在漏水。

## 3.15 OpenAPI、版本与可见的契约

`create_app` 把 `title`、`description`、`version` 传给 `FastAPI()`。
版本来自 `lightdocbot.__version__`，当前是 `"0.1.0"`。health 端点
返回同一个版本字符串。包、HTTP 应用、健康检查共用一个真相来源。
不要在 YAML 里再写一个版本号。

FastAPI 自动生成 OpenAPI。对教学项目这很足够。请打开 `/openapi.json`
看一次，确认 `GenerateRequest` 的 `source_root` 是 string、
`llm_mode` 是枚举、`skip_html` 默认 false。若你在 schema 里看到
本不该公开的字段，说明防火墙漏了。OpenAPI 是契约的镜子。经常照。

可见契约还有一种读者：未来的你。三个月后你想给 generate 加一个
`include_private` 开关。先改领域模型还是先改 HTTP 模型？正确顺序是
先问这是不是每次任务都不同的选择。若是，两边都加，并更新映射。
若不是，只进 `AgentSettings`，HTTP 保持沉默。契约变大很容易，变小
很难。默认保持小。

## 3.16 从零搭建一个迷你同类 API

本节带你用手写一个更小的孪生系统，只为把本章的决定再做一遍。
它不扫描真实语言，只“扫描”一个目录里有多少 `.py` 文件，然后返回
结果。完成后请把它扔掉或留作笔记。目标是肌肉记忆，不是新的产品。

第一步，只写领域模型。不要 import FastAPI。

```python
# mini_job.py
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field


class CountRequest(BaseModel):
    source_root: Path
    skip_hidden: bool = True


class CountResult(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid4()))
    file_count: int = 0
    message: str | None = None
    errors: list[str] = Field(default_factory=list)
```

第二步，写一个门面。它只认识领域模型。

```python
# mini_orch.py
from pathlib import Path

from mini_job import CountRequest, CountResult


class Counter:
    def run(self, request: CountRequest) -> CountResult:
        root = request.source_root
        if not root.is_dir():
            return CountResult(
                message="source_root is not a directory",
                errors=[str(root)],
            )
        files = [
            p
            for p in root.rglob("*.py")
            if not (request.skip_hidden and any(part.startswith(".") for part in p.parts))
        ]
        return CountResult(file_count=len(files), message="ok")
```

第三步，才写 HTTP schema 与工厂。

```python
# mini_api.py
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from mini_job import CountRequest
from mini_orch import Counter


class CountBody(BaseModel):
    source_root: str
    skip_hidden: bool = True


class CountOut(BaseModel):
    job_id: str
    file_count: int
    message: str | None = None
    errors: list[str]


def create_mini(counter: Counter | None = None) -> FastAPI:
    app = FastAPI(title="MiniCounter")
    box = {"counter": counter or Counter()}

    @app.post("/count", response_model=CountOut)
    def count(body: CountBody) -> CountOut:
        source = Path(body.source_root).expanduser()
        if not source.is_dir():
            raise HTTPException(status_code=400, detail="not a directory")
        result = box["counter"].run(
            CountRequest(source_root=source.resolve(), skip_hidden=body.skip_hidden)
        )
        return CountOut(
            job_id=result.job_id,
            file_count=result.file_count,
            message=result.message,
            errors=result.errors,
        )

    return app
```

把这三步与 LightDocBot 对照。你已经复现了：领域与 HTTP 分离、
应用工厂、闭包注入、400 与结果对象两种失败、测试可注入门面。
缺的只是规模。规模不应当改变这个形状。

用 `TestClient` 给迷你 API 写两个测试：一个指向 `samples/python_toy`，
断言 `file_count > 0`；一个指向不存在的路径，断言 400。当你能不看
LightDocBot 源码写出这两个测试时，本章的骨架已经进了手感。

## 3.17 常见错误，以及 LightDocBot 如何躲开它们

把 HTTP 模型与领域模型合成一个。这是最常见的错误。它在第一周显得
干练，在第一轮路径 bug 时开始发臭。LightDocBot 用两份清单加一个
内联映射来躲开。

让路由直接 new 解析器、直接读文件、直接调模型。这会把组合根搬进
传输层。测试必须启动半个宇宙。LightDocBot 的路由只认识容器。

把密钥放进 `/config`。操作者会感谢你的“完整可见性”，直到日志系统
把响应存下来。LightDocBot 用白名单字段。

用 500 表示校验失败。调用者无法区分“程序 bug”与“文档还差几个
标题”。LightDocBot 让任务对象携带错误列表。

在 Pydantic 模型里做文件系统访问。模型突然变得不可在没有磁盘的
环境里构造，单元测试开始需要临时目录。LightDocBot 把 `is_dir()`
留在处理器。

忽略可变默认值。`errors: list[str] = []` 会让两次任务共享同一列表。
第一次失败的错误会鬼打墙似地出现在第二次成功的结果里。使用
`Field(default_factory=list)`。

把枚举写成自由字符串。YAML 里的一次拼写错误会变成一次昂贵的运行。
使用 `(str, Enum)`。

为每个内部开关增加 HTTP 字段。OpenAPI 变成设置文件的劣质复制。
LightDocBot 把写作者模式留在 YAML。

启动时在模块顶层创建全局 `app = FastAPI()` 并立刻 `build_container()`。
导入测试工具也会加载 YAML、解析路径、也许还去碰 `.env`。应用工厂
把副作用推迟到显式调用。

假装同步 `generate` 已经是任务队列。客户端超时后重试，你会得到两份
互相覆盖的 Markdown。若需要异步，显式加入存储与 `job_id` 查询。
枚举已经为你留了 `pending` 与 `running`。

## 3.18 配置摘要为什么必须是白名单

再花一节只谈 `/config`。智能体项目的配置往往包含四类东西：可以
公开的部署事实、不能公开的密钥、太大而无用的提示词、以及只对
调试有意义的调参。把四类东西一股脑序列化，是最省事的实现，也是
最常见的泄漏。

LightDocBot 公开的是：当前 LLM 模式、两个 base URL、MDWeb CLI 路径、
两个默认输出目录。操作者足以回答“我连的是本地还是云？输出会写到
哪？”。不公开的是：`api_key`、环境变量里读到的实际密钥、
`extra_body`、`disable_thinking` 的细节、写作者系统提示、扫描排除
列表的完整拷贝。后几项并非都是机密，但把它们放进一个“配置摘要”
端点，会让摘要不再摘要。

白名单还有测试价值。`test_health_and_generate` 只断言
`llm_mode == "local"`。它不把整个 settings 树拍成快照。快照会在
每次加字段时破碎，却测不出泄漏。断言少而准，比巨大快照更接近
产品意图。

若你扩展这个端点，请先写一句产品句子：“操作者需要看见 X，以便
完成 Y。”写不出来就不要加字段。能写出来，再把它加入
`ConfigSummaryResponse`，并补一个断言。

## 3.19 同步处理器、uvicorn 与阻塞

`generate` 是普通函数。uvicorn 默认每个 worker 能并发处理多个
异步请求，但同步函数会跑在线程池里，长任务仍会占用一个线程直到
结束。对本地文档工具这通常可接受：操作者一次跑一个仓库，宁愿
等待完整结果，也不愿先拿到一个“进行中”的 id 再轮询。

不可接受的情况是：你把同一个进程既当 HTTP API，又当别人的健康
检查目标，而 generate 可能跑十分钟。health 被堵住时，编排系统会
以为实例死了。缓解方式有几种，本章只要求你认识问题，不要求你
实现。一是把 generate 放到单独的 worker 进程。二是真的引入后台
任务。三是诚实文档：README 写明“这是同步 API，请在客户端设足够
超时”。LightDocBot 目前走第三条，配上 CLI 这条不必超时策略的路。

不要为了“看起来现代”而把处理器改成 `async def`，却在里面调用
同步的 `orchestrator.run`。那会阻塞事件循环，比同步 `def` 更糟。
异步是传染性的。要么编排器整体异步，要么入口保持同步。混着来
只是把阻塞藏进 `await` 语法里。

## 3.20 与第 2 章架构的对应

回到第 2 章的同心圆。圆心是 `DocJobRequest`、`DocJobResult`、
`AppSettings`、`ApiModel`。这些类型不知道 FastAPI。外一圈是
`DocumentationOrchestrator.run`。再外一圈是组合根。最外缘才是
`create_app` 与 Typer。依赖指向圆心：`api/app.py` 导入核心模型与
容器，核心模型不导入 `fastapi`。

用 grep 亲自确认一次。在 `core/` 下搜索 `fastapi`、`typer`、
`httpx`，你不应命中。在 `api/` 下搜索 `ProjectScanner` 或
`ChatOpenAI`，你也不应命中。边界测试不必自动化也能做：眼睛加上
搜索。当某次重构打破规则，CI 可以日后加 import-linter；教学仓库
先用纪律与代码评审。

配置分层也在这一章落地。`AppSettings` 只是形状。`load_settings`
才是分层算法。API 进程在 `create_app` 或 `serve` 时加载一次。
请求期间形状冻结。这解释了为何 generate 不带 `config_path`。
架构章里的句子，在这里变成了字段的缺席。缺席是设计。

## 3.21 练习

练习一。设计、不必急着实现一个 `GET /jobs/{job_id}` 端点，用来
摘要某次已完成的任务。决定响应里该有什么：计数、路径、状态、
错误，也许还有是否使用了 LLM 增强。决定绝不能有什么：原始提示词、
API 密钥、整篇 Markdown。决定端点是否需要存储，因为当前编排器
返回结果后就忘掉它。把“需要存储”写成一段话，看看它如何倒逼
`JobStatus.RUNNING` 与取消语义。练习的意义是让你感受到“再加一条
路由”会多快逼出第 2 章早已预见的生命周期问题。

练习二。为 `GenerateRequest` 设想一个新字段 `include_private: bool`。
列出你必须改动的文件：schema、领域请求、规划器或解析器、测试、
OpenAPI 观感。再列出你不应改动的文件。若清单里出现了 compact 提示
词或 MDWeb 适配器，说明字段的含义还没想清。

练习三。写一个失败测试：对 `/generate` POST 一个缺少 `source_root`
的 JSON，断言 422。再写一个：`source_root` 指向文件而不是目录，
断言 400。最后写一个：指向 `samples/python_toy` 且 `skip_llm` 与
`skip_html` 为真，断言 200 且 `page_count > 0`。把这三个测试当成
API 的最小契约套件。

练习四。把迷你计数 API 的领域模型改成也返回语言猜测：根据扩展名
填 `languages: list[str]`。不要让 FastAPI 路由自己猜语言。语言猜测
属于门面或扫描器。完成后对照 LightDocBot 的 `ProjectScanResult.languages`，
看你的字段命名是否仍与传输层纠缠。

练习五。阅读 `tests/test_config_loader.py`。解释为什么测试禁止
`default.yaml` 出现 `/Users/` 与 `Desktop/`。写三句话说明：运行时
绝对路径可以存在，策略性的已提交绝对路径不可以。把这三句话贴在
你自己项目的配置目录 README 里。

## 3.22 本章小结，以及通向第 4 章的桥

本章的中心句很短。Pydantic 描述形状。FastAPI 翻译形状。编排器
执行形状。三句话叠在一起，才是“智能体的 API”。缺第一句，你会
得到字典雾。缺第二句，领域层会感染传输细节。缺第三句，路由会
变成第二套引擎。

请确认你能用自己的话讲清这些事实：`GenerateRequest` 使用字符串
路径，`DocJobRequest` 使用 `Path`；`config_path` 属于 CLI 记录，
不属于 HTTP；`/config` 是白名单；`/health` 不探测模型；generate
是同步的；校验失败可以是 HTTP 200 加 `status=failed`；测试注入
`AppContainer` 并使用 `TestClient`；核心模型覆盖任务、配置、扫描、
符号与页面计划。

当你能解释为何 `GenerateRequest` 不是 `DocJobRequest`、为何
`/config` 要脱敏、为何 CLI 与 API 共用一个编排器时，你就准备好
进入第 4 章了。在那里，类型化的任务会变成阶段之图。LangChain
只出现在真正需要聊天消息的地方。LangGraph 则给扫描、解析、规划、
写作、校验、渲染这些动词以名字。FastAPI 不会消失，它会安静地
站在图的外面，继续做它最擅长的事：把 JSON 变成 `DocJobRequest`，
再把 `DocJobResult` 变成 JSON。
)
