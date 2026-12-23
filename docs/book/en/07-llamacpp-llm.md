---
title: llama.cpp and OpenAI-Compatible LLM Adapters
order: 7
---

# Chapter 5c — llama.cpp and OpenAI-Compatible LLM Adapters

Local-first agents rarely fail because the orchestration idea was
wrong. They fail because the base URL is missing `/v1`, because the
model id is still a placeholder, because cloud mode has no key, or
because a thinking template returned HTTP 200 with empty `content`.
LightDocBot's LLM layer exists to make those mundane failures boring
and fixable. This chapter teaches the adapter you would build if your
agent must talk to llama.cpp today and a cloud host tomorrow without
rewriting writers or prompts.

If you are new to "running a model," do not start by importing
LangChain. Start by understanding that a large language model in this
product is a *network service*. The documentation job is a Python
process. The model is usually another process. They meet over HTTP
using a dialect that looks like OpenAI's chat API. llama.cpp's server
speaks that dialect under `/v1`. So do many cloud vendors. LightDocBot
therefore owns one adapter, not a zoo of SDKs.

The files you will study live under
`src/lightdocbot/infrastructure/llm/`:

- `__init__.py` re-exports the factory and the provider.
- `provider_factory.py` chooses an endpoint profile.
- `openai_compatible.py` normalizes URLs, resolves keys, and builds
  LangChain's `ChatOpenAI`.

Writers depend on the port `ILlmProvider` in `core/ports/llm.py`.
Settings live in `LlmSettings` and `LlmEndpointSettings`. Compact
enrichment in `application/agents/compact_writer.py` is the first
real client of the chat model. You need all of those pieces to see
why a missing slash can look like a "broken agent."

## 5c.1 First principles: a model is a service, not a function

Beginners often write this invented sketch on day one:

```python
# invented_wrong_model_as_function.py
def complete(prompt: str) -> str:
    import my_bindings
    weights = my_bindings.load("/models/huge.gguf")
    return weights.generate(prompt)
```

That sketch hides four operational problems. Weights live in the
application process, so a model crash takes down the job. Upgrading
llama.cpp means reinstalling the Python package. Switching to a cloud
host means rewriting the function. Shipping the agent means shipping
gigabytes of weights or pretending the user's laptop already has them
in the right path.

LightDocBot's sketch is closer to this:

```python
# invented_right_model_as_service.py
import httpx

def complete(prompt: str, base_url: str, model: str, api_key: str) -> str:
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 512,
        },
        timeout=120.0,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
```

The invented function is not what LightDocBot ships — LangChain's
`ChatOpenAI` already speaks this protocol — but the idea is the
product idea. Configure a base URL, a model id, and a key. Keep the
weights elsewhere. Treat localhost and the public internet as the
same shape of endpoint.

### Misconception: "Local means in-process"

"Local" in LightDocBot means "the endpoint profile named local,"
usually `http://127.0.0.1:8080/v1`. The model still runs in another
process, often `llama-server` from llama.cpp. Local is about *where
the bytes live and who can see the source tree*, not about linking a
C++ library into Python.

If you link bindings in-process, you gain lower latency and one fewer
moving part. You lose isolation, you lose the ability to retarget
cloud with a YAML change, and you teach every contributor a compiler
story. For a teachable agent aimed at private repositories, HTTP
`/v1` is the better default.

## 5c.2 Why OpenAI-compatible HTTP beats custom protocols

A custom protocol feels original. It is also how your writer code
grows `if host == "llama":` branches. The OpenAI-compatible surface
is a social standard in local inference: a `base_url` ending in
`/v1`, `POST /chat/completions`, `GET /v1/models`, bearer tokens that
many local servers ignore.

LightDocBot leans on that social standard so compact prompts can be
ordinary `SystemMessage` and `HumanMessage` objects. Deep mode can
hand the same chat model to a tool harness. Neither writer knows
whether the TCP connection ended on your laptop or in a vendor data
center.

```python
# from core/ports/llm.py
class ILlmProvider(ABC):
    """Creates chat models for local or cloud OpenAI-compatible endpoints."""

    @abstractmethod
    def mode(self) -> LlmMode:
        """Active LLM mode."""

    @abstractmethod
    def create_chat_model(self) -> Any:
        """Return a LangChain BaseChatModel instance."""

    @abstractmethod
    def describe(self) -> str:
        """Human-readable description of the active endpoint."""
```

The port is small on purpose. LightDocBot does not need a grand
multi-provider SDK on day one. It needs one honest adapter and a
factory that can choose endpoint profiles. Add vendors by extending
settings and selection, not by sprinkling `if provider ==` through
agents.

### Try this: list models on a running local server

If you already have llama.cpp's server on port 8080, run:

```text
curl -s http://127.0.0.1:8080/v1/models
```

You should receive JSON with a `data` array of model objects. The
`id` field is what belongs in `config/local.yaml` under
`llm.local.model`. If the server is not running, the curl fails
immediately. That failure is healthier than a Python stack trace
from inside a writer thirty seconds later. LightDocBot does not
auto-discover models. Operators query `/v1/models` and write a real
id. The committed default uses the placeholder `local-model` so a
fresh clone does not pretend to know your GGUF filename.

## 5c.3 Settings: two endpoint profiles and shared knobs

Open `src/lightdocbot/core/models/config.py` at the LLM types.

```python
class LlmEndpointSettings(BaseModel):
    """Connection settings for one OpenAI-compatible endpoint."""

    base_url: str = "http://127.0.0.1:8080/v1"
    api_key: str | None = None
    api_key_env: str | None = None
    model: str = "local-model"
    disable_thinking: bool = False
    extra_body: dict | None = None


class LlmSettings(BaseModel):
    """LLM provider selection and endpoints."""

    mode: LlmMode = LlmMode.LOCAL
    temperature: float = 0.2
    max_tokens: int = 512
    local: LlmEndpointSettings = Field(default_factory=LlmEndpointSettings)
    cloud: LlmEndpointSettings = Field(
        default_factory=lambda: LlmEndpointSettings(
            base_url="https://api.openai.com/v1",
            api_key_env="OPENAI_API_KEY",
            model="gpt-4.1-mini",
        )
    )
```

Read this as a table of facts.

`mode` chooses which nested profile is active when the CLI does not
override. `temperature` and `max_tokens` are shared across profiles
so a local experiment and a cloud experiment start from the same
completion budget. Each profile then has its own URL, key policy,
model id, thinking switch, and optional `extra_body`.

`config/default.yaml` mirrors the same tree in YAML so operators
never have to guess the Pydantic field names:

```yaml
llm:
  mode: local  # local | cloud
  temperature: 0.2
  max_tokens: 512
  local:
    base_url: http://127.0.0.1:8080/v1
    api_key: null
    api_key_env: LIGHTDOCBOT_LOCAL_API_KEY
    model: local-model
    disable_thinking: false
  cloud:
    base_url: https://api.openai.com/v1
    api_key: null
    api_key_env: OPENAI_API_KEY
    model: gpt-4.1-mini
```

The YAML comments are part of the teaching surface. They tell you
to keep completions short so small context windows have room for
the prompt. They tell you never to commit real secrets. They tell
you the model id is a placeholder.

### Misconception: "One settings object per vendor SDK"

A beginner adds `OpenAISettings`, `LlamaCppSettings`, and later
`AnthropicSettings`, then writes three factories. LightDocBot adds
endpoint *profiles* that already speak one protocol. Vendor
differences that still matter — thinking flags, extra JSON body
fields — hang off the same profile. If you truly need a second
protocol, add a second adapter that still implements `ILlmProvider`.
Do not let writers see the vendor.

## 5c.4 `LlmProviderFactory`: selection at the edge

```python
# provider_factory.py
class LlmProviderFactory:
    """Creates ``ILlmProvider`` instances from settings (Factory pattern)."""

    def __init__(self, settings: LlmSettings) -> None:
        self._settings = settings

    def create(self, mode: LlmMode | None = None) -> ILlmProvider:
        return LlmProviderFromSettings.build(self._settings, mode_override=mode)
```

The factory is almost a one-liner. That is not laziness. Creation
policy belongs in one place so `--llm-mode` and YAML `mode` cannot
diverge. `DocumentationOrchestrator.run` does this:

```python
        mode = request.llm_mode or self._settings.llm.mode
        request = request.model_copy(update={"llm_mode": mode})
        llm_provider = self._create_provider(mode)
```

and `_create_provider` is:

```python
    def _create_provider(self, mode: LlmMode) -> ILlmProvider:
        return self._llm_factory.create(mode)
```

Writers receive an `ILlmProvider`. They never branch on "are we
local?" Compact enrichment asks for a chat model and invokes it.
Deep mode receives the same model object and wraps it in a harness.
Mode selection stays at the factory edge where settings and secrets
already live. Mixing credential lookup into prompt code is how
secret handling becomes untestable and how cloud keys leak into log
lines next to system messages.

`LlmProviderFromSettings.build` is the actual profile picker:

```python
class LlmProviderFromSettings:
    """Helper used by the factory to pick local vs cloud endpoint."""

    @staticmethod
    def build(settings: LlmSettings, mode_override: LlmMode | None = None) -> ILlmProvider:
        mode = mode_override or settings.mode
        endpoint = settings.local if mode is LlmMode.LOCAL else settings.cloud
        return OpenAiCompatibleProvider(
            mode=mode,
            endpoint=endpoint,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
        )
```

Local versus cloud is a single ternary. If you add a third mode
tomorrow, this helper grows a lookup table. Writers still do not
change.

### Try this: unit-test the factory without a server

`tests/test_llm_factory.py` already does the smallest honest test:

```python
def test_factory_defaults_to_local() -> None:
    factory = LlmProviderFactory(LlmSettings())
    provider = factory.create()
    assert provider.mode() is LlmMode.LOCAL
    assert "local" in provider.describe()


def test_factory_cloud_override() -> None:
    factory = LlmProviderFactory(LlmSettings())
    provider = factory.create(LlmMode.CLOUD)
    assert provider.mode() is LlmMode.CLOUD
```

Copy that habit. You can test selection without llama.cpp, without
network, and without keys. `describe()` is a string for humans and
for assertions. It includes mode, model, and base URL. It must never
include the API key.

```python
    def describe(self) -> str:
        return (
            f"{self._mode.value} OpenAI-compatible "
            f"model={self._endpoint.model} base_url={self._endpoint.base_url}"
        )
```

## 5c.5 URL normalization: the `/v1` footgun

If you remember one function from this chapter, remember this one.

```python
def normalize_openai_compatible_base_url(base_url: str) -> str:
    """Ensure the client talks to ``.../v1`` (OpenAI-compatible root)."""
    cleaned = base_url.rstrip("/")
    if cleaned.endswith("/v1"):
        return cleaned
    return f"{cleaned}/v1"
```

OpenAI-compatible clients treat `base_url` as the *API root*, not as
the full chat-completions path. They append `/chat/completions`
themselves. Operators, especially after reading a random tutorial,
sometimes paste:

```text
http://127.0.0.1:8080/v1/chat/completions
```

into YAML as `base_url`. The helper then sees no trailing `/v1`
after you already ate the path, or worse, a client appends another
segment and you request a nonsense URL. LightDocBot's helper only
adds `/v1` when it is missing. It does not try to strip
`/chat/completions`. Teaching operators to configure the API root is
the real fix. The default YAML already includes `/v1` for localhost
so the happy path is obvious.

Let us walk examples as a table of strings.

```text
input                                      normalized
http://127.0.0.1:8080                      http://127.0.0.1:8080/v1
http://127.0.0.1:8080/                     http://127.0.0.1:8080/v1
http://127.0.0.1:8080/v1                   http://127.0.0.1:8080/v1
http://127.0.0.1:8080/v1/                  http://127.0.0.1:8080/v1
https://api.openai.com/v1                  https://api.openai.com/v1
```

The helper runs in the provider constructor, so even a settings
object with a bare host becomes a legal root before the first HTTP
call:

```python
        self._endpoint = endpoint.model_copy(
            update={"base_url": normalize_openai_compatible_base_url(endpoint.base_url)}
        )
```

`model_copy` keeps the original settings object untouched. The
provider stores a normalized private copy. That matters in tests and
in `GET /config`, which reports the settings-level URL, not a
mutated global.

### Misconception: "The client will be smart about URLs"

HTTP clients are not your product manager. They concatenate paths.
A double `/v1/v1` or a `/v1/chat/completions/chat/completions` looks
like a 404 from a healthy server. You will debug the model, the
prompt, and the writer before you look at the URL. Normalize once at
the adapter boundary. Log the normalized URL when creating the
model. Then the transcript tells the truth.

```python
        logger.info(
            "Creating chat model mode=%s model=%s base_url=%s max_tokens=%s",
            self._mode.value,
            self._endpoint.model,
            base_url,
            self._max_tokens,
        )
```

### Try this: write four assertions

Invent a tiny test in your head or in a scratch file:

```python
from lightdocbot.infrastructure.llm.openai_compatible import (
    normalize_openai_compatible_base_url as n,
)

assert n("http://127.0.0.1:8080") == "http://127.0.0.1:8080/v1"
assert n("http://127.0.0.1:8080/") == "http://127.0.0.1:8080/v1"
assert n("http://127.0.0.1:8080/v1") == "http://127.0.0.1:8080/v1"
assert n("http://127.0.0.1:8080/v1/") == "http://127.0.0.1:8080/v1"
```

If you later teach a teammate one function in this package, teach
this one. It pays for itself the first time someone pastes a URL
from a browser address bar.

## 5c.6 Building `ChatOpenAI`

`create_chat_model` is the adapter's heart.

```python
    def create_chat_model(self) -> Any:
        api_key = self._resolve_api_key()
        base_url = self._endpoint.base_url
        logger.info(
            "Creating chat model mode=%s model=%s base_url=%s max_tokens=%s",
            self._mode.value,
            self._endpoint.model,
            base_url,
            self._max_tokens,
        )
        extra_body: dict = dict(self._endpoint.extra_body or {})
        if self._endpoint.disable_thinking:
            template_kwargs = dict(extra_body.get("chat_template_kwargs") or {})
            template_kwargs.setdefault("enable_thinking", False)
            extra_body["chat_template_kwargs"] = template_kwargs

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

LangChain's `ChatOpenAI` class is named after one vendor and speaks
the protocol many vendors share. LightDocBot uses it as a generic
OpenAI-compatible client. The kwargs are the contract:

- `model` must be a real id the server knows.
- `api_key` is required by the client library even when the server
  ignores it.
- `base_url` is the normalized `/v1` root.
- `temperature` 0.2 keeps prose slightly flexible without turning
  documentation into fiction.
- `max_tokens` 512 is a completion cap, not a context window.

`extra_body` is the escape hatch for JSON fields the typed client
does not model. Thinking flags travel here. If `extra_body` is empty,
LightDocBot omits it rather than sending `{}`. Some servers are
picky. Empty extras are not a feature.

Writers then call `model.invoke([...messages...])`. They do not
construct `ChatOpenAI` themselves. If LangChain ever replaces that
class, you change one adapter.

### Invented teaching client, so you see the HTTP

The following sketch is not used in production. It shows what
`ChatOpenAI` is doing for you.

```python
# invented_chat_post.py
from typing import Any
import json
import urllib.request


def raw_chat(base_url: str, api_key: str, model: str, user: str) -> str:
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You write API docs."},
            {"role": "user", "content": user},
        ],
        "temperature": 0.2,
        "max_tokens": 512,
    }
    req = urllib.request.Request(
        url=f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"]
```

When a local server is down, this fails at `urlopen`. When the model
id is wrong, you often get HTTP 404 or 400 with a JSON error. When
thinking mode swallows `content`, you get HTTP 200 and an empty
string. The rest of this chapter exists because that third case is
the one people misdiagnose.

## 5c.7 API keys: environment first, YAML almost never

```python
    def _resolve_api_key(self) -> str:
        # Prefer environment variables — never require secrets in committed YAML.
        if self._endpoint.api_key_env:
            value = os.environ.get(self._endpoint.api_key_env)
            if value:
                return value
            if self._mode is LlmMode.CLOUD:
                raise RuntimeError(
                    f"Cloud LLM requires environment variable {self._endpoint.api_key_env}"
                )
        if self._endpoint.api_key:
            return self._endpoint.api_key
        # llama.cpp often ignores the key; provide a non-secret placeholder.
        return "local-unused"
```

Read the order as policy.

1. If settings name an environment variable, and that variable is
   set, use it.
2. If the variable is missing and we are in cloud mode, fail with a
   message that names the expected env key. Do not start a job that
   will 401 after parsing a thousand files.
3. If YAML actually contains an inline `api_key`, use it. This is
   allowed for desperate local experiments and discouraged for
   anything committed.
4. Otherwise return the placeholder `local-unused` because many
   llama.cpp servers never look at `Authorization`.

Committed `config/default.yaml` sets `api_key: null` on both
profiles. Cloud names `OPENAI_API_KEY`. Local names
`LIGHTDOCBOT_LOCAL_API_KEY`. `.env.example` documents both. `.env`
is gitignored. Tests refuse dummy secrets in default YAML.

```python
# from tests/test_config_loader.py
    assert "api_key: local-unused" not in text
```

The placeholder exists only at runtime inside the adapter, not as a
committed fake key that someone might think is real.

### Misconception: "I will put the key in YAML so teammates get it"

Teammates should not share cloud keys through git. They should each
export `OPENAI_API_KEY` or use a secret store CI understands. Local
servers that need a key should use `LIGHTDOCBOT_LOCAL_API_KEY`.
Inline YAML keys leak through screenshots, copies of `local.yaml`,
and backup tools. LightDocBot's policy is not paperwork. A
documentation agent that reads private source trees must not become
a secret-spreading tool through casual commits.

`GET /config` exposes base URLs and modes. It never returns keys:

```python
        return ConfigSummaryResponse(
            llm_mode=settings.llm.mode,
            local_base_url=settings.llm.local.base_url,
            cloud_base_url=settings.llm.cloud.base_url,
            mdweb_cli_path=str(settings.mdweb.cli_path),
            markdown_dir=str(settings.output.markdown_dir),
            html_dir=str(settings.output.html_dir),
        )
```

If you add fields to that summary, add URLs and modes, not secrets.

### Try this: prove cloud mode fails closed

With the variable unset:

```python
import os
from lightdocbot.core.enums import LlmMode
from lightdocbot.core.models.config import LlmSettings
from lightdocbot.infrastructure.llm.provider_factory import LlmProviderFactory

os.environ.pop("OPENAI_API_KEY", None)
provider = LlmProviderFactory(LlmSettings()).create(LlmMode.CLOUD)
try:
    provider.create_chat_model()
    print("unexpected success")
except RuntimeError as exc:
    print(exc)
```

You should see a runtime error naming `OPENAI_API_KEY`. That is the
adapter doing product work: fail before the pipeline pretends cloud
enrichment is possible.

## 5c.8 Thinking models and `disable_thinking`

Some local chat templates emit reasoning into a side channel and
leave the normal `content` field empty. From the HTTP client's point
of view the call succeeded. From the documentation product's point
of view nothing useful was written, and a naive writer might
overwrite a good baseline with emptiness or report success after
updating zero pages.

LightDocBot defends twice: at the provider, and at the compact
writer.

Provider side, when `disable_thinking` is true:

```python
        extra_body: dict = dict(self._endpoint.extra_body or {})
        if self._endpoint.disable_thinking:
            # llama.cpp + Qwen-style thinking models honor this chat template flag.
            template_kwargs = dict(extra_body.get("chat_template_kwargs") or {})
            template_kwargs.setdefault("enable_thinking", False)
            extra_body["chat_template_kwargs"] = template_kwargs
```

`setdefault` matters. If an operator already put
`enable_thinking: false` (or true) in `extra_body`, the adapter
respects the explicit value. The flag is a defaulting helper, not a
blunt overwrite. Copy `extra_body` before mutating so settings
objects are not silently changed for the rest of the process.

`config/local.yaml.example` tells operators to set
`disable_thinking: true` for Qwen-style GGUFs served by llama.cpp.
The committed default leaves it `false` because not every local
model needs it, and because surprising extra JSON can confuse a
strict server.

Writer side, `_message_text` in `compact_writer.py`:

```python
        if not text.strip():
            extra = getattr(response, "additional_kwargs", None) or {}
            reasoning = extra.get("reasoning_content") or extra.get("reasoning")
            if isinstance(reasoning, str):
                text = reasoning
```

If `content` is empty, the writer looks for `reasoning_content` as a
last resort. That is recovery, not the preferred path. Prefer
disabling thinking so documentation prose lands in `content`. Use
the fallback so a misconfigured host still yields text instead of
blank pages.

`_normalize_output` then refuses empty content:

```python
        if not content:
            return None
```

and refuses output with no Markdown heading:

```python
        if "# " not in text:
            return None
```

Empty enrichments are silent failures: HTTP 200, job continues,
Markdown unchanged. The dual defense exists because silence looks
like success until you open a file.

### Misconception: "HTTP 200 means the page improved"

Status codes tell you the server accepted the request. They do not
tell you the product received usable prose. Always inspect
`content`, and keep a deterministic baseline on disk *before* the
LLM runs so a blank completion cannot vandalize structure. Chapter 5
already taught that ordering. This chapter explains the blank.

If you follow a Qwen GGUF tutorial and skip this section, you will
believe the agent is broken. It may only be refusing to overwrite
deterministic documentation with empty model output — or it may be
writing nothing because thinking stole the completion.

### Try this: log one raw message

In a scratch session with a running local server, create a provider
from settings and invoke a tiny prompt. Print `repr(response.content)`
and `getattr(response, "additional_kwargs", None)`. If content is
`''` and kwargs hold a novel, set `disable_thinking: true` and try
again. Do not start rewriting prompts until you have seen the raw
message. Prompt work cannot fix a template that never puts prose in
`content`.

```python
# invented probe
from langchain_core.messages import HumanMessage
from lightdocbot.infrastructure.config_loader import load_settings
from lightdocbot.infrastructure.llm.provider_factory import LlmProviderFactory

settings = load_settings()
model = LlmProviderFactory(settings.llm).create().create_chat_model()
response = model.invoke([HumanMessage(content="Reply with the word ping.")])
print("CONTENT", repr(getattr(response, "content", None)))
print("KWARGS", getattr(response, "additional_kwargs", None))
```

## 5c.9 Temperature, `max_tokens`, and context windows

These three numbers get mixed together in beginner conversations.
Separate them.

**Temperature** is a sampling knob. `0.2` is LightDocBot's default.
Documentation wants stable vocabulary. A temperature of `1.0` makes
the writer more surprising, which is the opposite of API reference
hygiene. You can still get invented methods at `0.2` if the prompt
is weak; temperature is not a truth serum. It is a creativity dial.

**`max_tokens`** is the completion budget. LightDocBot defaults to
512. That is how many tokens the model may *emit*, not how many it
may *read*. Raising completion length cannot repair an oversized
prompt. If input plus output exceed the server's context window, you
get an error about inputs not fitting, not a longer essay.

**Context window** is a property of the *server and the GGUF*, not of
LightDocBot YAML. A 4k-context small model cannot hold DeepAgents
tool schemas, a long system prompt, and a fat `get_symbol` payload.
That is why the product default writer is compact, why
`max_context_chars` truncates facts, and why `max_tokens` stays
modest.

```yaml
# from config/default.yaml
  temperature: 0.2
  # Keep completions short so small llama.cpp context windows have room for the prompt.
  max_tokens: 512
```

```yaml
# agent section, same file
  writer_mode: compact
  max_context_chars: 3500
```

Compact mode exists partly so a 512-token completion budget can
still yield a usable page when the input facts are truncated
deliberately. Deep mode shares the same completion cap and still
cannot fix input overflow caused by tool schemas and multi-turn
history.

### Invented overflow story

```text
System prompt:           400 tokens
Tool schemas:           1200 tokens
Two tool results:       1800 tokens
History:                 700 tokens
Completion budget:       512 tokens
------------------------------------
Total demand:           4612 tokens
Server context:         4096 tokens
Result:                 error, inputs do not fit
```

No YAML `max_tokens: 4096` repairs that. You must shrink input:
compact writer, smaller tools, lower `max_context_chars`, or a
larger host. LightDocBot chooses compact by default because
local-first was a product goal.

## 5c.10 How compact enrichment actually calls the model

You should see a real client, not only the factory.

```python
        model = self._llm_provider.create_chat_model()
        # ...
            response = model.invoke(
                [
                    SystemMessage(content=_COMPACT_SYSTEM),
                    HumanMessage(content=prompt),
                ]
            )
            content = self._message_text(response)
            markdown = self._normalize_output(content, draft, page)
            if markdown and markdown.strip() != draft.strip():
                self._emitter.write_page(markdown_dir, page.relative_path, markdown)
```

The system prompt is short and contractual:

```python
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

The human prompt includes truncated symbol facts and the current
Markdown draft. The writer then:

1. Extracts text, including reasoning fallback.
2. Strips accidental ```markdown fences.
3. Restores front matter if the model dropped it.
4. Rejects output with no heading.
5. Writes only if the text actually changed.

The provider's job was to give a chat model that returns something
in `content`. The writer's job is to treat that something as
untrusted Markdown. Neither job should leak into `main.py`.

Deep mode uses the same `create_chat_model()`:

```python
    def _create_deep_agent(self, toolset: DocumentationToolset) -> Any:
        model = self._llm_provider.create_chat_model()
        tools = toolset.as_langchain_tools()
        # create_deep_agent or create_react_agent ...
```

Two harnesses, one adapter. That is the payoff of a small port.

## 5c.11 Environment overrides for CI and quick experiments

`config_loader.py` applies a handful of environment variables after
YAML merge:

```python
    if os.environ.get("LIGHTDOCBOT_LLM_BASE_URL"):
        local["base_url"] = os.environ["LIGHTDOCBOT_LLM_BASE_URL"]
    if os.environ.get("LIGHTDOCBOT_LLM_MODEL"):
        local["model"] = os.environ["LIGHTDOCBOT_LLM_MODEL"]
```

These patch the *local* profile. They exist so CI and throwaway
experiments can retarget a server without rewriting files. They are
not a general "every YAML key has an env twin" system. Cloud URLs
are not in this list. Keys are not in this list as values; keys use
`api_key_env` names instead.

`.env.example` shows the same knobs commented out:

```text
# LIGHTDOCBOT_LLM_BASE_URL=http://127.0.0.1:8080/v1
# LIGHTDOCBOT_LLM_MODEL=local-model
```

Dotenv loads from the project root with `override=False`, so a
variable already exported in your shell wins. That is the correct
precedence for CI: the runner's environment is truth.

```python
    load_dotenv(root / ".env", override=False)
```

### Try this: override the model id without editing YAML

```text
LIGHTDOCBOT_LLM_MODEL=my-real-id lightdocbot generate samples/python_toy --skip-html --name toy
```

Then run `lightdocbot --verbose ...` and read the "Creating chat
model" line. You should see `model=my-real-id`. If you still see
`local-model`, either the process did not inherit the variable or
`local.yaml` and merge order surprised you. Chapter 5d explains
merge order. This chapter's lesson is that env overrides exist for
the local URL and model id specifically.

## 5c.12 Logging without leaking secrets

The create-model log line is a checklist of what is safe:

```text
mode, model, base_url, max_tokens
```

Unsafe, never log:

```text
api_key, Authorization headers, raw .env contents, extra_body if it
might contain tokens
```

LightDocBot currently logs `extra_body` only indirectly by sending
it. It does not print the key. If you add debug dumps, dump
`provider.describe()` and `settings.llm.mode`, not
`dict(os.environ)`.

An invented bad log:

```python
# invented_bad_log.py — do not do this
logger.info("headers=%s", {"Authorization": f"Bearer {api_key}"})
```

An invented good log:

```python
logger.info("endpoint %s", provider.describe())
```

Code review for agent projects should treat key-shaped strings in
logs as bugs, even in DEBUG.

## 5c.13 Failure catalog: what you will see and what it means

Name the failures so they stop feeling like "AI is flaky."

**Connection refused.** llama.cpp is not running on that host/port.
Start the server. Check `base_url`. `--skip-llm` proves the rest of
the pipeline.

**404 on `/v1/models`.** Wrong port, or the server is not the
OpenAI-compatible one, or you doubled `/v1`. Curl the URL yourself.

**404 or 400 on chat completions with a model error.** The model id
in YAML is still `local-model` or otherwise unknown. Curl
`/v1/models` and copy a real id into `local.yaml`.

**401/403 in cloud mode.** Missing or wrong `OPENAI_API_KEY`. The
adapter should have failed earlier if the env var was absent. If
the var is present but invalid, the HTTP error arrives at invoke
time. Compact writer logs a warning and skips that page.

**Timeout.** Local generation on a CPU-only small machine can exceed
client timeouts. LangChain and httpx timeouts are not LightDocBot
YAML today. If you hit this, either skip LLM, use a smaller model,
or raise timeouts in a fork of the adapter — not in the writer.

**HTTP 200, empty content.** Thinking template. Set
`disable_thinking: true`. Check `reasoning_content`.

**HTTP 200, invented APIs.** The model is too small or the prompt is
being ignored. Keep the deterministic baseline. Tighten the system
prompt. Do not raise temperature. Compact mode plus validation is
the product's answer, not "trust the model more."

**Context overflow errors.** Deep mode on a 4k window. Switch
`writer_mode: compact` or use a larger host.

```python
            except Exception as exc:
                logger.warning(
                    "Compact writer skipped %s (%s)",
                    page.relative_path,
                    exc,
                )
```

A skipped page is not a crashed job. The baseline remains. That is
why the adapter's job is to make mundane failures visible in logs
rather than fatal unless you are in cloud mode without a key.

## 5c.14 Why there is no automatic model discovery

A beginner asks for `GET /v1/models` inside `create_chat_model` to
pick the first id. That is convenient on a laptop with one GGUF
loaded. It is chaotic in CI with a shared server, and it hides
misconfiguration. LightDocBot makes the operator write the id.

Placeholder `local-model` is an alarm, not a default that magically
works. `tests/test_config_loader.py` even asserts that a real
`local.yaml` on the author's machine does *not* still say
`local-model`, because a working checkout should have been
personalized:

```python
    assert settings.llm.local.model != "local-model"
```

That assertion is environment-specific to a developer machine that
already has `local.yaml`. A fresh clone without `local.yaml` keeps
the placeholder. Both states are honest. Discovery would blur them.

### Invented discovery anti-pattern

```python
# invented — do not add
def guess_model(base_url: str) -> str:
    import httpx
    data = httpx.get(f"{base_url}/models").json()["data"]
    return data[0]["id"]
```

Problems: extra network at container build, surprise model changes
when someone loads a second GGUF, no record of operator intent,
harder tests. If you add discovery, add it as an explicit CLI
command `lightdocbot models` that prints ids. Do not guess inside
the factory.

## 5c.15 `extra_body` as a vendor seam

`LlmEndpointSettings.extra_body` is an optional dict. Advanced
operators can pass llama.cpp sampling fields without LightDocBot
modeling each one. The adapter copies the dict and may add
`chat_template_kwargs`.

```python
        extra_body: dict = dict(self._endpoint.extra_body or {})
```

The copy is shallow. Nested dicts such as `chat_template_kwargs` are
copied again before `setdefault`. That double copy is the difference
between "settings stay as loaded" and "the first `create_chat_model`
mutates YAML-derived objects for everyone."

```yaml
# invented local.yaml fragment
llm:
  local:
    extra_body:
      chat_template_kwargs:
        enable_thinking: false
```

If you already write that YAML, you can leave `disable_thinking`
false; the explicit extra wins via `setdefault` only filling
absence. Prefer the named flag anyway. Named flags are documentable.
Raw extras are a power tool.

Do not put API keys in `extra_body`. Someone will log it.

## 5c.16 Package exports and import paths

```python
# infrastructure/llm/__init__.py
from lightdocbot.infrastructure.llm.provider_factory import LlmProviderFactory
from lightdocbot.infrastructure.llm.openai_compatible import OpenAiCompatibleProvider

__all__ = ["LlmProviderFactory", "OpenAiCompatibleProvider"]
```

Application code that is not the factory module should import the
port, not the class, except at the composition root.
`build_container` constructs `LlmProviderFactory(settings.llm)`.
Writers type against `ILlmProvider`. That is hexagonal architecture
in one sentence.

```python
# from composition/container.py
    llm_factory = LlmProviderFactory(settings.llm)
```

If a compact writer file ever imports `ChatOpenAI` directly, the
seam has leaked. Search for that import in `application/` when you
review a fork. It should not be there.

## 5c.17 Cloud mode as a profile, not a different product

Cloud mode is not "use OpenAI's Python SDK." It is "pick the cloud
endpoint profile and require its env key." The same `ChatOpenAI`
class runs. The same compact writer runs. The same prompts run. You
changed YAML and an environment variable.

That sameness is a teaching gift and a risk. The gift: writers stay
stable. The risk: operators assume cloud quality will fix a bad
prompt or a missing `disable_thinking` habit they never needed in
the cloud. Cloud models usually put prose in `content`. Local
thinking models often do not. Test both if you claim both work.

Default cloud model id in YAML is `gpt-4.1-mini`. Treat it as an
example, not a promise that your account has that exact id. Override
in `local.yaml` or a team `--config`. Do not commit account-specific
ids that surprise other machines if you can avoid it. The committed
default is a portable illustration.

```python
            model="gpt-4.1-mini",
```

in the Pydantic default_factory matches the YAML. Keep them in sync
when you change either.

## 5c.18 Annotated walk through `openai_compatible.py`

Read the file as a sequence of responsibilities.

1. Import logging, os, LangChain `ChatOpenAI`, enums, settings, port.
2. Define `normalize_openai_compatible_base_url`.
3. Define `OpenAiCompatibleProvider` with constructor normalization.
4. Implement `mode`, `create_chat_model`, `describe`, `_resolve_api_key`.
5. Define `LlmProviderFromSettings.build` as the profile picker.

There is no retry loop. There is no streaming. There is no tokenizer.
Those omissions are product scope. Streaming would matter for a chat
UI. This product writes files. Retries can live in the writer
(`max_write_retries`) rather than in HTTP, because a retry policy
for documentation is about pages and validation, not about TCP.

If you add retries at HTTP level, keep them in the adapter and make
them visible in logs. Do not hide a triple retry inside
`create_chat_model` without a counter. Silent retries look like a
slow laptop.

```python
# invented retry sketch — not shipped
for attempt in range(3):
    try:
        return ChatOpenAI(**kwargs)
    except Exception:
        logger.warning("create_chat_model attempt %s failed", attempt)
```

Note that constructing `ChatOpenAI` usually does not hit the
network. Failures often occur at `invoke`. Retries belong around
`invoke` in the writer, which already catches per-page exceptions.
Do not duplicate that in the provider unless construction itself
needs I/O.

## 5c.19 A fake provider for tests and demos

When you test writers, you should not need llama.cpp. Implement a
tiny stand-in.

```python
# invented_fake_provider.py
from lightdocbot.core.enums import LlmMode
from lightdocbot.core.ports.llm import ILlmProvider


class ScriptedModel:
    def __init__(self, text: str) -> None:
        self._text = text

    def invoke(self, messages: list) -> object:
        class Msg:
            content = self._text
            additional_kwargs: dict = {}
        return Msg()


class FakeProvider(ILlmProvider):
    def __init__(self, text: str) -> None:
        self._text = text

    def mode(self) -> LlmMode:
        return LlmMode.LOCAL

    def create_chat_model(self) -> object:
        return ScriptedModel(self._text)

    def describe(self) -> str:
        return "fake local scripted model"
```

Point a compact writer at `FakeProvider` and you can assert that
front matter survived, or that empty `content` did not overwrite a
draft. That test is more valuable than a live llama.cpp test in CI
if CI has no GPU. Keep one optional live test for people who have a
server, similar to `test_mdweb_generate_html` skipping when the CLI
is missing.

The port made the fake possible. If writers constructed `ChatOpenAI`
directly, every test would need network or heavy mocking of LangChain
internals.

## 5c.20 Security notes specific to LLM adapters

A documentation agent reads source. Source may contain secrets that
were already committed by mistake. Those secrets can flow into
prompts if you dump whole files. Compact mode dumps *structured
symbol JSON*, truncated, not raw files. Deep tools return selected
symbols. Still, treat prompts as sensitive logs. Do not log full
prompts at INFO. DEBUG may include them in a fork; default
LightDocBot compact code logs page paths, not prompt bodies.

Outbound, the adapter sends source-derived facts to whichever host
you configured. Local mode keeps that traffic on loopback if the
URL is loopback. Cloud mode sends facts to a vendor. That is why
mode is an operator choice on the CLI and in YAML, not a hidden
upgrade. Never "fall back to cloud" because local failed. A surprise
cloud call is a privacy incident.

```python
# invented dangerous fallback — do not add
        try:
            return local_provider.create_chat_model()
        except Exception:
            return cloud_provider.create_chat_model()
```

LightDocBot does not do that. Failed local enrichment skips a page
or fails the job. It does not phone home.

## 5c.21 Exercise 1: draw the hop list for one compact page

On paper, list every hop from `--llm-mode local` to a Markdown write
for `python/index.md`:

1. Typer sets `DocJobRequest.llm_mode`.
2. Orchestrator resolves mode against settings.
3. `LlmProviderFactory.create(mode)` picks the local endpoint.
4. `OpenAiCompatibleProvider` normalizes URL and holds temperature.
5. Compact writer calls `create_chat_model()`.
6. `_resolve_api_key` returns env, YAML, or `local-unused`.
7. `ChatOpenAI.invoke` POSTs to `{base_url}/chat/completions`.
8. `_message_text` reads `content` or reasoning fallback.
9. `_normalize_output` restores front matter if needed.
10. `emitter.write_page` persists Markdown.

If you can list those hops, you can debug any one of them without
blaming "the AI."

## 5c.22 Exercise 2: add a third profile named `staging`

Design, do not rush to implement, a `LlmMode.STAGING` that points at
an internal OpenAI-compatible gateway. Where do you add the enum
value? Where does YAML grow a nested object? Where does
`LlmProviderFromSettings.build` change? Do writers change?

Teaching answer: enum, `LlmSettings.staging` endpoint, factory
ternary becomes a mapping, YAML documents the URL, CLI `--llm-mode`
gains a value for free because it already uses the enum. Writers
unchanged. If your design required editing `compact_writer.py`, you
broke the port.

```python
# invented mapping
        profiles = {
            LlmMode.LOCAL: settings.local,
            LlmMode.CLOUD: settings.cloud,
            # LlmMode.STAGING: settings.staging,
        }
        endpoint = profiles[mode]
```

Mappings scale better than nested ternaries once you have three
keys. Two keys can stay ternary. Either way, keep the mapping in the
infrastructure helper.

## 5c.23 Exercise 3: refuse placeholder model ids at runtime

Should `create_chat_model` raise if `model == "local-model"`?
Arguments for: fail fast, teach operators to curl `/v1/models`.
Arguments against: unit tests and `--skip-llm` jobs should not need
a real id; `--skip-llm` never creates a model if the writer path
honors the flag, but container construction still builds a factory,
not a client.

Teaching answer: do not refuse at factory construction. Optionally
refuse at `create_chat_model` in local mode with a clear error.
That way `--skip-llm` still works with placeholders, and the first
actual chat attempt explains itself.

```python
# invented guard
        if self._mode is LlmMode.LOCAL and self._endpoint.model == "local-model":
            raise RuntimeError(
                "llm.local.model is still 'local-model'. "
                "GET /v1/models on your llama.cpp server and put a real id "
                "in config/local.yaml."
            )
```

Whether LightDocBot ships this guard later is a product choice. The
exercise is to place it in the adapter, not in Typer, and not in the
prompt.

## 5c.24 Exercise 4: redacted describe()

`describe` already omits keys. Add a `redacted_dict` method for
debug endpoints.

```python
# invented
    def redacted_dict(self) -> dict[str, str]:
        return {
            "mode": self._mode.value,
            "model": self._endpoint.model,
            "base_url": self._endpoint.base_url,
            "max_tokens": str(self._max_tokens),
            "disable_thinking": str(self._endpoint.disable_thinking),
            "api_key_env": self._endpoint.api_key_env or "",
            "api_key_set": "yes" if os.environ.get(self._endpoint.api_key_env or "") else "no",
        }
```

Notice `api_key_set` is a boolean-as-string, not the key. `GET
/config` could use this later. Do not add it by dumping
`endpoint.model_dump()`.

## 5c.25 llama.cpp operator loop, without pretending to be a llama.cpp manual

This book will not paste someone else's server flags. The operator
loop, in LightDocBot's terms, is:

1. Start your OpenAI-compatible server on a known host and port.
2. `curl http://127.0.0.1:8080/v1/models` and copy an id.
3. Put that id in `config/local.yaml`.
4. Set `disable_thinking` if you are on a thinking GGUF.
5. Run `lightdocbot --verbose generate ...` and read the create-model
   log line.
6. If pages do not change, inspect content versus reasoning.
7. If the pipeline is wrong even with `--skip-llm`, stop blaming the
   server.

Keep model weights out of git. Keep `local.yaml` out of git. Keep
`.env` out of git. The agent repository documents the *adapter*, not
your home directory.

## 5c.26 Why LangChain appears here and not in `main.py`

Chapter 4 taught LangChain as the chat-model library. This chapter
shows the only infrastructure file that should import
`langchain_openai.ChatOpenAI`. Compact writer imports
`langchain_core.messages` because it builds message objects. That is
a thinner dependency: messages are the language of chat, not the
SDK of a vendor.

If you cannot explain why `main.py` does not import `ChatOpenAI`,
reread Chapter 5b. If you cannot explain why the provider does
import it, you are missing this chapter's seam: adapters may depend
on vendor libraries. Application core may not.

```text
core/ports/llm.py                 no LangChain types in the signatures (Any)
infrastructure/llm/*.py           ChatOpenAI lives here
application/agents/compact_writer messages + invoke
application/agents/doc_writer     create_chat_model for deep harness
main.py                           no LLM imports
```

## 5c.27 Temperature 0 versus 0.2

A frequent question: why not `temperature: 0` for maximum
determinism? Some hosts treat 0 as a special greedy mode; others
nudge it. LightDocBot chose 0.2 as "mostly stable, slightly fluent."
Documentation prose at temperature 0 can be repetitive and still
wrong. Truth comes from parsers and from prompts that forbid
invention, not from zero temperature.

If you experiment, change YAML on one machine via `local.yaml`, not
the committed default, until you have evidence. Keep the default
conservative.

## 5c.28 Multiple processes, one GPU

Operators sometimes run llama.cpp once and several LightDocBot jobs.
That is supported because the model is a service. Operators
sometimes start two servers on 8080 and 8081. Point
`LIGHTDOCBOT_LLM_BASE_URL` at the one you mean. LightDocBot does not
load-balance. If you need a queue, put it in front of llama.cpp, not
inside the factory.

```text
# invented two-server layout
http://127.0.0.1:8080/v1   # small model, compact writer
http://127.0.0.1:8081/v1   # larger model, experiments
```

Switch with env or `local.yaml`. Do not hardcode ports in Python.

## 5c.29 The placeholder key `local-unused`

Why a string at all? Because `ChatOpenAI` wants an `api_key`
argument. Passing `None` may error inside the client. Passing
`"local-unused"` makes the requirement visible in code review: this
is not a secret. Tests forbid committing that string as YAML
`api_key` so nobody thinks the placeholder is a configured token.

```python
        return "local-unused"
```

If a local server *requires* a key, set
`LIGHTDOCBOT_LOCAL_API_KEY`. Do not change the placeholder to your
real key in source code.

## 5c.30 Frequently asked beginner questions

**Do I need OpenAI to use LightDocBot?** No. Default mode is local.
`--skip-llm` needs no model at all.

**Does local mode send my code to the internet?** Not if `base_url`
is loopback and you did not set cloud mode. Check `GET /config` and
the create-model log line.

**Why ChatOpenAI for llama.cpp?** Protocol compatibility, not brand
loyalty.

**Can I use Anthropic?** Not through this adapter unless they speak
OpenAI-compatible HTTP at some URL. A new adapter would implement
`ILlmProvider`. Do not add Anthropic imports to the compact writer.

**Why is `create_chat_model` called per enrich, not once globally?**
Compact writer creates one model per `enrich_site`, then reuses it
in the page loop. Deep writer creates one per deep agent. That is
once per write phase, not once per page. Reusing the client is
good. Caching it on the container for the process lifetime would
also work; the factory is cheap compared to HTTP.

**What if I pass `--llm-mode cloud` with skip_llm?** You still
construct a provider in the orchestrator today. The writer should
not invoke it. Construction in cloud mode may already require the
env key. If that bothers you, a future tightening could skip
provider creation when `skip_llm` is true. Until then, export a
dummy or real key, or do not select cloud when skipping.

```python
        llm_provider = self._create_provider(mode)
        writer = DocumentationWriterAgent(
            llm_provider=llm_provider,
            ...
        )
```

That eager creation is a seam worth knowing. `--skip-llm` is a
writer flag, not a factory flag.

## 5c.31 Common mistakes, with repairs

**Mistake: `base_url` includes `/chat/completions`.** Repair:
configure `/v1` only. Curl models first.

**Mistake: committed real model filenames that include user paths.**
Repair: model *id* as the server reports it, not
a machine-local absolute model file path (keep model ids and weights outside committed YAML).

**Mistake: logging `str(kwargs)` including `api_key`.** Repair: log
`describe()`.

**Mistake: catching cloud missing-key errors and falling back to
local.** Repair: fail. Mode is consent.

**Mistake: setting `max_tokens` to the context size.** Repair: leave
room for the prompt. 512 is a completion cap.

**Mistake: copying compact prompts into the provider.** Repair:
prompts stay in writers. Providers speak HTTP.

**Mistake: instantiating `OpenAiCompatibleProvider` in a pipeline
node.** Repair: nodes receive a writer that already has a provider.

## 5c.32 Recap you can say out loud

"LightDocBot talks to llama.cpp and to cloud hosts through one
OpenAI-compatible adapter. A factory picks local or cloud endpoint
settings. The adapter normalizes `/v1`, resolves keys from the
environment, optionally disables thinking via `extra_body`, and
returns a LangChain `ChatOpenAI`. Writers call `create_chat_model`
and never see vendor branches. Empty content is a first-class
hazard. Secrets stay out of git and out of `/config`. Local means
loopback HTTP, not in-process weights."

## 5c.33 Closing: from a chat client to files on disk

A working chat client is not a documentation site. The model returns
strings. MDWeb and the Markdown builder turn structured truth plus
those strings into a folder a static generator can compile. The next
chapter is about that folder, the validator that defends it, the
subprocess that compiles it, and the YAML merge order that keeps
your home directory out of git.

Chapter 5d stays in infrastructure: `markdown/`, `mdweb/`,
`config_loader.py`, and `config/default.yaml`. The LLM adapter will
appear only as the thing you can skip while still emitting a lawful
Markdown site. That skip is not a demotion of this chapter. It is
the product working when the server is down.
)
