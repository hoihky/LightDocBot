---
title: Front Matter
order: 0
---

# Building LightDocBot: A Beginner's Classroom for Documentation Agents

**A bilingual teaching book that walks you from “I have never built an
agent” to “I can explain, run, and extend a real Python documentation
agent,” using the LightDocBot repository as the classroom.**

This front matter is not filler. It is the map you will need when later
chapters name ports, writers, scanners, and graphs. If you skip it, the
rest of the book still makes sense as a tour of files. If you read it,
the same files start to look like decisions you could make again on a
blank repository of your own.

Take your time here. The later chapters assume that you already know
what an agent is, how a tool differs from a chat reply, why
orchestration is not the same as conversation, and how the tiny sample
projects in this repository map onto the chapters that follow. Those
ideas are ordinary once you have lived with them. They are not ordinary
on day one.

---

## A letter to the reader who has never built an agent

If the phrase “AI agent” still feels like marketing, you are in the
right place. This book does not assume that you have trained a model,
rented a GPU, or memorized a framework’s getting-started page. It
assumes something smaller and more useful: you can open a Python file,
read a function, and stay curious when a name looks unfamiliar.

An agent, in the sense this book uses, is a program that can take a
goal, look at the world through tools, and take a sequence of actions
until the goal is met or the program honestly gives up. That sentence
is easy to recite and easy to misunderstand. A chatbot that answers
questions in a single reply is not yet an agent. A script that always
runs the same five functions in the same order is not yet an agent
either, although it may be a perfectly good program. An agent sits in
the awkward middle: it has a procedure, it has tools, and it may ask a
language model to choose among those tools when language is the right
way to decide.

LightDocBot lives in that middle on purpose. Some of its work is a
fixed procedure: scan a tree, parse symbols, plan pages, write
Markdown, validate, maybe render HTML. Some of its work is linguistic:
improve a page of API reference so a human can read it. The procedure
is orchestration. The linguistic part is where a model earns its keep.
Keeping those two kinds of work separate is the first habit this book
tries to teach.

You do not need to believe that agents will replace programmers. You
only need to believe that a documentation job is a real job with real
failure modes, and that a language model is a useful coworker only when
you give it a role that matches its strengths.

If you have built agents before, you can treat this letter as a
calibration. LightDocBot is small. It is not a research platform. It is
not a multi-user SaaS. It is a teachable system that still has seams,
fallbacks, and an opinion about truth. That opinion is simple: the
source tree is the authority for signatures, and the model is a guest
writer who must not invent methods.

---

## Why this book exists

### The demo that stopped too early

Plenty of agent introductions follow the same arc. A notebook imports a
chat client. A tool is registered. A prompt says “you are a helpful
assistant.” The demo searches a folder or fetches a web page. The
audience applauds because the model appeared to do something. Then the
notebook ends.

That ending is where this book begins. A documentation agent that
cannot survive a private repository, a missing model server, a C#
file, a validation error, or a second entry surface is not yet a
system. It is a conversation with extra steps. LightDocBot was built
to show the extra steps that usually stay off camera: typed job
objects, ports, adapters, a composition root, a deterministic
baseline, two writer modes, and a publishing seam that is not the
model’s problem.

The extra steps are not bureaucracy. They are how you keep a small
local model from becoming the only source of truth. They are how you
keep a CLI and an HTTP API from drifting into two different products.
They are how you keep a C++ parser change from forcing a FastAPI
rewrite.

### Why a documentation agent is a good first serious agent

Documentation is an unusually honest domain for learning agents. The
inputs are files on disk. The outputs are files on disk. You can open
both with an editor. You can compare a generated signature with the
source that produced it. You can run the same job with the model
switched off and still get a useful site. That last property is rare
in agent demos and precious in a classroom.

If you were learning agents by building a travel planner, you would
spend a lot of time arguing with booking APIs and fake itineraries. If
you were learning by building a chatbot over your email, you would
spend a lot of time on privacy theater and retrieval. A documentation
agent still has those flavors of difficulty, but it also has a
grading rubric you can see: did the page name the method that actually
exists?

LightDocBot chooses API reference rather than tutorial prose as its
primary product. Tutorial prose is a wonderful human craft. API
reference is a contract. Contracts are a better first assignment for
an agent because you can say, without much philosophy, when the agent
is wrong.

### What “from first principles” means in this classroom

The phrase is easy to abuse. This book does not ask you to re-derive
transformers on a whiteboard. It does not ask you to implement a
tokenizer. First principles, here, means that you should be able to
answer “why does this file exist?” without pointing at a fashion.

Why is there a `DocJobRequest`? Because both the CLI and the HTTP API
need a domain-shaped job, not a pile of flags. Why is there an
`ILanguageParser` port? Because Python, C#, and C++ should not force
three different documentation engines. Why is there a compact writer
and a deep writer? Because a small local context window and a large
tool-calling loop are different animals wearing the same “LLM” label.

When a later chapter introduces LangGraph or Typer or llama.cpp, the
library is a means. The principle is the seam: workflow runtime,
operator interface, model host. If you remember the seam, you can
replace the library. If you remember only the import, you are stuck
with whoever published the tutorial you copied.

### What this book is not trying to be

It is not a comprehensive catalog of every agent framework. It is not
a benchmark paper. It is not a claim that local models already match
the largest cloud models on every writing task. It is not a promise
that the C# and C++ parsers will understand every dialect, every
macro, and every clever preprocessor trick in a twenty-year codebase.

It is also not a substitute for reading the source. The chapters
narrate. The repository decides. When they disagree, trust the files
in `src/lightdocbot/` and treat the book as a guided tour that may
lag a refactor.

---

## Who this book is for

### The curious Python beginner

You can already write functions, classes, and a little command-line
code. You may have called an HTTP API. You may not have heard of
Pydantic settings, LangGraph state, or a composition root. You are
willing to read a file twice. This book was written with you in the
front row.

You will meet new words at a walking pace. When a word is a LightDocBot
convention, the book will say so. When a word is ordinary software
design, the book will still say so, because “ordinary” is not the same
as “already known.”

A beginner path through this book looks like this: read this front
matter, read Chapter 1 as a story, read Chapter 2 as a map, then slow
down for FastAPI and Pydantic because those chapters make the typed
boundaries visible. You can skim DeepAgents on the first pass if
compact mode is the only writer you plan to run. You should not skim
the parser chapter if you want to add a language later.

### The engineer who needs an internal documentation bot

You already ship software. You are tired of API pages that rot. You
do not want to paste a private monorepo into a cloud chat box. You
want a job you can run on a laptop, a result you can review in git,
and an architecture a teammate can extend without a week of archaeology.

Your path is more impatient and that is allowed. Read the conventions
in this front matter, run `samples/python_toy` with `--skip-llm`, read
the overview and architecture chapters, then jump to the stack chapter
that matches the seam you need to change: the CLI, the model host, the
HTML generator, or the parsers.

### The agent learner tired of toy notebooks

You have already built a ReAct loop in a colab. You want to see what
happens when the loop is not the application. LightDocBot keeps the
loop optional. The application is a documentation procedure with a
facade. That difference is the reason this repository exists as a
book instead of as another notebook.

Your path can start at Chapter 4 and Chapter 5 if you already know
HTTP and CLI surfaces. Come back to Chapter 3 when a settings object
or a request schema surprises you. The surprise is usually a boundary
you skipped.

### The teammate who must extend parsers or prompts

You have been asked to support another language, tighten a prompt, or
explain why compact mode exists. You need names that match files. This
book’s later chapters are written so you can point at
`infrastructure/parsing/` and `application/agents/` without waving at
the whole tree.

Your path is surgical. Use the sample map below, read the conventions,
then go to the parser chapter or the writer chapters with the sample
that matches the language you care about.

### Who may want a different starting point

If you have never written Python at all, start with a short Python
tutorial first. This book will teach you agents, not indentation. If
you only want to generate docs and never read design, the project
`README.md` and `TUTORIAL.md` are shorter. If you need a production
service with queues, authentication, and multi-tenant billing, this
codebase will teach you seams, not that entire product.

---

## Prerequisites for absolute beginners

### You do not need to be an AI researcher

You do not need a paper on attention. You do not need to know how a
GGUF file stores weights. You do not need to implement backpropagation.
You need a working Python 3.11 or newer interpreter, a text editor, and
patience enough to run a command twice when the first run explains a
missing folder.

Think of a language model, for this book, as a very fluent intern who
has read a lot of text and has no built-in access to your disk. The
intern can draft paragraphs. The intern cannot be trusted to inventory
your public methods unless you hand over a structured list. LightDocBot
is the senior engineer who prepares that list before asking for prose.

### What you should already know in Python

You should recognize a function definition, a class, an import, and a
path. You should be able to create a virtual environment and install a
package. You should not panic when you see a type hint such as
`Path | None`. You should have a vague picture of JSON, because the
HTTP API speaks JSON, and a vague picture of YAML, because the config
files speak YAML.

If `async` is still foggy, you can still read this book. LightDocBot’s
teaching path does not require you to write async parsers. If
decorators look like magic, pause in the FastAPI and Typer chapters;
those chapters will treat decorators as labels on functions, not as
spells.

### What you can learn as you go

Pydantic models, FastAPI routes, Typer commands, LangGraph nodes,
llama.cpp’s OpenAI-compatible HTTP surface, and MDWeb’s static site
conventions are all introduced in context. You are not expected to
arrive with them. You are expected to keep the repository open so each
new name has a file.

### What is an agent?

Let us slow down, because this word is used to mean at least three
different things in casual conversation.

Sometimes people say “agent” when they mean “a chat model with a
persona.” That is a prompt. Sometimes they say “agent” when they mean
“a program that calls a model in a loop until a stop condition.” That
is closer. Sometimes they say “agent” when they mean “any automation
that uses AI.” That last usage is so broad it stops being a design
word.

This book uses a narrower meaning. An agent is a program that can:

1. accept a goal in a form the rest of the system understands,
2. observe the world through tools or earlier pipeline stages,
3. choose or follow actions that change files, call services, or
   produce messages,
4. stop with a result that a caller can inspect.

LightDocBot’s writer, especially in deep mode, is an agent in that
sense. LightDocBot as a whole is an application that contains an
optional agent. That distinction matters. If you call the entire
pipeline “the agent,” you will be tempted to let the model scan the
tree, invent the page plan, and render HTML by improvisation. The
repository refuses that temptation.

#### A kitchen analogy

Imagine a restaurant ticket: “table four, vegetarian lasagna, no
cheese.” The kitchen does not hold a philosophical conversation about
lasagna. It follows a procedure. Someone checks the walk-in. Someone
starts the sauce. Someone plates. A language model, in this analogy, is
not the entire kitchen. It is the person who writes the chalkboard
description of the dish after the dish exists. If you let the chalkboard
writer invent ingredients that were never cooked, diners will complain,
and they will be right.

LightDocBot’s parsers are the cooks who actually inspect the walk-in.
The page planner is the person who decides which plates leave the
kitchen. The compact writer is a chalkboard editor who revises one
description at a time. The deep writer is a more ambitious chalkboard
editor with permission to walk around and check tickets, still not
permission to invent a second kitchen.

#### A library analogy

A junior librarian is asked to produce a catalog for a small special
collection. A naive approach is to sit in a chair and write essays
about “what books this library probably has.” A better approach is to
walk the shelves, copy down titles and call numbers, then write short
blurbs. LightDocBot walks the shelves first. The blurbs come second.
If the blurb writer is out sick, the catalog of titles still exists.

#### The three parts: observe, decide, act

Observation in LightDocBot is mostly mechanical: a scanner lists
files, parsers extract symbols, validators read Markdown. Decision is
sometimes mechanical (which parser owns this extension?) and sometimes
linguistic (how should this paragraph explain `divide`?). Action is
writing files, calling MDWeb, or returning a `DocJobResult`.

Beginners often bundle all three into “ask the model.” Unbundling them
is the skill.

#### Micro-example: a program that only chats

The following teaching snippet is not LightDocBot. It is a cartoon of
the demo that this book is trying to outgrow.

```python
# teaching snippet: chat is not a documentation agent
from getpass import getpass

question = "Document the Calculator class in this repository."
reply = pretend_chat_model(question)
print(reply)
```

The cartoon has no file list, no signature object, no output path, and
no way to notice that the model invented `multiply`. It can still
impress a hallway demo. It cannot be the architecture of a product
that other engineers must trust.

#### Micro-example: a tiny agent-shaped loop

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

Even this cartoon is already more honest than a single chat call. It
still lets the model own sequencing. LightDocBot’s outer pipeline does
not. The outer pipeline is a graph of named stages. Only the writer
stage may look like a loop of tool calls, and even then only in deep
mode.

### What is a tool?

A tool is a function the model is allowed to request, with a name, a
purpose, and a typed or documented argument list. In LightDocBot, deep
writer tools include operations such as listing planned pages,
inspecting a symbol from the structured API model, and writing a
Markdown page. Those tools are not a general operating-system shell.
They are a small workshop.

A tool is not “anything the model might do.” If the model prints a
sentence that looks like a function call, and your program does not
actually run a function, you do not have a tool. You have a style of
prose. Tools exist only when your code exposes them and honors them.

#### Tools are contracts

When LightDocBot’s writer asks for a symbol, it should receive the
symbol that parsers already extracted, not a guess. That is a contract.
When it writes a page, the emitter should place the file where the
page plan said the file belongs. That is also a contract. Broken
contracts are worse than a blunt deterministic page, because they
teach the rest of the system to trust theater.

#### Teaching snippet: a tool-shaped function

```python
# teaching snippet: a tool is an ordinary function with a job
def get_symbol(api_model, qualified_name: str) -> dict | None:
    """Return one type or module from the structured model."""
    found = api_model.find_type(qualified_name)
    if found is not None:
        return found.model_dump()
    module = api_model.find_module(qualified_name)
    if module is None:
        return None
    return module.model_dump()
```

The real tools in `application/agents/tools.py` are richer, but the
idea is the same. The model does not rummage through Python objects by
magic. Your code hands it a peephole.

### Orchestration versus chat

This is the prerequisite that saves the most pain later.

Chat is a conversation. You send messages. You receive messages. The
state of the world is mostly the transcript. Orchestration is a
procedure. You have stages, names, inputs, and policies for failure.
The state of the world is a job object plus whatever those stages
wrote to disk.

A documentation product needs orchestration even if it also chats. You
cannot afford to rediscover the file list in every paragraph. You
cannot afford to let a poetic model skip validation because the prose
felt complete. LightDocBot therefore uses LangGraph as a workflow
runtime for the job, and it uses a chat model inside the writer stage
when narration is requested.

#### A ticket-system analogy

Chat is talking to the chef. Orchestration is the ticket rail. In a
busy kitchen you still talk, but the rail is how work moves. If you
remove the rail and keep only the conversation, you will lose tickets.
If you keep only the rail and never talk, you can still plate food,
just with a blander chalkboard. LightDocBot can run that blander path
with `--skip-llm`.

#### Common misconception: “the model is the program”

The model is a component. The program is the Python package that
decides when the model is allowed to speak. If you invert that, every
bug becomes a prompt bug, and prompt bugs are famously hard to
regression-test. LightDocBot puts testable work in parsers, planners,
and validators so that prompt bugs have a smaller blast radius.

#### Common misconception: “orchestration means you are not building an agent”

You are building an application that may contain an agent. That is a
more professional sentence than “I built an agent” if the agent is
only one stage. Interview culture sometimes rewards the shorter
sentence. This book rewards the accurate one.

#### Try this: say the difference out loud

Before you continue, say two sentences in your own words:

- Chat is how a model talks.
- Orchestration is how a job proceeds.

If those sentences feel too simple, good. Simple is the point. Later
chapters will add nodes and retries without replacing those sentences.

### Local models versus cloud models, in beginner terms

A local model, in LightDocBot’s default story, is a program such as
`llama-server` running on your machine, exposing an HTTP interface
that looks like OpenAI’s chat API. Your source never has to leave the
laptop. A cloud model is a remote HTTP API that you enable on purpose,
usually with an API key in a gitignored `.env` file.

Neither mode changes the parsers. That is the whole privacy lesson in
one line. Facts are extracted at home either way. Only narration
crosses the network, and only if you choose cloud mode.

### Markdown as a beginner-friendly interchange format

LightDocBot does not ask the model to emit a binary website. It asks
writers to produce Markdown pages that already include YAML front
matter, headings, and relative links. MDWeb then turns that folder
into HTML. Beginners should love this, because you can read the
intermediate product. If HTML looks wrong, you can open the Markdown
and see whether the mistake happened before publishing.

---

## How to read this book

### Keep the repository open beside the prose

This is a book about a codebase. When a chapter names
`DocumentationOrchestrator`, open
`src/lightdocbot/application/services/documentation_orchestrator.py`
and read `run`. When a chapter names compact mode, open
`application/agents/compact_writer.py`. When a chapter names a sample,
open the sample, not a memory of some other calculator tutorial you
once saw on the internet.

Reading without the tree is how these chapters collapse into slogans.
Reading with the tree is how they become a craft.

### The three parts of the book

Part 1 is orientation. It contains this front matter, the product
overview, and the high-level architecture. You should read it even if
you are impatient. Without the mental model, Part 2 feels like a
grocery list of libraries.

Part 2 is the technology stack taught through LightDocBot’s actual
seams. FastAPI and Pydantic come first because they make typed
boundaries visible. LangChain and LangGraph come next because they
show how conversation and workflow differ. DeepAgents, Typer,
llama.cpp, and MDWeb follow as specialized seams you will almost
certainly need when you build a similar agent.

Part 3 returns to design. It covers the pattern catalog, the language
parsers, and a full documentation-generation walkthrough. If Part 2 is
“how the tools work,” Part 3 is “how the agent thinks in stages.”

The back matter is a glossary and file index. Use it when a name
returns and you cannot remember which package owns it.

### Suggested speeds

A first sitting can cover this front matter and Chapter 1. A second
sitting can cover architecture. Stack chapters can be one per sitting
if you also open the matching tests. Parser and generation chapters
deserve a sitting each, because they are where the product becomes
tangible.

Do not binge the stack chapters as if they were collectible stickers.
Each library is introduced because LightDocBot needed a seam, not
because the book is trying to stamp your passport.

### When you may skip ahead

Skip DeepAgents on the first read if you will only run compact mode.
Skip MDWeb details if you only want Markdown. Skip C++ parser notes if
you are here for Python. Do not skip the hybrid-extraction story in
Chapter 1. Every later shortcut depends on it.

### When you should not skip

Do not skip `--skip-llm` as a first run. Do not skip the difference
between ports and adapters. Do not skip the fact that CLI and HTTP
share one facade. Those three ideas prevent a surprising number of
“why is my rewrite a mess?” moments.

### How exercises work

Exercises in this book are small. They ask you to run a command, open
a file, predict an output, or write a few lines in a scratch buffer.
They are not a hidden second textbook. If an exercise would require a
cloud key, it will say so and offer an offline variant.

### How code blocks work

Code blocks are either quoted or adapted from this repository, or they
are original teaching snippets written for the book. Teaching snippets
are labeled as such. They exist to isolate one idea. They should not
be pasted into `src/lightdocbot/` as if they were missing production
files.

When a block is real LightDocBot code, the surrounding prose will tell
you the module. Read the module. The book will not reprint entire
files.

### A reading ritual that works

1. Skim the section headings.
2. Read the paragraphs without copying anything.
3. Open the named file and find the named symbol.
4. Run a tiny related command if one exists.
5. Write one sentence in your notes that starts with “This exists
   because…”

If you cannot finish that sentence, the section is not done, even if
your eyes reached the next heading.

---

## How LightDocBot samples map to chapters

The repository ships three toy projects under `samples/`. They are
deliberately small. Their job is not to impress you with domain
complexity. Their job is to be small enough that you can hold the
entire public API in your head while you watch the pipeline invent
pages.

### `samples/python_toy`

This sample is a tiny calculator package. `calculator/ops.py` defines
`add`, `divide`, and a `Calculator` class with an accumulator. It is
the default first run. Python is the language whose parser is the most
precise, because it uses the standard library `ast` module instead of
a best-effort structural scan.

Use this sample with the overview, architecture, CLI, compact writer,
and documentation-generation chapters. When in doubt, run Python first.

A trimmed reminder of the public surface looks like this:

```python
# from samples/python_toy/calculator/ops.py
def add(left: float, right: float) -> float:
    """Return the sum of two numbers."""
    return left + right


class Calculator:
    """Stateful calculator that tracks the last result."""

    def add(self, amount: float) -> float:
        """Add *amount* to the accumulator and return the new value."""
        ...
```

When Chapter 1 talks about hybrid extraction, this is the “before”
source. The “after” is a Markdown page that still contains `add` and
`divide` even if the model is offline.

### `samples/csharp_toy`

This sample is a single `Calculator.cs` file in the namespace
`LightDocBot.Samples.CSharp`. It has `MathOps` and `Calculator`, with
`///` comments. Use it when you reach the parser chapter and want to
see a language that is not Python. The C# parser is intentionally
practical. It is not Roslyn. The book will not pretend otherwise.

If you are a C# engineer reading this Python project, start here after
the overview. You will recognize the sample more quickly than the
Python package layout, and you will see what “good enough extraction”
looks like when a full compiler API is out of scope.

### `samples/cpp_toy`

This sample splits a header and an implementation:
`include/calculator.hpp` and `src/calculator.cpp`. The documentation
agent cares more about the header, because that is where a C++ public
surface usually lives. Use this sample in the parser chapter and
whenever you want to talk about why scanning `.cpp` files without
headers can miss the story a human wants to read.

### Chapter-by-chapter sample usage

Chapter 0, this front matter, asks you to know the samples exist and
to prefer Python for your first command.

Chapter 1 uses `python_toy` as the walkthrough narrative and mentions
the other two as proof that the product is multi-language.

Chapter 2 uses all three only as a reminder that the scanner’s
extension list is not a toy.

Chapter 3 can use any sample, because FastAPI and Pydantic care about
`DocJobRequest`, not about `add`.

Chapter 4 and Chapter 5 can stay on `python_toy` while you learn
graphs and writers. Deep mode is easier to reason about when the page
plan is tiny.

Chapter 6, the Typer CLI chapter, should be read with the generate
command pointed at `python_toy` and then, if you have time, at
`csharp_toy` to see the language list change.

Chapter 7, llama.cpp, does not need a sample change. It needs a
running local server. Keep using `python_toy` so you can tell model
failures apart from parser failures.

Chapter 8, MDWeb and configuration, cares about output directories
more than about which sample you chose. Still use `python_toy` first
so the Markdown tree is small enough to inspect.

Chapter 9, patterns and orchestration, should be read with the
repository tree, not with a sample, except when you want to watch the
facade run.

Chapter 10, language parsers, is the chapter that needs all three
samples. Do not skip C# and C++ here even if you never write those
languages. The Strategy pattern only becomes real when a second and
third strategy exist.

Chapter 11, documentation generation, should start with
`--skip-llm` on `python_toy`, then enable compact enrichment if a
model server is available, then try HTML if MDWeb is available.

The back matter will point back at these samples as index entries.

### A mapping you can keep in notes

- Want a first success? `python_toy` plus `--skip-llm`.
- Want to see comments survive? `csharp_toy` plus the C# parser.
- Want to see headers matter? `cpp_toy` plus the C++ parser.
- Want to see orchestration? any sample plus the graph module.
- Want to see the agent loop? `python_toy` plus `writer_mode: deep`
  on a model that actually has room for tools.

---

## Conventions used throughout this book

Books about software rot when they use the same English word for five
different ideas. This section pins down the words LightDocBot uses on
purpose. Later chapters will repeat them without re-defining them
every time.

### Ports and adapters

A **port** is an abstract interface under `src/lightdocbot/core/ports`.
It names a capability the application needs without naming a vendor
library. `IProjectScanner`, `ILanguageParser`, `ILlmProvider`,
`IMarkdownEmitter`, `IMarkdownValidator`, and `ISiteGenerator` are
ports.

An **adapter** is a concrete implementation under
`src/lightdocbot/infrastructure`. `ProjectScanner` walks a real
filesystem. `PythonParser` uses `ast`. `OpenAiCompatibleProvider`
talks HTTP. `MdWebCliAdapter` starts a subprocess. Adapters are
allowed to be messy. Ports should stay calm.

The wall-socket analogy is almost too simple, which is why it works.
The lamp depends on a socket shape, not on a particular power plant.
If you rewire the house, the lamp should still plug in. If you find
the application importing `httpx` from a core model, you have let the
lamp depend on the power plant.

### Facade and job objects

The **facade** is `DocumentationOrchestrator`. CLI and HTTP both end
there. They do not assemble graphs themselves.

A **job** is a `DocJobRequest` going in and a `DocJobResult` coming
out. If you add a third entry surface, such as a queue worker, it
should translate into the same request object. That is how you avoid
three documentation engines.

### Compact versus deep

**Compact** mode enriches one Markdown page at a time with a small
prompt. It is the default. It fits local models with modest context
windows. It does not run a multi-tool loop.

**Deep** mode uses a DeepAgents-style harness with tools. It needs a
larger context window. It is optional. It is not the application
kernel. If a tutorial you read elsewhere treats a tool loop as the
entire product, pause and remember this convention.

### Local versus cloud

**Local** mode means an OpenAI-compatible server you run, typically
llama.cpp’s HTTP interface at a URL such as
`http://127.0.0.1:8080/v1`. **Cloud** mode means a remote OpenAI-
compatible API enabled on purpose. The parsers do not change. The
writer’s HTTP destination does.

### Deterministic baseline

The **deterministic baseline** is the Markdown the system can write
with the model switched off. It already has front matter, headings,
signatures, parameter tables, and links. Enrichment is optional paint.
If paint fails, the house should still stand.

### Skip flags

`--skip-llm` means “do not call a model.” `--skip-html` means “do not
call MDWeb.” They are first-class product features, not debug hacks.
A documentation agent that cannot skip a flaky coworker is not ready
for a laptop.

### MDWeb

**MDWeb** is an external static-site generator. LightDocBot does not
reimplement theming. It writes Markdown that MDWeb understands and
then shells out. When the book says “publishing,” it usually means
this seam.

### Teaching snippets versus repository code

If a listing is labeled as a teaching snippet, it was authored for
this book. If a listing names a module path under `src/lightdocbot/`,
it is quoting or adapting this repository. Do not mix those two kinds
of code in your mental model of what is already implemented.

---

## How to set up your reading environment

You can read the prose on a phone. You cannot do the exercises on a
phone. Set up a laptop directory and keep it for the whole book.

### Install Python and create a virtual environment

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

The last command installs LightDocBot in editable mode plus the
development extras such as pytest. Editable mode matters. When you
read a parser and change a comment, you want the CLI to see the
change without a reinstall ritual.

### Copy local configuration without committing secrets

```bash
cp config/local.yaml.example config/local.yaml
```

`config/default.yaml` is portable and committed. `config/local.yaml`
is machine-local and gitignored. Put model ids, ports, and
repo-relative MDWeb paths in the local file. Put API keys in `.env`,
also gitignored. If you commit a key, you will spend an afternoon
rotating it. The book will not be sympathetic, but it will be
accurate.

A portable fragment from the committed defaults looks like this:

```yaml
# from config/default.yaml
llm:
  mode: local
  local:
    base_url: http://127.0.0.1:8080/v1
    model: local-model
agent:
  writer_mode: compact
```

Your `local.yaml` should replace `local-model` with an id that
`GET /v1/models` actually returns once a server is running.

### First run: deterministic docs, no model, no HTML

```bash
lightdocbot generate samples/python_toy \
  --markdown-dir docs_out/markdown \
  --skip-html --skip-llm
```

This command is the handshake between you and the book. If it works,
you have a Markdown tree you can open. If it fails, fix the
environment before you debug prompts. Prompt debugging on top of a
broken install is how people decide that agents are mystical.

Open `docs_out/markdown/index.md` after the run. You should see a site
index that mentions Python and the calculator module. That file is
your proof that parsers and planners work without a model.

### Optional: a local llama.cpp server

Only do this when you want enrichment. Start a server with your GGUF
weights, then curl the models endpoint, then paste the model id into
`config/local.yaml`. For some Qwen thinking models, you may need
`disable_thinking: true` because the thinking channel can swallow the
visible content. Chapter 7 tells that story in more detail. For now,
treat it as a known sharp edge, not as a personal failure.

Keep `agent.writer_mode: compact` until you have evidence that your
context window can host a tool loop.

### Optional: MDWeb on PATH

HTML is a later reward. If `mdweb` is not installed, keep using
`--skip-html`. The book still has plenty to teach. When you do install
it, prefer a PATH binary or a repo-relative path in `local.yaml`.
Absolute home paths in committed files are how teammates inherit your
laptop layout.

### Optional: the HTTP door

```bash
lightdocbot serve --port 8000
```

Then `GET /health` should look alive. You do not need this for Chapter
1. You will want it for Chapter 3.

### Editor layout

A layout that works:

- left: `src/lightdocbot/`
- center: the chapter Markdown you are reading
- right: `samples/python_toy/` or the output tree
- bottom: a terminal in the virtual environment

If you only have one pane, keep switching to the source. The book is
not a replacement for the source.

### Tests as a reading aid

```bash
pytest
```

You do not need a green suite to read Chapter 1. You do need to know
that tests exist, because later chapters will point at them as
executable examples. A test is often a clearer sentence than a
paragraph.

### Try this: predict, then run

Before you run the deterministic generate command, write down how many
languages you expect to see for `python_toy`. Then run it and look at
the CLI table. If you predicted “one” and the table agrees, you have
already practiced the habit this book wants: inventory before prose.

---

## Honesty about limits

A teaching repository that pretends to be a compiler, a design system,
and a research lab is lying. LightDocBot tells smaller truths.

### Parsers are practical, not perfect

The Python parser is the strongest of the three because the language
gives us `ast`. The C# and C++ parsers are structural scanners. They
understand common public declarations and comments well enough to
teach the architecture and to document the toys. They will miss
clever cases. When they miss, the book will say “the parser missed
this,” not “the model should guess the missing method.” Guessing is
how hallucinated APIs are born.

### Small local models cannot carry every loop

Deep mode is real code. It is not the recommended default on a tiny
context window. If you enable deep mode on a small GGUF and the run
falls back or fails, you have reproduced a design lesson, not broken
your machine. Compact mode exists because that lesson showed up in
real use.

### Thinking channels can look like empty writers

Some models spend their token budget on a reasoning channel and return
little or no `content`. LightDocBot’s local adapter can disable that
behavior when configured to do so. If you see empty enrichment, check
this before rewriting prompts for an afternoon.

### Degraded success is success

A job that writes accurate, plain Markdown while the model server is
down is a success. A job that crashes because the chalkboard writer
is on vacation is a failure of architecture. This book will keep
praising degraded success. That praise is sincere.

### The HTML theme is not the product

If you dislike a sidebar color, that is an MDWeb concern. If you
dislike a missing method, that is a parser concern. If you dislike a
clumsy paragraph, that is a writer concern. Mixing those complaints
is how agents become blobs.

### This book will not invent a more famous codebase

Examples are from LightDocBot, from the toys, or from original
teaching snippets. You will not find a copied tour of some other
company’s documentation stack. That is a limitation and a virtue. The
virtue is honesty. The limitation is that you must still do the work
of carrying these ideas into your own tree.

### Version drift

Library versions move. The `pyproject.toml` in this repository is the
authority for what the code was written against. If a later LangGraph
release renames a helper, believe the code and the tests, then send
the book a mental errata note.

---

## How this book relates to the rest of the docs

`README.md` is the front door for operators. `TUTORIAL.md` is a
shorter build-along. `docs/index.html` is a project overview page.
`docs/tutorial/tutorial.html` is the tutorial rendered through MDWeb.
This ebook is the long form. It assumes you want explanations in
fluent paragraphs, including the boring reasons a file exists.

If you only have an hour, read the README, run `--skip-llm`, and
return. If you have a weekend, read Part 1 fully. If you have a week,
build a fourth parser in a scratch branch and see whether the registry
was telling the truth.

---

## A note on originality and classroom ethics

Every explanation in this ebook is written for LightDocBot. Code
excerpts are taken from this repository or invented here to isolate a
point. Do not paste large passages of this text into another product
manual and call it your own. Do take the architecture, the seams, and
the hybrid-extraction habit into your own agents. That is the intended
use.

If you are an instructor, you can assign the toys as labs. Ask
students to run deterministic mode first and to explain one mismatch
between a generated signature and the source. That assignment teaches
more than a slide that says “do not hallucinate.”

---

## License

LightDocBot’s code is MIT-licensed. Learn from it, fork it, embed it,
and keep copyright notices intact when the license asks you to.

This ebook text lives in the same repository so that it can stay close
to the code it describes. If you republish large passages of the
prose, keep attribution fair. If you quote a short block in a review
or a classroom handout, name the project.

MIT is a permission and a limitation. Permission: you may use the
code. Limitation: nobody is warranting that the parsers will survive
your unusual macros, or that a local model will write prose you love
on the first try.

---

## A short glossary you will need immediately

**Agent.** A program that can use tools or stages to pursue a goal
and then stop with an inspectable result. In this book, often the
writer, not the entire pipeline.

**Tool.** A function the writer is allowed to invoke, with a contract.

**Orchestration.** The named procedure of a job, here a LangGraph
pipeline.

**Chat.** Message in, message out, transcript as state.

**Port.** An application-facing interface for a capability.

**Adapter.** The messy implementation of a port.

**Facade.** `DocumentationOrchestrator.run`.

**Compact writer.** One small prompt per page.

**Deep writer.** Optional multi-tool harness.

**Deterministic baseline.** Signature-accurate Markdown without an
LLM.

**Local mode.** OpenAI-compatible model host on your machine.

**Cloud mode.** Remote OpenAI-compatible host, explicit opt-in.

**MDWeb.** External static-site generator behind a subprocess adapter.

You will meet more words later. These eleven are enough to read
Chapter 1 without slipping on the vocabulary.

---

## Common beginner misconceptions, answered early

### “I need a GPU to learn this.”

You need Python to learn the architecture. You need a model server
only to learn enrichment. You can complete a surprising fraction of
the book with `--skip-llm`.

### “If I use an LLM, I should let it read every file as raw text.”

You can, as an experiment. Watch it invent a method. Then come back
to parsers. The experiment is the lesson.

### “Clean architecture is too much for a tutorial.”

A single `agent.py` is less to read on day one and more to fear on
day thirty. LightDocBot’s layout is already small. The extra folders
are cheaper than a rewrite.

### “Typer and FastAPI mean two products.”

They mean two doors. The house is the orchestrator.

### “DeepAgents is the point of the repository.”

DeepAgents is a writer option. The point is a documentation job with
hybrid extraction and local-first defaults.

### “If the prose is fluent, the page is correct.”

Fluent prose with a wrong signature is a bug that looks like a
feature. Trust the signature first.

---

## Try this before you turn the page

Exercise 1. In your own words, write three sentences: what an agent
is, what a tool is, and how orchestration differs from chat. Do not
look back until you have tried.

Exercise 2. Open `samples/python_toy/calculator/ops.py` and list the
public names you expect to see in a reference page. Keep the list.
Chapter 1 will ask you to compare it with a generated page.

Exercise 3. Open `src/lightdocbot/core/ports/` and read the file
names only. Guess what each port does. Then read this front matter’s
conventions section again and see whether your guesses match the
book’s vocabulary.

Exercise 4. If your environment is ready, run the deterministic
generate command on `python_toy`. If it is not ready, write down what
you still need: Python, virtualenv, install, or config copy. That
list is your setup remaining work, not a reason to skip Chapter 1.

Exercise 5. Tell a rubber duck why `--skip-llm` is a product feature.
If you can do that, you already understand more about agent design
than a demo that only works when the model is awake.

---

## How “build from scratch” should be understood

When later chapters say you could build a similar agent from scratch,
they do not mean you must retype every file in one sitting. They mean
you should understand the invention order:

1. Domain models and ports.
2. Adapters that make ports real.
3. Orchestration that calls ports in a named order.
4. Entry surfaces that translate human intent into a job.
5. Narrative AI only where prose is required.

If you invert that order, you will write a prompt first and then
discover that you have nowhere honest to put a C# parser. LightDocBot
is a demonstration of the non-inverted order.

A tiny teaching sketch of that order, not the real package, looks like
this:

```python
# teaching snippet: invention order, not a real module
class ILanguageParser: ...
class DocJobRequest: ...

def run(job: DocJobRequest) -> None:
    files = scan(job.source_root)
    model = parse(files)
    pages = plan(model)
    write_baseline(pages, model)
    if not job.skip_llm:
        enrich(pages, model)
```

The real orchestrator is more careful, and the real graph has more
names. The order is the same.

---

## What success looks like at the end of this book

You should be able to draw the pipeline on a whiteboard: scan, parse,
plan, write, validate, render. You should be able to point at a folder
and say whether it is allowed to import FastAPI. You should be able to
add a fourth language in outline form: a parser class, a registry
line, tests against a toy, a sample. You should be able to explain to
a teammate why compact mode exists without sneering at deep mode.

You should not expect to become a compiler author. You should not
expect every local model to write delightful prose. You should expect
to have a taste for seams.

---

## A final invitation

If you are still reading, you already have the rarest prerequisite:
you did not skip the front matter. Chapter 1 will tell the product
story slowly, with invented before-and-after documentation fragments
and a walkthrough of one job. Bring the sample list you wrote. Bring
your three sentences about agents, tools, and orchestration. Bring a
willingness to prefer an accurate dull page over a dazzling wrong one.

The classroom is the repository. The book is the guide who keeps
saying “look at this file.” Let us start looking.
