# Kovela Data & ML Services

*A data-science and machine-learning service line alongside the AI-automation business: what to offer,
to whom in Kenya, at what price, and how it feeds the rest of Kovela. Written October 2026;
researched, with sources at the end. Prices are **hypotheses** to test. KES 130 ≈ US$1.*

---

## 1. Why offer data services

- **Data is the first reason AI projects fail.** RAND lists "lack of necessary data" among its five
  root causes. Every AI client needs data work first, and Kovela can be paid for it.
- **Kenyan demand is real and under-served:**
  - Half of Kenyan lenders haven't adopted AI yet.
  - Those that have use it most for **credit risk (65%)**, cybersecurity (54%), customer service (43%),
    e-KYC (41%) and **fraud (40%)**.
  - Their stated gaps are **data quality, governance and skilled people**.
- **It plays to the founders' strengths:** a data scientist and an ML engineer.
- **It's high-margin expertise work** with no model costs, and it builds the case studies that sell the AI workers later.

## 2. Who buys, in Kenya

| Segment | Size and evidence | What they need |
|---|---|---|
| **Digital credit providers** | **281** licensed by the Central Bank of Kenya by 2026 (over 800 applications since 2022). 80% of those using AI apply it to credit scoring. Licensing was driven by concerns over data misuse and unethical debt collection. | Credit scoring, fraud detection, collections analytics, **responsible and explainable models**, data-protection compliance |
| **Microfinance banks and commercial banks** | AI for credit scoring: microfinance banks 75%, commercial banks 45% | Model validation, monitoring, fraud, customer analytics |
| **SACCOs** | **178** deposit-taking SACCOs licensed (2025); assets **KES 1.21 trillion**; **7.36 million** members | Member analytics, loan default prediction, dashboards, data cleaning |
| **Insurers** | Fraudulent claims are up to **10-15%** of claims costs in some segments | Claims fraud detection, claims triage, pricing analytics |
| **NGOs and development organisations** (Nairobi hub: UN agencies, IRC, IOM and others recruit for M&E and data roles) | Studies of Nairobi NGOs find monitoring and evaluation capacity uneven | M&E dashboards, data-quality systems, impact evaluation analytics |
| **Retail, pharmacy and distribution chains** | Kovela's demo is exactly this | Dashboards, demand forecasting, stock optimisation |
| **Companies building their own LLM apps** (banks, telcos, startups) | Gartner and MIT failure rates; OWASP risks | **LLM evaluation and red-teaming as a service**: Kovela's test-set and attack-test discipline |

## 3. The service catalogue

| # | Service | What the client gets | Typical length | Price (hypothesis) |
|---|---|---|---|---|
| 1 | **Data audit and strategy** | Map of data sources, quality scores, quick wins valued in KES, a roadmap | 2-3 weeks | KES 75,000-250,000 |
| 2 | **Data engineering** | Pipelines from their systems into a clean warehouse (PostgreSQL / BigQuery + dbt), data-quality tests, documentation | 4-10 weeks | KES 300,000-1,500,000 + support KES 30,000-100,000 a month |
| 3 | **Dashboards with analyst summaries** | Decision dashboards like Kovela's 8 pages: findings first, light/dark, phone-ready | 2-6 weeks | KES 150,000-600,000 + KES 20,000-60,000 a month |
| 4 | **Predictive models** | Demand forecasting, churn, credit scoring, fraud and anomaly detection, with validation reports | 4-12 weeks | KES 400,000-2,000,000 + monitoring KES 40,000-150,000 a month |
| 5 | **MLOps and model monitoring** | Deployment, drift monitoring, retraining routines, model documentation | 3-8 weeks | KES 200,000-800,000 + monthly |
| 6 | **Responsible AI and data-protection analytics** | Fairness and explainability tests (e.g. SHAP), data-minimisation design, support for data protection impact assessments (with the client's lawyer) | 2-6 weeks | KES 150,000-500,000 |
| 7 | **LLM evaluation and red-teaming** | Golden, secret and attack test sets for their AI app; an automated test suite (PyRIT/promptfoo-style); a risk report mapped to OWASP and NIST; regression tests for their pipeline | 3-6 weeks | KES 250,000-1,000,000; retainer for continuous testing |
| 8 | **Fine-tuning and model optimisation** | QLoRA fine-tunes, distillation, quantisation, benchmarked on their own tasks | 4-10 weeks | KES 400,000-1,500,000 (+ GPU costs) |
| 9 | **Monitoring and evaluation analytics (NGOs)** | Indicator dashboards, data-quality checks, evaluation analysis and reports | 3-8 weeks | KES 150,000-800,000 per project |
| 10 | **Training and workshops** | "Data and AI for managers", "Build safe AI apps", hands-on for analysts | 1-5 days | KES 50,000-200,000 per day |

**Rate benchmarks behind these prices:**
- Kenya's average freelance rate is about **$27 an hour**.
- Mid-level data analysts in Africa charge **$37-58 an hour**.
- Global freelance data scientists charge about **$50-150 an hour** (senior niche experts more).
- ML engineers in Kenya earn about **KES 216,000 a month** on average.

**A senior day-rate hypothesis for Kovela: KES 25,000-60,000 (~$190-460).** Fixed-price packages are
better than day rates: clients like knowing the cost, and Kovela benefits from reusable components.

## 4. Do it responsibly (it's also the selling point)

- **Automated decisions:** Data Protection Act **section 35** gives people the right not to be subject
  to decisions based *solely* on automated processing that significantly affect them. Exceptions are
  contract necessity, authorisation by law, or consent. When a decision is fully automated, the person
  must be told in writing and can ask for reconsideration or a decision by a person. **Credit scoring
  and collections models are designed with a human review route from the start.**
- **Fairness and explainability:** test models for unfair differences between groups, and explain
  individual decisions.
- **Sensitive data:** health and financial data are minimised, pseudonymised and kept in Kenya where
  required (sections 41, 46, 49); ODPC registration for Kovela as a data processor.
- **Data labelling, carefully:** Kenya's big annotation industry depends heavily on a few foreign
  clients. When one ended a contract, **Sama laid off 1,108 Nairobi workers** in 2026, and the industry
  has faced criticism over pay and conditions. Kovela does only **high-skill annotation inside its own
  evaluation projects** (e.g. Swahili test sets), not low-wage bulk labelling.

## 5. How it fits the whole of Kovela

```
 Data audit ──▶ Data engineering ──▶ Dashboards ──▶ Predictive models ──▶ AI workers (agents)
     │                │                    │                 │                     │
     └──── the same client, deeper each step; each step pays for itself ──────────┘
 Shared assets: semantic layer · connectors · test sets · guards · monitoring (one platform)
```

- **Entry point:** the data audit is the cheapest way in. It also qualifies whether the client is ready for AI.
- **Upsell path:** data → dashboards → predictions → AI workers. Each step is paid and gives the next one clean data.
- **Credibility:** published accuracy numbers, red-team results and case studies make every service easier to sell.
- **Product feed:** patterns repeated across clients become products (Kovela Reconcile, Pharmacy Copilot).

## 6. Going to market

1. **Portfolio first:** the Kovela dashboard demo, Ask Kovela's test results, a short write-up of the
   security design, and one forecasting notebook on demo data.
2. **Targets:**
   - digital credit providers and microfinance banks (responsible credit scoring, fraud)
   - SACCOs (default prediction, dashboards)
   - insurers (claims fraud)
   - NGOs (M&E dashboards)
   - companies building LLM apps (evaluation and red-teaming)
3. **Channels:**
   - LinkedIn content with real numbers
   - talks at Nairobi tech and data meetups
   - partnerships with audit, accounting and law firms (data protection work), and with cloud partners
   - selected global freelance work for cash flow while local relationships grow
4. **Proof:** fixed-price pilot projects with a clear before-and-after metric.

## 7. Risks

| Risk | Mitigation |
|---|---|
| Long sales cycles at banks | Start with digital lenders, SACCOs and NGOs; small paid audits first |
| Clients' data is poor | That *is* the first paid service (audit + engineering) |
| Custom work doesn't scale | Templates: standard data models for lenders, SACCOs and retail; reusable pipelines and dashboards |
| Regulatory exposure in credit scoring | Section 35 design, fairness tests, documentation, the client's legal review |
| Price pressure from freelancers | Sell outcomes and trust (tests, security, sector templates), not hours |

## Sources

- [Credit risk tops AI use by Kenyan lenders (Business Daily)](https://www.businessdailyafrica.com/bd/corporate/technology/credit-risk-assessment-tops-ai-use-by-kenyan-lenders-5107350) · [How Kenyan banks use AI for loans (Kenya Times)](https://thekenyatimes.com/technology-business/how-kenyan-banks-are-using-ai-to-decide-who-gets-loans/) · [AI in Kenyan financial services (The Standard)](https://www.standardmedia.co.ke/business/enterprise/article/2001547642/how-ai-is-transforming-financial-services-and-business-in-kenya)
- [CBK licenses more digital lenders (Dawan Africa)](https://www.dawan.africa/news/cbk-licenses-25-more-digital-lenders-bringing-total-to-252) · [CBK press release: 29 additional DCPs](https://www.centralbank.go.ke/uploads/press_releases/366319113_Press%20Release%20-%20Licensing%20of%2029%20Additional%20Digital%20Credit%20Providers.pdf) · [HapaKenya: list of licensed digital lenders](https://hapakenya.com/2026/04/16/list-of-cbk-licensed-digital-loan-companies-in-kenya-april-2026/)
- [SACCO deposits and assets (Capital FM)](https://capitalfm.africa/saccos-deposits-rise-11-12pc-to-sh832-74bn-as-assets-hit-sh1-21tn/) · [Licensed SACCOs list (Eastleigh Voice)](https://eastleighvoice.co.ke/non-deposit-taking%20saccos/109376/saccos-regulatory-agency-releases-list-of-institutions-licensed-to-operate-in-kenya)
- [Insurers urged to adopt AI against fraud (Capital FM)](https://capitalfm.africa/insurers-urged-to-adopt-ai-to-speed-claims-curb-fraud/)
- [M&E capacity in Nairobi NGOs (Daystar University)](https://repository.daystar.ac.ke/handle/123456789/3674)
- [Global contractor rates 2025 (RemotePass)](https://www.remotepass.com/blog/global-contractor-rates-2025) · [Freelance data scientist rates (Second Talent)](https://www.secondtalent.com/cost-to-hire/data-scientist/) · [Freelance hourly rate index 2026 (Jobbers)](https://www.jobbers.io/the-global-freelance-hourly-rate-index-2026-real-rates-by-skill-country-and-experience-level/)
- [AI and software salaries in Kenya (McTaba)](https://mctaba.com/learn/software-ai-engineering/salaries-kenya) · [ML engineer salary Kenya (PayScale)](https://www.payscale.com/research/KE/Job=Machine_Learning_Engineer/Salary/a9cd8536/Early-Career)
- [Sama layoffs after Meta contract ends (TechCabal)](https://techcabal.com/2026/04/16/sama-lay-off-kenyan-workers-meta/) · [Sama hiring plans (HapaKenya)](https://hapakenya.com/2023/09/07/sama-in-plans-to-hire-2000-women-and-youth-to-work-on-computer-visioning-projects)
- [Kenya Data Protection Act 2019, sections 35, 41, 46, 49 (ODPC)](https://www.odpc.go.ke/wp-content/uploads/2024/02/TheDataProtectionAct__No24of2019.pdf)
- [RAND: root causes of AI project failure (TechSpot)](https://www.techspot.com/community/topics/report-80-of-ai-projects-fail-doubling-regular-it-project-failure-rates.287757/)
