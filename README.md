# Kovela Analytics

A sales and stock analytics dashboard for pharmacy chains, built by Kovela. This version runs on a
**demo database for "Central Pharmacy"**: 5 branches in Kenya, 100 products and about 22,000 sales
from 1 Feb to 1 Aug 2026.

Each page opens with a plain-language summary of what matters, followed by the numbers, the charts
and lists of things to act on. It works in light and dark mode, on phones and on desktops.

| Section | Page | What it answers | Status |
|---|---|---|---|
| Sales | Sales overview | How is the business doing, and what changed? | ✅ Built |
| Sales | Products & profit | What makes money, and what isn't selling? | ✅ Built |
| Sales | Customers | Do named customers come back, and who has gone quiet? | ✅ Built |
| Inventory | Stock levels | How much stock do we hold, and how long will it last? | ✅ Built |
| Inventory | Expiry risk | Which stock will expire before it sells? | ✅ Built |
| Inventory | Stock loss | What goes missing between stock counts? | ✅ Built |
| Inventory | Branch transfers | What moves between branches, and what should? | ✅ Built |
| Purchasing | Suppliers | Who delivers in full, on time, fresh and cheapest? | ✅ Built |
| AI | Ask Kovela | Ask a question in plain English. **Private** mode: the AI on this computer. **Fast** mode: a bigger cloud model, demo data only. | ✅ Built: [plan and results](docs/ASK_KOVELA_PLAN.md), [the two modes](docs/GOING_ONLINE.md) |

## Run it

You need **PostgreSQL 17 or newer** and **Python 3.11+**. The demo data is in the repository:
`data/kovela_analytics_demo.dump` (made-up data only).

```powershell
# 1. Load the demo data into PostgreSQL (asks for your PostgreSQL password)
& "C:\Program Files\PostgreSQL\18\bin\createdb.exe" -U postgres kovela_analytics
& "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe" -U postgres -d kovela_analytics --no-owner --no-acl data\kovela_analytics_demo.dump

# 2. Install the Python packages
python -m pip install -r requirements.txt

# 3. Tell the app your database password
copy .streamlit\secrets.example.toml .streamlit\secrets.toml   # then edit the password in it

# 4. Start it (opens in your browser at http://localhost:8501)
streamlit run app.py
```

**Ask Kovela (page 9)** also needs [Ollama](https://ollama.com) (free) and two models, about 2.8 GB
in total. Download them once; after that it all works offline.

```powershell
ollama pull qwen3:4b-instruct        # writes the SQL and the explanations
ollama pull nomic-embed-text         # powers the lookup
python tools/setup_ai_db.py          # the AI's own read-only database login and safe views
python tools/build_ai_index.py       # the lookup index; run again after editing ai/knowledge/
```

**Optional, Fast mode:** add a free [Groq](https://console.groq.com/keys) key to `.streamlit/secrets.toml`
(`[groq]` then `api_key = "gsk_..."`). A **Fast / Private** switch then appears on Ask Kovela. Fast mode
only ever works on the fictional demo data ([GOING_ONLINE.md § 2](docs/GOING_ONLINE.md)).

## Put it online, or share it (free)

```powershell
python tools/setup_online_db.py      # fills a free Neon database for the public demo website, and writes
                                     # the settings to paste into Streamlit Community Cloud
python tools/share_private_demo.py   # a temporary link to THIS computer's dashboard (private mode);
                                     # closes itself after 2 hours; demo data only
```
The account steps (Groq, Neon, Streamlit Cloud) are in [GOING_ONLINE.md § 0](docs/GOING_ONLINE.md#0-your-steps).

## Check it still works

```powershell
python tests/test_pages.py         # runs every page in several states (about 2 minutes); should say "0 failure(s)"
node tests/browser_check.mjs       # with the app running: screenshots + layout check, all pages
python tests/test_ai_database.py   # Ask Kovela: proves the AI's database login is locked down
python tests/test_ai_redteam.py    # Ask Kovela: attacks the guard and the AI's login; all must be blocked
python tests/check_ai_eval_set.py  # Ask Kovela: proves the test questions' answers are right
python tests/test_ai_eval.py       # Ask Kovela: asks the AI all 46 test questions; prints its score and speed (slow)
python tests/test_ai_redteam.py --with-model   # also tries to trick the AI model itself
python tests/test_ai_modes.py      # Ask Kovela: the Fast/Private modes and the lock that keeps real data private
```

## Where things are

```
app.py                  starts the app: page setup, logo, styles, menu
client.toml             the client's name, opening hours, payment groups, stock targets
views/                  one file per dashboard page
helpers/                code shared by every page (menu, design, charts, filters, SQL)
helpers/ai/             Ask Kovela's engine: modes, guard, safe runner, model, prompts, lookup, agent
helpers/keys.py         reads passwords and keys (from .streamlit/secrets.toml, or Streamlit Cloud)
ai/knowledge/           what Ask Kovela knows: table cards, glossary, worked examples, nicknames
db/ai_setup.sql         the AI's safe, branch-filtered views and the audit log
demo.ipynb              a workbench for trying Ask Kovela one question at a time
assets/                 the Kovela logo
.streamlit/             look-and-feel settings, and the (private) database password
tests/                  automated checks
tools/                  rebuild the logo, set up the AI's login, build the lookup index, put the demo
                        online (setup_online_db.py), share private mode (share_private_demo.py)
docs/                   how it was built and how to build it again
```

## Working together

The code lives in the private company repository
**[KovelaKe/kovela-analytics](https://github.com/KovelaKe/kovela-analytics)**. `.gitignore` keeps
passwords, real database backups and generated files out. To get a copy:
`git clone https://github.com/KovelaKe/kovela-analytics.git`, then follow "Run it" above. A
teammate runs their own copy, or uses the free public demo website once it's set up
([GOING_ONLINE.md](docs/GOING_ONLINE.md)). See [BUILD_GUIDE.md § 15](docs/BUILD_GUIDE.md#15-working-as-a-team-the-repository-testing-from-anywhere-a-sandbox).

## Using it for another company

Change `client.toml` (name, hours, payment methods, stock targets) and load the new company's data
into the same `raw` tables. See [BUILD_GUIDE.md § 14](docs/BUILD_GUIDE.md#14-setting-it-up-for-another-company).

## Documentation

- **[docs/BUILD_LOG.md](docs/BUILD_LOG.md):** everything that was done, decided, found and tested.
- **[docs/BUILD_GUIDE.md](docs/BUILD_GUIDE.md):** a step-by-step template to rebuild the same dashboard:
  setup, database, structure, code and the logic behind every page.
- **[docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md):** the design: colours, type, layout, components,
  chart rules and writing style.
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md):** how it all fits together (today and planned), why the
  dashboard is safe from SQL injection, and how logins and roles will work.
- **[docs/ASK_KOVELA_PLAN.md](docs/ASK_KOVELA_PLAN.md):** the plan for the private AI analyst (page 9):
  decisions, how it works, security against misuse, models and hardware, and the build phases.
- **[docs/AI_AGENTS_EXPLAINED.md](docs/AI_AGENTS_EXPLAINED.md):** how AI agents are built in general (the parts,
  the loop, tools, RAG, fine-tuning, safety, measuring), with Ask Kovela as the example.
- **[docs/GOING_ONLINE.md](docs/GOING_ONLINE.md):** putting Kovela online: **your steps** (section 0), the
  Fast/Private model switch and its lock (built), the zero-cost public demo (Streamlit Community Cloud + Neon + Groq;
  built, waiting for the accounts), the free private-mode link (built), and the Docker package (planned).
- **[docs/KOVELA_BOX.md](docs/KOVELA_BOX.md):** the Kovela Box, a private AI appliance for clients whose data
  must never leave the building: architecture, hardware, privacy (even from Kovela), accuracy, speed and scale.
- **[docs/BUSINESS_STRATEGY.md](docs/BUSINESS_STRATEGY.md):** the flagship product (Kovela Pharmacy Copilot),
  the agent platform underneath, how to be fast without hardware, pricing, going to market in Kenya,
  funding and a 12-month roadmap.
- **[docs/AI_BUSINESS_BLUEPRINT.md](docs/AI_BUSINESS_BLUEPRINT.md):** the blueprint for Kovela as an AI-automation business:
  the production architecture (n8n + LangGraph + RAG + guards), every building block and how they combine,
  plugging into businesses with or without systems, humans in the loop, the broke vs funded stack, pricing,
  flagship ideas, and a feasibility study with market and competitor analysis.
- **[docs/AI_SAFETY_RELIABILITY_GUIDE.md](docs/AI_SAFETY_RELIABILITY_GUIDE.md):** everything that can go wrong with AI
  (hallucination, prompt injection, jailbreaks, drift, stalls, costs…), the professional frameworks, how large
  companies red-team AI, a defence-in-depth architecture, secure agent patterns, and the new techniques to know.
- **[docs/WHY_AI_BUSINESSES_FAIL.md](docs/WHY_AI_BUSINESSES_FAIL.md):** the evidence on why AI projects and AI startups
  fail, what back-office automation means, what the successful ones do (researched prevention gates),
  a pre-mortem and business red-team, and techniques worth knowing.
- **[docs/AFTERCARE.md](docs/AFTERCARE.md):** why a delivered AI system can't be left alone forever, the
  care schedule, the "no change without tests" rule, and how aftercare becomes the monthly fee.
- **[docs/COMPETITORS.md](docs/COMPETITORS.md):** who could beat Kovela in Kenya (Safaricom, Zoho, Sage,
  ChatGPT, local agencies…), where each would win, and how Kovela stays ahead.
- **[docs/KOVELA_RECONCILE.md](docs/KOVELA_RECONCILE.md):** the recommended next project: M-Pesa + bank + eTIMS
  reconciliation for accounting firms, with the matching engine, 12-week build plan, pricing and a
  "can we build it" checklist.
- **[docs/DATA_SERVICES.md](docs/DATA_SERVICES.md):** the data-science and ML service line: who buys in Kenya,
  the service catalogue, prices, responsible-AI rules, and how it feeds the AI business.
