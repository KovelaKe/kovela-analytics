# Kovela: flagship product and growth strategy

*For the Kovela business plan. Written October 2026 for a Kenyan AI startup with little capital.
Researched; sources at the end. Prices and numbers marked "hypothesis" must be tested with customers.
Currency: about KES 130 to the US dollar.*

---

## 1. The situation

**What Kovela already has (built and tested):**
- A full analytics product for pharmacy chains: 8 dashboard pages (sales, products and profit,
  customers, stock levels, expiry risk, stock loss, branch transfers, suppliers), each opening with a
  plain-language summary of what matters.
- **Ask Kovela**, an AI analyst that turns plain-English questions into database queries. It is guarded
  by a security layer, a read-only database login and branch limits. It scores **87%** on a 46-question
  test, **82%** on a secret test never used while improving it, and blocks **125 of 125** attack checks.
- The discipline most AI startups lack: a semantic layer (business definitions), proven test sets, attack
  tests, an audit log and complete documentation.
- Skills in data, AI agents, automation (n8n), LangChain/LangGraph and retrieval (RAG).

**The constraints:**
- No capital for hardware. A private AI that is *fast* needs a graphics card (see `KOVELA_BOX.md`).
- Each client's data has to be imported from their own till or ERP system, which is real work per client.
- A small team.

**The key insight:** speed is only a problem when the AI must run on the client's own hardware. A
startup can avoid that problem for most customers:
1. **Run the AI in the cloud, but send it no personal data**: only questions, definitions and business
   totals (section 4). Answers then take 1-3 seconds for a few shillings a month.
2. **Deliver most of the value without waiting**: a morning briefing and alerts are computed overnight,
   so speed doesn't matter for them.
3. **Keep the Kovela Box** (fully private, on-site) as the premium tier for clients who demand it. They pay for the hardware.

## 2. The flagship: Kovela Pharmacy Copilot (working name)

> **An AI operations team for pharmacy chains that lives on WhatsApp and the web.** Every day it
> watches stock, money and suppliers, tells the owner what matters, answers any question about the
> business in seconds, and prepares the actions (reorders, transfers, supplier messages) for one-tap
> approval.

### 2.1 Why pharmacies first

| Reason | Evidence |
|---|---|
| The pain is measured in shillings | Expired stock, stock-outs, stock going missing, late suppliers, money tied up on shelves |
| Owners already use software | Maisha Meds supports about 5,700 pharmacies and clinics across Kenya, Nigeria, Tanzania and Uganda |
| Chains are growing and consolidating | Goodlife (Kenya's largest chain) has nearly 150 branches; Haltons is the second largest; many mid-size chains below them |
| Regulation creates must-have needs | Health providers must register with the ODPC. From the 2026 income year, expenses must be backed by eTIMS invoices, and KRA validates returns against eTIMS data from 1 January 2026. |
| Kenya's AI priorities | The National AI Strategy 2025-2030 names healthcare as a priority sector |
| Already built | The whole demo is a pharmacy chain |

**First customers:** mid-size chains with **3-30 branches**. They're too big for spreadsheets and too
small for an analytics team. Later, independent pharmacies through distributors.

### 2.2 What it does

| The owner's job | Feature | Status |
|---|---|---|
| Know what matters every morning | A **7 a.m. WhatsApp briefing**: yesterday's sales against normal, what's running low, what expires soon, what went missing, which supplier is late | Dashboard logic built; briefing to build |
| Ask anything, anytime | **Ask Kovela on WhatsApp and the web**, in English and Swahili | Engine built |
| Stop losing stock | Expiry and transfer suggestions; an alert when a batch won't sell in time | Logic built |
| Act fast, safely | Drafts a **reorder, transfer or supplier message**; the owner replies "YES" to approve | To build (LangGraph, human approval) |
| Stay compliant | eTIMS reconciliation (are expenses backed by valid invoices?), ODPC checklist, questions on PPB/KRA/ODPC rules answered from the documents | To build |
| Get paid | M-Pesa reconciliation (Safaricom Daraja API); insurance and credit money owed | To build |

**The value story, illustrated with the demo data (made up, but realistic):** over six months the
demo chain lost **KES 1.87M** of stock at counts, has **KES 15.3M** of stock expiring within 90 days,
and the suggested transfers would save about **KES 5.0M**. Saving even 5-10% of that pays for the
product many times over. Pilots must measure this on real data, because that measurement is what sells it.

## 3. The engine underneath: a reusable agent platform

```
 WhatsApp · web app · dashboard
            │
   Gateway: login, branch limits, per-user limits, audit log
            │
   Supervisor (LangGraph): understands the request and picks the specialist
   ├── Analyst agent      numbers: text-to-SQL on the semantic layer (guarded, read-only)   ← built
   ├── Inventory agent    reorder and transfer suggestions (stock maths)                     ← logic built
   ├── Procurement agent  drafts orders and supplier messages → waits for human approval
   ├── Compliance agent   answers from KRA / ODPC / PPB documents (agentic RAG)
   └── Briefing agent     scheduled daily and weekly summaries (no waiting)
            │
   Tools: PostgreSQL (semantic layer) · n8n (WhatsApp, e-mail, schedules, till sync)
          · M-Pesa Daraja · KRA eTIMS
            │
   Model router: fast cloud model with no personal data (default) | private local model (Kovela Box)
   Release gate: accuracy tests + attack tests before every update
```

### 3.1 Where each technology fits, and where it doesn't

| Technology | Use it for | Don't use it for |
|---|---|---|
| **n8n** | Connecting systems and schedules: WhatsApp, e-mail, Google Sheets, till exports, M-Pesa and eTIMS events; quick automations for agency clients | The core reasoning. **Licence:** Kovela may build and run automations for clients and use n8n behind the scenes, but may not host n8n for clients to build their own workflows. Hosting several clients' workflows and credentials together needs n8n's Enterprise licence. |
| **LangChain** | Ready-made connectors to models and tools, when convenient | Hiding the guard or the tests inside a black box |
| **LangGraph** | Multi-step and multi-agent work with saved state and human approval: pause on "approve this reorder?", resume when the owner replies. State is saved in PostgreSQL. | Simple one-shot questions (the current loop is enough) |
| **Multi-agent** (supervisor + specialists) | Separating jobs with different tools and permissions: the analyst only reads, procurement only drafts, nothing acts without approval | Adding agents for show: each one adds cost, delay and ways to fail |
| **RAG** (vector search) | Documents: procedures, product leaflets, KRA/ODPC/PPB rules, supplier contracts | Numbers: those always come from the database |
| **Agentic RAG** | The agent decides what to look up and checks whether it found enough (compliance questions) | |
| **GraphRAG** | Later: questions across many connected documents ("main complaints in 2,000 customer messages") | Small document sets or live data: building the graph is slow and costly |
| **Text-to-SQL + semantic layer** (built) | Every business number | |

### 3.2 The differentiator: trustworthy agents

Most agent demos break when someone tries to trick them, or they invent numbers. Kovela can show:
- a guard that only lets safe, read-only queries through
- a database login that physically can't change anything or see other branches
- an audit log of every question
- tests with published scores, plus a secret test set
- human approval before any action

The positioning: **"agents you can trust with your business."**

## 4. Speed without money: the data-minimised cloud design

**What goes to the cloud AI model:** the question; the table descriptions and definitions; similar
worked examples; and the query's result, which is **business totals** (sales per branch, stock per
product, supplier delays).

**What never goes:** customer names, phone numbers, IDs and individual purchase histories (personal
health data). This is enforced in code, not by promise:
- the cloud-mode views contain no personal columns
- a filter blocks any result containing personal columns from being sent
- questions about individual customers run only on the Kovela Box

**Why it matters legally:** business totals aren't personal data, so the Data Protection Act's rules
on sending personal data abroad (sections 48-49) shouldn't apply to them. A lawyer must confirm this.
Customer-level data stays in Kenya, in the client's database. When Kovela hosts that database, Kovela
is a data processor and registers with the ODPC.

**Cost per question** (Google's published prices, about 4,000 tokens in and 300 out):

| Model | Cost per question | 1,000 questions a month |
|---|---|---|
| Gemini 2.5 Flash-Lite ($0.10 / $0.40 per million tokens) | ~$0.0005 (~KES 0.07) | ~KES 70 |
| A stronger Flash model ($0.75 / $3.75 per million tokens) | ~$0.004 (~KES 0.5) | ~KES 500 |

**Speed:** about 1-3 seconds per question, and the morning briefing is ready before the owner wakes up.

## 5. Business model and pricing (hypotheses to test)

| Plan | For | Includes | Price (hypothesis) |
|---|---|---|---|
| **Free** | Anyone | Public demo; free "expiry and dead-stock check" report | KES 0 |
| **Starter** | Small chains | Dashboard, WhatsApp morning briefing, alerts | ~KES 3,000 per branch per month |
| **Pro** | Growing chains | + Ask Kovela (fair use), approvals for reorders and transfers, eTIMS and M-Pesa reconciliation | ~KES 7,500 per branch per month |
| **Private** | Chains that require on-site data | Kovela Box (leased), private AI, custom connectors, service level | From ~KES 25,000 per month + hardware |
| **Setup** | Every new chain | Connector to their till/ERP system and onboarding | ~KES 50,000-150,000 once |

**Unit economics for one Pro branch (estimate):** revenue KES 7,500 a month. Costs: AI about KES 100-500,
WhatsApp messages about KES 100-300 (Meta charges about KES 0.52 per service or utility message and KES 3
per marketing message in Kenya from October 2026), hosting about KES 500. That leaves a **gross margin
around 85-90%**.

**Pilots:** 60-90 days, free or discounted, in exchange for measuring the savings and a case study.

## 6. Going to market in Kenya

1. **A showcase anyone can try:** a public demo on the made-up chain (Streamlit Community Cloud + a free
   PostgreSQL + a fast cloud model), a 2-minute video, and a one-page "how we keep data safe and how
   accurate it is" with the real test scores.
2. **A free tool that opens doors:** "Upload your stock export and see how much money will expire
   unsold." It reuses the expiry maths already built, and every report is a sales conversation.
3. **Founder-led sales** to chains of 3-30 branches in Nairobi first: visit them and demo on their own data.
4. **Partners who reach thousands of pharmacies:** distributors and wholesalers, till/ERP software
   vendors, professional events (for example, the Pharmaceutical Society of Kenya), and pharmacy networks.
5. **Trust signals:** the ODPC registration certificate, the published security and accuracy page, and
   references from pilots.
6. **Swahili** in Ask Kovela and the briefings.

## 7. Funding with no money

| Source | What it gives | Notes |
|---|---|---|
| **Revenue** | Pilots converting to paid, setup fees, agency projects (section 8) | The best signal for investors |
| **Google for Startups** (Accelerator Africa, AI-first cohort) | Up to **$350,000** in Google Cloud credits, plus mentoring | Seed to Series A; African founders. Credits pay for the cloud AI. |
| **NVIDIA Inception** | Free to join; eligible members can access up to **$150,000** in cloud credits and $10,000 in inference credits | No equity; pays for fine-tuning and GPU testing |
| **AWS Activate** | $1,000 for self-funded founders; up to **$200,000** through an accelerator or investor | |
| **Microsoft for Startups** | Azure credits and tools | These programs can be combined |
| **Kenya's AI Strategy 2025-2030** | Healthcare is a named priority | Supports grant and government-partnership applications |
| **Angel or pre-seed investment** | Cash | Once pilots show measured savings in KES |

## 8. The agency track: cash now, without losing focus

Three fixed-price services that **reuse the platform's parts**:
1. **A WhatsApp AI assistant for small businesses**: answers questions, takes orders, hands over to a
   person (n8n + RAG).
2. **eTIMS and M-Pesa reconciliation automation**: matches expenses to valid eTIMS invoices and M-Pesa
   statements to sales. It becomes urgent as KRA validates 2026 returns against eTIMS.
3. **"Ask your data"** for any business with a database or spreadsheets (the Ask Kovela engine).

Rules: fixed-price packages, reuse components, cap agency work at about a third of the team's time,
and never let it stall the flagship. Respect the n8n licence (section 3.1).

## 9. 12-month roadmap

| When | Milestones |
|---|---|
| **Month 0-1** | Public demo live; apply for cloud credits; 15 conversations with pharmacy owners; the free expiry-check tool |
| **Month 1-3** | MVP: WhatsApp morning briefing, Ask Kovela on WhatsApp (cloud, no personal data), alerts; **3 pilot chains**; the first connector |
| **Month 3-6** | Approvals for reorders, transfers and supplier messages (LangGraph); eTIMS and M-Pesa reconciliation; compliance Q&A from documents; pilots converted to paid; a small model fine-tuned on credits; a savings case study |
| **Month 6-12** | The Kovela Box for privacy-first chains; a second sector on the same platform (agro-dealers, hardware stores or supermarkets); Uganda, Tanzania and Rwanda (same WhatsApp prices as Kenya) |

## 10. What to measure

- Pilots that convert to paying customers
- Monthly recurring revenue (MRR)
- **KES saved per branch per month** (expiry avoided, losses reduced, transfers made)
- Owners active each week (briefings read, questions asked)
- Ask Kovela accuracy on verified questions, and answer time
- Customers who leave (churn)

## 11. Risks

| Risk | Mitigation |
|---|---|
| Connecting each client's till system takes long | Start with spreadsheet exports and common systems; charge a setup fee; build reusable connectors |
| Larger software companies add AI | Go deeper in one sector, deliver on WhatsApp, prove trust and measured savings, partner with till vendors |
| Clients won't let any data go to the cloud | Data-minimised design; the Kovela Box tier |
| AI makes a mistake | Numbers only from the database, verified answers, human approval for every action, the query always shown |
| Running costs grow | Cheap models, cached answers, overnight briefings, limits per plan |
| Agency work swallows the product | Cap at a third of time; only take projects that reuse the platform |
| Founders spread too thin | One sector, one flagship, monthly milestones |

## Sources

- [Maisha Meds](https://maishameds.org/) · [Maisha Meds (MIT Solve)](https://solve.mit.edu/solutions/95587)
- [Goodlife Pharmacy, nearly 150 branches (The Standard)](https://thestandard.ke/business/amp/enterprise/article/2001525596/global-firm-takes-over-goodlife-pharmacy-eyes-manufacturing) · [Haltons expansion (Business Daily)](https://www.businessdailyafrica.com/bd/corporate/companies/haltons-targets-30-outlets-by-year-end-in-expansion-2266508)
- [PPB list of licensed pharmaceutical outlets](https://web.pharmacyboardkenya.org/download/list-of-registered-and-licensed-pharmaceutical-outlets-in-kenya/)
- [KNBS MSME survey (7.41 million MSMEs)](https://africacheck.org/fact-checks/reports/fact-checking-president-kenyatta-kenyas-small-businesses-its-data-tower-babel) · [WhatsApp usage in Kenya (Capital FM)](https://capitalfm.africa/whatsapp-usage-in-kenya-drops-as-tiktok-facebook-gain/)
- [KRA eTIMS and 2025/2026 returns (Khusoko)](https://khusoko.com/2026/06/08/kra-etims-expenses-2025-income-tax-returns-deadline/) · [eTIMS overview (CM Advocates)](https://cmadvocates.com/blog/demystifying-etims-why-every-business-in-kenya-should-pay-attention/) · [KRA eTIMS system-to-system integration](https://www.kra.go.ke/business/etims-electronic-tax-invoice-management-system/learn-about-etims/etims-system-to-system-integration)
- [Kenya National AI Strategy 2025-2030 (Inside Privacy)](https://www.insideprivacy.com/artificial-intelligence/kenyas-ai-strategy-2025-2030-signals-for-global-companies-operating-in-africa/) · [Strategy summary (Data4SDGs)](https://www.data4sdgs.org/news/kenya-launches-national-ai-strategy)
- [Kenya Data Protection Act 2019 (ODPC)](https://www.odpc.go.ke/wp-content/uploads/2024/02/TheDataProtectionAct__No24of2019.pdf) · [ODPC registration and fees (Bowmans)](https://bowmanslaw.com/insights/kenya-snapshot-analysis-of-the-data-protection-regulations-the-next-stage-in-data-protection-compliance-in-kenya/) · [Health providers and the DPA (Clyde & Co)](https://www.clydeco.com/zh/insights/2025/01/critical-update-for-healthcare-providers-in-kenya)
- [n8n licence FAQ](https://docs.n8n.io/n8n-community-license/community-license/license-faq) · [Agencies hosting n8n for customers (Nordflux)](https://nordflux.de/en/guides/may-my-agency-host-n8n-for-customers-fair-code-resale-gray-area-customer-access)
- [LangGraph persistence and human-in-the-loop](https://docs.langchain.com/oss/python/langgraph/persistence.md) · [GraphRAG vs vector RAG (Prem AI)](https://www.premai.io/blog/graphrag-implementation-guide-entity-extraction-query-routing-when-it-beats-vector-rag-2026/)
- [Gemini API pricing (Morph)](https://www.morphllm.com/gemini-api-pricing) · [Gemini 2.5 Flash-Lite pricing](https://pricepertoken.com/pricing-page/model/google-gemini-2.5-flash-lite)
- [WhatsApp charges for Kenyan businesses (Business Daily)](https://www.businessdailyafrica.com/bd/markets/market-news/meta-sets-whatsapp-messaging-charges-5573670) · [WhatsApp Business Platform pricing](https://developers.facebook.com/docs/whatsapp/pricing)
- [Google for Startups Accelerator Africa](https://startup.google.com/accelerator/africa) · [Startup credit programs compared 2026](https://fin.ai/learn/startup-credit-programs) · [GPU credit programs (NVIDIA Inception)](https://www.gmicloud.ai/en/blog/gpu-credit-programs-for-ai-startups-from-prototype-to-production-without-dilution)
- [Safaricom Daraja (M-Pesa API) guide](https://dev.to/msnmongare/how-to-go-live-with-m-pesa-daraja-api-production-environment-4h96)
- Kovela's own test results: `docs/ASK_KOVELA_PLAN.md` § 13.4
