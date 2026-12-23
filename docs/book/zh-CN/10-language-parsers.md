---
title: 语言解析器机制
order: 10
---

# 第 7 章 — 语言解析器机制（Python、C#、C++）

解析器是 LightDocBot 配得上自称“混合”的地方。
图、写作者与 HTML 主题能打动演示观众。
若符号清单错了，每一段流畅散文都变成负债。
本章走读共享契约与三种语言策略。
深度应足以让你实现第四种语言时不必猜测隐藏假设。

请把这些文件开在旁边：
`src/lightdocbot/core/ports/parser.py`、
`src/lightdocbot/infrastructure/parsing/base.py`、
`parser_registry.py`、
`python_parser.py`、
`csharp_parser.py`、
`cpp_parser.py`、
`application/services/api_model_builder.py`、
`infrastructure/scanning/project_scanner.py`、
`samples/python_toy/calculator/ops.py`、
`samples/csharp_toy/Calculator.cs`、
`samples/cpp_toy/include/calculator.hpp`、
`tests/test_parsers.py`、
`tests/test_scanner.py`。

例子全部来自它们。
不引用网上的语法大全。
三种解析器都是实用取向。
边界会说清楚。
说清楚，用户才原谅；装全能，用户才愤怒。

## 7.1 统一契约：两个问题

`ILanguageParser` 只问两件事。
这个解析器能否处理给定路径？
该文件声明了哪些模块？

```python
class ILanguageParser(ABC):
    def language(self) -> Language: ...
    def can_parse(self, path: Path) -> bool: ...
    def parse_file(self, path: Path, source: str) -> list[ApiModule]: ...
```

`language` 是枚举：python、csharp、cpp。
`can_parse` 通常看后缀。
`parse_file` 接收路径与已经读好的文本，返回零个或多个 `ApiModule`。
返回列表而不是单个模块，是因为一份文件理论上可贡献多个命名空间。
当前三种实现都返回恰好一个模块包装。
列表形状为将来留了门。

`IParserRegistry` 问三件事：注册、解析、列出全部。
应用服务 `ApiModelBuilder` 只依赖这两个端口。
它不 import `PythonParser`。
第 6 章的策略在这里落地成类型。

`ApiModule` 的字段是跨语言公约。
`name` 短名。
`qualified_name` 点号或 `::` 连接的长名。
`language` 枚举。
`doc` 可选文档字符串。
`source_path` 来源。
`types` 与 `functions` 两张表。
C# 样本的自由函数实际被收成静态类型上的方法，模块级 `functions` 为空。
C++ 头文件则既有类型又有自由函数 `add`、`divide`。
Python 两者都有。
公约允许空列表。
不允许换一套完全不同的嵌套 JSON。

## 7.2 模板方法：门闩、委托、软失败

`BaseLanguageParser` 构造时收下扩展名集合并转小写。
`can_parse` 比较 `path.suffix.lower()`。
`parse_file` 包住 `_parse_source`：

```python
def parse_file(self, path: Path, source: str) -> list[ApiModule]:
    try:
        return self._parse_source(path, source)
    except Exception:
        logger.exception("Failed to parse %s with %s", path, type(self).__name__)
        return []
```

语法错误、正则意外、`ast.parse` 失败，都变成空贡献加一段 exception 日志。
任务继续。
这不是无视质量。
这是拒绝让一个坏文件否决整棵树的文档。
打开 `-v` 才能看见这些失败。
统计软失败次数是第 6 章的练习，当前结果对象没有单独计数。

子类禁止重写 `parse_file` 除非有极强理由。
变化应发生在 `_parse_source`。
共享错误策略是模板的全部意义。
三种解析器因此把复杂度预算花在语言现实上，而不是各自发明 I/O 仪式。
它们甚至不读磁盘。
文本由构建器读入。
解析器可以纯函数地测试。

## 7.3 注册表：顺序即策略

`ParserRegistry.with_defaults` 按 Python、C#、C++ 顺序注册。
`resolve` 返回第一个 `can_parse` 为真的解析器。
扩展名几乎不重叠，顺序仍应刻意。
`register` 追加到末尾。
后注册的策略在重叠时不会赢，除非排在前面的都拒绝。
把新语言插到列表前面是显式优先级，应写在 PR 说明里。

没有解析器的文件在 debug 日志被跳过。
`.md`、`.toml`、`.json` 不会让任务失败。
扫描器已经按 `include_extensions` 过滤了一轮。
注册表是第二道。
两道一起，README 进不了 AST。

第一天不要做插件发现。
显式列表可审计。
读取私有源码的工具，必须能讲清环境里到底有哪些解析器。
`all_parsers` 返回副本，调用方修改列表不会捣毁注册表。
小细节，测试友好。

## 7.4 扫描器如何把树变成 SourceFile

解析之前是盘点。
`ProjectScanner.scan` 要求根是目录，否则 `FileNotFoundError`。
它 `rglob("*")` 走路。
目录名落在 `exclude_dirs` 时记入 `skipped_dirs` 并 continue。
文件若相对路径的中间部件落在排除集合，也会被跳过。
这就是 `.venv/lib/ignored.py` 进不了结果的原因。
`tests/test_scanner.py` 写了这个夹具。

后缀必须在 include 集合里。
集合在构造时规范化：没有点则补点，再 lower。
然后用 `_EXTENSION_LANGUAGE` 映射到 `Language`。
未知后缀即便被 include 也会因 UNKNOWN 被丢弃。
当前映射覆盖 py、cs、h、hpp、hh、cpp、cc、cxx。
注意 `.hh` 在解析器扩展里，默认扫描 include 列表在 YAML 里未必含 `.hh`。
这是可对齐的缝。
对齐之前，`.hh` 文件可能根本到不了 C++ 解析器。

`SourceFile` 记录绝对路径、正斜杠相对路径、语言、字节大小。
列表按相对路径排序。
语言集合排序后放进 `ProjectScanResult`。
稳定排序让测试与输出不因文件系统遍历顺序而闪烁。
请保持排序。
闪烁会让页面 order 以外的东西也看起来随机。

`test_scan_python_toy` 断言至少两个文件、含 PYTHON、存在 `ops.py`。
`calculator/__init__.py` 与 `ops.py` 都会被扫到。
`__init__.py` 几乎没有类，解析后模块仍会存在。
构建器稍后按限定名合并。
空模块可以合并进有类的模块，或并排存在，取决于限定名启发式。
下一节会看到 Python 如何从路径推导模块名。

## 7.5 Python：用标准库 ast，不要用正则

`PythonParser` 只认 `.py`。
`_parse_source` 第一句是 `ast.parse(source, filename=str(path))`。
语法不合法就进模板的 except。
合法则遍历 `tree.body` 的顶层节点。
`ClassDef` 进 `_parse_class`。
`FunctionDef` 与 `AsyncFunctionDef` 进 `_parse_function`，kind 为 FUNCTION。
嵌套类、函数内函数默认不作为独立顶层 API 收割。
这是公共表面的实用定义：模块顶层。
装饰器工厂里的内部类不会出现。
文档因此偏向“import 之后能看见的名字”。

模块文档字符串用 `ast.get_docstring(tree)`。
`ops.py` 的模块 doc 是 “Arithmetic helpers for the Python toy sample.”
它会进入 `ApiModule.doc`，再进入确定性 Markdown 模块页。
没有 docstring 则为 None，发射器跳过那段散文。
模型可以补摘要，不得补假函数。

## 7.6 从 ops.py 手工走一遍 Python 抽取

打开 `samples/python_toy/calculator/ops.py`。
顶层函数 `add(left: float, right: float) -> float`。
`_params_from_args` 会跳过 `self` 与 `cls`，这里没有它们。
两个参数都有注解，没有默认值，`is_optional` 为假。
`ast.unparse` 把注解变成 `"float"`。
签名字符串建成 `def add(left: float, right: float) -> float`。
文档字符串 “Return the sum of two numbers.” 进入 `doc`。
`line_number` 来自 AST。
`source_path` 是文件路径字符串。
`visibility` 由 `_visibility("add")` 得到 `public`。

`divide` 类似，文档更长，含 Raises 段。
解析器不把 Raises 解析成结构化异常表。
整段 docstring 原样保留。
发射器整段打印。
这是诚实：我们抽取注释文本，不假装理解 reST 字段。

`Calculator` 是 `ClassDef`。
基类列表为空。
文档字符串说明它跟踪 last result。
类体里的 `__init__` 被识别为 CONSTRUCTOR，因为名字等于 `__init__`。
参数 `initial: float = 0.0`：有默认值，`is_optional` 为真，`default_value` 为 `"0.0"`。
`self` 被跳过。
签名不含 self：`def __init__(initial: float = 0.0) -> None`。
这是给文档看的形状，不是可粘贴回类体的原句。

`value` 带 `@property`。
解析器看 `decorator_list` 里是否有名为 `property` 的 Name，或 attr 为 `getter` 的 Attribute。
命中则不进 methods，而进 properties。
`is_readonly=True`。
类型来自返回注解 `float`。
文档 “Current accumulator value.” 保留。

`add` 方法不是 property，也不是 staticmethod。
它进 methods，kind METHOD。
`reset` 同样。
实例赋值 `self._value` 不会变成字段，因为解析器只看类体顶层的 `AnnAssign` 与 `Assign`。
`self._value` 在 `__init__` 里面，当前实现不深入方法体找实例字段。
于是 `Calculator` 的 properties 主要是 `value` 这个 property，而不是 `_value` 字段。
`tests/test_parsers.py` 断言 props 含 `value`，不要求 `_value`。
测试即规范：公开属性要在，私有实现细节可以不在。

`@staticmethod` 会把 `is_static` 设真。
样本没有静态方法。
`async def` 会设 `is_async`。
样本也没有。
这些分支仍应保留，因为真实仓库会用到。
测试可以补一个迷你字符串夹具，不必放进 samples。

## 7.7 Python 可见性与模块名启发式

`_visibility`：双下划线开头且不以双下划线结尾视为 private；
单下划线开头视为 protected；其余 public。
这是文档意义上的习惯，不是解释器强制。
`__init__` 以双下划线开头也以双下划线结尾，因此是 public。
`_value` 若被收成字段会是 protected。
不要把这套规则当成安全模型。
它只影响参考手册里怎么标注。

`_module_name` 从路径部件推导。
去掉后缀。
若第一段是 `/` 则丢掉（绝对路径根）。
若部件含 `samples`，从 samples 之后截取。
因此 `.../samples/python_toy/calculator/ops.py` 变成 `python_toy.calculator.ops`。
若最后一段是 `__init__`，丢掉，包根更像包名。
`samples/python_toy/calculator/__init__.py` 变成 `python_toy.calculator`。

这些启发式为玩具样本与测试提供稳定名字。
扫描任意大树时，限定名可能仍带多余前缀。
链接能工作，因为规划器与发射器用同一限定名做 slug。
看起来可能不像 Python 的 import 路径。
若你要真正的包名，需要以含 `__init__.py` 的树去猜根，或接受配置里的 `package_root`。
当前没有该配置。
说出边界，比假装 `import python_toy.calculator.ops` 总是合法更重要。
样本碰巧能 import，是因为玩具布局简单。
不是解析器实现了包系统。

## 7.8 Python 参数表的边角

位置仅参数与普通位置参数拼在一起处理。
默认值列表右对齐：`default_offset = len(positional) - len(defaults)`。
这是 AST 的经典布局。
`*args` 变成名字带星号的参数，可选。
仅关键字参数与 `kw_defaults` 对齐，`None` 默认表示必填仅关键字。
`**kwargs` 带双星号。
`unparse` 失败时默认值写成 `"..."`，避免整函数失败。
注解失败则类型为 None。

签名重建用参数的 name、类型、默认值拼接，再加 `async def` 或 `def` 与返回箭头。
它不是 `ast.unparse` 整个函数。
因此装饰器不会出现在签名字符串里。
property 已经分流，不会以 `def value` 出现在 Members。
这是可读性选择。

类体里的 `AnnAssign` 变成 FIELD 属性。
普通 `Assign` 对每个 Name 目标收一个无类型字段。
多元赋值、元组解包不处理。
够用，且不会把 `x = y = 1` 搞成奇怪 API。
过全的字段收割会让文档充满实现噪音。
公共表面优先。

## 7.9 C#：不托管 Roslyn 的结构扫描

`csharp_parser.py` 开篇注释写明：教程友好，识别常见公共 API 形状，不嵌入完整 C# 语法。
这是设计赌注。
赌注允许日后换成 Roslyn 适配器，而不改 `ApiModel`。
今天的实现是正则加花括号匹配。

流程：
`_strip_comments_keep_docs` 去掉块注释、处理 `//`，同时把 `///` XML 文档按行号存进字典。
`_NAMESPACE_RE` 找 `namespace LightDocBot.Samples.CSharp`。
找不到则用文件 stem。
`_TYPE_RE` 找 class/interface/struct/enum。
对每个类型找 `{`，再用 `_find_matching_brace` 切出类体。
类体交给 `_parse_members` 与 `_parse_properties`。

打开 `samples/csharp_toy/Calculator.cs`。
命名空间是 `LightDocBot.Samples.CSharp`。
两个类型：`MathOps` 静态类，`Calculator` 普通类。
测试断言两者都在，`MathOps` 的 kind 是 CLASS，方法含 `Add` 与 `Divide`。
XML `<summary>` 会进入 `doc`。
解析器把 summary 标签尽量剥掉，留下正文。

`MathOps.Add` 匹配 `_METHOD_RE`。
可见性 public，mods 含 static，返回 `int`，名字 `Add`，参数两个 int。
`_parse_params` 按逗号切开，最后一个 token 当名字，前面当类型。
`this`、`ref`、`out` 被粗糙替换掉。
默认值在 `=` 右侧。
签名字符串拼成返回类型、名字与参数类型加名字。

构造函数用 `_CTOR_RE`，要求名字等于类型名。
`Calculator(double initial = 0.0)` 会进 CONSTRUCTOR。
方法正则会跳过名字等于类型名的匹配，避免把构造函数再当方法收一次。
属性正则找 `{ get; }` 或 `{ get; set; }` 形状。
`public double Value => _value;` 是表达式体属性，当前 `_PROP_RE` 要求花括号 accessors。
因此 `Value` 可能进不了 properties。
这是边界。
测试没有断言 C# 的 `Value` 属性一定存在。
Python 测试断言了 `value`。
不对称是诚实：表达式体属性是扫描器尚未覆盖的形状。
若你的仓库大量使用 `=>` 属性，应先扩展正则或换成 Roslyn。
不要假装已经覆盖。

## 7.10 C# 注释剥离如何保住文档行号

块注释用 `/* */` 扫描，跨行时用 `in_block` 状态机，被去掉的行用空行占位，尽量保持行号。
`///` 行累积进 `pending`，在下一个非空代码行把 pending 写入 `docs[line]`。
因此 summary 挂在声明行上。
普通 `//` 在不处于字符串时截断到行尾。
字符串切换靠未转义双引号的粗糙状态。
原始字符串、插值、字符里的引号可以骗过它。
教学样本没有这些花样。
真实企业代码可能会。
失败时模板返回空模块，而不是静默错挂文档到错误方法。
错挂比空更危险。
空至少让你去看日志。
错挂让手册撒谎。

方法正则会把 `if (` `for (` 当成方法吗？
代码显式跳过返回类型为 `if`、`for`、`while`、`switch`、`using`、`catch` 的匹配。
这是正则解析的创可贴。
创可贴该留着，并配注释。
完整文法才是摘掉创可贴的方式。
在那之前，测试应包含一个带 if 的方法体，确保不冒出名为循环的假方法。
样本的方法体很短，但仍有 `if (denominator == 0)`。
测试通过，说明创可贴在样本上够用。

## 7.11 C++：头文件才是发布表面

`CppParser` 认 `.h .hpp .hh .cpp .cc .cxx`。
注释写明聚焦头文件与简单 class/function 形状。
`samples/cpp_toy/include/calculator.hpp` 是主规范。
`src/calculator.cpp` 也会被扫描，若扩展名在 include 列表里。
`.cpp` 在 default.yaml 中。
于是自由函数可能在头与源各出现一次。
构建器按语言加限定名合并模块，函数列表是 extend，不去重。
重叠声明会让 `add` 出现两次。
这是已知保守行为。
优先文档化头文件表面。
若要去重，用名字加签名当键，并测试“头加源”夹具。
现在没有去重，是为了不静默删掉重载。
重载与重复声明在扫描器眼里长得很像。
保守留下，比错误删除好。
页面会吵一点。
吵可以修。
删错修不回。

`_detect_namespace` 找所有 `namespace X {`，用 `::` 连接。
`lightdocbot::samples` 变成限定前缀。
`Calculator` 的 qualified_name 是 `lightdocbot::samples::Calculator`。
自由函数挂在模块 `lightdocbot::samples` 上。
测试断言自由函数含 `add` 与 `divide`，类型含 `Calculator`，方法含 `add` 与 `reset`。

`_CLASS_RE` 允许可选 `template<...>`，然后 class 或 struct 名字与基类。
花括号匹配切类体。
类范围记下来，自由函数搜索时跳过类范围内的匹配，避免把方法再当自由函数。
这是 C++ 解析器相对 C# 多出来的一步。
C# 方法本就在类体里搜。
C++ 还要在文件级搜自由函数。

## 7.12 C++ 可见性标签与字段

类体默认可见性：class 为 private。
代码把每一行改写成 `public||原行` 这种注解，遇到 `public:` 标签就切换。
然后在注解后的文本上跑函数正则与字段正则。
方法拿到标签上的 vis。
字段正则要求 `vis|| type name;` 形状。
`value_` 在 private 段，应被收成 private 字段。
`value()` 是方法。
`explicit Calculator(double initial = 0.0);` 是构造，名字等于类型名，kind CONSTRUCTOR。
析构 `~Calculator` 若存在会当 METHOD。
样本没有析构。

文档收集认 `///`、`//!`、`*` 续行、`/**` 开头。
行号在剥离块注释时靠保留换行对齐。
`/// Adds two floating point numbers.` 应挂到 `add` 声明。
测试没断言 docstring 文本，只断言名字。
你可以补断言，把样本变成更硬的规范。
硬规范让未来重构正则时知道什么不能丢。

参数解析把 `*` `&` `&&` 拆开再拼回类型。
`void` 参数当作无参。
默认值在 `=` 右侧。
复杂默认如构造函数调用会切坏。
简单 `= 0.0` 没问题。
模板与宏超出野心。
说出这句话，放进操作者文档。
用户原谅实用解析器。
不原谅打扮成 clang 的正则。

## 7.13 ApiModelBuilder：读盘、解析、合并

构建器遍历 `scan.files`。
`resolve` 不到解析器则 debug 跳过。
`Path.read_text(encoding="utf-8")` 失败则 warning 跳过。
`parse_file` 得到模块列表，extend 进总表。
然后 `_merge_modules`。

合并键是 `(language.value, qualified_name)`。
第一次见到则深拷贝放入字典。
再见到则 `types.extend`、`functions.extend`。
模块 doc：已有则保留，空则用后来的非空 doc。
最后按语言与限定名排序。

不去重类型名。
同一模块两次贡献两个 `Calculator` 会并排出现。
规划器会为每个 `ApiType` 建一页，可能产生同名路径冲突。
`relative_path` 用 `api_type.name` 而不是完整限定名当文件名。
同目录下两个 `Calculator.md` 会互相覆盖。
这是合并保守与路径短名之间的张力。
玩具样本每种语言一个 Calculator，路径按语言目录分开，不冲突。
混合语言测试把 py 与 cs 放一起，页面在 `python/` 与 `csharp/` 下。
同语言重复类型才是危险。
扩展去重时，决定是按 `qualified_name` 覆盖还是按 name 报错。
报错更安全。
覆盖更安静。
安静可能丢 API。
教学项目里我建议报错或至少 warning。
当前代码两者都不做。
边界写在这里，避免你以为已经安全。

项目名来自请求或 `scan.root.name`。
空扫描得到空模块列表，语言列表也可能空。
规划器仍会产出几乎只有根索引的站点。
不崩溃。
空站点能校验通过与否取决于是否仍有 index 页且发射器写出了它。
规划器总是先写 index。
空项目仍有一页。
这是温和行为。

## 7.14 三种样本作为活规范

Python 玩具教：自由函数、类、构造、property、docstring、类型注解、默认参数、除零文档。
C# 玩具教：命名空间、静态类、实例类、XML summary、异常注释、表达式体属性这一缺口。
C++ 玩具教：命名空间、头文件声明、自由函数、explicit 构造、const 方法、private 字段、`::` 限定名。

`tests/conftest.py` 用仓库根下的 `samples/` 暴露三个 fixture。
解析器测试读真实文件，不在测试里复制一份快照字符串。
样本改了，测试会变。
这是优点：样本与规范同步。
也是约束：不要为了玩把样本改成宏地狱，否则教程崩。
新语言当天加 `samples/<lang>_toy`。
没有夹具的解析器会变成只在作者笔记本上管用的传说。

`__init__.py` 再导出 `Calculator, add, divide`。
解析器会把这些当成……什么？
赋值还是导入？
顶层 `from calculator.ops import ...` 不是 ClassDef 也不是 FunctionDef，当前循环忽略它。
`__all__` 赋值可能变成名为 `__all__` 的字段，若走 Assign 分支——但那是模块级循环，模块级只看 Class 与 Function，不看 Assign。
于是 `__all__` 不进入 API 模型。
很好。
实现细节留在源码，不进参考。

## 7.15 精度边界，请大声说

这些解析器盘点结构。
它们不证明两个签名语义等价。
不展开宏。
不以编译器方式解析重载。
不跟踪运行时注册的插件。
不替代 mypy、Roslyn 分析器或 clang-tidy。
不执行代码。
不导入被扫描项目。
扫描别人的仓库时，不运行其中的 `setup.py`。

它们存在，是为了不让语言模型凭感觉发明方法列表。
因此当模型服务宕机时，基线 Markdown 仍可有用。
有用的程度等于抽取的程度。
漏掉的表达式体属性不会出现在基线里。
模型也不该发明它，因为事实块里没有。
混合抽取的诚实链条：解析器漏 → 模型不应补造 → 文档缺那一项。
缺比谎好。
补全解析器才能补那一项。
不要训练提示词“若你记得 C# 常见写法就加上”。
那会把谎言放回链路。

## 7.16 与规划器、发射器的交接

限定名进入 `PlannedPage.module_qualified_name` 与 `type_qualified_name`。
slug 把 `::` 变成点。
C++ 页面路径里会出现点号而不是双冒号，避免文件系统别扭。
发射器按限定名找回模块与类型。
找不回则 “not found” 页。
解析器改了限定名启发式，路径与查找一起变。
测试 `--skip-llm` generate 能抓住这种漂移：校验器要文件存在，发射器要找得到符号。
三者测试分开写，集成测试把三者绑在 `test_deterministic_markdown_validates`。
改解析器后请跑：
`pytest tests/test_parsers.py tests/test_markdown.py tests/test_orchestrator.py`。
不要只跑自己最爱的那一个。

## 7.17 第四种语言时你会复制什么

复制 `BaseLanguageParser` 子类。
扩展名集合。
`language` 枚举要先加值，否则设置与扫描映射也对不上。
`_EXTENSION_LANGUAGE` 与 YAML include 列表一起改。
`with_defaults` 注册。
样本树。
测试断言两三个稳定符号。
跑离线 generate。
打开 `index.md` 看新语言链接。

抽取算法选最老实的：有官方 AST 就用官方 AST。
没有就结构扫描。
不要第一天接完整编译器，除非团队已经有该工具链。
编译器适配器是合法未来，端口已经等着。
今天先让玩具绿。

语言若以头/源分离为习惯，先定义去重规则再扫描 `.c` 文件。
语言若以包为模块，先定义包根启发式。
语言若文档在外部 XML，先定义 doc 从哪来。
这些决定进解析器，不进提示词。
提示词只看见 `ApiFunction.doc` 是否为空。

## 7.18 常见失败

扫描到 0 文件。
根不对，或扩展名不在 include，或全在 exclude 目录下。
先跑扫描测试思路：打印 `relative_path`。

模块名为空或怪。
Python 路径启发式截错。
看是否从 `samples` 截取，大树没有 samples 段则带一长串目录。
可接受或加 package_root。

C# 方法失踪。
可能是表达式体、可能是泛型约束把正则切坏、可能是预处理器。
用最小复现文件加测试，不要在提示词里描述失踪方法。

C++ 自由函数重复。
头加源。
去重或扫描设置去掉 `.cpp` 只留头。
只留头对库来说常常更正确。

中文注释导致解码错误。
构建器按 UTF-8 读，失败跳过。
转码源文件。
不要在解析器里猜 gbk，除非你愿意把猜测写成设置并测试。

`ast.parse` 因未来语法失败。
升级运行 LightDocBot 的 Python，或放弃那份文件。
解析器跑在 LightDocBot 的解释器里，不是被扫描项目的解释器。
这是重要边界。
扫描 3.12 才有的语法，若 LightDocBot 跑在 3.11，可能解析失败。
`pyproject.toml` 要求 `>=3.11`。
对齐团队版本。

## 7.19 练习

给 Python 解析器加一个测试：嵌套类不出现在 `module.types`。
给 C# 加表达式体属性支持，或显式测试标记 xfail 并写明缺口。
给 C++ 加“仅头文件”模式的设置，默认仍当前行为。
把 `.hh` 加进 default.yaml include，或从 CppParser 去掉，直到两边一致。
为合并器写重复类型警告。
用字符串夹具测试 `_visibility` 的三个分支。
不要为了练习去网上下载别人的语法分析器教程当正文。
练习必须改本仓库。

## 7.20 初学者问题

问：为什么不直接 import 被扫描的 Python 包再 `inspect`？
因为 import 会执行模块顶层代码，可能连接数据库、可能很慢、可能不安全。
AST 是静态的。
静态适合文档机器人。

问：C# 能不能用 `pythonnet` 调 Roslyn？
能，那是新适配器。
端口已准备好。
不要把 Roslyn 类型漏进 `ApiType`。

问：C++ 要不要 libclang？
同样：未来适配器。
今天的正则是教学与中小头文件的折中。

问：能解析 JS 吗？
能，当你加上策略、枚举、扫描扩展、样本与测试。
规划器不需要知道 JS 的 `export`。
它只需要模块与类型。
JS 的“类型”可能是 class 或 typedef。
映射进 `SymbolKind`。
不够就加枚举值。
加枚举是核心变更，要克制。

问：文档字符串必须 Google 风格吗？
不必。
解析器当纯文本。
发射器当纯文本。
风格检查不是本产品。

## 7.21 对照测试把规范读出声

`test_python_parser_extracts_calculator`：
一个模块，语言 PYTHON，函数名集合含 add 与 divide，类型含 Calculator，
方法含 add 与 __init__，属性含 value。

`test_csharp_parser_extracts_types`：
模块语言 CSHARP，类型含 Calculator 与 MathOps，MathOps 是 CLASS，方法含 Add 与 Divide。

`test_cpp_parser_extracts_header`：
语言 CPP，自由函数 add 与 divide，类型 Calculator，方法 add 与 reset。

三份测试就是三种策略的验收合同。
改正则导致合同红，应先怀疑正则，再怀疑样本是否被误改。
不要改测试去迁就更弱的抽取，除非你在缩小产品范围并写进章节边界。
缩小范围是合法产品决定。
偷偷缩小是回归。

## 7.22 解析器日志怎么读

成功扫描：`Scanned <root>: N files, languages=[...]`。
无解析器：debug `No parser for ...`。
读失败：warning `Could not read`。
解析异常：exception `Failed to parse ... with PythonParser`。
这些字符串是排障索引。
CLI `-v` 打开 debug。
INFO 仍能看见扫描摘要。
若 N=0，停在扫描，不要调模型。
若 N>0 但模块数为 0，停在解析。
若模块>0 但某方法缺失，写最小文件复现，加测试。
分层停机，和 CLI 章、LLM 章同一礼貌。

## 7.23 中途收束

契约是 `can_parse` 与 `parse_file → list[ApiModule]`。
模板方法统一软失败。
注册表按顺序选策略。
扫描器按扩展名与排除目录盘点。
Python 用 ast，最强。
C# 用结构扫描，承认表达式体缺口。
C++ 用头文件与可见性标签，承认宏与重复声明。
构建器合并但不去重符号。
样本与测试是活规范。
漏掉优于撒谎。
第四种语言走同一缝：枚举、扫描、子类、注册、样本、测试、离线 generate。

第 8 章接过这些解析器产出的 `ApiModel`，
在 `python_toy` 上跟随它穿过规划、基线发射、增强、校验与 HTML。
解析器若已经把 `divide` 放进模型，生成章就没有资格把它弄丢。
请带着 `ops.py` 的方法名单进入下一章。
名单是地板。
地板不该被散文掀开。

---

## 7.24 把 `ops.py` 映射到 `ApiFunction` 字段

打开 `samples/python_toy/calculator/ops.py` 的 `divide`。
源码是：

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

解析器应当交出接近这样的对象（限定名随扫描根变化，字段精神不变）：

- `name` 为 `"divide"`
- `kind` 为 `SymbolKind.FUNCTION`
- 两个参数，名字分别是 `numerator` 与 `denominator`，类型都是 `float`
- `return_type` 为 `"float"`
- `doc` 含 `Raises:` 与 `ZeroDivisionError`
- `signature` 含参数注解与返回注解
- `is_async` 为假
- `visibility` 为 `"public"`
- `line_number` 指向 `def divide` 那一行
- `source_path` 为文件路径字符串

请在笔记本里打印一次真实对象。
对照这份清单。
缺字段时，先怀疑 `_parse_function` 与 `_params_from_args`，不要怀疑 MDWeb。
生成章会把这些字段画进参数表。
表上的名字必须是 `numerator`，不能是 `a`。

`Calculator.__init__` 还应当让你看见默认值 `0.0` 与 `is_optional=True`。
`self` 必须被跳过。
跳过失败时，参数表会多出一列毫无意义的 `self`。
文档读者会以为调用时要传它。
那是解析器事故，不是文笔事故。

---

## 7.25 Python 类体里的 property 与字段分道

`_parse_class` 对类体节点分三路。

一路是函数。
带 `@property` 或 `.getter` 的进入 `properties`，`is_readonly=True`。
`Calculator.value` 走这里。
`__init__` 的 kind 是构造。
其余是方法。
`@staticmethod` 只影响 `is_static`。

二路是带注解的赋值 `AnnAssign`。
目标是简单名字时，成为 `SymbolKind.FIELD`。
玩具样本的类体里没有这种节点。
`self._value = initial` 在方法体内，不会被当成类字段。

三路是普通 `Assign`。
多个目标各自成为字段。
同样只看类体顶层。

基类列表对每个 `node.bases` 做 `ast.unparse`。
失败则跳过那个基类，不让整个类失败。
这与参数注解的礼貌一致：能展示多少展示多少，不要因为一个奇怪的下标表达式毁掉整页。

嵌套 `ClassDef` 被忽略。
这是精度边界，不是疏忽到需要隐瞒。
测试练习里已经建议你锁定「嵌套类不出现在 `module.types`」。
锁定缺口，缺口才不会在某次「顺便重构」里悄悄变成另一种行为。

---

## 7.26 C# 方法正则为什么要黑名单关键字

```python
if ret in {"if", "for", "while", "switch", "using", "catch"}:
    continue
```

结构扫描把「类型名 + 名字 + 括号」当成方法。
`if (denominator == 0)` 看起来也很像。
黑名单是谦虚。
谦虚比把控制流收进 `MathOps` 的方法列表更安全。
列表一旦收进 `if`，发射器会为它画签名，写作者会为它写散文，站点就会出现一个不存在的 API。

构造正则要求名字与类型名相同，并且后面有 `{`。
`Calculator(double initial = 0.0)` 应被收成构造。
`MathOps` 没有实例构造，静态类上的方法走方法正则。
`Add` 与 `Divide` 的 `is_static` 应来自 `mods` 里的 `static`。
测试没有断言 static 标志。
实验室里请打印。
打印是比断言名单更细的理解。

参数分割按逗号，再按最后一个 token 当名字。
`double numerator` 得到类型 `double`、名字 `numerator`。
`this Foo other` 会先去掉 `this `。
`ref` 与 `out` 同样被去掉前缀。
复杂的 `in` 参数、元组参数、可选参数的完整属性，扫描器不追求。
玩具用不到。
用到那天加测试再加能力。

---

## 7.27 C++ 自由函数搜索必须跳过类体

```python
for match in _FUNC_RE.finditer(cleaned):
    start = match.start()
    if any(lo <= start <= hi for lo, hi in class_ranges):
        continue
```

没有这道门，`Calculator::add` 会同时出现在类型方法里和模块自由函数里。
站点会假装库导出了两个 `add`。
一个是真的自由函数，一个是误收的成员。
读者无法分辨。
类范围记录发生在类匹配循环里，必须先于自由函数循环。
顺序写在源码里，也写在这里。
改顺序就是改产品。

函数正则还会误咬 `if`、`for`、`return`。
实现用返回类型是否以 `class`/`struct` 结尾、名字是否控制流关键字、返回类型是否 `return`/`else` 来过滤。
过滤是启发式。
启发式会漏也会误伤。
误伤时用最小头文件复现，不要一上来就换 libclang。
能用十行头文件说明的 bug，先写十行头文件。

访问标签的内部形式 `public||` 只存在于类体重建文本。
它不应泄漏到 `signature` 字符串里。
实现会把这些前缀从返回类型里替换掉。
若你在生成的 Markdown 里看见 `public||double`，那是回归。
回归测试可以断言签名不含 `||`。

---

## 7.28 构建器读文件的政策

```python
try:
    text = Path(source_file.path).read_text(encoding="utf-8")
except OSError as exc:
    logger.warning("Could not read %s: %s", source_file.path, exc)
    continue
```

只认 UTF-8。
只捕获 `OSError`。
`UnicodeDecodeError` 是 `ValueError` 的表亲，在许多 Python 版本里不是 `OSError`。
因此编码失败可能不被这层接住，而由解析器的 `parse_file` 或更外层处理。
这是一处值得在 fork 里收紧的缝：把 `UnicodeDecodeError` 一并变成 warning 并跳过。
收紧之前，操作者文档应写：源文件请用 UTF-8。

扫描器已经按扩展名过滤。
构建器仍可能遇到注册表返回 `None` 的文件，若扫描 include 比解析器认领更宽。
两边扩展名集合应对齐。
`.hh` 是历史缝：解析器认，默认 YAML include 列表要你自己核对。
核对是第 7.19 练习的一部分。
不一致时，文件会在第二道门被 debug 跳过，看起来像「扫描到了却没文档」。
打开 DEBUG 才能看见。

合并之后的排序保证两次运行模块顺序相同。
相同顺序让 Markdown diff 稳定。
稳定 diff 让 CI 快照成为可能。
构建器不做盘点之外的事，却已经在为发布卫生工作。
排序不是化妆品。

---

## 7.29 解析包的 `__all__` 与谁该 import 谁

```python
# 来自 src/lightdocbot/infrastructure/parsing/__init__.py
__all__ = ["CppParser", "CSharpParser", "ParserRegistry", "PythonParser"]
```

测试可以点名具体解析器。
应用服务不应。
`ApiModelBuilder` 只拿 `IParserRegistry`。
组合根调用 `ParserRegistry.with_defaults()`。
这三条 import 规则被打破时，通常是有人在节点里写了 `PythonParser().parse_file`「为了调试快一点」。
调试快一点会变成永久分叉。
分叉后，注册表里的第四种语言永远走不到那条调试路径。

把规则写成评审口令：
解析器文件之间可以互相当普通函数引用吗？
当前三个策略文件互不 import。
共享的只有基类与核心模型。
C# 与 C++ 各自复制了花括号匹配。
复制难看。
难看比过早抽取「万能扫描工具箱」更安全。
工具箱一旦出现，就会引诱人把语言差异藏进布尔参数。
布尔参数是策略模式失败的气味。

---

## 7.30 实验室：三种玩具一次打印

把第 7.13 节那种 `show()` 函数对三棵树都跑一遍。
你应能用手指着屏幕说：

- Python：自由函数两个，类型一个，属性 `value` 在类型上而不是模块上。
- C#：没有自由函数（扫描器把静态方法留在类型上），类型两个。
- C++：自由函数两个，类型一个，方法含 `add` 与 `reset`。

说得出来，策略就还是策略。
说成「三种语言应该抽出完全一样的名字」，你就把标识符风格当成了库存形状。
库存形状是 `ApiModule`。
标识符是源码的。
文档必须保留源码身份。
`Add` 不要被改写成 `add` 去「统一体验」。
统一是读者的工作，不是解析器的工作。

若 C# 打印里没有 `Value`，不要立刻改测试去删属性断言——测试本来就没锁它。
把它写进你的缺口笔记。
缺口笔记比假装支持更像工程。

读完这些对照，再进入第 8 章。
第 8 章假设你已经相信 `divide` 在模型里。
不相信就不要生成。
生成只会把怀疑变成一整站的漂亮谣言。

## 7.31 把扫描排除再用一次人话解释

`exclude_dirs` 匹配的是路径部件的名字，不是完整相对路径。
名为 `obj` 的目录，无论嵌在哪一层，其中的 `.cs` 都不会进入 `files`。
名为 `objective` 的目录不会被这条规则误伤，因为比较的是整个部件等于 `obj`。
名为 `build` 的包则会误伤。
默认名单偏向常见工具输出，不是语言学。

`skipped_dirs` 只在 `path.is_dir()` 且名字命中时追加相对路径。
它是给日志与将来 UI 看的。
当前 CLI 表格不展示跳过目录。
排障时要看日志或在测试里断言。
`test_scan_excludes_venv` 断言 file_count 为 1，相对路径为 `keep.py`。
请再写一个嵌套排除测试：`src/bin/foo.cs` 应被跳过。
嵌套是生产仓库更真实的样子。

`rglob` 会进入被排除目录去发现它们是目录。
它不会把其中的文件加入结果，因为随后的 `parts` 检查。
对巨大 `node_modules` 仍可能浪费时间。
这是已知的简单实现代价。
优化可以改成 os.walk 并在目录层 prune。
那是扫描器内部的事，不改 `ProjectScanResult` 形状。
形状稳定，解析器才稳。

## 7.32 Python unparse 失败时为什么仍要留下函数

注解节点偶尔会让 `ast.unparse` 抛错，尤其在极旧或极新的语法混合时。
`_annotation_to_str` 捕获异常返回 None。
函数仍然进入模型，只是类型空。
默认值同样：失败则 `"..."`。
产品选择是“名字在，类型可空”，而不是“类型一失败整函数消失”。
参考手册缺类型仍能告诉人有 `divide` 这个名字。
消失才会让模型或人类以为 API 里没有除法。
名字优先。
类型尽力。
文档字符串尽力。
三层尽力，以名字为地板。

`line_number` 用 `getattr(node, "lineno", None)`。
几乎总有。
没有也不炸。
发射器当前不一定把行号写进 Markdown。
行号存在模型里，是为了工具 `get_symbol` JSON 与将来的“跳回源码”功能。
尚未做跳转。
字段先在，功能后到。
这与 `JobStatus.cancelled` 预留同一风格。

## 7.33 C# 类型正则实际吃进了什么

`_TYPE_RE` 允许可选可见性、一串修饰符、然后 kind 与 name，再可选冒号基类。
`public static class MathOps` 会命中。
`sealed`、`abstract`、`partial`、`readonly` 列在 mods 的字符类里。
`record` 不在 kind 列表。
`record class` 不会当 class 收。
这是边界。
样本不用 record。
若团队全是 record，解析器会沉默。
沉默表现为类型计数偏低。
用 `--skip-llm` 看模块页是否列出你记得的名字。
记得的不在，不是模型问题。

基类部分是 `[^{]+` 直到 `{`。
泛型约束 `where T : class` 可能把正则弄乱，尤其当 `{` 距离很远。
花括号匹配相对可靠，前提是字符串里的花括号被简单处理。
`_find_matching_brace` 跟踪双引号与单引号。
原始字符串 `"""` 与插值 `$"...{...}"` 可以骗过深度计数。
教学样本没有插值进类型声明。
企业代码有。
把这句话放进 README 的 C# 段。

enum 与 interface 会进 `kind_map`。
样本只有 class。
加一个接口玩具是好练习。
接口方法可能以分号结束，方法正则已允许 `)` 后是 `{` 或 `;` 或 `=>`。
接口应能部分工作。
请用测试证明，不要用感觉。

## 7.34 C++ 函数正则的假阳性过滤

`_FUNC_RE` 很贪心。
过滤靠：跳过类范围、跳过 ret 以 class/struct 结尾、跳过名字为 if/for/while、跳过 ret 为 return/else。
仍可能把宏调用当成函数。
`ASSERT(x)` 不一定匹配，因为要有返回类型 token。
`void ASSERT(x)` 这种宏会进来。
头文件里的宏地狱是正则的天敌。
对策是缩小扫描范围到 `include/`，或换 libclang。
产品默认包含 `.cpp`，对样本无害，对某些仓库有害。
有害时先改扫描扩展，再考虑换解析器。
改提示词无效。

`const` 方法：qualifiers 组会吃掉 const/noexcept/override/final。
当前 `ApiFunction` 没有 `is_const` 字段。
信息丢了。
丢在模型层，发射器无法写出 `const`。
若 C++ 文档必须区分 const 重载，要扩展模型。
扩展模型是核心变更。
克制。
样本的 `value() const` 仍会出现在方法名单里，只是签名字符串可能含 const，取决于正则把 qualifiers 放哪。
看 `_parse_class_body` 如何拼 signature：`f"{ret} {name}({params})"`，没把 qualifiers 拼回去。
于是 const 在签名里也可能丢。
这是比表达式体属性更安静的缺口。
写进边界。
补签名拼接是小修复。
配测试：`value() const` 的 signature 含 const。
好练习。

## 7.35 混合树测试在教合并键

`test_orchestrator_multi_language_tree` 把 `ops.py` 与 `Calculator.cs` 拷进临时目录。
成功结果 languages 含 python 与 csharp。
两个模块限定名不同、语言不同，合并键不会撞。
页面分居 `python/` 与 `csharp/`。
这是注册表加规划器的联合胜利。
解析器各自为政，模型仍是一个 `ApiModel`。
一个模型喂一个规划器。
一个规划器喂一个发射器。
混合不是“跑两次 LightDocBot”。
混合是一次任务里的多策略。
请不要为每种语言做一条 CLI 命令。
那会回到双引擎。
一次 `generate` 必须能吞混合树。
测试已经锁住这一点。
改注册表时跑它。

## 7.36 源路径与行号给工具看

deep 工具 `get_symbol` dump 整个模块或类型 JSON，包含 `source_path` 与 `line_number`。
模型可以在散文里写“见 ops.py”，但提示词要求不发明 API，没要求必须引用路径。
路径存在于事实块，compact 对类型页 dump JSON 时也会带上。
`max_context_chars` 截断可能切掉后部字段。
行号若在 JSON 尾部，可能被截掉。
截断优先保住名字与签名。
`model_dump_json` 字段顺序由 Pydantic 模型定义顺序决定。
`ApiFunction` 把 signature 放在较后，行号更后。
截断时可能留下名字与参数，切掉签名。
compact 仍要求不发明，草稿里已有确定性签名。
事实块是辅助。
草稿是地板。
解析器既喂事实块也喂草稿（经发射器）。
双重喂养，截断才不可怕。
可怕的是解析器没把名字放进模型，于是草稿也没有。
又回到名字优先。

## 7.37 编码、换行与 CRLF

读取 UTF-8。
Windows 仓库若是 CRLF，AST 与正则通常仍可工作。
行号按 `splitlines` 或 `\n` 计数，C# 剥离用 `splitlines`，C++ 文档收集也是。
CRLF 下 `splitlines` 去掉 `\n` 也去掉 `\r`，行号仍按逻辑行。
花括号匹配在整段文本上，`\r` 当普通字符，一般无害。
不要在解析器里转换换行，除非测试证明有害。
转换会让行号与编辑器对不齐。
对不齐的行号比没有行号更烦。

UTF-8 BOM 可能导致 Python `ast.parse` 仍成功，第一行偏移。
少见。
若遇到，在构建器读盘时 `encoding="utf-8-sig"`。
那是构建器变更，三种解析器同时受益。
好的分层。

## 7.38 小结补强

扫描盘点，注册选择，模板护栏，策略抽取，构建器合并。
Python 最可信。
C# 可信于常见 class 方法。
C++ 可信于简单头文件。
样本锁住可信区。
测试是合同。
合同之外的语法不是 bug，是未实现。
未实现应写进本章与 README。
写进提示词去猜，才是 bug。

带着 `add`、`divide`、`Calculator` 三份名单进入生成章。
三份名单应出现在三份语言的模块页或类型页上。
若生成章弄丢它们，回头查发射器，而不是先怪模型。
`--skip-llm` 是证人。
证人先出庭。
模型后出庭。
解析器是证人的笔录。
笔录在 `ApiModel`。
请保存好。
下一章只许在笔录上写散文，不许改名单。
这就是混合抽取的法庭比喻。
比喻到此为止。
去跑 pytest。
绿了，再打开第 8 章。
红了，先修名单。
名单不对，后面全是戏剧。
戏剧很好看。
参考手册不能靠戏剧。
靠名单。
靠测试。
靠样本。
三靠之后，才轮到 MDWeb 的皮肤。
皮肤再美，没有 `divide`，API 参考就是假的。
假的文档比没有文档更贵。
解析器章存在，就是为了把假挡在门外。
门是 `parse_file`。
门外是正则与 AST。
门内是 `ApiModule`。
请守门。
守门人可以很土。
土是职业。
职业做完，生成章才能优雅。
优雅不在本章。
本章结束在测试绿。
去吧。

## 7.39 三个限定名，写在纸上对照生成结果

跑完 `--skip-llm` 之后，打开 Markdown，把限定名抄下来。
Python：模块名应含 `calculator` 与样本启发式带来的前缀，类型为 `....Calculator`。
C#：模块 `LightDocBot.Samples.CSharp`，类型 `LightDocBot.Samples.CSharp.Calculator` 与 `...MathOps`。
C++：模块 `lightdocbot::samples`，类型 `lightdocbot::samples::Calculator`。

规划器 slug 会把 C++ 的 `::` 变点。
链接里看到点，模型里仍可能是 `::`。
事实块 JSON 用模型里的限定名。
deep 工具 `get_symbol` 必须传入模型里的那个字符串，不是路径里的 slug。
这是初学者易混的两点。
路径是文件。
限定名是符号。
解析器产出符号。
规划器产出路径。
发射器两边都用。
搞混会导致工具永远 Symbol not found。
生成章会再提一次。
这里先钉死：C++ 查符号用 `::`。

把三行限定名贴在显示器边。
生成走读时用它们当路标。
路标来自解析器，不是来自 LLM。
路标错了，全城迷路。
路标对了，散文只是路旁的树。
树可以修剪。
路标不能编。
本章讲路标怎么钉。
钉的工具是 ast、正则、测试。
钉完验收是 pytest 与一次离线 generate。
两份验收都绿，才算钉住。
只绿测试、从不 generate，可能漏掉 slug 与限定名的裂缝。
只 generate、不写测试，样本一改就无人看守。
两份都要。
你现在应当两份都能跑。
若不能，停在本章。
不要带着红测试去写提示词。
提示词修不好红测试。
红测试修不好的，只有解析器。
去修。
修完再翻页。
翻页之后，名单只许被引用，不许被改写。
这是给生成章的交接仪式。
仪式很短。
内容很硬。
硬的是符号。
软的是句子。
请把硬的留下。
软的交给下一章在硬的周围生长。
生长不是替换。
替换名单就是本章失败。
失败很常见。
常见到需要整章预防。
预防结束。
名单在。
可以生成了。

## 7.40 解析器文件该有多长

`python_parser.py` 大约二百七十行。
`csharp_parser.py` 大约三百行。
`cpp_parser.py` 大约三百行。
它们已经比 `main.py` 长。
这是健康的。
语言现实比 CLI 更吵。
再长到上千行仍无测试，就不健康。
健康标准是：样本合同绿、边界写清、软失败统一。
不是行数竞赛。

若你添加第四种语言，新文件允许土，不允许绕过 `ApiModule`。
土在子类内部。
公约在端口。
公约一破，规划器开始 if language。
if language 是解析器失败的气味。
闻到就抽回去。
抽回到策略。
策略交同一形状。
形状在 `core/models/api.py`。
请再扫一眼那些字段名。
字段名就是三种土法必须翻译成的词汇表。
词汇表短，翻译才可能。
短词汇表是礼物。
用它。
不要为每一种语言加一套平行模型。
平行模型是双引擎在领域层的表亲。
拒绝表亲。
接受土法。
接受缺口。
接受测试。
然后把土法的产物交给第 8 章。
第 8 章会把产物变成页面。
页面上的名字，应能在本章的测试断言里找到。
找不到，就还没准备好生成。
找到了，生成只是投影。
投影可以很美。
美不增加函数。
函数来自这里。
这里结束。
真的可以生成了。
请打开 `page_planner.py` 作为第 8 章第一扇门。
规划器不读源码。
它只读 `ApiModel`。
那正是守门成功的标志。
源码已被关在解析器一侧。
生成一侧只看见模型。
看见模型，就可以规划站点。
站点在下一章长出来。
长出来的每一页，都应能回溯到本章的一个符号。
回溯断了，回来修解析器。
回溯在，前进。
前进吧。



