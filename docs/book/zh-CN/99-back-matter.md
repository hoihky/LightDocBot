---
title: 附录
order: 99
---

# 附录

本附录是工坊的抽屉，不是又一门课。
前面各章已经按故事顺序讲完：智能体是什么、LightDocBot 怎样分层、HTTP 与命令行怎样说话、图与写作者怎样跑、Markdown 与配置怎样保持诚实。
这里把同一批想法改成可查找的形状，方便三个月后你听见一个几乎记得的词，能立刻翻到解释、文件与练习。

查**术语表**时，请当自己是第一次听说这个词。
每个词都写成初学者能读完的短文，并跟上一个极小的例子。
例子来自 `samples/python_toy`，或课堂现场发明的对照物。
查**文件到章节索引**时，请当你记得一件事（「重试写在哪」）却不记得路径。
查**两条阅读路径**时，请当你只有一个周末，或当你愿意按文件再走一遍。
查**练习项目**时，请当你已经把第 8 章走读做完，想证明架构是你的，而不是观光留下的印象。
查**故障对照**时，请当你先看见症状，再决定该打开哪一章。
查**许可说明**时，请当你要复制代码或转载教学文字。

术语表里的句子如果和源码打架，相信源码。
这本书是按当前仓库搭起来的课堂。
代码会动。
代码动了，附录也要动。

不要试图一次背完整本附录。
读完一条，打开它点名的文件，然后再说自己「会」这个词。
只会定义不会路径，那是 trivia。
只会路径不会定义，那是 grep。
课堂要两者。

---

## 附录怎样对上全书

简体中文版在 `docs/book/zh-CN/`。
平行的英文版在 `docs/book/en/`。
标题上的「第几章」是课堂编号，不一定等于文件名前缀。

课堂前置对应文件 `00-front-matter.md`，讲怎么读、智能体是什么。
第 1 章对应 `01-overview.md`，讲产品故事。
第 2 章对应 `02-architecture.md`，讲分层、端口与数据流。
第 3 章对应 `03-fastapi-pydantic.md`，讲领域模型与 HTTP 的分界。
第 4 章对应 `04-langchain-langgraph.md`，讲图、compact 聊天与提供者。
第 5 章对应 `05-deepagents.md`，讲 deep 写作者与工具。
第 5b 章对应 `06-typer-cli.md`，讲 `generate` 与 `serve`。
第 5c 章对应 `07-llamacpp-llm.md`，讲本地 OpenAI 兼容宿主。
第 5d 章对应 `08-mdweb-config.md`，讲 Markdown 站点与安全 YAML。
第 6 章对应 `09-patterns-orchestration.md`，讲模式目录与门面。
第 7 章对应 `10-language-parsers.md`，讲三种语言解析器。
第 8 章对应 `11-doc-generation.md`，讲一次任务从扫描到 HTML。
附录对应本文件 `99-back-matter.md`。

有人口头说「第 5d 章」，指的是 MDWeb 与配置，文件是 `08-mdweb-config.md`。
有人口头说「第 8 章」，指的是生成走读，文件是 `11-doc-generation.md`。
错位来自课堂历史：第二部分曾用 5b、5c、5d。
这不是目录坏了。
在 PR 里写「改第 6 章」却去打开 `06-typer-cli.md`，改的就是 CLI，不是模式。
模式在 `09-patterns-orchestration.md`。
口误会改错课。

中文版与英文版各自独立撰写。
不要用机器互译冒充另一份。
冲突时读代码，再回来改书。
书是课堂笔记。
代码是法律。

---

## 术语表

词条按课堂常用顺序排列，而不是按英文字母。
每个词先讲人话，再落到 LightDocBot 的类型或文件，最后给一个小例子。
小例子不是装饰。
本仓库里大多数混乱，都来自两个相邻的词撞在一起。

---

### 端口（Port）

端口是圆心对外许下的诺言。
它只说「我能做什么」，不说「我怎么连网、怎么开文件、怎么拼命令行」。
应用层依赖端口，因此换掉 llama.cpp、换掉 MDWeb、换掉某一种解析器，都不该迫使编排器改 import。
端口住在 `core/ports/`。
现在有扫描、解析、注册表、聊天模型、Markdown 发射、Markdown 校验、站点生成这几份。

初学者容易把端口理解成「多写一层空接口好看」。
空接口确实不好看。
有用的端口是那些挡住了丑陋细节的端口。
`ILlmProvider` 不提 llama.cpp 这个词，因为明天宿主可能换成另一家仍讲 `/v1` 的服务。

课堂小例子：假设你要问「这个仓库有哪些 `.py` 文件」。
端口只问 `IProjectScanner.scan`。
它不关心排除目录写在 YAML 哪一行。
关心排除规则的是适配器。

见第 2 章与第 6 章。

---

### 适配器（Adapter）

适配器是教外来机制说端口话的那份具体文件。
外来机制可能是文件系统、HTTP、子进程，或某种语言自带的 `ast`。
应用只问一个冷静问题。
适配器回答时可以带着超时、PATH 查找、厂商 JSON、正则。
适配器可以丑陋。
端口保持冷静。

在 LightDocBot 里，适配器住在 `src/lightdocbot/infrastructure/`。
`OpenAiCompatibleProvider` 适配聊天补全 HTTP。
`MdWebCliAdapter` 适配子进程。
`ProjectScanner` 适配目录遍历。
三种语言解析器适配语法。
`MarkdownSiteBuilder` 适配「写出看起来像 MDWeb 站点的 UTF-8 文件」。

初学者误区是把每个类都叫适配器。
`PagePlanner` 不是适配器。
它不包厂商。
它是把 `ApiModel` 变成 `PagePlan` 的应用服务。
适配器朝外。
规划器朝内。

课堂小例子：你把计算器源码放在 `/tmp/toy`。
扫描适配器走盘，吐出 `SourceFile` 名单。
解析适配器读名单里的文本。
两者都朝外。
编排器只看见名单与模型，不看见 `os.walk`。

见第 2、5c、5d、6 章。

---

### 门面（Facade）

门面是一个冷静动词，后台再留许多协作者。
调用者不必知道后面有图、有降级、有校验循环。
它把「请做这件事」收成一次方法调用，再把结果收成调用者能检查的对象。

LightDocBot 里至少有三扇门面。
任务门面是 `DocumentationOrchestrator.run`。
写作门面是 `DocumentationWriterAgent.write_site`。
工具门面是 `DocumentationToolset.as_langchain_tools`。
CLI 与 HTTP 都应该走向任务门面，而不是自己拼节点。

初学者误区是在门面里偷偷做扫描细节。
门面可以决定跳过 HTML，可以决定这次不用模型。
它不应该自己 `rglob`。
走盘是扫描端口的事。

课堂小例子：命令行写 `lightdocbot generate samples/python_toy --skip-llm --skip-html`。
Typer 只翻译开关。
真正开跑的是编排器这扇门。
你要调试任务成败，先推开这扇门，而不是先改 Rich 表格的边框。

见第 6 章与第 8 章。

---

### 组合根（Composition root）

组合根是唯一被允许同时认识许多具体类的地方。
它加载设置，把扫描器、注册表、发射器、校验器、MDWeb、LLM 工厂、编排器接好，然后交给入口一个容器。
入口应当只看见容器交出来的东西。

本仓库的组合根是 `composition/container.py` 里的 `build_container`。
它返回 `AppContainer`。
`AppContainer` 目前很小，主要带着 `settings` 和 `orchestrator`。
小是优点。
组合根一旦长成第二个应用层，依赖规则就开始漏。

初学者误区是在 CLI 模块里直接 `PythonParser()`。
那看起来少写几行，却把语言策略焊死在遥控器上。
第四种语言一来，命令行文件也要改。
那不是组合，那是短路。

课堂小例子：把 `build_container` 想成教室后面的接线板。
灯（编排器）只认识插座（端口）。
谁把哪根电线插进插座，只有接线板知道。
学生进门按开关，不必看见电线颜色。

见第 2 章与第 6 章。

---

### 注册表（Registry）

注册表保存「谁能回答这张问券」，并按顺序问「这次谁举手」。
它不是配置文件。
它是运行时的名单。

`ParserRegistry` 就是策略名单。
`with_defaults` 装上 Python、C#、C++ 三个解析器。
`resolve` 线性询问 `can_parse`。
第一个说「我可以」的人获胜。
没有匹配则该文件没有解析结果，任务仍继续。

初学者误区是按文件扩展名在编排器里写一长串 `if`。
`if` 会在第三个语言时开始发臭。
注册表把发臭关在基础设施里。

课堂小例子：给 `ops.py` 找解析器。
Python 解析器看见 `.py`，举手。
C# 解析器不举手。
C++ 解析器不举手。
注册表把文件交给举手的那一个。

见第 6 章与第 7 章。

---

### 策略（Strategy）

在 LightDocBot 里，策略是「同一张问券，多份私密答卷」。
问券是：这个文件里有哪些模块？
Python 用 `ast` 填答卷，C# 用正则加 XML 文档，C++ 用另一套启发式。
对外栏位统一：`can_parse` 加 `parse_file`。

策略与注册表常常成对出现。
策略是答卷写法。
注册表是挑哪份答卷的盒子。
没有盒子，策略只是三个互相不认识的类。

初学者误区是让三种解析器互相 import，以便「复用一段切注释的代码」。
复用应抽到 `BaseLanguageParser` 这种模板方法里。
策略之间不应该拜把子。

课堂小例子：`samples/python_toy/calculator/ops.py` 里的 `add`，与 `samples/csharp_toy/Calculator.cs` 里的 `Add`，最后都要变成 `ApiFunction`。
形状相同，算法不同。
这就是策略。

见第 6 章与第 7 章。

---

### 模板方法（Template Method）

在本仓库里，模板方法的意思是：外层解析仪式共用，只有吃语法的那一口可替换。
`BaseLanguageParser.parse_file` 管仪式：门禁扩展名、软失败、再调用 `_parse_source`。
子类只写真正消化源码的那一步。
读盘失败或解析抛错时，基类返回空列表，整次任务继续往前走。

初学者误区是在子类里再写一遍 try/except 读文件。
那样软失败政策会分叉。
政策分叉后，Python 坏文件被跳过，C# 坏文件却炸掉整次任务。
课堂会以为「C# 更严格」，其实只是有人忘了抄骨架。

课堂小例子：把 `ops.py` 最后一行改成非法语法，保存，跑 skip_llm generate。
你希望看到任务仍成功，只是这个文件没有符号。
那就是模板方法在执行政策，而不是某个解析器心情好。

见第 6 章与第 7 章。

---

### ApiModel

`ApiModel` 是一次扫描之后合并得到的结构化 API 清单。
它带着项目名、根路径、模块列表、语言列表。
它提供 `find_module`、`find_type`、`iter_types` 这类查询。
它不是散文。
它是名单。

写作者可以围绕名单写句子。
写作者不能修改名单里的函数是否存在。
规划器从名单派生站点地图。
发射器从名单填签名表。
校验器目前主要查页面形状，不把名单当封闭世界——那是练习项目里可以收紧的地方。

初学者误区是把 `ApiModel` 存成一大段 Markdown，再让模型去「总结」。
总结会丢字段。
字段丢了，后面所有页都在猜。

课堂小例子：解析 `ops.py` 之后，名单里应有模块级 `add`、`divide`，以及类型 `Calculator` 上的 `add`、`reset` 和属性 `value`。
如果你在 `Calculator.md` 里看见 `multiply`，那不是名单多了，那是散文撒谎。

见第 7 章与第 8 章。

---

### ApiModelBuilder

`ApiModelBuilder` 把许多文件的解析结果收成一份 `ApiModel`。
它做合并、计数、项目名回填。
它不是解析器。
它不认识 `ast`。

合并政策必须保守。
同名模块可以并。
同名类型若来自头文件与实现文件，可能重复出现，直到你做去重练习。
建造者不应该「聪明地猜哪一份才是真的」却不留痕迹。

课堂小例子：C++ 玩具同时有 `calculator.hpp` 与 `calculator.cpp`。
建造者若直接拼接，你可能在名单里看见两次 `Calculator`。
看见两次不要先骂解析器。
先问建造者有没有合并规则。

见第 7 章。

---

### ApiModule / ApiType / ApiFunction

这三者是名单上的层级。
模块（或命名空间）装着自由函数与类型。
类型装着方法、构造与属性。
函数记录挂在模块上或类型上，取决于它是自由函数还是方法。

跨 Python、C#、C++，形状刻意共用。
语言差异被解析器消化，不泄漏成三套领域模型。
`SymbolKind` 会区分函数、方法、构造、属性，但页面种类并不为每个函数单独开一页。

课堂小例子：`add` 在 python_toy 里出现两次。
一次是模块级函数，吃两个参数。
一次是 `Calculator.add`，吃一个 `amount`，改内部累加器。
若文档只写一个 `add`，读者会以为类方法也是二元加法。
名单必须能区分。

见第 7 章。

---

### ApiParameter / ApiProperty

参数是函数签名上的格子：名字、类型注解、默认值、是否可变。
属性是类型上的可查询字段，不一定是普通方法。
Python 的 `@property` 与 C# 属性语法不同，但都应当落到 `ApiProperty`，而不是假装成无参方法。

缺口也要诚实。
C# 玩具里表达式体 `Value => _value` 可能抽不全。
缺口不是耻辱。
用测试把缺口钉住，比假装支持更有用。

课堂小例子：打开 `Calculator.md`，找 `value`。
若基线页写成 `value()`，发射器把属性当成了方法。
那是格式问题，不是解析器「没看见」的问题。
先分清是名单错了还是表格错了。

见第 7 章与第 8 章。

---

### PagePlan / PlannedPage / PageKind

`PagePlan` 是站点地图。
它由规划器从 `ApiModel` 机械派生。
每张 `PlannedPage` 带着相对路径、大纲、符号引用、语言、`order`。
`PageKind` 目前是 index、language、module、type。
没有单独的 function 页。
函数住在模块页或类型页的表格里。

模型禁止发明地图。
deep 写作者可以改已有页的散文，不能新增「大家可能还想看」的路径。
路径规则与 slug 规则必须在规划器与发射器之间一致，否则校验器会喊文件对不上。

课堂小例子：python_toy 应有首页、Python 语言页、`calculator` 模块页、`Calculator` 类型页。
不应有 `divide.md`。
`divide` 是模块页上的一行。

见第 8 章。

---

### PagePlanner

规划器是应用服务，不是适配器。
它把名单变成地图。
它决定谁先谁后（`order` 从 0 递增），决定相对路径，决定一页要引用哪些符号。

改路径规则时，必须同时改发射器里的 slug 辅助函数。
只改一边，站点会写出规划器不认识的文件，或规划出发射器不写的文件。

课堂小例子：若你把类型页改放到 `types/` 子目录，先改规划器，再改发射器，再跑 `tests/test_markdown.py`。
不要先改提示词。
提示词不拥有地图。

见第 8 章。

---

### 基线（确定性 Markdown）

基线是不调用语言模型时仍能写出的、签名准确的站点。
`MarkdownSiteBuilder.emit_deterministic` 就是地板。
`--skip-llm` 的产物就是基线。
散文只能站在地板上。
地板塌了，再漂亮的句子都是事故。

基线页包含 front matter、标题、签名表、占位说明。
占位说明可以枯燥。
枯燥优于编造。
教程与 CI 的第一道命令应当能在没有模型宿主时把地板铺好。

课堂小例子：对 python_toy 跑 skip_llm、skip_html。
打开 `Calculator.md`，应能看见 `add`、`reset`、`value`。
看不见它们，不要去调提示词。
提示词此时根本没上场。

见第 8 章与第 5d 章。

---

### Compact 写作者

compact 是默认 `writer_mode`。
它逐页增强，不给模型工具，并把事实块截断到 `max_context_chars`。
类是 `CompactPageWriter`。
它适合小本地模型。
一页失败就跳过该页，地板留着。
整体失败则门面返回假，地板仍然留着。

compact 不是「低配 deep」。
它是另一种写作策略：一次聊天、一页、无工具循环。
把 compact 硬改成偷偷调工具，你会失去默认路径的可预测性。

课堂小例子：本地 4k 窗口模型给 `Calculator` 写说明。
事实 JSON 太长时，先降 `max_context_chars`，而不是先加 `max_tokens`。
`max_tokens` 管补全长度。
它修不了输入溢出。

见第 4 章与第 8 章。

---

### Deep 写作者

deep 是工具循环写作，可能走 DeepAgents 或 react agent。
它需要更大上下文。
失败应降级到 compact，再不行就回到基线。
它不是默认。
默认必须在小模型与离线环境里仍能交差。

deep 的工具应当少。
能改文件的工具更应当少。
本仓库里真正写盘的工具是 `write_page`。
其余工具只读，用来读页、读符号、看校验错误。
工具若「再扫一次源码」，就把外层图的职责偷走了。

课堂小例子：deep 把 `divide` 的说明写得很生动，却把签名改成三个参数。
校验或符号对照应拒绝。
拒绝之后走修复；修复仍失败，确定性重发射，不要让生动的谎言留下。

见第 5 章。

---

### Writer mode（写作者模式）

`writer_mode` 住在 YAML 的 `agent:` 段，取值 compact 或 deep。
它不是默认 CLI 标志。
命令行可以跳过 LLM，但不能每次随手把模式改成 deep——那会让小模型教室在第一天爆炸。

模式是策略选择，不是质量等级。
有人以为 deep 一定更「智能体」。
本书把智能体定义成「能多次行动并给出可检查结果」的程序。
compact 仍可以是产品。
整个 CLI 更是应用，里面可选地嵌着写作者。

课堂小例子：在 `config/local.yaml` 里写 `writer_mode: deep`，只在你确认宿主窗口够大、工具循环测过之后。
把这一行提交进 `default.yaml`，等于把默认教室改成选修课。
不要那样做。

见第 5 章与第 5d 章。

---

### PipelineState

`PipelineState` 是图上共享的背包。
它是 TypedDict，键要少、要有名字。
现在的键包括请求、扫描结果、API 模型、页面计划、两个目录、校验错误、写作次数、是否用过 LLM、最终结果、错误列表，以及一袋不透明的 `extras`。

背包不是垃圾桶。
把适配器内部的 HTTP 响应塞进 `extras` 过夜，明天就会有节点去翻垃圾袋。
节点应当读写有名字的键。
图才画得清。

课堂小例子：把状态想成接力赛的手提袋。
扫描节点放入 `scan`。
解析节点放入 `api_model`。
规划节点放入 `page_plan`。
没有人把整台电脑塞进袋子。

见第 2 章与第 4 章。

---

### PipelineNodes / 文档图

图把一次文档任务拆成命名阶段：扫、析、构建（当前几乎是通道）、划、写、校、渲、终。
文件在 `application/pipeline/`。
`graph.py` 负责连线。
`nodes.py` 负责每个阶段做什么。
`route_after_validate` 这类条件边决定校验失败后是修复、重写还是放弃。

图的价值是名字。
名字让日志、测试与课堂对得上。
若把所有阶段塞进一个函数，程序仍能跑，书却没法指着「写」这一站讲降级。

课堂小例子：`--skip-llm` 时，写站仍会跑，但写作者应克制调用模型，`used_llm` 应为假。
`--skip-html` 时，渲站不应真的调 MDWeb。
开关是任务级主动降级，不是失败。

见第 4 章与第 8 章。

---

### DocJobRequest / DocJobResult

这是任务的输入与输出领域对象。
CLI 与 HTTP 都必须翻译成它们，而不是让编排器去认识 Typer 或 FastAPI 的类型。
请求里有源码根、可选的 Markdown/HTML 目录、项目名、标题、LLM 模式、两个 skip 开关、可选配置路径。
结果里有状态、计数、路径、错误列表、模式、说明消息。

结果是给操作者与机器同时看的。
人类看 CLI 的 Rich 表格。
机器看 JSON API。
不要让脚本去刮表格边框。

课堂小例子：HTTP `GenerateRequest` 里的字段可以比领域请求更「像 JSON」。
路由层负责翻译。
若你在编排器里 `from fastapi import ...`，圆心已经破了。

见第 3 章与第 5b 章。

---

### JobStatus

状态枚举包括 pending、running、succeeded、failed、cancelled。
当前主路径主要用成功与失败。
其余是异步预留。
预留不等于已经实现任务队列。

不要在结果对象里用自由字符串表示成败。
字符串会漂移。
枚举让 API 与 CLI 共用同一套词。

课堂小例子：校验残留错误时，文件可能已经写在磁盘上，但状态仍应是 failed。
「有文件」不等于「任务成功」。
读者会打开坏页。
宁可红，不要假绿。

见第 3 章。

---

### 混合抽取（Hybrid extraction）

混合抽取是本书的脊柱政策：解析器拥有事实，语言模型拥有必须尊重事实的散文。
漏掉优于撒谎。
结构（有哪些页、页上有哪些符号）由确定性代码决定。
句子由可选的写作者决定。

把整棵源码树塞进一次聊天，让模型「直接写网站」，不是混合抽取。
那是把清单和散文煮成一锅。
一锅汤好喝的时候，你不知道哪一口是盐、哪一口是幻觉。

课堂小例子：模型很想给 `Calculator` 加一节「线程安全说明」。
源码里没有锁，名单里没有相关符号。
正确做法是不写，或写「本类型未声明并发契约」。
错误做法是编一套 mutex 故事。

见第 1 章与第 8 章。

---

### 本地优先（local-first）

本地优先的意思是：默认本地推理、离线基线可用、密钥不进仓库。
它不是「永远不上云」。
它是云必须显式选择。
第一次走读必须能在没有 API 密钥、没有 GPU、甚至没有 MDWeb 二进制的机器上交出基线 Markdown。

本地优先也约束配置形状。
`config/default.yaml` 可提交，必须可移植，不得含家路径与真实密钥。
机器差异放进被 gitignore 的 `local.yaml` 与 `.env`。

课堂小例子：新克隆仓库后，先 `pytest`，再 skip_llm skip_html generate python_toy。
这两步红了，不要先去下载 70 亿参数模型。
模型救不了扫描器。

见前置、第 1 章与第 5c 章。

---

### MDWeb

MDWeb 是外部静态站点生成器 CLI。
LightDocBot 用子进程调用它，超时大约 120 秒。
它可以 `--skip-html` 整段跳过。
Markdown 才是本项目拥有的契约。
HTML 是皮肤。

主题、页脚、导航外观属于 MDWeb。
不要把 CSS 类名写进提示词。
不要让写作者去「顺便」生成 HTML。
写作者甚至不应知道 MDWeb 这个词——那是站点生成端口后面的事。

课堂小例子：基线 Markdown 绿、HTML 红。
先查 `LIGHTDOCBOT_MDWEB_CLI` 与 PATH 上是否真有二进制。
不要回头改解析器。
解析器不渲染网页。

见第 5d 章。

---

### MdWebCliAdapter

这是 `ISiteGenerator` 的子进程实现。
它负责找可执行文件、拼参数、处理超时与非零退出码。
它不解析源码，不写 Markdown 正文，不读 `ApiModel`。

适配器失败应变成任务失败结果，而不是假装已经发布。
操作者需要看见命令与退出原因。
密钥不应出现在这些日志里——MDWeb 本来也不该碰密钥。

课堂小例子：把 `cli_path` 设成一个不存在的命令。
你希望看到清晰失败，而不是空的 html 目录被当成成功。

见第 5d 章。

---

### 工厂（Factory）

工厂在本仓库里是一道只负责构造的门。
`LlmProviderFactory` 根据 `LlmMode` 决定造哪一种聊天模型。
`ParserRegistry.with_defaults` 也是一种集中装配。

工厂存在，是为了不让编排器写死 `ChatOpenAI(...)`。
编排器只问「给我一个满足 `ILlmProvider` 的东西」。
URL、模型 id、超时、`disable_thinking`，都是工厂和适配器的事。

课堂小例子：同一份 `AppSettings`，`llm_mode=local` 走向本地 `/v1`，`cloud` 走向需要真实密钥的云端。
密钥缺了应在云端路径爆炸，而不是静默用 `local-unused` 凑合。

见第 5c 章与第 6 章。

---

### ILlmProvider / OpenAI 兼容

`ILlmProvider` 是聊天模型端口。
方法是 `mode`、`create_chat_model`、`describe`。
实现通过 OpenAI 兼容的 HTTP 形状说话：`/v1/chat/completions` 与 `/v1/models`。
类名里的 OpenAI 指协议，不一定指那一家公司的云。

llama.cpp 是常见的本地 GGUF 宿主。
本项目不把权重链进 Python。
Python 只当 HTTP 客户端。
换宿主时，优先保持 `/v1`，而不是换一套 SDK。

课堂小例子：`curl` 本地 `/v1/models` 得到真实 id，写进 `config/local.yaml`。
继续使用已提交默认里的 `local-model` 占位符，请求会看起来像连上了，其实在叫一个不存在的名字。

见第 5c 章。

---

### disable_thinking

这是端点设置。
为真时，请求里带上让模板关闭思考通道的参数，例如 `chat_template_kwargs.enable_thinking=false`。
针对那些把答案放进旁路通道、让 `content` 看起来像成功却是空的 Qwen 类模板。

初学者会以为「模型连上了但页没变」是写作者 bug。
先看返回 JSON 里有没有 `reasoning_content` 而正文为空。
旁路通道不是产品要的散文。

课堂小例子：同一只本地模型，关掉思考后 compact 开始改页，打开思考后 `used_llm` 为真但页面仍是基线。
先改模板开关，再改提示词。

见第 5c 章。

---

### ILanguageParser / IParserRegistry

语言策略端口是 `can_parse` 加 `parse_file`。
注册表端口是按文件选出策略。
应用层只问注册表，不问某个具体 `PythonParser`。

`can_parse` 是自我介绍，应当便宜。
它通常看扩展名，而不是先把文件读完再决定。
昂贵的语法工作留在 `parse_file`。

课堂小例子：给 `.md` 文件问注册表。
谁都不举手。
扫描器若因扩展名白名单根本没把它放进来，连问都不会问。
两层过滤不要合成一层糊涂。

见第 7 章。

---

### IMarkdownEmitter / IMarkdownValidator

发射器写页。
校验器查页。
实现是 `MarkdownSiteBuilder` 与 `MarkdownSiteValidator`。
写与查必须分开。
校验器写文件，等于既当运动员又当裁判。

发射器总是先写 front matter。
校验器至少要看见 `title:`。
错误字符串是纯文本，带相对路径，既给操作者看，也给修复指令拼接。

课堂小例子：故意删掉某页的 `title:` 再跑校验。
你应得到含路径的错误，而不是一个笼统的 `False`。
deep 修复循环靠这些字符串找到哪一页。

见第 5d 章与第 8 章。

---

### IProjectScanner / ProjectScanResult / SourceFile

扫描端口吃根路径，吐出文件名单。
`SourceFile` 带着路径与语言提示。
`ProjectScanResult` 是这一袋名单加上根信息。
扫描不解析。
解析不扫描。

排除规则来自设置：虚拟环境、构建产物、测试夹具目录等。
漏排除会导致把 `.venv` 里的第三方库写进 API 文档。
那不是「扫描很全」，那是把别人的符号当成你的产品。

课堂小例子：python_toy 很小，扫描结果应能用手指头数完。
若名单里出现 `__pycache__` 或你自己的 `docs_out`，排除规则坏了。

见第 7 章。

---

### ISiteGenerator

Markdown 目录到 HTML 目录的端口。
实现目前只有 MDWeb 适配器。
端口存在，是为了你以后可以接另一套静态生成器，而不改写作者。

课堂小例子：练习项目 H 就是给这个端口再写一个假适配器或另一套 CLI。
假适配器可以只复制文件、写一份 `index.html`。
它仍然证明：发布不是写作。

见第 5d 章与第 6 章。

---

### 核心（Core）

`core` 拥有领域模型、枚举、端口。
它不应打开套接字，不应为密钥读环境变量，不应知道 Typer。
它甚至不应知道 YAML 文件长什么样。
`AppSettings` 描述的是领域里有意义的旋钮；把 YAML 读进这些旋钮，属于基础设施。

核心是圆心。
圆心稳定，边缘才有资格活泼。
智能体项目的边缘会剧烈变化：宿主、开关、主题、新语言。
变化若渗进圆心，每次实验都变成重写。

课堂小例子：在 `core/models/api.py` 里 import `httpx`，圆当场破裂。
目录树看起来仍整齐，依赖规则已经死了。

见第 2 章。

---

### 应用层（Application）

应用层拥有用例与工作流：编排器、图、写作者、规划器、校验策略。
它可以依赖端口和领域模型。
它不应依赖 FastAPI 请求模型，不应自己 subprocess 调 MDWeb，不应自己走盘——除非你承认那是临时脚手架并计划推回适配器。

写作者尤其容易越界。
它一拿到磁盘，就会想「我再读一遍源码确认一下」。
确认是解析器的工作，已经做完了。
再读一遍，幻觉会和事实赛跑。

课堂小例子：在 `compact_writer.py` 里打开 `ops.py`。
这看起来勤奋。
它破坏了混合抽取。
事实应从 `ApiModel` 进入提示词，而不是从磁盘进入写作者。

见第 2 章与第 4 章。

---

### 基础设施（Infrastructure）

基础设施面向messy world：文件、HTTP、子进程、正则、厂商错误码。
它可以丑陋，但必须实现端口。
它不应倒过来依赖 FastAPI 路由，也不应成为第二个领域层。

把丑陋关在这里，是为了让测试能用假对象替换。
compact 写作者的测试用假提供者。
MDWeb 测试在没有二进制时跳过。
这些都依赖「真实世界被挡在适配器后」。

课堂小例子：URL 规范化、超时、非 JSON 响应，都是适配器测试，不是编排器测试。
编排器测试应在假扫描与假解析上证明门面政策。

见第 2 章。

---

### AppContainer / AppSettings / AgentSettings

`AppSettings` 是整份配置的领域形状，内嵌扫描、LLM、MDWeb、agent 等子模型。
`AgentSettings` 只管写作者旋钮：`writer_mode`、`max_context_chars`、`max_write_retries`、空页是否跳过 LLM。
它不是 LLM 的 URL。
URL 在另一段。

`AppContainer` 是组合根交出来的盒子。
`serve` 启动时冻住设置。
`generate` 每次重建容器。
两者差异很小，却能解释「我改了 YAML 为什么 HTTP 服务没变」。

课堂小例子：改 `local.yaml` 里的模型 id 后，已在跑的 `serve` 仍用旧设置。
这不是加载器坏了。
这是冻住。
重启服务，或用 CLI generate 验证新值。

见第 5d 章。

---

### 配置合并 / default.yaml / local.yaml / .env

后写的赢。
文件顺序：`config/default.yaml` → 可选 `--config` → `config/local.yaml`。
然后环境补丁：`LIGHTDOCBOT_LLM_BASE_URL`、`LIGHTDOCBOT_LLM_MODEL`、`LIGHTDOCBOT_MDWEB_CLI`、`LIGHTDOCBOT_MDWEB_THEME`。
然后 Pydantic 校验。
然后相对项目根 resolve。
裸名 `mdweb` 不 resolve，留给 PATH。
列表覆盖是整段替换，不是追加。
`.env` 由 `load_dotenv(..., override=False)` 加载，不覆盖已经导出的变量。

`default.yaml` 是法律：可提交、可移植、禁止家路径与密钥。
`local.yaml` 是你的机器，gitignore。
从 `local.yaml.example` 复制。
`.env` 放密钥，同样 gitignore。
`.env.example` 只放变量名。

课堂小例子：在 default 里写一组 include 扩展名，在 local 里写另一组。
你得到的是 local 那一组，不是并集。
若你以为是并集，第四种语言的扩展名会「时而存在」。

见第 5d 章。

---

### Front matter / order / slug

front matter 是页面顶部 YAML，至少有 `title` 与 `order`。
这是 MDWeb 契约，也是校验器的最低要求。
发射器必须先写它，再写标题与表格。

`order` 管同级排序。
规划器从 0 递增。
`slug` 把限定名变成路径片段：`::` 变点，危险字符被收掉。
规划器与发射器必须用同一套规则。

课堂小例子：C++ 的 `lightdocbot::samples::Calculator` 若 slug 不一致，你会得到规划出来的路径与磁盘上的文件对不上。
先对齐 `_safe_slug`，不要让模型「想一个短一点的文件名」。

见第 5d 章与第 8 章。

---

### 软失败（解析）

单个源文件读失败或解析抛错，应返回空列表并继续任务。
整次任务不应因为一个坏文件而死。
政策写在模板方法里，测试必须钉住。

软失败不是隐藏错误。
日志可以警告。
结果对象可以收集。
但空列表意味着「这份文件没有贡献符号」，而不是「世界结束」。

课堂小例子：在 python_toy 旁放一个 `broken.py`，内容是 `def (`。
扫描会看见它。
解析应跳过。
`add` 与 `Calculator` 仍应出现在站点上。

见第 7 章。

---

### 跳过开关（skip_llm / skip_html）

这是任务级主动降级，不是失败。
`--skip-llm` 只要基线。
`--skip-html` 不调 MDWeb。
教程、CI、课堂第一命令应打开它们。

不要把跳过实现成「节点崩溃后碰巧没跑」。
应在节点里明确检查请求字段。
日志也应写明跳过，以免有人以为写作者罢工。

课堂小例子：只开 skip_html、不开 skip_llm，仍会试图聊天。
宿主没开时，你应看到写作者失败并留下基线，或按政策整体降级。
不要静默交出空散文却报告成功用了模型。

见第 5b 章与第 8 章。

---

### used_llm / write_attempts

`used_llm` 记录这次任务是否真的调用了模型。
`write_attempts` 记录写作或修复转了几圈。
它们是背包上的小牌，方便结果与日志解释「为什么这么慢」或「为什么页还是基线」。

这两字段目前未必全部投影到 HTTP。
把它们带进 `DocJobResult` 是合法的练习，不是现在的承诺。

课堂小例子：skip_llm 跑完，`used_llm` 必须为假。
若为真，说明有人在跳过开关之后仍创建了聊天模型。
那是回归，不是优化。

见第 4 章与第 8 章。

---

### 修复（Repair）

校验失败后，deep 路径可以让模型按错误字符串改页。
次数受 `max_write_retries` 预算。
修失败不应无限循环。
deep 创建失败或调用失败，应降 compact。
deep 修复仍失败，本仓库倾向确定性重发射，而不是再偷偷 compact 一次——两边你都可以选，但必须测试钉住。

修复指令应引用校验器的纯文本错误。
不要让模型自己「再检查一遍风格」。
风格不是本产品的封闭世界。
契约是 title、路径、符号不被发明。

课堂小例子：模型删掉了 front matter。
校验器说哪一页缺 `title:`。
修复提示应把这句话贴回去。
贴回去仍删，就回到基线页。

见第 5 章。

---

### 工具（Tool）

工具是写作者观察或修改世界的受限制动作。
本课堂要求工具少、职责窄。
读页、读符号、读校验错误、写一页。
不要提供「再扫描仓库」或「执行任意 shell」。

工具门面把内部方法包成 LangChain 工具。
包的时候仍要守住：写盘只有一处。
一处写盘，审计才可能。

课堂小例子：给同学演示 deep 时，先把工具名单念出来。
名单长过一屏，就已经违反本书的口味。
python_toy 不需要搜索全网的工具。

见第 5 章。

---

### DocumentationOrchestrator

编排器实现任务门面。
它持有端口与设置，构造图或直接驱动阶段，把异常收成 `DocJobResult`。
图 invoke 抛错时，不应让 CLI 摔出堆栈就结束——至少应有失败结果对象。

编排器是政策的家：何时 skip、何时降级、何时算失败。
政策少，才可讲。
讲不清，先画降级表再改代码。

课堂小例子：离线跑 `tests/test_orchestrator.py`。
门面应在没有真实宿主时仍给出确定结果。
这是整本书的脊柱测试之一。

见第 6 章与第 8 章。

---

### DocumentationWriterAgent / DocumentationToolset

前者是 deep 写作门面。
后者是工具集合。
compact 不走这一对，走 `CompactPageWriter`。
不要让两个写作者共享一个「全能提示词」。
它们的世界模型不同：一个有工具循环，一个没有。

提示词文件是 `application/agents/prompts.py`。
compact 模块顶部也有常量。
改提示词前先跑对应测试。
提示词不是配置主题的地方。

课堂小例子：想改页脚版权，去 MDWeb 主题，不要去 `prompts.py`。
提示词里出现 CSS 类名，就是写作者越权。

见第 5 章。

---

### Typer / Rich 表格

Typer 把命令行翻译成 `DocJobRequest`。
入口在 `src/lightdocbot/main.py`，脚本名在 `pyproject.toml` 的 `[project.scripts]`。
Rich 表格是给人类的结果投影。
机器应走 JSON API。

`generate` 与 `serve` 共用组合根。
差别是生命周期：一次任务对长期进程。
不要在 Typer 回调里实例化解析器。

课堂小例子：想加 `--json`，让表格旁边再打印 `DocJobResult`。
这是练习项目 D。
它不需要新端口。
它需要克制：不要同时发明第二种领域结果对象。

见第 5b 章。

---

### GenerateRequest / GenerateResponse

它们是 HTTP 边界上的 Pydantic 模型，住在 `api/schemas.py`。
路由在 `api/app.py`。
`/generate` 翻译成领域请求，再叫同一扇门面。
`/health` 与 CLI version 共用 `__version__`。

边界模型可以比领域模型更宽松或更窄，但翻译必须显式。
把领域对象直接暴露成 JSON，短期省事，长期会把 HTTP 形状焊进圆心。

课堂小例子：HTTP 客户端传了一个字符串路径。
schema 可以收字符串，路由再变成 `Path`。
不要让 `DocJobRequest` 为了 JSON 而改成字符串。

见第 3 章。

---

### Language / SymbolKind / 可见性启发式

`Language` 枚举列出 Python、C#、C++。
加第四种语言必须先动枚举、扫描映射、YAML include、解析器子类、注册、样本与测试。
`SymbolKind` 区分符号角色。
Python 可见性启发式通常把单下划线开头当非公共。
启发式会错。
错了用测试与样本讨论，而不是在提示词里写「请忽略私有方法」。

课堂小例子：`Calculator._value` 不应成为公共属性页上的明星。
公共明星是 `value` 这个 property。
若文档宣扬 `_value`，启发式或发射器过滤坏了。

见第 7 章。

---

### 建造者（Builder）与脚手架（Scaffold）

建造者逐步收集零件再交付产品：`ApiModelBuilder` 是。
脚手架是临时结构，允许你先跑通再拆。
组合根不是脚手架。
组合根是永久的接线板。
节点里直接 `open()` 可能是脚手架，应当标出来并计划搬走。

课堂小例子：为了演示，你在 `nodes.py` 里临时打印整个 `ApiModel`。
可以。
提交前删掉。
留下去，背包键会变成调试控制台。

见第 6 章。

---

### 条件边

图上不是所有箭头都无条件。
校验之后，错误为空走向渲染或结束；错误仍在且预算还在，走向修复；预算耗尽，走向失败或重发射。
把这些写成函数，例如 `route_after_validate`，课堂才能指着函数讲政策。

课堂小例子：把预算改成 0，deep 修复应立即放弃。
把预算改成很大，坏提示词会让任务转圈。
预算是钱。
钱要可见。

见第 4 章。

---

### 终结节点（Finalize）

最后一站把背包收成 `DocJobResult`。
计数、路径、状态、错误列表在这里变成调用者能拿走的东西。
不要在终结节点里再扫描一次，也不要在这里调模型「写个摘要」。

课堂小例子：练习项目 B 在终结之前插入指标节点，记录各站耗时。
指标可以进 `extras` 或结果字段。
不要进 Markdown 正文。
正文是给 API 读者的，不是给性能仪表的。

见第 4 章。

---

### 交换格式（Interchange format）

本项目与 MDWeb 之间的交换格式是带 front matter 的 Markdown 目录。
不是专有数据库，不是 HTML 碎片，不是聊天记录。
目录可 diff、可进 git（若你愿意）、可被另一套生成器读取。

把交换格式想成教学合同。
合同稳定，两端才能独立演化。
合同里出现绝对家路径，合同就不可移植。

课堂小例子：生成结果应能在另一台没有你用户名的机器上打开。
若 Markdown 里出现家目录绝对路径，加载器或提示词泄漏了机器。
`test_config_loader.py` 会为这类泄漏生气，请让它继续生气。

见第 5d 章。

---

### 模块合并（Merge）

多文件进入同一模块时，建造者要合并函数与类型。
C++ 尤其容易重复声明。
合并应可解释：谁被保留、谁被警告。
静默丢弃会让文档缺方法；静默重复会让页面出现两份相同表格。

课堂小例子：练习项目 G 专门对付 C++ 去重。
在做它之前，先承认玩具里的重复是已知缺口，而不是「C++ 解析器完全坏了」。
缺口与崩溃不同。

见第 7 章。

---

### llama.cpp / local-model / local-unused

llama.cpp 是本地推理常用宿主。
已提交默认里的 `local-model` 是模型 id 占位符，必须换成 `GET /v1/models` 的真实 id。
`local-unused` 是本地模式在没有密钥时的占位字符串，不是秘密。
云端不得用它凑合。

密钥走 `.env` 或已经导出的环境变量，不走已提交 YAML。
日志与异常信息里不要打印密钥。
`lightdocbot doctor` 若你去实现，可以检查 `/v1/models` 与 `which mdweb`，仍不得打印密钥。

课堂小例子：把云端密钥写进 `default.yaml` 并发 PR。
这是事故，不是配置技巧。
预提交钩子与 `default.yaml` 对 `/Users/`、`Desktop` 的拒绝，都是为了让事故更难发生。

见第 5c 章。

---

### max_context_chars / max_tokens / max_write_retries

三个预算，三件不同的事。
`max_context_chars` 截断 compact 事实块与草稿，默认大约 3500。
`max_tokens` 是补全上限，默认大约 512，修不了输入溢出。
`max_write_retries` 是校验修复能转几圈。

初学者最常把第一个问题用第三个旋钮去拧。
窗口爆了，多给几次修复只会把同一段超长提示再发一遍。

课堂小例子：类型页符号特别多时，compact 应截断或跳过 LLM，而不是把整份 JSON 塞进去赌运气。
「跳过 LLM 留下基线」是合法产品行为。

见第 5d 章与第 8 章。

---

### MarkdownSiteBuilder / MarkdownSiteValidator

建造者按计划写文件：index、语言、模块、类型。
签名表格的样子在 `_format_function` 一类辅助函数里。
校验者读目录，找缺失的 front matter、规划有而磁盘无、磁盘有而规划无等。
当前校验偏形状，不是相对 `ApiModel` 的封闭世界。
把校验收紧成「页上出现的名字必须能在名单里找到」，是练习项目 I。

课堂小例子：在输出目录手搓一个 `Extra.md`。
校验应抱怨。
模型发明的额外页与人手搓的额外页，对契约来说是同一类罪。

见第 8 章。

---

### python_toy / csharp_toy / cpp_toy

三种语言的活规范样本。
测试读它们，书也读它们。
不要改成真实业务。
你可以把公司代码当作 `source_root`，但不要覆盖 `samples/`。

python_toy 是课堂第一教具。
`ops.py` 里有自由函数 `add`、`divide`，类 `Calculator`，方法 `add`/`reset`，属性 `value`。
`__init__.py` 再导出；解析器应忽略 import，避免把再导出当成新定义。
csharp_toy 带 XML 文档，表达式体属性是已知缺口。
cpp_toy 分头文件与实现，限定名与重复声明是教学点。

课堂小例子：说「自由函数」，就想起 `add` 与 `divide`。
说「property」，就想起 Python 的 `value`。
说「C# 缺口」，就想起 `Value => _value`。
说「C++ 限定名」，就想起 `lightdocbot::samples::Calculator`。
连接断了，术语表只是单词表。
单词表救不了 generate。

见第 7 章、第 8 章，以及本附录收束。

---

### 禁止边

有些 import 永远不该出现。
解析器不应认识 FastAPI 或 Typer。
写作者不应扫描磁盘或读 YAML。
core 不应认识 httpx、subprocess、为密钥服务的 os.environ（密钥解析应在适配器）。
工具不应叫外层图「再扫一次」。
CLI 不应直接构造 `PythonParser`。
提示词不应含 CSS 类名或绝对家路径。
校验器不应写文件。
MDWeb 适配器不应解析源码。

发现便利 import，问缺哪个端口方法。
常常 `ApiModel.find_type` 已经存在。

课堂小例子：你在写作者里 `from pathlib import Path` 然后 `read_text`。
停。
你要的事实在名单里。
名单没有，是解析器缺口，不是写作者可以偷偷补的洞。

见第 2 章与第 6 章。

---

### 降级

政策表必须能讲出来。
操作者主动：skip_llm 只要基线；skip_html 不调 MDWeb。
解析失败：该文件空列表，任务继续。
读盘失败：跳过文件。
compact 单页失败：skip，基线留。
compact 整体失败：门面假，基线留。
deep 创建失败：compact。
deep 调用失败：compact。
deep 修复失败：确定性重发射（或你文档化的另一边）。
MDWeb 失败：任务失败。
校验残留：status failed，文件可能仍在。
图异常：编排器收成 FAILED 结果。
无 result 键：失败占位消息。

课堂小例子：把这张表抄在 `local.yaml` 顶部当注释也可以。
以代码为准。
表与代码不一致时，改表或改代码，不要让操作者猜。

见第 6 章与第 8 章。

---

### 智能体（本书用法）

本书说的智能体，是能接受目标、通过工具或更早阶段观察世界、采取一串行动、并以调用者能检查的结果停下的程序。
只回答一次的聊天还不是智能体。
永远跑同一五个函数的脚本是过程，过程也可以是好程序。

LightDocBot 整体是一个应用，里面嵌着可选的写作者智能体。
应用的目标是「从这棵源码树产出 API 参考站点」。
deep 写作者的目标更窄：「改进已经规划好的 Markdown 页，且不得发明符号」。
若你把整个 CLI 叫做「智能体」，你会忍不住让模型发明站点地图。

课堂小例子：`--skip-llm` 仍然产出有用站点。
那次运行不是智能体循环。
那是产品的脊柱。
先有脊柱，再谈选修的工具循环。

见前置与第 1 章、第 5 章。

---

### 项目根（project_root）

含 `pyproject.toml` 的仓库根。
相对路径相对它 resolve。
配置加载器、样本路径、测试夹具都认这个根。
不要把「你当前的 cwd」当成根。
从别的目录调用 CLI 时，这一条会救人。

课堂小例子：在 `/tmp` 里调用 `lightdocbot generate`，源码根仍应指向你给出的 `samples/python_toy` 绝对或可解析路径。
输出目录若写成相对路径，应落到约定位置，而不是落到 `/tmp/docs_out` 却以为在仓库里。

见第 5b 章与第 5d 章。

---

## 文件到章节索引

下面按「你打开哪个文件，书上哪一章在讲它，进去该看什么」排列。
路径相对仓库根。
章号用课堂编号。

---

### 书文件本身

`docs/book/zh-CN/00-front-matter.md` — 前置。
看：智能体定义、怎么读这本书、为什么要同时打开源码。
不要在这里找命令开关。

`docs/book/zh-CN/01-overview.md` — 第 1 章。
看：混合抽取的产品理由、python_toy 为何是评分尺、技术栈选择的因果。

`docs/book/zh-CN/02-architecture.md` — 第 2 章。
看：依赖向内的圆、各包禁止 import、背包比喻。
对照打开 `composition/container.py` 与 `application/pipeline/graph.py`。

`docs/book/zh-CN/03-fastapi-pydantic.md` — 第 3 章。
看：领域模型不是 HTTP schema。
对照 `api/schemas.py`、`api/app.py`、`core/models/`。

`docs/book/zh-CN/04-langchain-langgraph.md` — 第 4 章。
看：命名阶段、compact 一次一页、提供者端口。
对照 `application/pipeline/` 与 `compact_writer.py`。

`docs/book/zh-CN/05-deepagents.md` — 第 5 章。
看：工具要少、写盘只有 `write_page`、失败如何落下。
对照 `doc_writer.py`、`tools.py`、`prompts.py`。

`docs/book/zh-CN/06-typer-cli.md` — 第 5b 章。
看：开关如何变成 `DocJobRequest`、表格只是投影、`serve` 冻设置。
对照 `main.py`。

`docs/book/zh-CN/07-llamacpp-llm.md` — 第 5c 章。
看：模型是 `/v1` 服务、占位符、思考模板、密钥不进 YAML。
对照 `infrastructure/llm/`。

`docs/book/zh-CN/08-mdweb-config.md` — 第 5d 章。
看：Markdown 契约、子进程发布、合并顺序、隐私测试。
对照 `config/`、`config_loader.py`、`mdweb/cli_adapter.py`。

`docs/book/zh-CN/09-patterns-orchestration.md` — 第 6 章。
看：门面、端口、注册表、工厂、模板方法这些名字落在哪些文件。
对照编排器与 `core/ports/`。

`docs/book/zh-CN/10-language-parsers.md` — 第 7 章。
看：三语言合同、软失败、合并保守。
对照 `infrastructure/parsing/` 与三个 toy。

`docs/book/zh-CN/11-doc-generation.md` — 第 8 章。
看：一次任务从扫描到页的走读。
这是全书最该动手的一章。
对照 `page_planner.py`、`site_builder.py`、`tests/test_markdown.py`。

`docs/book/zh-CN/99-back-matter.md` — 本附录。
看：词、路径、练习、故障、许可。
不要在这里停下来以为学完了。

---

### 核心：含义，且必须不懂 I/O

`src/lightdocbot/core/enums.py` — 第 3、7 章。
看：`Language`、`JobStatus`、`LlmMode`、`WriterMode`、`SymbolKind`、`PageKind`。
加语言从这里开始，而不是从提示词开始。

`src/lightdocbot/core/models/api.py` — 第 7 章。
看：`ApiModel` 与查询方法。
确认它是名单不是散文。

`src/lightdocbot/core/models/pages.py` — 第 8 章。
看：`PagePlan`、`PlannedPage`。
确认没有 function 页类型。

`src/lightdocbot/core/models/job.py` — 第 3、5b 章。
看：请求与结果字段。
想加 `--json` 或 HTTP 字段，先看这里是否已有含义。

`src/lightdocbot/core/models/scan.py` — 第 7 章。
看：`SourceFile` 与扫描结果。
扫描不含符号细节。

`src/lightdocbot/core/models/config.py` — 第 5d 章。
看：`AppSettings` 嵌套形状。
旋钮的家在这里，加载过程不在这里。

`src/lightdocbot/core/ports/scanner.py` — 第 2、7 章。
看：扫描能问的唯一问题。

`src/lightdocbot/core/ports/parser.py` — 第 2、6、7 章。
看：`can_parse` 与 `parse_file` 的合同。

`src/lightdocbot/core/ports/llm.py` — 第 2、5c 章。
看：端口如何避免说出 llama.cpp。

`src/lightdocbot/core/ports/markdown.py` — 第 2、8 章。
看：写与查分成两个接口。

`src/lightdocbot/core/ports/mdweb.py` — 第 2、5d 章。
看：发布只要目录到目录。

---

### 应用：用例与程序

`src/lightdocbot/application/services/documentation_orchestrator.py` — 第 6、8 章。
看：门面如何收异常、如何对待 skip。
这是政策的家。

`src/lightdocbot/application/services/page_planner.py` — 第 8 章。
看：路径、order、大纲如何从名单派生。
改站点形状从这里动手。

`src/lightdocbot/application/services/api_model_builder.py` — 第 7 章。
看：合并与计数。
C++ 重复先看这里。

`src/lightdocbot/application/pipeline/graph.py` — 第 4 章。
看：阶段名字与条件边。
把图画在纸上再读节点。

`src/lightdocbot/application/pipeline/nodes.py` — 第 4、8 章。
看：每一站读写哪些背包键。
键名就是课堂词汇。

`src/lightdocbot/application/pipeline/state.py` — 第 2、4 章。
看：背包有哪些合法口袋。
想加指标，优先加有名字的键，而不是滥用 `extras`。

`src/lightdocbot/application/agents/compact_writer.py` — 第 4、8 章。
看：逐页、无工具、截断。
默认写作路径。

`src/lightdocbot/application/agents/doc_writer.py` — 第 5 章。
看：deep 门面与降级。
不是默认。

`src/lightdocbot/application/agents/tools.py` — 第 5 章。
看：工具名单是否仍然短。
写盘是否只有一处。

`src/lightdocbot/application/agents/prompts.py` — 第 5、8 章。
看：提示词是否偷偷要求主题或绝对路径。
改字之前先改测试。

---

### 基础设施：嘈杂世界

`src/lightdocbot/infrastructure/scanning/project_scanner.py` — 第 7 章。
看：扩展名映射与排除。
`.venv` 不应进名单。

`src/lightdocbot/infrastructure/parsing/parser_registry.py` — 第 6、7 章。
看：线性 resolve。
顺序是否符合你想要的获胜规则。

`src/lightdocbot/infrastructure/parsing/base.py` — 第 6、7 章。
看：软失败骨架。
不要在子类重复读盘。

`src/lightdocbot/infrastructure/parsing/python_parser.py` — 第 7 章。
看：`ast` 如何抽出函数、类、property。
对照 `ops.py`。

`src/lightdocbot/infrastructure/parsing/csharp_parser.py` — 第 7 章。
看：XML 文档与已知缺口。
对照 `Calculator.cs`。

`src/lightdocbot/infrastructure/parsing/cpp_parser.py` — 第 7 章。
看：命名空间与声明。
对照头文件与 `.cpp`。

`src/lightdocbot/infrastructure/markdown/site_builder.py` — 第 8 章。
看：确定性发射、slug、签名表。
地板在这里铺。

`src/lightdocbot/infrastructure/markdown/validator.py` — 第 8 章。
看：错误字符串格式。
修复循环依赖这些字符串。

`src/lightdocbot/infrastructure/mdweb/cli_adapter.py` — 第 5d 章。
看：argv、超时、非零退出。
没有二进制时测试应 skip 而不是假绿。

`src/lightdocbot/infrastructure/llm/provider_factory.py` — 第 5c、6 章。
看：local 与 cloud 如何分叉。
缺密钥是否只在云端爆炸。

`src/lightdocbot/infrastructure/llm/openai_compatible.py` — 第 5c 章。
看：协议细节、`disable_thinking`。
类名里的 OpenAI 是形状。

`src/lightdocbot/infrastructure/config_loader.py` — 第 5d 章。
看：later wins、路径 resolve、拒绝家路径。
这是可移植性的执法者。

---

### 组合与交付

`src/lightdocbot/composition/container.py` — 第 2、6 章。
看：谁被允许认识具体类。
接线板应保持无聊。

`src/lightdocbot/main.py` — 第 5b 章。
看：Option 如何进入请求。
遥控器不应认识解析器类。

`src/lightdocbot/api/app.py` — 第 3 章。
看：路由只翻译。
`/generate` 与 `/health`。

`src/lightdocbot/api/schemas.py` — 第 3 章。
看：HTTP 体。
改字段时同步领域请求，或显式放弃同步并写明。

`src/lightdocbot/__init__.py` — 第 5b 章。
看：`__version__`。
CLI 与健康检查共用。

`pyproject.toml` — 第 5b 章。
看：`[project.scripts]`、依赖、许可字段。
安装入口从这里来。

---

### 配置、样本、测试、许可

`config/default.yaml` — 第 5d 章。
看：可提交行为。
不得出现家路径与密钥。

`config/local.yaml.example` — 第 5d 章。
看：可教的机器模板。
复制后改，不要提交副本。

`config/local.yaml` — 你的机器。
看：不要看进 git。
若 `git status` 出现它，停。

`.env.example` — 第 5c 章。
看：变量名。
没有值。

`.env` — 密钥。
看：gitignore。
不要当书的一部分发布。

`.gitignore` — 第 5d 章。
看：是否仍列出 local.yaml、`.env`、`config/*.local.yaml`。

`samples/python_toy/calculator/ops.py` — 第 1、7、8 章。
看：自由函数、类、property。
全书第一教具。

`samples/python_toy/calculator/__init__.py` — 第 7 章。
看：再导出。
解析器应忽略 import。

`samples/csharp_toy/Calculator.cs` — 第 7 章。
看：MathOps、XML、表达式体缺口。

`samples/cpp_toy/include/calculator.hpp` — 第 7 章。
看：命名空间、自由函数、class。

`samples/cpp_toy/src/calculator.cpp` — 第 7 章。
看：定义是否造成重复声明。

`tests/conftest.py` — 各测试章。
看：样本路径夹具。
练习项目应复用，而不是硬编码家路径。

`tests/test_scanner.py` — 第 7 章。
看：盘点与排除。

`tests/test_parsers.py` — 第 7 章。
看：三语言合同。
加语言必加这里。

`tests/test_markdown.py` — 第 8 章。
看：基线加校验。
改规划器先改这里。

`tests/test_orchestrator.py` — 第 6、8 章。
看：门面离线与混合树。

`tests/test_api.py` — 第 3 章。
看：HTTP 离线。

`tests/test_compact_writer.py` — 第 4 章。
看：假提供者。

`tests/test_llm_factory.py` — 第 5c 章。
看：模式选择。

`tests/test_config_loader.py` — 第 5d 章。
看：可移植与合并。

`tests/test_mdweb_adapter.py` — 第 5d 章。
看：有二进制才跑。

`LICENSE` — 本附录许可节。
看：MIT 正文与版权人。

---

### 你记得问题、不记得名字时

想改命令行标志：`main.py` 加 Option，`DocJobRequest` 加字段，节点读请求。
见第 5b 章。

想改 HTTP 体：`api/schemas.py` 与 `api/app.py`，再映射到同一请求对象。
见第 3 章。

想改默认扫描扩展：`config/default.yaml` 与 `ScanningSettings`，必要时扩展名到语言的映射。
见第 7 章与第 5d 章。

想改模型宿主：`local.yaml` 的 base_url 与 model，或工厂与适配器。
见第 5c 章。

想改页路径：`page_planner.py` 与 `site_builder` 的 slug 一起改。
见第 8 章。

想改签名表格样子：`site_builder.py` 的格式化辅助函数。
见第 8 章。

想改校验严度：`validator.py` 与 `tests/test_markdown.py`。
见第 8 章。

想改提示词：`prompts.py` 与 compact 顶部常量。
见第 5 章。

想加语言：枚举、扫描映射、YAML include、解析器子类、注册、样本、测试。
见第 7 章，并做练习项目 A。

想加主题：`MdWebSettings.theme_path`，不要改提示词。
见第 5d 章。

想看重试预算：`AgentSettings.max_write_retries`。
见第 5 章与第 5d 章。

想看合并顺序：`config_loader.py` 与本附录术语「配置合并」。
见第 5d 章。

---

## 两条入门阅读路径

两条路都要求仓库打开。
都不要求第一天就上 deep、上云、上主题。
那是把四次阅读叠成一次失败。

---

### 路径甲：周末能跑起来（先脊柱，后选修）

你只有大约两天，目标是亲手交出 python_toy 的基线站点，并知道每一站的名字。

第一段，读前置与第 1 章，把 `samples/python_toy/calculator/ops.py` 当一页纸抄下公共符号。
抄完应有：`add`、`divide`、`Calculator`、`value`、`add`（方法）、`reset`。
抄不下来，后面所有页你都在凭印象。

第二段，读第 2 章，只求能背依赖方向：含义向内，I/O 向外，接线在组合根，交付在外缘。
打开 `container.py`，用手指点每个构造出来的对象，说出它实现哪个端口。

第三段，跳到第 8 章走读，同时读第 5b 章里怎样发 generate。
环境做好后跑：

安装可编辑开发依赖。
复制 `local.yaml.example` 与 `.env.example`，不要提交。
跑 `pytest`。
跑 skip_llm、skip_html，源码根指向 python_toy。
打开生成的 `index.md` 与 `Calculator.md`，用你抄的名单对表格。

第四段，若名单对得上，再读第 7 章里 Python 解析器那一节，看 `ast` 怎样得到你已经看见的符号。
对得上，路径甲就毕业了。
对不上，停在第 7 章与 `tests/test_parsers.py`，不要去下载模型。

第五段，有余力再读第 5c、第 5d。
先 curl `/v1/models` 再填真实 id。
思考型模板打开 `disable_thinking`。
有 MDWeb 再去掉 skip-html。
deep 仍然留到下个周末。

路径甲禁止的事：第一天改提示词、第一天接公司仓库、第一天打开 writer_mode deep。
公司仓库会把排除规则、私有符号、体积一起砸过来。
先让玩具绿。

---

### 路径乙：按文件再走一遍（第二遍，给愿意当维护者的人）

第一遍是叙事。
第二遍是文件驱动。
假设你已经做过路径甲。

第一日，只读 `core/ports/` 下每一份端口，然后读 `container.py`，然后读编排器。
合上笔记本，背七个端口的名字与一个方法。
背不出，不要进入图。

第二日，读 `graph.py`、`nodes.py`、`state.py`，把 `route_after_validate` 画在纸上。
在纸上标出 skip_llm 与 skip_html 各跳过哪一站。
标错了就对照节点里的 `if request.skip_...`。

第三日，把 `python_parser.py` 与 `ops.py` 并排。
列出你期望的符号，再跑 skip_llm，对照模块页。
差一个名字，就在解析器里找访问器，不要先怪发射器。

第四日，读 `page_planner.py` 与 `site_builder.py`，对着临时 Markdown 目录。
在脑子里先跑一遍 `test_markdown.py`，再真正跑 pytest。
脑子里失败的断言，应与测试文件里的断言相近。

第五日，读 `compact_writer.py` 与 `config/local.yaml.example`。
背合并顺序：default、可选 --config、local、环境、校验、resolve。
把 `max_context_chars` 与 `max_tokens` 的差别讲给别人听。

第六日，读 `cli_adapter.py` 与 `validator.py`。
背 MDWeb 参数大概长什么样，以及错误字符串为何必须含相对路径。

第七日，选下面练习项目 A，或先做项目 J 把走读讲给同学。
在第 5 章源码里泡 deep 之前，必须先有第五日。
工具循环是选修。
基线不是。

若你只有一个周末，做路径甲。
若你有一周晚上，做路径乙的前四日。
一个不能确定性发射的文档智能体，只是聊天演示。

---

### 两路径共用的操作检查单

克隆后建立虚拟环境并安装 `.[dev]`。
复制机器配置模板，不要提交副本。
跑 pytest。
跑 python_toy 的 skip 双开 generate。
打开 index.md。
有宿主再填模型 id。
思考型 Qwen 打开 disable_thinking。
有 MDWeb 再去掉 skip-html。
PR 前看 git status 是否出现 local.yaml 与 .env。
有则停。

版本号在 `lightdocbot/__init__.py`。
卡住时先看结果表格的 errors，再看 `-v` 日志，再问 skip_llm 是否仍红。
仍红：扫描、解析、发射、校验。
不红：宿主与写作者。

---

## 工坊练习项目

每个练习都应改本仓库并跑 pytest。
不要只在聊天记录里交伪代码。
书是工坊。
工坊要有木屑。
木屑是 diff。

做完任一项目，按这个回归套件的顺序跑：
已有测试加你新增的测试。
python_toy 的 skip 双开 generate。
csharp_toy 同样。
cpp_toy 同样（在做完项目 G 之前，允许已知重复）。
可选：编排器测试里的混合树。

第二步红了，项目不算完成，即使你的新语言能跑。
架构的承诺是：接缝可以延长，而不必重写课堂演示。

生成目录不要进 git。
需要 diff 时在临时目录比较 Markdown。
不要把 HTML 主题做成金样，直到你钉住 MDWeb 版本。
主题会变，解析器没变。

---

### 项目 A — 第四种语言解析器（初学，核心接缝）

目标：再加一种语言，证明策略、注册表、扫描扩展名、样本与测试是同一条缝。

步骤：
在 `Language` 枚举增加成员。
在扫描映射与 `default.yaml` 的 include 里加上扩展名。
写一个 `ILanguageParser` 子类，能 `can_parse` 并抽出至少自由函数与一种类型。
在 `ParserRegistry.with_defaults` 注册。
新增 `samples/<lang>_toy`，体量对标 python_toy，不要上真实业务。
在 `tests/test_parsers.py` 加合同测试：快乐路径、坏文件软失败、import 或等价物不产生假符号。
跑 skip_llm generate，确认出现语言页与类型页。
更新本附录术语表，为新样本取一个能记住的函数名。

完成标准：
pytest 绿。
python_toy 回归仍绿。
新玩具的基线页能用手指对上你写的样本。

不要做的事：
为了第四种语言去改 compact 提示词里的语言列表散文，却忘了改枚举。
提示词可以后补。
合同必须先绿。

---

### 项目 B — 终结前的指标节点（中等）

目标：在 finalize 之前插入一站，记录扫描、解析、写作耗时，证明背包可以长出有名字的键，而不是把打印语句洒进每一站。

步骤：
在 `PipelineState` 增加清晰字段，或克制地使用 `extras["metrics"]`。
新节点读已有键，写耗时。
图里把节点接在校验之后、终结之前，或按你文档化的位置。
把摘要投影到 `DocJobResult.message` 或新字段。
测试用假时钟或粗粒度断言，避免把测试写成对毫秒过敏。

完成标准：
skip_llm 任务结果里能看见耗时信息。
日志与结果一致。
Markdown 正文不被指标污染。

不要做的事：
让指标节点再扫描一次磁盘。
它只准看背包。

---

### 项目 C — deep 模式的只读审阅工具（中等）

目标：给 deep 增加一个不能写盘的工具，例如报告「哪些类型页缺少方法说明」，证明工具名单可以长，写盘仍只有一处。

步骤：
在 `DocumentationToolset` 增加只读方法。
把它暴露为 LangChain 工具。
提示词里说明何时该用它。
测试用假页目录：缺说明时工具返回可预测字符串。
确认没有新的 `write_text`。

完成标准：
工具测试不依赖真实模型。
`write_page` 仍是唯一写盘工具。
compact 路径完全不受影响。

不要做的事：
让工具去 `rglob` 源码。
源码事实已经在 `ApiModel`。

---

### 项目 D — CLI 的 `--json` 标志（初学，交付层）

目标：让脚本能吃到 `DocJobResult`，而不用刮 Rich 边框。

步骤：
在 Typer 增加 Option。
成功或失败都把结果 `model_dump` 成 JSON 打到 stdout 或指定文件。
表格可以保留给人看，但 JSON 必须稳定。
`tests/` 里用 Typer 的 runner 或直接测序列化辅助函数。
同步考虑 HTTP 是否已有同等字段，避免两套计数。

完成标准：
skip_llm 跑 python_toy，JSON 里有 `status`、`page_count`、`errors`。
失败任务同样输出 JSON，进程退出码与状态一致或被文档明确区分。

不要做的事：
发明第二个结果类型只给 CLI 用。
翻译可以有，含义只能有一份。

---

### 项目 E — 发射器上的仅公共过滤（初学，产品口味）

目标：让基线页默认不展示单下划线成员，证明可见性启发式属于发射或解析合同，而不属于提示词礼貌。

步骤：
先写测试：样本里放 `_helper`，基线页不应出现它；`value` 应出现。
决定过滤发生在解析阶段还是发射阶段，并在注释里写理由。
实现过滤。
确认 deep 也不能通过写页把 `_helper` 变成公共 API 明星——若校验仍松，记下缺口。

完成标准：
python_toy 仍展示 `add` 与 `value`。
新的私有函数测试红绿分明。
提示词未改或只改了与过滤一致的一句话。

不要做的事：
在 compact 提示词里写「请忽略私有」，却仍把私有符号塞进事实 JSON。
模型不是过滤器。

---

### 项目 F — 任务存储与轮询端点（进阶，确有需要才做）

目标：把同步 `/generate` 扩展成「提交后轮询」，证明 HTTP 可以变，门面可以不变。

步骤：
定义任务存储端口：保存 `DocJobResult`，按 id 读取。
先写内存适配器。
提交端点立即返回 pending 与 job_id。
轮询端点返回当前结果。
工作线程或后台任务调用现有编排器。
测试用假编排器，不要在单测里真的跑三语言扫描除非你愿意等。

完成标准：
编排器代码几乎不改。
取消状态要么实现、要么明确仍是预留。
密钥与源码路径不出现在列表型端点里。

不要做的事：
在 FastAPI 路由里复制一份扫描解析写作。
那会把第 3 章教的翻译层拆掉。

---

### 项目 G — C++ 去重合并（中等，正确性）

目标：头文件与实现文件里的同一类型合并成一份，必要时留下 warning。

步骤：
先写失败测试：当前 cpp_toy 若重复，断言你希望的形状（单类型、方法并集）。
在 `ApiModelBuilder` 或 C++ 解析后处理里实现合并。
同名冲突字段要对齐或警告，不要静默丢方法。
跑 cpp_toy 的 skip_llm，类型页只有一份 `Calculator`。

完成标准：
`tests/test_parsers.py` 或新建合并测试绿。
python_toy 与 csharp_toy 行为不变。
重复从「已知缺口」变成「已关闭缺口」，附录术语表相应改一句。

不要做的事：
为了去重而解析器随机丢 `.cpp`。
实现文件里可能有头文件没有的细节。

---

### 项目 H — 另一套静态站点适配器（中等，端口）

目标：再写一个 `ISiteGenerator`，证明 MDWeb 可以被换掉。

步骤：
实现一个极简适配器：把 Markdown 复制到输出目录，写一份能打开的 `index.html` 链接列表，或调用另一套你机器上已有的生成器。
在组合根用设置选择适配器。
测试不依赖 MDWeb 二进制。
`skip_html` 仍应整段跳过。

完成标准：
端口测试证明：给定 markdown_dir，html_dir 出现可检查的产物。
写作者与规划器测试全绿，文件未改或几乎未改。

不要做的事：
让新适配器去解析 `ops.py`。
发布器不拥有符号。

---

### 项目 I — 封闭世界校验（初学，收紧契约）

目标：校验器不仅查 front matter，还查页上出现的符号名是否能在 `ApiModel` 里找到。

步骤：
给校验器一个可选的名单参数，或让节点把名单传入。
测试：基线 python_toy 无新错误；手写一个含 `multiply` 的类型页必须报错。
错误字符串仍含相对路径。
决定是否在 compact 之后跑同一检查。

完成标准：
发明符号的页会让任务 failed。
skip_llm 基线仍 succeeded。
deep 修复能看见这条新错误。

不要做的事：
要求散文里的每个英文单词都是符号。
封闭世界关的是签名表与标题，不是形容词。

---

### 项目 J — 只用 python_toy 教给同学（初学，表达）

目标：不新增代码，坐在同学旁边把第 8 章走读讲出来。
结束条件：对方能说出「缺少 `value` 属性该打开哪个文件」。

步骤：
一起跑 skip_llm generate。
一起打开 `Calculator.md` 找到 `value`。
问三个问题：缺一整页文件，是规划器、解析器还是发射器？页存在却写 `_Type not found._`，是谁？页存在、类型在，方法表格缺一行，是谁？
让对方指到 `ops.py`、Python 解析器、模块 Markdown、compact 日志这个顺序。

完成标准：
同学能独立再跑一遍命令。
你不必在过程中打开 deep。
若对方把「缺页」说成「模型没写」，路径甲还没毕业，回到第 8 章。

不要做的事：
用公司仓库当第一堂课。
评分尺是玩具。

---

## 故障对照表（症状 → 章节）

先看症状，再打开章。
不要从提示词开始修所有红。

---

症状：`pytest` 在新克隆上就红。
先看测试章对应的夹具与样本是否被改乱。
再看第 5d 章：是否不小心提交了只在你机器上存在的路径。
章节：第 5d、第 7、第 8 章，以及 `tests/conftest.py`。

症状：skip_llm generate 立刻失败，错误像找不到源码根。
章节：第 5b 章。
看 CLI 如何解析路径，以及你是否在错误的 cwd 使用了相对路径。

症状：扫描结果为空，或只有奇怪的第三方库。
章节：第 7 章与第 5d 章。
看 include 扩展名、排除规则、是否扫到了 `.venv`。

症状：python_toy 缺 `add` 或 `divide`。
章节：第 7 章。
打开 `python_parser.py` 与 `ops.py`。
不要打开提示词。

症状：类页在，方法缺；或方法在，属性 `value` 缺。
章节：第 7 章然后第 8 章。
先问名单有没有，再问表格怎么格式化。

症状：出现从未存在的 `multiply`。
章节：第 1 章政策，然后第 5 章或第 4 章写作者，然后项目 I。
这是幻觉。
基线若也有，发射器在撒谎，更严重。

症状：同一类型出现两页或一页里两份表格，C++ 尤其。
章节：第 7 章模块合并，练习项目 G。

症状：规划有页、磁盘无页，或反过来。
章节：第 8 章。
slug 与规划器不一致是第一嫌疑。

症状：校验说缺 `title:`。
章节：第 5d 章 front matter，第 8 章发射器。
deep 若删 YAML，看第 5 章修复循环。

症状：skip_llm 绿，一开模型就红或页不变。
章节：第 5c 章。
先 curl `/v1/models`，再看 `disable_thinking`，再看 `used_llm`。

症状：日志说成功调用模型，`content` 空，页仍是基线。
章节：第 5c 章思考通道。
旁路不是散文。

症状：云端模式没有爆炸，却用了 `local-unused`。
章节：第 5c 章工厂。
缺密钥必须失败。

症状：改了 `local.yaml`，正在跑的 `serve` 没变。
章节：第 5d 章与第 5b 章。
设置冻在启动时。
`generate` 每次重建容器。

症状：HTML 失败，Markdown 完好。
章节：第 5d 章 MDWeb。
查 CLI 路径、超时、主题路径。
不要回头改解析器。

症状：任务 failed，但目录里已有许多 `.md`。
章节：第 8 章与第 6 章降级表。
残留文件加失败状态是合法的。
先读 errors。

症状：CLI 表格很难看，但 API 客户端其实需要数字。
章节：第 5b 章与第 3 章。
做项目 D，不要解析边框字符。

症状：想加开关，改了 `main.py` 却没效果。
章节：第 5b 章。
字段是否进入 `DocJobRequest`，节点是否读取。

症状：写作者开始 import 扫描器。
章节：第 2 章禁止边、第 6 章。
停下来补端口方法。

症状：`default.yaml` 出现 `/Users/` 或 Desktop。
章节：第 5d 章。
这是隐私回归。
测试应红。
不要关测试。

症状：同学问「智能体在哪」，你指着整个 CLI。
章节：前置与第 1 章、第 5 章。
应用与可选写作者不是同一个词。

症状：第一次走读就想开 deep 加云加主题。
章节：本附录路径甲。
那不是勇敢，那是把四个失败叠在一起。

症状：附录与某章冲突。
以源码与测试为准，再改书。
章节：你正在读的附录，以及对应测试文件。

---

## 许可说明

LightDocBot 的软件使用 MIT 许可。
仓库根目录的 `LICENSE` 允许使用、复制、修改、合并、发布、再许可和出售副本，条件是在所有副本或实质性部分中保留版权声明与许可声明。
软件按「现状」提供，没有担保。

该文件中的版权归属为 Hoi Kwan Yeung（hoihky），2026。
`pyproject.toml` 同样把包装许可标为 MIT。
你分叉这个智能体时，请保留声明。
你把单个适配器抽到另一个项目时，若构成实质性部分，也请保留声明。

`docs/book/` 下的正文是为解释这套软件而写的教学文字。
请学习。
短引请署名。
若你转载实质性段落——整章、把术语表单独成文、或把平行语言版改写成看起来像独立创作的译稿——请保持公正署名。
不要把自动翻译的中文或英文冒充为另一语言的独立章节。
独立中文是本书的承诺。
破坏承诺会让双语对照变成噪音。

`samples/` 下的计算器是为了教解析器。
它们不是数值库。
不要当生产算术来发布。
要把它们当作仍然能练习函数、方法、属性与文档注释的最小树。

第 6 章里的模式名字是普通软件工程词汇在本仓库中的落点。
不是声称 LightDocBot 发明了策略或门面。
只是声称：这些决定住在这些文件里。

你自己做智能体时，不必保留 `core`、`application`、`infrastructure`、`composition` 这些包名。
若你想要同样的好处，需要保留这些名字所编码的依赖规则：含义向内，I/O 向外，接线在一处，交付在外缘，语言模型永远不是结构的唯一权威。

`docs_out/` 里生成的 Markdown 与 HTML 是任务产物，本身不是第三方秘密——直到你把扫描器指向私有树。
那时产物可能含内部名字。
不要把私有扫描的 `docs_out/` 当作本项目的 MIT 样本来发布。
LightDocBot 的许可不会仅仅因为某个受本书启发的工具打印了你雇主的代码，就把那些代码的权利给你。

不要把 `config/local.yaml`、`.env`、真实模型对话里的源码片段，当作「书的一部分」再发布。
那些是你的机器与你的仓库。
书只讨论仓库内可提交的样本与默认配置。

若你使用 llama.cpp、MDWeb、FastAPI、LangChain、LangGraph、DeepAgents、Typer、Pydantic 或其他依赖，那些项目有自己的许可。
本附录不重新许可它们。
在你 vendoring 之前请读它们的文件。

学习、改造、嵌入你的内部工具都可以。
请保留版权与许可声明。
大量转载教学正文请署名，并标明来自 LightDocBot 设计电子书简体中文版。

---

## 工坊收束：回到 `samples/python_toy`

术语表、索引、路径、练习、故障、许可，都是为了让你能离开叙事，仍然找得到门。
门的测试不是你会不会背 `ISiteGenerator`。
门的测试是：明天某一页缺少 `divide`，你是否会按这个顺序打开文件，而不先问聊天模型该看哪。

先打开 `samples/python_toy/calculator/ops.py`。
确认源码里是否真有 `divide`。
没有，就是样本被改了，或你扫错了树。
有，再打开 Python 解析器，问名单是否抽出了它。
名单没有，停在第 7 章。
名单有，再打开模块 Markdown，问发射器是否写成表格行。
表格没有，停在第 8 章地板。
表格有而说明荒谬，再看 compact 日志或 deep 工具追踪。
最后才轮到提示词。

这就是混合抽取在工坊里的手感。
事实从玩具走进解析器，走进名单，走进地图，走进地板。
散文只在地板上行走。
MDWeb 只给地板穿衣服。
组合根只负责接线。
命令行只负责翻译。

请把 python_toy 留在仓库里，保持小，保持可抄。
同事入职时，不要先丢给他一千个内部包。
先让他在 `ops.py` 上跑 skip_llm。
命令成功后，从第 2 章或第 5b 章往下读。
附录是抽屉。
旅途在源码树里。

树的根有 `pyproject.toml`。
根下有 `src/lightdocbot`。
旁边有 `samples/python_toy`。
再旁边有 `tests/`。
测试会红。
附录红不了。
相信会红的东西。

若你改了规划器路径规则，先改本附录索引里那一行，再改第 8 章。
若你加了第四种语言，在术语表加一条样本名，在文件索引加解析器文件。
若你想删除 skip_llm，先读完全书再考虑是否真要删。
删掉离线路径，等于删掉这本书的脊柱。

感谢你把仓库读到这里。
请把地板留给下一位同事。
地板是 `--skip-llm` 仍然能打开的 `index.md`，来源是 `samples/python_toy`。
愿它在你的 fork 里继续存在。

现在去推开那扇门。
推开之后 generate。
generate 之后读页。
读页之后若还要查词，再回到这里。
这里等着。
不讲新阶段。
只指路。
路的尽头是仍能离线成功的文档任务。
那就是 LightDocBot。
也是这本书希望你能自己再做一次的那种智能体。

去做。
做完把地板测绿。
绿，就够了。
