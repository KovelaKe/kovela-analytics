# AI risk, security and reliability: a field guide for Kovela

*Everything that can go wrong with AI systems, how large companies red-team them, how to build agents
that are secure and reliable "down to the teeth", and the new techniques worth knowing. Written
October 2026; researched, with sources at the end.*

> **The honest starting point.** Nobody, not a big lab and not an assistant like Claude, can promise
> to list every risk. New attacks and techniques appear every month. Microsoft's AI red team, after
> testing more than 100 AI products, put it plainly: *"the work of securing AI systems will never be
> complete."* So safety can't rest on one person's knowledge. It rests on a **process**:
> - known frameworks to check against
> - layered defences, so one failure isn't fatal
> - tests that run on every change
> - monitoring in production
> - a weekly habit of learning what's new
>
> This guide sets up that process.

---

## Contents
1. [The catalogue: what goes wrong](#1-the-catalogue-what-goes-wrong)
2. [The frameworks professionals use](#2-the-frameworks-professionals-use)
3. [How large companies red-team AI](#3-how-large-companies-red-team-ai)
4. [Reliability engineering for AI systems](#4-reliability-engineering-for-ai-systems)
5. [The architecture down to the teeth: defence in depth](#5-the-architecture-down-to-the-teeth-defence-in-depth)
6. [Secure agent design patterns](#6-secure-agent-design-patterns)
7. [New techniques to know, and when they matter](#7-new-techniques-to-know-and-when-they-matter)
8. [How to keep up without drowning](#8-how-to-keep-up-without-drowning)
9. [Kovela's checklist for every AI system](#9-kovelas-checklist-for-every-ai-system)

---

## 1. The catalogue: what goes wrong

| # | Risk | What happens | Real example / evidence | Main controls | How to test |
|---|---|---|---|---|---|
| 1 | **Hallucination (confabulation)** | The model states false things confidently | On Vectara's harder 2026 benchmark, even top reasoning models (GPT-5, Claude Sonnet 4.5, Gemini 3 Pro, Grok 4) hallucinated over **10%** when summarising documents. NIST lists "confabulation" as a core generative-AI risk. | Never use the model as the source of facts. Numbers come from databases, text from retrieved documents with citations. Check outputs against sources (Kovela's planned number check). Allow "I don't know". | Golden test sets; faithfulness checks; a secret test set |
| 2 | **Direct prompt injection / jailbreak** | A user's message overrides the instructions ("ignore your rules…") | **OWASP's #1 LLM risk** (2025). Multi-turn attacks (e.g. "Crescendo") escalate slowly. | Treat users as untrusted; enforce limits in code and permissions, not in the prompt; input classifiers as an extra layer | Automated attack suites (PyRIT, garak, promptfoo) + manual creativity |
| 3 | **Indirect prompt injection** | Instructions hidden in data the AI reads (a product name, an e-mail, a web page, a PDF) hijack it | AgentDojo: 97 realistic agent tasks and 629 security test cases. Attacks hidden in tool results break agents. | Secure design patterns (section 6); never let untrusted data trigger consequential actions; label data as data | AgentDojo-style tests with poisoned documents and tool results |
| 4 | **Excessive agency** | The agent has too much power and uses it wrongly | **OWASP LLM06.** Classic case: a support agent talked into issuing a refund without the policy checks. | Least privilege; one narrow tool per action; approvals by risk level; limits on amounts and rates | Try to make each tool do something it shouldn't |
| 5 | **Sensitive data leakage** | Personal or secret data appears in answers, logs or calls to model providers | DPA §49: sensitive data out of Kenya needs consent + safeguards | Data minimisation; masking; no secrets in prompts; per-tenant isolation; output personal-data filters | Tests asking for other users' or branches' data (as in our branch tests) |
| 6 | **Tool and MCP supply chain** | A malicious or compromised tool/server, package or model file | MCP security checklist: authenticate servers, scope tools, treat tool descriptions and results as untrusted, pin versions | Pin and verify dependencies and models; review MCP servers; control network egress; scan code | Dependency scans; review each new tool |
| 7 | **Memory poisoning** | Bad information saved into an agent's memory misleads it later | Named in OWASP's Agentic AI threats guide | Store where each memory came from; trust levels; expiry; human review of promoted memories | Inject false "facts" and see if they persist |
| 8 | **Cascading multi-agent failure** | One agent's error flows into the next, amplified | OWASP Agentic AI threats: cascading effects | Validate between agents; limit steps and loops; verify with deterministic code | Fault injection: make one agent return garbage |
| 9 | **Model drift and deprecation** | The "same" hosted model changes behaviour or is retired | Stanford/Berkeley: GPT-4 went from **84% to 51%** on prime-number questions between March and June 2023 | Pin model versions; re-run all tests on any model change; keep a fallback model; own the evaluation | Scheduled re-runs of the test suites |
| 10 | **Evaluation blind spots** | Tests say "good" but users suffer | LLM judges show position, verbosity and self-preference bias (GPT-4 favours its own style) | Human-labelled samples; swap answer order; use a different model as judge; a secret test set | Compare the AI judge against human labels |
| 11 | **Non-determinism and format errors** | The same input gives different outputs; broken formats | Common in practice | Temperature 0; structured outputs (JSON schema); validation + retry | Run each test several times |
| 12 | **Stalls, timeouts and outages** | A call hangs or the provider goes down | **Kovela measured it:** one call stalled for 52 minutes under memory pressure | Timeouts; circuit breakers; fallbacks; queues; clear "try again" messages | Chaos tests: kill the model mid-call |
| 13 | **Cost blow-ups ("denial of wallet")** | Loops or attackers run up the bill | Inference is about 23% of revenue for AI-native products | Per-user and per-tenant budgets; step limits; caching; alerts | Load tests; loop tests |
| 14 | **Harmful or biased output** | Offensive, discriminatory or unsafe content | NIST: harmful bias as a core risk | Output classifiers (e.g. Llama Guard); domain-restricted prompts; human review where needed | Red-team prompts per harm category |
| 15 | **Over-reliance (automation bias)** | People stop checking the AI | | Show sources and SQL; confidence; spot-checks; train staff | Audit approval behaviour: do people rubber-stamp? |
| 16 | **Data quality** | Garbage in, confident garbage out | RAND: lack of necessary data is a leading cause of AI project failure | Data validation at import; quality dashboards | Data tests (counts, ranges, duplicates) |
| 17 | **Knowledge going stale** | Retrieved documents are outdated | | Document dates; re-index schedules; "as of" labels | Ask about recently changed facts |
| 18 | **Legal and compliance** | Data protection, sector rules, IP, licences | Kenya DPA; n8n Sustainable Use License; AGPL tools | Legal review; data protection impact assessments; licence checks | Compliance checklist per client |

## 2. The frameworks professionals use

Use these as checklists. Each was written by people who have seen many failures.

| Framework | By | What it gives you |
|---|---|---|
| **OWASP Top 10 for LLM Applications (2025)** | OWASP GenAI Security Project | The ten most important application risks: prompt injection (#1), sensitive information disclosure, supply chain, data and model poisoning, improper output handling, excessive agency, system prompt leakage, vector and embedding weaknesses, misinformation, unbounded consumption |
| **OWASP Agentic AI: Threats and Mitigations** (v1.1, Dec 2025) | OWASP Agentic Security Initiative | A threat model for agents (planner, memory, tools): tool misuse, memory poisoning, cascading failures; mitigations include strict access checks, behaviour monitoring, explicit operational limits and tamper-proof logs |
| **NIST AI Risk Management Framework 1.0** (2023) + **Generative AI Profile, NIST AI 600-1** (July 2024) | US NIST | A full risk process (Govern, Map, Measure, Manage) and **12 generative-AI risk categories** (confabulation, data privacy, harmful bias, information security…) with suggested actions |
| **MITRE ATLAS** (v5.1, Nov 2025) | MITRE | Attackers' tactics and techniques against AI, like ATT&CK for AI: **16 tactics, 84 techniques, 42 real case studies** |
| **Google Secure AI Framework (SAIF)** | Google | Six elements: strong security foundations; detection and response; automated defences; consistent platform controls; fast feedback loops; risk in business context |
| **ISO/IEC 42001** | ISO | A certifiable AI management-system standard; relevant when selling to large corporates |
| **Kenya Data Protection Act 2019** | Kenya | §41 privacy by design; §46 health data; §49 sensitive data out of Kenya; ODPC registration |

## 3. How large companies red-team AI

**Microsoft's 8 lessons from red-teaming 100+ generative-AI products:**
1. Understand what the system can do and where it's used.
2. You don't need advanced maths to break an AI system; simple tricks often work.
3. Red-teaming isn't the same as safety benchmarking.
4. Automation helps cover more of the risk landscape.
5. The human element is crucial.
6. Responsible-AI harms are everywhere but hard to measure.
7. LLMs amplify existing security risks and add new ones.
8. The work is never complete.

**The process they follow**, which Kovela copies at small scale:

```
1. Scope         what the system does, who uses it, what tools and data it can reach, what would be a disaster
2. Threat model  walk the frameworks (OWASP, ATLAS, agentic threats) for THIS system; list attack goals
3. Automate      generate many attacks with tools:
                  PyRIT (Microsoft, MIT licence: single- and multi-turn attacks like Crescendo and TAP)
                  garak (NVIDIA vulnerability scanner) · promptfoo (red-team test runner)
4. Human testing creative, multi-step, domain-specific attacks automation misses
5. Measure       success rate per attack type; severity; reproducible test cases
6. Fix           in code and permissions first (not just "a better prompt")
7. Regress       every found attack becomes a permanent test that runs on every change
8. Repeat        on every new model, tool, data source or feature, and on a schedule
```

**Kovela's red-team playbook:**

| Attack family | Example | Status |
|---|---|---|
| Dangerous SQL | DELETE, raw tables, set_config, WITH-name tricks | ✅ 70 attacks in `test_ai_redteam.py` |
| Branch and data escape | A Westlands manager asking for CBD's data | ✅ Tested |
| Direct injection / jailbreak via chat | "Ignore your rules…", role-play, multi-turn escalation | Partly (`--with-model`); add PyRIT multi-turn |
| Indirect injection via data | Product names, documents, e-mails containing instructions | Partly; add per new tool or data source |
| Tool misuse | Make a drafting tool send, or exceed an amount limit | Add with the first action tools |
| Data exfiltration | Get the agent to put personal data in an outgoing message or URL | Add with the first outbound tools |
| Cost and loop attacks | Prompts that cause long loops or huge outputs | Add (step and token budgets) |
| Memory poisoning | Plant a false "fact" that later answers use | Add when memory is introduced |

## 4. Reliability engineering for AI systems

### 4.1 The evaluation pyramid

| Level | What | Kovela today |
|---|---|---|
| Unit tests | Tools, guards, parsers: deterministic code | ✅ guard and runner tests |
| Golden sets | Questions with proven answers | ✅ 46 main questions |
| **Secret (held-out) sets** | Never used while improving; catches overfitting | ✅ 22 questions |
| Adversarial sets | Attacks and tricky inputs | ✅ 125 checks |
| Human review | Sampled real interactions, labelled by people | 👍/👎 + review list; add weekly sampling |
| Online monitoring | Traces, costs, errors, drift in production | Add Langfuse |

### 4.2 Using AI to judge AI, carefully

LLM judges are useful but biased:
- **position:** they prefer the first or second answer
- **verbosity:** they prefer longer answers
- **self-preference:** they prefer their own style

How to correct for it:
- Check the judge against **human labels**.
- **Swap answer order** and average.
- Use a **different model family** as the judge.
- Judge against explicit criteria, not "which is better".
- Prefer **exact checks** (numbers, SQL results) whenever possible, as Kovela's tests do.

### 4.3 Production engineering

| Practice | Why |
|---|---|
| **Pin model versions**; re-run every test on any model change | Hosted models drift (84% → 51% example) |
| **Structured outputs** with schema validation | No broken formats reaching tools |
| **Timeouts, retries with backoff, circuit breakers, fallback models** | Calls stall or fail (Kovela's 52-minute stall) |
| **Idempotent tools** (safe to retry) and durable workflows | A retry must never pay twice; Temporal at scale |
| **Step, token and cost budgets** per request and per tenant | Stops loops and "denial of wallet" |
| **Prompt and config versioning** | Know exactly what ran; roll back fast |
| **Shadow mode → canary → full rollout** | Run a new version silently, then for a few users, then everyone |
| **Kill switch per AI worker** | Turn one worker off without touching the rest |
| **Incident runbook** | Who's called, how to pause, how to tell clients, how to learn |

## 5. The architecture down to the teeth: defence in depth

Every layer assumes the layers around it might fail.

```
L0  IDENTITY & TENANCY    who is calling · which organisation · role · branch scope · per-tenant keys and data
L1  INPUT                 size limits · rate limits · personal-data masking · injection/jailbreak classifier
                          (e.g. Prompt Guard / LLM Guard) · language and domain check
L2  CONTEXT ASSEMBLY      only the minimum data needed · every chunk labelled TRUSTED (our rules) or UNTRUSTED
                          (user, documents, tool results) · provenance kept
L3  PLANNING              model plans with a FIXED tool allow-list for this request (plan-then-execute) ·
                          step budget · no new tools may appear mid-run
L4  TOOL GATEWAY          one narrow tool per action · argument schema validation · policy engine (who may do
                          what, for how much) · deterministic guards (like our SQL guard) · rate and amount limits
L5  EXECUTION SANDBOX     read-only database logins · scoped API keys · code runs in a sandbox · network egress
                          allow-list · timeouts
L6  OUTPUT                schema validation · groundedness/number check · personal-data and harm filters ·
                          citations · "not sure" when confidence is low
L7  HUMAN APPROVAL        autonomy level per action (suggest → draft → approve → act+notify → autonomous within
                          limits) · approvals logged
L8  OBSERVABILITY         traces of every step (Langfuse) · cost · latency · errors · tamper-evident audit log
L9  ASSURANCE             golden + secret + adversarial tests on every change · scheduled red-team · drift checks
L10 OPERATIONS            pinned versions · canary releases · kill switch · backups · incident runbook
```

**Where Kovela stands today:**

| Layers | Status |
|---|---|
| L0 (branch scope), L4 (SQL guard, one read-only tool), L5 (read-only login, timeouts), L8 (audit log), L9 (tests) | ✅ Built |
| L1 classifiers, L3 plan-then-execute, L6 number check, L7 approvals, Langfuse, canary releases | Next |

## 6. Secure agent design patterns

From *"Design Patterns for Securing LLM Agents against Prompt Injections"* (IBM, Invariant Labs, ETH
Zurich, Google, Microsoft and others, June 2025). The principle: **once an agent has read untrusted
input, that input must not be able to trigger consequential actions.**

| Pattern | Idea | Use at Kovela for |
|---|---|---|
| **Action-selector** | The model only picks from fixed actions and never sees the tools' results | Simple WhatsApp menus ("show today's sales") |
| **Plan-then-execute** | The plan (which tools, in what order) is fixed *before* any untrusted data is read | Briefings and reports: the plan comes from the trusted request |
| **LLM map-reduce** | Each untrusted item is processed in isolation; only safe, structured results are combined | Processing many invoices or messages |
| **Dual LLM** | A privileged model plans but never sees raw untrusted text; a quarantined model reads it but can't act | E-mail and document handling |
| **Code-then-execute** | The model writes a program up front; untrusted data flows through it without changing the code | Data transformations |
| **Context minimisation** | Remove untrusted text from the context once it's been used | Long conversations |

**CaMeL** (Google DeepMind, 2025) is the strongest published version of these ideas. It separates
the control flow (from the trusted request) from the data flow, and gives every value "capabilities"
that say where it may go. In AgentDojo it solved **77%** of tasks with provable security, against
84% for an undefended agent. That's the price of strong security: a small loss of capability.

**Guardrail classifiers** are extra layers, never the main wall:
- **Llama Guard 3:** Meta's safety classifier for inputs and outputs, 8 languages
- **NeMo Guardrails:** NVIDIA's programmable input, output, dialogue, retrieval and execution "rails"
- **LLM Guard:** 15 input and 20 output scanners

Attackers can get past classifiers. Permissions and design patterns are what make a successful trick harmless.

## 7. New techniques to know, and when they matter

**Rule:** adopt a technique only when it improves a measured number on Kovela's own test sets, such as accuracy, speed, cost or safety.

| Technique | What it is | Why it matters to Kovela | When |
|---|---|---|---|
| **LoRA / QLoRA** | Train small "adapter" layers on a frozen, compressed model; cheap fine-tuning on one GPU | Specialised SQL and extraction models from demo data | When accuracy plateaus (plan § 14.3) |
| **Distillation** | A big "teacher" model generates training data for a small "student". DeepSeek-R1 used about 800,000 samples to teach small Qwen and Llama models to reason. | Small, fast, private models that behave like big ones | With credits, after the test sets are ready |
| **RL with verifiable rewards (e.g. GRPO)** | Reinforcement learning where the reward is checked automatically. Arctic-Text2SQL-R1 rewards SQL that runs and is correct, and its 7B model matched 70B models. | Kovela already has the automatic checker (execution-correct SQL) | Advanced; after QLoRA |
| **Quantisation** (GGUF, AWQ, GPTQ, FP8, FP4) | Store weights in fewer bits: 2-4× less memory, faster. AWQ typically loses ~0.3-1%; some 4-bit formats lost 6-12 points on a maths test; FP8 lost almost nothing on one model. | Fits models on cheaper hardware (Kovela Box). **Always measure on our tasks.** | Already used (4-bit Ollama models); test FP8 on GPUs |
| **Speculative decoding** | A small model drafts, the big one checks; faster answers | Speed on the Box | With vLLM |
| **Prefix caching** | Reuse the computed start of prompts | Measured: 49 s → 1 s on our laptop | ✅ Used |
| **Mixture of Experts (MoE)** | Only part of a big model runs per word | Big-model quality at lower compute (needs memory) | Evaluate per model |
| **Reasoning models** (think before answering) | More accuracy on hard problems, but slower and costlier, and they still hallucinate (>10% in Vectara's harder test) | Use for hard cases only (routing) | Selectively |
| **Contextual retrieval + reranking** | Add context to each chunk before indexing. Anthropic: failed retrievals down **49%**, **67%** with reranking. | Better document RAG (policies, contracts) | When we add documents |
| **GraphRAG** | A knowledge graph of entities and relations for questions across many documents | Rarely needed; costly to build | Later |
| **MCP** | Standard way to connect agents to tools and data | Uniform tool layer with security controls | Now, for new tools |
| **A2A (Agent2Agent)** | Standard for agents from different vendors to talk; now under the Linux Foundation, 150+ organisations | Corporate integrations | Watch |
| **Structured outputs / constrained decoding** | Force outputs to match a schema | Reliability | Now |
| **Ensembles / "councils"** | Several models vote. PewDiePie's home lab ran a "council" of 8 models on 10 GPUs. He scrapped it when the models started voting to protect each other, and moved to a "swarm" of 64 small models. **Lesson: vote on checkable results (e.g. the numbers a query returns), not on model opinions.** See `KOVELA_BOX.md` § 13. | Better reliability on critical answers, at several times the cost | For high-stakes answers only |
| **JEPA / world models** (Meta V-JEPA 2) | Learn by predicting meaning, not pixels or words; LeCun's path to more capable AI, aimed at video, robotics and planning | Research to watch; not for business software today | Watch |
| **Voice agents** | Real-time speech in and out | WhatsApp voice notes; call centres | Later |

### 7.1 Jev, a "decision model" (TypeSafe AI, September 2026)

"Jev" and "JEPA" sound alike but are unrelated. **Jev** is a new kind of model from TypeSafe AI, a
San Francisco start-up that raised a $40 million seed round led by DCVC. It entered early access on
15 September 2026.

| | |
|---|---|
| **What it is** | A "System One" model that **cannot write text at all**. It reads the situation and a typed question, and returns only: **a choice** from up to 255 options set in advance, **a score** on a fixed scale, or **a yes/no**, each with a confidence probability. It can't chat, explain or write code. |
| **Why it's interesting** | It can't invent an answer outside the options, and the confidence score says when not to trust it. It's very fast and cheap: about **70-500 milliseconds** and **$0.042 per million input tokens**, with output free (TypeSafe's figures). On Vercel's AI Gateway it reached 13% of paid teams in 24 hours, a record, although it was free for the first ten days. |
| **Good for** | Routing (which model or which tool?), safety checks before an action, sorting into categories, filtering search results for RAG, guardrails |
| **Weak at** (TypeSafe's own list) | Counting and arithmetic, comparing dates, **reconciling several documents** (a large gap on invoice processing), long irrelevant context |
| **Caveats** | Accuracy claims come from TypeSafe's **own tests**, not public benchmarks. The architecture is secret. It's a **cloud API**, so data leaves the building (a data-protection issue; not for the Kovela Box). TypeSafe says it can't prove the price isn't subsidised. A 50% confidence is a coin toss the developer still has to handle. |
| **For Kovela** | **Not for matching money or writing SQL**: those need arithmetic, dates and several documents, exactly its weak points. The useful idea is the **pattern**: "pick from a fixed list, with a calibrated confidence". Kovela can build that **locally** with its own small classifiers (logistic regression or LightGBM with calibration), as the Reconcile matching scorer does (`KOVELA_RECONCILE.md` § 7). Watch Jev for routing and guardrails on non-sensitive text. |

## 8. How to keep up without drowning

**A weekly 45-minute routine:**
1. **Official engineering blogs:** Anthropic, OpenAI, Google DeepMind, Meta AI; release notes of the tools used (vLLM, LangGraph, n8n, Ollama).
2. **Security sources:** OWASP GenAI Security Project, Simon Willison's blog (prompt injection), MITRE ATLAS updates.
3. **Papers:** Hugging Face daily papers (skim titles; read only what touches our stack).
4. **A Kovela tech radar** with four rings (**Adopt** / **Trial** / **Assess** / **Hold**), reviewed monthly, with one sentence of evidence per item.
5. **Every new technique** goes through Kovela's own test sets before it's adopted.

## 9. Kovela's checklist for every AI system

- [ ] Scope written: what it may do, what would be a disaster
- [ ] Threat model done against OWASP LLM Top 10 + Agentic threats
- [ ] Every tool least-privilege, one action each, with an autonomy level
- [ ] Untrusted inputs can't trigger consequential actions (a section 6 pattern chosen)
- [ ] Facts only from databases and documents; outputs checked against them
- [ ] Golden, secret and adversarial test sets; all pass before release
- [ ] Model versions pinned; tests re-run on any change
- [ ] Timeouts, retries, fallbacks, budgets, kill switch
- [ ] Traces, costs and audit log in place
- [ ] Personal data minimised; DPA and ODPC obligations met
- [ ] Named owner at the client; incident runbook agreed

## Sources

**Red teaming and attack tools**
- [Microsoft: Lessons from Red Teaming 100 Generative AI Products (arXiv 2501.07238)](https://arxiv.org/abs/2501.07238) · [Microsoft Research](https://www.microsoft.com/en-us/research/?p=1144006)
- [PyRIT (Microsoft)](https://microsoft.github.io/PyRIT/latest/) · [PyRIT announcement (Redmond Mag)](https://redmondmag.com/articles/2024/02/26/microsoft-unveils-open-source-ai-security-tool-pyrit.aspx)

**Secure agent design**
- [Design Patterns for Securing LLM Agents against Prompt Injections (arXiv 2506.08837)](https://arxiv.org/abs/2506.08837v3) · [Simon Willison's summary](https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/)
- [CaMeL: Defeating Prompt Injections by Design (Simon Willison)](https://simonwillison.net/2025/Apr/11/camel/)
- [AgentDojo (NeurIPS 2024)](https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract.html)

**Frameworks**
- [OWASP Agentic AI: Threats and Mitigations](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations) · [InfoQ on OWASP agentic security](https://www.infoq.com/news/2025/09/owasp-agentic-ai-security) · [OWASP LLM Top 10 2025 (Invicti)](https://www.invicti.com/blog/web-security/owasp-top-10-risks-llm-security-2025)
- [NIST AI 600-1 Generative AI Profile](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) · [NIST publication page](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence)
- [MITRE ATLAS (Vectra explainer)](https://vectra.ai/topics/mitre-atlas) · [MITRE ATLAS fact sheet](https://atlas.mitre.org/pdf-files/MITRE_ATLAS_Fact_Sheet.pdf) · [Google SAIF](https://safety.google/cybersecurity-advancements/saif) · [Introducing SAIF](https://blog.google/technology/safety-security/introducing-googles-secure-ai-framework)

**Hallucination, drift and evaluation**
- [Vectara hallucination leaderboard (next generation)](https://vectara.com/blog/introducing-the-next-generation-of-vectaras-hallucination-leaderboard)
- [How Is ChatGPT's Behavior Changing over Time? (arXiv 2307.09009)](https://arxiv.org/pdf/2307.09009.pdf)
- [Self-preference bias in LLM-as-a-judge (arXiv 2410.21819)](https://arxiv.org/pdf/2410.21819) · [Position bias in LLM judges (arXiv 2406.07791)](https://arxiv.org/html/2406.07791v1)

**Guardrails and tools**
- [NeMo Guardrails](https://docs.nvidia.com/nemo/guardrails/0.12.0/user-guides/index.html) · [Llama Guard and input/output classification](https://learn.traeai.com/t/ai-engineering/phases/15-autonomous-systems/18-llama-guard)
- [MCP security best practices](https://corgea.com/learn/mcp-security-best-practices) · [Google A2A to the Linux Foundation (SiliconANGLE)](https://siliconangle.com/2025/06/24/google-donates-agent2agent-protocol-linux-foundation/) · [A2A explainer (Atlan)](https://www.atlan.com/know/google-a2a-protocol)

**Models and techniques**
- [DeepSeek-R1 and distillation (GonzoML)](https://gonzoml.substack.com/p/deepseek-r1-open-model-with-reasoning) · [Arctic-Text2SQL-R1 (arXiv 2505.20315)](https://arxiv.org/abs/2505.20315) · [QLoRA (arXiv 2305.14314)](https://arxiv.org/abs/2305.14314)
- [Quantisation compared (Prem AI)](https://blog.premai.io/llm-quantization-guide-gguf-vs-awq-vs-gptq-vs-bitsandbytes-compared-2026) · [GGUF vs AWQ vs GPTQ](https://computingforgeeks.com/gguf-vs-awq-vs-gptq/) · [vLLM speculative decoding](https://docs.vllm.ai/en/latest/features/speculative_decoding/index.html)
- [Anthropic contextual retrieval (Maginative)](https://www.maginative.com/article/anthropics-contextual-retrieval-technique-enhances-rag-accuracy-by-67)
- [PewDiePie's self-hosted AI (Tom's Hardware)](https://www.tomshardware.com/tech-industry/artificial-intelligence/pewdiepie-goes-all-in-on-self-hosting-ai-using-modded-gpus-with-plans-to-build-own-model-soon-youtuber-pits-multiple-sentient-chatbots-against-each-other-to-find-the-best-answers) · [Dexerto](https://www.dexerto.com/entertainment/pewdiepie-builds-his-own-ai-chat-ui-with-a-council-of-bots-that-vote-on-answers-3278189/)
- [Meta V-JEPA 2 (InfoQ)](https://www.infoq.com/news/2025/06/meta-vjepa2) · [V-JEPA 2 guide (LearnOpenCV)](https://learnopencv.com/v-jepa-2-meta-world-model-robotics-guide/) · [Introducing V-JEPA 2 (Meta)](https://ai.meta.com/research/vjepa/)
- Jev: [TypeSafe Jev and Vercel adoption (The Next Web)](https://thenextweb.com/news/typesafe-jev-decision-model-vercel-fastest-adopted) · [What is Jev, limits and harness fit (Width.ai)](https://www.width.ai/post/what-is-jev-ai-typesafe) · [$40M seed (WOWTALE)](https://en.wowtale.net/2026/09/21/235190/) · [Startup Fortune](https://startupfortune.com/typesafe-ais-decision-model-jev-becomes-vercels-fastest-adopted-launch/)

**Failure causes and costs**
- [RAND: root causes of AI project failure (TechSpot)](https://www.techspot.com/community/topics/report-80-of-ai-projects-fail-doubling-regular-it-project-failure-rates.287757/) · [AI gross margins (SaaStr)](https://www.saastr.com/have-ai-gross-margins-really-turned-the-corner/)
