---
title: LangChain and LangGraph Tutorial
order: 4
---

# Chapter 4 — LangChain and LangGraph in LightDocBot

LangChain and LangGraph are easy to confuse because their names share a prefix and their packages often appear together on the same import line. LightDocBot keeps their jobs separate on purpose. LangChain helps the project talk to chat models. LangGraph helps the project run a documentation procedure as an explicit graph of stages. If you blur those jobs, you will either build a chatty workflow that cannot explain its steps, or a rigid pipeline that pretends every stage needs a prompt.

This chapter teaches that separation by walking the real pipeline under `src/lightdocbot/application/pipeline/` and the compact writer that actually sends `SystemMessage` and `HumanMessage` objects. The walk is slow on purpose. If you are building an agent from scratch, you should be able to redraw the graph, name every field on the shared clipboard, and point to the one place where a language model is invited to speak.

Before the numbered sections, this chapter spends time on four beginner primers: what state is, what a node is, what a conditional edge is, and what a chat message is. Those four ideas are the whole vocabulary. Everything later is an application of that vocabulary to LightDocBot’s documentation job.

The files you should keep open while reading are small enough to fit on one screen each. `application/pipeline/state.py` is the clipboard. `application/pipeline/graph.py` is the wiring diagram. `application/pipeline/nodes.py` is the station list. `application/services/documentation_orchestrator.py` is the front desk that starts a job. `infrastructure/llm/openai_compatible.py` is the phone line to a model server. `application/agents/compact_writer.py` is the only place in the default path that builds LangChain messages.

You do not need to memorize LangGraph’s entire API. You need to understand why LightDocBot chose a typed dictionary, eight named functions, a handful of straight edges, and one router that looks more ambitious than it currently is. That last sentence is not a joke. The retry edge is a teaching artifact as much as a control-flow feature, and section 4.4 will treat it honestly.

## Primer A — What is state?

Imagine a bakery during the morning rush. A paper order slip travels from the window to the mixer, then to the oven, then to the decorating table, then to pickup. Each station writes only what it knows. The mixer does not guess the customer’s name. The oven does not invent a frosting color. The slip is how the morning remembers itself.

In LightDocBot, that slip is `PipelineState`. It is not a class with methods. It is not a global variable. LangGraph copies it, merges station updates, and hands the growing record to the next named stage. When `scan_tree` finishes, the slip gains a `scan` key. When `plan_pages` finishes, it gains a `page_plan` key. Later stations read those keys. If a key is missing because you rewired the graph in the wrong order, the next station raises `KeyError` and the job dies in a way you can actually debug.

State is therefore a contract about time. It answers “what has already been decided?” rather than “what might we compute someday?” Beginners often treat state as a junk drawer and stuff logs, counters, temporary strings, and half-parsed JSON into it. That habit produces pipelines that work once and then become unreadable. LightDocBot’s state is deliberately narrow. It holds the documentation request, the scan, the API model, the page plan, output directories, a few counters and flags, error lists, and the final result.

A useful test for any field you want to add is this sentence: “A later named stage needs this value, and the value is not recoverable from a collaborator the node already owns.” If the sentence is false, keep the value local. If it is true, put it on the clipboard and give it a real name.

Here is a toy order slip for a bakery, invented only to make the idea physical. It is not LightDocBot code.

```python
from typing import TypedDict


class BakeryState(TypedDict, total=False):
    ticket_id: str
    flavor: str
    batter_ready: bool
    baked: bool
    frosting: str
    complaints: list[str]
```

A mixer node might return only `{"batter_ready": True}`. An oven node might return only `{"baked": True}`. LangGraph merges those partial dictionaries into one growing record. The decorator station can then read `flavor` and `baked` without calling the mixer again. That merge behavior is the entire magic of graph state for a beginner. You write small updates. The runtime concatenates the story.

LightDocBot’s real order slip lives in `src/lightdocbot/application/pipeline/state.py`. The orchestrator seeds it. Nodes extend it. `finalize` reads it and produces a `DocJobResult`. After that, the slip’s job is over. The CLI and FastAPI layers never rummage through intermediate keys. They receive the result object and print or serialize it.

If you remember only one thing from this primer, remember that state is not “the AI’s memory of the conversation.” Conversation memory belongs to chat messages, which are a different idea. Pipeline state is the memory of the documentation job itself: scan, parse, plan, write, validate, render, finish.

## Primer B — What is a node?

A node is a named station with one job. In LangGraph, a node is usually a function that receives the current state and returns a partial update. The name is data. The function is behavior. The return value is a small dictionary of fields the station is allowed to change.

LightDocBot groups those functions on a class called `PipelineNodes` in `application/pipeline/nodes.py`. The class exists so each function can close over scanners, planners, writers, validators, and the MDWeb adapter without stuffing those collaborators into the clipboard. That is an important beginner distinction. Collaborators are tools the kitchen already owns. State is the ticket for this particular order.

A node should be boring to describe in one sentence. `scan_tree` discovers files. `plan_pages` decides which Markdown pages should exist. `render_html` asks MDWeb to build a site, unless the request said to skip HTML. If you cannot say the sentence without using the word “and” three times, the node is probably two nodes wearing one name.

Here is an invented mixer node for the bakery clipboard. Again, this is teaching code, not a LightDocBot module.

```python
def mix_batter(state: BakeryState) -> BakeryState:
    flavor = state["flavor"]
    # Imagine a real mixer here.
    print(f"mixing {flavor} batter")
    return {"batter_ready": True}
```

Notice what the function does not do. It does not frost the cake. It does not talk to a language model. It does not log the customer’s credit card. It reads `flavor`, does one physical thing, and writes `batter_ready`. LightDocBot’s `scan_tree` has the same shape:

```python
def scan_tree(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    scan = self._scanner.scan(request.source_root)
    return {"scan": scan}
```

The real function is four lines because the scanner collaborator already knows how to walk a tree. The node’s contribution is sequencing: “now is the time to scan, and the result belongs on the clipboard under `scan`.”

Beginners sometimes turn every helper into a node. That produces graphs that look impressive and teach nothing. A good test is whether an operator would say the name out loud while watching a job. People say “we are scanning,” “we are writing Markdown,” and “we are rendering HTML.” They do not say “we are normalizing the base URL.” URL normalization belongs inside the LLM adapter, not on the documentation graph.

Nodes can return an empty dictionary. LightDocBot’s `build_api_model` currently does exactly that. An empty update is still a node because the name marks a seam. Later sections will argue about whether that seam is wise. For now, treat it as proof that a node is a place in the procedure, not a guarantee of work.

## Primer C — What is a conditional edge?

An ordinary edge says “after A, always do B.” A conditional edge says “after A, look at the clipboard and choose.” The choosing function is often called a router. It receives state and returns the name of the next node, or a sentinel that means stop.

In a bakery, the inspector after decorating might send a cake back to the oven if it is raw, or send it to pickup if it looks done. The inspector does not bake. The inspector only routes. That separation is the whole point. Routing policy becomes a function you can read, test, and argue about without opening the oven’s implementation.

LightDocBot’s only conditional edge sits after `validate_markdown`. The router is `route_after_validate` in `nodes.py`. In the intended story, a failed validation with no prior write attempt returns to writing. In the implemented path, `write_markdown` has usually already incremented `write_attempts`, so the graph edge rarely loops. Real repair happens inside `validate_markdown`. Section 4.4 treats this mismatch as a feature of the lesson, not as a secret.

Here is an invented inspector for the bakery, again not production code.

```python
def route_after_decorating(state: BakeryState) -> str:
    complaints = state.get("complaints") or []
    if complaints:
        return "mix_batter"  # start over
    return "pickup"
```

The graph would then map those string labels to real node names:

```python
graph.add_conditional_edges(
    "decorate",
    route_after_decorating,
    {
        "mix_batter": "mix_batter",
        "pickup": "pickup",
    },
)
```

The dictionary on the right is a legend. The router returns keys. The legend translates keys into destinations. LightDocBot uses the same key and destination on purpose so readers do not have to decode aliases.

A conditional edge is not an `if` statement inside a node, even though both can branch. The difference is visibility. An `if` inside `validate_markdown` is local policy. A conditional edge is graph policy. LightDocBot currently has both, which is why beginners who only read `graph.py` will overestimate how often the write node runs twice. Read the router and the node together. Graphs do not magically document themselves if the documentation and the counters disagree.

## Primer D — What is a chat message?

A chat model does not receive a magical blob called “the prompt.” It receives a list of messages, each with a role and content. The roles are a social contract. A system message is the house rule. A human message is this turn’s request. An AI message is a previous model reply, useful when you are continuing a conversation. LightDocBot’s compact writer uses only the first two roles for each page.

Think of a library reference desk. The system message is the posted sign: “We answer from the catalog. We do not invent books.” The human message is the patron’s question plus the catalog card and the current draft of the answer. The librarian (the model) is supposed to reply with the finished card, not with a chatty preamble about how happy they are to help.

LangChain represents those envelopes as `SystemMessage` and `HumanMessage` from `langchain_core.messages`. The compact writer imports them directly:

```python
from langchain_core.messages import HumanMessage, SystemMessage
```

Then, for each planned page, it calls the chat model like this:

```python
response = model.invoke(
    [
        SystemMessage(content=_COMPACT_SYSTEM),
        HumanMessage(content=prompt),
    ]
)
```

That is the entire LangChain conversation in default LightDocBot. There is no chat history across pages. There is no tool-calling loop. There is no memory of the previous module. Isolation is the product decision. Small local models cannot carry a whole API reference in one context window, so each page gets a fresh pair of messages and a truncated fact sheet.

A beginner mistake is to stuff the house rules into the human message “because it is simpler.” It is simpler until you change the style guide and have to edit every prompt builder. Another mistake is to send only the human message and hope the model will not invent APIs. LightDocBot’s system text is blunt on purpose: keep YAML front matter, do not invent APIs, keep signatures accurate, reply with the full Markdown page only.

Chat messages are not pipeline state. The pipeline never stores `SystemMessage` objects on `PipelineState`. The writer builds messages, invokes the model, normalizes the reply, and either writes a file or skips the page. The graph only learns whether enrichment was used, via the `used_llm` flag. That thin report is enough for the result object. The messages themselves are ephemeral.

If you later add a deep, tool-using writer, you will meet longer message lists that include tool calls and tool results. Chapter 5 lives there. This chapter stays with the two-envelope pattern because it is the one you should implement first when you build from scratch.

## 4.1 Roles: chat models versus workflow runtime

A chat model adapter answers a narrow question: given messages, return a completion, using whatever host you configured. In LightDocBot that adapter is an OpenAI-compatible client created through `ILlmProvider`. Compact enrichment calls it directly. Deep mode also receives the same model object and wraps it in a tool-using harness.

A workflow runtime answers a different question: given a documentation request, which stages run, in what order, with what shared state, and with what branching after validation? That runtime is LangGraph’s `StateGraph`. The graph’s nodes call scanners, parsers, planners, writers, validators, and MDWeb. Only the writer stage needs a language model, and even that stage can skip the model entirely.

When you build from scratch, write the stage list on paper before you import either library. If a stage does not need a prompt, it should not become a “chain” just to look modern. Scanning a filesystem is not a chain. Planning `index.md` and `python/toy/index.md` is not a chain. Rendering HTML with MDWeb is not a chain. Those stages are ordinary Python that happens to be scheduled by a graph.

The confusion usually starts in tutorials that demonstrate LangChain by building a three-step “chain” that loads a document, stuffs it into a prompt, and calls a model. That pattern is reasonable for a one-shot summarizer. It is a poor skeleton for a documentation product, because most of the product is not summarization. Most of the product is inventory, structure, files, and validation. If you start with a chain, you will keep adding prompts until even your directory walker looks like a conversation.

LightDocBot’s package layout makes the split visible. LangChain types appear in the compact writer and in the OpenAI-compatible provider. LangGraph types appear in `graph.py` and, as ordinary callables, in `nodes.py`. The orchestrator imports the graph builder, not `ChatOpenAI`. The scanner does not know LangChain exists. That ignorance is a feature.

Here is a role card you can copy into a notebook.

```text
LangChain in LightDocBot
  - ChatOpenAI client construction
  - SystemMessage / HumanMessage objects
  - model.invoke([...]) in CompactPageWriter
  - optional tool wrappers in the deep writer path

LangGraph in LightDocBot
  - StateGraph(PipelineState)
  - named nodes: scan, parse, plan, write, validate, render, finalize
  - linear edges plus one conditional router
  - graph.invoke(initial_state) in DocumentationOrchestrator.run
```

Notice that “agent” does not appear on the LangGraph card. The documentation graph is not an autonomous agent deciding which tool to call. It is a procedure. The optional deep writer inside `write_markdown` may behave more like an agent, but it is nested behind a facade. Mixing those two timescales in one graph is how beginners create loops that rescan the repository because a model felt curious.

A second role test is failure language. When llama.cpp is down, that is a LangChain-shaped failure: `model.invoke` raises, the compact writer logs a skip, and the baseline Markdown remains. When a parser cannot read a file, that is a graph-shaped failure: a node either continues with partial inventory or throws, and the orchestrator turns an exception into a failed `DocJobResult`. Do not route parser errors through a chat model “to see if it can fix the syntax.” Syntax is not a conversation.

The port `ILlmProvider` in `src/lightdocbot/core/ports/llm.py` is the seam between those worlds. Application code asks for a chat model handle. Infrastructure decides whether the handle points at a local llama.cpp server or a cloud OpenAI-compatible endpoint. LangGraph never constructs the handle. The orchestrator does, then hands it to `DocumentationWriterAgent`, which the write node already holds as a collaborator.

```python
class ILlmProvider(ABC):
    @abstractmethod
    def mode(self) -> LlmMode: ...

    @abstractmethod
    def create_chat_model(self) -> Any:
        """Return a LangChain BaseChatModel instance."""

    @abstractmethod
    def describe(self) -> str: ...
```

The return type is `Any` because LightDocBot does not want `core` to import LangChain. That is a clean-architecture detail with a practical payoff. You can read `core/ports/llm.py` without installing `langchain_openai`. The graph can be explained without opening a model card. The writer is the only application citizen that must know how to call `invoke`.

If you are assembling your own local-first agent, copy this split even if you copy nothing else. Use LangChain, or any other client library, as a telephone. Use LangGraph, or even a plain list of functions, as a procedure. Do not let the telephone become the procedure.

A tiny invented counter-example helps. Suppose you want a “joke about each Python file” toy. A LangChain-only script is fine:

```python
# Invented toy. Not part of LightDocBot.
jokes = []
for path in python_files:
    msg = HumanMessage(content=f"One sentence joke about {path.name}")
    jokes.append(model.invoke([msg]).content)
```

That script has no scan model, no validation, and no HTML. The moment you add “skip files in `.venv`,” “do not joke if the file is empty,” and “write results to disk even if one call fails,” you have a procedure. Procedures want names and state. That is the moment to reach for a graph, or at least for a typed clipboard and explicit stages. LightDocBot reached that moment on day one because documentation is mostly procedure.

## 4.2 OpenAI-compatible `ChatOpenAI` and thinking-model knobs

`OpenAiCompatibleProvider` in `infrastructure/llm/openai_compatible.py` builds a `ChatOpenAI` instance. It normalizes the base URL so a local llama.cpp server ends with `/v1`, reads the model id from settings, applies temperature and `max_tokens`, and resolves an API key from an environment variable when cloud mode needs one. Local mode can use a placeholder key because many local servers do not care.

The class implements `ILlmProvider`. Construction happens in `LlmProviderFromSettings.build`, which picks `settings.local` or `settings.cloud` based on `LlmMode`. `LlmProviderFactory` in `infrastructure/llm/provider_factory.py` is a thin Factory-pattern wrapper so the composition root can depend on a factory rather than on endpoint structs.

```python
def create_chat_model(self) -> Any:
    api_key = self._resolve_api_key()
    base_url = self._endpoint.base_url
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

Four details in that method are more important than the import of `ChatOpenAI`.

The first detail is URL normalization. Operators type `http://127.0.0.1:8080` because that is the host they started. OpenAI-compatible clients expect the API root `.../v1`. LightDocBot’s helper `normalize_openai_compatible_base_url` appends `/v1` when it is missing and leaves it alone when it is present. Without that helper, beginners spend an evening staring at 404 pages and blaming LangChain.

```python
def normalize_openai_compatible_base_url(base_url: str) -> str:
    cleaned = base_url.rstrip("/")
    if cleaned.endswith("/v1"):
        return cleaned
    return f"{cleaned}/v1"
```

The second detail is secrets. `_resolve_api_key` prefers `api_key_env`, then an inline key, then the placeholder `"local-unused"`. Cloud mode raises if the environment variable is named and empty. Local mode does not. That asymmetry matches how llama.cpp is often run: the HTTP server ignores the key, but the client library still wants a string. Never commit a real key in YAML. `config/default.yaml` shows `api_key: null` and `api_key_env: LIGHTDOCBOT_LOCAL_API_KEY` for local, and `OPENAI_API_KEY` for cloud.

The third detail is `extra_body`. OpenAI-compatible servers accept extra JSON fields that LangChain’s typed constructor does not model. LightDocBot copies `endpoint.extra_body` so an operator can pass experimental flags without forking the provider. The provider then may add chat-template kwargs on top.

The fourth detail is `disable_thinking`. Some Qwen-style models spend their completion in a reasoning channel and leave `content` empty unless you disable thinking through chat-template kwargs. LightDocBot sets `chat_template_kwargs.enable_thinking` to false when configured to do so. `config/local.yaml` turns the flag on for a Qwen3.5 GGUF served by llama.cpp. `config/default.yaml` leaves it false because the portable default model id is a placeholder.

If you have never seen a thinking model misbehave, the failure mode feels supernatural. `model.invoke` returns 200. Logging says the compact writer ran. The Markdown files look unchanged, or they look like empty shells. The useful prose sat in `additional_kwargs["reasoning_content"]` while `content` was blank. LightDocBot therefore defends twice. The provider asks the server not to think in a hidden channel. The compact writer still reads `reasoning_content` as a last-resort fallback when parsing the response.

```python
# From CompactPageWriter._message_text
if not text.strip():
    extra = getattr(response, "additional_kwargs", None) or {}
    reasoning = extra.get("reasoning_content") or extra.get("reasoning")
    if isinstance(reasoning, str):
        text = reasoning
```

That dual defense exists because empty enrichments look like success until you open the Markdown and notice nothing changed. If you are assembling your own local-first agent, treat “model returned 200 but useful text is elsewhere” as a first-class integration hazard, not as an afterthought.

Temperature and `max_tokens` are also product decisions pretending to be knobs. Defaults live on `LlmSettings`: temperature `0.2`, `max_tokens` `512`. Documentation prose should be conservative. Short completions leave room in a small llama.cpp context window for the system rules, the symbol facts, and the current draft. Raising `max_tokens` without raising the server context is how you get truncated pages that fail the heading check in `_normalize_output`.

A beginner-friendly way to picture `ChatOpenAI` is a filled-out phone card, not a brain.

```text
ChatOpenAI(
    model="ggml-org/Qwen3.5-0.8B-GGUF:Q8_0",
    base_url="http://127.0.0.1:9931/v1",
    api_key="local-unused",
    temperature=0.2,
    max_tokens=512,
    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
)
```

The card does not know about `ApiModel`. It does not know about MDWeb. It knows how to post chat completions. LangGraph will never fill this card. The orchestrator asks the factory, the factory asks the provider, the writer asks `create_chat_model()`, and only then does LangChain enter the job.

Invented mini-example: suppose you point the same provider at a server that always returns `content=""` and `additional_kwargs={"reasoning_content": "# Hello\n"}`. Without `_message_text`’s fallback, compact enrichment would treat the reply as empty, skip the page, and leave the deterministic baseline in place. That is safe. With the fallback, the writer would normalize `# Hello` and perhaps write it if it still contains front matter or can recover front matter from the draft. The baseline-first design means either path still produces a site. The thinking knob is about getting useful prose, not about keeping the pipeline alive. The pipeline stays alive because writing is a procedure with a non-LLM baseline.

When the flag is configured, the provider uses `setdefault` so an explicit `enable_thinking` already present in `extra_body` is not overwritten. That is a small courtesy to advanced operators who want to experiment. Beginners should not start there. Start with `disable_thinking: true` for Qwen-style local models, keep `max_tokens` modest, and read one enriched page by hand before you trust a full run.

## 4.3 `PipelineState`: what travels between nodes

`PipelineState` in `application/pipeline/state.py` is a `TypedDict` with optional keys. The orchestrator seeds it with the `DocJobRequest`, zero write attempts, and empty error lists. Later nodes add `scan`, `api_model`, `page_plan`, `markdown_dir`, `html_dir`, `validation_errors`, `used_llm`, and finally `result`.

Because keys are optional at the type level (`total=False`), runtime order matters. `parse_symbols` must run before `plan_pages`. `write_markdown` must run before `validate_markdown`. LangGraph merges partial dict returns from each node into the shared state. LightDocBot does not define fancy reducers; a node that returns `validation_errors` replaces that field wholesale.

This state object is the teaching heart of the pipeline. It makes dependencies visible. If you find yourself stuffing unrelated bags into `extras`, stop and ask whether you are growing a second undocumented protocol. In the current tree, `extras` is reserved and unused. That emptiness is healthier than a junk drawer.

Here is the real typed dictionary, quoted from `state.py`:

```python
class PipelineState(TypedDict, total=False):
    """Mutable graph state passed between pipeline nodes."""

    request: DocJobRequest
    scan: ProjectScanResult
    api_model: ApiModel
    page_plan: PagePlan
    markdown_dir: str
    html_dir: str
    validation_errors: list[str]
    write_attempts: int
    used_llm: bool
    result: DocJobResult
    errors: list[str]
    extras: dict[str, Any]
```

Walk the fields the way a beginner should walk them: what it means, who writes it, who reads it, and what goes wrong if it is missing.

`request` is the job ticket. Type: `DocJobRequest` from `core/models/job.py`. It carries `source_root`, optional output directories, optional `project_name` and `site_title`, optional `llm_mode`, and the flags `skip_html` and `skip_llm`. The orchestrator writes it once. Almost every node reads some slice of it. No node should replace the request. If you need to freeze `llm_mode` after resolving defaults, do that before `graph.invoke`, which is exactly what `DocumentationOrchestrator.run` does with `model_copy`.

`scan` is the file inventory, not the documentation. Type: `ProjectScanResult`. It lists `SourceFile` records with path, relative path, language, and size, plus the languages seen and directories skipped. `scan_tree` writes it. `parse_symbols` reads it. After parsing, later nodes should prefer `api_model` rather than walking `scan.files` again. Re-scanning inside a writer is how agents accidentally document `.venv`.

`api_model` is the structured API surface: project name, root, modules, types, functions, parameters. Type: `ApiModel`. Despite the neighboring node named `build_api_model`, the current implementation writes this field in `parse_symbols` via `ApiModelBuilder`. Planners, writers, validators, and `finalize` all read it. If this field is missing, you cannot plan pages honestly. If it is wrong, no amount of fluent prose will save the site.

`page_plan` is the sitemap decided before any Markdown is polished. Type: `PagePlan`, a list of `PlannedPage` objects with `kind`, `title`, `relative_path`, `order`, and optional language or qualified names. `plan_pages` writes it. `write_markdown`, `validate_markdown`, and `finalize` read it. The model does not invent the sitemap. The planner does, deterministically, from the API model.

`markdown_dir` is a string path, resolved to an absolute directory where Markdown will live. `write_markdown` writes it after resolving `request.markdown_dir` or `settings.output.markdown_dir`. `validate_markdown` and `render_html` read it. Storing a string rather than a `Path` is a serialization-friendly choice for graph state. Nodes convert back with `Path(...)`.

`html_dir` is the HTML output path, or conceptually empty when HTML is skipped. `render_html` writes it. `finalize` reads it to fill `DocJobResult.html_dir`. When `skip_html` is true, the node returns `{"html_dir": None}` with a type-ignore comment, because the TypedDict says `str` and reality says “sometimes absent.” That tension is worth noticing. TypedDicts document intent; runtime still needs a skip path.

`validation_errors` is a list of human-readable strings from the Markdown validator. `write_markdown` clears it to `[]` at the start of a write pass so old complaints do not haunt a fresh tree. `validate_markdown` replaces it with the latest findings, possibly after an in-node repair. `route_after_validate` and `finalize` read it. There is no reducer that appends. Replacement is the rule.

`write_attempts` is an integer counter. The orchestrator seeds `0`. `write_markdown` increments it. `validate_markdown` reads it to decide whether `repair_site` is still in budget against `settings.agent.max_write_retries`. The router reads it with the condition `attempts < 1`. Remember that condition. It is the quirk.

`used_llm` is a boolean written by `write_markdown` from the writer facade’s return value. `True` means at least one compact page was updated, or a deep pass claims success. `False` means the job stayed on the deterministic baseline, either because `skip_llm` was set or because enrichment failed. `finalize` currently does not copy this flag onto `DocJobResult`. That omission is a natural prompt for the metrics exercise in section 4.10.

`result` is the only field the orchestrator really wants after `graph.invoke`. Type: `DocJobResult`. `finalize` writes it. If it is missing, the orchestrator synthesizes a failed result with the message `"Pipeline finished without a result"`. Delivery layers should never read `scan` out of final state. They should read `result`.

`errors` is a second error list, seeded empty by the orchestrator. Current nodes rarely write it. `finalize` copies it and then extends it with `validation_errors`. The split lets you imagine node-level errors that are not validation findings: scanner warnings, parse skips, renderer timeouts. In this version those stories mostly live in logs instead. The field is a reserved mailbox.

`extras` is an opaque `dict[str, Any]` documented as a bag for adapters and debugging. Nothing in the pipeline writes it. Keep it that way until you have a named field. Bags are how typed state rots.

The orchestrator’s seed looks like this, quoted from `documentation_orchestrator.py`:

```python
initial: PipelineState = {
    "request": request,
    "write_attempts": 0,
    "errors": [],
    "validation_errors": [],
}
```

That is the entire before-picture of a job. Four keys. Everything else is earned by nodes.

Merge semantics deserve a beginner paragraph of their own. Suppose state is `{"write_attempts": 0, "validation_errors": ["stale"]}`. Then `write_markdown` returns:

```python
{
    "markdown_dir": "/abs/docs_out/markdown",
    "write_attempts": 1,
    "used_llm": False,
    "validation_errors": [],
}
```

LangGraph keeps `request` from before, overwrites `write_attempts` and `validation_errors`, and adds `markdown_dir` and `used_llm`. It does not deep-merge lists. If a node returns a new list, the old list is gone. That is why clearing validation errors is a one-liner rather than a custom reducer.

A common beginner question is why `PipelineState` is a `TypedDict` instead of a Pydantic model. Pydantic is used for `DocJobRequest`, `ApiModel`, and settings because those objects cross process boundaries and deserve validation. Graph state is an in-memory clipboard with partial updates. `TypedDict` plus `total=False` matches LangGraph’s “return a slice” style without implying that every key is present at every moment. You still get editor hints. You still get honesty: optional keys mean you must respect order.

Invented mini-example: a teammate wants to store the raw llama.cpp response on state so finalize can print it. Do not add `last_llm_response`. That value is huge, page-specific, and none of the later nodes need it. Log a page skip. Increment a counter. If you need a metric, add `pages_enriched: int` after you decide who reads it. State is not a transcript.

Another invented mini-example: storing `scanner` on state so nodes can call it later. That confuses collaborators with state. The scanner is constructed once, held by `PipelineNodes`, and reused. The clipboard holds results, not tools. If you put tools on state, every node can secretly rescan, and the graph diagram becomes a lie.

Field-by-field, then, `PipelineState` is a timeline:

```text
t0  request, write_attempts=0, errors=[], validation_errors=[]
t1  + scan
t2  + api_model
t3  (build_api_model writes nothing)
t4  + page_plan
t5  + markdown_dir, write_attempts+=1, used_llm, validation_errors=[]
t6  validation_errors replaced with findings (after optional repair)
t7  + html_dir (or None)
t8  + result
```

If you can reciting that timeline without looking, you already understand more of LightDocBot than a reader who only knows that “it uses LangGraph.”

## 4.4 Building the graph: edges and conditional routing

`build_documentation_graph` in `application/pipeline/graph.py` registers eight nodes: `scan_tree`, `parse_symbols`, `build_api_model`, `plan_pages`, `write_markdown`, `validate_markdown`, `render_html`, and `finalize`. Most edges are linear. After validation, a conditional edge asks whether to write again or continue to HTML.

The function is short enough to quote nearly whole, which is the point of a teaching graph:

```python
def build_documentation_graph(nodes: PipelineNodes) -> Any:
    graph: StateGraph = StateGraph(PipelineState)

    graph.add_node("scan_tree", nodes.scan_tree)
    graph.add_node("parse_symbols", nodes.parse_symbols)
    graph.add_node("build_api_model", nodes.build_api_model)
    graph.add_node("plan_pages", nodes.plan_pages)
    graph.add_node("write_markdown", nodes.write_markdown)
    graph.add_node("validate_markdown", nodes.validate_markdown)
    graph.add_node("render_html", nodes.render_html)
    graph.add_node("finalize", nodes.finalize)

    graph.set_entry_point("scan_tree")
    graph.add_edge("scan_tree", "parse_symbols")
    graph.add_edge("parse_symbols", "build_api_model")
    graph.add_edge("build_api_model", "plan_pages")
    graph.add_edge("plan_pages", "write_markdown")
    graph.add_edge("write_markdown", "validate_markdown")
    graph.add_conditional_edges(
        "validate_markdown",
        route_after_validate,
        {
            "write_markdown": "write_markdown",
            "render_html": "render_html",
        },
    )
    graph.add_edge("render_html", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()
```

Read it as a subway map. Trains always start at `scan_tree`. They always stop at `finalize`, then `END`. Between those terminals, one junction can theoretically send a train back to `write_markdown`. ASCII helps:

```text
scan_tree
    -> parse_symbols
        -> build_api_model
            -> plan_pages
                -> write_markdown
                    -> validate_markdown
                           |--(router: write_markdown)--> write_markdown  (rare)
                           |--(router: render_html)-----> render_html
                                                              -> finalize
                                                                  -> END
```

`graph.compile()` freezes the map into a runnable object. `DocumentationOrchestrator.run` builds a fresh map per job by constructing `PipelineNodes` with this job’s writer and then compiling. There is no checkpointing. There is no thread id. A job is one `invoke` from seed state to final state.

Straight edges are promises. After a scan, you parse. After a plan, you write. You never render HTML before Markdown exists, because there is no edge that would allow it. That is stronger than a comment in a script saying “remember to write first.” If a future contributor adds `graph.add_edge("plan_pages", "render_html")`, the map itself becomes wrong in a way code review can catch.

The conditional edge is the interesting promise, and it is also the incomplete one. The router is `route_after_validate`:

```python
def route_after_validate(state: PipelineState) -> str:
    """Conditional edge: retry write or continue to HTML render."""
    errors = state.get("validation_errors") or []
    attempts = int(state.get("write_attempts") or 0)
    # Nodes already attempted one repair inside validate; only loop for fresh rewrite.
    if errors and attempts < 1:
        return "write_markdown"
    return "render_html"
```

Translate the `if` into English. “If there are validation errors and we have not yet done a write attempt, go write.” After a normal job, `write_markdown` has already run and set `write_attempts` to at least `1`. The condition `attempts < 1` is therefore false. The router returns `"render_html"` even when errors remain.

Why write a retry edge that barely retries? Because the authors wanted the map to show that validation can send work backward, while the current repair implementation lives inside the validation node. The comment admits the split: nodes already attempted one repair inside validate; only loop for a fresh rewrite.

Where is that in-node repair? In `validate_markdown`:

```python
errors = self._validator.validate(markdown_dir, plan)
if errors:
    logger.warning("Markdown validation issues: %s", errors)
    max_retries = self._settings.agent.max_write_retries
    attempts = int(state.get("write_attempts") or 0)
    if attempts <= max_retries:
        self._writer.repair_site(...)
        errors = self._validator.validate(markdown_dir, plan)
return {"validation_errors": errors}
```

`max_write_retries` defaults to `2` in `AgentSettings` and in `config/default.yaml`. After the first write, `attempts` is `1`, which is less than or equal to `2`, so repair runs once inside this node, then validation runs again. Remaining errors stay on the clipboard. The graph still proceeds to HTML. `finalize` will mark the job `FAILED` if those errors are non-empty, even if HTML files exist.

This is the attempts quirk, and you should be able to explain it at a whiteboard:

1. Seed `write_attempts = 0`.
2. `write_markdown` sets `write_attempts = 1` before anyone validates.
3. The router’s loop condition is `attempts < 1`, which no longer holds.
4. Therefore the graph does not loop.
5. Repair, if any, is a function call inside `validate_markdown`, not a second visit to the `write_markdown` node.

A naive reader of `graph.py` alone will believe failed validation rewrites the site through the write node. A reader of `nodes.py` alone will believe retries are entirely local. Both files together tell the truth: the edge is a reserved door, the counter usually keeps it closed, and repair is a side quest inside validation.

Is that bad design? It is incomplete design, which is more useful in a teaching codebase than a hidden nested `if`. You can see both policies and choose one for your own agent. Option A: make the conditional edge the true retry mechanism. Then `write_markdown` should not increment attempts until after a failed validation, or the router should compare against `max_write_retries` and allow `attempts < N`. Option B: remove the conditional edge, always go to `render_html`, and keep repair local. Option C: keep both, but document the counter math so nobody ships a blog post that claims LightDocBot “loops until valid.”

Invented mini-example of option A, not present in the repository:

```python
def route_after_validate_strict(state: PipelineState) -> str:
    errors = state.get("validation_errors") or []
    attempts = int(state.get("write_attempts") or 0)
    max_retries = 2  # or pass via state
    if errors and attempts < max_retries:
        return "write_markdown"
    return "render_html"
```

If you adopted that router, you would also stop calling `repair_site` inside `validate_markdown`, or you would double-repair. Split-brain retry is the hazard named in later architecture chapters. Pick one brain.

Another beginner trap is mapping aliases. LightDocBot’s path map uses identical strings:

```python
{
    "write_markdown": "write_markdown",
    "render_html": "render_html",
}
```

You could return `"retry"` from the router and map `"retry": "write_markdown"`. Do not, until you have two destinations that share a node. Aliases make the router’s test output harder to compare with `graph.py`.

`END` is LangGraph’s way of saying the procedure is finished. `finalize` still runs before `END`. Beginners sometimes think `END` is where results are built. Results are built in a node, then the graph stops. If you forget `finalize` and edge `render_html` straight to `END`, `graph.invoke` returns state without `result`, and the orchestrator’s safety net synthesizes a failure. That safety net exists because missing `result` is a programmer error, not a documentation error.

Compile per job, not per process, in this version. The graph closes over `PipelineNodes`, which closes over a writer, which closes over an LLM provider for this request’s mode. Sharing a compiled graph across requests would require those collaborators to be stateless or rebound. LightDocBot avoids that puzzle. Construction is cheap compared with scanning a repository.

When you draw this graph for your own agent, resist extra nodes that only log. Put logging inside nodes. Resist extra edges that skip parse when the scan is empty unless you have a real product rule. Empty scans can still produce an empty `ApiModel` and a tiny index page. Skipping ahead looks clever and then surprises operators who expected a valid empty site.

## 4.5 Node-by-node deep dive with state before and after

This section is the long walk. For each node you will see the job in one sentence, the collaborators it uses, the keys it reads, the keys it writes, a before snapshot, an after snapshot, and a note about failure. The snapshots are invented around a tiny fictional project `samples/python_toy` with one module `toy` and one type `Greeter`. They are not captured logs. They are teaching pictures aligned with real field names.

Assume the orchestrator already seeded:

```python
{
    "request": DocJobRequest(
        source_root=Path("samples/python_toy"),
        skip_html=False,
        skip_llm=False,
        project_name="python_toy",
        site_title="Toy API",
    ),
    "write_attempts": 0,
    "errors": [],
    "validation_errors": [],
}
```

### 4.5.1 `scan_tree`

One sentence: discover source files under `request.source_root`.

Collaborator: `IProjectScanner`, held as `self._scanner`. The node does not walk the filesystem itself.

Reads: `state["request"]`, specifically `source_root`.

Writes: `{"scan": scan}`.

Real code:

```python
def scan_tree(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    scan = self._scanner.scan(request.source_root)
    return {"scan": scan}
```

Before: the four seed keys. After: those keys plus `scan`, a `ProjectScanResult` whose `files` might include `greeter.py`, whose `languages` might include Python, and whose `skipped_dirs` might mention `.git` or `__pycache__`.

No documentation exists yet. If you printed Markdown here, you would be writing fiction. The scan is an inventory of candidates. Empty trees are legal. A scan that finds zero files still continues, and later pages may be only an index that has nothing to list.

Failure: if `source_root` does not exist, the scanner or the filesystem underneath it raises. That exception is not caught in the node. It bubbles to `graph.invoke`, then to the orchestrator’s `except`, then becomes a failed `DocJobResult`. That is the right severity. You cannot document a missing folder.

Invented check for learners: after this node, `state["scan"].file_count` should equal the number of interesting files, not the number of pages you hope to write. Pages come later.

### 4.5.2 `parse_symbols`

One sentence: turn scanned files into one structured `ApiModel`.

Collaborators: `ApiModelBuilder`, which uses `IParserRegistry` to pick a language parser per file.

Reads: `request` (for `project_name`) and `scan`.

Writes: `{"api_model": api_model}`.

Real code:

```python
def parse_symbols(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    scan = state["scan"]
    api_model = self._api_model_builder.build(
        scan,
        project_name=request.project_name or scan.root.name,
    )
    return {"api_model": api_model}
```

Despite the neighboring node name `build_api_model`, this is where the structured API model actually appears. `ApiModelBuilder.build` reads each file, skips files with no parser, catches read errors per file, parses modules, and merges modules that share language plus qualified name.

Before: seed plus `scan`. After: plus `api_model` with `project_name="python_toy"`, a module `toy`, and a type `Greeter` with a method `hello`.

If `request.project_name` is missing, the folder name wins. That is why CLI users can omit a name and still get a sensible title later.

Failure: a single unreadable file is a warning inside the builder, not a dead job. A missing `scan` key is a programmer error and raises `KeyError`. Beginners who reorder edges in `graph.py` learn this quickly.

The node does not call an LLM to “extract APIs from comments.” Extraction is parser work. If you insert a prompt here in your own agent, you are changing the product’s truth source. LightDocBot refuses that temptation on purpose.

### 4.5.3 `build_api_model`

One sentence: reserved normalization seam; currently a no-op.

Collaborators: none.

Reads: none, although it receives state like every node.

Writes: `{}`.

Real code:

```python
def build_api_model(self, state: PipelineState) -> PipelineState:
    # Normalization already happens in ApiModelBuilder; node kept for graph clarity.
    return {}
```

Before and after snapshots are identical except for whatever LangGraph stores as internal bookkeeping. The `api_model` key is already present from `parse_symbols`.

Leaving a named no-op in a teaching codebase is controversial. LightDocBot accepts the controversy because readers can see where cross-file cleanup would go without forcing every merge rule into the parse node forever. Future work might deduplicate overloads, drop private leftovers, or attach package-level README text. Today, merge already happened in `ApiModelBuilder._merge_modules`.

If you remove this node, you must also remove it from `graph.py` and stitch `parse_symbols` directly to `plan_pages`. That is a valid simplification. If you keep it, do not secretly put parsing inside it later while leaving the old parse node name. Names are promises.

Invented future body, not in the tree:

```python
def build_api_model(self, state: PipelineState) -> PipelineState:
    model = state["api_model"]
    cleaned = drop_dunder_modules(model)
    return {"api_model": cleaned}
```

That sketch is how the seam would earn its keep. Until then, treat the empty return as a pause in the subway map labeled “normalization.”

### 4.5.4 `plan_pages`

One sentence: decide which Markdown pages must exist, before anyone writes prose.

Collaborator: `PagePlanner`.

Reads: `request` (for `site_title`) and `api_model`. Also `settings.mdweb.site_title` as fallback.

Writes: `{"page_plan": plan}`.

Real code:

```python
def plan_pages(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    api_model = state["api_model"]
    title = request.site_title or self._settings.mdweb.site_title
    plan = self._page_planner.plan(api_model, site_title=title)
    return {"page_plan": plan}
```

`PagePlanner.plan` always starts with `index.md`, then a language index per language, then module pages, then type pages. Paths look like `python/toy/index.md` and `python/toy/types/Greeter.md`. Planning is deterministic. The model does not invent the sitemap.

Before: seed, scan, api_model. After: plus `page_plan` whose `pages` length is `1 + languages + modules + types` in the simple case.

Failure: missing `api_model` is a `KeyError`. An empty model still yields at least an index page. That is a product choice: a site with a title and no modules is clearer than a job that refuses to write anything.

Do not enrich during planning. If a planner calls a chat model to “choose a catchy title,” titles become unstable across runs and tests become flaky. LightDocBot uses `request.site_title` or settings.

### 4.5.5 `write_markdown`

One sentence: emit a deterministic Markdown site, optionally enrich it, and record that a write pass happened.

Collaborators: `DocumentationWriterAgent` and settings for the default Markdown directory.

Reads: `request`, `api_model`, `page_plan`, and `write_attempts` (defaulting to 0).

Writes: `markdown_dir`, incremented `write_attempts`, `used_llm`, and cleared `validation_errors`.

Real code:

```python
def write_markdown(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    api_model = state["api_model"]
    plan = state["page_plan"]
    markdown_dir = Path(
        request.markdown_dir or self._settings.output.markdown_dir
    ).resolve()
    attempts = int(state.get("write_attempts") or 0) + 1
    use_llm = not request.skip_llm
    used = self._writer.write_site(
        api_model=api_model,
        page_plan=plan,
        markdown_dir=markdown_dir,
        use_llm=use_llm,
    )
    return {
        "markdown_dir": str(markdown_dir),
        "write_attempts": attempts,
        "used_llm": used,
        "validation_errors": [],
    }
```

The writer always emits a deterministic baseline first. Enrichment is optional and mode-dependent. Compact mode walks pages with LangChain messages. Deep mode may use a tool loop. Either way, this node does not build `SystemMessage` objects itself. It calls a facade.

Before: plans exist, `write_attempts` is `0`, `validation_errors` might still be the seed empty list. After: `write_attempts` is `1`, `markdown_dir` is an absolute string, `used_llm` is true or false, `validation_errors` is `[]`.

The increment is why the conditional edge rarely fires. Even a skipped LLM pass increments attempts, because a write pass still happened: files were emitted.

`use_llm = not request.skip_llm` is the operator’s kill switch. `--skip-llm` on the CLI becomes a request flag, becomes this boolean, becomes a baseline-only site. The graph does not change shape. That is graceful degradation done with data rather than with a second graph.

Failure inside the writer is mostly soft. Compact page failures are logged and skipped. A hard exception from `write_site` would still blow the graph. The facade tries not to throw after a baseline exists. Read `doc_writer.py` alongside this node. The node is thin because the facade is thick.

Invented snapshot after writing the toy:

```python
{
    # ... request, scan, api_model, page_plan ...
    "markdown_dir": "/abs/docs_out/markdown",
    "write_attempts": 1,
    "used_llm": True,
    "validation_errors": [],
}
```

On disk, not on state, you would now have `index.md` and friends. State stores the directory, not the file contents. Putting whole Markdown files on the clipboard would duplicate the filesystem and explode memory. Nodes that need file text read the disk, as the compact writer does.

### 4.5.6 `validate_markdown`

One sentence: check that the planned Markdown site is coherent, and maybe repair once in place.

Collaborators: `IMarkdownValidator` and `DocumentationWriterAgent.repair_site`.

Reads: `page_plan`, `markdown_dir`, `api_model`, `write_attempts`, and settings `agent.max_write_retries`.

Writes: `{"validation_errors": errors}`.

Real code, compressed by commentary in this chapter but faithful to `nodes.py`:

```python
def validate_markdown(self, state: PipelineState) -> PipelineState:
    plan = state["page_plan"]
    markdown_dir = Path(state["markdown_dir"])
    errors = self._validator.validate(markdown_dir, plan)
    if errors:
        logger.warning("Markdown validation issues: %s", errors)
        max_retries = self._settings.agent.max_write_retries
        attempts = int(state.get("write_attempts") or 0)
        if attempts <= max_retries:
            self._writer.repair_site(
                api_model=state["api_model"],
                page_plan=plan,
                markdown_dir=markdown_dir,
                errors=errors,
            )
            errors = self._validator.validate(markdown_dir, plan)
    return {"validation_errors": errors}
```

Before: Markdown exists, `validation_errors` was cleared by the write node. After: `validation_errors` is either empty or a list of leftover complaints.

If the first validation is clean, repair does not run. If it is dirty and `attempts <= max_retries`, compact repair typically re-emits the deterministic baseline and re-runs compact enrichment. Deep repair asks a tool-using agent to fix the listed errors, with a deterministic fallback if that fails.

Notice that repair does not increment `write_attempts`. The counter counts visits to the `write_markdown` node, not repair calls. Mixing those meanings is part of the quirk. If you want the counter to mean “how many times we touched Markdown,” increment it here too. If you want it to mean “how many times the graph entered write_markdown,” leave it.

Failure: validation findings are not exceptions. They are lists. The job continues to HTML. Whether that is kind or misleading is a product decision. LightDocBot prefers artifacts on disk plus an honest `FAILED` status over deleting the site because a heading was missing.

Invented after snapshot with a leftover error:

```python
{"validation_errors": ["missing front matter in python/toy/index.md"]}
```

The router will still choose `render_html` because `write_attempts` is `1`.

### 4.5.7 `render_html`

One sentence: build static HTML from Markdown, unless asked not to.

Collaborator: `ISiteGenerator`, the MDWeb adapter.

Reads: `request` (`skip_html`, `html_dir`, `site_title`), `markdown_dir`, and `page_plan.site_title` as fallback.

Writes: `html_dir` as a string, or `None` when skipped.

Real code:

```python
def render_html(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    if request.skip_html:
        return {"html_dir": None}  # type: ignore[typeddict-item]

    markdown_dir = Path(state["markdown_dir"])
    html_dir = Path(request.html_dir or self._settings.output.html_dir).resolve()
    title = request.site_title or state["page_plan"].site_title
    self._site_generator.generate(markdown_dir, html_dir, title=title)
    return {"html_dir": str(html_dir)}
```

Before: Markdown validated-or-not, errors possibly non-empty. After: `html_dir` points at the generated site, or is `None`.

Skipping HTML does not skip `finalize`. The graph still needs a result object. `--skip-html` is for operators who want Markdown only, or whose MDWeb binary is not on the path today.

Failure: a generator exception fails the whole `invoke`. There is no in-node fallback that pretends HTML exists. That is stricter than compact enrichment, because HTML is a publish step, not a polish step. If you want soft HTML failure, catch here, log, set `html_dir` to `None`, and append to `errors`. LightDocBot does not currently do that.

Importantly, the pipeline may still render HTML even if validation failed. Whether that is desirable is a product decision your own agent must make explicitly. LightDocBot’s current answer is yes: show the operator the site and list the errors.

### 4.5.8 `finalize`

One sentence: fold the clipboard into a `DocJobResult` the rest of the program can return.

Collaborators: none except enums and the result model.

Reads: `request`, optional `api_model` and `page_plan`, `errors`, `validation_errors`, `markdown_dir`, `html_dir`.

Writes: `{"result": result}`.

Real construction:

```python
status = JobStatus.SUCCEEDED if not errors else JobStatus.FAILED
result = DocJobResult(
    status=status,
    source_root=request.source_root,
    markdown_dir=Path(state["markdown_dir"]) if state.get("markdown_dir") else None,
    html_dir=Path(state["html_dir"]) if state.get("html_dir") else None,
    project_name=api_model.project_name if api_model else request.project_name,
    languages=[lang.value for lang in (api_model.languages if api_model else [])],
    module_count=len(api_model.modules) if api_model else 0,
    type_count=len(api_model.iter_types()) if api_model else 0,
    page_count=len(plan.pages) if plan else 0,
    message="Documentation generated" if status is JobStatus.SUCCEEDED else "Completed with errors",
    errors=errors,
    llm_mode=request.llm_mode,
)
return {"result": result}
```

Before: all prior keys. After: plus `result`.

`finalize` copies `errors` and then extends with `validation_errors`. Status becomes succeeded only when the accumulated list is empty. Counts come from the model and plan, not from counting files on disk. If a writer failed to emit a planned page, `page_count` can still report the plan size. Validation is supposed to catch that mismatch.

This node does not call MDWeb again. It does not call the LLM. It is bookkeeping. Beginners sometimes skip writing a finalize node and return raw state from `invoke`. Then every caller reimplements counting. Put counting in one place.

Invented successful result, fields abbreviated:

```python
DocJobResult(
    status=JobStatus.SUCCEEDED,
    project_name="python_toy",
    languages=["python"],
    module_count=1,
    type_count=1,
    page_count=4,
    message="Documentation generated",
    errors=[],
)
```

Invented failed-but-rendered result:

```python
DocJobResult(
    status=JobStatus.FAILED,
    message="Completed with errors",
    errors=["missing front matter in python/toy/index.md"],
    html_dir=Path("/abs/docs_out/html"),
)
```

That second picture is LightDocBot being honest. Files exist. Status is failed. Operators can open the HTML and the error list together.

After `finalize`, the edge to `END` stops the graph. The orchestrator pulls `final_state["result"]` and returns it to Typer or FastAPI.

### 4.5.9 The walk as a single table in prose

If you dislike snapshots, keep this narrative instead. The request arrives. Scanning adds files. Parsing adds symbols. A named pause pretends to normalize. Planning adds pages. Writing adds a directory, a counter, and an LLM flag, and it clears old validation noise. Validating may repair quietly, then records leftover complaints. Rendering may add HTML. Finalizing builds the public result. The router almost always chooses the rendering path after the first write.

That narrative is the product. LangGraph is only how the narrative is scheduled.

## 4.6 Why LangGraph is teacher-friendly orchestration

You could implement the same stages as successive function calls in the orchestrator. Many production systems do. LangGraph earns its place in LightDocBot because the stage names become data. Readers can open `graph.py` and see the procedure. Conditional policy has a function name. Future work such as metrics nodes, checkpoints, or streaming can attach to the same skeleton without inventing a private callback maze.

For a book about building agents from scratch, that visibility matters more than raw throughput. You are trying to learn how to think in stages. A graph is a diagram that happens to run.

A linear script hides order in the sequence of lines. That is fine until branching appears. The moment you add “sometimes skip HTML,” “sometimes repair,” and “sometimes skip LLM,” a script grows flags and nested conditionals. Those conditionals are still logic, but they are not addressable. You cannot point at `route_after_validate` in a code review of a 200-line `run()` function if that function inlines the router as a comment and an `if`.

Named nodes also create a shared vocabulary between operators and developers. Logs can say `scan_tree` finished. Tests can compile a graph with fake nodes. A newcomer can grep `add_node`. None of that requires LangGraph specifically. It requires names. LangGraph is a library that refuses to let you forget to name things.

Teaching value shows up when the design is imperfect. The attempts quirk would be a buried off-by-one in a script. In a graph it is a router you can quote in a chapter. Students argue about it. Arguments produce better agents than hidden working code that nobody can explain.

Graphs also match how you should start on paper. Write boxes. Draw arrows. Only then fill functions. Beginners who start by calling `ChatOpenAI` in a `for` loop are starting in the middle of the story. Beginners who start with boxes labeled scan, parse, plan, write, validate, render are starting at the product.

There are costs. You must learn `StateGraph`, `add_edge`, `add_conditional_edges`, `compile`, and `invoke`. You must understand merge semantics. You must not over-graph. LightDocBot’s bet is that eight boxes is the right size for a documentation job, and that zero boxes is too small once recovery exists.

Checkpointing and streaming are mentioned here as future attachments, not as features you should implement on day one. This version has neither. That keeps the teaching surface small. When you outgrow it, add observability at the graph boundary first, which section 4.8 discusses.

Invented comparison, bakery again: a script is a recipe paragraph. A graph is a recipe card with numbered steps and a “if underbaked, return to step 3” box. Home cooks can use paragraphs. Teaching kitchens want cards. LightDocBot is a teaching kitchen that also ships cake.

If a teammate says “LangGraph is overkill,” ask them to draw the retry policy, the skip-HTML path, and the skip-LLM path on a whiteboard without using boxes. If they can, maybe a script is enough for their agent. If they start drawing boxes anyway, they have already reinvented a graph and should use a library that tests edge maps.

## 4.7 Compact writer messages: where LangChain actually speaks

Open `application/agents/compact_writer.py`. For each planned page, the compact writer builds a system message that constrains style and forbids invented APIs, then a human message that includes page metadata, truncated symbol facts, and the current Markdown draft. It invokes the chat model with those two messages and normalizes the reply: strip fences, restore front matter if needed, demand a Markdown heading, and write only when content meaningfully changes.

This is classic LangChain message usage, and it is intentionally not a subgraph. One page, one call, isolated context. That design is how LightDocBot stays useful on small local models. Chapter 5 will show the opposite bet: a tool-using harness that can explore the `ApiModel` across multiple turns when the context window is large enough.

The system string is a constant:

```python
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

Four rules, four failure modes they try to prevent. Without “short,” a 0.8B model rambles past `max_tokens`. Without “keep front matter,” MDWeb loses titles and order. Without “do not invent APIs,” you publish ghosts. Without “full Markdown page only,” you store `Sure! Here is the page:` in the artifact.

The human message is built in `_build_prompt`:

```python
def _build_prompt(self, page: PlannedPage, draft: str, context: str) -> str:
    draft_cap = min(len(draft), self._agent_settings.max_context_chars)
    return (
        f"Improve this API reference page ({page.kind.value}: {page.title}).\n"
        "Add a short summary where helpful. Keep links and front matter.\n\n"
        f"## Symbol facts\n{context or '(none)'}\n\n"
        f"## Current Markdown\n{draft[:draft_cap]}\n"
    )
```

The prompt is not clever. It names the page kind and title, asks for a short summary, and pastes two sections: facts and current Markdown. Facts come from `_page_context`, which is kind-aware.

For a type page, context is `api_type.model_dump_json` truncated to `max_context_chars` (default 3500). For a module page, the writer copies the module, keeps at most eight methods and eight properties per type, then dumps JSON. That slimming is a local-model survival trick. Sibling method bodies steal tokens from the page you are actually improving. For a language page, context is a list of qualified module names. For an index page, it is language-plus-name bullets. Otherwise context is empty.

Truncation is explicit and ugly on purpose:

```python
return text[: limit - 20] + "\n...[truncated]..."
```

Ugly markers tell the model the facts were cut. Silent truncation makes the model fill the cut with invention.

After `invoke`, `_message_text` unwraps `content` whether it is a string or a list of text parts, then falls back to reasoning fields. `_normalize_output` then applies publishing hygiene:

1. Empty content becomes `None` (skip write).
2. Fenced ```markdown blocks are stripped.
3. Missing YAML front matter is restored from the draft, or synthesized from `page.title` and `page.order`.
4. If there is still no `"# "` heading, return `None`.
5. Ensure a trailing newline.

Only then, if the normalized text differs from the draft, `IMarkdownEmitter.write_page` updates the file and the counter `updated` increments.

The loop’s failure policy is the other half of the lesson:

```python
except Exception as exc:
    logger.warning(
        "Compact writer skipped %s (%s)",
        page.relative_path,
        exc,
    )
```

One dead llama.cpp call does not abort the site. The baseline page remains. Soft failure is how local-first agents stay useful on flaky laptops.

Invented mini-example of a type-page human message, shortened:

```text
Improve this API reference page (type: Greeter).
Add a short summary where helpful. Keep links and front matter.

## Symbol facts
{
  "name": "Greeter",
  "qualified_name": "toy.Greeter",
  "methods": [{"name": "hello", "signature": "hello(name: str) -> str"}]
}

## Current Markdown
---
title: Greeter
order: 3
---

# Greeter

## Methods

- `hello(name: str) -> str`
```

The model should return a full page that still starts with the same front matter and still lists `hello` with the same signature. A witty paragraph under the heading is allowed. A new method `goodbye` is not.

Why not a LangGraph subgraph per page? Because a subgraph would invite state, routers, and retries around something that should be one call. Page isolation is easier to reason about: this file, these facts, this draft. If the call fails, skip. If you need retries per page, a `for` loop with `try` is honest. Promote to a graph when the page writer grows tools, memory, or multi-step research. That promotion is the deep writer, not a second documentation pipeline.

`DocumentationWriterAgent.write_site` is the facade that chooses compact versus deep after emitting the baseline:

```python
self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
if not use_llm:
    return False
if mode is WriterMode.COMPACT:
    return self._write_compact(...)
return self._write_deep(...)
```

The graph node only sees the facade. LangChain message construction stays in `compact_writer.py`. Keep it there when you add languages or tweak prompts. Do not leak `SystemMessage` into `nodes.py`. Nodes should remain readable by people who have not learned LangChain yet.

Beginners should practice rewriting `_COMPACT_SYSTEM` on paper before changing code. Every adjective you add is a constraint the small model may ignore. Short system text plus deterministic facts beats a two-page style guide that overflows the window.

## 4.8 Observability and failure around `graph.invoke`

`DocumentationOrchestrator.run` compiles a fresh graph per job, invokes it, and catches exceptions. A hard failure becomes a failed `DocJobResult` with the exception message. A soft failure inside compact enrichment skips a page and continues. Validation findings become result errors without necessarily aborting HTML. Logging surrounds model creation, validation issues, and page skips.

The hard-failure path is explicit:

```python
try:
    final_state: PipelineState = graph.invoke(initial)
except Exception as exc:
    logger.exception("Documentation job failed")
    return DocJobResult(
        status=JobStatus.FAILED,
        source_root=request.source_root,
        markdown_dir=request.markdown_dir,
        html_dir=request.html_dir,
        project_name=request.project_name,
        message=str(exc),
        errors=[str(exc)],
        llm_mode=mode,
    )
```

Anything that escapes a node becomes this object. Missing folders, MDWeb crashes, unexpected `KeyError`s from a rewired graph, programming bugs in planners: all collapse to `FAILED` plus a message. The orchestrator does not retry `invoke`. Retry is either in-node repair or a human rerunning the CLI.

If `invoke` returns but `result` is absent, a second safety net fires:

```python
result = final_state.get("result")
if result is None:
    return DocJobResult(
        status=JobStatus.FAILED,
        source_root=request.source_root,
        message="Pipeline finished without a result",
        errors=["Pipeline finished without a result"],
        llm_mode=mode,
    )
```

That is not an operator error. It is a graph that forgot `finalize`, or a finalize that returned `{}`. Treat it as an assertion.

Soft failures live lower. Compact writer page skips are warnings. Deep writer construction failures fall back to compact. Compact wholesale failure keeps the baseline and returns `used_llm=False`. Validation issues are warnings plus lists. The graph keeps walking.

There is no checkpointing and no event stream in this version. That keeps the teaching surface small. When you outgrow it, add observability at the graph boundary first: timings per node, counts of updated pages, whether repair ran. Avoid sprinkling print statements inside parsers as your only strategy.

A practical beginner pattern is a wrapper that logs enter and exit around `invoke`, not around every helper:

```python
# Invented sketch for your own agent. Not in LightDocBot.
logger.info("job start source=%s skip_llm=%s", request.source_root, request.skip_llm)
final_state = graph.invoke(initial)
logger.info("job end status=%s pages=%s", result.status, result.page_count)
```

If you need per-node timings, LangGraph can accept callbacks or you can log at the start of each method on `PipelineNodes`. Prefer structured fields you already have: `scan.file_count`, `len(api_model.modules)`, `len(plan.pages)`, `write_attempts`, `used_llm`, `len(validation_errors)`. Those are metrics hiding in state, waiting for section 4.10.

Model creation logs already exist in `OpenAiCompatibleProvider.create_chat_model`:

```python
logger.info(
    "Creating chat model mode=%s model=%s base_url=%s max_tokens=%s",
    self._mode.value,
    self._endpoint.model,
    base_url,
    self._max_tokens,
)
```

That line is how you confirm the job talked to the server you think it did. When enrichment is empty, check this log before rewriting prompts. A wrong `base_url` or a thinking model with `disable_thinking: false` looks like a prompt bug and is not.

Distinguish three failure families when you debug:

1. Transport: connection refused, 404 on `/v1/chat/completions`, missing API key in cloud mode. These explode `invoke` of the model, usually inside a page loop that catches them.
2. Content: 200 with empty `content`, missing headings, invented APIs. These are normalization and validation problems.
3. Procedure: missing state keys, MDWeb not installed, source root gone. These explode `graph.invoke`.

Beginners mix the families and “fix” a downed llama.cpp server by editing `_COMPACT_SYSTEM`. Draw the family first. Then pick the file: provider, writer, or node.

Invented mini-example: MDWeb binary missing. `render_html` raises. Orchestrator returns `FAILED` with the exception string. Markdown may already exist on disk from `write_markdown`. The result’s `markdown_dir` in the exception path uses `request.markdown_dir`, which might still be `None` if the operator relied on settings defaults. That is a small honesty gap: the hard-failure result is built from the request, not from partial graph state that `invoke` threw away. If you need partial artifacts in crash results, catch inside nodes and record paths on state before re-raising, or use LangGraph checkpoints. This version chooses simplicity.

Another invented mini-example: compact writer raises on page three of ten. Page three stays baseline. Pages four through ten still try. `write_site` returns `True` if any page updated. `used_llm` can be true even though some pages were skipped. Read logs for skips. Do not treat `used_llm` as “every page was enriched.”

Observability is part of architecture because agent systems fail in the dark otherwise. LightDocBot’s current light is logs plus a result object. That is enough to teach. It is not a telemetry platform. Grow it at the boundary.

## 4.9 Naive script versus graph

A naive script would look like: scan, parse, plan, write, validate, maybe write again, render, return. The graph performs the same verbs. The difference is that the verbs are named nodes with partial state updates and a router you can test. When a new teammate asks “where does HTML happen?”, you point at `render_html` instead of scrolling through a two-hundred-line function.

Use the script as a prototype if you must. Promote it to a graph when branching and recovery appear. LightDocBot starts at the graph because recovery appeared on day one: skip LLM, repair Markdown, skip HTML, tolerate partial enrichment.

Here is an invented naive script that a beginner might write on afternoon one. It is not in the repository. It is the temptation.

```python
def document_naive(source: Path, out_md: Path, out_html: Path, skip_llm: bool) -> None:
    files = list(source.rglob("*.py"))
    modules = [parse_python(p) for p in files]
    pages = plan(modules)
    write_baseline(pages, out_md)
    if not skip_llm:
        for page in pages:
            try:
                improve(page, out_md)
            except Exception:
                pass
    problems = validate(out_md, pages)
    if problems:
        write_baseline(pages, out_md)  # "repair"
        problems = validate(out_md, pages)
    render(out_md, out_html)
    print("done", problems)
```

This script works for a demo. Then the product grows. You add C#. You add `skip_html`. You add cloud versus local. You add a FastAPI path that must not `print`. You add a counter because repair looping once is not the same as looping forever. You add a result object because CI needs a status code. Each growth point is an `if` inside `document_naive`. After a month the function knows everything and cannot be tested without the filesystem, a model, and MDWeb.

Now look at the same verbs as LightDocBot arranges them:

```text
document_naive line          LightDocBot name
files = rglob                scan_tree + IProjectScanner
parse_python                 parse_symbols + ApiModelBuilder
plan(modules)                plan_pages + PagePlanner
write_baseline               write_markdown -> writer.emit_deterministic
improve(page)                CompactPageWriter.enrich_site
validate                     validate_markdown
write_baseline again         repair_site inside validate_markdown
render                       render_html
print("done")                finalize + DocJobResult
```

The verbs did not become smarter. They became addressable. Tests can fake `IProjectScanner`. The CLI can set `skip_html` on `DocJobRequest` without adding a parameter to eight helpers. The router can be unit-tested with a tiny dict:

```python
assert route_after_validate({"validation_errors": ["x"], "write_attempts": 0}) == "write_markdown"
assert route_after_validate({"validation_errors": ["x"], "write_attempts": 1}) == "render_html"
assert route_after_validate({"validation_errors": [], "write_attempts": 0}) == "render_html"
```

Those three assertions encode the quirk. In a naive script, the equivalent logic is an `if problems` nested under a function that also writes files. You cannot test it without side effects.

Another difference is partial updates. The naive script uses local variables: `files`, `modules`, `pages`, `problems`. Those names are fine until you want to pass the job through a library that expects a single mapping. Graph state is that mapping. It is uglier than locals and more portable. You can log it. You can, in later versions, checkpoint it. You can hand it to a metrics node.

A third difference is entry points. The naive script is both orchestrator and implementation. LightDocBot’s orchestrator only wires collaborators, seeds state, invokes, and translates exceptions. CLI and HTTP stay thin. If you copy one structural habit into your own agent, copy that: one `run(request) -> result`, and a graph or a clearly named pipeline behind it.

When is the naive script still the right tool? When you have one language, one output, no repair, no HTTP, and a weekend. Promotion time is when you hear yourself saying “we should skip this step sometimes” for the second time. LightDocBot heard that on day one because documentation without fallbacks is a toy.

Invented exercise: rewrite `document_naive` so HTML is skipped with a flag, LLM is skipped with a flag, and validation errors still produce a status object. You will either invent `PipelineState` or invent a pile of return tuples. The graph is the pile with names.

Do not worship graphs. A graph with thirty nodes that wrap one-line helpers is worse than a script. LightDocBot’s eight names match operator language. That is the standard. If you cannot say the node name in a stand-up meeting, it should probably be a private method inside a node that does have a stand-up name.

## 4.10 Exercise: design a metrics node

Design a node that runs just before `finalize` and records simple metrics: number of scanned files, modules, pages, validation errors, whether LLM enrichment ran, and elapsed time if you thread timestamps through state. Decide whether metrics belong inside `DocJobResult`, a side channel log, or both. Decide whether the node may fail the job. The exercise should push you to extend `PipelineState` deliberately rather than overloading `message` strings.

Start on paper, not in the editor. Write the questions.

What is a metric versus a result field? `page_count` already lives on `DocJobResult`. Duplicating it in a metrics dict is harmless if you are logging, wasteful if you are serializing twice. A good split is: result fields are what operators and APIs need every time; metrics are what you want to trend, time, or debug.

Who writes timestamps? If `DocumentationOrchestrator.run` sets `started_at` on the seed state, the metrics node can compute elapsed seconds without every node recording clocks. That keeps nodes pure-ish. If you stamp each node, you can draw a timeline, but you also clutter `PipelineState`. Begin with one start time.

What does the node return? Invent a field `metrics: dict[str, Any]` only if you immediately hate yourself, or invent a small TypedDict:

```python
class PipelineMetrics(TypedDict, total=False):
    file_count: int
    module_count: int
    page_count: int
    validation_error_count: int
    used_llm: bool
    write_attempts: int
    elapsed_ms: int
    repaired: bool
```

Then add `metrics: PipelineMetrics` to `PipelineState`. The node reads existing keys and writes one object. `finalize` may copy some of those numbers onto `DocJobResult`, or it may ignore them while a logger emits JSON.

Here is a sketch you might implement. It is an exercise answer key, not current LightDocBot code.

```python
import time


def collect_metrics(self, state: PipelineState) -> PipelineState:
    scan = state.get("scan")
    api_model = state.get("api_model")
    plan = state.get("page_plan")
    started = float(state.get("started_at") or time.time())
    metrics = {
        "file_count": scan.file_count if scan else 0,
        "module_count": len(api_model.modules) if api_model else 0,
        "page_count": len(plan.pages) if plan else 0,
        "validation_error_count": len(state.get("validation_errors") or []),
        "used_llm": bool(state.get("used_llm")),
        "write_attempts": int(state.get("write_attempts") or 0),
        "elapsed_ms": int((time.time() - started) * 1000),
    }
    logger.info("pipeline metrics %s", metrics)
    return {"metrics": metrics}
```

Wiring is a graph change. Insert the node between `render_html` and `finalize`:

```python
graph.add_node("collect_metrics", nodes.collect_metrics)
graph.add_edge("render_html", "collect_metrics")
graph.add_edge("collect_metrics", "finalize")
```

Remove the old direct edge from `render_html` to `finalize` or you will create two paths, which is not what you meant.

Should this node fail the job? Almost never. Metrics that raise because `scan` is missing would turn an otherwise useful site into `FAILED` for a bookkeeping reason. Guard with `.get`. If you want a hard fail when metrics cannot be collected, you are prioritizing telemetry over documentation, which is a strange product. Log and continue.

Should elapsed time include HTML rendering? Yes, if the start stamp is in the orchestrator and the metrics node runs after `render_html`. If you stamp at the beginning of `finalize` instead, you include nothing of finalize’s own work, which is tiny. Be explicit in comments.

`repaired` is interesting because the current graph does not set a flag when `repair_site` runs. You would add `repaired: bool` in `validate_markdown` if you care. That is the deeper lesson: metrics nodes cannot report facts nobody recorded. If you want “did repair run?”, write it when it runs.

Another design fork: put metrics on `DocJobResult`. You would extend the Pydantic model with optional fields, then copy them in `finalize`. APIs would then expose timings without a second channel. The cost is a wider public contract. Logs are cheaper to change than JSON schemas.

A third fork: do not add a node. Log inside `finalize`. That is fewer moving parts. The reason to prefer a node in a teaching graph is the same reason `build_api_model` exists: a name on the map. If your team will never look at `graph.py`, skip the node. If this book is your team, add the node so readers can see “measurement is a stage.”

Test the router still ignores metrics. Collecting numbers must not change `route_after_validate`. Place the node after the junction, on the way to finalize, not before validation.

Invented acceptance checks for your exercise:

1. A skip-LLM job reports `used_llm` false and still reports file counts.
2. A skip-HTML job still reports elapsed time and page counts.
3. A validation failure reports `validation_error_count > 0` and does not raise in the metrics node.
4. `PipelineState` gains at most two new keys (`started_at`, `metrics`), not a dozen scalars.
5. You did not stuff JSON into `result.message`.

If you complete those five, you have extended the clipboard the way this chapter wants you to: deliberately, with names, without turning `extras` into a junk drawer.

When you wire timestamps, seed them next to the other seeds in the orchestrator:

```python
initial: PipelineState = {
    "request": request,
    "write_attempts": 0,
    "errors": [],
    "validation_errors": [],
    "started_at": time.time(),  # exercise only
}
```

Keep `started_at` off `DocJobRequest`. The request is what the operator asked. The clock is how the machine ran. Mixing those is how APIs start requiring clients to send server times.

Chapter 5 stays inside the writer stage and asks a harder question: when is a multi-tool agent worth the context cost, and how do you fall back when it is not? You can enter that chapter with a solid picture. LangChain is the telephone. LangGraph is the procedure. State is the clipboard. Nodes are stations. Conditional edges are inspectors. Chat messages are labeled envelopes. LightDocBot’s documentation job uses all of those ideas, but it uses them in different rooms, and it is willing to document the room where the inspector’s door is painted on.

If you can explain the attempts quirk without opening the file, you are ready. If you can add a metrics node without adding `extras["stuff"]`, you are building from scratch in the same spirit as this repository.
