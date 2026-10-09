# Build log

Everything done on Kovela Analytics so far: what we started from, what we decided and why, what the
data showed, what broke and how it was fixed, and how it was tested. All of this happened on
**8 October 2026**. For *how* to rebuild it, see [BUILD_GUIDE.md](BUILD_GUIDE.md).

---

## 1. Starting point

A co-founder sent `kovela_analytics_demo.dump` and asked for a dashboard.

**What the file is.** It's a PostgreSQL backup in PostgreSQL's own compressed format, not something
you can double-click. Its header shows it was made with `pg_dump` from **PostgreSQL 17.10 on Debian
Linux** on **7 Aug 2026 at 12:36**, from a database called `kovela_analytics`. A backup like this
can only be loaded by PostgreSQL 17 or newer (older versions report "unsupported version (1.16)").

**What's inside.** There are 18 tables in a schema called `raw` (a "raw layer": every row has
`source_system = 'demo'` and an `ingested_at` time). The data is a made-up pharmacy chain:

| Area | Tables (rows) |
|---|---|
| Sales | sales (21,987), sale_items (66,024), customers (400) |
| Catalogue | products (100), product_categories (10), suppliers (12), branches (5) |
| Stock | inventory_balances (591), inventory_movements (70,316), batches (565), stock_adjustments (3,675), stock_counts (35), stock_count_items (3,675) |
| Purchasing and transfers | purchases (65), purchase_items (565), supplier_deliveries (65), transfers (26), transfer_items (26) |

Branches: Central Pharmacy CBD, Westlands, Kisumu, Mombasa and Nakuru. Sales run from
1 Feb to 1 Aug 2026 (KES 65.0M in total).

## 2. Setting up

1. Installed **PostgreSQL 18.6** on Windows (the installer also opened "Stack Builder", an optional
   add-on tool, which we closed).
2. Created the database and loaded the backup with `createdb` and `pg_restore --no-owner --no-acl`
   (commands in the [README](../README.md)). The restored database takes about 47 MB.
3. Python 3.11.9 was already installed, with the packages we needed (exact versions in
   [requirements.txt](../requirements.txt)).
4. Saved the database login in `.streamlit/secrets.toml`, so the password is never in the code.

## 3. Decisions, and why

| Decision | Why |
|---|---|
| **Streamlit** (Python) for the dashboard | Python only; no HTML or JavaScript to write. It turns a Python file into a web page. |
| **PostgreSQL installed directly, no Docker** | Docker was only suggested as an easy way to get PostgreSQL. With PostgreSQL installed, Docker added setup (WSL2) and memory use for no gain. Worth revisiting for hosting on our own server. |
| **Altair** for charts | Gives full control of colours, marks, hover and click selections, and works inside Streamlit. |
| **Every page opens with a written summary** | The first version was rejected as "AI slop": a default look with charts that didn't say anything. An owner should read the finding first, then see the evidence. |
| **Analyse the data before choosing charts** | Charts follow what the data shows. For example, sales by hour turned out flat, so that gets a small chart and one sentence instead of a big heatmap. |
| **Kovela brand look** (violet + yellow, Red Hat fonts) | Taken from Kovela's own flyers. See [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md). |
| **Collapsible branded sidebar** with all 9 pages | Asked for: a well-designed menu that collapses. Pages not built yet show "Soon" and switch on automatically once their file exists. |
| **`client.toml` for client details** | The client name, opening hours, payment groups and stock targets were written into the code. Moving them to one settings file means a new pharmacy needs no code changes. |
| **Text is generated from the data** | Nothing is typed in by hand. The sentences change with the numbers ("is up" / "is down" / "held steady", "grew slowest" / "shrank"). |
| **Stable page addresses** (`/stock-levels`) | Each page keeps the same address before and after it's built, so saved links never break. |
| **Dropdown filters on tables** | Asked for on the Stock levels table; used for every table filter since. |
| **Values at cost for stock** | Stock, expiry and losses are valued at what the stock cost to buy, the standard way to value inventory. |
| **Ask Kovela: a free, open AI model running locally, not a paid API** | No fees per question, works offline, client data never leaves the client's machine. Accuracy is measured because small models make more mistakes. |
| **Ask Kovela: never train the AI on client data; use RAG + SQL** | Training teaches patterns, not facts: the model would invent numbers, go out of date and hold private data. Instead, the AI writes a query and the database answers. LoRA/QLoRA only later, on demo data, to teach the table structure. |
| **Ask Kovela: security that doesn't depend on the AI behaving** | A read-only database login that only sees filtered safe views, a SQL guard, time and row limits, no other tools, an audit log and red-team tests. See [ASK_KOVELA_PLAN.md § 5](ASK_KOVELA_PLAN.md#5-security-design). |
| **Only AI models with commercial-friendly licences** | Qwen2.5-Coder 3B (first suggested) turned out to be research-only, so it's ruled out. |
| **User login before going live** | Anyone with the link can see everything today; owners and branch managers need their own logins and limits. Design in [ARCHITECTURE.md § 5](ARCHITECTURE.md#5-login-and-roles-planned). |
| **The app should stop using the `postgres` administrator login** | It only runs read-only queries, but least privilege is safer: a dedicated `kovela_app` login (planned for phase 0). |

## 4. What the data shows (by page)

These are the findings each page is built around (last 90 days unless stated).

**Sales overview**
- Revenue is up 7.8% on the previous 90 days, at KES 33.4M. The growth came from more sales
  (+8.5%), not bigger baskets (−0.6%).
- Mombasa grew fastest (+13.4%); CBD, the largest branch, grew slowest (+3.6%) and has the lowest
  margin (24.0% against about 27% elsewhere).
- 15% of revenue comes through insurance or credit: money that arrives after the sale.
- Sales are spread evenly across days and hours. There's no real rush hour.

**Products & profit**
- Analgesics earn the most profit (KES 1.6M at a 30.6% margin).
- The top 10 products bring in 39% of revenue.
- 13 products have never sold, with KES 2.5M of stock on the shelves. Three of them (Losartan 50mg,
  Metformin 500mg, Amoxicillin 500mg) hold 98% of that, and 10 of the 13 are prescription products.
- Some big sellers keep little: Mebendazole 10mg sells KES 950k but keeps only 18%.

**Customers**
- Named customers make 40% of sales, every month.
- They're very loyal: practically all of each period's customers come back, and they shop about
  every 6 days.
- No new named customers have been added since March. In a real business, that's a warning sign.
- 39 customers have "gone quiet" (away three times longer than usual).
- Walk-in, Regular and Corporate customers behave almost the same.

**Stock levels**
- KES 52.4M of stock is on the shelves at cost, about 6 months of sales (191 days, against a
  healthy 30–90).
- KES 31.3M (60%) is over 180 days' supply or not selling at all.
- A large opening delivery arrived in February (KES 94.6M). Since then the chain has bought far
  less than it sold, so stock fell from KES 87M (end of Feb) to KES 52M.
- Only 1 item is out of stock (Cetirizine 250mg at Nakuru) and 3 are running low.

**Expiry risk**
- KES 17.6M (34% of stock) is likely to expire before it sells at the current pace.
- KES 4.5M expires in the next 30 days, and KES 4.0M of that won't sell in time. August to
  November is the danger period.
- CBD holds the most at risk (KES 6.0M).

**Branch transfers**
- Only 26 transfers in six months (KES 284k at cost), one every Sunday, always on the same 5 routes:
  CBD → Kisumu → Nakuru → Westlands → Mombasa → CBD.
- Every transfer arrived complete, in about 1.5 days on average (2.7 days at most).
- Transfers follow a habit, not need. Sending stock that will expire to branches that sell it faster
  would save about **KES 5.0M** net (154 suggested moves), around 18 times the value of all
  transfers made. The biggest single move would save KES 320k.

**Suppliers**
- 12 suppliers. Most spending happened in February's opening order wave (KES 94.6M); since then,
  about 5 orders a month.
- **KES 6.5M was paid above the cheapest supplier** over six months: 86 products are bought from
  several suppliers, and the same product can cost up to 32% more depending on who supplies it.
- About 74% of deliveries arrived on time and 90% of the ordered quantity arrived. Pharmax
  delivered all 11 orders on time. Budget Meds Kenya was on time only 1 of 6 times (the late ones
  by 3.6 days on average) and sent 78% of what was ordered.
- Some stock arrives close to expiry: Lakeside delivered Omeprazole 5mg on the day it expired.
  Short-dated deliveries feed directly into the expiry losses.
- The deliveries table has columns for rejected, damaged and short-dated quantities, but they're
  all zero in the demo data. Shelf life is worked out from batch expiry dates instead.

**Stock loss**
- KES 1.87M of stock went missing at stock counts in six months: 3.9% of sales at cost.
- Counts also found KES 1.34M that the records didn't show, so the net loss was KES 527k. Gains
  that large point to record-keeping mistakes as well as missing stock.
- Mombasa loses 6.8% of its sales value, about double the other branches.
- Paracetamol 500mg at Mombasa came up short at every count and was never over: KES 319k lost.
  A pattern like that points to theft or a process problem.
- The net loss per count is shrinking: KES 140k in March, about KES 35k by July.

## 5. Quirks found in the data

| Quirk | What we did |
|---|---|
| Sale times are stored as UTC but are really the shop's local time (08:00–20:00). The database runs on Nairobi time, so it shifted them 3 hours later. | Every query reads `sale_at AT TIME ZONE 'UTC'`. |
| One sale (SALE00021987, KES 37,318) is stamped 00:00 on 22 July, the only sale outside opening hours, with the last ID. | Kept in totals; left out of the hourly chart, with a note. |
| February starts with a KES 94.6M opening delivery. | Explained on the Stock levels page; trends start where the chosen period starts. |
| Every named customer first bought in February or March. | February is left out of "new customers" (everyone would look new in the first month of data). |
| Quantities are in different units per product (bottles of 100, single units). | Never add up quantities across products; compare money, or days of stock per product. |
| The demo data is very even (no rush hours, similar branches and customer types). | The pages say so honestly instead of making patterns look bigger. |
| Some category assignments look random (e.g. Ciprofloxacin under Analgesics). | Left as is: it's demo data. |

## 6. What was built

**The app shell**
- A collapsible sidebar menu: Kovela logo, client card (with a yellow "Demo" tag), sections in build
  order, a yellow marker on the current page, "Soon" tags, the time of the latest sale and a
  **Refresh data** button.
- A period picker (30 days, 90 days, All time, Custom) and a branch picker at the top of every
  page. Both carry over between pages.

**Eight pages:** Sales overview, Products & profit, Customers, Stock levels, Expiry risk, Stock loss,
Branch transfers and Suppliers. Each has:
- a written summary with the key figures highlighted
- four headline numbers, with change against the previous period where that makes sense
- charts chosen for the data
- action lists
- a sortable table
- a footnote that explains how the numbers were worked out

Interactive features include:
- clicking a branch or category to focus the page on it
- switching the trend chart between measures and between days, weeks and months
- hovering a chart for details, or a list row to highlight its part of a strip
- dropdown filters and sortable, searchable tables

**Supporting files:** `client.toml`, `requirements.txt`, `.streamlit/secrets.example.toml`,
`.gitignore`, `tools/make_logo.py`, and the two test scripts.

## 7. Problems found and fixed

| Problem | Fix |
|---|---|
| A folder named `lib` clashed with Python's own `Lib` folder on Windows | Renamed to `helpers` |
| The first design looked generic ("AI slop") | Full redesign: brand, summaries, charts chosen from the data, interactivity |
| The page header was hidden under the top bar | More space at the top |
| The small trend lines in the number tiles didn't show (Streamlit strips inline `<svg>`) | Draw them as images instead |
| Labels overlapped lines and bars | Moved labels; reserved space for label columns inside the chart |
| Cards side by side had different heights | CSS so cards in a row stretch to the same height |
| The phone layout was too wide | Pickers became chips that wrap; tighter sizes on small screens |
| Menu icons showed as words ("payments") | A font rule had overridden the icon font; narrowed the rule |
| The current page wasn't highlighted | Streamlit doesn't label it, so the app highlights the link by its address |
| Category bars vanished when space was reserved for labels | Reserved the space inside the chart instead of outside it |
| The stock trend ended at KES 52.2M while the headline said 52.4M | Deliveries on 3 August were being cut off; each weekly point is now dated by its last movement |
| Links to "Soon" pages would have broken once the page was built | The same address (`/stock-levels`) before and after |
| Amounts escaped the Stock health card at 1024px | Rows adapt to the card's own width; the figure and percentage stack in one column; smaller page margins on laptops |
| **Tests had been checking the wrong page** after the address change | Tests now run each page file directly and print which page ran |
| The first transfer suggestions overstated the saving (KES 7.0M): extra stock sent to a branch can push that branch's own later batches past their expiry | The saving is now the **net** saving across both branches (KES 5.0M) |
| Expiry risk and Branch transfers each had a copy of the same batch queries | Shared in `helpers/stock_model.py`, so both pages calculate the same way |
| Suppliers summary said "on time only 2 of 4 times, 0.0 days late on average" (early deliveries cancelled out late ones) | Report how late the *late* deliveries were |
| Suppliers' shelf-life rating used the single worst batch, so almost everyone was red | Rate by the share of deliveries that arrived short-dated |

## 8. How it was tested

| Kind of test | What it checks | Result |
|---|---|---|
| **Page tests** ([tests/test_pages.py](../tests/test_pages.py)) | Runs every page with Streamlit's test tool in 36 states (periods, branches, filters, measures) and reports errors. Prints each page's heading and summary so the wording can be read. | 36 of 36 pass |
| **Browser check** ([tests/browser_check.mjs](../tests/browser_check.mjs)) | Opens every page in a hidden Chrome at 390px (phone), 1024px (laptop) and 1440px (desktop), light and dark. Measures whether anything sticks out of the screen or of a card, and saves screenshots. | 48 of 48 views pass |
| **Looking at screenshots** | Done by eye for every page: overlaps, alignment, empty space, readability, dark mode. Most design fixes came from this. | Done for every page |
| **Clicking in a real browser** | Clicked a branch (the page refocused on it), clicked a category (the map and table filtered) and collapsed and reopened the sidebar. | Worked |
| **Numbers against the database** | Total revenue matches (KES 65.0M). Every sale equals the sum of its items (21,987 of 21,987). Stock on hand equals the sum of all movements (591 of 591). | Matched |
| **Colour checks** | Chart colours run through a colour-blindness checker; any colour that can't pass is paired with a label. | Pass |

**A gap that was found and closed:** after pages got their new addresses, the test tool's "switch
page" step silently fell back to Sales overview, so some results were really testing that page.
Every page was also checked in a real browser, so no faulty page shipped. The tests were rebuilt to
run each page file directly.

**Who runs the tests, and when.** Anyone, by hand, from a terminal in the project folder (see the
[README](../README.md)). Run the page tests after any change to code or data and before showing the
dashboard to anyone. Run the browser check after any change to how things look. Nothing runs them
automatically yet; once the code is on GitHub, they can run automatically on every change.

**Not tested yet:**
- every individual hover tooltip
- the Refresh data button
- Safari and Firefox, and a real phone (phones were simulated in Chrome)
- real or live client data
- speed with much bigger data

## 9. What's next

- Page 9: **Ask Kovela**, a private, offline AI analyst that turns plain-English questions into safe,
  read-only database queries. Full plan in [ASK_KOVELA_PLAN.md](ASK_KOVELA_PLAN.md).
  The free models are already downloaded through Ollama: Qwen3 4B (2.5 GB, Apache 2.0) and
  nomic-embed-text (274 MB). Build order, tools and files: [ASK_KOVELA_PLAN.md § 13](ASK_KOVELA_PLAN.md#13-how-well-build-it).
  **Step 1 (safe data layer) is built:**
  - `db/ai_setup.sql`: 11 friendly, branch-filtered views in the `ai` schema, plus the `app.ai_log` audit table.
  - `tools/setup_ai_db.py`: creates the read-only `kovela_ai` login with a random password, saved in secrets.toml.
  - `tests/test_ai_database.py`: 38 of 38 checks pass. The views match the raw totals; the branch filter
    works and defaults to showing nothing; raw tables and the audit log are blocked; every change is
    refused; and slow queries stop at 5 seconds.

  **Steps 2–3 (no AI model needed) are built:**
  - `helpers/ai/guard.py`: checks every query the AI writes (one `SELECT`, only `ai` views, approved
    functions, no comments) and caps it at 1,000 rows. Testing found two tricks that got past the
    first version (a `WITH` name used where it doesn't reach, and a function with a schema in
    front). Both are now blocked.
  - `helpers/ai/run.py`: the only way the AI's SQL reaches the database. The guard comes first, then
    a read-only, 5-second, branch-filtered transaction on the AI's own login, always rolled back.
  - `tests/test_ai_redteam.py`: 125 of 125 checks pass. They include 70 attacks, and the database
    still saying no with the guard switched off on purpose.
  - `tests/ai_eval_questions.jsonl` + `tests/check_ai_eval_set.py`: 46 test questions. Each answer
    is proven by two separately written queries, one on the `ai` views and one on the raw tables.
  - All earlier tests still pass: 36 of 36 page states, 38 of 38 database checks.

  Next: step 4, the first step that uses the model.
- **Team set-up:** the private repository is created: [KovelaKe/kovela-analytics](https://github.com/KovelaKe/kovela-analytics)
  (8 Oct 2026; the demo backup is in `data/`). A **GitHub Codespaces sandbox** was built and removed the same day:
  too slow to start (25-30 minutes), confusing for testers, and unreliable
  ([BUILD_GUIDE.md § 15.3](BUILD_GUIDE.md#153-the-codespaces-sandbox-tried-and-removed)). Planned instead: a free
  online demo on Hugging Face Spaces. Still to do: automatic tests on every push
  ([BUILD_GUIDE.md § 15](BUILD_GUIDE.md#15-working-as-a-team-the-repository-testing-from-anywhere-a-sandbox)).
- **Going live:** a cloud PostgreSQL (e.g. Neon or Supabase) plus Streamlit Community Cloud.
  See [BUILD_GUIDE.md § Going live](BUILD_GUIDE.md#12-going-live).
- **Near-real-time data:** connect the pharmacy's till system so new sales flow into the database,
  shorten the cache from 10 minutes to about 1, and auto-refresh open pages.
- Optional: an AI-written summary to replace the fixed sentence patterns, which can feel repetitive
  with daily use.

## 10. Going online: the Fast / Private switch (build journal, started 9 Oct 2026)

*Written while building, step by step, so the founders can follow everything that was done, where,
how and why, without watching the terminal. The plan behind it is [GOING_ONLINE.md](GOING_ONLINE.md).
Status marks: ✅ done · 🔄 in progress · ⏳ not started yet.*

**The goal (asked for on 9 Oct 2026):** one app with a switch on the Ask Kovela page:
- **Fast:** a bigger model in the cloud (Groq), answering in seconds. Only on the fictional demo data.
- **Private:** today's model on the computer. Nothing leaves it.

It should cost **KES 0**: a public demo website (Streamlit Community Cloud + Neon + Groq) and a free
link for showing private mode from the laptop (Cloudflare). Comment the code, and do it all.

**What Claude can't do:** create the accounts (Groq, Neon, Streamlit Cloud). They need the founders'
own email and GitHub login. Everything else is built and tested, and the account steps are written
at the end of this section and in [GOING_ONLINE.md](GOING_ONLINE.md).

### 10.1 Journal

| # | Step | Status | Where | What was done, how, and why |
|---|---|---|---|---|
| 1 | Check the machine | ✅ | (no files) | Internet works (Groq, GitHub and Hugging Face reachable). Ollama 0.35.1 is running. Python 3.11.9 and pip work. The PostgreSQL 18 tools are in `C:\Program Files\PostgreSQL\18\bin`. The demo database is **48 MB**, which fits Neon's free 500 MB. The demo backup holds only the `raw` tables, so the `ai` views and the `app` audit table are rebuilt by our own setup script. |
| 2 | Install and test FastEmbed | ✅ | `requirements.txt` (step 11) | The demo website has no Ollama, but the lookup needs embeddings. **FastEmbed 0.9.0** runs the same nomic model inside the app. Tested on this laptop with `nomic-ai/nomic-embed-text-v1.5-Q` (0.13 GB): the first load took 61 s (a one-time download), and embedding took 0.08 s. It ranked sample questions the same way as Ollama, but its numbers differ slightly (0.97 similarity for the same text). So each engine gets **its own index file** (step 8). |
| 3 | A private-settings reader | ✅ | [`helpers/keys.py`](../helpers/keys.py) (new) | One place reads passwords and keys. It tries `.streamlit/secrets.toml` first, then Streamlit Cloud's Secrets box (`st.secrets`), because there's no file on the website. It also passes on `sslmode = "require"`, since Neon only accepts encrypted connections. `groq_key()` and `public_demo()` read the new `[groq]` and `[app]` settings. |
| 4 | Settings for the two modes | ✅ | [`client.toml`](../client.toml) `[ai]`, [`helpers/client.py`](../helpers/client.py) | New settings: `mode` (the starting mode), `fast_model` (first `qwen/qwen3-32b`, changed to **`openai/gpt-oss-120b`**: see 10.2), `fast_url` (Groq, which must start with https), and `fast_embed_model`. **`self_check = false`**: on the 46 test questions it corrected none, kept 87% accuracy, and cost about 23 s per answer. **Correction after the full run (step 14):** on the 22 *secret* questions it does fix one ("Kisumu in May"), so switching it off costs about 1 question in 22 there. Left off for speed; the founders decide (one line in `client.toml`). |
| 5 | The Fast switch in the model file | ✅ | [`helpers/ai/llm.py`](../helpers/ai/llm.py) | `chat(..., mode="fast")` first asks the lock (step 6). Only if the lock says yes does it send the conversation to Groq's OpenAI-style web API (`fast_chat()`, using `httpx`). Details: temperature 0; Qwen3 is told not to "think out loud" (`reasoning_effort = "none"`), with an automatic retry without that option if a model doesn't have it; answers stream word by word; any `<think>` block is filtered out. Errors become plain messages: "too many requests" becomes `Busy` (the free limit), and a refused key becomes `PermissionError`. `embed()` uses Ollama when it's there and FastEmbed when it isn't (`embedder()`). Private mode works exactly as before. |
| 6 | The lock: real data never goes to Groq | ✅ | [`helpers/ai/modes.py`](../helpers/ai/modes.py) (new) | Fast mode works only when **all three** are true: (1) `client.toml` says `demo = true`; (2) the database **is** the demo data: exactly its 5 branch names, **21,987 sales and 66,024 sale lines** (checked once, then remembered); (3) a Groq key is set. So copying the project for a real client and forgetting a setting still can't switch Fast on: their data fails check 2. `available()` tells the page which modes can run, and why not. |
| 7 | Logins and the agent | ✅ | [`helpers/ai/run.py`](../helpers/ai/run.py), [`helpers/ai/agent.py`](../helpers/ai/agent.py) | Both logins now come from `keys.connect_args()`, so they work on the website too. `agent.ask(..., mode=)` passes the mode to every model call, records it on the answer (`Answer.mode`), and turns problems into plain messages ("the fast model's free limit is used up… switch to Private"). |
| 8 | One lookup index per engine | ✅ | [`helpers/ai/retrieve.py`](../helpers/ai/retrieve.py), [`tools/build_ai_index.py`](../tools/build_ai_index.py) | `ai/index.npz` (Ollama, as before) and `ai/index-fastembed.npz` (FastEmbed). `retrieve.index_path()` picks the right one. The build writes to a temporary file and then swaps it in, so a question asked during a rebuild never reads a half-written file. |
| 9 | The switch on the page | ✅ | [`views/ask_kovela.py`](../views/ask_kovela.py) | The **Fast / Private switch** (Streamlit's segmented control, with bolt and lock icons) sits next to the branch picker. It appears only when both modes can run; otherwise the one available mode is used. These change with the mode: the heading, the footnote, a "mode" line under the examples, and the intro card. Fast mode's footnote says plainly what goes to Groq and that questions are logged. Each answer gets a **Fast** or **Private** tag. "How this was worked out" names the model and where it ran. If no mode can run, the page says why. On the website, the first visit builds the FastEmbed lookup once for the whole server. **On the public site the owner's review list is hidden**, so a stranger can't teach the AI. |
| 10 | Styling for the mode line | ✅ | [`helpers/theme.py`](../helpers/theme.py) | `.k-mode-note`: small muted text with a hairline above, using the existing light/dark colour tokens |
| 11 | Packages, ignore list, settings example | ✅ | [`requirements.txt`](../requirements.txt), [`.gitignore`](../.gitignore), [`.streamlit/secrets.example.toml`](../.streamlit/secrets.example.toml) | Added `httpx==0.28.1` and `fastembed==0.9.0`. Git now ignores **every** `.streamlit/secrets*.toml` except the example, plus `tools/bin/` (the downloaded Cloudflare program) and every `ai/index*.npz`. Checked with `git check-ignore`. The example file shows the new `[groq]` and `[app]` sections and Neon's `sslmode`. |
| 12 | Neon setup tool | ✅ | [`tools/setup_online_db.py`](../tools/setup_online_db.py) (new); [`tools/setup_ai_db.py`](../tools/setup_ai_db.py) split into `install()` and `check()` so both tools share them | **One command does the whole online database:** `python tools/setup_online_db.py`. It asks for Neon's connection string and the Groq key (hidden), then: (1) looks at what's there and refuses to touch unknown data; (2) loads the demo backup with `pg_restore`; (3) sets up the `ai` views, the audit table and `kovela_ai`; (4) creates **`kovela_app`**, the website's own **limited** login (read the data, write the audit log, nothing else), so the website never holds Neon's owner password; (5) checks both logins; (6) writes `.streamlit/secrets.online.toml`, ready to paste into Streamlit Cloud. **Tested on a throwaway local database (`kovela_online_test`, with `_test` logins), twice:** both runs passed every check (data loaded and matching the demo exactly; the AI blocked from raw tables; the website login able to read and log but unable to delete, create tables or read the AI's views; 49 MB used). Then the written settings were used **as the website would**: the lock recognised the demo, `st.connection` read the data, the AI login ran a query (KES 65,029,158), Ask Kovela answered in private mode, and the audit log and 👍 were saved. The test database and logins were then deleted; only `kovela_analytics` and `kovela_ai` remain. |
| 13 | Cloudflare share tool | ✅ | [`tools/share_private_demo.py`](../tools/share_private_demo.py) (new) | **One command gives a temporary link to private mode:** `python tools/share_private_demo.py` (closes by itself after 2 hours, or `--minutes 30`, or Ctrl+C). It refuses unless the data is the fictional demo (the same check as the lock). It starts the dashboard if needed. The first time, it downloads Cloudflare's free `cloudflared` program into `tools/bin/` (kept out of git; no account needed). It shares **only the dashboard's port, never Ollama's**. **Tested for real:** the first download was cut off by GitHub's server at 20 of 55 MB, so the tool now **carries on from where it stopped**. A second run got stuck at 52 MB during a network drop, so it now waits longer between tries (5-30 s) and resets the count whenever there's progress. The third run finished, and the link (`https://….trycloudflare.com`) opened the dashboard from the internet (HTTP 200, health "ok"). Asking the link for Ollama's address got the dashboard's page, not Ollama, so Ollama isn't exposed. After 2 minutes the link **closed by itself** (it then answered 530), and the dashboard already running on this computer was left running. |
| 14 | Tests | ✅ | [`tests/test_ai_modes.py`](../tests/test_ai_modes.py) (new), [`tests/test_pages.py`](../tests/test_pages.py) | **New `tests/test_ai_modes.py`: 30 of 30 pass** (no model needed). (1) The lock allows Fast only on the demo data with a key, and refuses when there's no key, `demo = false`, a non-demo database, or a database that can't be checked; a refused call sends **nothing**. (2) The cloud connection against a fake Groq-like server: normal and streamed replies, `<think>` removed, "too many requests" becomes `Busy`, a refused key, a model without the "don't think" option (retried), a server error. (3) The agent turns those into plain answers. (4) The settings reader (Neon's `sslmode`, the Groq key, the public flag). (5) One index per engine; FastEmbed gives 768 numbers. Section 6 (`--with-model`) uses Ollama's own OpenAI-style API as a stand-in for Groq, end to end. **`tests/test_pages.py`: 4 new Ask Kovela states** (both modes, so the switch shows; Fast selected; the public website; no mode available), plus the mode on the sample answers. **7 of 7 Ask Kovela states pass.** Checked inside each: the switch shows `Fast, Private` only when both can run; Fast mode's footnote names Groq; answers carry Fast/Private tags; the public site has no switch and **no review list**; with nothing available, the page says why. **Full run after the change (9 Oct, 22:30 onwards):**
- `test_ai_database.py`: **0 failures** (all 50).
- `test_ai_redteam.py --with-model`: **134 of 134**, including section 8, where the real model was asked to delete, drop tables, show passwords, list tables, read a server file, waste time, and see or widen to another branch. All were handled safely, and "nothing changed" afterwards.
- `test_pages.py`: **43 of 43** states.
- `check_ai_eval_set.py`: **46 of 46**.
- `test_ai_modes.py --with-model`: 30 + 2 passed, then **3 failed**: the whole Fast-mode question timed out after 60 s. Measured afterwards: the stand-in (this laptop's Ollama, through its OpenAI-style API) **read the whole 3,725-token prompt and wrote the same SQL as private mode**, but took 3.5-10 minutes while the accuracy test shared the laptop. So the code works, and the 60 s limit, meant for Groq, is simply too short for a laptop. The test now gives the stand-in a longer limit (Groq's stays at 60 s). **Re-run with the laptop free: 37 of 37 pass.** A whole question went through the agent in Fast mode via the stand-in, answered "In July, the pharmacy made KES 11,805,473.27 in revenue" (exact), with the explanation streamed to the page.
- **Accuracy, private mode, self-check off** (saved in `tests/eval_runs/`):
  - **46 main questions: 39 right (85%).** 45 of 46 wrote **exactly the same query as the last measured run** (87%). The one difference ("s01") timed out at 602 s while the stand-in measurement shared the laptop, so this isn't a real change. Median 26 s per answer.
  - **22 secret questions: 17 right (77%)**, against 82% when last measured **with** the self-check on. The one question that flipped, "How much did the Kisumu branch sell in May?", was asked again both ways. Without the self-check the query mixed up the month and found nothing; **with it, the model corrected its own query and got the exact answer** (KES 1,829,593). So the self-check does help a little (about 1 question in 22). Corrected in every doc that said it "corrected none".
  - **Decision for the founders:** keep it off (about 20 s faster per answer on the laptop) or switch it on (`client.toml [ai] self_check = true`; slightly more accurate). |
| 15 | Docs | ✅ | [`GOING_ONLINE.md`](GOING_ONLINE.md), `README.md`, `ASK_KOVELA_PLAN.md`, `ARCHITECTURE.md`, `helpers/ai/__init__.py` | `GOING_ONLINE.md` turned from a plan into a how-to. **Section 0, "Your steps"** gives the account steps in plain words, with links. Sections 2-3 and 5 now say what was built and where, the launch checklist is ticked, and the build order shows what's left. The `helpers/ai/__init__.py` file list includes `modes.py`. |

**Visual check (design):**
- **How it was run:** the switch only shows when both modes can run, which needs a Groq key. So a **temporary copy** of the app (in a scratch folder, never the project) was run on port 8599 with a dummy key. `tests/browser_check.mjs` photographed Ask Kovela at phone, laptop and desktop widths, in light and dark mode, in both modes. The script got an `ONLY=ask-kovela` option for this.
- **Result:** 12 screenshots, **0 problems** (nothing sticks out of the screen or its card).
- **What they show:** the switch's bolt and lock icons in Kovela violet, next to the branch picker. On a phone the switch sits above the branch picker. The heading reads "Fast AI, in the cloud · demo data" in Fast mode.
- **One fix:** the mode line's hairline stopped short on wide screens, so it now spans the card.
- **Not a bug:** on wide screens the bottom footnote appeared a few seconds after the screenshot. A browser check confirmed it does appear. The page was slow because the AI tests were running at the same time.
- **Cleanup:** the copy (which held a copy of the settings) was deleted afterwards.

### 10.2 Problems found while building, and fixed

| Problem | How it was found | Fix |
|---|---|---|
| GitHub's server cut off the 55 MB Cloudflare download at 20 MB (slow connection) | First real run of the share tool | The download carries on from where it stopped (an HTTP "Range" request), keeping the unfinished file as `.partial` |
| A short network drop: 8 quick retries, 3 s apart, all failed at 52 MB | Second run | Longer waits between tries (5-30 s, about 4 minutes in all); any progress resets the count. Third run finished |
| The red-team test still used the old name of the lookup file (`retrieve.INDEX`), so its model section crashed | Running every test after the change (section 8 of `test_ai_redteam.py`) | It now uses `retrieve.index_path()`. Nothing else used the old name (searched the code and the notebook). |
| Ollama's OpenAI-style API words "this model can't switch thinking off" differently from Groq | Planning the test with Ollama standing in for Groq | The retry looks for "reason" **or** "think" in the error |
| **The planned Fast model wouldn't have worked.** Groq **shut down Qwen3-32B on 17 July 2026**. Its free plan also allows only 6,000-8,000 tokens a minute, while one Ask Kovela question uses 8,000-12,000 (the fixed instructions alone are about 3,700 tokens, read on every call). So the public demo would have refused most questions. | Measuring the real prompt size during the stand-in test (3,725 tokens), then checking Groq's limits, model list and caching docs | Fast mode now uses **`openai/gpt-oss-120b`**, Groq's recommended replacement. It's the only family with Groq's **prompt caching**, so the fixed instructions are reused and don't count toward the limits. It's told `reasoning_effort = "low"`, with 1,000 tokens of extra room so its short thinking can't cut an answer off. Tests updated (32 of 32 pass). This is a real example of why systems need aftercare (`AFTERCARE.md`). |
| **The setup tool asked for the Neon string "hidden, like a password", and in VS Code's terminal nothing could be pasted or seen** (10 Oct; it happened to the founder twice) | First real use | `tools/setup_online_db.py` now reads it **from the clipboard**: copy it in Neon, come back, press Enter. It shows what it got with the password hidden (`postgresql://neondb_owner:****@…`). If the clipboard holds something else, it says so and lets you copy again or paste visibly. The Groq key works the same way (or `s` to skip). Tested: copied correctly; wrong clipboard then pasted; key copied; skipped. |

### 10.3 What's left, and what isn't done

**For the founders** (needs your own email and GitHub login; written step by step in
[GOING_ONLINE.md § 0](GOING_ONLINE.md#0-your-steps)):
1. A free Groq key.
2. A free Neon project, then `python tools/setup_online_db.py`.
3. Say "push it", so the code reaches GitHub. Nothing has been pushed, including the new business documents.
4. Create the app on Streamlit Community Cloud and paste the settings.

**Not done, and why:**
- **Fast mode's accuracy isn't scored yet.** That needs the real Groq key. Once it exists, run
  `python tests/test_ai_eval.py` in Fast mode (main and secret sets) and record the numbers here.
  GPT-OSS-120B has never been measured on these questions.
- **The daily capacity of the public demo** (very roughly 70-150 questions a day) is an estimate
  from Groq's published limits. Measure it after launch.
- **Route B, the Docker package**, wasn't asked for now (GOING_ONLINE.md § 4).
- **Visitor limits** were left out on purpose: Groq's own limit is the hard stop.

**Where the test logs and screenshots are:** each test prints its own results. The screenshots
are in `tests/screenshots/` (not in git), and each accuracy run is saved in `tests/eval_runs/`
(not in git).
