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
| AI | Ask Kovela | Ask a question in plain English (private AI on this computer) | ✅ Built: [plan and results](docs/ASK_KOVELA_PLAN.md) |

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

## Check it still works

```powershell
python tests/test_pages.py         # runs every page in several states (about 2 minutes); should say "0 failure(s)"
node tests/browser_check.mjs       # with the app running: screenshots + layout check, all pages
python tests/test_ai_database.py   # Ask Kovela: proves the AI's database login is locked down
python tests/test_ai_redteam.py    # Ask Kovela: attacks the guard and the AI's login; all must be blocked
python tests/check_ai_eval_set.py  # Ask Kovela: proves the test questions' answers are right
python tests/test_ai_eval.py       # Ask Kovela: asks the AI all 46 test questions; prints its score and speed (slow)
python tests/test_ai_redteam.py --with-model   # also tries to trick the AI model itself
```

## Where things are

```
app.py                  starts the app: page setup, logo, styles, menu
client.toml             the client's name, opening hours, payment groups, stock targets
views/                  one file per dashboard page
helpers/                code shared by every page (menu, design, charts, filters, SQL)
helpers/ai/             Ask Kovela's engine: guard, safe runner, model, prompts, lookup, agent
ai/knowledge/           what Ask Kovela knows: table cards, glossary, worked examples, nicknames
db/ai_setup.sql         the AI's safe, branch-filtered views and the audit log
demo.ipynb              a workbench for trying Ask Kovela one question at a time
assets/                 the Kovela logo
.streamlit/             look-and-feel settings, and the (private) database password
tests/                  automated checks
tools/                  rebuild the logo, set up the AI's login, build the lookup index
docs/                   how it was built and how to build it again
```

## Working together

**Try it without installing anything:** on the repository's page, **Code → Codespaces → Create
codespace on main**. A ready-made sandbox (demo data, the AI models, everything) opens in your
browser after about 10 minutes the first time. See
[BUILD_GUIDE.md § 15.3](docs/BUILD_GUIDE.md#153-the-sandbox-github-codespaces).

The code lives in the private company repository
**[KovelaKe/kovela-analytics](https://github.com/KovelaKe/kovela-analytics)**. `.gitignore` keeps
passwords, real database backups and generated files out. To get a copy:
`git clone https://github.com/KovelaKe/kovela-analytics.git`, then follow "Run it" above. A
teammate can run their own copy, or open the sandbox above from any browser. See [BUILD_GUIDE.md § 15](docs/BUILD_GUIDE.md#15-working-as-a-team-the-repository-testing-from-anywhere-a-sandbox).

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
