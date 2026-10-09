# Kovela Reconcile: the project to build next

*The best project for Kovela to build given Kenyan demand, described in enough detail to judge
whether the two founders can build it. Written October 2026; researched, with sources at the end.
Prices and targets are **hypotheses** to test. KES 130 ≈ US$1.*

---

## 1. In one paragraph

Kovela Reconcile matches every shilling a small business receives and spends across **M-Pesa, bank
accounts, sales records and supplier invoices**, and checks that **every expense has a valid eTIMS
invoice**. It's sold to **accounting firms**, who use it for all their business clients. The
accountant uploads the month's statements. Kovela matches everything it's sure of, shows the rest as
a short list of exceptions with reasons, and produces the month-end pack plus a report: **"KES X of
expenses are at risk with KRA."**

## 2. Why this project, and why now

| Reason | Evidence |
|---|---|
| **A legal deadline makes it urgent** | Since the Finance Act 2023, expenses that aren't backed by an eTIMS invoice can't be deducted (apart from listed exemptions). **From 1 January 2026, KRA checks the income and expenses in every return against eTIMS**, withholding-tax certificates and customs records. 2026 is the first fully checked year; for most businesses, its returns are due by **30 June 2027**. |
| **The pain is daily** | Till money usually reaches the bank later, as one deposit with fees taken off, so statements rarely match the day's sales. One vendor estimates manual reconciliation at 2-3 hours a day for a small business. |
| **Fraud adds urgency** | Fake M-Pesa confirmation messages are a known trick on shops. Kenyans lost an estimated **KES 29.9 billion** to cybercrime in three months (July-September 2025). Reconciliation catches a "payment" that never actually arrived. |
| **The channel multiplies** | ICPAK has **35,000-40,000+** members, and one accounting firm serves dozens of businesses. Kenya has about **7.4 million** small and medium businesses (KNBS). |
| **It's back office** | The best AI returns are in back-office automation (MIT; see `WHY_AI_BUSINESSES_FAIL.md` § 2.3) |
| **Low AI risk** | Matching is mostly plain rules and statistics. AI only reads messy text and writes explanations. **Amounts never come from a model.** |
| **It fits the founders** | Record matching, anomaly detection and measuring accuracy are core data-science skills |
| **It scored highest** | 26 out of 30 in `AI_BUSINESS_BLUEPRINT.md` § 12 |

**Why not the others first:**
- **Pharmacy Copilot** (24/30): one sector, and each chain needs its own till connector. It's the backup choice (section 17).
- **"Ask your data" for corporates** (23/30): long sales cycles. Keep it as the premium path.

## 3. Who uses it

| Person | What they want | What they see |
|---|---|---|
| **Accounting firm partner** (the buyer) | More clients per staff member, fewer errors, and a new eTIMS review service to sell | A firm dashboard: every client, their status, exceptions, hours saved |
| **Accounts clerk at the firm** (the daily user) | To finish each client's month fast | Upload, work through the exceptions list, approve, export |
| **Business owner** (gets the results) | "Is all my money accounted for? Am I safe with KRA?" | A short monthly summary by email or WhatsApp, with KES at risk |

## 4. What the first sellable version does (the MVP)

1. **Reads statements:** M-Pesa (CSV, Excel or PDF), bank statements (the two or three most common
   banks first), a sales list, an expenses list, and the eTIMS invoices the business received.
2. **Cleans everything** into one standard table of transactions.
3. **Matches money in:** M-Pesa receipts to sales, and M-Pesa settlements to bank deposits (many
   receipts become one deposit, minus fees).
4. **Matches money out:** bank and M-Pesa payments to supplier invoices and to eTIMS invoices.
5. **Lists exceptions**, each with a reason: unmatched, partly matched, duplicates, "recorded as
   paid but never arrived", unusual patterns.
6. **Checks eTIMS** for every expense: supported, amount differs, missing, or exempt. It totals the
   **KES at risk** and lists which suppliers to chase.
7. **The accountant decides** on every exception (approve, reject, split, note). Every decision is logged.
8. **Exports the month-end pack:** an Excel workbook (reconciliation, exceptions with decisions, the
   eTIMS report) and CSV files to import into Zoho Books or QuickBooks.

**Not in the first version:**
- live connections (Safaricom, banks, KRA) and KRA integrator certification
- a mobile app
- payroll
- a full accounting ledger
- foreign currencies

## 5. Where the data comes from

| Source | First version | Later |
|---|---|---|
| **M-Pesa** | Statement exports from the M-PESA for Business portal or app (CSV/Excel); PDF statements read with a PDF parser | Safaricom's Daraja API (Pull Transactions, Transaction Status); needs the business's own till or paybill and Safaricom's approval. Kopo Kopo and Pesapal payment alerts. |
| **Banks** | CSV, Excel or PDF statements, with one reader per bank format | Bank APIs where they exist |
| **Sales** | Till or invoice exports (CSV) | Connectors, as for the Kovela dashboard |
| **Expenses** | Purchase lists and supplier invoices (CSV/Excel) | Connect to Zoho Books or QuickBooks |
| **eTIMS** | Invoices received, downloaded from the KRA portal by the accountant (**confirm the export format in week 1**) | The eTIMS OSCU/VSCU API. This needs KRA certification: build and test in KRA's sandbox, then apply with a bio-data form, business documents, a tax compliance certificate and proof of three qualified technical staff. |

## 6. How it fits together

```
 Accountant uploads files (later: email-in, WhatsApp, live APIs)
        │
 [1] Read ─────────  one reader per format: M-Pesa, each bank, sales, expenses, eTIMS
        │
 [2] Clean ────────  one standard table: date · amount · in/out · reference · counterparty · text · source
        │            data checks: totals match the statement, no lost rows, dates in range
 [3] Match ────────  exact codes → rules → settlements and fees → scored fuzzy matches
        │
 [4] Read the text ─  small local AI model: messy descriptions → suggested supplier and category
        │             (a suggestion only; never decides a match or an amount)
 [5] Exceptions ───  a queue with reasons → the accountant decides (human in the loop)
        │
 [6] eTIMS check ──  each expense ↔ eTIMS invoice (supplier PIN, buyer PIN, amount, date)
        │
 [7] Outputs ──────  dashboard · Excel pack · CSV for Zoho/QuickBooks · owner summary · audit log

 PostgreSQL (each firm's data walled off) · nightly encrypted backups · logs and monitoring
```

**Why no agents in the first version:** the job is a fixed pipeline, and the rule is the simplest
pattern that works (`AI_BUSINESS_BLUEPRINT.md`). An agent comes later for one job: **chasing
suppliers for missing eTIMS invoices**. It drafts the message, a person approves it, and it sends,
waits and checks again (LangGraph with an approval step).

## 7. The matching engine (the heart of the product)

| Step | What happens | Technique |
|---|---|---|
| **1. Normalise** | Amounts become whole cents (no rounding errors). Dates are put in Nairobi time. M-Pesa receipt codes (10 letters and digits) are pulled out of the text. Names are cleaned. Phone numbers are masked. | Plain Python and pandas |
| **2. Exact codes** | The same M-Pesa receipt code on both sides is a certain match | A join |
| **3. Rules** | Same amount within a date window. **Settlements:** the day's receipts minus fees equal one bank deposit (many to one). | Rules; grouping by day and till; a learned fee table per account |
| **4. Scored fuzzy matches** | For what's left: build candidate pairs (amount and date close), measure how alike they are (amount difference, days apart, name similarity, shared reference, how often this pair matched before), score each pair, then choose the best one-to-one set | `rapidfuzz` for names; logistic regression at first, LightGBM once there are a few thousand accountant decisions to learn from; the Hungarian algorithm (`scipy.optimize.linear_sum_assignment`) to pick the best set |
| **5. Confidence** | Turn scores into honest probabilities, then sort into **automatic**, **suggested** (one click) and **exception** | Calibration (isotonic regression) or conformal prediction. **At first, only exact-code matches are automatic.** Others become automatic only after they've proven themselves on that client's data. |
| **6. Anomalies** | Duplicates; sales marked "M-Pesa" with no receipt (possible fake message); missing settlements; round-number cash-outs; payments at odd hours; many amounts just under a limit | Rules first; an Isolation Forest per client later |
| **7. Words** | Messy descriptions become supplier and category suggestions. Each exception is explained in plain English (or Swahili). Draft reminders to suppliers. | The small local model Kovela already runs (`qwen3:4b-instruct` via Ollama). It must choose from the known supplier list, and the descriptions are treated as untrusted text. |

**The key rule:** a wrong automatic match is far worse than no match. **Measure precision (how
often the automatic matches are right) before anything else.**

## 8. The eTIMS check

- For each expense, look for an eTIMS invoice where:
  - the **supplier's PIN** matches
  - the **buyer's PIN** is the client's
  - the **amount** is equal (within a tiny rounding tolerance)
  - the **date** is close
- **Statuses:** ✅ supported · ⚠️ amount differs · ❌ missing · ➖ exempt.
- **Exempt categories** (confirm the current list with the accountant): employee pay, imports,
  interest, investment allowances, airline tickets, payments under final withholding tax, internal
  accounting adjustments, and fees charged by financial institutions.
- **Outputs:**
  - **KES at risk** this month and this year
  - a list per supplier
  - draft reminder messages
- **The wording is always "decision support for the accountant", never tax advice.**

## 9. Data protection and security

- **Roles:** the business is the data controller, the accounting firm processes data for it, and
  Kovela is a sub-processor. Signed data-processing agreements at each step; Kovela registered with the ODPC.
- **Keep the minimum:** mask phone numbers, keep only what matching needs, and no ID numbers.
- **Each firm walled off:** PostgreSQL row-level security, so a login sees only its own firm's clients.
- **Logins:** Streamlit's built-in login (OpenID Connect), with two-step verification through the login provider.
- **Encryption:** encrypted disk, HTTPS, encrypted backups.
- **Retention:** tax law requires records to be kept for five years, so the firm keeps its exports.
  Kovela deletes uploaded files after an agreed period.
- **AI stays local:** no statement is sent to an outside AI service.
- **Safe exports:** block "formula injection". A description starting with `=` could run as a formula when opened in Excel.
- **Hosting:** a server in Kenya, or abroad only with the safeguards the law requires (`KOVELA_BOX.md` § 2).
- **Breach plan:** tell the ODPC within 72 hours (Data Protection Act, section 43).

## 10. The tools

| Part | Tool | Already used in Kovela? |
|---|---|---|
| Reading files | Python, pandas, `pdfplumber` (PDF tables), `openpyxl` | pandas: yes |
| Matching | `rapidfuzz`, scikit-learn, LightGBM, SciPy | New libraries; familiar skills |
| Database | PostgreSQL with row-level security | Yes (row-level security is new) |
| Screens | Streamlit, with the Kovela design system | Yes |
| Local AI | Ollama + `qwen3:4b-instruct` | Yes |
| Schedules, email-in | n8n (optional), kept patched and never public | Planned |
| Tests | pytest + Hypothesis (generates test cases automatically) | Similar test scripts: yes |
| Hosting | One small server to start | New |

Streamlit is fine for a tool used by tens of accountants (`ARCHITECTURE.md` § 7). If it grows,
move the screens to a web app on an API.

## 11. Testing: how we know it works

The same discipline as Ask Kovela:

- **A fake-month generator:** it creates a made-up business month (sales, M-Pesa receipts, fees,
  next-day settlements, bank charges, supplier payments, eTIMS invoices). Then it adds realistic
  mess: typos, split payments, missing items, duplicates and fake payments. Because the right
  answers are known, precision and recall are calculated automatically.
- **A real secret set:** two or three months from pilot clients, used with consent and anonymised,
  labelled by the accountant. Never used for tuning.
- **Targets:**
  - automatic matches **≥ 99.5% right**
  - **≥ 80%** of transactions matched (automatic plus accepted suggestions) by month 3
  - **every** planted fake payment caught
- **Attack tests:**
  - instructions hidden in descriptions
  - broken or huge files
  - formula injection
  - one firm trying to see another firm's data
- **Run before every release** (`AFTERCARE.md` § 4).

## 12. Build plan: 12 weeks for two people

| Week | Build | Done when |
|---|---|---|
| **0-1** | **No code yet.** Interview 10 accountants. Collect 3-5 anonymised statement sets, with consent. Time their current process (the baseline). | **Go** if at least 3 firms say they'd pay and share data. Otherwise switch to Pharmacy Copilot. |
| **1-2** | Readers for M-Pesa (Excel/CSV, PDF) and two banks; the standard table; data checks; fake-month generator, first version | Real files load with no lost rows |
| **3-4** | Matching steps 1-3 (exact codes, rules, settlements and fees); the scoring script | ≥ 99.5% precision on fake months |
| **5** | Exceptions screen: approve, reject, split, note; audit log; Excel export | An accountant finishes a whole month in it |
| **6** | Scored fuzzy matching, best-set assignment, confidence bands | More matches, precision held |
| **7** | eTIMS check, exempt list, "KES at risk" report | Agrees with the accountant's own check on a pilot month |
| **8** | Local AI for descriptions and explanations; attack tests | All tests pass |
| **9** | Security: logins, row-level security, encryption, backups; data-processing agreements; ODPC registration | Attack tests pass |
| **10-12** | Pilot alongside 2-3 firms' normal work (shadow mode); measure; fix; send the first invoice | **≥ 50%** time saved against the baseline; first paying firm |

## 13. Pricing (hypotheses to test)

| What | Price |
|---|---|
| Per business, per month (billed to the firm) | KES 1,500-4,000, by number of transactions |
| Minimum per firm | KES 10,000 a month |
| Setting up a firm (including new bank formats) | KES 20,000-50,000 |
| Year-end eTIMS review per business (one-off) | KES 5,000-15,000 |

**Illustration:**
- A firm with 40 business clients at KES 2,000 each pays KES 80,000 a month.
- **Five such firms make about KES 400,000 a month**, around the blueprint's break-even (about KES 360,000).
- The firm adds the cost to its own fees, so each client earns the accountant more.

## 14. Getting customers

1. **A free "eTIMS check":** upload one month of expenses and see the KES at risk. The data is
   deleted afterwards. This brings in leads.
2. **Accountants directly:** small Nairobi practices first, through ICPAK seminars and training
   events, accountants' WhatsApp groups, and LinkedIn posts with real (anonymised) numbers.
3. **Partners:** Zoho and QuickBooks resellers, eTIMS integrators, Kopo Kopo and Pesapal.
4. **Timing:** sell hardest from **January to June 2027**, the filing season for the first fully checked year.
5. **Proof:** the first three firms are "design partners". They get a discount in exchange for
   feedback and a case study.

## 15. Risks

| Risk | Prevention |
|---|---|
| Accountants are slow to change | The free eTIMS check; shadow mode; time saved shown in hours and KES |
| Bank and M-Pesa statement formats change | A reader test for every format; alerts when a file doesn't fit; templates for each bank |
| Zoho, Sage or Safaricom add the same feature | Work with every set of books; partner; move fast in the niche (`COMPETITORS.md`) |
| A client blames Kovela for a tax penalty | The accountant signs off every month; the contract says "decision support" and caps liability; professional indemnity insurance once revenue allows |
| Getting client data and consent | Data-processing agreements; consent built into onboarding; masking |
| Dishonest staff learn the limits and steal just under them | Keep limits private; random spot checks; alerts for many small differences |
| Too much custom work per firm | Standard readers and reports; custom work charged as setup |

## 16. Can you build it? An honest checklist

| Part | Skill needed | Do you have it? | Difficulty |
|---|---|---|---|
| Reading messy files | Python, pandas, PDF tables | Yes | Medium: PDFs are fiddly |
| Matching engine | Record matching, algorithms | Yes (data science) | Medium |
| Scoring model and confidence | Machine learning, calibration | Yes (ML engineering) | Easy to medium |
| Fake data and measuring accuracy | Data science, testing | Yes: done already for Ask Kovela | Easy |
| Database design and walling off firms | PostgreSQL | Learned while building Kovela | Medium |
| Screens | Streamlit | Yes: Kovela's 9 pages | Easy |
| Local AI for text | Ollama, prompts, guards | Yes: Ask Kovela | Easy |
| Security and data protection | Practices plus a lawyer for contracts | Partly | Medium |
| **Accounting knowledge** (reconciliation, journals, VAT, eTIMS rules) | Domain expertise | **Gap** | **Critical** |
| **Selling to accountants** | Sales | **Gap** | **The hardest part** |

**Verdict:** technically, **yes**. It's easier than Ask Kovela, because most of it is plain rules
and statistics. The real gaps are **accounting knowledge** and **selling**. Close both on day one:
bring in an **accountant as an adviser or design partner** (paid, or with a small share), and spend
weeks 0-1 talking to accountants, not coding.

## 17. Decisions before week 1

1. **Which two banks first.** Ask the accountants which statements they handle most.
2. **Hosting:** a server in Kenya, or abroad with legal safeguards.
3. **Who the accountant adviser is.**
4. **The backup plan:** if fewer than three firms commit in weeks 0-1, build **Pharmacy Copilot**
   instead. Its base already exists in this repository.

## Sources

- [KRA validation of returns against eTIMS from 1 January 2026 (BDO)](https://www.bdo-ea.com/en-gb/insights/kra-to-validate-income-and-expenses-declared-in-tax-returns-effective-1-january-2026) · [EY tax alert](https://taxnews.ey.com/news/2025-2471) · [KPMG eTIMS note 2026](https://assets.kpmg.com/content/dam/kpmgsites/ke/pdf/thought_leaderships/tax/2026/eTIMS.pdf.coredownload.inline.pdf) · [eTIMS and 2025 returns (Khusoko)](https://khusoko.com/2026/06/08/kra-etims-expenses-2025-income-tax-returns-deadline/)
- [KRA eTIMS system-to-system integration and certification](https://www.kra.go.ke/business/etims-electronic-tax-invoice-management-system/learn-about-etims/etims-system-to-system-integration) · [eTIMS bio-data form for OSCU/VSCU](https://www.kra.go.ke/images/publications/eTIMS-Bio-Data-Form-for-OSCU-and-VSCU.pdf)
- [Daraja Pull Transaction API](https://glama.ai/mcp/servers/@JacksCodeVault/mpesa-daraja-mcp/blob/e875f3b350a0119c928c623c4e0cdd8999a5d329/daraja_docs_v3/docs/PullTransaction.md) · [Going live with Daraja](https://dev.to/msnmongare/how-to-go-live-with-m-pesa-daraja-api-production-environment-4h96) · [M-PESA for Business channels (Safaricom)](https://safaricom.co.ke/main-mpesa/for-your-business/business-channels)
- [M-Pesa till reconciliation and settlement timing (Kolonell, a vendor)](https://kolonell.com/en/blog/daily-mpesa-till-reconciliation-quickbooks-kenya-2026)
- [Kenyans lost KES 30 billion to cybercrime in three months (The Star)](https://www.the-star.co.ke/news/2026-04-29-kenyans-lost-sh30bn-to-cybercrime-in-three-months-shows-report) · [Forged M-Pesa message case (Kenya Times)](https://thekenyatimes.com/latest-kenya-times-news/passenger-caught-red-handed-forging-m-pesa-message/)
- [ICPAK membership](https://www.icpak.com/icpak-annual-seminar/) · [ICPAK on fake accountants (Capital FM)](https://capitalfm.africa/icpak-urges-crackdown-as-fake-accountants-infiltrate/)
- [ODPC penalties and compensation orders (Capital FM)](https://www.capitalfm.co.ke/business/2026/01/odpc-issues-184-compensation-orders-to-data-protection-complainants) · [Kenya Data Protection Act 2019 (ODPC)](https://www.odpc.go.ke/wp-content/uploads/2024/02/TheDataProtectionAct__No24of2019.pdf)
- [Conformal prediction, a gentle introduction (Angelopoulos & Bates, arXiv 2107.07511)](https://arxiv.org/abs/2107.07511)
- Market size, MIT back-office finding and flagship scores: see `AI_BUSINESS_BLUEPRINT.md` and `WHY_AI_BUSINESSES_FAIL.md`
