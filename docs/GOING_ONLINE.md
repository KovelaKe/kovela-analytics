# Going online: a free public demo, and one package for private use

*How to let anyone try Kovela (the dashboard and Ask Kovela) from a link, and how the same software
runs privately for clients, so their data never leaves the building. Written 9 October 2026;
researched, with sources at the end. Free plans change often, so check the limits now and then.*

**Status (9 Oct 2026):**
- **Built and tested:** the Fast / Private switch, Route A (the free public demo) and Route C (the free link for private mode).
- **Left for you:** creating three free accounts, which need your own email and GitHub login (section 0).
- **Not built yet:** Route B (the Docker package).

How it was built, step by step, with every test result: [BUILD_LOG.md § 10](BUILD_LOG.md#10-going-online-the-fast--private-switch-build-journal-started-9-oct-2026).

---

## 0. Your steps

### Part A: the free public demo website (about 20 minutes, KES 0, no bank card)

1. **Get a Groq key** (for Fast mode).
   - Open https://console.groq.com/keys and sign up (a Google login is fine).
   - Press **Create API Key**, give it a name (e.g. `kovela-demo`), and copy the key. It starts with `gsk_`.
   - Keep it for step 3.
2. **Make the online database.**
   - Open https://neon.com and sign up (free, no card).
   - Create a project: name `kovela-demo`, PostgreSQL **18**, and the region closest to Kenya that's offered (e.g. Europe).
   - On the project's page, press **Connect** and copy the connection string. It starts with `postgresql://`.
3. **Fill the database.**
   - On this computer, open a terminal in the project folder and run:
     ```
     python tools/setup_online_db.py
     ```
   - It asks you to **copy** Neon's connection string (Neon: **Connect**, then **Copy**), come back and press **Enter**.
     You don't paste anything: it reads what you copied, and shows it with the password hidden.
   - Then the same for the Groq key: copy it and press **Enter**, or type `s` and press Enter to skip.
   - It takes a few minutes and ends with "Done". It has written a file: `.streamlit/secrets.online.toml`.
4. **Put the new code on GitHub.** Tell Claude "push it" (code is only pushed when you ask).
5. **Make the website.**
   - Open https://share.streamlit.io and press **Continue with GitHub**.
   - When GitHub asks, allow access to the **KovelaKe** organisation. This needs an admin of the organisation.
   - Press **Create app**, then deploy from GitHub: repository `KovelaKe/kovela-analytics`, branch `main`, main file `app.py`, and an address such as `kovela-demo`.
   - Open **Advanced settings**: choose **Python 3.11**. In **Secrets**, paste **everything** from `.streamlit/secrets.online.toml`.
   - Press **Deploy**. The first start takes about 5 minutes while it installs everything.
   - If the app says it's private, open its **Share** settings and make it **public**.
   - The first Ask Kovela question takes 1-2 minutes longer, once, while it prepares its lookup.

### Part B: show **private** mode to someone far away (KES 0)

With Ollama running, run:
```
python tools/share_private_demo.py
```
Copy the link it prints (`https://….trycloudflare.com`) and send it. Press **Ctrl+C** to close the
link, or it closes by itself after 2 hours (`--minutes 30` for shorter). It only works while this
computer is on, and it refuses to share anything except the fictional demo data.

### Part C (optional): Fast mode on this laptop too

Add these two lines to the end of `.streamlit/secrets.toml`, with your key:
```
[groq]
api_key = "gsk_..."
```
The **Fast / Private** switch then appears at the top of Ask Kovela.

## 1. Summary

- **The key idea is one switch** in [helpers/ai/llm.py](../helpers/ai/llm.py) that chooses the AI model:

  | Mode | Model | Speed | Does data leave? | Use |
  |---|---|---|---|---|
  | **Private** (default) | `qwen3:4b-instruct` via Ollama, as today | Slow on an ordinary computer; fast on a machine with a GPU | **Never** | Real clients, on their own machine or a Kovela Box |
  | **Fast** | GPT-OSS-120B on **Groq** (a cloud service that runs open models very fast) | A few seconds | Yes, to Groq | **Only** the public demo, which uses fictional data |

- **There are three routes** (sections 3-5):
  - **A. Zero-cost public demo:** Streamlit Community Cloud + Neon + Groq. **Costs KES 0, with no card. Recommended now.**
  - **B. One Docker package:** the dashboard, database and Ollama together. For clients, the Kovela Box and paid hosting.
  - **C. Private mode shown for free:** from your own computer through a temporary link.
- **Fast and private at the same time needs a GPU.** That is the Kovela Box (`KOVELA_BOX.md`). No free service offers it.

## 2. The model switch

| Part | Detail |
|---|---|
| **Where** (built) | [`helpers/ai/llm.py`](../helpers/ai/llm.py): `chat(..., mode="fast")` sends the conversation to Groq's OpenAI-style API; `mode="private"` uses Ollama as before. [`helpers/ai/modes.py`](../helpers/ai/modes.py) holds the lock. [`views/ask_kovela.py`](../views/ask_kovela.py) shows the **Fast / Private switch** next to the branch picker, but only when both modes can run. The guard, prompts and read-only login are the same in both modes. |
| **Settings** (built) | `client.toml` `[ai]`: `mode` (where the page starts), `fast_model`, `fast_url`, `fast_embed_model`. The Groq key goes in the private settings as `[groq] api_key` (never in the repository). |
| **Safety lock** (built) | Fast mode works only when **all three** are true: `client.toml` says `demo = true`; the database **is** the demo data (its 5 branches, 21,987 sales and 66,024 sale lines); and a key is set. Checked again just before anything is sent. A refused call sends nothing (tested). |
| **Fast model** | `openai/gpt-oss-120b` on Groq: OpenAI's open model (Apache 2.0), told to keep its "thinking" short (`reasoning_effort = "low"`). **Why this one:** the first choice, Qwen3-32B, was **retired by Groq on 17 July 2026**. Also, only the GPT-OSS models get Groq's **prompt caching**: Ask Kovela's long fixed instructions (about 3,700 tokens) are reused, and cached tokens don't count toward the free limits. Without that, one question (8,000-12,000 tokens) would break the free plan's 8,000 tokens a minute. `openai/gpt-oss-20b` has the same free limits and is faster, but less accurate. |
| **Backup** | Gemini Flash's free tier. Google may use free-tier data to improve its products and people may read it, which is acceptable only because the demo data is fictional. |
| **Self-check** | Off (`self_check = false`) for speed. Measured: the same accuracy on the 46 main questions, but one fewer right on the 22 secret ones (82% → 77%). In fast mode it would cost only a second or two, but it adds a model call to Groq's free allowance. The founders' choice. |
| **Groq vs Grok** | **Groq** (with a q) runs open models fast. **Grok** (with a k) is xAI's chatbot. They're unrelated, and this plan uses Groq. |

## 3. Route A: the zero-cost public demo (recommended now)

### 3.1 The parts

| Part | Free service | Free limits | Kovela's needs |
|---|---|---|---|
| Dashboard + Ask Kovela | **Streamlit Community Cloud** | 690 MB-2.7 GB of memory; sleeps after 12 hours unused; unlimited public apps (one private app) | One public app. The GitHub repository stays private. |
| Database | **Neon** (online PostgreSQL) | 0.5 GB storage, 100 compute-hours a month, sleeps when idle, no card | The demo database is **48 MB**. PostgreSQL 18 is supported (the same as local). |
| AI model | **Groq** | For GPT-OSS-120B (September 2026): 30 requests a minute, 1,000 a day, 8,000 tokens a minute, 200,000 tokens a day; no card | Each question uses 2-3 model calls. With the fixed instructions cached, a question should count roughly 2,000-3,000 tokens, so **very roughly 70-150 questions a day** (the daily token limit binds first). **Measure it after launch.** |
| Question lookup (finding similar worked examples) | **FastEmbed**, running inside the app | n/a (free library) | The same `nomic-embed-text` model, run on the CPU, because Ollama isn't available there |

### 3.2 What was built

| What | Where |
|---|---|
| The Fast switch, the lock, plain messages for "limit used up" | `helpers/ai/llm.py`, `helpers/ai/modes.py`, `helpers/ai/agent.py` |
| Passwords and keys read from the file on a computer, or from Streamlit Cloud's Secrets box | `helpers/keys.py` |
| The lookup without Ollama: FastEmbed, with its own index (`ai/index-fastembed.npz`), built by the page on the first visit | `helpers/ai/llm.py`, `helpers/ai/retrieve.py`, `tools/build_ai_index.py`, `views/ask_kovela.py` |
| The switch, wording for each mode, the Fast/Private tag on answers, and the owner's review list hidden on the public site | `views/ask_kovela.py`, `helpers/theme.py` |
| One command for the whole online database. It loads the data, sets up the AI login and creates a **limited website login** (`kovela_app`: read the data and write the audit log, nothing else), so the website never holds Neon's owner password. Then it writes the Secrets text. | `tools/setup_online_db.py` |
| Packages | `requirements.txt` (+ `httpx`, `fastembed`), `.gitignore` (every `secrets*.toml` except the example) |
| Tests | `tests/test_ai_modes.py` (new), `tests/test_pages.py` (4 new states) |

**Left out at first:** per-visitor limits. Groq's daily limit already acts as a hard stop. When it's
reached, the page says the fast model's free limit is used up and suggests trying later. Add limits
(for example 10 questions per visitor per hour) only if people abuse it.

### 3.3 One-time setup

See **section 0, Part A**.

### 3.4 Before launch

- [ ] **Once the Groq key exists:** run `tests/test_ai_eval.py` on the main and secret question sets in Fast mode. It must score at least as well as private mode (87% and 82%). (Fast mode can't be scored yet: there's no key. Its code was tested against a fake Groq-like server and against Ollama's own OpenAI-style API.)
- [x] Run `tests/test_ai_redteam.py --with-model`: every attack must still be blocked (results in BUILD_LOG § 10).
- [x] Run `tests/test_pages.py`. Then, after Part A: open the live link on a phone and a laptop.
- [x] A label on the page: in Fast mode the heading says *"Fast AI, in the cloud · demo data"*, and the footnote says what goes to Groq and that it's only allowed on fictional data.
- [x] A note: *"Every question is kept in the audit log, so don't type personal information."*
- [x] Secrets only in Streamlit's settings, never in the repository (`.gitignore` blocks every `secrets*.toml` except the example).

### 3.5 Risks

| Risk | What to do |
|---|---|
| The app goes over Streamlit's memory limit (the embedding model needs about 0.5 GB) | Switch to a smaller embedding model and rebuild the index |
| Groq's free limit is reached on a busy day | The page shows "AI unavailable"; add Gemini as a backup; add per-visitor limits |
| A free plan changes (it happened to Hugging Face and Oracle in 2026) | Route B is the fallback; check limits monthly (`AFTERCARE.md`) |
| The first visitor after a quiet day waits | Streamlit wakes in about a minute; Neon wakes in about a second |

## 4. Route B: one Docker package (for private use and paid hosting)

### 4.1 What's inside

One container that starts, in order:
1. **PostgreSQL**, which loads the demo data, or connects to the client's data
2. **Ollama** with `qwen3:4b-instruct` and `nomic-embed-text`
3. **the Kovela app**

Only the dashboard's port is open. Ollama runs inside the same container, so it's still "localhost",
and `llm.py`'s rule (Ollama on this machine only) still holds. Ollama is never exposed (see
"Bleeding Llama" in `AFTERCARE.md`). It needs about 5-6 GB of memory and 4-5 GB of disk.

**New files only:** a `Dockerfile` and a start script. The app code is the same as Route A (the switch
is shared). This is also the start of the Kovela Box software, which `KOVELA_BOX.md` § 5 already
plans as Docker containers.

### 4.2 Where it can run

| Where | Cost | Speed in Private mode | Notes |
|---|---|---|---|
| **The client's own computer or server** | Free for Kovela | Like a laptop: 30-60 s an answer | **Data never leaves the company.** The normal way to pilot with real data. |
| **Kovela Box** (with a GPU) | Hardware (`KOVELA_BOX.md` § 4) | About 1-2 s | Fast **and** private |
| **Hugging Face Spaces** | **About $9 a month** (PRO). Docker apps on Hugging Face are no longer free. | Slow: 2 CPUs, a minute or more | The easiest hosting. Sleeps after 48 hours unused. In a public Space the files are public, so the Space should contain only a short `Dockerfile` that pulls the code from the private GitHub repository with a build-time secret. |
| **Oracle Cloud free server** | Free (a bank card is needed to sign up) | Slow: 2 CPUs | Cut to **2 CPUs and 12 GB** in June 2026. Often "out of capacity". You run the Linux server yourself. Idle servers can be taken back. |

**The "Fast / Private" switch for visitors** appears wherever both modes can run: on a computer
with Ollama and a Groq key (built), or in a Route B package with a key. On the Route A website only
Fast can run (there's no Ollama there), so the page simply uses Fast and says so.

## 5. Route C: showing private mode for free (built)

`python tools/share_private_demo.py` does all of it (section 0, Part B):
- It refuses unless the data is the fictional demo (the same check as the lock).
- It starts the dashboard if it isn't running.
- The first time, it downloads Cloudflare's free `cloudflared` program into `tools/bin/` (kept out
  of git). No account is needed. On a slow line the download carries on from where it stopped.
- It opens a temporary **Cloudflare quick tunnel** to the dashboard's port only, **never Ollama's**
  (11434), and prints the link.
- It closes the link on Ctrl+C, or by itself after 2 hours.

**Tested on 9 Oct 2026:**
- The link opened the dashboard from the internet.
- Asking the link for Ollama's address got the dashboard's page, not Ollama.
- After the set time the link closed itself and stopped working.

## 6. Which route when

| Need | Route | Cost |
|---|---|---|
| A public demo that anyone can try | **A** | KES 0 |
| Showing the private AI to a prospect remotely | **C** | KES 0 |
| A pilot with a client's real data | **B** on the client's machine | Free for Kovela |
| Fast and private for a paying client | **B** on a Kovela Box | Hardware |
| A public demo that also shows Private mode | **B** on Hugging Face | About $9 a month |

## 7. Decisions still open

1. Visitor limits from day one, or only if needed? (Built without them; Groq's daily limit is the hard stop.)
2. The demo's name and address (for example `kovela-demo.streamlit.app`).
3. Design changes to Ask Kovela before launch (the founders' ideas).

## 8. Build order

1. ✅ The model switch and the safety lock, with tests (9 Oct 2026).
2. ✅ Route A's code and setup tool (9 Oct 2026). ⏳ The three accounts and the launch (section 0, Part A).
3. ✅ Route C (9 Oct 2026).
4. ⏳ Fast mode's accuracy, scored on the test questions once the Groq key exists.
5. ⏳ Route B, when a client pilot or the Kovela Box needs it.

## Sources

- [Streamlit Community Cloud: manage your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) · [Resource limits FAQ](https://discuss.streamlit.io/t/faq-this-app-has-gone-over-its-resource-limits/62973) · [Deploying Streamlit in 2026](https://livemy.app/blog/deploy-streamlit-app)
- [Neon pricing](https://neon.com/pricing) · [Neon: Postgres 18 generally available](https://neon.com/docs/changelog/2026-05-01)
- [Groq free tier limits](https://benchlm.ai/md/free-tier/groq.md) · [Groq pricing 2026](https://eesel.ai/blog/groq-pricing) · [Groq free tier, September 2026: GPT-OSS limits; Qwen3-32B shut down 17 July; Llama left the free tier (Klymentiev)](https://klymentiev.com/blog/groq-pricing)
- [Groq prompt caching (GPT-OSS models only; cached tokens don't count toward limits)](https://console.groq.com/docs/prompt-caching) · [Groq reasoning options](https://console.groq.com/docs/reasoning) · [Groq rate limits](https://console.groq.com/docs/rate-limits)
- [Gemini free tier limits and data use](https://tinkerllm.com/blog/gemini-api-free-tier-limits-rate-quotas/)
- [FastEmbed (supports nomic-embed-text-v1.5)](https://docs.langchain.com/oss/python/integrations/embeddings/fastembed)
- [Hugging Face Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview) · [Docker Spaces now marked as paid (HF forum)](https://discuss.huggingface.co/t/docker-sdk-now-marked-as-paid-when-creating-a-new-space/177580/5) · [Hugging Face pricing 2026](https://www.eesel.ai/en/blog/hugging-face-pricing) · [Ollama on a free HF CPU Space](https://huggingface.co/spaces/MisterAI/Docker_Ollama/blame/main/README.md)
- [Oracle free tier halved in June 2026](https://braindetox.kr/en/posts/oracle_always_free_tier_reduced_2026.html) · [InfoQ on Oracle free tier limits](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)
- [Ollama Cloud free tier (limits unpublished)](https://agentdeals.dev/vendor/ollama-cloud) · [Ollama Cloud free vs Pro](https://devtoolhub.com/ollama-cloud-free-vs-pro-limits-pricing-2026/)
- [Docker build-time secrets (`RUN --mount=type=secret`)](https://docs.docker.com/build/building/secrets/)
