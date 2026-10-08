# How AI agents are built

A plain-language guide to what an AI agent is, the parts every agent has, and how they fit
together, with Ask Kovela as the running example. For the Ask Kovela plan itself, see
[ASK_KOVELA_PLAN.md](ASK_KOVELA_PLAN.md).

---

## 1. What an agent is

An **AI agent** is a program in which an AI model **decides what to do next**, ordinary code
**does it**, and the result goes back to the model, in a loop, until the task is finished.

The model on its own can only do one thing: read text and write text. It can't open a database,
send an e-mail or look anything up. Everything else is done by **our code**, which reads what the
model wrote and acts on it. That split is the key idea behind every agent:

```
            ┌──────────────── the loop ────────────────┐
            ▼                                          │
Task ──▶  MODEL decides  ──▶  CODE acts  ──▶  result goes back to the model
          ("run this SQL")    (runs it safely)          │
            │                                          │
            └──▶ done? ──▶ final answer ◀──────────────┘
```

## 2. The parts of every agent

| Part | What it is | In Ask Kovela |
|---|---|---|
| **Model** (the brain) | Predicts the next words. Has general knowledge but knows nothing about *your* business, and can't act. | Qwen3 4B Instruct, running in Ollama |
| **Instructions** ("system prompt") | Tells the model its job, its rules and the exact format to answer in | "You write one PostgreSQL SELECT using only these views… answer in a ```sql block" (`helpers/ai/prompts.py`) |
| **Knowledge** (context, RAG) | Facts looked up for *this* question and handed to the model | Table cards, glossary, worked examples, names (`helpers/ai/retrieve.py`) |
| **Tools** | Functions our code offers to the model. The model asks; the code runs. | One tool: "run a read-only query" (`helpers/ai/run.py`) |
| **The loop** | Ask the model → act → show it the result → repeat, with a stop rule | Write SQL → check → run → if it fails, show the error and try again (max 3) (`helpers/ai/agent.py`) |
| **Memory** | Short-term: the conversation so far. Long-term: saved knowledge. | Long-term: approved 👍 examples. Short-term (follow-up questions): later. |
| **Guardrails** | Checks and permissions that keep the agent safe whatever the model does | The guard, the read-only login, branch-filtered views, limits (`helpers/ai/guard.py`, `db/ai_setup.sql`) |
| **Evaluation** | Test questions with known answers, to measure how often it's right | `tests/test_ai_eval.py`, `tests/test_ai_redteam.py` |
| **Observability** | A record of what the agent did, to debug and audit | The audit log (`app.ai_log`) |

## 3. How a model "uses a tool"

A model can only write text, so "using a tool" means **writing a request in an agreed format**
that our code can read. There are two common styles:

**a) Ask for a block of a particular kind** (what Ask Kovela v1 does: simplest for small models):
````
Model writes:   ```sql
                SELECT branch_name, SUM(revenue) FROM ai.sale_lines GROUP BY 1
                ```
Our code:       finds the ```sql block, checks it, runs it.
````

**b) Structured tool calling** (most modern models and Ollama support it): our code describes the
tools, and the model replies with a small JSON request instead of prose:
```json
{"tool": "run_query", "arguments": {"sql": "SELECT branch_name, SUM(revenue) FROM ai.sale_lines GROUP BY 1"}}
```
Our code runs the named function with those arguments and sends the result back. Style b) scales to
many tools. We can switch to it later without changing anything else.

## 4. The loop, in about 15 lines

This is the heart of every agent. Ask Kovela's `agent.py` (now built) looks much like this:

```python
def answer(question, allowed_branches):
    context = retrieve(question)                       # RAG: look up what the model needs
    messages = sql_prompt(context, question)           # instructions + context + question
    for attempt in range(3):                           # the loop, with a stop rule
        sql = extract_sql(chat(messages))              # the model decides
        problem = guard(sql)                           # guardrail: is it allowed?
        if not problem:
            table, problem = run_read_only(sql, allowed_branches)   # the code acts
            if not problem:
                text = chat(explain_prompt(question, sql, table))   # the model explains
                log(question, sql, table)                            # observability
                return text, table, sql
        messages += feedback(sql, problem)             # show the model what went wrong
    return "I couldn't answer that safely.", None, None
```

This pattern (think → act → look at the result → try again) is often called **ReAct**
("reason + act").

## 5. Workflows and agents: a spectrum

| Kind | Who decides the steps | Example | Reliability |
|---|---|---|---|
| **Fixed workflow** | Our code, always the same steps | Summarise this report | Highest |
| **Workflow with a loop** | Our code; the model only fills in each step, with retries | **Ask Kovela v1**: look up → write SQL → check → run → explain | High |
| **Tool-using agent** | The model picks which tool to use and when | Choose between "query the data" and "search the documents" | Medium |
| **Multi-agent** | Several agents hand work to each other | A planner agent + a SQL agent + a report writer | Lowest; hardest to test |

**Start at the reliable end.** Small local models do best when the code does the planning and the
model does one clear job per step. Ask Kovela can move along the spectrum later (for example, adding
a document-search tool in phase 6) once each step is measured.

## 6. RAG in a nutshell

1. **Split** the knowledge into small pieces (a table card, a definition, an example).
2. **Embed** each piece: an *embedding model* turns text into a list of numbers that captures its
   meaning. Texts that mean similar things get similar numbers.
3. **Store** the pieces with their embeddings (for us, one file: `ai/index.npz`).
4. **Look up:** embed the question, and find the pieces whose numbers are closest
   (*cosine similarity*: a few lines of maths).
5. **Hand them to the model** with the question.

The model reads the facts instead of having to remember them, so a small model can do a specialised
job. Updating knowledge is just editing a file and re-building the index; no training needed.

## 7. Fine-tuning (LoRA / QLoRA) in a nutshell

**Fine-tuning** changes the model itself by showing it many examples, for instance 1,000
*question → correct SQL* pairs. **LoRA** trains a small "add-on" on top of the model instead of the
whole thing, and **QLoRA** does the same with less memory. They're training *methods*, not models.

| | RAG | Fine-tuning |
|---|---|---|
| Teaches | Facts for this question | Habits and style for this kind of job |
| Changing it | Edit a file | Train again |
| Risk with private data | Data stays in files you control | Data gets baked into the model and can leak |
| Use when | You need correct, current facts | The model keeps getting the *pattern* wrong even with good context |

They combine well: RAG for facts, fine-tuning (on safe example data) for habits.

## 8. Keeping agents safe

- **The model isn't a security guard.** Anything typed by a user, or found in data or documents,
  might try to instruct it (*prompt injection*). Assume it will sometimes succeed.
- **Least privilege:** give each tool only the access it needs (a read-only login, filtered views).
- **Check before acting:** validate what the model asks for (the SQL guard) before the code runs it.
- **Limit everything:** time, rows, attempts, and which tools exist at all.
- **Keep a human in charge of risky actions:** an agent that could send money or e-mails should
  ask a person first. Ask Kovela has no such actions at all.
- **Log everything,** and keep a red-team test list that grows with every new trick.

## 9. Measuring an agent

You can't improve what you don't measure:
- **Accuracy test:** questions with known correct answers; score whether the *numbers* match.
- **Safety test:** attacks that must always be blocked.
- **Speed and cost** per answer.
- Re-run all of them after **every** change: a new model, a new prompt, a new knowledge piece.

## 10. Frameworks and standards (for later)

Popular frameworks: **LangChain**, **LlamaIndex**, **Pydantic AI**, **smolagents**, **CrewAI**,
**AutoGen**. They package the parts above so you write less code, but they also hide what's
happening. **MCP (Model Context Protocol)** is an open standard for describing tools so that any
compatible model or app can use them.

Build one agent by hand first, as we're doing; then frameworks make sense, and you'll know when
you don't need one.

## 11. A learning path (each step maps to Ask Kovela)

| # | Skill | Where you practise it here |
|---|---|---|
| 1 | Call a model from Python and get text back | `helpers/ai/llm.py` in `demo.ipynb` |
| 2 | Write instructions that get a strict format back | The SQL prompt in `prompts.py` |
| 3 | Give the model a tool, and run what it asks for safely | `guard.py` + `run.py` |
| 4 | Build the loop with retries | `agent.py` |
| 5 | Add RAG: embeddings and lookup | `build_ai_index.py` + `retrieve.py` |
| 6 | Measure it | `test_ai_eval.py` |
| 7 | Attack it | `test_ai_redteam.py` |
| 8 | Fine-tune (optional) | Phase 4 on a free Colab or Kaggle GPU |
