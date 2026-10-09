# Kovela: blueprint for an AI-automation business

*How Kovela makes other businesses AI-driven with agents and automation (n8n, LangGraph, RAG and
more), safely and with humans in control. Covers the production architecture, how to plug into any
business, what to do while broke versus funded, pricing, flagship ideas, and a feasibility study
with market and competitor analysis. Written October 2026 for a Kenyan startup; researched, with
sources at the end. Figures marked **hypothesis** must be tested with customers. KES 130 ≈ US$1.*

---

## Contents
1. [The business in one page](#1-the-business-in-one-page)
2. [Why most AI projects fail, and the rules that follow](#2-why-most-ai-projects-fail-and-the-rules-that-follow)
3. [The production architecture: Kovela Agent Platform](#3-the-production-architecture-kovela-agent-platform)
4. [The building blocks: tools, patterns and agents](#4-the-building-blocks-tools-patterns-and-agents)
5. [Combinations: worked examples you can picture](#5-combinations-worked-examples-you-can-picture)
6. [Plugging into a business safely](#6-plugging-into-a-business-safely)
7. [Humans in the loop](#7-humans-in-the-loop)
8. [Deployment options](#8-deployment-options)
9. [Broke today: the bootstrap stack](#9-broke-today-the-bootstrap-stack)
10. [Funded tomorrow: the scaled stack](#10-funded-tomorrow-the-scaled-stack)
11. [Pricing (rough draft)](#11-pricing-rough-draft)
12. [Flagship ideas, scored](#12-flagship-ideas-scored)
13. [Feasibility study](#13-feasibility-study)
14. [The next 90 days and the next 12 months](#14-the-next-90-days-and-the-next-12-months)

---

## 1. The business in one page

**What Kovela sells:** "AI workers" that take over repetitive work inside a business: answering
customers, capturing documents, reconciling payments, reporting, chasing invoices, reordering
stock. They're built from automation (n8n) and AI agents (LangGraph), run on one shared,
production-grade platform, and **a person approves anything that matters**.

**How it makes money:**
1. **Setup fees** for building each AI worker into a client's business
2. **A monthly fee** for running, monitoring and improving it (recurring revenue)
3. **Products** for one sector at a time, built on the same platform (first: Kovela Pharmacy
   Copilot; see `BUSINESS_STRATEGY.md`)

**Why Kovela can win:**
- **Measurable back-office results**, not flashy chatbots. That's where the evidence says AI pays (section 2).
- **Trust:** guards, least-privilege access, approval steps, audit logs, tests. Already built for Ask Kovela: 125 of 125 attack checks blocked.
- **Data science and machine learning depth:** forecasting, anomaly detection, text-to-SQL with
  measured accuracy, fine-tuning. A typical "n8n agency" can't do these.
- **Kenya fluency:** WhatsApp, M-Pesa, KRA eTIMS, the Data Protection Act, Swahili.

## 2. Why most AI projects fail, and the rules that follow

| Evidence | What it says |
|---|---|
| **Gartner (June 2025)** | Over **40% of agentic AI projects will be cancelled by the end of 2027**: rising costs, unclear business value, weak risk controls. Only about 130 of thousands of "agentic" vendors offer real agentic capability ("agent washing"). |
| **MIT NANDA, "The GenAI Divide" (2025)** | **95% of corporate generative-AI pilots** showed no measurable return. The cause was organisational (a "learning gap"), not the models. **The best returns came from back-office automation**, while over half of budgets went to sales and marketing. |
| **Kenya survey (2025)** | 96% of organisations have started with AI and 35.2% have advanced implementations. Customer service is the top investment (54.8%), and **lack of technical expertise is the main barrier (48.8%)**. |
| **OWASP Top 10 for LLM Applications 2025** | No. 1 risk: **prompt injection**. No. 6: **excessive agency** (agents with too much permission doing what the business didn't intend). |
| **Anthropic, "Building Effective Agents" (2024)** | Most production value comes from **simple, composable workflow patterns**; use fully autonomous agents only when needed |

**Kovela's rules, taken straight from that evidence:**
1. **Start from a measurable business outcome** (KES saved, hours saved, faster collections) and measure it every month.
2. **Back office first.**
3. **Use the simplest pattern that works:** a workflow before an agent, one agent before many.
4. **Give least privilege, require human approval for consequential actions,** and treat all inputs as untrusted.
5. **Evaluate before every release:** test sets and attack tests, as with Ask Kovela.
6. **Control cost from day one:** cheap models by default, caching, budgets per client.

## 3. The production architecture: Kovela Agent Platform

```
 CHANNELS        WhatsApp · web app · e-mail · SMS/USSD (Africa's Talking) · Slack/Teams · voice (later)
     │
 GATEWAY         login · organisation (tenant) isolation · roles · rate limits · personal-data masking · audit log
     │
 ORCHESTRATION   ┌─ n8n ───────────────┐  ┌─ LangGraph agent runtime ─────────────────────┐  ┌─ Temporal (funded) ─┐
                 │ triggers, schedules,│  │ stateful agents · supervisor + specialists    │  │ durable, long-       │
                 │ connectors, simple  │◀▶│ human-approval interrupts · memory            │  │ running business     │
                 │ AI steps            │  │ (state checkpointed in PostgreSQL)            │  │ processes            │
                 └─────────────────────┘  └───────────────────────────────────────────────┘  └──────────────────────┘
     │
 TOOLS           MCP servers / APIs with least-privilege scopes: ERP · POS · M-Pesa Daraja · KRA eTIMS ·
                 bank files · e-mail · calendar · our SQL guard (read-only data access)
     │
 KNOWLEDGE       PostgreSQL: business data + semantic layer (numbers via text-to-SQL)
                 pgvector: document search (RAG) · agentic RAG · GraphRAG (later) · per-user memory
     │
 MODELS          router: cheap fast cloud model (default) · strong model (hard tasks) · private local model
                 (Ollama / vLLM, on-site) · embedding model
     │
 SAFETY          input/output validation · tool allow-lists · structured outputs · approval tiers by risk ·
                 data minimisation · kill switch · red-team tests
     │
 OPERATIONS      Langfuse: traces, evaluations, prompt versions, cost · alerts · tests before every release
```

**What each layer does, in plain words:**

| Layer | Job | Main tools |
|---|---|---|
| Channels | Where people talk to the AI workers | WhatsApp Business Platform, web, e-mail, SMS/USSD for basic phones |
| Gateway | Who is this, which business are they from, what may they see | Keycloak or Supabase Auth, FastAPI, Redis |
| n8n | **Plumbing**: "when an invoice e-mail arrives, every morning at 7, when M-Pesa pays…"; hundreds of ready connectors | n8n (self-hosted) |
| LangGraph | **Thinking**: multi-step reasoning, choosing tools, several agents working together, pausing for a person's approval and resuming | LangGraph (MIT licence), PostgreSQL checkpointer |
| Temporal | **Never losing work**: processes that run for days and must survive crashes (funded stage) | Temporal (MIT licence) |
| Tools | The **only** way agents touch business systems, each with the smallest permission possible | MCP servers, REST APIs, our SQL guard |
| Knowledge | **Numbers** from the database (never from the model's memory); **documents** from search | PostgreSQL + semantic layer, pgvector |
| Models | The right model for each job and budget | Gemini Flash-Lite/Flash, others; Ollama/vLLM on-site |
| Safety | Make tricks harmless; block or escalate risky actions | Guards, allow-lists, approval tiers |
| Operations | See every step, measure quality and cost, catch regressions | Langfuse (MIT, self-hostable) |

**Why this split matters:** n8n is excellent at connecting systems on triggers and schedules, but
weak at long reasoning and complex approvals. LangGraph is the reverse. The production pattern is
**n8n for plumbing, LangGraph for thinking, PostgreSQL as the shared memory, and every action going
through a guarded tool with an approval rule.**

## 4. The building blocks: tools, patterns and agents

### 4.1 The patterns (Anthropic, "Building Effective Agents")

| Pattern | What it is | Example at a client | Built with |
|---|---|---|---|
| **Single AI step** | One model call inside a workflow | Classify an incoming e-mail | n8n AI node |
| **Prompt chaining** | Steps in a fixed order, each simpler | Read invoice → extract fields → write summary | n8n or LangGraph |
| **Routing** | Classify, then send to the right specialist | "Is this a complaint, an order or a question?" | LangGraph router |
| **Parallelisation** | Several calls at once, then combine | Check one document against 5 rules together | LangGraph |
| **Orchestrator-workers** | A lead agent splits the task and delegates | "Prepare the month-end pack" → sales, stock and debtors workers | LangGraph supervisor |
| **Evaluator-optimizer** | One step produces, another checks, loop until it passes | Extracted invoice checked against totals and the eTIMS format | LangGraph |
| **Autonomous agent** | Decides its own steps with tools, in a loop | Ask Kovela's query → check → retry loop | LangGraph |

### 4.2 The AI workers Kovela can offer (the catalogue)

| AI worker | Does | Pattern | Tools | Autonomy (section 7) |
|---|---|---|---|---|
| **Customer service** | Answers on WhatsApp from the client's documents; hands over to a person | Routing + RAG | Knowledge base, CRM | Acts on answers; escalates refunds |
| **Order taker** | Takes orders, checks stock, sends an M-Pesa payment request | Chaining | Stock, M-Pesa STK Push | Acts within limits |
| **Data analyst** (built: Ask Kovela) | Answers business questions with numbers | Agent + guard | Read-only SQL | Read only |
| **Briefing writer** | Morning and weekly summaries, alerts | Chaining, scheduled | SQL, WhatsApp | Acts (sends reports) |
| **Document intake** | Invoices, receipts, delivery notes → structured data | Evaluator-optimizer | OCR/vision model, ERP | Drafts; a person approves the posting |
| **Reconciliation** | Matches M-Pesa, bank and sales; expenses against eTIMS invoices | Parallel + agent | Files, eTIMS, ledger | Suggests matches; a person approves |
| **Procurement** | Reorder and transfer drafts, supplier messages | Orchestrator + human approval | Stock, forecast model, e-mail, WhatsApp | Drafts → approval |
| **Collections** | Polite reminders to customers who owe money | Chaining + rules | Debtors list, WhatsApp/SMS | Acts within templates |
| **HR and admin** | Leave requests, policy questions | Routing + RAG | HR sheet, policies | Drafts → approval |
| **Compliance** | KRA, ODPC and sector rules; deadlines | Agentic RAG | Regulation documents, calendar | Read and remind |
| **Supervisor** | Picks the right worker for any request | Routing / orchestrator | All of the above | Delegates |

**The data science and ML edge** (what Kovela adds beyond n8n agencies):
- **Demand forecasting** feeding the procurement worker
- **Anomaly detection** for theft, fraud and unusual reconciliation gaps
- **Measured text-to-SQL accuracy**
- **Fine-tuned small models** for speed and privacy
- **Churn and credit-risk scores** for collections

## 5. Combinations: worked examples you can picture

**A. Morning briefing (any business with data)**
```
n8n schedule 06:30 → LangGraph briefing agent → SQL tool (read-only, guarded) → numbers
   → writes 5 bullet points (checked: every number must appear in the query results)
   → n8n → WhatsApp to the owner at 07:00
```

**B. Invoice to accounts with eTIMS (document intake + approval)**
```
E-mail with invoice PDF → n8n trigger → vision model extracts supplier, items, VAT, total
   → evaluator: totals add up? supplier known? eTIMS fields present?   (fails → back to extraction, max 2 tries)
   → LangGraph interrupt: "Post KES 48,200 from Savannah to stock purchases? [Approve] [Edit] [Reject]" (WhatsApp)
   → approved → ERP tool posts it → audit log → weekly report of anything still unmatched
```

**C. WhatsApp customer service with handover**
```
Customer message → gateway (which business? mask phone numbers in logs)
   → router: question | order | complaint | other
       question  → RAG over the business's own documents → answer, with the source
       order     → order-taker worker → stock check → M-Pesa payment request
       complaint → summarise → hand over to a staff member with full context
   → every answer traced in Langfuse; weekly quality review of a sample
```

**D. Back-office multi-agent month-end (corporate)**
```
Finance manager: "Prepare the month-end pack"
   → supervisor (orchestrator)
        ├─ reconciliation worker  (M-Pesa + bank vs ledger)   → exceptions list
        ├─ debtors worker         (who owes, how long)        → collection plan
        ├─ stock worker           (valuation, slow movers)    → write-off candidates
        └─ analyst worker         (P&L vs last month)         → commentary
   → evaluator checks every figure against the source queries
   → draft pack + "3 items need your decision" → manager approves → PDF + e-mail to directors
```

## 6. Plugging into a business safely

### 6.1 Businesses that already have systems: connect in this order of preference

| Method | When | Notes |
|---|---|---|
| 1. Official API / webhooks | The system has one (most modern ERPs, M-Pesa Daraja, KRA eTIMS) | Best: stable and permissioned. Use a dedicated service account with least privilege. |
| 2. Read-only database access | On-site systems with a database | A read-only user on safe views (exactly how Ask Kovela works), or a read replica so the live system isn't slowed |
| 3. Scheduled exports | Older systems that can export CSV/Excel | n8n picks up files from e-mail, SFTP or a shared folder |
| 4. E-mail parsing | Systems that only send reports by e-mail | n8n reads them; the AI extracts the data |
| 5. Screen automation (RPA) | No API, no export, no database | Last resort: fragile when the screen changes |

**Writing back into a client's system** always goes through one tool per action ("create purchase
order", "post invoice"). Each has input checks, limits and an approval rule. The AI never gets
general write access.

### 6.2 Businesses with no system at all: digitise conversationally first

```
Staff send sales, expenses and stock counts as WhatsApp messages or photos
   → document/intake worker turns them into records
   → Google Sheets (smallest businesses) or Odoo Community (free, open source: inventory, sales, accounting)
   → M-Pesa Daraja for payments, KRA eTIMS for invoices
   → then the same AI workers as everyone else: briefing, analyst, reconciliation, collections
```

This is a strong offer for Kenya's 7.4 million micro, small and medium businesses. **The AI is how
they get a system in the first place**, without staff having to learn new software.

### 6.3 The safety checklist for every client (OWASP-aligned)

- [ ] Every tool has the **smallest permission** possible: read-only unless writing is the whole point
- [ ] **Approval rules** for anything involving money, customers or deletion (section 7)
- [ ] All inputs, documents and tool results are **treated as untrusted** (prompt injection); instructions only come from the system prompt
- [ ] **Structured outputs and validation** before any tool runs
- [ ] **Personal data minimised** and masked in logs; data stays in Kenya where required (DPA §49 for sensitive data); ODPC registration
- [ ] **Audit log** of every question, tool call and approval
- [ ] **Test set + attack tests** for each AI worker, run before every change
- [ ] **Cost limits** per client per day; **kill switch** per worker
- [ ] A **named person at the client** who owns each AI worker

## 7. Humans in the loop

**Autonomy levels.** Each action is assigned one, by its risk:

| Level | The AI… | Example | Human |
|---|---|---|---|
| **0 Suggest** | Shows a recommendation | "Stock of Panadol will run out in 4 days" | Decides everything |
| **1 Draft** | Prepares the action | A purchase order, ready to send | Edits and sends |
| **2 Act with approval** | Waits for a tap | "Send this PO? [Approve] [Edit] [Reject]" on WhatsApp | Approves each one |
| **3 Act, then notify** | Acts within limits and reports | Sends payment reminders using approved templates | Reviews daily, can undo |
| **4 Autonomous within limits** | Acts alone below a threshold | Answers FAQs; auto-approves orders under KES 5,000 from known suppliers | Audits samples weekly |

**How it works technically:** a LangGraph `interrupt` pauses the agent and saves its state in
PostgreSQL. n8n sends a WhatsApp message with buttons. The reply resumes the graph exactly where it
stopped, even days later. Every approval is logged with who, when and what.

**Rules:**
- Start every new AI worker **one level lower** than you think it needs.
- Move it up only when its measured accuracy over at least 4 weeks justifies it.
- Corrections from people become new test cases and worked examples, the same learning loop as Ask Kovela's 👍/👎.

## 8. Deployment options

| Option | For | How | n8n licence |
|---|---|---|---|
| **Kovela Cloud (shared)** | Small businesses | One platform, separate data per client | Kovela runs the workflows; clients don't edit them (allowed). Hosting clients' own editable workflows together needs n8n Enterprise. |
| **Dedicated instance** | Medium businesses | A separate server per client | Each client has its own instance (allowed) |
| **On-site (Kovela Box)** | Banks, hospitals, pharmacies, government | A private appliance in the building | Client's own instance |

**Data location:** Microsoft and G42 are building a geothermal-powered data centre at Olkaria to host
a new Azure East Africa region. It's announced but not yet confirmed operational, so check its status.
Until then, use local hosting or the client's own premises for sensitive data, and cloud models only
with data minimisation.

## 9. Broke today: the bootstrap stack

| Need | Bootstrap choice | Monthly cost |
|---|---|---|
| Servers | 1-2 small cloud servers (Docker Compose: n8n, PostgreSQL + pgvector, FastAPI + LangGraph, Langfuse, Redis) | ~$20-60 |
| AI models | Gemini Flash-Lite (~$0.10 / $0.40 per million tokens) + free tiers + **startup credits** | ~$0-50 at first |
| WhatsApp | Meta Cloud API directly: ~KES 0.52 per service/utility message, KES 3 per marketing message (Kenya, from October 2026) | Passed to clients |
| SMS / USSD | Africa's Talking: ~KES 0.80 per SMS | Passed to clients |
| Development | Your laptop + GitHub (private repo exists) | $0 |
| Observability | Langfuse, self-hosted | $0 |
| **Total fixed** | | **~$50-150 a month (KES 6,500-20,000)** |

**Credits to apply for now:**
- Google for Startups Accelerator Africa (AI-first cohort): up to **$350,000** in cloud credits
- **NVIDIA Inception:** free to join; eligible members can access up to $150,000 in cloud credits
- AWS Activate: $1,000 for self-funded founders, more through accelerators
- Microsoft for Startups
- These programs can be combined.

**What two founders do:** sell and deliver 3 productised AI workers (section 11), reuse every
component, build the flagship on the same platform, and document every client result as a case study.

## 10. Funded tomorrow: the scaled stack

*For a pre-seed or seed round of roughly $250,000-1,000,000.*

| Area | Upgrade |
|---|---|
| **Team (6-8)** | 2 founders + 2 AI/backend engineers + 1 integration engineer + 1 customer-success/sales + 1 designer (part-time). Kenyan pay: software engineers average about KES 172,000 a month; ML engineers about KES 216,000; senior engineers KES 250,000-500,000+. |
| **Platform** | Containers on managed infrastructure; Temporal for durable processes; a separate data store per client; automated tests and deployments |
| **Models** | A model router with fallbacks; **fine-tuned small models** (QLoRA) for the commonest tasks; vLLM on rented GPUs for private, fast inference |
| **Private tier** | The Kovela Box (see `KOVELA_BOX.md`) |
| **Security and trust** | Penetration tests, an ISO 27001 path for corporate clients, data protection impact assessment templates, a bug bounty later |
| **Product** | A self-service portal: client dashboards of what each AI worker did, approvals inbox, cost and quality reports, a template library of AI workers |
| **Go-to-market** | Partner channels: accounting firms, ERP resellers, distributors, banks' SME programmes |

## 11. Pricing (rough draft)

**Benchmarks:**
- Global AI-automation agencies charge **$2,500-15,000 setup** and **$1,000-5,000 a month**.
- Salesforce Agentforce charges about **$2 per conversation**.
- Microsoft Copilot Studio charges **$0.01 per credit**.
- Kenyan small businesses can't pay global prices, but corporates (banks, insurers, telcos, large distributors) can approach them.

**Kovela's draft prices (all hypotheses, to test):**

| Offer | Setup (once) | Monthly | Notes |
|---|---|---|---|
| **AI audit** (find the 3 best automations, with the KES value of each) | KES 25,000-75,000 | | Credited against the build if they go ahead |
| **Single automation** (n8n workflow with an AI step) | KES 50,000-150,000 | KES 10,000-25,000 | Monitoring, fixes, small changes |
| **AI worker** (customer service, document intake, reconciliation…) | KES 150,000-400,000 | KES 25,000-60,000 | Includes a test set, approvals, monthly report |
| **Multi-agent back office** (corporate) | KES 800,000-3,000,000 | KES 100,000-300,000 | Dedicated instance, service level, quarterly review |
| **Per-outcome option** | Lower setup | e.g. KES 5-15 per resolved conversation, or per document processed | Far below Agentforce's ~KES 260 per conversation |
| **Products** (Pharmacy Copilot) | KES 50,000-150,000 | KES 3,000-7,500 per branch | See `BUSINESS_STRATEGY.md` |

**Usage pass-through:** WhatsApp, SMS and heavy model usage are billed at cost plus a margin, with a
monthly cap agreed in advance.

**Rule:** price on the client's measured saving, not on hours. "This worker saves you KES 120,000 a
month; it costs KES 40,000."

## 12. Flagship ideas, scored

Each idea is scored 1-5 on: **pain** (how much it hurts), **pay** (willingness and ability to pay),
**data** (how easy to get the data), **edge** (does Kovela's DS/ML depth matter), **speed** (to a
working MVP) and **reach** (how many customers).

| Idea | Pain | Pay | Data | Edge | Speed | Reach | Total | Notes |
|---|---|---|---|---|---|---|---|---|
| **Kovela Reconcile:** M-Pesa + bank + eTIMS reconciliation for SMEs, **sold through accounting firms** | 5 | 4 | 4 | 4 | 4 | 5 | **26** | eTIMS validation of every 2026 return makes it urgent. One accounting firm brings many clients. Anomaly detection is a real edge. |
| **Kovela Pharmacy Copilot** (base already built) | 4 | 4 | 3 | 5 | 4 | 4 | **24** | Deep in one sector; strong ROI story; ODPC and eTIMS hooks |
| **"Ask your data" for corporates** (on-site, governed text-to-SQL) | 4 | 5 | 3 | 5 | 3 | 3 | **23** | Banks and insurers with data that can't leave; the Kovela Box; longer sales cycles |
| **Document intake for insurers and logistics** (claims, delivery notes) | 4 | 4 | 4 | 4 | 3 | 3 | **22** | Evaluator-optimizer pattern; measurable hours saved |
| **WhatsApp order-to-cash for distributors** (retailers order, M-Pesa pays, credit managed) | 4 | 3 | 3 | 3 | 4 | 4 | **21** | Local competitors exist (WhatsApp commerce startups) |
| **SACCO member assistant** (balances, loan eligibility, document intake, collections) | 4 | 3 | 2 | 4 | 3 | 4 | **20** | *Hypothesis:* needs core-banking access and regulator comfort |
| **Clinic front desk** (appointments, reminders, claims checklist) | 3 | 3 | 3 | 3 | 4 | 4 | **20** | *Hypothesis:* health-data rules apply |
| **School fees and parent communication** | 3 | 2 | 3 | 2 | 5 | 4 | **19** | Easy to build; lower willingness to pay |

**Recommendation:** run **two flagships on one platform**:
- **Kovela Reconcile** for fast, broad revenue through accountants
- **Kovela Pharmacy Copilot** for depth and the strongest ROI story

Keep "Ask your data / Kovela Box" as the corporate and premium path.

**The full spec for Kovela Reconcile**, including a 12-week build plan, is in `KOVELA_RECONCILE.md`.

## 13. Feasibility study

### 13.1 Market

| Signal | Evidence | Meaning for Kovela |
|---|---|---|
| Global growth | AI agents market forecast about **$7.8B (2025) → $50B+ (2030)**, about 45% a year (MarketsandMarkets, Grand View Research) | The category is growing fast |
| Automation demand | **n8n:** about $40M annual recurring revenue (July 2025), 230,000+ active users, valued at $2.5B (Oct 2025), with SAP investing at $5.2B (May 2026) | Businesses are paying for exactly this kind of automation |
| Kenyan demand | 96% of organisations started AI; customer service is the top use (54.8%); **lack of expertise is the top barrier (48.8%)** | **The gap is skills, which is exactly what Kovela sells** |
| African SMEs | 58% of MSMEs surveyed in South Africa, Nigeria, Kenya and Ethiopia actively use AI tools | Small businesses are already willing |
| Size of the base | About 7.4 million MSMEs in Kenya (KNBS); WhatsApp used by about 54% of Kenyans (Communications Authority) | A huge, reachable base on WhatsApp |
| Regulatory catalysts | eTIMS validation of all 2026 returns; ODPC registration (mandatory for health); the National AI Strategy 2025-2030 | Deadlines create urgency to buy |
| Infrastructure | Microsoft/G42 $1B data centre for an Azure East Africa region (announced); Swahili/English model commitments | Local hosting options are improving |

### 13.2 Competitors

*A fuller, named list, with where each could beat Kovela, is in `COMPETITORS.md`.*

| Type | Examples | Strength | Weakness | Kovela's angle |
|---|---|---|---|---|
| Global enterprise agent platforms | Salesforce Agentforce, Microsoft Copilot Studio | Brand, integration with their own suites | Priced for large enterprises (e.g. $2 per conversation), need their ecosystems, not local | 10-20× cheaper per interaction; works with local systems (M-Pesa, eTIMS) |
| Do-it-yourself automation tools | n8n, Zapier, Make | Powerful, cheap | The client still needs the skills (Kenya's #1 barrier) | Kovela *is* the skills, using these tools underneath |
| Local WhatsApp commerce and chatbot startups | Sukhiba Connect ($1.5M raised), ChatPilot | Strong in WhatsApp sales | Front-office focus; less data and back-office depth | Back-office, data and reconciliation focus; could partner |
| Local AI/automation agencies | SmartBizSystems, Tijwa | Local relationships | Mostly marketing and chatbots; few measured results | Measured ROI, trust and testing discipline, DS/ML depth |
| Vertical software | Maisha Meds (about 5,700 pharmacies and clinics in 4 countries) | Owns the workflow and data | Not an AI-agent layer for chains' existing systems | Partner or integrate; Copilot sits on top of existing systems |

### 13.3 Technical feasibility: high

- Kovela has already built a guarded data agent with measured accuracy: **87%** on the main set,
  **82%** on the secret set, and **125 of 125** attacks blocked.
- Every core tool is mature and open source: n8n (fair-code), LangGraph (MIT), Langfuse (MIT),
  Temporal (MIT), PostgreSQL + pgvector, Odoo Community.
- The founders are a data scientist and an ML engineer, which covers the hardest parts:
  evaluation, retrieval, forecasting and fine-tuning.

### 13.4 Financial feasibility: an illustration with stated assumptions

**Assumptions:**
- Small-business AI-worker retainer: about KES 40,000 a month; corporate retainer: about KES 150,000 a month
- Average setup fee: about KES 150,000
- Pharmacy Copilot: about KES 5,000 per branch a month
- Fixed running costs: about KES 20,000-60,000 a month
- Two founders paid modestly: KES 150,000 each

**So break-even is about KES 360,000 a month in recurring revenue** (about 9 small-business retainers).

| Month 12 | Conservative | Base | Optimistic |
|---|---|---|---|
| Small-business retainers | 6 (KES 240k) | 10 (KES 400k) | 15 (KES 600k) |
| Corporate retainers | 0 | 1 (KES 150k) | 3 (KES 450k) |
| Pharmacy Copilot branches | 20 (KES 100k) | 50 (KES 250k) | 120 (KES 600k) |
| **Monthly recurring revenue** | **~KES 340k** | **~KES 800k** | **~KES 1.65M** |
| Setup fees over the year | ~KES 1.5M | ~KES 2.25M | ~KES 3.5M |
| Break-even? | About break-even | Yes, with room to hire | Yes; strong case for a seed round |

**Gross margins** are high (agency benchmarks run ~90% on tooling costs; Kovela's model costs per
question are a few shillings). The real limit is **delivery time per client**, which is why
productised AI workers and reusable components matter.

### 13.5 Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Sales take longer than planned | High | Productised offers, the AI audit as an entry point, accountant and distributor partners, case studies |
| Clients' data is messy or missing | High | The conversational digitising offer (6.2); charge setup fees; start from exports |
| Projects that don't show value (Gartner/MIT pattern) | Medium | Outcome measured from day one; back-office focus; stop early if no value |
| An AI worker makes a costly mistake | Medium | Autonomy levels, approvals, limits, tests, audit, kill switch, insurance later |
| Platform changes (WhatsApp prices, model prices, n8n licence) | Medium | Pass usage costs through; model router; respect licences; own the core logic in LangGraph |
| Competition commoditises chatbots | High | Don't sell chatbots; sell measured back-office results and trust |
| Founders stretched too thin | High | Two flagships maximum, one platform, monthly milestones |

### 13.6 Verdict

**Feasible, and the bigger risk is selling, not technology.** Demand is real and growing, the main
Kenyan barrier is skills (what Kovela sells), the tools are mature and free, and costs are tiny.
Kovela should win by doing what the failure studies say most don't:
- measurable back-office results
- the simplest pattern that works
- strict safety with humans in control
- evaluation before every release

## 14. The next 90 days and the next 12 months

| When | Do | Success looks like |
|---|---|---|
| **Weeks 1-2** | Register the business (and with the ODPC as needed); a one-page offer for 3 productised AI workers; apply for Google, NVIDIA, AWS and Microsoft credits; publish the Kovela demo | Credits applied for; demo live |
| **Weeks 2-6** | 25 conversations (pharmacy chains, accounting firms, distributors); 5 paid AI audits; build the bootstrap platform (section 9) with the briefing worker and the reconciliation worker | 5 audits sold; platform running |
| **Weeks 6-12** | 3 AI workers live at paying clients; 3 Pharmacy Copilot pilots; first accounting-firm partner for Kovela Reconcile; first case study with KES saved | 3 retainers; 1 partner; case study |
| **Months 4-6** | Add approvals (LangGraph interrupts via WhatsApp), Langfuse evaluations per worker, the template library | 8-10 retainers; break-even in sight |
| **Months 6-12** | Second flagship scaled through partners; fine-tuned small models on credits; Kovela Box for one privacy-first client; raise pre-seed if the numbers hold | Base-case MRR ~KES 800k; seed conversations |

**Measure every month:**
- recurring revenue
- KES saved per client
- hours saved per client
- AI-worker accuracy and approval rates
- cost per client
- clients who leave

## Sources

**Failure rates, risk and design patterns**
- [Anthropic: Building Effective Agents](https://www.anthropic.com/research/building-effective-agents)
- [Gartner: over 40% of agentic AI projects cancelled by 2027 (Outlook Business)](https://www.outlookbusiness.com/artificial-intelligence/over-40-of-agentic-ai-projects-will-be-scrapped-by-2027-says-gartner) · [New Electronics](https://www.newelectronics.co.uk/content/news/over-40-of-agentic-ai-projects-could-be-cancelled-by-2027)
- [MIT NANDA, "The GenAI Divide" (Computing)](https://computing.co.uk/news/2025/ai/mit-report-95pc-corporate-generative-ai-pilots-fail) · [National CIO Review](https://nationalcioreview.com/articles-insights/extra-bytes/mit-finds-genai-projects-fail-roi-in-95-of-companies/)
- [OWASP Top 10 for LLM Applications 2025 (Invicti)](https://www.invicti.com/blog/web-security/owasp-top-10-risks-llm-security-2025) · [Gravitee guide](https://www.gravitee.io/blog/owasp-top-10-for-llm-applications-2025-a-practical-guide)

**Market and adoption**
- [AI agents market (BCC Research)](https://www.bccresearch.com/market-research/artificial-intelligence-technology/ai-agent-market.html?ro=yes) · [Omdia on agentic AI](https://www.businesswire.com/news/home/20250922194426/en/New-Omdia-Analysis-Shows-Agentic-AI-Outpacing-Growth-Rates-of-Traditional-Generative-AI)
- [n8n funding and users (Pulse 2.0)](https://pulse2.com/n8n-180-million-series-c-at-2-5-billion-valuation-raised-for-expanding-ai-orchestration-platform) · [n8n (Sacra)](https://sacra.com/c/n8n/) · [n8n (Wikipedia)](https://en.wikipedia.org/wiki/N8n)
- [AI adoption in Kenya (Capital FM)](https://capitalfm.africa/from-ai-pilots-to-profits-kenyas-businesses-face-test-of-measurable-returns/) · [Barriers to AI adoption in Kenya (The Star)](https://www.the-star.co.ke/news/infographics/2025-11-04-ai-adoption-in-kenya-key-barriers) · [Generative AI and Kenyan small businesses (BFA Global)](https://bfaglobal.com/?p=284842)
- [Kenyan AI startups (au-startups)](https://au-startups.com/startups/sector/ai/kenya) · [Sukhiba Connect](https://au-startups.com/startups/sukhiba-connect) · [ChatPilot](https://peerlist.io/company/chatpilot) · [Tijwa](https://clutch.co/profile/tijwa) · [SmartBizSystems](https://www.goodfirms.co/company/smart-biz-systems)

**Pricing, tools and infrastructure**
- [Agency pricing benchmarks (Digital Agency Network)](https://digitalagencynetwork.com/ai-automation-pricing/) · [Codewave](https://codewave.com/feeds/blog/ai-automation-agency-pricing)
- [Salesforce Agentforce pricing](https://cosupport.ai/articles/salesforce-agentforce-pricing) · [Copilot Studio pricing (CloudZero)](https://www.cloudzero.com/blog/copilot-studio-pricing/)
- [n8n licence FAQ](https://docs.n8n.io/n8n-community-license/community-license/license-faq) · [LangGraph persistence and human-in-the-loop](https://docs.langchain.com/oss/python/langgraph/persistence.md)
- [Temporal for AI agents](https://blog.elest.io/temporal-open-source-durable-workflows-for-apps-ai-agents/) · [Langfuse (open source)](https://bigdataboutique.com/what-is-langfuse) · [Model Context Protocol security](https://corgea.com/learn/mcp-security-best-practices) · [pgvector](https://pgxn.org/dist/vector) · [Odoo](https://en.wikipedia.org/wiki/Odoo)
- [Africa's Talking (SMS/USSD)](https://www.apitracker.io/a/africastalking) · [Kenya SMS API pricing (McTaba)](https://mctaba.com/learn/coding/sms-apis-kenya)
- [Microsoft and G42 Kenya data centre (TechRadar)](https://www.techradar.com/pro/microsoft-and-g42-are-building-a-dollar1-billion-data-center-in-africa-powered-by-geothermal-energy) · [Intelligent CIO](https://www.intelligentcio.com/africa/2024/05/22/microsoft-and-g42-announce-us1-billion-comprehensive-digital-ecosystem-initiative-for-kenya/)
- [Software engineer salaries in Kenya (Lifeindexed)](https://lifeindexed.com/salary/africa/kenya/software-engineer/2025/) · [AI salaries in Kenya (McTaba)](https://mctaba.com/learn/software-ai-engineering/salaries-kenya)

**Also used** (see `BUSINESS_STRATEGY.md` and `KOVELA_BOX.md` for links): Kenya Data Protection Act 2019,
ODPC registration rules, KRA eTIMS, WhatsApp Business pricing in Kenya, Gemini API pricing, startup
credit programmes, KNBS MSME survey, Communications Authority WhatsApp data.
