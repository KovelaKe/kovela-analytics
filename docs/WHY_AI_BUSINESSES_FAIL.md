# Why AI projects and AI businesses fail, and how Kovela avoids it

*A deeper look at the evidence: why AI projects inside companies fail, why AI startups fail, what
the successful ones do differently, and what that means for Kovela. Written October 2026;
researched, with sources at the end.*

---

## 1. The headline numbers

| Study | Finding |
|---|---|
| **RAND Corporation** (2024; interviews with 65 experienced data scientists and engineers) | By some estimates **more than 80% of AI projects fail**, about **twice** the failure rate of IT projects without AI |
| **MIT NANDA, "The GenAI Divide: State of AI in Business 2025"** (300+ deployments, 150 executive interviews, 350 employees surveyed) | **95%** of corporate generative-AI pilots produced **no measurable return** |
| **S&P Global Market Intelligence** (2025; 1,000+ companies in North America and Europe) | **42%** of companies **abandoned most of their AI initiatives** in 2025, up from **17%** in 2024. The average company scrapped **46%** of AI proofs of concept before production. |
| **Gartner** (June 2025) | **Over 40% of agentic-AI projects will be cancelled by the end of 2027** |
| **CB Insights** (111 startup post-mortems) | Top reasons startups fail: ran out of cash (38%), **no market need (35%)**, out-competed (20%), flawed business model (19%), regulatory or legal problems (18%) |

**Read together:** most failures aren't about the AI being too weak. They're about **choosing the
wrong problem, missing data, poor fit with how people work, uncontrolled cost and risk, and weak
business models.**

## 2. Why AI projects fail inside companies

### 2.1 RAND's five root causes

| Root cause | What it looks like | What Kovela does instead |
|---|---|---|
| **1. The problem is misunderstood or miscommunicated** | Leaders ask for "AI" instead of a business result; engineers optimise the wrong metric | Start every engagement with an **AI audit** that names the problem and its value in KES, agreed in writing |
| **2. The necessary data is missing** | Data is scattered, dirty, undocumented or doesn't exist | A data-readiness check first; data services (`DATA_SERVICES.md`); conversational digitising for businesses with no system |
| **3. Chasing shiny technology** | Building with the newest model or framework instead of solving the problem | The simplest pattern that works; adopt new techniques only when they improve a measured number |
| **4. Weak infrastructure** | No pipelines, deployment, monitoring or data management | One shared, production-grade platform (n8n + LangGraph + PostgreSQL + Langfuse) reused for every client |
| **5. Problems too hard for current AI** | Expecting AI to do what it can't yet do reliably | Narrow, checkable tasks; humans approve consequential actions; numbers from databases, not the model |

### 2.2 MIT's "GenAI Divide": a learning gap, not a model gap

- The failures are **organisational**: AI tools that don't fit into real workflows, don't learn from
  feedback, and don't remember context. The lead author calls it a "learning gap" between tools and
  how organisations work.
- **Money goes to the wrong places:** more than half of AI budgets went to sales and marketing, while
  the **best returns came from back-office automation** (process automation, less outsourcing,
  efficiency).
- **Buying beats building:** solutions bought from specialised vendors and partners succeeded **about
  67%** of the time, while internal builds succeeded **about a third as often**.

**This is very good news for Kovela.** It's the specialised partner companies do better with, and it's
focused on the back office. Kovela closes the learning gap with:
- feedback loops: 👍/👎 → worked examples
- approval steps that fit how staff already work (WhatsApp)
- monthly reviews of measured results

### 2.3 What "back-office automation" means, and why it's where the money is

- **The front office** is the work customers see: sales, marketing, customer chat.
- **The back office** is the work that keeps the business running behind the counter: bookkeeping,
  reconciliation, invoices and receipts, stock and reorders, supplier payments, payroll preparation,
  tax filings (eTIMS, VAT), reports and paperwork.
- **MIT's finding:** over half of generative-AI budgets went to sales and marketing, but **the
  biggest returns came from the back office**: replacing outsourced work, cutting agency spending,
  and making operations faster.

**Why the back office pays:**

| Reason | What it means |
|---|---|
| The value is easy to count | Hours saved, errors avoided, penalties avoided: a number in KES that the owner believes |
| The work repeats and follows rules | So the AI's work can be checked, and tested before release |
| Mistakes stay inside | A person approves before anything reaches a customer or KRA |
| The data already exists | Statements, invoices and till records, not open-ended conversation |
| Fewer competitors | The front office is crowded with chatbots, and Meta now bans general-purpose AI chatbots on the WhatsApp Business API (from January 2026) |

**Back-office jobs in Kenya that Kovela can automate:**

| Job | Today | Automated |
|---|---|---|
| M-Pesa, bank and eTIMS reconciliation | Hours a day in Excel | **Kovela Reconcile** (`KOVELA_RECONCILE.md`) |
| Supplier invoices and eTIMS checks | Typed in by hand; missing invoices found at year-end | Read, matched, flagged monthly |
| Stock, reorders and expiry (pharmacies) | Counted by hand; expired stock thrown away | Pharmacy Copilot alerts and reorder drafts |
| Daily sales briefing | The owner phones each branch | The Kovela dashboard and Ask Kovela |
| Month-end pack | Days of copying and pasting | Generated, then checked by the accountant |
| Payment reminders | Forgotten | Drafted by AI, approved by a person, then sent |

### 2.4 S&P Global: cost, privacy and security kill projects

- The reasons given: **cost overruns, data-privacy concerns and security risks**.
- Kovela's answers:
  - cheap models and budgets per client
  - data minimisation and the Kovela Box for privacy
  - the security design in `AI_SAFETY_RELIABILITY_GUIDE.md`

### 2.5 Gartner: hype, "agent washing" and missing risk controls

- Most agentic projects are "early-stage experiments or proofs of concept … mostly driven by hype and often misapplied".
- Only about **130 of thousands** of vendors calling themselves "agentic" offer real agentic capability.
- The costs of making agents safe can wipe out the expected return if they aren't designed in from the start.

**Kovela's answer:** use agents only where they're needed (workflows first); design safety in from day
one (it's already built for Ask Kovela); and be honest about what is automated and what isn't.

## 3. Why AI startups fail

### 3.1 The classic startup killers

These apply to every startup and are the most common:

| Killer | Share of post-mortems (CB Insights) | Kovela's defence |
|---|---|---|
| **No market need** | ~35-42% | Talk to 25+ businesses before building more; sell paid AI audits; build only what pilots pay for |
| **Ran out of cash** | ~38% (often a symptom of other problems) | Bootstrap costs (KES 6,500-20,000 a month); setup fees up front; agency revenue; startup credits |
| **Out-competed** | ~20% | One sector at a time; measured results; local depth (M-Pesa, eTIMS, DPA, Swahili) |
| **Flawed business model** | ~19% | Recurring monthly fees + setup fees; prices based on measured savings |
| **Regulatory or legal trouble** | ~18% | Data Protection Act by design; ODPC registration; respect licences (n8n, AGPL) |

### 3.2 Killers specific to AI businesses

| Killer | Evidence | Kovela's defence |
|---|---|---|
| **Thin margins from model costs** | AI-native products are projected to average **~52% gross margin** in 2026, against **75-85%** for traditional software. Inference costs about **23% of revenue**. The fastest-growing AI startups averaged only **~25%** margins. | Cheap models by default, overnight briefings, caching, budgets per client, usage passed through at cost plus a margin; Kovela's AI cost per question is a few shillings |
| **"Thin wrapper" products** | A product that is just a prompt on someone else's model gets copied, or absorbed by the model company's own features | Kovela's value is in what's around the model: data connections, the semantic layer, guards, tests, sector knowledge, the client relationship |
| **Platform dependency** | Model and channel providers change prices and rules (e.g. WhatsApp starts charging for utility messages in Kenya from October 2026) | Model router with alternatives; usage costs passed through; own the core logic |
| **Overclaiming and fraud** | **Builder.ai** (once valued around $1.5B) collapsed in 2025: reports said its "AI" was largely **about 700 human engineers**, and its 2024 sales were **overstated by about 300%** ($220M claimed against roughly $55M real) | Never overclaim. Say exactly what's automated and what a person checks. Publish real accuracy numbers. |
| **Reliability failures in production** | Drift, hallucinations, stalls, prompt injection (see the safety guide) | Tests on every change, monitoring, approvals, the incident runbook |
| **The services trap** | Custom work for each client doesn't scale; the team becomes a busy, low-margin agency | Productised AI workers, reusable components, a template library, a cap on custom work |
| **Founder focus** | Trying many sectors and products at once | Two flagships maximum on one platform; monthly milestones |

## 4. A pre-mortem for Kovela

*Imagine it's October 2027 and Kovela has failed. What most likely happened?*

This technique is the **pre-mortem** (Gary Klein, Harvard Business Review, 2007). The team imagines
the project has already failed and writes down why. Research Klein cites found that this "imagining
it already happened" raises people's ability to name the true reasons for an outcome by about **30%**.
Repeat it every quarter.

### 4.1 The main causes

| Possible cause | Early warning sign (watch monthly) | Prevention |
|---|---|---|
| We built before selling | Fewer than 5 paid audits by month 2 | Sell before building; weekly sales targets |
| Clients' data was too messy to deliver | Setups take more than 4 weeks | Data-readiness check before signing; setup fees; start from exports |
| Results weren't measured, so clients cancelled | No KES-saved figure for a client after 60 days | Agree the outcome metric at signing; monthly result report |
| An AI worker made a costly, public mistake | Approvals rubber-stamped; accuracy unmonitored | Autonomy levels; sample audits; tests; kill switch |
| Model and messaging costs ate the margin | Gross margin below 70% | Budgets, caching, cheap models, pass-through pricing |
| We became a custom-work agency | More than half of time on one-off custom work | Productised offers only; reuse rate tracked |
| A big player copied the product | Clients compare us only on price | Sector depth, local integrations, trust, relationships |
| We overclaimed | Marketing promises beyond test results | Publish real numbers; honest demos |

### 4.2 More things that could go wrong

| Possible cause | Early warning sign | Prevention |
|---|---|---|
| **One partner brought most clients, then left** | More than 40% of revenue through one partner | Three or more channels; contracts directly with the businesses |
| **The founders fell out, or one left** | Decisions stall; workloads feel unequal | A founders' agreement **now**: roles, shares that vest over 4 years with a 1-year cliff, all code and IP owned by the company, what happens if one leaves |
| **Only one person could fix things** | "Only X knows how this works" | Write everything down (as this repository does); runbooks; work in pairs |
| **Clients paid late** | Money owed for more than 45 days on average | Setup fees up front; M-Pesa standing orders; pause the service after 30 days overdue |
| **Currency squeeze** | Dollar costs above 20% of revenue | Prices in KES with a review clause; local models and hardware; cost caps |
| **Kovela's own invoices weren't on eTIMS** | A client can't deduct what it paid Kovela | Issue every Kovela invoice through eTIMS from day one (embarrassing for a reconciliation company if not) |
| **A client blamed Kovela for a tax penalty** | Accountants stop reviewing results | The accountant signs off monthly; the contract says "decision support" and caps liability; professional indemnity insurance once revenue allows |
| **A data-protection complaint or fine** | Any data incident; missing agreements | ODPC registration, data-processing agreements, keeping the minimum, a breach plan (notify the ODPC within 72 hours). Fines reach **KES 5 million or 1% of turnover** (whichever is lower). The ODPC has issued 20 penalty notices and 184 compensation orders (for example, a bank fined KES 500,000 in November 2025), and a record **KES 30 million** in compensation was awarded in 2025. |
| **A platform shut Kovela out** | Policy emails from Meta or Safaricom | WhatsApp bots only for specific business tasks (general-purpose AI bots are banned); email and SMS as backups; file uploads as a backup to every API |
| **Hacked through our own tools** | Old versions running | Nothing public-facing; patch critical holes within days; automatic dependency scanning. Real 2026 examples: n8n "Ni8mare" (10/10 severity) and Ollama "Bleeding Llama" (`AFTERCARE.md` § 2). |
| **Founders' phones or emails taken over** (phishing, SIM swap) | Odd login alerts | App-based or hardware two-step verification, never SMS; a password manager |
| **Instructions hidden in client data** ("ignore your rules…" inside a transaction description) | The AI behaves oddly on one file | The AI only suggests and plain code decides; text is treated as data; attack tests |
| **Reviewers approved everything without reading** ("automation bias") | Approval rate near 100%; review time falling | Show confidence; low-confidence items must be checked one by one; spot checks with known answers |
| **Fraudsters learned the system** | Many small differences just under a limit | Keep limits private; random checks; pattern alerts |
| **Free cloud credits ran out** | Credits ending within 3 months | Know the cost after credits before depending on them |
| **Power cuts and internet outages at the client** | Missed syncs | UPS; offline mode; catch-up sync |
| **Burnout** | Months of very long weeks | Fewer projects; hire or contract help with the first revenue |
| **A public failure on social media** | A complaint going viral | An incident and communication plan; respond fast and honestly |

### 4.3 Red-teaming the business, not just the AI

Once a quarter, one founder plays the attacker and answers these honestly:

1. "If I were Safaricom or Zoho, how would I kill Kovela in six months?"
2. "If I were a dishonest cashier, how would I hide theft from Kovela Reconcile?"
3. "If I were a hacker, what's the easiest way in?" (A founder's phone? An exposed admin page? A supplier's email?)
4. "If I were the ODPC, what would I fine Kovela for?"
5. "If our biggest client left tomorrow, what would happen?"
6. "If the AI model disappeared tomorrow, what would still work?"
7. "If a journalist wrote about Kovela, what's the worst *true* sentence they could write?"

Each answer becomes an action with an owner and a date.

## 5. What the successful ones do: researched prevention

### 5.1 What the research recommends

| Source | What successful organisations do |
|---|---|
| **RAND** (2024) | 1. Make sure the technical team understands the **purpose and business context**. 2. Choose **lasting problems** and commit to each for **at least a year**. 3. Focus on **the problem, not the technology**. 4. Invest in **infrastructure** (data management, deployment). 5. Understand **what AI can't do** before promising it. |
| **McKinsey, State of AI 2025** | Only about **6%** of companies are "high performers" (5% or more of profit from AI). They are about **three times as likely to redesign their workflows**. Senior leaders own the work, they set **clear rules for when a person must check AI output**, and they aim for growth, not just cost cutting. |
| **BCG** (2024) | The **10-20-70 rule**: 10% of the effort is algorithms, 20% technology and data, **70% people and processes**. Leaders pursue about **half as many** AI opportunities as others and go deeper. Only **26%** of companies get beyond pilots to real value. |
| **MIT NANDA** (2025) | **Buying from specialist partners** succeeded about **67%** of the time, internal builds about a third as often. Tools that **learn and fit the workflow** win. **Line managers**, not a central AI lab, should drive adoption. The best returns come from the **back office**. |
| **Gartner** (2025) | Use agents **only where the value is clear**, and design risk controls in from the start |
| **Klein** (2007) | Run a **pre-mortem** before every big commitment (§ 4) |

### 5.2 Kovela's prevention gates (every project passes all four)

| Gate | Pass only if | Stop if |
|---|---|---|
| **1. Before selling** | A named problem with a named owner at the client; its value in KES; the current time and cost measured (the baseline); a sample of real data seen | No owner, no data, or no measurable value |
| **2. Before building** | A test set built from the client's real cases; the workflow drawn **before and after** (McKinsey); a written rule for what a person must approve; a cost budget | The client won't agree to measuring or to approvals |
| **3. Before going live** | Test sets and attack tests passed; staff trained (BCG's 70%); two weeks alongside the old process (shadow mode); a way to switch back | Accuracy below the agreed target |
| **4. After 90 days** | A monthly report shows KES saved | **Kill criteria agreed at signing:** no measurable value after 90 days means change or stop |

**At company level:**
- at most two flagships at a time (BCG's focus)
- sell through partners (MIT)
- stay at least a year with each problem (RAND)
- aftercare on every system (`AFTERCARE.md`)

## 6. Techniques you may not know

| Technique | What it is | Where Kovela uses it |
|---|---|---|
| **The Mom Test** (Rob Fitzpatrick) | Ask customers about what they **did** last month, not whether they'd like your idea. Opinions mislead; past behaviour doesn't. | Every accountant and pharmacy interview |
| **Concierge MVP** | Deliver the service partly by hand first, then automate what proves valuable. **Say honestly** that a person is helping (Builder.ai didn't). | First Reconcile clients: scripts plus a person |
| **Design partners** | 3-5 early clients get a discount in exchange for feedback and a case study | Reconcile and Pharmacy Copilot pilots |
| **Kill criteria** | Decide in advance what result means "stop" | Gate 4 above |
| **Unit economics** | Cost to win a client, months to earn it back, gross margin, clients lost per month | Monthly dashboard |
| **Founders' agreement with vesting** | Shares earned over time, so a departing founder doesn't leave with half the company | Now |
| **Self-consistency (voting)** | Ask several times and take the most common answer (Wang et al., 2022). Best when the vote is on a **checkable result**, such as the number a query returns. | High-stakes Ask Kovela answers (`KOVELA_BOX.md` § 13) |
| **Chain-of-Verification** (Meta, 2023) | The model drafts, writes check questions, answers them separately, then revises. Reduces hallucination, at extra cost. | Written explanations and reports |
| **Model routing** (RouteLLM, 2024) | Easy questions go to a cheap model, hard ones to a strong one. Cut costs by over 85% on one benchmark while keeping 95% of GPT-4's quality. | When Kovela uses paid models |
| **Semantic caching** | Reuse answers to questions that mean the same thing | Ask Kovela, but the cache **must be cleared when the data refreshes**, or answers go stale |
| **Conformal prediction** | Turns model scores into confidence with a proven error rate | Deciding which Reconcile matches can be automatic |
| **Shadow mode and canary releases** | Run new versions silently next to the old one, then release to one client first | Every new model or rule |
| **Data contracts and schema tests** | Automatic checks that an incoming file still has the expected columns and totals | Every import, so format changes are caught at once |
| **Property-based testing and synthetic data** | Generate thousands of random test cases with known answers (the Hypothesis library) | The Reconcile fake-month generator |
| **Threat modelling (STRIDE)** | A checklist for finding security threats: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege | Before each new product |
| **Dependency scanning** (`pip-audit`, Dependabot) | Automatic alerts when a library has a known security hole | Weekly, on every repository |
| **OpenTelemetry GenAI conventions** | A standard way to record every model call (model, tokens, tools). Recording the actual text is opt-in, which suits privacy. | Monitoring the AI workers |
| **Formula injection protection** | Stop text that starts with `=`, `+`, `-` or `@` from running as a formula in Excel | Every export |
| **Tabletop exercises** | Rehearse an incident ("a client's data leaked: what do we do in the first hour?") | Quarterly |
| **Four-eyes principle** | The person who prepares isn't the person who approves | Approvals in every AI worker |

## 7. The short version

AI businesses mostly fail because they:
- solve the wrong problem
- lack the data
- chase technology
- can't prove value
- underestimate cost and risk
- build thin products on someone else's model

**Kovela's plan is the opposite on every point:**
- back-office problems with a value in KES
- data work first
- the simplest pattern that works
- measured results every month
- safety designed in
- the valuable part kept in Kovela's own data layer, guards, tests and sector knowledge

## Sources

- [RAND: The Root Causes of Failure for AI Projects (TechSpot)](https://www.techspot.com/community/topics/report-80-of-ai-projects-fail-doubling-regular-it-project-failure-rates.287757/) · [Asia Financial](https://asiafinancial.com/study-suggests-ways-to-overcome-high-failure-rate-in-ai-projects) · [MSOE: why AI projects fail](https://online.msoe.edu/engineering/blog/why-ai-projects-fail)
- [MIT NANDA, The GenAI Divide (Fortune)](https://fortune.com/2025/08/18/mit-report-95-percent-generative-ai-pilots-at-companies-failing-cfo/) · [Computing](https://computing.co.uk/news/2025/ai/mit-report-95pc-corporate-generative-ai-pilots-fail) · [Buy vs build (Rapid Canvas)](https://www.rapidcanvas.ai/blogs/the-gen-ai-divide-why-95-of-ai-projects-fail)
- [S&P Global: 42% abandoned most AI initiatives (WorkOS)](https://workos.com/blog/why-most-enterprise-ai-projects-fail-patterns-that-work) · [This Week Health](https://thisweekhealth.com/news/ai-project-failures-surge-to-42-as-companies-struggle-to-scale/)
- [Gartner: 40% of agentic AI projects cancelled by 2027 (Outlook Business)](https://www.outlookbusiness.com/artificial-intelligence/over-40-of-agentic-ai-projects-will-be-scrapped-by-2027-says-gartner)
- [CB Insights: top reasons startups fail (Startup News)](https://startupnews.com.au/news/top-20-reasons-startups-fail-cb-insights/) · [LaunchRock](https://www.launchrock.com/library/expert-advice/why-startups-fail)
- [AI gross margins (SaaStr)](https://www.saastr.com/have-ai-gross-margins-really-turned-the-corner/) · [Economics of AI-first SaaS 2026 (Monetizely)](https://getmonetizely.com/blogs/the-economics-of-ai-first-b2b-saas-in-2026)
- [Builder.ai collapse (TechSpot)](https://www.techspot.com/news/108173-builderai-collapses-after-revelation-ai-since-2017-really-hundreds-engineers.html) · [Silicon UK](https://www.silicon.co.uk/cloud/ai/builder-ai-sales-collapse-615436) · [Mobile World Live](https://www.mobileworldlive.com/ai-cloud/builder-ai-files-for-bankruptcy-following-sales-scandal)
- [WhatsApp charges in Kenya (Business Daily)](https://www.businessdailyafrica.com/bd/markets/market-news/meta-sets-whatsapp-messaging-charges-5573670) · [WhatsApp general-purpose AI chatbot ban (respond.io)](https://respond.io/blog/whatsapp-general-purpose-chatbots-ban)

**Prevention (§ 5)**
- [RAND, "The Root Causes of Failure for Artificial Intelligence Projects and How They Can Succeed" (2024)](https://www.rand.org/pubs/research_reports/RRA2680-1.html)
- [McKinsey, The State of AI (2025)](https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai)
- [BCG: 74% of companies struggle to achieve and scale AI value; the 10-20-70 rule (2024)](https://www.bcg.com/press/24october2024-ai-adoption-in-2024-74-of-companies-struggle-to-achieve-and-scale-value)
- [Gary Klein, "Performing a Project Premortem" (Harvard Business Review, 2007)](https://hbr.org/2007/09/performing-a-project-premortem)

**Pre-mortem risks (§ 4.2)**
- [ODPC compensation orders and enforcement figures (Capital FM)](https://www.capitalfm.co.ke/business/2026/01/odpc-issues-184-compensation-orders-to-data-protection-complainants) · [Diamond Trust Bank penalty (Digital Policy Alert)](https://digitalpolicyalert.org/change/17539-office-of-the-data-protection-commissioner-investigation-into-diamond-trust-bank-kenya-and-uganda-for-alleged-breaches-of-data-protection-regulations) · [Fine limits under the Data Protection Act (HelloDuty)](https://helloduty.com/blogs/data-protection-act-kenya-all-you-need-to-know)
- [n8n Ni8mare, CVE-2026-21858 (Australian Cyber Security Centre)](https://www.cyber.gov.au/about-us/view-all-content/alerts-and-advisories/critical-unauthenticated-remote-code-execution-vulnerability-in-n8n-workflow-automation-platform) · [Ollama Bleeding Llama, CVE-2026-7482 (Cloud Security Alliance)](https://labs.cloudsecurityalliance.org/research/csa-research-note-ollama-bleeding-llama-cve-2026-7482-ai-inf)

**Techniques (§ 6)**
- [Self-consistency, Wang et al. 2022 (arXiv 2203.11171)](https://arxiv.org/abs/2203.11171)
- [Chain-of-Verification, Dhuliawala et al. 2023 (arXiv 2309.11495)](https://arxiv.org/abs/2309.11495)
- [RouteLLM (LMSYS)](https://lmsys.org/blog/2024-07-01-routellm/)
- [Semantic caching for LLM serving (arXiv 2508.07675)](https://arxiv.org/abs/2508.07675)
- [Conformal prediction, a gentle introduction (arXiv 2107.07511)](https://arxiv.org/abs/2107.07511)
- [OpenTelemetry GenAI observability](https://opentelemetry.io/blog/2026/genai-observability/)
