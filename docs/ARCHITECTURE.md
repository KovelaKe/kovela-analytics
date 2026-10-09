# Architecture

How Kovela Analytics fits together: what runs where, how data flows, how it's kept safe, and how
logins and roles will work. It covers **today's system** and the **planned** additions (login,
Ask Kovela). The AI part is described in more detail in [ASK_KOVELA_PLAN.md](ASK_KOVELA_PLAN.md).

---

## 1. Today

```
Browser ──▶ STREAMLIT APP (app.py)
              ├─ menu (helpers/nav.py)
              └─ 8 dashboard pages (views/*.py)
                    fixed SQL + the chosen period and branch, passed as parameters
                    └──── login "postgres" (from .streamlit/secrets.toml) ────▶ POSTGRESQL
                                                                                raw.* (18 tables)
```

- Everything runs on one computer. The fonts are fetched from Google Fonts, and that's the only
  internet use.
- **No user login yet:** anyone who can open the address sees everything.
- The app connects as `postgres`, the database's all-powerful administrator account. It only ever
  runs our own read-only queries, but a dedicated read-only login is safer (section 4.3).

## 2. Planned: one private installation per client

Everything runs on **the client's own computer**, with no internet needed:

```
┌──────────────────────────── Client's computer (offline) ─────────────────────────────┐
│                                                                                       │
│  Browser ──▶  STREAMLIT APP (app.py)                                                  │
│               │                                                                       │
│               ├─ 1. LOGIN GATE ── checks username + password against app.users        │
│               │        └─ remembers who you are: role + allowed branches              │
│               │                                                                       │
│               ├─ 2. MENU (helpers/nav.py) ── shows the pages your role may open       │
│               │                                                                       │
│               ├─ 3. DASHBOARD PAGES (views/*.py)                                      │
│               │        fixed SQL + your allowed branches as parameters                │
│               │        └──────── dashboard login (read-only) ────┐                    │
│               │                                                   ▼                   │
│               └─ 4. ASK KOVELA (views/ask_kovela.py)        ┌─────────────────────┐   │
│                    a. look up context (RAG) ◀── knowledge   │     POSTGRESQL      │   │
│                    │     files: tables, glossary,           │                     │   │
│                    │     examples, nicknames                │  raw.*   all data   │   │
│                    b. ask the local model ──▶ OLLAMA        │  ai.*    safe views │   │
│                    │   (Qwen3 4B writes SQL;  (no internet) │          (filtered  │   │
│                    │    nomic-embed for lookup)             │          by branch) │   │
│                    c. GUARD checks the SQL                  │  app.users  logins  │   │
│                    d. run it ─── AI login (read-only) ─────▶│  app.ai_log audit   │   │
│                    e. model explains the numbers            └─────────────────────┘   │
│                    f. show answer + table + SQL; log it                               │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

### 2.1 The parts

| Part | What it does | Status |
|---|---|---|
| Browser | Shows the app; nothing is installed on the user's device | Built |
| Streamlit app (`app.py`, `helpers/`, `views/`) | Login gate, menu, pages, design | Pages built; login planned |
| PostgreSQL `raw` schema | The client's data: 18 tables (see [BUILD_GUIDE.md § 3](BUILD_GUIDE.md#3-the-database)) | Built (demo data) |
| PostgreSQL `ai` schema | Safe, read-only views for the AI, filtered by branch | Built |
| PostgreSQL `app` schema | `users` (logins, hashed passwords, roles) and `ai_log` (audit trail) | `ai_log` built; `users` planned |
| Ollama + models | Runs the AI offline: Qwen3 4B Instruct writes SQL; nomic-embed-text powers the lookup | Built |
| Knowledge files (`ai/knowledge/`) | Table cards, glossary, worked examples, nicknames | Built |

### 2.2 Database logins (least privilege: each part gets only what it needs)

| Login | Used by | Can do |
|---|---|---|
| `postgres` (administrator) | Set-up and maintenance only, by a person | Everything. Never used by the running app |
| `kovela_app` (built for the online demo by `tools/setup_online_db.py`; planned for client installs) | The dashboard pages and Ask Kovela's audit log (later, the login gate) | Read `raw`; read and write only `app.ai_log` (later also `app.users`). Can't change data, create tables or read the `ai` views (tested). 30-second limit per query. |
| `kovela_ai` (built) | Ask Kovela's queries only | Read the `ai` views, nothing else. Read-only, 5-second limit, branch-filtered |

### 2.3 Ask Kovela's two modes (built 9 Oct 2026)

| Mode | Where the model runs | What leaves the computer | Allowed on |
|---|---|---|---|
| **Private** | Ollama, on the client's own computer (as in the diagram above) | **Nothing** | Any data, including a real client's |
| **Fast** | Groq's cloud (a bigger model, answers in seconds) | The question, its worked examples and the result rows | **Only the fictional demo data**. The lock in `helpers/ai/modes.py` checks `client.toml demo = true`, the database's exact demo fingerprint and a key, before anything is sent. |

For a client installation, private mode is the only mode: their data fails the lock's fingerprint
check, so Fast can't be switched on even by mistake. The public demo website runs Fast mode only,
because it has no Ollama. Details: [GOING_ONLINE.md](GOING_ONLINE.md).

## 3. How a dashboard page works

1. `page_top()` draws the heading and pickers and works out the period and branches.
   With login: the branches come from the user's account, not just the picker.
2. The page runs its **fixed** SQL through `ask()`, passing the period and branches as parameters.
3. pandas does the calculations; the page draws the summary, number tiles, charts, lists and table.
4. Answers are cached for 10 minutes. Any click re-runs the page from the top.

## 4. Security

### 4.1 The dashboard can't be injected with SQL

Every query in the pages is **written by us in advance**. A user never types into a query; they
only choose from pickers. The choice is sent to the database **separately** from the query, as a
*parameter*:

```python
# The query text is fixed. :start, :end and :branch_ids are placeholders, not text to fill in.
WHERE = "sale_at::date BETWEEN :start AND :end AND branch_source_id = ANY(:branch_ids)"
conn.query(sql, params={"start": ..., "end": ..., "branch_ids": ["BR002"]})
```

The database receives the **query** and the **values** as two separate things, and it treats values
strictly as data, never as commands. Suppose someone tampered with the page and sent the branch value
`CBD'; DROP TABLE sales;--`. The database would just look for a branch with that strange name,
find none, and show nothing.

### 4.2 Text from the database can't run in the browser
Product, customer and supplier names are **escaped** (`html.escape`) before they're put into the
page, so a name containing code is shown as text and never run.

### 4.3 Secrets and access
- The database password lives only in `.streamlit/secrets.toml`, which is private and kept out of
  uploads by `.gitignore`.
- **Planned:** the app stops using `postgres` and gets its own `kovela_app` login, which can read
  the data but not change it (except its own `app` tables).

### 4.4 The AI
Ask Kovela is the only part that turns typed text into SQL, so it has its own layers of protection:
- a read-only login that only sees filtered safe views
- a SQL guard
- time and row limits
- no other tools
- an audit log
- red-team tests

See [ASK_KOVELA_PLAN.md § 5](ASK_KOVELA_PLAN.md#5-security-design).

## 5. Login and roles (planned)

### 5.1 Where accounts live
There are two options; the choice depends on how a client is installed:
- **Local accounts** (best for offline installs): an `app.users` table in the client's own database
  with **hashed passwords**. The real password is never stored, so even someone who reads the table
  can't log in. A small admin tool adds users and resets passwords.
- **Google or Microsoft accounts** through Streamlit's built-in `st.login`. This suits cloud hosting,
  but it needs internet.

### 5.2 The login flow

```
Open the app ──▶ not logged in? ──▶ Kovela login screen (username + password)
                                         │  wrong 5 times → locked for 15 minutes
                                         ▼
                        logged in: name, role and allowed branches remembered
                                         │  logged out after a period of inactivity
                                         ▼
                        menu + pages, limited to what the role allows
```

### 5.3 Roles

| Role | Can open | Sees |
|---|---|---|
| **Owner** | Every page; approves AI examples | All branches |
| **Branch manager** | Every page | Only their branch: the picker is locked, and branch comparison charts show only their branch |
| **Kovela admin** | Set-up, user management, audit log | Everything, for support |

### 5.4 How branch limits are enforced, in two layers
1. **The dashboard pages:** the list of allowed branches comes from the logged-in account, not from
   the picker. Every query uses that list as its parameter, including the "all branches" charts
   (`Filters.all_ids` becomes "all the branches *you* may see"). A Nakuru manager's queries
   physically ask only for Nakuru rows.
2. **Ask Kovela:** for each question, the app tells the database which branches are allowed
   (`kovela.branches`). The safe views then filter rows **inside the database**, so even a tricked
   AI can't see other branches.

### 5.5 Also
- A "Logged in as … · Log out" line in the sidebar.
- Logins (and failed attempts) recorded in the audit log.
- HTTPS (an encrypted connection) whenever the app is reachable over a network.
- Until accounts are set up on an installation, the app shows a clear warning that anyone with the
  address can see everything.

## 6. What's built and what's planned

| Area | Built | Planned |
|---|---|---|
| Dashboard pages | 9 pages (8 dashboard pages + Ask Kovela), tests, docs | — |
| Data | Demo database (`raw`) | Import step per client ([BUILD_GUIDE.md § 14](BUILD_GUIDE.md#14-setting-it-up-for-another-company)) |
| Security | Parameterised queries, escaped text, private secrets | `kovela_app` read-only login; login and roles; HTTPS when online |
| AI | Ask Kovela: the page, the agent, the lookup, the guard and the read-only login ([plan and results](ASK_KOVELA_PLAN.md)) | Login-based branch limits; more accuracy work |
| Offline | Everything except fonts | Fonts bundled into the app |

## 7. Is Streamlit right for production?

**For Kovela's set-up, yes.** Each client gets one private installation used by a handful of people
(the owner and branch managers), on their own computer or office network. That's what Streamlit is
built for, and it's used in production for internal data apps at many companies (it's owned by
Snowflake). It's not right for everything:

| Streamlit is fine for | Streamlit isn't built for |
|---|---|
| An owner and a few managers per pharmacy | Hundreds of people using it at the same time (each person's session runs Python on the server, and the whole page re-runs on every click) |
| Internal dashboards and an AI page | A public website or a customer-facing app |
| Building fast, entirely in Python | Pixel-perfect custom design. Our styling targets Streamlit's own page structure, so `requirements.txt` pins the version and `tests/browser_check.mjs` is re-run after any upgrade. |
| One AI question at a time per person | Many people asking the AI at the same moment: Ollama answers one at a time, so they'd queue |

**To run it properly in production:** the login (§ 5), HTTPS through a small web server in front
(e.g. Caddy), running it as a service that restarts by itself, backups of the database, pinned
versions, and the tests after every change.

**When to move on, and to what.** If Kovela becomes one shared cloud service for many pharmacies,
a phone app, or something with many people using it at once, the usual next step is a **FastAPI**
backend (Python, so the same code) with a **React** front end. That move is cheaper than it sounds,
because the parts that matter don't depend on Streamlit: the SQL, the stock maths
(`helpers/stock_model.py`) and the whole AI engine (`helpers/ai/`) would be reused as they are. Only
the pages in `views/` and the styling would be rewritten.
