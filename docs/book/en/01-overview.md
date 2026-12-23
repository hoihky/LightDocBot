---
title: Overview of LightDocBot
order: 1
---

# Chapter 1 — Overview of LightDocBot

If you want to build an AI documentation agent from scratch, you should
begin with the problem statement, not with a framework import. Frameworks
are easy to swap. Problem boundaries are not. LightDocBot exists because
API reference writing sits in an awkward middle ground: too repetitive
for pure manual authorship, too structured for a naive “paste the repo
into a chat model” approach.

This chapter is the product story. The front matter already told you
what an agent is in the abstract. Here you will see why a
*documentation* agent is a different animal from a chatbot, why hybrid
extraction is the spine of the product, and what happens when you point
the program at `samples/python_toy`. Keep that sample open. Almost
every invented example in this chapter is a shadow of the calculator
you already have on disk.

Read slowly. The later chapters assume you can narrate one job from
scan to HTML without looking at a diagram. They also assume you can
tell a teammate, in ordinary English, why the language model is not
allowed to invent a method named `multiply`.

---

## Primer A — What is an AI agent, said again in product language

The word “agent” is tired. Vendors use it for a chat box with a
persona. Researchers use it for a loop that calls tools until a stop
condition. Operators use it for any script that happens to invoke a
model. If you let those three meanings blur, you will design the wrong
system.

This book uses a working definition you can test against files.

An **AI agent** is a program that can accept a goal, observe the world
through tools or earlier pipeline stages, take a sequence of actions
that change files or call services, and stop with a result a caller
can inspect. The language model is one component of that program. It
is not the program.

LightDocBot as a whole is an *application* that contains an optional
agent. The application’s goal is “produce an API reference site from
this source tree.” The optional agent’s goal is narrower: “improve
already planned Markdown pages without inventing symbols.” If you call
the entire pipeline “the agent,” you will be tempted to let the model
scan the tree, invent the page plan, and render HTML by improvisation.
The repository refuses that temptation, and this chapter will show you
why the refusal is the product.

### A census versus a travelogue

Imagine a city government that needs a catalog of every public
building. A travel writer can produce a delightful essay about the
skyline. A census worker walks streets with a clipboard and copies
addresses. You need both, but you must not let the travel writer
invent a library that was never built. LightDocBot’s parsers are the
census. Its writers are the travelogue. The census runs whether or not
the travel writer shows up for work.

### Chat is one reply; an agent is a job

A chat session is a transcript. You send a prompt, you receive prose,
you maybe send another prompt. The world outside the transcript does
not change unless a human copies text into a file. An agent-shaped
program is allowed to change the world: write `docs_out/markdown`,
call `mdweb`, return a `DocJobResult`. Beginners often build a chat
wrapper and call it an agent because the model sounded busy. Busyness
is not a job.

The following teaching snippet is not LightDocBot. It is the demo this
chapter is trying to outgrow.

```python
# teaching snippet: a chat call is not a documentation agent
question = (
    "Document every public class in samples/python_toy. "
    "Invent nothing. Be thorough."
)
print(pretend_chat_model(question))
```

That cartoon has no file inventory, no signature object, no output
path, and no way to notice that the model invented `multiply`. It can
still impress a hallway demo. It cannot be the architecture of a
product other engineers must trust.

### Observe, decide, act — and then stop

Observation in LightDocBot is mostly mechanical. A scanner lists
files. Parsers extract symbols. Validators read Markdown. Decision is
sometimes mechanical (which parser owns `.cs`?) and sometimes
linguistic (how should this paragraph explain `divide`?). Action is
writing files, calling MDWeb, or returning a result object.

Stopping is a first-class skill. An agent that never stops is a loop
that burns tokens. An application that never reports a result is a
daemon pretending to be a job. `DocJobResult` exists so the CLI can
print a table and FastAPI can return JSON. You should invent that
stop-shape early when you build your own agent.

### Micro-example: a loop that still lets the model own sequencing

Here is a second cartoon, still not the real pipeline, that shows the
shape people mean by “agent loop.”

```python
# teaching snippet: a loop with tools, still not LightDocBot
goal = "Write Markdown for samples/python_toy"
scratch = {"pages": []}

for step in range(8):
    decision = pretend_model_choose_tool(goal, scratch)
    if decision.tool == "stop":
        break
    if decision.tool == "list_files":
        scratch["files"] = list_python_files("samples/python_toy")
    elif decision.tool == "write_page":
        scratch["pages"].append(decision.path)
```

Even this cartoon is more honest than a single chat call. It still
lets the model own sequencing. LightDocBot’s outer pipeline does not.
The outer pipeline is a graph of named stages. Only the writer stage
may look like a loop of tool calls, and even then only in deep mode.

Keep that distinction in your pocket. Compact mode, the default, does
not even give the model a loop. It gives the model one small prompt
per page. That is still “AI,” and it is still optional.

---

## Primer B — What a tool is, and what it is not

A **tool** is a function the model is allowed to request, with a name,
a purpose, and an argument list your code actually honors. If the
model prints a sentence that looks like a function call, and your
program does not run a function, you do not have a tool. You have a
style of prose.

In LightDocBot, deep-writer tools live in
`src/lightdocbot/application/agents/tools.py` on a class named
`DocumentationToolset`. They are not a general operating-system
shell. They are a small workshop: list modules, fetch one symbol from
the structured API model, list planned pages, read a Markdown page,
write a Markdown page. The model cannot `rm -rf`. The model cannot
open a network socket. The model cannot invent a fourth language
parser by wishing.

### Tools are contracts, not magic

When the writer asks for a symbol, it should receive the symbol that
parsers already extracted, not a guess. That is a contract. When it
writes a page, the emitter should place the file where the page plan
said the file belongs. That is also a contract. Broken contracts are
worse than a blunt deterministic page, because they teach the rest of
the system to trust theater.

```python
# from src/lightdocbot/application/agents/tools.py
def get_symbol(self, qualified_name: str) -> str:
    module = self._api_model.find_module(qualified_name)
    if module is not None:
        return module.model_dump_json(indent=2)
    api_type = self._api_model.find_type(qualified_name)
    if api_type is not None:
        return api_type.model_dump_json(indent=2)
    return json.dumps({"error": f"Symbol not found: {qualified_name}"})
```

Read that method twice. If `Calculator.multiply` never existed in the
`ApiModel`, the tool returns an error JSON. A well-behaved writer
should then *not* document `multiply`. A poorly prompted writer might
still invent it. That is why the deterministic baseline exists
underneath the tools: even a misbehaving writer cannot be the only
copy of the truth.

### Teaching snippet: a tool is an ordinary function

```python
# teaching snippet: a tool is an ordinary function with a job
def list_public_methods(api_type) -> list[str]:
    """Return method names the parsers already extracted."""
    return [method.name for method in api_type.methods]
```

The real tool bag is richer, and it wraps those functions as LangChain
`StructuredTool` objects so a deep agent can call them by name. The
idea does not change. The model does not rummage through Python
objects by magic. Your code hands it a peephole.

Here is how LightDocBot actually registers that peephole for deep
mode:

```python
# from src/lightdocbot/application/agents/tools.py
return [
    StructuredTool.from_function(
        func=self.list_modules,
        name="list_modules",
        description="List modules/namespaces in the API model.",
    ),
    StructuredTool.from_function(
        func=self.get_symbol,
        name="get_symbol",
        description="Get JSON details for a module or type by qualified name.",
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
        description="Write Markdown content to a relative path under the docs folder.",
    ),
]
```

Five tools. Not fifty. Beginners often think more tools mean more
intelligence. In a documentation agent, more tools usually mean more
ways to wander. LightDocBot’s workshop is small on purpose.

### Compact mode has no tools, and that is a feature

The default writer, `CompactPageWriter`, does not call
`list_modules`. It builds a tiny prompt that already contains the
symbol facts for *one* page, plus the current Markdown draft, and it
asks the model to return a full page. That is not a tool loop. It is
a constrained rewrite. Local models with small context windows can
survive it. Deep mode is the optional harness for models that can
actually hold a tool-calling conversation.

If you are brand new, pretend tools do not exist until you have run
`--skip-llm` and then compact enrichment. You will understand the
product without them. You will need them only when you want the
writer to walk around the page plan on its own.

---

## Primer C — Orchestration is not conversation

**Chat** is a conversation. You send messages. You receive messages.
The state of the world is mostly the transcript.

**Orchestration** is a procedure. You have stages, names, inputs, and
policies for failure. The state of the world is a job object plus
whatever those stages wrote to disk.

A documentation product needs orchestration even if it also chats. You
cannot afford to rediscover the file list in every paragraph. You
cannot afford to let a poetic model skip validation because the prose
felt complete. LightDocBot therefore uses LangGraph as a workflow
runtime for the job, and it uses a chat model inside the writer stage
when narration is requested.

### A ticket rail, not a group chat

Think of a hospital ward, not a dinner party. Patients move through
named stations: intake, labs, diagnosis, treatment, discharge. Staff
still talk. The talking does not replace the stations. If you remove
the stations and keep only the conversation, you will lose patients.
If you keep only the stations and never talk, you can still discharge
people with accurate but blunt charts. LightDocBot can run that blunt
path with `--skip-llm`.

### The graph is the procedure made visible

```python
# from src/lightdocbot/application/pipeline/graph.py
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
```

Those names are the product. A beginner who can recite them already
understands more than a beginner who can recite a prompt. Notice that
“ask the model” does not appear as a node. Writing appears. Writing
may call a model. The graph does not worship the model.

Shared state travels with the job:

```python
# from src/lightdocbot/application/pipeline/state.py
class PipelineState(TypedDict, total=False):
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
```

That is orchestration state, not chat history. When a node finishes,
it returns the slice of state it owns. The model’s messages, if any,
live inside the writer and then disappear. Do not confuse a transcript
with a job.

### Common misconception: “if I orchestrate, I am not building an agent”

You are building an application that may contain an agent. That is a
more professional sentence than “I built an agent” if the agent is
only one stage. Interview culture sometimes rewards the shorter
sentence. This book rewards the accurate one.

### Try this: say two sentences out loud

Before section 1.1, say:

- Chat is how a model talks.
- Orchestration is how a job proceeds.

If those sentences feel too simple, good. Simple is the point. The
rest of this chapter is those sentences applied to API documentation.

---

## 1.1 The problem an API documentation agent must solve

An API reference is not a blog post. Readers expect module names, type
names, method signatures, parameter lists, return types, and some
explanation of behavior. If a signature is wrong, the page becomes
harmful. If the explanation is dull but accurate, the page remains
useful. That asymmetry should dominate the design of any documentation
agent you ever build.

Hand-written references are accurate when authors are careful, but they
drift as code changes. Fully manual upkeep does not scale across
multiple languages and packages. A calculator with four methods is
easy to keep in a wiki. A real library with three languages, generated
overloads, and a weekly release train is not. The wiki becomes a
museum of last quarter’s truth.

On the other side, asking a large language model to “document this
repository” sounds attractive until you watch what happens on a real
tree. The model may miss files, invent methods that never existed,
confuse overloads, or spend its entire context window summarizing
directory names. Even when the prose is fluent, the inventory is
untrustworthy. Fluent wrongness is the special failure mode of
language models. It looks like a feature until a caller copies a
signature into production code.

LightDocBot therefore separates two jobs that people often glue
together too early. The first job is **inventory**: discover what the
code publicly exposes. The second job is **narration**: explain that
inventory in readable Markdown and optionally publish HTML. Only the
second job needs an LLM. The first job needs parsers, scanners, and
stable data models.

### Why API reference, not tutorials, as the first product

Tutorial prose is a wonderful human craft. It has pacing, motivation,
and a sense of the reader’s fear. API reference is a contract.
Contracts are a better first assignment for an agent because you can
say, without much philosophy, when the agent is wrong. Either
`divide` takes `numerator` and `denominator`, or it does not. Either
`Calculator.reset` returns `None`, or it does not.

If you were learning agents by building a travel planner, you would
spend a lot of time arguing with booking APIs and fake itineraries.
If you were learning by building a chatbot over email, you would spend
a lot of time on privacy theater and retrieval. A documentation agent
still has flavors of those difficulties, but it also has a grading
rubric you can see with your eyes: did the page name the method that
actually exists in `samples/python_toy/calculator/ops.py`?

Open that file now. The public surface is small enough to memorize.

```python
# from samples/python_toy/calculator/ops.py
def add(left: float, right: float) -> float:
    """Return the sum of two numbers."""
    return left + right


def divide(numerator: float, denominator: float) -> float:
    """Divide *numerator* by *denominator*.

    Raises:
        ZeroDivisionError: If *denominator* is zero.
    """
    if denominator == 0:
        raise ZeroDivisionError("denominator must not be zero")
    return numerator / denominator


class Calculator:
    """Stateful calculator that tracks the last result."""

    def add(self, amount: float) -> float:
        """Add *amount* to the accumulator and return the new value."""
        self._value = add(self._value, amount)
        return self._value

    def reset(self) -> None:
        """Reset the accumulator to zero."""
        self._value = 0.0
```

There is no `multiply`. There is no `subtract`. There is a module-level
`add` and a method `add`, which is exactly the kind of duplication
that makes naive models lie. There is a `value` property and a private
`_value` field. There is a `ZeroDivisionError` that matters. A
documentation agent that cannot keep those facts straight is not yet
a documentation agent. It is a storyteller with access to your disk.

### Failure mode one: the missing file

A model with a finite context window will not read every file. If you
hand it a monorepo and say “be thorough,” it will be thoroughly
wrong about the files it never saw. LightDocBot’s scanner walks the
tree with `Path.rglob` and records each candidate as a `SourceFile`.
Missing files become a scanning bug, which you can test, instead of a
prompt bug, which you can only shrug at.

### Failure mode two: the invented method

This is the failure that should haunt you. The model has seen a
thousand calculators on the internet. Those calculators had
`multiply`. Yours does not. A completion that “helps” by documenting
`multiply` is vandalism dressed as kindness. Hybrid extraction exists
to make that vandalism structurally harder.

### Failure mode three: the confused overload

Python has module-level `add(left, right)` and `Calculator.add(amount)`.
C# has `MathOps.Add` and `Calculator.Add`. A model that flattens
those into one “add function” will write a page that compiles in no
language. Structured `ApiFunction` records keep the two symbols
apart, with `kind`, `parameters`, and `source_path`.

### Failure mode four: the context window that summarizes directories

If you dump a file tree into a prompt, models love to narrate
`__pycache__`, `.venv`, and `bin`. Those directories are not API
surface. LightDocBot’s default scan excludes them in
`config/default.yaml`. That exclusion is product design, not
tidiness.

### Failure mode five: the private repository that should never leave the laptop

Many agent tutorials quietly assume a cloud key. Private source is
then pasted into a remote prompt. LightDocBot defaults to a local
OpenAI-compatible server. Parsers never need the network. Only
narration might, and only if you enable cloud mode on purpose. The
problem a documentation agent must solve includes privacy, not merely
prose.

### Failure mode six: the site that cannot be reviewed in git

If the only output is a chat transcript, you cannot open a pull
request. LightDocBot writes Markdown with YAML front matter. You can
diff it. You can refuse a bad page. You can keep the deterministic
baseline and discard a clumsy enrichment. A documentation agent that
cannot enter git is a demo.

### The problem, restated as a design brief

Build a program that:

1. inventories public API symbols from Python, C#, and C++ trees,
2. plans a Markdown site a static generator can render,
3. writes signature-accurate pages even when no model is reachable,
4. optionally asks a model to improve prose without inventing symbols,
5. validates the site, and
6. optionally shells out to MDWeb for HTML.

That brief is LightDocBot. Everything else in the repository is
machinery for that brief. If a dependency does not serve the brief,
it is fashion.

### Why “from scratch” still starts here

When later chapters say you could build a similar agent from scratch,
they do not mean you must retype every file tonight. They mean you
should understand the invention order: domain models and ports,
adapters that make ports real, orchestration that calls ports in a
named order, entry surfaces that translate human intent into a job,
and narrative AI only where prose is required.

If you invert that order, you will write a prompt first and then
discover that you have nowhere honest to put a C# parser. Section 1.1
exists so you feel the cost of the inversion before you fall in love
with a framework.

---

## 1.2 Hybrid extraction, with before and after you can hold

Hybrid extraction is the spine. Deterministic language parsers own
the facts: which modules exist, which types they contain, which
methods those types expose, which parameters those methods take, and
which doc comments already appear in source. The language model may
polish wording, rearrange explanatory sections, or fill missing
prose, but it must not be the only authority for the symbol list. If
the model server is offline, the system should still emit
signature-accurate pages.

That paragraph is easy to nod at. It is harder to feel until you see
a bad page next to a good page. This section invents the bad page on
purpose, then shows what LightDocBot actually writes from the same
source.

### The naive “before”: a model that documents the calculator it expected

Suppose you pasted `ops.py` into a chat box and said “write an API
reference.” A plausible invented completion looks like the following.
This block is a teaching snippet. It is not in the repository. It is
the ghost of a thousand demos.

```markdown
# teaching snippet: invented naive LLM output (NOT LightDocBot)

# Calculator

A friendly calculator used throughout the standard library examples.

## Methods

### multiply(a, b)

Returns the product of two numbers. This is the most common operation.

### add(a, b=0)

Adds two numbers. The second argument is optional.

### divide(a, b)

Divides a by b.

### subtract(a, b)

Subtracts b from a.
```

Count the lies. `multiply` does not exist. `subtract` does not exist.
Module-level functions were fused into the class. `add` on the class
takes `amount`, not `a` and `b`. `b=0` is a hallucinated default.
There is no `value` property. There is no `reset`. There is no
`ZeroDivisionError`. The prose is confident. Confidence is the
problem.

A beginner who only reads fluent Markdown will prefer this page to a
blunt table. A caller who copies `multiply` into application code
will not. Hybrid extraction is how you choose the caller over the
demo.

### The structured middle: facts as data, not as paragraphs

After the Python parser walks `ops.py`, LightDocBot does not yet have
a page. It has records. The following JSON is an invented teaching
projection of `ApiType` for `Calculator`. Field names match
`src/lightdocbot/core/models/api.py`. Values match the sample. The
exact dump may differ in ordering; the facts should not.

```json
{
  "name": "Calculator",
  "kind": "class",
  "qualified_name": "python_toy.calculator.ops.Calculator",
  "doc": "Stateful calculator that tracks the last result.",
  "methods": [
    {
      "name": "__init__",
      "kind": "constructor",
      "signature": "def __init__(initial: float = 0.0) -> None",
      "parameters": [
        {"name": "initial", "type_name": "float", "default_value": "0.0"}
      ]
    },
    {
      "name": "add",
      "kind": "method",
      "signature": "def add(amount: float) -> float",
      "doc": "Add *amount* to the accumulator and return the new value."
    },
    {
      "name": "reset",
      "kind": "method",
      "signature": "def reset() -> None",
      "doc": "Reset the accumulator to zero."
    }
  ],
  "properties": [
    {
      "name": "value",
      "type_name": "float",
      "doc": "Current accumulator value."
    }
  ]
}
```

There is still no `multiply`. A writer that is only allowed to read
this object cannot honestly invent one, unless it ignores the object.
Tools and compact prompts both feed this object, not the raw file
tree, into the model.

The Pydantic shapes that make the JSON possible look like this:

```python
# from src/lightdocbot/core/models/api.py
class ApiFunction(BaseModel):
    name: str
    kind: SymbolKind = SymbolKind.FUNCTION
    parameters: list[ApiParameter] = Field(default_factory=list)
    return_type: str | None = None
    doc: str | None = None
    is_static: bool = False
    is_async: bool = False
    visibility: str = "public"
    signature: str | None = None
    line_number: int | None = None
    source_path: str | None = None


class ApiType(BaseModel):
    name: str
    kind: SymbolKind = SymbolKind.CLASS
    qualified_name: str
    doc: str | None = None
    bases: list[str] = Field(default_factory=list)
    methods: list[ApiFunction] = Field(default_factory=list)
    properties: list[ApiProperty] = Field(default_factory=list)
```

Beginners sometimes ask why this is not “just a dict.” It is a dict
with a spine. `qualified_name` is how pages link. `signature` is how
the baseline stays honest. `doc` is how existing comments survive
into Markdown without a model. If you start your own agent with
untyped dictionaries, you will spend a week rediscovering these
fields.

### How the Python parser actually gets those facts

LightDocBot does not ask a model to “find the classes.” It uses the
standard library `ast` module, which is the language’s own
understanding of the file.

```python
# from src/lightdocbot/infrastructure/parsing/python_parser.py
class PythonParser(BaseLanguageParser):
    """Extract modules, classes, and functions from Python source."""

    def _parse_source(self, path: Path, source: str) -> list[ApiModule]:
        tree = ast.parse(source, filename=str(path))
        module_name = self._module_name(path)
        types: list[ApiType] = []
        functions: list[ApiFunction] = []

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                types.append(_parse_class(node, module_name, source_path))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(
                    _parse_function(
                        node, kind=SymbolKind.FUNCTION, source_path=source_path
                    )
                )
```

`ast.parse` either understands the file or raises. It does not
hallucinate a method to be helpful. That is the entire philosophical
argument for hybrid extraction, encoded in one standard-library call.

Visibility is a naming convention, not an LLM judgment:

```python
# from src/lightdocbot/infrastructure/parsing/python_parser.py
def _visibility(name: str) -> str:
    if name.startswith("__") and not name.endswith("__"):
        return "private"
    if name.startswith("_"):
        return "protected"
    return "public"
```

So `_value` is protected in the model, and `value` is public. The
naive invented page never even mentioned `_value`, which is fine, but
it also never mentioned `value`, which is not fine. Parsers notice
properties because they walk decorator lists and look for `property`.

### The deterministic “after”: a page that can survive a dead model

Here is what a real generated type page looks like after a
`--skip-llm` run against the toy. This is adapted from
`docs_out/markdown2/python/python_toy.calculator.ops/types/Calculator.md`
in this repository.

````markdown
---
title: Calculator
order: 4
---

# Calculator

**Kind:** `class`
**Qualified name:** `python_toy.calculator.ops.Calculator`

Stateful calculator that tracks the last result.

## Properties

- `value`: `float` — Current accumulator value.

## Members

### `__init__`

```text
def __init__(initial: float = 0.0) -> None
```

### `add`

```text
def add(amount: float) -> float
```

Add *amount* to the accumulator and return the new value.

### `reset`

```text
def reset() -> None
```

Reset the accumulator to zero.
````

Compare that with the invented naive page. The front matter is
present because MDWeb needs `title` and `order`. The qualified name
is present because humans and machines both need a stable identity.
The signatures match source. The docstring from the class body
survived without a model. There is still no `multiply`.

This page is not witty. It is true. Truth is the baseline. Wit, if
you want it, is an optional second pass.

### A second before/after: module-level functions

The naive page stuffed `add` and `divide` into the class. The real
module page keeps them as free functions of
`python_toy.calculator.ops`. The package `__init__.py` re-exports
them, which is another trap for models that think “whatever is
imported is defined here.”

```python
# from samples/python_toy/calculator/__init__.py
"""Tiny calculator package used as a LightDocBot sample."""

from calculator.ops import Calculator, add, divide

__all__ = ["Calculator", "add", "divide"]
```

A parser that only followed imports might invent a second
`Calculator` in the package module. LightDocBot’s Python parser
extracts classes and functions defined in the file body. The package
module’s public re-exports are a documentation taste question, not a
reason to let the model merge two files in its head. When you add a
language, decide that rule on paper before you write the visitor.

### A third before/after: C# comments as facts

The C# toy already has `///` comments. Those comments are facts the
parser can copy. They are not narration the model must invent.

```csharp
// from samples/csharp_toy/Calculator.cs
/// <summary>
/// Divides two doubles.
/// </summary>
/// <exception cref="System.DivideByZeroException">
/// Thrown when denominator is zero.
/// </exception>
public static double Divide(double numerator, double denominator)
```

A naive model asked to “document this C# file” might write a charming
paragraph about IEEE floating point and forget the exception. Hybrid
extraction copies the exception comment into `ApiFunction.doc` first.
A later writer may polish the paragraph. It may not drop the
exception and hope nobody notices.

### A fourth before/after: C++ headers as the public story

C++ beginners often document `.cpp` files because that is where the
code “happens.” API readers usually care about the header.

```cpp
// from samples/cpp_toy/include/calculator.hpp
class Calculator {
public:
    explicit Calculator(double initial = 0.0);
    double value() const;
    double add(double amount);
    void reset();
private:
    double value_;
};
```

A naive completion might document `value_` as a public field because
it appeared in a paste. The header already marked it `private`. A
header-focused extractor can respect that without a model. The
implementation file can still be scanned; it should not be allowed to
outvote the header on the public surface.

### Who writes the Markdown after the facts exist?

Always the deterministic emitter first. Then, optionally, a writer.

```python
# from src/lightdocbot/application/agents/doc_writer.py
def write_site(...):
    markdown_dir.mkdir(parents=True, exist_ok=True)
    # Always emit a deterministic baseline so the pipeline works offline.
    self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
    if not use_llm:
        return False
```

That `Always` comment is the product in one line. Enrichment is paint.
If paint fails, the house should still stand.

The emitter formats a type with boring honesty:

```python
# from src/lightdocbot/infrastructure/markdown/site_builder.py
def _format_type(api_type: ApiType) -> str:
    parts = [f"# {api_type.name}", ""]
    parts.append(f"**Kind:** `{api_type.kind.value}`  ")
    parts.append(f"**Qualified name:** `{api_type.qualified_name}`")
    parts.append("")
    if api_type.doc:
        parts.extend([api_type.doc.strip(), ""])
```

No temperature. No sampling. No “you are a helpful assistant.” String
concatenation from a typed object is how you get a page you can still
trust at 3 a.m. when llama.cpp is not running.

### What the compact writer is allowed to change

When enrichment is on, compact mode sends symbol facts plus the
current draft. The system prompt is short on purpose.

```python
# from src/lightdocbot/application/agents/compact_writer.py
_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)
```

An invented “after enrichment” page for `divide` might add a sentence
about why zero is rejected, while keeping the signature. The
following block is a teaching snippet of a *good* enrichment, not a
dump of a real model run.

````markdown
# teaching snippet: acceptable compact enrichment for divide

### `divide`

```text
def divide(numerator: float, denominator: float) -> float
```

Divide *numerator* by *denominator*.

This helper refuses a zero denominator instead of returning inf or
NaN, so callers can handle the mistake as an ordinary Python
exception.

**Raises:** `ZeroDivisionError` if *denominator* is zero.

**Returns:** `float`
````

The signature did not change. The method was not renamed. A new
sibling named `multiply` did not appear. That is hybrid extraction
working: the model added motivation, not inventory.

### What a bad enrichment looks like, so you can recognize it

````markdown
# teaching snippet: unacceptable enrichment (still invented)

### `divide`

```text
def divide(a, b=1)
```

Also see `multiply` for the inverse operation.
````

If you ever see that in `docs_out/`, the writer violated the
contract. The fix is not “a better vibe.” The fix is: restore the
baseline, tighten the prompt, shrink the context, or keep
`--skip-llm` until the model can obey. LightDocBot already restores
front matter if the model drops it, and it rejects output with no
heading. It does not yet semantically diff every signature. You
should still read the page. Hybrid extraction reduces the chance of
fiction. It does not remove your eyes.

### Try this: write your own before and after

On paper, list every public name in `ops.py`. Run:

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm
```

Open the generated `Calculator.md`. Check your list against the page.
If they match, you have felt hybrid extraction. If they do not, you
have found a parser bug, which is a better bug than a hallucination.

---

## 1.3 Product goals that force architectural choices

Three goals shaped LightDocBot before any package was chosen. Goals
that do not force architecture are slogans. These three force
folders, ports, flags, and defaults.

### Goal 1: hybrid extraction is not optional

Deterministic parsers own the symbol list. The model may polish. The
model may not be the inventory. This goal forces:

- `ILanguageParser` as a port, not a prompt.
- `ApiModel` as a typed document, not a blob of text.
- `emit_deterministic` before any chat call.
- `--skip-llm` as a first-class flag, not a debug hack.

If you drop this goal, you can delete half the repository and replace
it with a recursive file dump. Please do not. The resulting demo will
look smarter and be less true.

The port is deliberately small:

```python
# from src/lightdocbot/core/ports/parser.py
class ILanguageParser(ABC):
    @property
    @abstractmethod
    def language(self) -> Language:
        """Language this parser handles."""

    @abstractmethod
    def can_parse(self, path: Path) -> bool:
        """Return True if this parser should handle *path*."""

    @abstractmethod
    def parse_file(self, path: Path, source: str) -> list[ApiModule]:
        """Parse *source* and return one or more modules/namespaces."""
```

Three methods. No HTTP. No prompts. A fourth language is a new class
plus a registry line, not a new product.

```python
# from src/lightdocbot/infrastructure/parsing/parser_registry.py
@classmethod
def with_defaults(cls) -> ParserRegistry:
    return cls([PythonParser(), CSharpParser(), CppParser()])
```

That one line is how Strategy becomes real. Python, C#, and C++ are
not three documentation engines. They are three strategies behind one
registry.

### Goal 2: local-first inference

Many agent tutorials quietly assume a cloud key. That is convenient
for demos and fragile for private codebases. LightDocBot defaults to
an OpenAI-compatible local server such as llama.cpp’s HTTP interface.
Cloud mode remains available, but it is an explicit configuration
choice, not the unmarked path.

This goal forced a practical lesson later: small local models cannot
carry a heavy multi-tool agent loop, so the default writer became a
compact page-by-page enricher. DeepAgents remains in the tree as an
option. It is not the kernel.

```yaml
# from config/default.yaml
llm:
  mode: local
  temperature: 0.2
  max_tokens: 512
  local:
    base_url: http://127.0.0.1:8080/v1
    model: local-model
    disable_thinking: false
agent:
  writer_mode: compact
  max_context_chars: 3500
```

Read the defaults as architecture. `mode: local` means the unmarked
path does not phone home. `max_tokens: 512` means completions stay
short so a small context window still has room for the prompt.
`writer_mode: compact` means the default is not a tool loop.
`disable_thinking: false` in the committed file, with a local
override to `true` for Qwen thinking GGUFs, means some models spend
their budget on a hidden reasoning channel and return empty
`content`. That is a real laptop problem, not a footnote.

Machine-local overrides belong in a gitignored file:

```yaml
# from config/local.yaml.example
llm:
  mode: local
  local:
    base_url: http://127.0.0.1:8080/v1
    model: your-model-id-from-v1-models
    disable_thinking: true
agent:
  writer_mode: compact
  max_context_chars: 3500
mdweb:
  cli_path: ../MDWeb/src/MDWeb.Cli/bin/Debug/net10.0/mdweb
```

Do not commit your model id, your home directory, or an API key. The
example file exists so you can copy it. The real `local.yaml` is
gitignore’d so you can be specific without poisoning teammates.

### Goal 3: teachability without a cathedral

The repository should demonstrate clean architecture and classical
patterns without becoming a maze of abstractions. A reader should be
able to point at a file and say what role it plays. That is why ports
live in `core`, adapters live in `infrastructure`, and the CLI never
constructs a C# parser directly.

Teachability also means degraded success is success. A documentation
job that produces accurate but plain Markdown is better than a job
that crashes because the model context overflowed. Fallbacks are not
apologies. They are how a teaching repository survives a Tuesday
laptop.

### Goals that were deliberately not chosen

LightDocBot is not trying to be a compiler. The C# and C++ parsers
are structural scanners, not Roslyn and not a full preprocessor. If
your unusual macro defeats them, the honest response is to improve
the parser, not to ask the model to guess the missing method.

LightDocBot is not trying to be a design system. MDWeb owns theming.
If you dislike a sidebar color, that complaint has an address, and
the address is not `compact_writer.py`.

LightDocBot is not trying to be a multi-tenant SaaS. There is no
queue, no auth, no billing. The HTTP door is a translator into
`DocJobRequest`. That is enough to teach FastAPI without pretending
to be a platform.

Taken together, the three real goals imply a system that is boring in
the right places and ambitious only where ambition is required.

### How the goals show up as flags

```python
# from src/lightdocbot/core/models/job.py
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
```

`skip_llm` is goal 1 made operable. `llm_mode` is goal 2 made
operable. `skip_html` is goal 3 made operable: you can learn parsers
without installing MDWeb. A job object that cannot express the goals
will force the goals into environment variables and tribal knowledge.

---

## 1.4 What the product does when you run one job

Imagine you point LightDocBot at `samples/python_toy`. The following
narrative is the feature tour. It is also the checklist you will
reuse in Chapter 11. Do not skim the stage names.

### Door one: the CLI

You type a command. Typer parses it. The composition root builds a
container. A `DocJobRequest` is born.

```python
# from src/lightdocbot/main.py
@app.command("generate")
def generate_cmd(...):
    container = build_container(config)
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

The CLI never asks a parser for a favor. It never imports `ast`. It
translates flags into a domain job and prints a Rich table of the
result. Copy that habit. Entry surfaces that start “just parsing a
little” become second engines.

### Door two: HTTP, same house

```python
# from src/lightdocbot/api/app.py
@app.post("/generate", response_model=GenerateResponse)
def generate(body: GenerateRequest) -> GenerateResponse:
    request = DocJobRequest(
        source_root=source.resolve(),
        markdown_dir=Path(body.markdown_dir).resolve() if body.markdown_dir else None,
        html_dir=Path(body.html_dir).resolve() if body.html_dir else None,
        project_name=body.project_name,
        site_title=body.site_title,
        llm_mode=body.llm_mode,
        skip_html=body.skip_html,
        skip_llm=body.skip_llm,
    )
    result = box["container"].orchestrator.run(request)
```

The JSON body is a cousin of the CLI flags, not a second product.

```python
# from src/lightdocbot/api/schemas.py
class GenerateRequest(BaseModel):
    source_root: str = Field(..., description="Path to the project source root")
    markdown_dir: str | None = None
    html_dir: str | None = None
    project_name: str | None = None
    site_title: str | None = None
    llm_mode: LlmMode | None = None
    skip_html: bool = False
    skip_llm: bool = False
```

If you add a queue worker later, it should construct the same
`DocJobRequest`. Three doors, one house.

### The facade

Both doors call `DocumentationOrchestrator.run`. That method is the
facade. It resolves LLM mode, constructs a writer, constructs
pipeline nodes, builds the graph, invokes the graph, and maps
failures into a `DocJobResult`.

```python
# from src/lightdocbot/application/services/documentation_orchestrator.py
def run(self, request: DocJobRequest) -> DocJobResult:
    mode = request.llm_mode or self._settings.llm.mode
    request = request.model_copy(update={"llm_mode": mode})
    llm_provider = self._create_provider(mode)
    writer = DocumentationWriterAgent(...)
    nodes = PipelineNodes(...)
    graph = build_documentation_graph(nodes)
    initial: PipelineState = {
        "request": request,
        "write_attempts": 0,
        "errors": [],
        "validation_errors": [],
    }
    final_state: PipelineState = graph.invoke(initial)
```

Beginners can think of `run` as “the kitchen ticket gets clipped to
the rail.” Everything after this is a station.

### Stage: scan

The scanner walks the tree. It collects files whose extensions are
interesting and skips directories that usually contain noise rather
than API surface: `.git`, virtual environments, build outputs, and
similar folders. The scan result is not documentation yet. It is only
an inventory of candidates.

```python
# from src/lightdocbot/infrastructure/scanning/project_scanner.py
_EXTENSION_LANGUAGE: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".cs": Language.CSHARP,
    ".h": Language.CPP,
    ".hpp": Language.CPP,
    ".hh": Language.CPP,
    ".cpp": Language.CPP,
    ".cc": Language.CPP,
    ".cxx": Language.CPP,
}
```

For `samples/python_toy` you should expect `.py` files and language
`python`. You should not expect `__pycache__`. If a scan ever lists
`.pyc`, the exclude list has a hole.

The node that calls the scanner is almost embarrassingly small:

```python
# from src/lightdocbot/application/pipeline/nodes.py
def scan_tree(self, state: PipelineState) -> PipelineState:
    request = state["request"]
    scan = self._scanner.scan(request.source_root)
    return {"scan": scan}
```

Small nodes are a feature. They make the graph readable. They make
tests possible. They make failure stories local.

### Stage: parse

Each candidate file is handed to a language strategy. A Python file
goes through an `ast`-based parser. A C# file goes through a
structural scanner that understands common public declarations and
`///` comments. A C++ header goes through a header-focused extractor.
Each parser returns one or more module-like records.

```python
# from src/lightdocbot/application/pipeline/nodes.py
def parse_symbols(self, state: PipelineState) -> PipelineState:
    api_model = self._api_model_builder.build(
        scan,
        project_name=request.project_name or scan.root.name,
    )
    return {"api_model": api_model}
```

The builder is the quiet hero. It asks the registry which parser owns
the file, concatenates modules, and records which languages appeared.
After this stage you have an `ApiModel`. You still do not have a
website. Resist the urge to write Markdown inside a parser. Parsers
that format pages cannot be reused for a second writer.

### Stage: plan

From the model, a page planner decides what Markdown pages should
exist: a site index, language indexes, module pages, and type pages.

```python
# from src/lightdocbot/application/services/page_planner.py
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
```

For `python_toy` a typical plan includes `index.md`,
`python/index.md`, a module page for `python_toy.calculator`, a
module page for `python_toy.calculator.ops`, and a type page for
`Calculator`. The planner does not ask a model which pages would be
“nice.” Nice is how you get missing methods and extra essays.

`PlannedPage` is the contract the writer must honor:

```python
# from src/lightdocbot/core/models/pages.py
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

Relative paths are how MDWeb will later build navigation. If you
invent a path in a prompt, you invent a 404.

### Stage: write the baseline, then maybe enrich

Writing always starts with a deterministic baseline. That baseline
already contains front matter, headings, signatures, parameter
tables, and links. If LLM enrichment is enabled, a writer improves
pages on top of the baseline. If enrichment fails, the baseline
remains.

Compact enrichment builds a prompt that already contains facts:

```python
# from src/lightdocbot/application/agents/compact_writer.py
def _build_prompt(self, page: PlannedPage, draft: str, context: str) -> str:
    draft_cap = min(len(draft), self._agent_settings.max_context_chars)
    return (
        f"Improve this API reference page ({page.kind.value}: {page.title}).\n"
        "Add a short summary where helpful. Keep links and front matter.\n\n"
        f"## Symbol facts\n{context or '(none)'}\n\n"
        f"## Current Markdown\n{draft[:draft_cap]}\n"
    )
```

Deep enrichment, if you opt in, uses a longer system prompt and the
tool bag:

```python
# from src/lightdocbot/application/agents/prompts.py
DOC_WRITER_SYSTEM_PROMPT = """\
You are LightDocBot's API reference author.
...
2. Do not invent APIs. Only document symbols provided by the tools.
...
Work page by page until the planned pages are complete.
"""
```

Default configuration says compact. Believe it until your context
window is large and your model actually calls tools.

### Stage: validate, maybe repair

Validation checks whether the planned pages look like a coherent
MDWeb site: files exist, front matter looks present, headings exist,
and similar mechanical rules. If validation fails and retries remain,
the graph can route back to writing. Compact repair often re-emits
the baseline and tries enrichment again. Deep repair asks the tool
loop to fix listed issues.

This is orchestration, not vibes. A model that says “looks good to
me” is not a validator.

### Stage: render HTML, unless skipped

Unless HTML is skipped, MDWeb turns the Markdown folder into static
HTML through a subprocess adapter. LightDocBot does not reimplement
theming. It writes Markdown that MDWeb understands and then shells
out with a timeout. If `mdweb` is not installed, `--skip-html` is the
correct first run, not a moral failure.

### Stage: finalize

The graph packages a `DocJobResult`: status, languages, module
counts, page counts, output directories, errors that did not
necessarily abort the world. The CLI prints it. FastAPI returns it.
You can read it. Jobs that do not produce an inspectable result are
not done.

### A feature tour of what you can skip

You can skip the model. You can skip HTML. You can skip cloud. You
can skip deep mode. You cannot skip inventory if you still want to
call the output an API reference. The product is designed so the
skips are honest. Use them. The textbook that requires a GPU on page
one is not this textbook.

### What you see on disk after a Python toy run

A typical Markdown tree looks like this teaching sketch:

```text
docs_out/markdown/
  index.md
  python/
    index.md
    python_toy.calculator/
      index.md
    python_toy.calculator.ops/
      index.md
      types/
        Calculator.md
```

Open `index.md`. You should see languages and module links. Open
`Calculator.md`. You should see `add` and `reset` and not `multiply`.
That walk is the feature tour that matters more than a screenshot of
a chat UI.

---

## 1.5 Who this book is preparing you to become

This chapter is not only describing a finished tool. It is describing
the kind of designer you need to become to build one. You need to be
willing to write unglamorous parsing code. You need to resist the
urge to let the model invent structure. You need to treat
configuration and privacy as part of architecture. You need to accept
degraded success: a documentation job that produces accurate but
plain Markdown is better than a job that crashes because the model
context overflowed.

Different readers become that designer along different paths. Pick
yours. Do not pretend you are all of them on day one.

### Path A — the curious Python beginner

You can already write functions, classes, and a little command-line
code. You may have called an HTTP API. You have not yet lived with
Pydantic settings, LangGraph state, or a composition root.

Your path through this book:

1. Finish this chapter with `samples/python_toy` open.
2. Read Chapter 2 as a map of folders and forbidden imports.
3. Slow down for FastAPI and Pydantic. Typed boundaries are how
   beginners stop losing data in `dict` soup.
4. Treat LangGraph as named stages, not as mysticism.
5. Skim DeepAgents on the first pass if you will only run compact
   mode.
6. Do not skim the parser chapter if you want to add a language
   later.

Your first success is not a witty paragraph. It is a deterministic
`Calculator.md` whose signatures match `ops.py`.

### Path B — the engineer who needs an internal documentation bot

You already ship software. You are tired of API pages that rot. You
do not want to paste a private monorepo into a cloud chat box. You
want a job you can run on a laptop, a result you can review in git,
and an architecture a teammate can extend without a week of
archaeology.

Your path is impatient and that is allowed:

1. Run `samples/python_toy` with `--skip-llm` today.
2. Copy `config/local.yaml.example` and point it at your llama.cpp
   server only when you want prose.
3. Read this chapter and Chapter 2 fully.
4. Jump to the stack chapter that matches the seam you need: CLI,
   model host, HTML generator, or parsers.
5. Point the generate command at a small internal package, not at
   the entire monorepo, for the first real run.

Your first success is a Markdown tree you can open in review, with
signatures you would be willing to publish even if the model is
down.

### Path C — the agent learner tired of toy notebooks

You have already built a ReAct loop in a notebook. You want to see
what happens when the loop is not the application. LightDocBot keeps
the loop optional. The application is a documentation procedure with
a facade.

Your path can start at Chapters 4 and 5 if you already know HTTP and
CLI surfaces. Come back to Chapter 3 when a settings object or a
request schema surprises you. The surprise is usually a boundary you
skipped. Stay with compact mode until you can explain why deep mode
needs a larger window. Then enable deep mode on `python_toy` only.

Your first success is being able to say, without hedging, “the agent
is the writer, not the scanner.”

### Path D — the teammate who must extend parsers or prompts

You have been asked to support another language, tighten a prompt, or
explain why compact mode exists. You need names that match files.

Your path is surgical. Use `samples/csharp_toy` or `samples/cpp_toy`
as the lab, read section 1.7’s layout, then go to the parser chapter
or the writer modules with the sample that matches the language you
care about. Add tests against the toy before you touch a real
codebase.

Your first success is a failing test that names a symbol the new
parser should extract, followed by a parser change that makes the
test pass without any model involved.

### Path E — the instructor assigning this repository

Assign deterministic mode first. Ask students to explain one mismatch
between a generated signature and the source, or to confirm there is
no mismatch. That assignment teaches more than a slide that says “do
not hallucinate.” Optional extra credit: invent a fourth parser for a
tiny language subset, register it, and generate a page.

### Who may want a different starting point

If you have never written Python at all, start with a short Python
tutorial first. This book will teach you agents, not indentation. If
you only want to generate docs and never read design, the project
`README.md` and `TUTORIAL.md` are shorter. If you need a production
service with queues, authentication, and multi-tenant billing, this
codebase will teach you seams, not that entire product.

### A habit every path shares

Keep the repository open beside the prose. When this chapter names
`DocumentationOrchestrator`, open
`src/lightdocbot/application/services/documentation_orchestrator.py`
and read `run`. When it names compact mode, open
`application/agents/compact_writer.py`. When it names a sample, open
the sample, not a memory of some other calculator tutorial you once
saw on the internet.

Reading without the tree is how these chapters collapse into slogans.
Reading with the tree is how they become a craft.

---

## 1.6 The technology stack, chosen for seams rather than fashion

Python is the implementation language because it offers packaging
maturity, a built-in AST for one of the target languages, and a dense
ecosystem around typed settings and agent runtimes. That is a why,
not a brand preference. If LightDocBot had been a C# product, Roslyn
would have been the obvious parser and Python’s `ast` would have been
the awkward one. The seams would have been the same: inventory,
narration, publishing, two doors.

Look at the declared dependencies and read them as a map of seams:

```toml
# from pyproject.toml
dependencies = [
    "pydantic>=2.7",
    "pydantic-settings>=2.3",
    "pyyaml>=6.0",
    "fastapi>=0.115",
    "uvicorn[standard]>=0.32",
    "typer>=0.12",
    "langchain>=0.3",
    "langchain-core>=0.3",
    "langchain-openai>=0.2",
    "langgraph>=0.2",
    "deepagents>=0.2",
    "httpx>=0.27",
    "rich>=13.7",
]
```

None of those libraries is the product. Each is introduced at a seam
where replacement is likely.

### Pydantic — crossing a boundary with a declared shape

Pydantic is used because crossing a boundary without a declared shape
is how quiet bugs enter agent systems. Job requests, API models, page
plans, and settings are all models. When YAML becomes `AppSettings`,
you want a failure at load time, not a `None` buried in a writer at
minute forty.

### Pydantic Settings and PyYAML — configuration as a layer cake

`config/default.yaml` is portable. `config/local.yaml` is local.
Environment variables carry secrets. The loader merges them on
purpose. If you invert merge order, operators will believe their
local model URL is active while the process silently talks to
something else. YAML is here because humans edit it. Settings models
are here because programs should not edit strings and hope.

### FastAPI and Uvicorn — the HTTP door

FastAPI is not a competing product identity. It is an adapter over
the facade. Uvicorn is how that adapter listens. Chapter 3 will teach
the types. This chapter only needs you to know why HTTP exists:
automation. A CI job, a sibling service, or a future queue worker can
`POST /generate` without shelling out to Typer.

### Typer and Rich — the operator door

Typer turns functions into commands. Rich prints a table humans can
read in a terminal. Operators live here. The CLI is allowed to be
pretty. It is not allowed to own parsing.

### LangChain — a chat-model client convenience

LangChain appears mainly as a way to hold an OpenAI-compatible chat
model, especially for local llama.cpp endpoints. LightDocBot does not
use LangChain as an application framework. If you find yourself
building the whole product out of chains, you have missed the graph
and the parsers.

### LangGraph — the workflow runtime

LangGraph appears as the runtime that makes stages explicit. Nodes
have names. Edges have names. Conditional edges encode retry policy.
You could have written a linear script. The graph is how branching
policy stays visible instead of hiding in nested `if` statements that
nobody wants to touch.

### DeepAgents — an optional long-horizon writer

DeepAgents appears as an optional harness, not as the application
kernel. It needs a larger context window. It gets tools. It is the
wrong default on a 4k local GGUF. The package is in
`pyproject.toml` because the seam is real, not because every reader
must enable it on night one.

### httpx — HTTP without putting sockets in core

The LLM adapter talks to OpenAI-compatible servers. Core models must
not import HTTP clients. httpx lives in infrastructure, where messy
I/O belongs.

### llama.cpp, reached over HTTP

Model weights never need to live in the git repository. The local
server speaks a protocol the cloud also speaks. Swapping hosts is a
URL and a mode flag, not a rewrite of `ApiModel`.

### MDWeb, reached over a subprocess

MDWeb remains an external static-site generator behind
`MdWebCliAdapter`. LightDocBot refuses to re-implement theming and
navigation. Publishing is a seam. Treat it as a seam in your own
agent too, even if you pick a different generator.

### Python 3.11+ and src layout

`requires-python = ">=3.11"` is how `Path | None` type hints stay
honest. The setuptools config finds packages under `src/`. Tests put
`src` on `pythonpath`. These are unglamorous choices that keep
imports predictable. Predictable imports are how a beginner can open
one file and follow a name.

### The pattern behind the names

You might change model hosts. You might change HTML renderers. You
might add languages. You are less likely to abandon the idea of a
structured `ApiModel`. Build your own agent around that kind of
stability. If a library cannot be introduced at a seam, it is
probably trying to become your architecture. Politely decline.

---

## 1.7 Repository layout as a teaching map

Under `src/lightdocbot/` you will find `core`, `application`,
`infrastructure`, `composition`, `api`, and `main.py`. The dependency
rule is the map legend: `core` never imports infrastructure.
Application code depends on ports. Infrastructure implements ports.
Composition wires implementations into the orchestrator. API and CLI
translate user intent into domain requests.

When you build from scratch, create this skeleton earlier than feels
necessary. A single `agent.py` file can produce a demo quickly and a
maintenance problem even more quickly. The LightDocBot layout exists
so that a parser change does not force a FastAPI rewrite, and a theme
change in MDWeb does not force a prompt rewrite.

### A tree you can keep in notes

```text
LightDocBot/
  config/
    default.yaml
    local.yaml.example
  samples/
    python_toy/
    csharp_toy/
    cpp_toy/
  src/lightdocbot/
    main.py                 # Typer CLI
    api/                    # FastAPI door
    composition/            # wiring only
    core/                   # models, ports, enums
    application/            # orchestrator, graph, writers
    infrastructure/         # parsers, scanner, LLM, MDWeb, Markdown
  tests/
  docs/book/                # this ebook
  pyproject.toml
```

If a file you want to change is not on this tree, ask whether it is
output (`docs_out/`), cache, or a vendor theme. Do not refactor
output.

### `core` — meaning that should survive a library swap

`core/enums.py` names languages, symbol kinds, job statuses, page
kinds, writer modes, and LLM modes. Enums are vocabulary. If you let
strings like `"python"` wander through the codebase, you will
misspell them in the dark.

`core/models/` holds `ApiModel`, `DocJobRequest`, `DocJobResult`,
`PagePlan`, scan results, and settings shapes. These are the
sentences of the domain.

`core/ports/` holds `IProjectScanner`, `ILanguageParser`,
`IParserRegistry`, `ILlmProvider`, `IMarkdownEmitter`,
`IMarkdownValidator`, and `ISiteGenerator`. If you cannot name a
capability without naming a vendor, the port is too concrete.

Forbidden in `core`: `httpx`, FastAPI types, Typer, `subprocess`,
prompt strings that belong to a writer, filesystem policy beyond
`Path` fields on models.

### `application` — use cases and workflow

`application/services/documentation_orchestrator.py` is the facade.
`application/services/api_model_builder.py` merges parse results.
`application/services/page_planner.py` decides pages.

`application/pipeline/` is the LangGraph collaboration: `graph.py`
assembles nodes, `nodes.py` implements stages, `state.py` types the
bag of facts that travels.

`application/agents/` is the optional narrator. `doc_writer.py` is a
facade over compact and deep. `compact_writer.py` is the default.
`tools.py` and `prompts.py` serve deep mode.

Application code may depend on ports and core models. It should not
construct a `PythonParser()` directly. That construction is
composition’s job, or a registry default used at wiring time.

### `infrastructure` — the messy world

`infrastructure/scanning/project_scanner.py` walks disks.

`infrastructure/parsing/` holds `PythonParser`, `CSharpParser`,
`CppParser`, a small `base.py`, and `parser_registry.py`. This is
where language law lives.

`infrastructure/llm/` wraps OpenAI-compatible HTTP and a factory that
selects local or cloud.

`infrastructure/markdown/` emits and validates Markdown.

`infrastructure/mdweb/cli_adapter.py` shells out.

`infrastructure/config_loader.py` merges YAML and environment.

Adapters are allowed to be messy. They are not allowed to redefine
what a module is. If you find an adapter inventing a second
`ApiModel`, stop.

### `composition` — the only place that knows everyone

```python
# from src/lightdocbot/composition/container.py
def build_container(config_path: Path | None = None) -> AppContainer:
    settings = load_settings(config_path)
    scanner = ProjectScanner(settings.scanning)
    registry = ParserRegistry.with_defaults()
    emitter = MarkdownSiteBuilder()
    validator = MarkdownSiteValidator()
    site_generator = MdWebCliAdapter(settings.mdweb)
    llm_factory = LlmProviderFactory(settings.llm)
    orchestrator = DocumentationOrchestrator(
        settings=settings,
        scanner=scanner,
        parser_registry=registry,
        emitter=emitter,
        validator=validator,
        site_generator=site_generator,
        llm_factory=llm_factory,
    )
    return AppContainer(settings=settings, orchestrator=orchestrator)
```

That function is a wiring diagram in Python. Tests can build a
narrower container. The API can hold one container for process
lifetime. The CLI can build a container per invocation. Avoid magic
DI frameworks at the beginning of an agent project unless your team
already depends on them. The wiring map is documentation.

### `api` and `main.py` — translators

`api/app.py` creates FastAPI routes. `api/schemas.py` is the HTTP
vocabulary, intentionally close to but not identical with
`DocJobRequest` (paths as strings, because JSON). `main.py` is Typer.
Neither file should grow a second orchestrator.

### `samples/` — labs, not production trophies

`python_toy` is the default first run. `csharp_toy` is one
`Calculator.cs` file in namespace `LightDocBot.Samples.CSharp`.
`cpp_toy` splits `include/calculator.hpp` and `src/calculator.cpp`.
They are small so you can hold the public API in your head while the
pipeline invents pages. If you “improve” the samples into a real
business domain, you will make the book harder to teach. Add a fourth
sample instead.

### `config/` — portable versus local

Committed defaults are boring on purpose. Local overrides are
gitignored on purpose. `.env.example` shows secret names without
secret values. If you commit a key, you will rotate it, and this
chapter will not be sympathetic.

### `tests/` — executable sentences

You do not need a green suite to finish this chapter. You do need to
know tests exist. A test that runs the orchestrator with `--skip-llm`
semantics is often a clearer sentence than a paragraph about
fallbacks.

### `docs/` — several doors for several readers

`README.md` is the operator door. `TUTORIAL.md` is a shorter
build-along. `docs/index.html` is a project overview page.
`docs/book/` is this long form. If they disagree, trust
`src/lightdocbot/` and treat prose as a guided tour that may lag a
refactor.

### How to read a file through the map

When you open a file, ask four questions:

1. Which layer is this (`core`, `application`, `infrastructure`,
   `composition`, `api`)?
2. What port, if any, does it implement or consume?
3. What happens to a documentation job if I delete this file?
4. Would a model host change force me to edit this file?

If the answer to (4) is yes and the file is in `core/models/api.py`,
something has gone wrong. If the answer is yes and the file is
`infrastructure/llm/openai_compatible.py`, something has gone right.

---

## 1.8 A mental model, and what you should be able to do after this chapter

Hold three sentences while you read the rest of the book.

1. Parsers produce facts.
2. Writers produce prose that must respect those facts.
3. MDWeb produces a website from Markdown that already obeys
   publishing conventions.

Almost every later design argument is a debate about which sentence
owns a particular responsibility.

If a feature request says “make the docs funnier,” that belongs to
writers. If it says “support Rust public modules,” that belongs to
parsers and the registry. If it says “change the sidebar theme,” that
belongs to MDWeb or its adapter settings. Agents become messy when
those sentences collapse into one blob called “just ask the model.”

### A sticky-note version of the pipeline

```text
source tree
    → scan (files)
        → parse (ApiModel)
            → plan (PagePlan)
                → write baseline Markdown
                    → optional LLM enrich
                        → validate
                            → optional MDWeb HTML
                                → DocJobResult
```

CLI and HTTP both enter at the top by constructing a `DocJobRequest`.
They both leave at the bottom with a `DocJobResult`. The optional
agent lives inside “optional LLM enrich.” Everything else is a
program you could explain to a skeptical compiler engineer.

### A sticky-note version of privacy

Facts are extracted on your machine. Narration may stay on your
machine (local mode) or travel (cloud mode). Source files are not
the prompt in compact mode; structured facts plus one page of
Markdown are the prompt. Deep mode can read pages through tools, still
not a raw dump of `.venv`.

### A sticky-note version of failure

Model down: baseline still publishes.
Deep mode too big: fall back toward compact, or skip.
Empty completion: keep the draft, log a warning.
MDWeb missing: `--skip-html`.
Validation unhappy: retry or restore baseline.
Parser miss: fix the parser, do not prompt the miss away.

### Checklist: after this chapter you should be able to

- Explain, in your own words, why LightDocBot refuses to treat the
  LLM as the sole source of API signatures.
- Narrate one documentation job from scan to HTML without looking at
  code, using the stage names in `graph.py`.
- Point at where CLI and HTTP meet (`DocumentationOrchestrator.run`).
- Say which package owns domain meaning (`core`) and which package
  owns I/O (`infrastructure`).
- Distinguish chat, tools, and orchestration without mixing the three
  words.
- Name the three product goals: hybrid extraction, local-first
  inference, teachability.
- Sketch the first folders of your own agent before installing any AI
  framework: `core`, `application`, `infrastructure`, `composition`,
  and two doors.
- Open `samples/python_toy/calculator/ops.py` and predict the type
  page well enough to notice a hallucinated `multiply`.
- Explain why `--skip-llm` is a product feature.
- Explain why compact mode exists without sneering at deep mode.
- List the five deep-writer tools and why the workshop is small.
- Recognize a bad enrichment that changes a signature.
- Know that MDWeb is a subprocess seam, not a prompt.
- Know that `config/default.yaml` is portable and `local.yaml` is
  not committed.

If you cannot tick most of those boxes, do not rush to Chapter 2.
Re-run the deterministic generate command. Re-read section 1.2’s
before and after. The architecture chapter will not save you from a
fuzzy problem statement.

### Exercises that close the chapter

Exercise 1. Write five sentences: what problem a docs agent solves,
what hybrid extraction is, what an agent is, what a tool is, and how
orchestration differs from chat. Do not look back until you have
tried.

Exercise 2. On paper, invent a bad API page for `divide` that a naive
model might write. Then open the real module page after a
`--skip-llm` run and list every difference that matters to a caller.

Exercise 3. Open `src/lightdocbot/core/ports/` and read only the file
names. Guess the capability of each port. Then match your guesses to
the wiring in `build_container`.

Exercise 4. Trace `generate_cmd` to `orchestrator.run` to
`graph.invoke` with your finger. Write the stage list from memory.

Exercise 5. Tell a rubber duck why a fourth language starts as a
parser class and a registry line, not as a new prompt. If you can do
that, you are ready to treat this repository as a classroom instead
of as a magic trick.

Exercise 6. If your environment is ready, run:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm
```

Then open `docs_out/markdown/python/python_toy.calculator.ops/types/Calculator.md`
and check it against `ops.py`. That comparison is the whole product,
compressed into two files.

### Looking forward

Chapter 2 turns this product story into an architecture you can
implement: dependency rules, data flow, ports, composition,
configuration layers, and failure behavior. It will assume you
already believe the three sticky-note sentences. If you do not
believe them yet, stay here until a generated signature and a source
signature agree, and a hallucinated `multiply` feels like vandalism
rather than help.

The classroom is still the repository. The next chapter is still a
guide who keeps saying “look at this file.” You now know which file
to look at first: the toy calculator, the `ApiModel`, and the graph
that refuses to let a language model take the census.
