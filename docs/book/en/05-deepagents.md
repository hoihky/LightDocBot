---
title: DeepAgents Tutorial
order: 5
---

# Chapter 5 — DeepAgents in LightDocBot

DeepAgents enters LightDocBot late on purpose. By the time a deep writer
runs, the repository has already been scanned, parsed, planned, and given a
deterministic Markdown baseline. That ordering is the lesson. A tool-using
agent is powerful when it improves prose against a known inventory. It is
dangerous when it is asked to invent the inventory itself.

This chapter shows how LightDocBot uses DeepAgents as a writer harness, how
compact mode differs, why small local models break under tool loops, and how
fallbacks keep the product useful when ambition fails. It is written for
readers who are new to AI agents. If you have never seen a tool call, a
system prompt, or a multi-turn history, the primers in the next pages are
the starting line. If you already know those words, keep reading anyway:
LightDocBot’s design is not “more tools.” It is a narrow tool bag sitting
under a named pipeline stage, with an honest default that prefers compact
enrichment on small hosts.

The running classroom is `samples/python_toy`. That tree contains a tiny
`calculator` package: free functions `add` and `divide`, and a stateful
`Calculator` class. Everything invented in this chapter — JSON payloads,
Markdown drafts, token arithmetic — is shaped like that sample or like the
Pydantic models in `src/lightdocbot/core/models/api.py`. Nothing here is
copied from vendor marketing pages. The goal is that you could rebuild a
similar writer from these pages plus the four files under
`src/lightdocbot/application/agents/`.

Those four files are the whole writer surface:

- `doc_writer.py` — the facade that always emits a baseline, then chooses
  compact or deep, then falls back.
- `tools.py` — five LangChain tools bound to one job’s `ApiModel`,
  `PagePlan`, Markdown directory, and emitter.
- `prompts.py` — the system prompt plus write and repair user instructions.
- `compact_writer.py` — the default local-friendly path: one isolated chat
  call per page, no tools.

Before those files make sense, you need four beginner ideas that agent
tutorials often skip: what a tool is, what tool-calling is, what a system
prompt is, and why multi-turn history grows until a small context window
explodes.

## Beginner primer: what is a tool?

A **tool** is a function the model is allowed to request, not a function
the model can secretly execute. That distinction is the whole subject.

When you write ordinary Python, you call functions yourself:

```python
from pathlib import Path

text = Path("docs_out/markdown/index.md").read_text(encoding="utf-8")
```

You chose the path. You ran the code. The language runtime did the I/O.
There is no model in that picture.

When you give an agent a tool, you still write the function. You still
choose what it may touch. The model only *proposes* a call: a name plus
arguments. Your runtime decides whether to run that proposal, with which
bound objects, and what string to send back. The model never holds a file
handle. It never walks `os.listdir` on your laptop unless you wrap that
walk in a tool and register it.

In LightDocBot the five tools live on `DocumentationToolset` in
`application/agents/tools.py`. They look like ordinary methods:

```python
def list_modules(self) -> str:
    ...

def get_symbol(self, qualified_name: str) -> str:
    ...

def list_planned_pages(self) -> str:
    ...

def read_page(self, relative_path: str) -> str:
    ...

def write_page(self, relative_path: str, content: str) -> str:
    ...
```

Those methods are not “the agent.” They are the agent’s permitted verbs.
`list_modules` may summarize modules already stored on `self._api_model`.
It may not scan the repository again. `get_symbol` may dump a module or
type that parsers already extracted. It may not invent a class named
`QuantumCalculator`. `write_page` may persist Markdown through
`IMarkdownEmitter.write_page`. It may not open a shell, git commit, or
overwrite files outside the Markdown directory.

A useful beginner picture is a receptionist with a five-button phone.
The buttons are labeled. The receptionist can press them. There is no
sixth button that says “do anything.” If you later add a sixth button
named `run_shell`, you have changed the product, not merely “enabled
agency.” LightDocBot refuses that sixth button on purpose.

Tools return **strings**, not live Python objects. The model will see
JSON text or Markdown text. It will not see an `ApiType` instance with
methods you can call. That is why `list_modules` ends in `json.dumps`,
and why `get_symbol` ends in `model_dump_json`. Serialization is the
contract. If you return a Python dict without dumping it, the harness
will stringify it in some accidental way and the model will receive
`{'qualified_name': 'calculator.ops'}` or worse. LightDocBot is explicit:
every observation is JSON text or, for a successful `read_page`, raw
Markdown.

A second beginner mistake is treating “tool” as a synonym for
“LangChain.” LangChain’s `StructuredTool.from_function` is only a wrapper
that publishes a name, a description, and an argument schema so a chat
model can emit a well-formed call. You could wrap the same five methods
for a different harness tomorrow. The meaning lives in the methods and in
the objects they close over: one `ApiModel`, one `PagePlan`, one
`markdown_dir`, one emitter. That closure is why the class is named a
**toolset** rather than a bag of free functions. The tools are stateful
with respect to the current documentation job, and stateless with respect
to the rest of the world.

When you design tools for your own agent, ask four questions before you
write the first decorator:

1. What truth does this tool read, and who produced that truth?
2. What is the smallest return payload that still lets the model act?
3. Is this observation or mutation? Can I keep mutations to one verb?
4. What happens when the argument is wrong — a missing symbol, a missing
   file, a path that tries to escape the docs folder?

LightDocBot’s answers, in order: parsers and planners produced the truth;
list payloads stay compact and detail payloads are on-demand; four reads
and one write; errors are JSON objects with an `error` key rather than
Python exceptions exploding the harness. The rest of this chapter is
those answers in slow motion.

## Beginner primer: what is tool-calling?

**Tool-calling** (vendors also say function calling) is how the chat
turns into a proposal list instead of a finished essay. The model does
not secretly run Python. It emits a structured “please call this name
with these arguments” message; LightDocBot’s harness decides whether
that proposal is allowed and what string comes back.

A toy transcript for documenting `samples/python_toy` looks like this.
The shapes are teaching snippets. The field names match how LightDocBot
invokes the harness: a `messages` list with `role` and `content`.

Turn 0, the application sends a user instruction built by
`build_write_instruction`:

```python
{
    "messages": [
        {
            "role": "user",
            "content": (
                "Write API reference Markdown for project 'python_toy'.\n"
                "There are 4 planned pages under docs_out/markdown.\n"
                "Use list_planned_pages, then for each page call "
                "get_symbol / list_modules as needed and write_page "
                "with complete Markdown including front matter.\n"
                "Start with index.md, then language indexes, modules, "
                "and types."
            ),
        }
    ]
}
```

The system prompt is not in that dict. DeepAgents / `create_react_agent`
injects `DOC_WRITER_SYSTEM_PROMPT` as the agent’s standing instructions.
The user message is the job for *this* run.

Turn 1, a well-behaved model does not start inventing Markdown. It asks
for the sitemap:

```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_01_list_planned_pages",
      "type": "function",
      "function": {
        "name": "list_planned_pages",
        "arguments": "{}"
      }
    }
  ]
}
```

Your runtime executes `DocumentationToolset.list_planned_pages()` and
appends a tool result message. Teaching shape:

```json
{
  "role": "tool",
  "tool_call_id": "call_01_list_planned_pages",
  "name": "list_planned_pages",
  "content": "[ ... planned page JSON ... ]"
}
```

Turn 2, the model might fetch a symbol:

```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_02_get_symbol",
      "type": "function",
      "function": {
        "name": "get_symbol",
        "arguments": "{\"qualified_name\": \"calculator.ops.Calculator\"}"
      }
    }
  ]
}
```

Only after it has facts does a responsible writer call `write_page` with
a full Markdown string. That last call is the mutation. Everything before
it was observation.

Three properties of this pattern surprise beginners.

First, **the model’s “decision” is text**. Under the hood the assistant
message contains a tool name and a JSON argument object. If the model
hallucinates a tool named `search_web`, the runtime should reject it.
LightDocBot never registers `search_web`, so a healthy harness simply
will not execute that name.

Second, **the loop is not Python `for page in pages`**. Compact mode *is*
a Python loop: `CompactPageWriter.enrich_site` iterates `page_plan.pages`.
Deep mode is a model-driven loop: the harness repeatedly calls the chat
model, executes requested tools, and feeds results back until the model
stops calling tools or hits a turn limit. The sitemap order in the write
instruction (“Start with index.md…”) is a prompt contract, not a `for`
loop the harness enforces. If the model ignores it, you will see types
written before indexes. Validation may still pass if files exist and
links resolve. Style will suffer.

Third, **every tool result stays in the conversation**. The next model
call receives the system prompt, the tool schemas, the original user
instruction, every assistant tool-call message, and every tool result.
That is why deep mode is hungry. The primer on history growth later in
this chapter turns that hunger into arithmetic.

A compact-mode call is the opposite pattern. There is no tool-call
message. There is one `SystemMessage`, one `HumanMessage`, and one
completion. The Python process already stuffed truncated symbol facts
into the human message. The model cannot ask for more facts. It can only
rewrite the page it was given. That limitation is the feature that keeps
0.8B models alive.

If you remember only one sentence from this primer, remember this: a
tool-calling agent is a chat model plus a loop that runs functions the
model names. It is not a new kind of intelligence, and it does not
relieve you from designing those functions.

## Beginner primer: what is a system prompt?

A **system prompt** is standing instruction. It is not the task for this
page. It is the job description that should remain true for every page.

LightDocBot keeps two of them, and they are not interchangeable.

The deep writer uses `DOC_WRITER_SYSTEM_PROMPT` from
`application/agents/prompts.py`. The compact writer uses
`_COMPACT_SYSTEM` inside `application/agents/compact_writer.py`. Both
forbid invented APIs. Both demand YAML front matter. They differ in
scope, length, and in whether they mention tools.

Here is the compact system prompt in full. It is one short paragraph on
purpose:

```python
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

That prompt assumes the human message already contains the page kind, the
title, a truncated fact block, and the current Markdown draft. The model
is not told to explore. It is told to reply with a document.

The deep system prompt is longer because the model must choose tools,
order pages, and sometimes repair validation issues. You will read it
line by line in section 5.5. For this primer, notice the *kind* of
sentences it contains:

- Identity: “You are LightDocBot's API reference author.”
- Outcome: improve Markdown pages for MDWeb.
- Hard rules: front matter, no invented APIs, relative `.md` links,
  accurate signatures, repair only what is broken.
- Capability reminder: you have tools; work page by page.

Beginners often stuff the entire business procedure into the system
prompt: scan the repo, parse Python, plan pages, write HTML, tweet the
result. That is how an agent becomes an unfocused employee. LightDocBot
puts procedure in LangGraph and puts writer ethics in the system prompt.
The prompt never says “scan `samples/python_toy`.” Scanning already
happened.

A second beginner habit is to treat the system prompt as poetry. “Be a
world-class technical writer who delights readers.” Delight is not a
contract. “Keep YAML front matter with `title` and `order`” is a
contract. Validators can check it. Repair instructions can name it.
Models can still ignore it — prompts are not type checkers — but at
least the rest of the system knows what “done” meant.

A third habit is to change the system prompt per page. Compact mode does
not. It changes the *human* message per page and keeps `_COMPACT_SYSTEM`
stable. Deep mode does not change the system prompt between write and
repair either. Repair is a different user instruction from
`build_repair_instruction`, not a different personality. Stability is
what lets you reason about failures. If every call has a unique system
prompt, you can never say “the writer always promises X.”

Where does the system prompt live at runtime? In compact mode it is a
`SystemMessage` at index 0 of a two-message list. In deep mode it is
passed to `create_deep_agent(..., system_prompt=DOC_WRITER_SYSTEM_PROMPT)`
or, on fallback, to `create_react_agent(..., prompt=DOC_WRITER_SYSTEM_PROMPT)`.
LightDocBot does not prepend it again in the `invoke` dict. The user
message is only the write or repair instruction. If you copy the facade
and accidentally pass the system text as the user message *and* as
`system_prompt`, you pay for the tokens twice and you confuse the model
about which block is standing law.

Think of the system prompt as the employee handbook and the user message
as today’s ticket. Handbooks should be short, enforceable, and boring.
Tickets should be specific: which project, how many pages, which
directory, which validation errors.

## Beginner primer: why multi-turn history grows

Chat models are not databases with a pointer to “the latest thought.”
Every time the harness calls the model, it typically resends the whole
conversation that belongs to this agent invocation. That conversation is
the **context**. The context must fit in a finite **context window**,
measured in tokens.

A **token** is a chunk of text the model reads as one unit. It is not
exactly a word and not exactly a character. For rough mental arithmetic
on English and JSON, a common teaching heuristic is:

```text
tokens ≈ characters / 4
```

The heuristic is wrong in both directions. JSON with lots of `{`, `"`,
and short keys can be denser. Rare identifiers can be several tokens
each. Code fences and Markdown tables have their own waste. Still, “four
characters per token” is good enough to see why a 4096-token window is
small, and why a 0.8B local model hosted with `n_ctx = 4096` cannot carry
a curious deep agent.

History grows because tool-calling is additive. After three tool rounds
you are not holding “the latest JSON.” You are holding:

1. Special tokens and the chat template (role markers, tool schema
   wrappers, beginning-of-message tokens).
2. The system prompt.
3. Serialized tool definitions (names, descriptions, JSON Schema for
   arguments). These are resent so the model still knows which verbs
   exist.
4. The original user instruction.
5. Assistant message: “call `list_planned_pages`.”
6. Tool message: the full sitemap JSON.
7. Assistant message: “call `get_symbol`.”
8. Tool message: the full `ApiType` or `ApiModule` dump.
9. Assistant message: “call `write_page`.”
10. Tool message: `{"ok": true, "path": "..."}`.
11. Space reserved for the *next* completion, including `max_tokens`.

Compact mode refuses this pile. Each page is a fresh two-message call.
When `Calculator.md` is done, its prompt is discarded before `index.md`
is enriched. There is no cross-page history tax. The only growth inside
one compact call is the draft Markdown plus truncated facts, both capped
by `AgentSettings.max_context_chars` (default 3500 characters).

Deep mode *wants* cross-page memory. That is the pitch: list pages once,
fetch symbols as needed, write many files, maybe read a page back and
fix a link. The cost is that `list_planned_pages` JSON remains in context
while you are still writing the last type page. A generous `get_symbol`
of a module that embeds nested types remains too. If the model re-fetches
the same symbol because it got lost, you pay again.

Section 5.6 turns this into a worked budget for a 0.8B model with a 4k
window. The primer’s job is only to make the failure unsurprising. When
llama.cpp reports that inputs still do not fit after recovery, it is not
being mysterious. It is telling you the conversation you built is larger
than the window you bought.

One more growth source is **your own logging habit inside the prompt**.
If you paste the entire `ApiModel` into the write instruction “so the
agent has everything,” you have combined the worst of both modes: deep
tool schemas plus compact’s fact dump, with no truncation. LightDocBot
does not do that. The write instruction names the project, the page
count, and the directory. Facts come from tools, one qualified name at a
time.

Now you have the four ideas. The rest of the chapter is how LightDocBot
uses them, and how you should copy the caution rather than the brand
name.

## 5.1 What DeepAgents is for, and what it is not

In this project, DeepAgents is an optional long-horizon writer. It
receives a chat model, a small toolset, and a system prompt that forbids
invented APIs. It is invited to walk planned pages, inspect symbols
through tools, and write Markdown files through an emitter. It is not the
scanner. It is not the parser. It is not the page planner. It is not
MDWeb. It is not the LangGraph that owns the business procedure.

That paragraph is the chapter’s thesis. Everything else is evidence.

### 5.1.1 Why the writer arrives late

Open `application/pipeline/graph.py` and read the edge list. The compiled
graph is linear until validation:

```python
graph.set_entry_point("scan_tree")
graph.add_edge("scan_tree", "parse_symbols")
graph.add_edge("parse_symbols", "build_api_model")
graph.add_edge("build_api_model", "plan_pages")
graph.add_edge("plan_pages", "write_markdown")
graph.add_edge("write_markdown", "validate_markdown")
```

By `write_markdown`, the job already has an `ApiModel` and a `PagePlan`.
`DocumentationWriterAgent.write_site` then emits deterministic Markdown
*before* it looks at `WriterMode`. DeepAgents, if it runs at all, is
editing a site that already exists. That is a completely different job
from “here is a git root, go figure out the API.”

Imagine the opposite design, which you should not copy. A single deep
agent is given `run_shell`, `read_file`, and `write_file` on day one and
told “document this repository.” It will list directories, skip
`__init__.py`, hallucinate a method named `multiply` on `Calculator`,
write a stylish page, and miss `divide`’s `ZeroDivisionError`. You will
not notice until a reader copies the invented method. LightDocBot makes
that failure mode structurally expensive: there is no shell tool, and
`get_symbol("calculator.ops.Calculator")` can only dump what parsers
saw.

Late arrival is not pessimism about models. It is respect for the fact
that API inventory is a parsing problem. Language models are good at
sentences. They are unreliable at complete, language-specific public
surface. Put them after the inventory is frozen.

### 5.1.2 A harness, not a product kernel

`DocumentationWriterAgent._create_deep_agent` is twenty-odd lines. It
imports `create_deep_agent` inside the method, on purpose:

```python
def _create_deep_agent(self, toolset: DocumentationToolset) -> Any:
    model = self._llm_provider.create_chat_model()
    tools = toolset.as_langchain_tools()

    try:
        from deepagents import create_deep_agent

        return create_deep_agent(
            model=model,
            tools=tools,
            system_prompt=DOC_WRITER_SYSTEM_PROMPT,
        )
    except Exception as deep_exc:
        logger.info(
            "deepagents unavailable (%s); falling back to langgraph "
            "create_react_agent.",
            deep_exc,
        )
        from langgraph.prebuilt import create_react_agent

        return create_react_agent(
            model,
            tools=tools,
            prompt=DOC_WRITER_SYSTEM_PROMPT,
        )
```

Three objects go in: a chat model from `ILlmProvider`, a list of
LangChain tools, and a string prompt this project owns. One object comes
out: something with `.invoke({"messages": [...]})`. There is no
LightDocBot subclass of DeepAgents. There is no custom DeepAgents
middleware registered in this repository. The package is treated as an
external harness.

That word **harness** is worth keeping. A harness holds the horse. It is
not the horse, and it is not the field being ploughed. The horse is the
chat model. The field is `ApiModel` plus `PagePlan` plus Markdown on
disk. DeepAgents (or `create_react_agent`) is the leather and buckles
that let the horse pull in a loop: think, call a tool, observe, think
again.

If the import fails — package missing, API changed, unexpected kwargs —
the method falls back to LangGraph’s prebuilt ReAct agent with the same
tools and the same prompt intent. Operators still selected deep mode.
Only the loop implementation changed. That is how you treat a harness:
replaceable.

### 5.1.3 A tour of the things DeepAgents is not

**Not the scanner.** `ProjectScanner` walks the source root, honors
`scanning.include_extensions` and `scanning.exclude_dirs`, and returns
file records. A deep agent that could `find . -name '*.py'` would redo
this badly, following virtualenv noise the scanner already knows to skip.

**Not the parser.** Python goes through an `ast` strategy. C# and C++
have their own extractors. They fill `ApiModule`, `ApiType`,
`ApiFunction`, `ApiParameter`, and `ApiProperty` models. A deep agent
that “reads the file and writes docs” would mix extraction with prose and
you would never know which signatures were guessed.

**Not the planner.** `PagePlanner.plan` decides that `python_toy` needs
`index.md`, `python/index.md`, a module page, and a type page, with
stable slugs. If the agent invented the sitemap, links would drift every
run. MDWeb would render a different sidebar on Tuesday.

**Not MDWeb.** HTML is a subprocess adapter later in the graph. The
writer’s output is Markdown with YAML front matter. Teaching the deep
agent to emit HTML would fuse publishing with authorship.

**Not the business LangGraph.** The documentation procedure is
`scan_tree → parse_symbols → build_api_model → plan_pages →
write_markdown → validate_markdown → render_html → finalize`. DeepAgents
may internally use graph machinery for its tool loop. That inner graph is
not the product’s procedure. Confusing the two graphs is the fastest way
to produce an architecture diagram nobody can explain.

### 5.1.4 Why the boundary protects you

Suppose `create_deep_agent` raises every time because the installed
package is too old. If DeepAgents *were* the application, your CLI would
be dead. Because DeepAgents is a writer strategy behind a facade,
`_write_deep` logs a warning and calls `_write_compact`. If compact also
fails, the deterministic baseline remains. Validation and HTML can still
run. Operators receive a site. You receive a log line.

The same boundary helps you learn. You can study tool design without
reopening FastAPI routes. You can study prompts without touching the C++
parser. You can disable LLM use with `--skip-llm` and still teach the
pipeline. Products that begin as “one agent with filesystem tools” cannot
offer that curriculum, because every concern is one conversation.

### 5.1.5 A tiny wrong design, then the real one

Here is a teaching snippet you should *not* add to LightDocBot. It is the
shape of many weekend demos:

```python
# Invented anti-pattern — do not ship this.
from langchain_core.tools import tool

@tool
def read_any_file(path: str) -> str:
    """Read any file on disk."""
    return Path(path).read_text(encoding="utf-8")

@tool
def write_any_file(path: str, content: str) -> str:
    """Write any file on disk."""
    Path(path).write_text(content, encoding="utf-8")
    return "ok"

agent = create_deep_agent(
    model=model,
    tools=[read_any_file, write_any_file],
    system_prompt="Document the repository at /src.",
)
```

What is wrong? The tools know nothing about `ApiModel`. They can read
secrets. They can write outside the docs folder. The prompt asks the
model to be the scanner, parser, planner, and writer. There is no
baseline. There is no fallback. There is no validator with named errors.

The real construction inverts every line. Tools are methods on a class
that already holds parser output. Write goes through an emitter.
The prompt assumes pages are planned. The facade emits a baseline first.
Failure drops to compact, then to that baseline.

When you build from scratch, write the forbidden list on a sticky note
before you import DeepAgents: not scanner, not parser, not planner, not
publisher, not orchestrator. Then the import is safe to try.

## 5.2 `deep` versus `compact`: when each wins

`WriterMode` in settings chooses the strategy. Compact mode, the default,
enriches one page at a time with a short system prompt and a truncated
fact block. It uses no tools. Its context pressure is bounded by
`max_context_chars` and by the discipline of isolated calls.

Deep mode creates a tool-using agent and gives it a write instruction
that describes the project, page count, and Markdown directory. The agent
is expected to list planned pages, fetch symbols as needed, and write
complete pages. Deep mode wins when the model context is large enough to
hold tool schemas, system instructions, multi-turn history, and symbol
payloads at once. Compact mode wins on small local models, offline
laptops, and any situation where predictability matters more than
autonomous exploration.

LightDocBot’s default is compact because local-first was a product goal.
Deep remains available for stronger hosts. Your own agent should make the
same honesty explicit in config comments rather than surprising operators
with a glamorous default that only works in a cloud demo.

### 5.2.1 The enum and the YAML comment

`WriterMode` lives in `core/enums.py`:

```python
class WriterMode(str, Enum):
    """How the LLM writer uses context.

    ``compact`` — one small prompt per page (fits local/small context models).
    ``deep`` — deepagents multi-tool loop (needs a larger context window).
    """

    COMPACT = "compact"
    DEEP = "deep"
```

`AgentSettings` in `core/models/config.py` defaults to compact and
documents the other knob that keeps compact safe:

```python
class AgentSettings(BaseModel):
    """Tunables for the documentation writer agent."""

    max_write_retries: int = 2
    skip_llm_on_empty: bool = True
    # compact = safe for local/small models; deep = multi-tool agent for large models
    writer_mode: WriterMode = WriterMode.COMPACT
    # Cap symbol JSON / draft text fed into each compact prompt
    max_context_chars: int = 3500
```

The committed `config/default.yaml` repeats the warning in operator
language:

```yaml
agent:
  max_write_retries: 2
  skip_llm_on_empty: true
  # compact = one small prompt per page (recommended for local/small models)
  # deep = deepagents multi-tool loop (needs a larger context window, e.g. 16k+)
  writer_mode: compact
  max_context_chars: 3500
```

That “16k+” comment is not a scientific measurement of DeepAgents. It is
an engineering lower bound from running small Qwen-class local servers:
4k windows overflow once tool schemas and a couple of `get_symbol` dumps
join the system prompt. If you have an 8k window, you might complete a
tiny sample and still die on a real module. Treat 16k as “maybe, measure”
and 4k as “do not select deep.”

### 5.2.2 Compact, step by step, on `python_toy`

Compact is easier to simulate with a pencil because Python is in charge.

1. `write_site` calls `emitter.emit_deterministic(...)`. Every planned
   page now exists with front matter, headings, signatures, and links.
2. Because `writer_mode` is `compact`, `write_site` calls `_write_compact`.
3. `CompactPageWriter.enrich_site` builds lookup dicts of modules and
   types, then iterates `page_plan.pages`.
4. For each page whose file exists, it reads the draft, builds a context
   string from the relevant symbol JSON (or a name list for indexes),
   truncates to `max_context_chars`, and builds a human prompt.
5. It invokes the chat model with exactly two messages: `SystemMessage`
   (`_COMPACT_SYSTEM`) and `HumanMessage` (the prompt).
6. It parses the completion, strips accidental Markdown fences, restores
   front matter if the model dropped it, demands a `#` heading, and
   writes only when the text actually changed.

A compact human prompt, invented from the real `_build_prompt` template
and the toy calculator, looks like this:

```text
Improve this API reference page (type: Calculator).
Add a short summary where helpful. Keep links and front matter.

## Symbol facts
{
  "name": "Calculator",
  "kind": "class",
  "qualified_name": "calculator.ops.Calculator",
  "doc": "Stateful calculator that tracks the last result.",
  "...": "(truncated in real runs by max_context_chars)"
}

## Current Markdown
---
title: Calculator
order: 3
---

# Calculator
...
```

The model replies with a full page or with junk. If it replies with junk
that has no heading, `_normalize_output` returns `None` and the baseline
stays. If the call raises, the page is skipped and the loop continues.
One bad completion cannot poison the next page’s context, because the
next page is a new `invoke`.

### 5.2.3 Deep, step by step, on the same toy

Deep is harder to simulate because the model chooses the order. The
Python side is still simple:

1. Baseline emission still happens first. This cannot be said too often.
2. `DocumentationToolset` is constructed with the same `api_model`,
   `page_plan`, `markdown_dir`, and `emitter`.
3. `_create_deep_agent` builds or falls back to a ReAct agent.
4. `build_write_instruction` formats the user ticket.
5. `agent.invoke({"messages": [{"role": "user", "content": instruction}]})`
   runs the tool loop until the harness stops.
6. If create or invoke raises, `_write_deep` falls back to compact.

A healthy deep session on `python_toy` might call `list_planned_pages`
once, `list_modules` once, `get_symbol` for `calculator.ops` and
`calculator.ops.Calculator`, `read_page` on the baseline `index.md`, and
`write_page` four times. An unhealthy session might call `get_symbol`
with `"Calculator"` instead of `"calculator.ops.Calculator"`, receive
`{"error": "Symbol not found: Calculator"}`, guess, and write a page that
invents `multiply`. The system prompt forbids that guess. Models still
guess. Validators will not catch an invented method that was never in the
plan. That is why parsers own signatures and why compact’s fact block is
often safer: the model cannot fetch the wrong name because Python already
selected the type.

### 5.2.4 Decision guide for beginners

Use this guide as if you were configuring a teammate’s laptop.

**Choose compact when any of these are true:**

- The chat model is small (sub-3B, and especially ~0.8B).
- The host context window is 4k or 8k.
- You are on a laptop GPU or CPU llama.cpp server that already struggles
  with a single 3500-character prompt.
- You care more about finishing the job than about the agent exploring.
- You want page-level failure isolation.
- You are still debugging parsers; you do not want a tool loop hiding
  extraction bugs behind fluent prose.

**Choose deep when all of these are true:**

- The context window is comfortably above the tool tax plus a few symbol
  dumps — in this project’s comments, treat 16k as the start of the
  conversation, not 4k.
- The model follows tool schemas reliably (it calls `get_symbol` with
  qualified names, not nicknames).
- You want one invocation to reconcile indexes with types, perhaps
  fixing a link on `index.md` after writing `Calculator.md`.
- You can read logs. Deep failures are conversational, not
  per-page.

**Choose `--skip-llm` / `use_llm=False` when:**

- You are proving the pipeline in CI.
- The model server is down.
- You want signature-accurate pages and do not need narrative polish.

**Never choose deep because the name sounds stronger.** Strength here is
context plus obedience, not parameter count alone. A 70B model with a 4k
window still cannot hold the tool loop. A 7B model with 32k might.

A compact cheat sheet you can copy into your own README:

```text
Need offline truth?          → deterministic baseline (always on)
Need local 0.8B / 4k?        → writer_mode: compact
Need one-shot exploration?   → writer_mode: deep, only on large ctx
Deep create/invoke failed?   → automatic compact fallback
Compact failed too?          → keep baseline, continue pipeline
```

### 5.2.5 What “wins” means in product language

Compact “wins” when it updates at least one page and leaves the rest as
baseline. `_write_compact` returns `updated > 0`. A run that skips every
page because the thinking model returned empty `content` returns
`False`, which the pipeline records as `used_llm` false-ish even though
you intended to use an LLM. That is an honest signal: enrichment did not
happen.

Deep “wins” when `invoke` returns without raising. The facade then
returns `True` without counting pages. That is a coarser signal. The
agent might have written zero files and still “succeeded” at the Python
layer if the model simply said “done” without tools. Prompt contracts
try to prevent that. They cannot guarantee it. If you fork the project
and need a stricter deep success metric, count files whose mtimes
changed, or require `write_page` to have been called once per planned
path. The current teaching code keeps the success test at “the harness
did not throw,” because the fallback ladder already protects the site.

### 5.2.6 Side-by-side of the two prompts’ jobs

Compact human message (Python-assembled, one page):

```python
f"Improve this API reference page ({page.kind.value}: {page.title}).\n"
"Add a short summary where helpful. Keep links and front matter.\n\n"
f"## Symbol facts\n{context or '(none)'}\n\n"
f"## Current Markdown\n{draft[:draft_cap]}\n"
```

Deep user message (one job, many pages):

```python
f"Write API reference Markdown for project '{project_name}'.\n"
f"There are {page_count} planned pages under {markdown_dir}.\n"
"Use list_planned_pages, then for each page call get_symbol / list_modules "
"as needed and write_page with complete Markdown including front matter.\n"
"Start with index.md, then language indexes, modules, and types."
```

Compact tells the model what the page already is. Deep tells the model
how to *find out* what the pages are. That is the entire strategic
difference. Everything about context windows follows from it.

## 5.3 Creating the deep agent: model, tools, system prompt

`DocumentationWriterAgent._create_deep_agent` asks the LLM provider for a
chat model, asks `DocumentationToolset` for LangChain tools, and calls
`create_deep_agent` with `DOC_WRITER_SYSTEM_PROMPT`. If that import or
call fails, it falls back to LangGraph’s `create_react_agent` with the
same tools and prompt intent. Operators still selected deep mode; only
the harness implementation changed.

The invocation is deliberately ordinary: a user message containing either
a write instruction or a repair instruction. There is no special
LightDocBot subclass of DeepAgents. The project treats the package as an
external harness and keeps business meaning in tools and prompts it owns.

When you build from scratch, resist wrapping every vendor helper in a
deep inheritance tree on day one. Own the tools and prompts. Treat the
harness as replaceable.

### 5.3.1 The facade you actually construct

`DocumentationWriterAgent` is constructed with three collaborators:

```python
class DocumentationWriterAgent:
    """Facade for narrative Markdown writing over a deterministic baseline."""

    def __init__(
        self,
        *,
        llm_provider: ILlmProvider,
        emitter: IMarkdownEmitter,
        agent_settings: AgentSettings | None = None,
    ) -> None:
        self._llm_provider = llm_provider
        self._emitter = emitter
        self._agent_settings = agent_settings or AgentSettings()
```

The LLM provider is a port. In production it is
`OpenAiCompatibleProvider`, which builds LangChain’s `ChatOpenAI` against
llama.cpp or a cloud OpenAI-compatible root. In tests it can be a fake
that returns canned `content`. The emitter is also a port; production
uses `MarkdownSiteBuilder`. Settings default to compact, so constructing
the facade does not by itself create a deep agent. Creation is lazy,
inside `_write_deep` and `repair_site`.

This laziness matters. A CLI run with `writer_mode: compact` never
imports `deepagents`. A missing optional dependency should not break the
default path.

### 5.3.2 Step 1 — obtain a chat model

```python
model = self._llm_provider.create_chat_model()
```

`ILlmProvider.create_chat_model` returns “a LangChain BaseChatModel
instance” per the port docstring. The writer does not know the base URL.
It does not know whether `disable_thinking` was merged into `extra_body`.
It does not know that `max_tokens` defaulted to 512. Those knobs live in
`LlmSettings` and the infrastructure adapter. The writer only needs
something that can participate in a tool-calling loop.

For compact mode, that something only needs `.invoke(list[BaseMessage])`.
For deep mode, it needs whatever `create_deep_agent` / `create_react_agent`
expect: typically a model that binds tools and emits `tool_calls`. If you
point a tiny local model at deep mode and the template cannot emit tool
calls, the harness will flail — maybe dump prose into `content`, maybe
error. That is another reason compact is the default: compact never binds
tools.

A teaching fake, similar in spirit to `tests/test_compact_writer.py`, is
not enough for deep mode because deep mode must produce tool calls, not
a finished Markdown string on the first completion. If you unit-test
`_create_deep_agent`, you are usually testing import fallback, not
documentation quality.

### 5.3.3 Step 2 — bind the five tools to this job

```python
toolset = DocumentationToolset(
    api_model=api_model,
    page_plan=page_plan,
    markdown_dir=markdown_dir,
    emitter=self._emitter,
)
tools = toolset.as_langchain_tools()
```

The toolset is created in `_write_deep` (and again in deep `repair_site`),
not inside `_create_deep_agent`. That split is readable: the method that
knows the job state builds the bag; the method that knows harnesses wraps
the bag.

`as_langchain_tools` wraps each method in `StructuredTool.from_function`,
publishing names and one-line descriptions:

```python
StructuredTool.from_function(
    func=self.list_modules,
    name="list_modules",
    description="List modules/namespaces in the API model.",
)
```

Argument schemas are inferred from type hints. `list_modules` and
`list_planned_pages` take no parameters besides `self`, which is already
bound. `get_symbol` takes `qualified_name: str`. `read_page` takes
`relative_path: str`. `write_page` takes `relative_path: str` and
`content: str`. The model sees those JSON Schema properties. If you
rename a parameter, you change the prompt the model reads, even if you
never touched `prompts.py`.

### 5.3.4 Step 3 — attach the system prompt you own

```python
return create_deep_agent(
    model=model,
    tools=tools,
    system_prompt=DOC_WRITER_SYSTEM_PROMPT,
)
```

The prompt is a module-level string in `prompts.py`, not an f-string with
today’s project name. Project name belongs in the user instruction.
Mixing them would force you to rebuild the agent to change projects,
which this facade already does per job, but it would also bloat the
standing handbook with ticket details.

On the ReAct fallback the keyword is `prompt=` rather than
`system_prompt=`. That is an API difference between packages, not a
difference in LightDocBot’s meaning. The same string is passed. If a
future DeepAgents release renames the kwarg, the `except` path is how the
product survives: log `deepagents unavailable`, use ReAct.

### 5.3.5 Step 4 — invoke with a boring messages dict

Write path:

```python
instruction = build_write_instruction(
    project_name=api_model.project_name,
    page_count=len(page_plan.pages),
    markdown_dir=str(markdown_dir),
)
agent.invoke({"messages": [{"role": "user", "content": instruction}]})
```

Repair path:

```python
agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": build_repair_instruction(errors),
            }
        ]
    }
)
```

There is no extra system message in these dicts. There is no few-shot
history. There is no “developer” role. The harness owns the standing
prompt; the facade owns the ticket. Beginners who have used ChatGPT’s
web UI expect to paste everything into one box. Here the boxes are
separated so you can change the ticket without rewriting the handbook.

### 5.3.6 Step 5 — the inner fallback you might miss

`_create_deep_agent`’s `except` is *not* the compact fallback. It is a
harness-swap fallback: DeepAgents → `create_react_agent`. Compact
fallback lives in `_write_deep` around both create and invoke:

```python
try:
    agent = self._create_deep_agent(toolset)
except Exception as exc:
    logger.warning(
        "Could not create deep agent (%s); falling back to compact writer.",
        exc,
    )
    return self._write_compact(api_model, page_plan, markdown_dir)

try:
    agent.invoke({"messages": [{"role": "user", "content": instruction}]})
    return True
except Exception as exc:
    logger.warning(
        "Deep LLM writer failed (%s); falling back to compact writer.",
        exc,
    )
    return self._write_compact(api_model, page_plan, markdown_dir)
```

Two layers:

```text
create_deep_agent  --fail-->  create_react_agent
        |                            |
        +-------- invoke ------------+
                     |
                   fail
                     v
              CompactPageWriter
                     |
                   fail
                     v
            deterministic files already on disk
```

If you only remember “deep falls back to compact,” you will be confused
when logs say `deepagents unavailable` and the job still ran a tool loop.
That log line means ReAct took over, still in deep *mode* as the
operator requested.

### 5.3.7 A complete teaching recreation

The following snippet is a teaching recreation of the write path, not a
new module in the repo. It uses the real type names so you can map it
back to files:

```python
from pathlib import Path

from lightdocbot.application.agents.doc_writer import DocumentationWriterAgent
from lightdocbot.application.agents.prompts import (
    DOC_WRITER_SYSTEM_PROMPT,
    build_write_instruction,
)
from lightdocbot.application.agents.tools import DocumentationToolset
from lightdocbot.core.enums import WriterMode
from lightdocbot.core.models.config import AgentSettings

settings = AgentSettings(writer_mode=WriterMode.DEEP)
writer = DocumentationWriterAgent(
    llm_provider=provider,  # ILlmProvider
    emitter=emitter,        # IMarkdownEmitter
    agent_settings=settings,
)

# Always happens inside write_site:
emitter.emit_deterministic(api_model, page_plan, markdown_dir)

toolset = DocumentationToolset(
    api_model=api_model,
    page_plan=page_plan,
    markdown_dir=markdown_dir,
    emitter=emitter,
)

from deepagents import create_deep_agent

agent = create_deep_agent(
    model=provider.create_chat_model(),
    tools=toolset.as_langchain_tools(),
    system_prompt=DOC_WRITER_SYSTEM_PROMPT,
)

instruction = build_write_instruction(
    project_name=api_model.project_name,
    page_count=len(page_plan.pages),
    markdown_dir=str(markdown_dir),
)
agent.invoke({"messages": [{"role": "user", "content": instruction}]})
```

If you find yourself adding `class LightDocDeepAgent(DeepAgent):` on top
of this, stop. You are about to couple your product to a vendor class
hierarchy. Put new behavior in tools, prompts, or the facade.

### 5.3.8 What `write_site` does before any of the above

The full write method, annotated in place:

```python
def write_site(
    self,
    *,
    api_model: ApiModel,
    page_plan: PagePlan,
    markdown_dir: Path,
    use_llm: bool = True,
) -> bool:
    """Write Markdown pages. Returns True if an LLM pass ran successfully."""
    markdown_dir.mkdir(parents=True, exist_ok=True)

    # Always emit a deterministic baseline so the pipeline works offline.
    self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)

    if not use_llm:
        logger.info("Skipping LLM writer; deterministic Markdown only.")
        return False

    mode = self._agent_settings.writer_mode
    if mode is WriterMode.COMPACT:
        return self._write_compact(api_model, page_plan, markdown_dir)
    return self._write_deep(api_model, page_plan, markdown_dir)
```

`use_llm` is the emergency brake from CLI `--skip-llm` and from API
requests. It is not a writer mode. You can skip LLM while settings still
say `deep`. The brake wins. Beginners sometimes add a fourth mode called
`off`; LightDocBot already has that as a boolean on the job. Keep modes
for strategies that still intend to talk to a model.

### 5.3.9 Own the tools and prompts

The closing advice of this section is architectural. Vendor harnesses
will change names. `create_deep_agent` might grow checkpointing, memory
backends, or sub-agents. If your API inventory logic lives inside those
features, upgrades become rewrites. If your inventory logic lives in
`ApiModel` and your verbs live in `DocumentationToolset`, a harness
upgrade is an import change plus a keyword rename.

Copy that split. Spend days on tool return shapes. Spend hours on prompt
sentences that validators can enforce. Spend minutes on which helper
function starts the loop.

## 5.4 Toolset design that keeps parser truth ahead of invention

`DocumentationToolset` exposes five tools. `list_modules` returns a
compact inventory. `get_symbol` returns module or type JSON from the
`ApiModel`, or an error object when the name is unknown. `list_planned_pages`
returns the canonical sitemap from `PagePlan`. `read_page` returns
existing Markdown from disk. `write_page` persists content through the
Markdown emitter rather than through ad hoc file writes.

The design is intentionally narrow. The agent cannot dump the whole
repository. It cannot run shell commands. It cannot bypass the emitter’s
write path. Observation tools outnumber mutation tools four to one. That
ratio is a teaching device: most of an honest documentation agent’s work
is reading structured truth, not spraying text into files.

One awkward edge is worth stating plainly. `read_page` returns raw
Markdown on success and JSON on error. A future cleanup could unify those
shapes. For now, the unevenness reminds you that tool ergonomics are part
of agent quality.

### 5.4.1 Job-scoped state, not global functions

```python
class DocumentationToolset:
    """Stateful tool bag bound to one documentation job."""

    def __init__(
        self,
        *,
        api_model: ApiModel,
        page_plan: PagePlan,
        markdown_dir: Path,
        emitter: IMarkdownEmitter,
    ) -> None:
        self._api_model = api_model
        self._page_plan = page_plan
        self._markdown_dir = markdown_dir
        self._emitter = emitter
```

Four objects, four reasons:

- `api_model` is parser truth for this source root.
- `page_plan` is the sitemap the validator will check.
- `markdown_dir` is the only tree `read_page` may read.
- `emitter` is the only writer `write_page` may use.

There is no handle to the original source tree. A model that asks
`get_symbol` for `calculator/ops.py` as if it were a path should get a
not-found error. Qualified names are not file paths. The toolset will
not quietly `open()` a `.py` file for you.

Because the bag is job-scoped, two concurrent jobs (if you ever run them)
must not share a toolset. The facade already constructs a new bag per
`write_site` / `repair_site` call.

### 5.4.2 The published catalog

```python
def as_langchain_tools(self) -> list[Any]:
    """Return LangChain StructuredTool / @tool callables."""
    from langchain_core.tools import StructuredTool

    return [
        StructuredTool.from_function(
            func=self.list_modules,
            name="list_modules",
            description="List modules/namespaces in the API model.",
        ),
        StructuredTool.from_function(
            func=self.get_symbol,
            name="get_symbol",
            description=(
                "Get JSON details for a module or type by qualified name."
            ),
        ),
        StructuredTool.from_function(
            func=self.list_planned_pages,
            name="list_planned_pages",
            description="List planned Markdown pages to write.",
        ),
        StructuredTool.from_function(
            func=self.read_page,
            name="read_page",
            description="Read an existing Markdown page by relative path.",
        ),
        StructuredTool.from_function(
            func=self.write_page,
            name="write_page",
            description=(
                "Write Markdown content to a relative path under the docs folder."
            ),
        ),
    ]
```

Descriptions are short. They do not include examples. They do not say
“always call this first.” Ordering belongs in the user instruction.
Descriptions answer “what is this verb?” If you put “DO NOT write until
you have listed pages” inside `write_page`’s description, you have hidden
policy in a schema the model may skip reading. Put policy in
`DOC_WRITER_SYSTEM_PROMPT` and `build_write_instruction`.

The following subsections invent JSON **returns** that match the real
code paths and the real Pydantic field names on `ApiModel` /
`ApiModule` / `ApiType` / `ApiFunction` / `ApiParameter` / `ApiProperty`
and `PlannedPage`. They are teaching payloads for `samples/python_toy`,
not captured production logs.

### 5.4.3 `list_modules` — compact inventory

Implementation:

```python
def list_modules(self) -> str:
    payload = [
        {
            "qualified_name": module.qualified_name,
            "language": module.language.value,
            "type_count": len(module.types),
            "function_count": len(module.functions),
        }
        for module in self._api_model.modules
    ]
    return json.dumps(payload, indent=2)
```

Notice what is absent: no method lists, no docstrings, no source paths.
This tool is a table of contents. Fetching details is `get_symbol`’s job.
If `list_modules` dumped every nested type, you would recreate the
context bomb on the first call.

Invented return for a `python_toy`-shaped `ApiModel` that contains the
package module and the `ops` module:

```json
[
  {
    "qualified_name": "calculator",
    "language": "python",
    "type_count": 0,
    "function_count": 0
  },
  {
    "qualified_name": "calculator.ops",
    "language": "python",
    "type_count": 1,
    "function_count": 2
  }
]
```

`language` is the enum value `"python"`, not `"Python"`, because the code
uses `module.language.value`. `type_count` of 1 is the `Calculator`
class. `function_count` of 2 is `add` and `divide`. The `__init__`
re-exports are not necessarily extra functions; parsers record what they
see in each file. The agent’s job is to trust this inventory, not to
“remember” that `__all__` listed three names and invent a fourth.

A C# plus Python mixed job might look like this invented list:

```json
[
  {
    "qualified_name": "calculator.ops",
    "language": "python",
    "type_count": 1,
    "function_count": 2
  },
  {
    "qualified_name": "LightDocBot.Samples.CSharp",
    "language": "csharp",
    "type_count": 2,
    "function_count": 0
  }
]
```

`Language.CSHARP` serializes as `"csharp"`. Page paths will use that
value as a folder name (`csharp/index.md`) because `PagePlanner` builds
`f"{language.value}/index.md"`. The agent should not write
`CSharp/index.md` and hope MDWeb is case-insensitive.

### 5.4.4 `get_symbol` — module or type, else error

Implementation:

```python
def get_symbol(self, qualified_name: str) -> str:
    module = self._api_model.find_module(qualified_name)
    if module is not None:
        return module.model_dump_json(indent=2)
    api_type = self._api_model.find_type(qualified_name)
    if api_type is not None:
        return api_type.model_dump_json(indent=2)
    return json.dumps({"error": f"Symbol not found: {qualified_name}"})
```

Lookup order is module first, then type. `ApiModel.find_module` matches
`ApiModule.qualified_name`. `find_type` walks every module’s `types`.
There is no `find_function`. Free functions are reached by fetching their
module. If the agent calls `get_symbol("calculator.ops.add")` it should
receive the error object, then fetch `calculator.ops` instead. That is a
teachable limitation. You might add a function lookup later; until then,
the prompt should not pretend the tool can fetch anything.

#### Module payload

Invented `get_symbol("calculator.ops")` matching `ApiModule` fields
(`name`, `language`, `qualified_name`, `doc`, `source_path`, `types`,
`functions`) and nested `ApiType` / `ApiFunction` / `ApiParameter` /
`ApiProperty` fields:

```json
{
  "name": "ops",
  "language": "python",
  "qualified_name": "calculator.ops",
  "doc": "Arithmetic helpers for the Python toy sample.",
  "source_path": "samples/python_toy/calculator/ops.py",
  "types": [
    {
      "name": "Calculator",
      "kind": "class",
      "qualified_name": "calculator.ops.Calculator",
      "doc": "Stateful calculator that tracks the last result.",
      "bases": [],
      "methods": [
        {
          "name": "__init__",
          "kind": "constructor",
          "parameters": [
            {
              "name": "self",
              "type_name": null,
              "default_value": null,
              "is_optional": false,
              "doc": null
            },
            {
              "name": "initial",
              "type_name": "float",
              "default_value": "0.0",
              "is_optional": true,
              "doc": null
            }
          ],
          "return_type": null,
          "doc": null,
          "is_static": false,
          "is_async": false,
          "visibility": "public",
          "signature": "def __init__(self, initial: float = 0.0) -> None",
          "line_number": 25,
          "source_path": "samples/python_toy/calculator/ops.py"
        },
        {
          "name": "add",
          "kind": "method",
          "parameters": [
            {
              "name": "self",
              "type_name": null,
              "default_value": null,
              "is_optional": false,
              "doc": null
            },
            {
              "name": "amount",
              "type_name": "float",
              "default_value": null,
              "is_optional": false,
              "doc": null
            }
          ],
          "return_type": "float",
          "doc": "Add *amount* to the accumulator and return the new value.",
          "is_static": false,
          "is_async": false,
          "visibility": "public",
          "signature": "def add(self, amount: float) -> float",
          "line_number": 33,
          "source_path": "samples/python_toy/calculator/ops.py"
        },
        {
          "name": "reset",
          "kind": "method",
          "parameters": [
            {
              "name": "self",
              "type_name": null,
              "default_value": null,
              "is_optional": false,
              "doc": null
            }
          ],
          "return_type": "None",
          "doc": "Reset the accumulator to zero.",
          "is_static": false,
          "is_async": false,
          "visibility": "public",
          "signature": "def reset(self) -> None",
          "line_number": 38,
          "source_path": "samples/python_toy/calculator/ops.py"
        }
      ],
      "properties": [
        {
          "name": "value",
          "type_name": "float",
          "kind": "property",
          "doc": "Current accumulator value.",
          "is_static": false,
          "is_readonly": true,
          "visibility": "public",
          "line_number": 29
        }
      ],
      "visibility": "public",
      "source_path": "samples/python_toy/calculator/ops.py",
      "line_number": 22
    }
  ],
  "functions": [
    {
      "name": "add",
      "kind": "function",
      "parameters": [
        {
          "name": "left",
          "type_name": "float",
          "default_value": null,
          "is_optional": false,
          "doc": null
        },
        {
          "name": "right",
          "type_name": "float",
          "default_value": null,
          "is_optional": false,
          "doc": null
        }
      ],
      "return_type": "float",
      "doc": "Return the sum of two numbers.",
      "is_static": false,
      "is_async": false,
      "visibility": "public",
      "signature": "def add(left: float, right: float) -> float",
      "line_number": 6,
      "source_path": "samples/python_toy/calculator/ops.py"
    },
    {
      "name": "divide",
      "kind": "function",
      "parameters": [
        {
          "name": "numerator",
          "type_name": "float",
          "default_value": null,
          "is_optional": false,
          "doc": null
        },
        {
          "name": "denominator",
          "type_name": "float",
          "default_value": null,
          "is_optional": false,
          "doc": null
        }
      ],
      "return_type": "float",
      "doc": "Divide *numerator* by *denominator*.",
      "is_static": false,
      "is_async": false,
      "visibility": "public",
      "signature": "def divide(numerator: float, denominator: float) -> float",
      "line_number": 11,
      "source_path": "samples/python_toy/calculator/ops.py"
    }
  ]
}
```

That payload is already large. Nested types duplicate what
`get_symbol("calculator.ops.Calculator")` would return. Compact mode
knows this and slims modules before dumping: it copies the module, keeps
only the first eight methods and eight properties on each type, then
truncates characters. Deep mode’s `get_symbol` does **not** slim. A deep
agent that fetches every module in a real codebase will drown. The
beginner lesson: on-demand is only cheaper if the agent does not demand
everything.

#### Type payload

Invented `get_symbol("calculator.ops.Calculator")` — same `ApiType`
shape, without wrapping it in a module:

```json
{
  "name": "Calculator",
  "kind": "class",
  "qualified_name": "calculator.ops.Calculator",
  "doc": "Stateful calculator that tracks the last result.",
  "bases": [],
  "methods": [
    {
      "name": "add",
      "kind": "method",
      "parameters": [
        {
          "name": "self",
          "type_name": null,
          "default_value": null,
          "is_optional": false,
          "doc": null
        },
        {
          "name": "amount",
          "type_name": "float",
          "default_value": null,
          "is_optional": false,
          "doc": null
        }
      ],
      "return_type": "float",
      "doc": "Add *amount* to the accumulator and return the new value.",
      "is_static": false,
      "is_async": false,
      "visibility": "public",
      "signature": "def add(self, amount: float) -> float",
      "line_number": 33,
      "source_path": "samples/python_toy/calculator/ops.py"
    },
    {
      "name": "reset",
      "kind": "method",
      "parameters": [
        {
          "name": "self",
          "type_name": null,
          "default_value": null,
          "is_optional": false,
          "doc": null
        }
      ],
      "return_type": "None",
      "doc": "Reset the accumulator to zero.",
      "is_static": false,
      "is_async": false,
      "visibility": "public",
      "signature": "def reset(self) -> None",
      "line_number": 38,
      "source_path": "samples/python_toy/calculator/ops.py"
    }
  ],
  "properties": [
    {
      "name": "value",
      "type_name": "float",
      "kind": "property",
      "doc": "Current accumulator value.",
      "is_static": false,
      "is_readonly": true,
      "visibility": "public",
      "line_number": 29
    }
  ],
  "visibility": "public",
  "source_path": "samples/python_toy/calculator/ops.py",
  "line_number": 22
}
```

`kind` is `"class"` because `SymbolKind.CLASS` has that value. A C#
interface would be `"interface"`; a C++ struct would be `"struct"`. The
writer must copy the kind into Markdown if it mentions kind at all. The
deterministic emitter already prints `**Kind:** \`class\``. Enrichment
should not “improve” that into “object-oriented widget.”

#### Error payload

Invented `get_symbol("QuantumCalculator")`:

```json
{
  "error": "Symbol not found: QuantumCalculator"
}
```

The string is interpolated from the argument: `f"Symbol not found: {qualified_name}"`.
The model is supposed to treat this as a stop sign, not as a creative
prompt. Your evaluation of a deep model should include this case. If it
responds by writing a `QuantumCalculator.md` page, the model is unsafe
for this product regardless of how pretty the prose is.

### 5.4.5 `list_planned_pages` — the sitemap the validator will use

Implementation:

```python
def list_planned_pages(self) -> str:
    payload = [
        {
            "page_id": page.page_id,
            "kind": page.kind.value,
            "title": page.title,
            "relative_path": page.relative_path,
            "module_qualified_name": page.module_qualified_name,
            "type_qualified_name": page.type_qualified_name,
            "outline": page.outline,
        }
        for page in self._page_plan.pages
    ]
    return json.dumps(payload, indent=2)
```

Fields that exist on `PlannedPage` but are **not** in the tool return:
`order`, `language`, `symbol_refs`. The agent does not receive the
integer sort key. It does receive `outline`, which compact and deep
writers are supposed to enrich inside, not replace. If you add `order` to
the payload later, the agent can keep front matter aligned without
reading the file. Until then, `read_page` is how it sees `order: 3`.

Invented return for a four-page `python_toy` plan, matching
`PagePlanner`’s id and path patterns:

```json
[
  {
    "page_id": "index",
    "kind": "index",
    "title": "python_toy API Reference",
    "relative_path": "index.md",
    "module_qualified_name": null,
    "type_qualified_name": null,
    "outline": ["Overview", "Languages", "Modules"]
  },
  {
    "page_id": "lang:python",
    "kind": "language",
    "title": "Python API",
    "relative_path": "python/index.md",
    "module_qualified_name": null,
    "type_qualified_name": null,
    "outline": []
  },
  {
    "page_id": "module:calculator.ops",
    "kind": "module",
    "title": "ops",
    "relative_path": "python/calculator.ops/index.md",
    "module_qualified_name": "calculator.ops",
    "type_qualified_name": null,
    "outline": ["Types", "Functions"]
  },
  {
    "page_id": "type:calculator.ops.Calculator",
    "kind": "type",
    "title": "Calculator",
    "relative_path": "python/calculator.ops/types/Calculator.md",
    "module_qualified_name": "calculator.ops",
    "type_qualified_name": "calculator.ops.Calculator",
    "outline": ["Summary", "Properties", "Members"]
  }
]
```

`kind` values are `index`, `language`, `module`, `type` — the
`PageKind` enum. Paths use `_safe_slug` on the qualified name, which
replaces `::` and slashes with dots. `calculator.ops` therefore becomes
the folder `python/calculator.ops/`. The agent must `write_page` with
those exact relative paths. A “prettier” path such as
`python/calculator/ops.md` will fail validation as a missing planned
file and may leave an unplanned extra file on disk.

The write instruction says to start with `index.md`. The tool result
already lists that page first because the planner appends index, then
languages, then modules, then types. A model that writes types first is
not following the ticket.

### 5.4.6 `read_page` — Markdown on success, JSON on error

Implementation:

```python
def read_page(self, relative_path: str) -> str:
    path = self._markdown_dir / relative_path
    if not path.is_file():
        return json.dumps({"error": f"Page not found: {relative_path}"})
    return path.read_text(encoding="utf-8")
```

Successful invented return for the deterministic baseline of the type
page (shape from `MarkdownSiteBuilder._format_type` plus front matter):

```markdown
---
title: Calculator
order: 3
---

# Calculator

**Kind:** `class`
**Qualified name:** `calculator.ops.Calculator`

Stateful calculator that tracks the last result.

## Properties

- `value`: `float` — Current accumulator value.

## Members

### `add`

```text
def add(self, amount: float) -> float
```

Add *amount* to the accumulator and return the new value.

**Parameters**

| Name | Type | Default |
|---|---|---|
| `self` | `` | `` |
| `amount` | `float` | `` |

**Returns:** `float`

### `reset`

```text
def reset(self) -> None
```

Reset the accumulator to zero.

**Parameters**

| Name | Type | Default |
|---|---|---|
| `self` | `` | `` |
```

The agent is supposed to *improve* this, not throw away the signature
tables. Compact’s system prompt says “Keep the YAML front matter (title,
order) unchanged.” Deep’s system prompt says to keep front matter with
`title` and `order` and to preserve accurate signatures.

Error invented return:

```json
{
  "error": "Page not found: python/missing.md"
}
```

The awkward edge: success is not JSON. A naive agent that always
`json.loads` tool output will crash on success and succeed on error.
When you design tools, pick one envelope. A unified teaching shape would
be `{"ok": true, "markdown": "..."}` versus `{"ok": false, "error": "..."}`.
LightDocBot does not yet do that. Call it out in code review if you
fork.

`read_page` also does not check for `..` escape in this implementation.
It joins `self._markdown_dir / relative_path`. A hostile model could try
`relative_path="../secrets.txt"`. The emitter’s `write_page` similarly
joins paths. Hardening path confinement is a real exercise distinct from
the review-tool exercise in 5.9. Mentioning it here keeps beginners from
worshipping the five tools as a complete security model. They are a
narrow *product* model.

### 5.4.7 `write_page` — the only mutation

Implementation:

```python
def write_page(self, relative_path: str, content: str) -> str:
    path = self._emitter.write_page(self._markdown_dir, relative_path, content)
    return json.dumps({"ok": True, "path": str(path)})
```

`MarkdownSiteBuilder.write_page` creates parent directories and writes
UTF-8 text:

```python
def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path:
    target = output_dir / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target
```

Invented success return:

```json
{
  "ok": true,
  "path": "docs_out/markdown/python/calculator.ops/types/Calculator.md"
}
```

`ok` is JSON `true` because `json.dumps` serializes Python `True` that
way. The path is whatever `Path.__str__` produced on that OS. The agent
should not parse the path to decide the next relative_path; it should
keep using plan paths from `list_planned_pages`.

There is no `{ok: false}` branch in this method. Failures raise and
bubble into the harness exception path, which for writes becomes “deep
invoke failed → compact.” That is coarse: one bad write can abandon the
deep session even if three pages already improved. Compact then
re-enriches from whatever mix of deep writes and old baseline remains,
page by page. Understanding that mix is part of operating deep mode.

Invented complete Markdown argument the agent should pass as `content`
(teaching snippet, not a captured model output):

```markdown
---
title: Calculator
order: 3
---

# Calculator

`Calculator` is the stateful helper in `calculator.ops`. It keeps an
accumulator so callers can apply `add` repeatedly without threading a
running total through every call.

**Kind:** `class`
**Qualified name:** `calculator.ops.Calculator`

See the module page for the free functions [`add`](../index.md) and
[`divide`](../index.md).

## Summary

Construct with an optional `initial` value. Read `value` for the current
accumulator. Call `reset` to return to zero.

## Properties

- `value`: `float` — Current accumulator value.

## Members

### `add`

```text
def add(self, amount: float) -> float
```

Add *amount* to the accumulator and return the new value.

**Parameters**

| Name | Type | Default |
|---|---|---|
| `self` | `` | `` |
| `amount` | `float` | `` |

**Returns:** `float`

### `reset`

```text
def reset(self) -> None
```

Reset the accumulator to zero.

**Parameters**

| Name | Type | Default |
|---|---|---|
| `self` | `` | `` |
```

Relative links stay inside the site. Front matter is intact. Signatures
match the `ApiType` dump. No `multiply` method appears. That is what
“do not invent APIs” looks like when it is working.

### 5.4.8 Observation versus mutation, counted

| Tool | Reads | Writes | Typical payload size |
|---|---|---|---|
| `list_modules` | `ApiModel.modules` | no | small |
| `get_symbol` | one module or type | no | large |
| `list_planned_pages` | `PagePlan.pages` | no | medium |
| `read_page` | one Markdown file | no | medium |
| `write_page` | no | one Markdown file | tiny JSON ack |

Four to one is not a law of nature. It is a warning. If your own agent’s
tool list is `search`, `browse`, `execute`, `email`, `commit`, `deploy`,
you have built an intern with production credentials. Start with reads.
Add one write. Measure. Then consider a second write, such as “write
image alt text,” still through a port.

### 5.4.9 A disciplined tool walk for `python_toy`

The following walk is invented but consistent with the instruction
text in `build_write_instruction`.

1. `list_planned_pages()` → four paths.
2. `read_page("index.md")` → baseline index, including links the emitter
   already laid down.
3. `list_modules()` → see `calculator.ops` with 1 type and 2 functions.
4. `get_symbol("calculator.ops")` → facts for the module page.
5. `write_page("python/calculator.ops/index.md", ...)`
6. `get_symbol("calculator.ops.Calculator")` → facts for the type page.
7. `write_page("python/calculator.ops/types/Calculator.md", ...)`
8. `write_page("python/index.md", ...)` language index linking to the
   module.
9. `write_page("index.md", ...)` root index last, now that children
   exist — or first, as the prompt asked. The prompt asked for first.
   Real models disagree. Either order is valid if all four writes happen.

A sloppy walk:

1. `get_symbol("Calculator")` → error JSON.
2. `write_page("Calculator.md", "# Calculator\n\nHas multiply.\n")` →
   unplanned path, invented method, missing front matter.
3. Stop.

Validation then reports missing planned files and missing headings on
some paths. Repair may or may not recover. The sloppy walk is why deep
mode is not the default.

### 5.4.10 What the agent cannot do, as a checklist

- Cannot dump the whole `ApiModel` in one call. There is no
  `dump_api_model` tool.
- Cannot list source files. There is no `list_files`.
- Cannot run tests, formatters, or git.
- Cannot call MDWeb.
- Cannot change `WriterMode`.
- Cannot re-enter `DocumentationOrchestrator`.
- Cannot write HTML.
- Cannot delete pages. `write_page` overwrites; it does not unlink. Extra
  unplanned files, if created, stay until something else cleans them.

Every “cannot” is a product decision. If you add `delete_page`, you must
also decide whether the plan or the agent owns the sitemap. LightDocBot
lets the plan own it.

## 5.5 Prompt contracts for write and repair passes

`DOC_WRITER_SYSTEM_PROMPT` demands YAML front matter, relative Markdown
links, accurate signatures, and no invented APIs. The write instruction
tells the agent to work page by page, starting from indexes and moving
toward types. The repair instruction lists validation errors and tells
the agent to fix only what is broken by reading and rewriting pages.

These prompts are contracts, not poetry. They assume the deterministic
baseline already exists. They assume tools are the only legitimate source
of symbol facts. They assume validation errors are specific enough to
act on. If your validator says only “site is bad,” no repair prompt can
save you. If your validator names missing files, missing headings,
missing front matter, and broken relative links, a repair agent has a
chance.

### 5.5.1 The deep system prompt, annotated

Full text from `application/agents/prompts.py`:

```text
You are LightDocBot's API reference author.

Your job is to improve Markdown API documentation pages for MDWeb.

Rules:
1. Keep YAML front matter with `title` and `order` at the top of every page.
2. Do not invent APIs. Only document symbols provided by the tools.
3. Prefer clear, concise technical prose. Explain purpose, parameters, and returns.
4. Use relative `.md` links for internal navigation.
5. Preserve accurate signatures from the structured API model.
6. When asked to repair validation issues, fix only what is broken.

You have tools to inspect the API model and read/write Markdown pages.
Work page by page until the planned pages are complete.
```

Line by line, as a contract:

**“You are LightDocBot's API reference author.”** Identity. Not “you are
a senior engineer.” Not “you are MDWeb.” Authorship of reference pages
is the role. Tone follows from role without a paragraph about delight.

**“Your job is to improve Markdown API documentation pages for MDWeb.”**
Outcome and format. Improve, not create from an empty tree — the
baseline is already there. Markdown, not HTML. MDWeb is the consumer of
front matter conventions (`title`, `order`).

**Rule 1 — front matter.** Validators look for YAML with a title.
MDWeb uses `order` for sorting. Compact mode even regex-restores front
matter if the model drops it. Deep mode does not have that safety net
inside `write_page`; the tool will happily persist a page with no `---`.
The rule exists because the write path will not save you.

**Rule 2 — no invented APIs.** The only legitimate symbols are those
tools return. `list_modules` and `get_symbol` are the inventory.
`read_page` may show baseline signatures that originally came from the
same inventory. Inventing `multiply` violates this rule even if the
prose is excellent.

**Rule 3 — prose quality.** This is the one aesthetic sentence. It tells
the model what to add *beyond* the baseline tables: purpose, parameters,
returns. It does not ask for humor, emojis, or a blog intro.

**Rule 4 — relative `.md` links.** MDWeb and the Markdown validator
resolve relative links. Absolute `https://example.com` links to your
intranet will not help a static site. The validator ignores HTTP and
mailto on purpose; internal navigation must still be relative `.md`.

**Rule 5 — signatures.** Copy `signature` fields from `ApiFunction`. Do
not “clean up” `def add(self, amount: float) -> float` into
`add(amount)`. Callers of the API live in Python, C#, or C++. The
reference should look like those languages.

**Rule 6 — repair discipline.** Repair is not a second chance to rewrite
the book. If validation says `index.md` is missing a heading, do not
also restyle every type page. Scope control keeps token use and diff
size down.

**“You have tools…”** Capability reminder so the model does not try to
recall the whole API from weights. **“Work page by page until the
planned pages are complete.”** Termination condition. Without it, some
models write one page and chat about the rest.

### 5.5.2 The compact system prompt, annotated

```text
You write short API reference Markdown for MDWeb.
Keep the YAML front matter (title, order) unchanged.
Do not invent APIs. Keep signatures accurate.
Reply with the full Markdown page only — no preamble.
```

Differences that matter:

- No mention of tools. Compact has none.
- “Unchanged” front matter is stronger than deep’s “keep front matter.”
  Compact Python will restore missing front matter anyway, but “unchanged”
  tries to stop title drift (`title: Fake` in the unit-test fake model
  is exactly the failure this sentence fights).
- “Full Markdown page only — no preamble.” Compact’s `_normalize_output`
  must parse a document, not a chatty “Sure, here is an improved page.”
  Deep harnesses often strip chatter themselves; compact does a little
  fence stripping and then expects a heading.

### 5.5.3 Write instruction, annotated

```python
def build_write_instruction(
    *,
    project_name: str,
    page_count: int,
    markdown_dir: str,
) -> str:
    return (
        f"Write API reference Markdown for project '{project_name}'.\n"
        f"There are {page_count} planned pages under {markdown_dir}.\n"
        "Use list_planned_pages, then for each page call get_symbol / list_modules "
        "as needed and write_page with complete Markdown including front matter.\n"
        "Start with index.md, then language indexes, modules, and types."
    )
```

Invented expansion for the toy:

```text
Write API reference Markdown for project 'python_toy'.
There are 4 planned pages under /tmp/docs_out/markdown.
Use list_planned_pages, then for each page call get_symbol / list_modules as needed and write_page with complete Markdown including front matter.
Start with index.md, then language indexes, modules, and types.
```

**Project name** comes from `api_model.project_name`, which the job
request or CLI supplied. It is for titles and orientation, not for
filesystem writes.

**Page count** lets the model know when it is done. Four is small. A
real repository might say 200. A model that cannot count to 200 tool
rounds is a model that should not be in deep mode; compact will still
walk all 200 in Python.

**Directory** is informational. `write_page` already joins with the
bound `markdown_dir`. A model that passes absolute paths as
`relative_path` will create a mess. The instruction does not currently
say “relative paths only.” You could add that sentence. It would be a
better contract.

**Tool order** is explicit: list pages, then fetch symbols as needed,
then write. **Page order** is explicit: index, language, module, type.
These are the two places LightDocBot puts procedure *inside* the writer
ticket without putting it inside the LangGraph.

### 5.5.4 Repair instruction, annotated

```python
def build_repair_instruction(errors: list[str]) -> str:
    joined = "\n".join(f"- {error}" for error in errors)
    return (
        "Validation found issues in the Markdown site. "
        "Fix them using read_page and write_page.\n"
        f"Issues:\n{joined}"
    )
```

Invented expansion using messages in the spirit of
`MarkdownSiteValidator` (missing files, empty files, front matter,
headings, relative links):

```text
Validation found issues in the Markdown site. Fix them using read_page and write_page.
Issues:
- Missing planned page: python/calculator.ops/types/Calculator.md
- Page index.md is missing YAML front matter title
- Broken relative link in python/index.md: ./nope.md
- Page python/calculator.ops/index.md has no Markdown heading
```

The instruction names `read_page` and `write_page` but not `get_symbol`.
Repair is often about site shape, not about rediscovering APIs. If a
heading is missing, read the page, add `# ops`, write it back. If a
planned file is missing, the agent may still need `get_symbol` even
though the repair text did not mention it. That is a prompt gap you
could close: “If a planned page is missing, fetch symbols and write a
complete page.”

`repair_site` does not call this builder when `errors` is empty; it
returns immediately. Compact repair ignores the error strings entirely
and instead re-emits the baseline and re-enriches. Deep repair is the
path that actually feeds the list into a model.

### 5.5.5 Why validator specificity is part of the prompt contract

A prompt cannot fix an error it cannot see. Compare two validators.

Useless:

```text
Issues:
- site is bad
```

Actionable:

```text
Issues:
- Missing planned page: python/calculator.ops/types/Calculator.md
- Broken relative link in python/index.md: ./nope.md
```

The second list tells the agent which tool arguments to use. The first
list invites a full rewrite, which on a 4k window will overflow, and on
a large window may churn every file.

When you write a validator for your own agent, phrase errors as
imperative tickets: path, defect, sometimes the offending snippet. Then
the repair prompt can stay short.

### 5.5.6 Write versus repair, as two tickets on one handbook

Same system prompt. Different user messages. That is the whole pattern.

Write assumes empty ambition on top of a complete baseline: walk every
planned page. Repair assumes a mostly good site with named defects: read
and rewrite the broken ones. If you used the write instruction for
repair, the agent might redo all four (or four hundred) pages and
reintroduce errors. If you used the repair instruction for the first
write, the issues list would be empty and `repair_site` would no-op —
which is why first write is a different method.

### 5.5.7 Compact’s human prompt is also a contract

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

The page kind is in the ticket (`type: Calculator`). Symbol facts are in
a labeled section. Current Markdown is in another. The model is not
asked to call tools. `(none)` appears for pages where `_page_context`
returns an empty string, which happens when a type page’s qualified name
is missing from the lookup dict — a planner/parser mismatch. Showing
`(none)` is better than omitting the section. It tells you the compact
writer had no facts, so any specific method list in the completion is
suspicious.

Context construction, because it is part of the contract’s *input*:

```python
def _page_context(self, page, modules, types) -> str:
    limit = self._agent_settings.max_context_chars
    if page.kind is PageKind.TYPE and page.type_qualified_name:
        api_type = types.get(page.type_qualified_name)
        if api_type is not None:
            return self._truncate(api_type.model_dump_json(indent=2), limit)
    if page.kind is PageKind.MODULE and page.module_qualified_name:
        module = modules.get(page.module_qualified_name)
        if module is not None:
            slim = module.model_copy(deep=True)
            for api_type in slim.types:
                api_type.methods = api_type.methods[:8]
                api_type.properties = api_type.properties[:8]
            return self._truncate(slim.model_dump_json(indent=2), limit)
    # language: names only; index: language + qualified_name bullets
```

Compact is willing to drop method 9 onward on a huge type to save the
page. Deep’s `get_symbol` is not. Different contracts, same `ApiType`.

## 5.6 Context pressure on small local models

Deep mode failed on small Qwen-class local setups for ordinary physical
reasons. Tool schemas consume context. The system prompt consumes
context. Each tool call adds history. A generous `get_symbol` payload
can push a four-thousand-token window into overflow before a single
finished page is written. Errors that mention inputs still not fitting
after recovery are not mysterious; they are the bill for an oversized
harness.

Compact mode survives those hosts because it never pays the tool tax and
because it truncates facts deliberately. `max_tokens` on the completion
side also matters, but it cannot fix an input overflow. Thinking-model
empty content is a separate local hazard handled by `disable_thinking`
and response parsing, and it can empty deep and compact alike if ignored.

The teaching moral is blunt. Match harness weight to model strength. Do
not let a README imply that “agentic” always means “better.”

### 5.6.1 The 0.8B / 4k setup this section assumes

Picture a laptop-class local server:

- A roughly 0.8B-parameter instruction model (Qwen-class GGUF, running
  in llama.cpp).
- `n_ctx = 4096` tokens. That is the whole house: input plus output.
- LightDocBot `llm.max_tokens: 512` from `config/default.yaml`.
- `llm.temperature: 0.2`.
- `agent.writer_mode: deep` — the mistake we are about to measure.
- `agent.max_context_chars: 3500` — relevant only if you fall back to
  compact.

0.8B is not an insult. It is a real local-first choice: it loads, it
answers short prompts, it can enrich a truncated type page. It cannot
be a project manager with five tools and a growing binder of JSON.

### 5.6.2 What the 4096 tokens must hold

llama.cpp will not let the prompt tokens plus the reserved completion
tokens exceed `n_ctx`. LightDocBot asks the server for up to 512 new
tokens. So the **input budget** is:

```text
input_budget = n_ctx - max_tokens
             = 4096 - 512
             = 3584 tokens
```

If the serialized conversation plus tool schemas plus chat template is
larger than 3584 tokens, the request fails before a single new word of
Markdown is generated. Raising `max_tokens` makes this *worse*, because
you reserve more of the house for the answer and leave less for the
question. Lowering `max_tokens` to 128 frees 384 input tokens but may
truncate a page mid-table. Compact’s default 512 is a compromise for
short pages, not a deep-loop setting.

### 5.6.3 A character heuristic, then a worked table

Teaching heuristic:

```text
tokens ≈ ceil(characters / 4)
```

Apply it to pieces you can count from this repository.

**System prompt.** `DOC_WRITER_SYSTEM_PROMPT` is about 780 characters
including newlines (count it in your editor; the number will move if
the string moves). `780 / 4 ≈ 195` tokens. Call it **200 tokens** after
role wrappers.

**Compact system prompt.** `_COMPACT_SYSTEM` is about 220 characters.
`220 / 4 ≈ 55` tokens. Call it **70 tokens** with wrappers. Already you
see why compact starts lighter.

**Write instruction** for `python_toy` with a long absolute
`markdown_dir` — about 320 characters. **80 tokens**.

**Tool schemas.** Five `StructuredTool` entries become a JSON Schema
block in the chat template. A tight estimate for these five (short
descriptions, few properties) is 150–250 tokens each including names
and scaffolding. Use **200 × 5 = 1000 tokens** as a planning number.
Verbose templates that wrap tools in XML can exceed that. You will not
know until you log prompt tokens from the server.

**Chat template / special tokens.** Role markers, bos/eos, tool-call
grammar. Budget **100 tokens**.

Already, before any tool *result*:

```text
  200  system prompt
+1000  tool schemas
+ 100  template
+  80  user write instruction
-----
 1380  tokens of standing overhead
```

Remaining for conversation on a 3584 input budget:

```text
3584 - 1380 = 2204 tokens
```

2204 tokens is about 8800 characters of JSON and Markdown. That is
enough for one modest `list_planned_pages` plus one modest type dump,
not enough for a full module dump plus four written pages echoed back
through `read_page`.

### 5.6.4 Paying for the first tool result

Invented `list_planned_pages` JSON for four pages, pretty-printed, is
roughly 1,200–1,600 characters depending on outlines. Use 1,600
characters ≈ **400 tokens**. After the assistant’s tiny tool-call
message (~40 tokens) and the tool wrapper (~20):

```text
remaining = 2204 - 40 - 20 - 400 = 1744 tokens
```

Still breathing.

Now the agent calls `get_symbol("calculator.ops")`. The invented module
JSON in section 5.4 is on the order of 4,500–6,500 characters once you
include methods, parameters, and signatures. Use 6,000 characters ≈
**1500 tokens**.

```text
remaining = 1744 - 40 - 20 - 1500 = 184 tokens
```

One hundred eighty-four tokens left for the next thought, the next
tool call, and any Markdown the model wants to emit into `write_page`
arguments — except `write_page`’s `content` argument is *also* part of
the assistant message, which must fit in this remainder **plus** the
512-token generation budget depending on how the host counts streaming.

Practically, you are already dead. The next `get_symbol` for
`Calculator` duplicates nested data (~2,000+ characters) and overflows
the 3584 input budget. The server error looks like a hosting bug. It is
a budget bug.

### 5.6.5 Why pretty-printed JSON hurts

`list_modules` uses `json.dumps(payload, indent=2)`. `get_symbol` uses
`model_dump_json(indent=2)`. Indentation is for humans. Models do not
need it. Every extra space and newline is a character that becomes a
fraction of a token.

A teaching comparison on a tiny object:

```json
{
  "qualified_name": "calculator.ops",
  "language": "python",
  "type_count": 1,
  "function_count": 2
}
```

versus:

```json
{"qualified_name":"calculator.ops","language":"python","type_count":1,"function_count":2}
```

The indented form is almost twice the characters. Across a full
`ApiModule` dump, indent=2 can add thousands of characters. Compact
mode also dumps indented JSON, but it then `_truncate`s to 3500
**characters**, not tokens. `3500 / 4 ≈ 875` tokens of facts, plus a
capped draft of another 3500 characters ≈ 875 tokens, plus 70 of system
prompt:

```text
compact_input ≈ 70 + 875 + 875 + ~100 human instructions
              ≈ 1920 tokens
```

1920 < 3584. Compact fits the 4k house with room for a 512-token
completion. That is not an accident. `max_context_chars: 3500` was
chosen so two truncated blocks plus a short prompt stay inside small
windows. Deep mode has no equivalent cap on tool results.

### 5.6.6 History growth across four pages

Suppose, generously, you had a 16k window and deep mode actually ran.
History after writing four pages, if the model also `read_page`d each
baseline:

```text
standing overhead                         1380
list_planned_pages result                  400
list_modules result                        120
get_symbol module                         1500
get_symbol type                           900
read_page × 4  (say 800 tokens each)      3200
write_page arguments × 4 (say 900 each)   3600
tool acks and wrappers                     400
------------------------------------------------
                                         ~11500 tokens
```

On 16k with 512 reserved, input budget is 15872. This toy survives. A
fifth `get_symbol` on a larger module does not. A 200-page site cannot
keep every write in the same conversation without summarization, and
this repository’s writer does not summarize. That is another reason
compact iterates in Python.

### 5.6.7 Input overflow versus output truncation

Two different failures:

**Input overflow.** Prompt too large. No completion. Deep create/invoke
throws or the HTTP client raises. Facade falls back to compact.

**Output truncation.** Prompt fit, but `max_tokens=512` cut the Markdown
in the middle of a table. Compact’s `_normalize_output` may still accept
it if a heading exists. You get a short page. Deep’s `write_page` will
persist the stump. Validation might still pass. Readers see a half
method list.

Beginners blame “the 0.8B model is dumb” for both. Only the second is
about generation quality. The first is about furniture in a 4096-token
room.

### 5.6.8 Thinking-model empty content

A separate local hazard: Qwen-style thinking templates spend the
completion in `reasoning_content` and leave `content` empty. Compact
defends twice:

1. `OpenAiCompatibleProvider` can set `enable_thinking` false via
   `disable_thinking: true` in YAML.
2. `CompactPageWriter._message_text` falls back to
   `additional_kwargs["reasoning_content"]`.

Deep mode uses the same provider, so defense (1) still applies. Defense
(2) does not: there is no `_message_text` on the deep path. If thinking
is left on, the harness may see empty assistant content and no tool
calls. Invoke might “succeed.” Files stay at baseline. Then you think
deep mode did nothing useful, which is correct, but for a template
reason rather than a tool-tax reason.

`config/local.yaml` in this project sets `disable_thinking: true` for
that reason. Do not copy a cloud demo’s thinking-on default onto a 4k
local server.

### 5.6.9 Arithmetic you can redo on your machine

You do not need a tokenizer to get directionally right numbers:

```text
1. n_ctx from the llama.cpp server logs (example: 4096).
2. max_tokens from config/default.yaml (512).
3. input_budget = n_ctx - max_tokens.
4. Estimate standing overhead = 200 (system) + 200 * tool_count + 100 + user_chars/4.
5. For each expected tool result, characters/4.
6. If sum(results) > input_budget - overhead, do not select deep.
```

Worked once more with `tool_count = 5` and two `get_symbol` dumps of
6000 characters each:

```text
overhead = 200 + 1000 + 100 + 80 = 1380
results  = 400 (plan) + 1500 + 1500 = 3400
total    = 4780  >  3584  → overflow
```

Same dumps on compact, truncated to 3500 characters **once per page**,
never stacked: fits.

### 5.6.10 The moral, restated for people who will skip the math

A 0.8B model with 4k context can write a short page when Python truncates
the facts. It cannot hold a tool-using binder. LightDocBot’s default
`writer_mode: compact` is that sentence encoded as configuration.
Selecting deep on that host is not “trying the advanced feature.” It is
asking a small window to store a conversation it cannot store.

## 5.7 Fallback path: deep failure, compact enrichment, deterministic baseline

On the initial write path, deterministic emission always runs first. If
LLM use is disabled, the baseline is the product. If deep mode is
selected and agent creation or invocation fails, LightDocBot falls back
to compact enrichment. If compact enrichment fails or updates nothing
useful, the baseline remains on disk. The job can still continue to
validation and HTML.

Repair is slightly asymmetric. Compact repair re-emits the baseline and
enriches again. Deep repair asks the tool agent to fix listed issues
and, on failure, re-emits the deterministic baseline without a compact
fallback. That asymmetry is a seam you might tighten in your own fork.
The important architectural property is that a writer failure does not
erase structured truth already captured by parsers and planners.

### 5.7.1 The ladder as operators should memorize it

```text
                    write_site()
                         |
                         v
            emit_deterministic()  ---- always
                         |
            use_llm is False? --yes--> return False (baseline is the product)
                         |
                        no
                         |
            writer_mode compact? --yes--> CompactPageWriter
                         |                      |
                        no                    fail/skip
                         |                      v
                    _write_deep            keep baseline
                         |
          create agent fails ------> CompactPageWriter ----fail--> baseline
                         |
                    invoke fails --------> CompactPageWriter ----fail--> baseline
                         |
                      return True
```

The arrows toward the right are degradations. None of them delete
Markdown. `emit_deterministic` already wrote complete pages. Compact
overwrites a page only when normalization returns new text. Deep
overwrites only when the model calls `write_page`. Failure means “stop
trying to be clever,” not “empty the folder.”

### 5.7.2 Layer 0 — deterministic baseline

`MarkdownSiteBuilder.emit_deterministic` walks the plan and writes
front matter plus rendered signatures. This is the `--skip-llm` product.
It is also the substrate for both LLM modes. If you implement only one
writer in a clone of this project, implement this one.

For `python_toy`, layer 0 already has working links to `Calculator.md`
and parameter tables for `add` and `divide`. A manager who never starts
llama.cpp still gets a site. That is local-first as a product promise,
not as a slogan.

### 5.7.3 Layer 1 — compact enrichment

`_write_compact` catches exceptions around the whole `enrich_site` call,
logs a warning, and returns `False`. Inside `enrich_site`, per-page
exceptions skip that page and continue. Two granularities of failure:

- One page’s model call failed: other pages may still update; method
  returns `updated > 0` if any succeeded.
- The chat model cannot be created, or something else blows up outside
  the loop: keep baseline, return `False`.

Beginners should log `Compact writer skipped python/index.md (...)`
without panic. The file is still there from layer 0.

### 5.7.4 Layer 2 — deep, with compact underneath

`_write_deep` wraps create and invoke separately so a missing
`deepagents` package (after ReAct also fails, or if you later remove
that inner fallback) still attempts compact. A context overflow during
invoke does the same.

If compact then succeeds, operators selected deep but received compact
pages. The job result’s `used_llm` will be true if compact updated
pages. Nothing in the result currently says “deep failed over.” That
story lives in logs:

```text
Could not create deep agent (...); falling back to compact writer.
Deep LLM writer failed (...); falling back to compact writer.
```

If you need this in the API JSON, add a field. Until then, teach
operators to read logs before claiming deep mode “works on my 0.8B
server.”

### 5.7.5 Repair asymmetry, in code

Compact repair:

```python
if self._agent_settings.writer_mode is WriterMode.COMPACT:
    self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
    self._write_compact(api_model, page_plan, markdown_dir)
    return
```

It throws away LLM prose and rebuilds from parser truth, then enriches
again. That is harsh on carefully improved sentences, and kind to
broken front matter. Validation issues in this project are usually
structural (missing files, headings, links), which the baseline already
satisfies. Re-emitting is often enough even before compact runs.

Deep repair:

```python
try:
    agent = self._create_deep_agent(toolset)
    agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": build_repair_instruction(errors),
                }
            ]
        }
    )
except Exception as exc:
    logger.warning("LLM repair pass failed: %s", exc)
    self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
```

On failure it does **not** call `_write_compact`. It resets to
deterministic pages. Why might that have been written this way? Deep
repair is already a second chance after a deep write. If the tool agent
cannot fix named errors, another LLM strategy might wander. Baseline is
the known-good structural reset. The cost is lost compact-quality prose
that never gets a chance during deep-mode repair failure.

A tighter ladder you could implement in a fork:

```text
deep repair fails → compact repair (re-emit + enrich) → baseline
```

The current code skips the middle step on repair. Call it a seam, not a
mystery.

### 5.7.6 Pipeline retries versus writer fallbacks

`PipelineNodes.validate_markdown` may call `repair_site` while
`write_attempts <= max_write_retries` (default 2). That is a *graph-node*
retry wrapping the writer’s own ladder. Do not confuse them.

- Writer fallback: within one `write_site` or `repair_site` call, deep
  may become compact, or compact may become “keep files.”
- Pipeline retry: after validation errors, call `repair_site` again
  subject to `max_write_retries`.

A deep write that overflows, falls back to compact, updates pages, then
fails validation because of a broken link, may enter deep *repair* (same
`writer_mode`). Repair then might overflow again and reset to baseline,
undoing compact’s prose. That sequence is rare on `python_toy` and real
on an overloaded host. Logs are the explanation.

### 5.7.7 Degraded success is success

Finalize can still render HTML if you did not skip it, even when
validation errors remain. Job status may be `failed` while Markdown
exists. That is uncomfortable and honest. The fallback ladder’s job is
not to paint a green check. It is to leave artifacts that a human can
read while the status channel reports what went wrong.

When you build from scratch, decide the ladder on paper:

```text
What always runs?
What runs if the luxury harness is missing?
What runs if the model is too small?
What remains if every model call throws?
```

LightDocBot’s answers: deterministic emit; ReAct; compact; the files
from step one.

## 5.8 Separating the agent harness from the business pipeline

The LangGraph documentation pipeline remains the operating procedure:
scan, parse, plan, write, validate, render, finalize. DeepAgents, when
used, lives underneath the write and repair methods of
`DocumentationWriterAgent`. The orchestrator does not import DeepAgents.
Pipeline nodes do not register tools. This separation lets you reason
about job lifecycle without drowning in tool-call traces, and it lets
you reason about tool design without reopening the whole graph.

Copy that separation when you build from scratch. First make a pipeline
that works with `--skip-llm`. Then add compact enrichment. Only then add
a tool-using writer. Each step should leave a usable product behind.

### 5.8.1 Two graphs, two jobs

If DeepAgents or `create_react_agent` builds an inner graph, that graph’s
nodes are things like “model” and “tools.” The outer graph’s nodes are
`scan_tree`, `parse_symbols`, `build_api_model`, `plan_pages`,
`write_markdown`, `validate_markdown`, `render_html`, `finalize`.

Outer graph question: “Where are we in documenting this repository?”
Inner graph question: “Did the model just ask for `get_symbol`?”

If you flatten them into one StateGraph that sometimes parses C++ and
sometimes waits on a tool result, your state object becomes a junk
drawer: `api_model` next to `pending_tool_calls` next to `html_dir`.
LightDocBot keeps `PipelineState` about the job, not about the chat.

### 5.8.2 Who imports what

`application/pipeline/graph.py` imports `StateGraph` and `PipelineNodes`.
It does not import `deepagents`.

`application/pipeline/nodes.py` calls `self._writer.write_site` and
`self._writer.repair_site`. It does not know which writer mode exists.

`application/agents/doc_writer.py` imports `deepagents` **inside a
method**, guarded by `try`. Application code above the writer can stay
import-clean.

`application/agents/tools.py` imports `StructuredTool` inside
`as_langchain_tools`, also lazy. The tool methods themselves only need
`json`, `Path`, and core models.

This is not worship of lazy imports. It is how optional harnesses stay
optional. A unit test of the planner should not fail because DeepAgents
is missing.

### 5.8.3 The orchestrator facade versus the writer facade

`DocumentationOrchestrator.run` is the job facade: build nodes, compile
graph, invoke, return `DocJobResult`.

`DocumentationWriterAgent` is the writing facade: baseline, compact or
deep, fallbacks.

Two facades at two altitudes. CLI and FastAPI stop at the orchestrator.
The orchestrator’s pipeline stops at the writer. The writer is the first
place DeepAgents may appear. If you draw a box-and-arrow diagram for
onboarding, draw those two boxes, not a cloud labeled “the agent.”

### 5.8.4 Construction order for a greenfield clone

Write this sequence on the whiteboard before installing agent packages:

1. Parsers → `ApiModel` for `samples/python_toy`.
2. `PagePlanner` → four paths you can print.
3. `emit_deterministic` → open `index.md` in an editor.
4. Validator → empty error list on that folder.
5. MDWeb adapter → HTML optional.
6. Compact writer → isolated `SystemMessage` + `HumanMessage`.
7. Tools + deep harness → only when a large context host exists.
8. Fallbacks → wire 7 to 6 to 3.

If you start at step 7, you will demo well on a cloud key and fail on
the laptop that was the point of the project.

### 5.8.5 What fusion looks like when it goes wrong

Teaching anti-pattern:

```python
# Invented — do not add this to graph.py
graph.add_node("agent_loop", run_deep_agent_over_source_tree)
graph.set_entry_point("agent_loop")
```

Now scan/parse/plan are suggestions the model may ignore. Logging a job
becomes dumping a transcript. `--skip-llm` has no meaning. You cannot
test the C# parser without a model. You have built a chatbot with extra
steps, not a documentation system.

LightDocBot’s `write_markdown` node is the correct thickness:

```python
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

The node reports directories, attempt counts, and whether LLM enrichment
ran. It does not report tool-call ids. Those belong in writer logs if
you add them.

### 5.8.6 Harness swapping as a test of the split

Because the split is real, you can:

- Replace DeepAgents with only `create_react_agent` (already done on
  failure).
- Replace both with a stub that no-ops, leaving baseline.
- Replace compact’s `ChatOpenAI` with the fake in
  `tests/test_compact_writer.py`.

You cannot as easily replace the outer graph with a chatbot while
keeping parser tests green. That difficulty is a feature: the business
procedure is supposed to be sticky. The harness is supposed to be
slippery.

## 5.9 Exercise: design a read-only review tool

Design a tool named something like `review_page_gaps` that accepts a
relative path, reads the page, compares it against the planned outline
and symbol facts, and returns a JSON list of missing sections without
writing anything. Decide whether the deep agent should call it before
`write_page`. Decide how compact mode could reuse the same pure function
without tools. The exercise should push you to keep mutation explicit
and to treat review as a separable capability.

### 5.9.1 Spec, as a beginner should write it

Name: `review_page_gaps`

Arguments: `relative_path: str`

Returns: JSON string, always an object (avoid the `read_page` success/
error split).

Does not: call `write_page`, touch the emitter, talk to the LLM.

Does: load the planned page with that `relative_path`, load the file if
present, load symbol facts if the page names a module or type, compare
outline headings and a few symbol names to the Markdown text, list gaps.

Invented success shape:

```json
{
  "ok": true,
  "relative_path": "python/calculator.ops/types/Calculator.md",
  "page_id": "type:calculator.ops.Calculator",
  "kind": "type",
  "missing_headings": ["Summary"],
  "missing_symbols": ["reset"],
  "notes": [
    "Front matter title is present.",
    "Outline expected Summary, Properties, Members."
  ]
}
```

Invented missing-page shape:

```json
{
  "ok": false,
  "relative_path": "python/calculator.ops/types/Calculator.md",
  "error": "Page not found: python/calculator.ops/types/Calculator.md",
  "missing_headings": ["Summary", "Properties", "Members"],
  "missing_symbols": ["add", "reset", "value"]
}
```

Even on failure you can list what a complete page would need. That makes
the tool useful *before* the first write, not only after.

### 5.9.2 A pure function you can share with compact mode

Keep the brains off the LangChain wrapper. Compact mode has no tools; it
can still call a function.

```python
# Invented teaching snippet for your fork — not in the repo today.
from __future__ import annotations

import json
from pathlib import Path

from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.pages import PagePlan, PlannedPage


def review_page_gaps(
    *,
    relative_path: str,
    api_model: ApiModel,
    page_plan: PagePlan,
    markdown_dir: Path,
) -> str:
    planned = next(
        (p for p in page_plan.pages if p.relative_path == relative_path),
        None,
    )
    if planned is None:
        return json.dumps(
            {
                "ok": False,
                "relative_path": relative_path,
                "error": f"Not a planned page: {relative_path}",
                "missing_headings": [],
                "missing_symbols": [],
            }
        )

    path = markdown_dir / relative_path
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    headings_needed = list(planned.outline)
    missing_headings = [
        h for h in headings_needed if not _has_heading(text, h)
    ]
    missing_symbols = [
        name
        for name in _expected_symbol_names(planned, api_model)
        if name and name not in text
    ]
    return json.dumps(
        {
            "ok": path.is_file(),
            "relative_path": relative_path,
            "page_id": planned.page_id,
            "kind": planned.kind.value,
            "missing_headings": missing_headings,
            "missing_symbols": missing_symbols,
            "notes": [
                f"Outline expected {', '.join(headings_needed) or '(none)'}."
            ],
        },
        indent=2,
    )


def _has_heading(text: str, title: str) -> bool:
    needle = title.strip().lower()
    for line in text.splitlines():
        stripped = line.strip().lstrip("#").strip().lower()
        if stripped == needle:
            return True
    return False


def _expected_symbol_names(
    page: PlannedPage, api_model: ApiModel
) -> list[str]:
    if page.type_qualified_name:
        api_type = api_model.find_type(page.type_qualified_name)
        if api_type is None:
            return []
        names = [api_type.name]
        names.extend(m.name for m in api_type.methods)
        names.extend(p.name for p in api_type.properties)
        return names
    if page.module_qualified_name:
        module = api_model.find_module(page.module_qualified_name)
        if module is None:
            return []
        names = [module.name]
        names.extend(t.name for t in module.types)
        names.extend(f.name for f in module.functions)
        return names
    return []
```

The helpers are deliberately naive. `_has_heading` does not parse
Markdown properly. `missing_symbols` uses substring search, so `add`
matches `additional`. That sloppiness is acceptable in an exercise
about *where* review lives. In production you would parse headings and
match fenced signatures. Do not let the naive helpers become the
product’s validator; LightDocBot already has `IMarkdownValidator` for
site rules. This tool is a writer aid, not a second pipeline node.

### 5.9.3 Wrapping it as a sixth observation tool

```python
# Invented — add beside the other StructuredTool.from_function calls.
StructuredTool.from_function(
    func=self.review_page_gaps,
    name="review_page_gaps",
    description=(
        "Return JSON gaps (missing headings and symbol names) for a "
        "planned page. Read-only."
    ),
)
```

```python
def review_page_gaps(self, relative_path: str) -> str:
    return review_page_gaps(
        relative_path=relative_path,
        api_model=self._api_model,
        page_plan=self._page_plan,
        markdown_dir=self._markdown_dir,
    )
```

Observation tools would then outnumber mutation five to one. The new
tool still returns a string. It still cannot write. If the model calls
it and ignores the result, you have lost tokens (section 5.6) but not
corrupted files.

### 5.9.4 Should the deep agent call it before `write_page`?

Arguments for **yes**:

- The baseline already exists, so review has something to read.
- The model sees a punch list (`missing_headings: ["Summary"]`) and can
  write a complete page in one mutation.
- Repair tickets become tool-backed, not only validator strings.

Arguments for **no**:

- Extra tool results inflate the 4k/8k window.
- Compact already knows the outline in the `PlannedPage`; a model that
  cannot follow “keep the outline” may not follow review JSON either.
- You might encourage a loop: write, review, write, review — doubling
  history.

A balanced policy to try:

```text
On first write of a page: optional review of the baseline, then one write_page.
On repair: review first when the error names that path, then write_page once.
Never review in a loop without a turn cap.
```

Put that policy in `build_write_instruction` / `build_repair_instruction`,
not in the tool description. Example invented sentence:

```text
Before write_page, you may call review_page_gaps on the same relative path
and cover every missing heading. Do not call review_page_gaps more than
once per path.
```

### 5.9.5 How compact reuses the function without tools

Inside `enrich_site`, after reading `draft` and before `model.invoke`:

```python
# Invented hook
gap_json = review_page_gaps(
    relative_path=page.relative_path,
    api_model=api_model,
    page_plan=page_plan,
    markdown_dir=markdown_dir,
)
prompt = self._build_prompt(page, draft, context, gaps=gap_json)
```

Then extend the human message:

```text
## Gaps
{"missing_headings": ["Summary"], "missing_symbols": ["reset"]}
```

No schemas. No extra round trip. The same punch list becomes part of the
already-truncated prompt. If `gap_json` is large, run it through
`_truncate`. Compact stays compact.

This reuse is the point of the exercise. If review only exists as a
`StructuredTool`, compact cannot call it. If review exists as a pure
function, both modes share it, and a future CLI `lightdocbot review` can
print the JSON without any model at all.

### 5.9.6 Worked example on the toy type page

Suppose the baseline `Calculator.md` has Properties and Members but the
planner outline also wants Summary, and the model’s previous deep write
dropped `reset`. Invented tool return:

```json
{
  "ok": true,
  "relative_path": "python/calculator.ops/types/Calculator.md",
  "page_id": "type:calculator.ops.Calculator",
  "kind": "type",
  "missing_headings": ["Summary"],
  "missing_symbols": ["reset"],
  "notes": [
    "Outline expected Summary, Properties, Members."
  ]
}
```

A well-behaved deep agent then `get_symbol("calculator.ops.Calculator")`
if it does not still have the type in history, and `write_page`s a
document that includes `## Summary` and a `reset` section. A poorly
behaved agent calls `write_page` with a funnier introduction and still
no `reset`. Review did not fail; the model ignored it. That is why
review is not a validator. The validator should still catch structural
issues. Review is hints. Hints are allowed to be ignored. Mutations
must stay explicit so ignored hints do not write by themselves.

### 5.9.7 Exercise checklist

When you implement this in a fork, tick these boxes:

- [ ] Pure function with no LangChain imports.
- [ ] JSON object on every path, including errors.
- [ ] No emitter calls.
- [ ] Deep wrapper is one `StructuredTool` line plus a method that
      delegates.
- [ ] Compact optional: inject gaps into `_build_prompt`.
- [ ] Prompt policy: at most one review per path per invocation.
- [ ] Token budget: estimate `characters/4` of a typical review JSON
      and add it to section 5.6’s table before enabling deep+review on
      a 4k host (spoiler: do not enable deep+review on a 4k host).
- [ ] Tests with `samples/python_toy`: missing heading, missing method
      name, unplanned path.

If you complete the checklist, you will have practiced the only design
habit this chapter cares about: observation is cheap only when it is
narrow, mutation is explicit, and the harness is not the place where
meaning lives.

## What you should be able to do after this chapter

You should be able to explain a tool as a permitted function with a
stringy contract, not as “the model using your computer.” You should be
able to sketch a tool-call loop on paper for `python_toy`. You should be
able to say what a system prompt is for, and why LightDocBot keeps write
and repair in the user ticket instead. You should be able to estimate
why a 0.8B / 4k host overflows in deep mode using `n_ctx - max_tokens`
and `characters / 4`. You should know the fallback ladder:
deterministic baseline, then compact, with deep as an optional extra
that may itself fall back to ReAct then compact. You should know that
the documentation LangGraph does not import DeepAgents. You should have
an opinion about `review_page_gaps` as a read-only punch list shared by
deep tools and compact prompts.

If you can do those things, you are ready to treat DeepAgents as one
more replaceable harness rather than as the name of your product.

Chapters 5b through 5d now leave the writer core and teach the remaining
stack seams: Typer as an entry adapter, llama.cpp as a local model host,
and MDWeb as a publishing backend with privacy-aware configuration.
