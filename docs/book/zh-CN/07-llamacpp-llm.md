---
title: llama.cpp 与 OpenAI 兼容适配
order: 7
---

# 第 5c 章 — llama.cpp 与 OpenAI 兼容 LLM 适配器

本地优先智能体很少因为编排想法错误而失败。
它们失败是因为 base URL 少了 `/v1`。
或因为模型 id 仍是占位符 `local-model`。
或因为云端模式没有密钥。
或因为思考模板返回了 HTTP 200，却带着空的 `content`。
LightDocBot 的 LLM 层存在，就是为了让这些平凡失败变得无聊且可修。

本章讲授你在“今天对接 llama.cpp、明天对接云端宿主”时会构建的适配器。
写作者与提示词不必重写。
工厂选出端点。
端口保持稳定。
所有例子都来自 `src/lightdocbot/infrastructure/llm/`、
`src/lightdocbot/core/ports/llm.py`、
`src/lightdocbot/core/models/config.py` 里的 `LlmSettings`，
以及 `tests/test_llm_factory.py`。

请把源码树开在书旁。
这一章比 CLI 章更“脏”，因为网络、密钥与模型模板都是脏的。
脏东西必须关在适配器里。
若它们漏进 compact 提示词或 Typer 命令，你就再也说不清一次失败该怪谁。

## 5c.1 先分清三个容易混在一起的词

llama.cpp 是一套在本地运行 GGUF 权重的推理程序。
它通常以 `llama-server` 的形式出现，在某个端口提供 HTTP。
LightDocBot 进程并不加载那些权重。
它只是 HTTP 客户端。

OpenAI 兼容 API 是一种请求形状。
聊天补全走 `POST /v1/chat/completions`。
模型列表走 `GET /v1/models`。
许多本地服务器，包括 llama.cpp 的 server，都模仿这套形状。
因此同一个 LangChain `ChatOpenAI` 客户端，改 base URL 就能指向本地或云端。

`ILlmProvider` 是 LightDocBot 自己的端口。
它不问你“如何发 HTTP”。
它问：“请给我一个这次任务能用的聊天模型对象，并告诉我当前是 local 还是 cloud。”
写作者依赖这个端口，不依赖 llama.cpp 这个名字。

把三个词分开之后，架构决定就清楚了。
产品默认本地优先，所以设置里 `llm.mode` 默认是 `local`。
本地端点默认指向 `http://127.0.0.1:8080/v1`。
云端端点默认指向 `https://api.openai.com/v1`，密钥走 `OPENAI_API_KEY`。
两边都是 OpenAI 兼容 HTTP。
两边都经过同一个适配器类 `OpenAiCompatibleProvider`。

## 5c.2 为何对本产品而言 HTTP `/v1` 优于进程内绑定

LightDocBot 本可以把 llama.cpp 直接链进 Python 进程。
它没有。
它选择对话 llama.cpp 服务器在 `/v1` 下暴露的 HTTP API。
原因是运维上的，而不是审美上的。

模型权重留在 git 仓库外。
仓库克隆不应附带数 GB 的 GGUF。
服务器升级不必重装智能体包。
你换一个量化版本，只要重启 `llama-server` 并更新 `config/local.yaml` 里的模型 id。
同一套客户端代码改配置就能指向云端点。
进程隔离让崩溃的模型服务不那么容易拖垮文档任务的解释器。
扫描与解析仍然可以在模型宕机时用 `--skip-llm` 完成。

代价是真实的。
你多了一个要运行的进程。
多了一点网络延迟。
还需要教会操作者如何启动服务器、如何用 `curl` 查看 `/v1/models`。
对面向私有源码树、可教学的本地优先智能体来说，
这些代价好过在应用代码旁交付权重文件。

若从零搭建，请在写第一条提示词之前决定这条缝。
粘在进程内 API 上的提示词，比端口后的提示词更难改向。
端口后的提示词把宿主变成配置。
配置可以在 `local.yaml` 里改。
提示词应当对“对面是谁”保持无知。

有人会担心 HTTP 让本地部署变慢。
对文档增强来说，瓶颈几乎总是模型推理本身，而不是本机回环网上的 JSON。
Compact 模式每页一次调用，延迟可接受。
Deep 模式的问题是上下文与工具循环，不是 HTTP。
不要用性能口号把适配器绑死在某个 Python 绑定上。

## 5c.3 端口有多小：读 ILlmProvider

请打开 `src/lightdocbot/core/ports/llm.py`。
整个文件只有三个抽象方法。

```python
class ILlmProvider(ABC):
    def mode(self) -> LlmMode: ...
    def create_chat_model(self) -> Any: ...
    def describe(self) -> str: ...
```

`mode` 返回 `LlmMode.LOCAL` 或 `LlmMode.CLOUD`。
写作者几乎不用它来分支散文策略。
它主要用于描述与结果对象上的记录。
`create_chat_model` 返回 LangChain 能 `invoke` 的聊天模型。
类型写成 `Any`，因为端口不想把 core 绑死在 `langchain_openai.ChatOpenAI` 这个类名上。
`describe` 给人看，日志和排障会用到。

第一天不需要宏大的多提供者 SDK。
不需要按厂商分成十二个类。
需要一个诚实的适配器，以及能选择端点配置的工厂。
通过扩展设置与选择来加厂商，而不是在智能体里洒 `if provider == "anthropic"`。

测试里有一个最小实现。
`tests/test_compact_writer.py` 定义了 `_FakeProvider`。
它实现同样三个方法，返回一个假聊天对象。
假对象的 `invoke` 给出带 front matter 的 Markdown。
这证明端口足够小：测试不必启动 llama.cpp。
若端口要求你传入真实 HTTP 客户端，测试会变脆，教程也会变脆。

## 5c.4 工厂：设置变成协作者的那一扇门

请打开 `src/lightdocbot/infrastructure/llm/provider_factory.py`。
`LlmProviderFactory` 只做一件事：

```python
def create(self, mode: LlmMode | None = None) -> ILlmProvider:
    return LlmProviderFromSettings.build(self._settings, mode_override=mode)
```

真正的选择在 `openai_compatible.py` 的 `LlmProviderFromSettings.build`：

```python
mode = mode_override or settings.mode
endpoint = settings.local if mode is LlmMode.LOCAL else settings.cloud
return OpenAiCompatibleProvider(
    mode=mode,
    endpoint=endpoint,
    temperature=settings.temperature,
    max_tokens=settings.max_tokens,
)
```

温度和 `max_tokens` 是全局的，不属于某个端点。
端点自己拥有 base URL、模型 id、密钥环境变量名、`disable_thinking`、`extra_body`。
这种划分很实用。
你很少希望本地与云端用完全不同的温度语义；
你经常希望它们用完全不同的 URL 与密钥。

`tests/test_llm_factory.py` 覆盖两条路径。
默认 `LlmSettings()` 创建的提供者 `mode()` 是 LOCAL，`describe()` 含 `"local"`。
`factory.create(LlmMode.CLOUD)` 则变成 CLOUD。
测试不发起网络请求。
工厂的责任是选择，不是对话。

编排器在 `DocumentationOrchestrator.run` 里调用工厂：

```python
mode = request.llm_mode or self._settings.llm.mode
llm_provider = self._llm_factory.create(mode)
```

CLI 的 `--llm-mode` 由此生效。
HTTP 体里的 `llm_mode` 同样由此生效。
写作者构造函数接收已经选好的提供者。
再往下，没有人询问 YAML。

## 5c.5 OpenAiCompatibleProvider：构造时就把 URL 规范化

适配器构造函数做了一件看起来很小、排障时却极大的事：

```python
self._endpoint = endpoint.model_copy(
    update={"base_url": normalize_openai_compatible_base_url(endpoint.base_url)}
)
```

它不在每次 `create_chat_model` 时才补 `/v1`。
它在对象诞生时就把端点设置拷贝一份并改好。
后续日志里打印的 base URL 就是实际会用的那个。
操作者在 `-v` 日志里看到的地址，应与 `curl` 能打通的地址一致。

`normalize_openai_compatible_base_url` 本身只有几行：

```python
cleaned = base_url.rstrip("/")
if cleaned.endswith("/v1"):
    return cleaned
return f"{cleaned}/v1"
```

先去掉尾部斜杠。
若已经以 `/v1` 结尾，保持。
否则追加 `/v1`。
`config/default.yaml` 里的默认值已经写成 `http://127.0.0.1:8080/v1`，
幸福路径不必依赖这个函数。
函数存在是因为人类会写 `http://127.0.0.1:8080`。

请警惕一种 complementary 错误。
有人把完整聊天路径配成 base URL：
`http://127.0.0.1:8080/v1/chat/completions`。
辅助函数看到结尾不是 `/v1`，会再追加，变成胡说端点。
请教会操作者配置 API 根，而不是某个具体动词路径。
LangChain 的 `ChatOpenAI` 会在 base URL 后面自己接 `/chat/completions`。

## 5c.6 create_chat_model：一次装配 ChatOpenAI

打开 `OpenAiCompatibleProvider.create_chat_model`。
它先解析密钥，再打一条 INFO 日志，再处理思考开关，最后构造客户端。

日志行包含 mode、model、base_url、max_tokens。
没有 api_key。
请永远保持这样。
密钥出现在日志里，是文档智能体变成泄密工具的最快路径。

关键字参数很普通：

```python
kwargs: dict = {
    "model": self._endpoint.model,
    "api_key": api_key,
    "base_url": base_url,
    "temperature": self._temperature,
    "max_tokens": self._max_tokens,
}
if extra_body:
    kwargs["extra_body"] = extra_body
return ChatOpenAI(**kwargs)
```

`ChatOpenAI` 来自 `langchain_openai`。
它知道如何对 OpenAI 兼容服务器说话。
LightDocBot 没有手写 `httpx.post`。
手写并非不合法，但你会重复实现重试、消息格式与工具调用协议。
对教程项目，一个维护良好的客户端是正确的适配器内部细节。
细节可以换；端口不能换。

`extra_body` 把厂商特定字段塞进请求 JSON。
llama.cpp 的 chat template 开关就走这里。
默认 YAML 里 `extra_body` 是空的。
只有需要时才出现。
不要为了“看起来可扩展”预先塞一堆无意义键。

## 5c.7 密钥解析：环境优先，YAML 拒绝成为密码本

`_resolve_api_key` 的顺序是刻意的。

若端点配置了 `api_key_env`，先读那个环境变量。
本地默认名是 `LIGHTDOCBOT_LOCAL_API_KEY`。
云端默认名是 `OPENAI_API_KEY`。
`.env.example` 列出了这两个名字。
`load_settings` 会从项目根加载 `.env`，且 `override=False`，
不会覆盖你已经在 shell 里导出的值。

若环境变量有值，立刻返回。
若没有值，并且当前是云端模式，则抛出 `RuntimeError`，
消息里点名期望的环境变量。
云端没有密钥就不能装成功。
这比发一个带着空密钥的 HTTP 请求、再得到含糊的 401 更可教。

若不是云端，或没有配置 `api_key_env`，再看 YAML 里的 `api_key`。
策略仍然是：已提交的 `default.yaml` 必须保持 `api_key: null`。
`config_loader._apply_env_overrides` 甚至会把空字符串、`"null"`、`"None"` 清成真正的 `None`。
最后，本地模式可以返回占位字符串 `"local-unused"`。
许多 llama.cpp 服务器完全忽略 Authorization。
LangChain 客户端却可能要求密钥参数非空。
占位符满足客户端，不满足安全审计之外的任何幻想。
它不是秘密。

请不要把真实密钥写进 `config/default.yaml`。
不要把真实密钥写进将要提交的任何 YAML。
`config/local.yaml` 已被 gitignore，但仍更推荐环境变量。
机器备份、屏幕分享、错误地把 local 文件拷给同事，都会让 YAML 里的密钥旅行。
环境变量也不是完美的，只是泄漏面更小、也更容易在 CI 里注入。

`GET /config` 暴露 mode 与 base URL，从不返回密钥。
这是第 3 章与本章共享的隐私姿势。
排障时你需要知道连向哪里，不需要在 JSON 里看到 `sk-` 开头的字符串。

## 5c.8 模型发现是操作者的工作，不是智能体的循环

智能体内部没有自动模型发现循环。
它不会在启动时去猜你加载了哪个 GGUF。
操作者查询服务器：

```bash
llama-server -m ./models/your-model.gguf --port 8080
curl -s http://127.0.0.1:8080/v1/models
```

把返回的 id 写进 `config/local.yaml` 的 `llm.local.model`。
提交的默认故意使用 `local-model` 这个占位符。
新克隆不应假装知道你的文件名。
`tests/test_config_loader.py` 在本机存在真实 `local.yaml` 时，
会断言加载后的模型 id 不再是 `local-model`。
这不是强迫每个人用同一块权重，而是强迫本机覆盖真正发生。

若模型 id 配错，服务器通常返回明确错误。
若你完全不改占位符，则错误同样明确，只是来得更早、更好懂。
自动选择“列表里的第一个模型”会在你同时加载多个 GGUF 时选错，
并且让 YAML 不再是真相来源。
LightDocBot 拒绝这种聪明。

`config/local.yaml.example` 把占位写得很直白：
`your-model-id-from-v1-models`。
复制示例文件时，这一行就在提醒你去 curl。
请把示例文件当作操作手册的一部分，而不是填空游戏的答案。

## 5c.9 max_tokens 很小，是因为窗口很小

`LlmSettings.max_tokens` 默认 512。
注释写得很清楚：保持补全短，好让小 llama.cpp 上下文窗口还给提示词。
提高补全长度修不好 oversized 提示。
若输入已经装不下工具 schema 和符号 JSON，输出预算再大也无济于事。

Compact 模式存在的部分原因，正是在输入事实被故意截断时，
512 token 的补全预算仍能产出一段短摘要加保留下来的签名。
它不试图在一次调用里重写整本手册。
Deep 模式共享同一补全上限。
那不会修复由工具 schema 与多轮历史造成的输入溢出。
上下文物理是两边共同的账本。

`temperature` 默认 0.2。
文档增强需要稳定，不需要诗意的随机性。
签名必须准确。
略低的温度减少“把 `add` 写成 `sum`”这类调皮。
它不能从结构上阻止捏造，所以提示词与校验器仍然必要。
温度只是降低噪声，不是安全机制。

在 `local.yaml` 里你可以只覆盖 `max_tokens`，保留默认温度。
分层合并会保留你没写的键。
不要为了改一个整数就复制整棵 LLM 树，除非你真的想固定整棵树。

## 5c.10 思考型模型与 disable_thinking

某些本地 chat template 会把推理发到旁路通道。
普通的 `content` 字段是空的。
从 HTTP 客户端看，调用成功，状态 200。
从文档产品看，没有写出有用内容。
天真的写作者可能用空虚覆盖良好基线，
或在更新零页后仍让任务显得成功。

因此 `LlmEndpointSettings` 包含 `disable_thinking`。
默认 False。
对 Qwen3 / Qwen3.5 一类带思考模板的 GGUF，应在 `local.yaml` 里设为 true。
本仓库的 `config/local.yaml.example` 已经把它设为 true，并写了注释。

为真时，提供者做这件事：

```python
if self._endpoint.disable_thinking:
    template_kwargs = dict(extra_body.get("chat_template_kwargs") or {})
    template_kwargs.setdefault("enable_thinking", False)
    extra_body["chat_template_kwargs"] = template_kwargs
```

它把 `enable_thinking: false` 合并进 `chat_template_kwargs`。
`setdefault` 表示：若你已经在 `extra_body` 里显式写了该键，提供者尊重你的值。
这是“约定默认关闭思考”与“高级用户仍可覆盖”之间的折中。

Compact 写作者还有第二道防御。
`CompactPageWriter._message_text` 若发现 `content` 为空，
会去 `additional_kwargs` 里找 `reasoning_content` 或 `reasoning`。
双重防御存在，因为空增强是静默失败：
HTTP 200、任务继续、Markdown 可能不变，也可能被空字符串搞乱。
规范化逻辑会拒绝没有标题的输出，从而保住基线。

若你跟着某份 Qwen GGUF 教程却跳过本节，会以为智能体坏了。
它可能只是拒绝用空白模型输出破坏确定性文档。
请先看 compact 日志里有没有 `skipped`，再重启服务器。

## 5c.11 写作者如何使用这个提供者，以及如何保持无知

`DocumentationWriterAgent` 接收 `ILlmProvider`。
Compact 路径调用 `create_chat_model()`，然后对每一页 `model.invoke([...])`。
Deep 路径同样 `create_chat_model()`，再把模型交给 `create_deep_agent` 或 `create_react_agent`。
两条路径都不询问 `base_url`。
它们也不读取 `api_key_env`。

这就是适配器的教学价值。
提示词可以谈论 front matter 与签名。
提示词不应谈论 llama.cpp 的端口。
若某天你把本地宿主换成另一个 OpenAI 兼容服务器，
写作者文件应当一行都不用改。
若你发现自己在 `compact_writer.py` 里 `if "8080" in url`，请停下来。
那是端口泄漏。

`describe()` 提供人类可读摘要，例如：
`local OpenAI-compatible model=ggml-org/Qwen3.5-0.8B-GGUF:Q8_0 base_url=http://127.0.0.1:9931/v1`。
排障时把它打到 DEBUG 很有用。
当前 INFO 日志已经包含拆开的字段。
选择你需要的粒度，但不要两者都刷屏。

## 5c.12 对照一份真实的 local.yaml

本机 `config/local.yaml` 是 gitignore 的。
示例文件可以公开讨论。
下面是示例里与本章有关的部分，含义按行说明。

`mode: local` 表示工厂默认选本地端点。
CLI `--llm-mode cloud` 仍能覆盖这一次。

`max_tokens: 512` 与默认相同，写出来是为了提醒窗口预算。
你可以改大，但先确认服务器上下文长度。

`base_url: http://127.0.0.1:8080/v1` 已经包含 `/v1`。
规范化函数会原样保留。
若你的 server 开在 9931，像某些开发者机器那样，只改这一行。

`api_key: null` 加上注释：大多数 llama.cpp 忽略密钥。
更推荐导出 `LIGHTDOCBOT_LOCAL_API_KEY`，而不是把密钥写在这里。

`model: your-model-id-from-v1-models` 是占位。
必须换成 `curl /v1/models` 看到的 id。
id 可能很长，包含量化后缀，例如 `...-GGUF:Q8_0`。
请复制粘贴，不要凭记忆缩短。

`disable_thinking: true` 针对思考型 Qwen 构建。
若你的模型不是思考型，可以设 false。
设错的代价通常是空 content 或多余的推理噪音。
先用一次单页 compact 试验，不要在整棵大仓库上猜。

## 5c.13 环境变量覆盖：给 CI 与一次性实验

`config_loader._apply_env_overrides` 认识这些键：

`LIGHTDOCBOT_LLM_BASE_URL` 覆盖本地 `base_url`。
`LIGHTDOCBOT_LLM_MODEL` 覆盖本地 `model`。
`LIGHTDOCBOT_MDWEB_CLI` 与 `LIGHTDOCBOT_MDWEB_THEME` 属于下一章。

它们在 YAML 合并之后应用。
因此 CI 可以不改文件、只注入环境，就把构建打到指定服务。
`.env.example` 把它们注释掉，避免空值覆盖。
加载 `.env` 时 `override=False`，shell 里已有的值优先。
这个顺序让你能在命令前临时 `export LIGHTDOCBOT_LLM_MODEL=...` 做实验。

请注意：这些环境覆盖只打到本地端点，不打到云端点。
云端模型 id 仍走 YAML。
云端密钥走 `OPENAI_API_KEY`。
若你需要第二套云厂商，扩展的是 `LlmEndpointSettings` 与工厂选择，
而不是再加一组只打补丁的环境变量却没有模型字段。
补丁式环境变量很容易变成无人记录的第三配置语言。
LightDocBot 只为本地 URL、本地模型、MDWeb 路径开了几扇小窗。
小是优点。

## 5c.14 云端模式：同一适配器，更严的密钥政策

`--llm-mode cloud` 或 YAML `llm.mode: cloud` 会让工厂取出 `settings.cloud`。
默认云端点是 OpenAI 的 `/v1`，模型占位 `gpt-4.1-mini`，
`api_key_env: OPENAI_API_KEY`。

适配器类不变。
仍是 `OpenAiCompatibleProvider`。
仍规范化 URL。
仍创建 `ChatOpenAI`。
差异在 `_resolve_api_key`：缺环境变量即失败。
本地允许 `"local-unused"`，云端不允许。

这意味着你可以把任何 OpenAI 兼容的云网关填进 `cloud.base_url`。
不一定是 OpenAI 官方。
只要它讲 `/v1/chat/completions`，并且你能提供密钥。
请在 `local.yaml` 覆盖，不要改已提交的默认值去指向你公司的内网。
已提交默认必须对所有克隆可解释。

云端模式不会自动切换 `writer_mode`。
大模型也仍可走 compact。
Deep 需要的是上下文与工具能力，不是“云”这个标签。
把“云等于 deep、本地等于 compact”写死，会在你拥有大本地模型时过时。
让两个旋钮独立。

## 5c.15 小本地模型上的失败，看起来像魔法，其实是算术

Deep 模式在小型 Qwen 类本地配置上失败，是出于平常的物理原因。
工具 schema 消耗上下文。
系统提示消耗上下文。
每次工具调用增加历史。
慷慨的 `get_symbol` 载荷能在写出哪怕一页完整内容之前，
就把四千 token 窗口推入溢出。

Compact 模式能在这些宿主上存活，因为它从不支付工具税，
并且故意按 `max_context_chars` 截断事实。
默认 3500 字符不是魔法数，是给小窗口留的经验上限。
再小的窗口，先降低这个上限，而不是先加大 `max_tokens`。

提到恢复后输入仍装不下的错误并不神秘。
那是 oversized harness 的账单。
适配器无法替你支付。
它只能诚实地把 `max_tokens` 传给客户端。
选择 compact 还是 deep，是 `AgentSettings.writer_mode` 的事。
LLM 章要你理解：宿主能力限制写作者策略，而不是相反。

空 `content` 是另一类本地风险。
思考通道、错误的 chat template、模型把答案包进 Markdown 围栏，
都会让写作者的规范化逻辑忙碌。
`_normalize_output` 会去掉围栏、补回 front matter、要求 `#` 标题。
若仍没有标题，这一页跳过，基线保留。
适配器保证请求形状正确；写作者保证坏补全不能摧毁站点。
两层一起，才构成本地优先。

## 5c.16 一次最小连通实验，请按这个顺序

先不要跑完整 `lightdocbot generate`。
先证明服务器自己活着。

启动 llama.cpp server，端口与 YAML 一致。
`curl` `GET /v1/models`，确认 JSON 里有模型 id。
把 id 写入 `config/local.yaml`。
确认 `base_url` 以 `/v1` 结尾。
若是思考型 Qwen，确认 `disable_thinking: true`。

然后用最短的 Python 思考验证客户端，不必写进仓库。
你也可以直接跑：

```bash
lightdocbot -v generate samples/python_toy --skip-html
```

先看日志里 `Creating chat model` 那一行。
mode、model、base_url 必须是你以为的那些。
若这里就错了，后面的提示词再精致也没用。

再看 compact 是否更新了页面。
`Compact writer updated ...` 表示至少一页写入了新文本。
`skipped` 表示那一页失败并保留基线。
全部 skipped 加上 HTTP 成功，高度怀疑空 content 或思考通道。

最后才打开 HTML。
模型与 MDWeb 同时失败时，日志会缠在一起。
本章只要求模型半边先绿。

## 5c.17 测试教你的边界

`test_factory_defaults_to_local` 不启动服务器。
它只断言默认模式。
`test_factory_cloud_override` 只断言覆盖。
这两条测试保护的是选择逻辑。

它们不保护 URL 规范化。
那是一个你在自己的 fork 里值得补上的测试：
输入 `http://127.0.0.1:8080`，期望 `.../v1`；
输入已带 `/v1` 的地址，期望不变；
输入带尾斜杠的地址，期望规范化后稳定。

它们也不保护密钥策略。
你可以写：云端模式在缺少环境变量时抛出包含变量名的错误；
本地模式在全空时返回 `local-unused`。
这类测试不需要网络。
LLM 适配器的单元测试应当大部分不需要网络。
需要网络的放到手动连通清单，或带 skip 的集成测试。

`test_compact_writer_updates_pages` 用假提供者证明写作者不依赖真实 ChatOpenAI。
这是整章最重要的测试课。
若 compact 测试必须连 llama.cpp 才能绿，CI 就不再能在普通跑者上保护写作逻辑。
假对象返回带标题的 Markdown，断言 `index.md` 含 “Improved summary”。
你在读测试时，等于在读端口的使用说明书。

## 5c.18 常见失败对照表

连不上端口。
看 `base_url` 的主机与端口是否等于 `llama-server` 实际监听的值。
本仓库某开发者机器用 9931，默认 YAML 用 8080。
不要提交 9931。
用 `local.yaml` 或 `LIGHTDOCBOT_LLM_BASE_URL`。

404 或奇怪的路由错误。
多半是 base URL 写成了完整 completions 路径，或少了 `/v1`。
看 INFO 日志里规范化后的地址。
用同一地址 `curl /v1/models`。

模型找不到。
YAML 仍是 `local-model`，或 id 与 `/v1/models` 不一致。
复制粘贴，注意量化后缀。

云端 401。
`OPENAI_API_KEY` 未设置，或设置在错误的环境。
确认 `.env` 在项目根，且 `load_dotenv(..., override=False)` 能读到。
shell 里 `echo` 变量是否非空，不要把密钥贴进聊天记录。

HTTP 200 但页面不更新。
思考模板。
设 `disable_thinking: true`。
看 compact 是否 skipped。
用 `-v`。

上下文溢出。
改用 compact。
降低 `max_context_chars`。
不要指望适配器偷偷截断工具历史。
它不会。

把密钥提交进仓库。
`test_default_config_has_no_absolute_user_paths` 一类测试会挡一部分。
code review 挡其余。
`api_key: null` 必须保持。

## 5c.19 从零搭建时的顺序

先写端口三个方法。
再写一个假提供者让写作者测试绿。
再写设置模型：两个端点、模式、温度、max_tokens。
再写工厂选择。
再写真实适配器：规范化 URL、解析密钥、创建 ChatOpenAI。
再写 `disable_thinking`。
最后才在 README 里教 `llama-server` 与 `curl /v1/models`。

倒过来的顺序很常见：先把 llama.cpp 绑进 notebook，再补接口。
那样提示词会开始出现 URL 字符串。
一旦提示词知道端口，你就很难再换宿主。
请相信本章的顺序。

也不要第一天就做流式输出、多模型路由、嵌入向量。
文档增强需要一次完整补全。
流式对终端演示好看，对写文件帮助很小。
等 compact 在假提供者与真服务器上都能更新页面，再谈锦上添花。

## 5c.20 练习

写一个针对 `normalize_openai_compatible_base_url` 的参数化测试。
覆盖无后缀、已有 `/v1`、尾斜杠、尾斜杠加 `/v1`。
不要在测试里启动服务器。

写一个密钥测试。
用猴子补丁或环境夹具：云端缺变量时抛错；
本地缺变量且 `api_key` 为 None 时得到 `local-unused`；
`api_key_env` 有值时优先于 YAML 里的占位字符串。

在 `describe()` 的输出里确认不包含密钥。
给 `create_chat_model` 打日志的测试可以用 caplog，断言消息含 model 与 base_url，不含 `api_key=`。

设计一个“医生”诊断，但不要把它写进适配器类。
它可以是练习里的独立函数：尝试 GET `{base_url}/models`，打印模型 id 列表。
想一想它该属于 CLI 新动词，还是属于文档。
想一想失败时如何避免打印密钥头。

最后，解释为何 compact 写作者在空 content 时去看 `reasoning_content`，
而提供者又同时发送 `enable_thinking: false`。
把双重防御用自己的话写下来。
若你删掉其中一层，产品在哪一种模型上会静默变差？

## 5c.21 与配置章的边界

本章管“如何把设置变成聊天模型”。
下一章管“设置从哪些文件来、路径如何解析、MDWeb 如何被调用”。
边界在 `LlmSettings` 对象已经构造完成的那一刻。
加载器交出 `AppSettings`。
工厂只读 `settings.llm`。

请不要在 LLM 适配器里打开 YAML 文件。
请不要在 LLM 适配器里寻找项目根。
请不要在 LLM 适配器里调用 MDWeb。
这些越界会让“模型连不上”的失败变成“配置加载器与子进程缠在一起”的失败。

`OpenAiCompatibleProvider` 可以读环境变量，因为密钥解析是它的职责。
它只读端点上命名的那一个变量，加上回退逻辑。
它不扫遍 `os.environ`。
最小权限对配置同样成立。

## 5c.22 初学者问题

问：必须用 llama.cpp 吗？
不是。
任何 OpenAI 兼容的本地服务器都可以。
产品文档以 llama.cpp 为例，是因为教程常见、且 `/v1` 行为足够稳定。
适配器类名是 `OpenAiCompatibleProvider`，不是 `LlamaCppProvider`。
这个命名就是答案。

问：ChatOpenAI 会不会把数据发到 OpenAI？
取决于你给的 `base_url`。
指向 `127.0.0.1` 时，流量走本机回环。
指向 `api.openai.com` 时，流量走云。
类名里的 OpenAI 指协议，不一定指公司。
这正是为何日志要打印 base_url。

问：为什么类型是 Any？
因为 core 端口不想 import LangChain。
`core/` 保持对厂商 SDK 无知。
`Any` 在这里是边界标记，不是懒。
适配器模块可以知道具体类。

问：我能同时用两个本地模型吗？
当前设置只有一个 local 端点。
一次任务一个提供者。
若你需要按语言换模型，那是新的产品决定，要扩展设置与工厂。
不要在写作者里随机挑。
先证明一个模型的 compact 路径稳定。

问：`extra_body` 里可以放什么？
任何服务器会原样接受的 JSON 字段。
对 llama.cpp，常见的是 chat template 相关键。
乱放不认识的键可能导致 400。
把它当成高级逃生舱，而不是日常配置面。

问：温度 0 是不是更安全？
不一定。
有些模型在 0 时会更死板或更爱重复。
0.2 是仓库选择的温和值。
安全来自解析器事实与校验器，不来自温度。

## 5c.23 把适配器再读一遍当作验收

打开 `openai_compatible.py`，按职责默念。
模块 docstring 说：OpenAI 兼容，本地或云。
`normalize_openai_compatible_base_url` 管斜杠与 `/v1`。
`OpenAiCompatibleProvider` 保存模式、端点副本、温度、max_tokens。
`create_chat_model` 解析密钥、打无密钥日志、合并思考开关、返回 ChatOpenAI。
`describe` 给人看。
`_resolve_api_key` 执行环境优先与云端强制。
`LlmProviderFromSettings` 按模式选端点。
工厂文件只是薄包装。

若你能在白板上画出“YAML → LlmSettings → Factory → Provider → ChatOpenAI → Writer”，
中间没有箭头绕回 Typer 或解析器，你就通过了本章。
箭头一旦绕回去，本地优先会变成一团线。

## 5c.24 小结

LightDocBot 不把模型装进自己的进程。
它通过 OpenAI 兼容 HTTP 对话本地 llama.cpp 或云端点。
`ILlmProvider` 只要三个方法。
工厂按模式选端点。
适配器规范化 URL、谨慎解析密钥、可选关闭思考、创建 `ChatOpenAI`。
写作者保持无知。
小窗口用 compact 与短补全。
空 content 用双重防御。
密钥不进仓库、不进日志、不进 `/config`。

这些规则是智能体架构的一部分，不是文书工作。
读取私有源码树的文档智能体，不得通过随意提交变成散播密钥的工具。
当你增加第二个云厂商时，扩展端点设置与工厂选择。
不要从页面写作者内部调用 `os.environ`。

## 5c.25 把 LlmEndpointSettings 字段当作检查清单

请打开 `src/lightdocbot/core/models/config.py` 里的 `LlmEndpointSettings`。
每个字段都对应一次真实的失败。

`base_url` 默认 `http://127.0.0.1:8080/v1`。
它是 API 根，不是浏览器首页，也不是 GGUF 文件路径。
填成模型文件路径是初学者常见错误。
模型文件属于 `llama-server -m`，不属于 YAML 的这一行。

`api_key` 默认 None。
已提交文件必须保持 null。
运行时若走到这一字段，本地可能用它，云端更应使用环境变量。
把真实密钥写在这里，等于把密码写进可能被备份的文本。

`api_key_env` 默认在本地示例里是 `LIGHTDOCBOT_LOCAL_API_KEY`，
云端默认 `OPENAI_API_KEY`。
字段存的是变量名，不是变量值。
YAML 里出现 `sk-` 开头的长串，说明有人把值填进了错误的字段。

`model` 默认 `local-model`。
这是占位，不是 llama.cpp 的特殊关键字。
服务器不会因为看到 `local-model` 就自动选第一个权重。
它通常会报找不到模型。
报错是善意的。

`disable_thinking` 默认 False。
对普通补全模型保持 False。
对把推理放到旁路的模板设 True。
不要两者都试“看哪一个更快”。
先看 `content` 是否有字。

`extra_body` 默认 None。
只有当你读过服务器文档、知道某个 JSON 键会被识别时才用。
它不是存放注释的地方。
注释写在 YAML 的 `#` 行。

`LlmSettings` 把两个端点包在一起，外加 `mode`、`temperature`、`max_tokens`。
`mode` 是选择器。
温度与补全预算是共享旋钮。
若你发现本地需要 256、云端需要 2048，当前模型表达不了这一点。
那是扩展点：把 `max_tokens` 下放到端点，或接受一次任务一种预算。
在扩展之前，先问这种需求是否真实出现过。
过早把每个整数都分成两份，配置树会不可读。

## 5c.26 compact 写作者如何把一次 invoke 变成一页 Markdown

适配器的产品不是“连上了”，而是“页面变好了却没变假”。
请打开 `src/lightdocbot/application/agents/compact_writer.py` 的 `_message_text` 与 `_normalize_output`。
这是 LLM 章在应用层的收尾。

`invoke` 返回的对象可能把文本放在 `content` 字符串里。
也可能把 `content` 做成块列表，其中某些块 `type == "text"`。
还可能把正文放进 `additional_kwargs["reasoning_content"]`。
写作者按这个顺序取文本。
取到空字符串时，这一页不会写入空虚。

取到文本之后，规范化开始工作。
若模型用三反引号把整页包起来，去掉围栏。
若模型丢掉 YAML front matter，从草稿里借回原来的 `title` 与 `order`。
若仍然没有 `# ` 标题，返回 None，这一页跳过。
只有规范化后的文本与草稿不同，才调用发射器 `write_page`。

请注意：发射器仍是 `MarkdownSiteBuilder`。
写作者不自己 `Path.write_text`。
LLM 适配器不写文件。
三层各管各的。
你在排障时可以问：失败发生在 HTTP、发生在规范化，还是发生在写入？
日志里的 `skipped` 多半是前两层。
磁盘上文件时间戳没变，也多半是前两层。

假提供者测试故意返回合法 front matter 加一句 “Improved summary”。
它证明：一旦适配器交出像样的聊天对象，compact 路径能更新页面。
真实 llama.cpp 只要产生类似形状的 `content`，就会走上同一条路。
形状比模型品牌重要。

## 5c.27 与 --skip-llm 对照，确认适配器不是流水线本身

请连续跑两次。

第一次：

```bash
lightdocbot generate samples/python_toy --skip-html --skip-llm
```

日志应出现跳过 LLM 写作者的说明。
不会出现 `Creating chat model`。
`index.md` 仍有 `add` 与 `Calculator` 的链接或列表。
这次成功，证明适配器不在关键路径上。

第二次去掉 `--skip-llm`，保持 `--skip-html`。
日志应出现创建聊天模型。
若服务器未启动，失败应来自连接错误，而不是解析器错误。
Markdown 基线在失败后仍应存在，因为 `write_site` 先发射确定性页面。
这是产品承诺：适配器失败不得抹掉解析器已经捕获的结构。

若第二次成功但页面变得更差——例如丢掉参数表——那是提示词与规范化的问题，
仍不一定是 URL 问题。
先用 diff 看基线与增强后的差异。
再决定是收紧系统提示，还是降低温度，还是缩短上下文。
适配器只保证你能说话。
它不保证对方说得有用。

## 5c.28 一张从端口到 HTTP 的对照表，用自己的话背下来

端口方法 `mode` 对应设置字段 `llm.mode` 或请求覆盖。
端口方法 `create_chat_model` 对应一次 `ChatOpenAI` 构造，内部会发 HTTP。
端口方法 `describe` 对应日志与人类排障，不对应某个 REST 动词。

设置字段 `base_url` 对应客户端的 API 根。
设置字段 `model` 对应请求 JSON 里的 `model`。
设置字段 `max_tokens` 对应补全上限。
设置字段 `temperature` 对应采样温度。
设置字段 `disable_thinking` 对应 `extra_body.chat_template_kwargs.enable_thinking`。
设置字段 `api_key_env` 对应 `os.environ.get`。

没有任何设置字段对应“请发明一个不存在的方法”。
那是提示词与解析器的边界。
LLM 章反复强调这件事，是因为适配器一旦工作，人们会把所有质量问题都怪到模型头上。
有些该怪解析器。
有些该怪规划器。
有些才该怪宿主。
分得清，才能调得动。

## 5c.29 为什么默认温度不是零，以及你何时该动它

文档增强看起来应该完全确定。
解析器是确定的。
规划器是确定的。
发射器是确定的。
唯独聊天补全带随机性。
于是有人把温度改到 0，期望每次增强得到同一页。

LightDocBot 选择 0.2，而不是 0。
原因很平淡。
部分本地模型在温度为 0 时会过度重复标题，或死死抓住草稿里的某一句。
一点点温度让它能改写摘要，同时仍靠近事实块。
即便如此，两次运行的散文也不会字节级相同。
产品并不承诺字节级相同。
产品承诺签名不漂，front matter 不丢，链接仍指向计划页面。

何时该动温度？
若模型开始发明不存在的重载，先不要升温，先检查事实块是否被截断得太狠。
截断会让模型“补全”它没看见的方法。
若模型改写太胆小，摘要几乎等于文档字符串，可以试 0.3。
超过 0.5 对 API 参考通常没有好处。
那是故事模式的温度，不是参考手册的温度。

`max_tokens` 与温度是一对邻居。
温度决定怎么说。
`max_tokens` 决定能说多久。
512 对单页摘要够用。
若你看到输出在句子中间被切断，这才是提高补全上限的理由。
若你看到输入溢出，提高补全上限会让事情更糟。
请先读报错里是 prompt too long 还是 completion truncated。
两种病的药相反。

## 5c.30 本地端口占用、防火墙与“连不上”的三种不同故事

故事一：什么都没监听。
`llama-server` 没启动。
`curl` 立刻失败。
YAML 再正确也无用。
先启动服务器。

故事二：监听了另一个端口。
进程在 9931，YAML 仍写 8080。
`curl` 打 8080 失败，打 9931 成功。
这是 `local.yaml` 存在的全部理由。
不要为了迁就本机端口去改 `default.yaml`。
那份文件是给所有克隆看的。

故事三：监听了正确端口，但 base URL 写成了 `http://0.0.0.0:8080/v1`。
`0.0.0.0` 是绑定地址，不是连接地址。
客户端应连 `127.0.0.1` 或真实主机名。
把绑定与连接填反，是服务器文档读半截时的典型事故。
适配器不会替你纠正这种语义错误。
规范化函数只处理斜杠与 `/v1`。

防火墙与公司代理是第四种故事。
本机回环通常不受影响。
云端模式才会碰到代理。
那不属于 LightDocBot 代码能诚实承诺的范围。
把 `httpx` 的代理环境变量留给操作者文档。
不要在适配器里硬编码代理 URL。

## 5c.31 把 ChatOpenAI 当作可替换零件，而不是身份认同

为什么用 `langchain_openai.ChatOpenAI` 而不是官方 OpenAI Python SDK？
因为写作者与 DeepAgents / LangGraph 工具循环都期望 LangChain 消息类型。
`SystemMessage` 与 `HumanMessage` 出现在 compact 路径。
deep 路径把同一模型对象交给 harness。
一个客户端同时服务两条写作者策略，这是选型的真正理由。

若将来 LangChain 客户端行为让你痛苦，替换点仍是 `create_chat_model`。
只要新对象能 `invoke` 消息列表，compact 就能用。
只要它能被 `create_deep_agent` 接受，deep 就能用。
不要把替换扩散到提示词字符串里。
不要在五个文件里同时改 import。

`pyproject.toml` 把 `langchain-openai` 列为依赖。
那是适配器的依赖，不是 core 的依赖。
core 只有端口。
安装图与架构图应当吻合。
若有一天 core 开始 import `ChatOpenAI`，本章的整座墙就倒了。

## 5c.32 给同事的三句话版本

若你必须在站会上用三句话解释本章，可以用这三句。
第一句：我们不把权重链进 Python，我们对话 OpenAI 兼容的 `/v1`。
第二句：工厂按 local/cloud 选端点，适配器管 URL、密钥和思考开关。
第三句：写作者只拿到聊天模型对象，因此换宿主不必改提示词。

三句话背后的文件是 `provider_factory.py` 与 `openai_compatible.py`。
三句话背后的测试是 `test_llm_factory.py` 与 compact 的假提供者。
三句话背后的操作是 `curl /v1/models` 加 `local.yaml` 里的真实模型 id。
会说这三句，就能带新人过这一层。
会打开那几个文件，才算自己过了这一层。

补充一句只在失败时才说的话。
若 compact 更新零页而 HTTP 成功，先关思考通道，再查模型 id，最后才怀疑提示词。
这个顺序能省掉一晚上的无方向调试。
提示词当然可能有错，但本地优先项目里，空 content 比提示词更常是真凶。
把真凶放在适配器能修复的范围内，是本章存在的理由。
提示词属于第 5 章与第 8 章。
HTTP 形状属于本章。
别把两本账混成一笔。
混账的结果是：有人改提示词去“修复”一个少了 `/v1` 的 URL。
那种修复有时碰巧成功，因为错误信息变了。
它不是成功。
它是两层同时出错时的幻觉。
请用 `curl` 把 HTTP 层先钉死。
钉死之后，再让写作者说话。
这就是本地优先的调试礼貌。
礼貌看起来慢。
比起把密钥贴进群里求人看日志，它其实更快。
也更安全。
安全在这一层不是口号。
它是字段选择、日志省略和 gitignore 共同堆出来的。
字段在 `LlmEndpointSettings`。
日志在 `create_chat_model`。
gitignore 在 `.env` 与 `config/local.yaml`。
三处一起，才配得上读取别人源码的智能体。
少一处，就回到“教程能跑、仓库不能公开”的状态。
LightDocBot 拒绝那种状态。
你的 fork 也应当拒绝。


## 5c.33 小结后再往站点走



LightDocBot 不把模型装进自己的进程。
它通过 OpenAI 兼容 HTTP 对话本地 llama.cpp 或云端点。
`ILlmProvider` 只要三个方法。
工厂按模式选端点。
适配器规范化 URL、谨慎解析密钥、可选关闭思考、创建 `ChatOpenAI`。
写作者保持无知。
小窗口用 compact 与短补全。
空 content 用双重防御。
密钥不进仓库、不进日志、不进 `/config`。

这些规则是智能体架构的一部分，不是文书工作。
读取私有源码树的文档智能体，不得通过随意提交变成散播密钥的工具。
当你增加第二个云厂商时，扩展端点设置与工厂选择。
不要从页面写作者内部调用 `os.environ`。

第 5d 章把隐私主题继续带到 MDWeb 路径、Markdown 契约，
以及让可移植默认值无法覆盖开发者机器本地真相的合并顺序。
模型连上了之后，文档仍然要变成站点。
那是另一组平凡但昂贵的决定。

