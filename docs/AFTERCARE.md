# Aftercare: looking after a system once a business has it

*Can Kovela deliver a system to a business and walk away for good? No. This explains why, what
needs checking and how often, how to design for less care, and how aftercare becomes Kovela's
monthly income. Written October 2026; researched, with sources at the end.*

---

## 1. The short answer

A delivered system is like a car, not a table: it keeps working only if it's serviced.

- **Ordinary software** needs roughly **15-25% of its build cost every year** in maintenance.
- **AI systems need more**, because they depend on things that change outside anyone's control:
  models, data, laws, platforms and attackers. Google engineers called this the "hidden technical
  debt" of machine learning: such systems are **quick to build and expensive to maintain**
  (Sculley et al., 2015).
- So every Kovela system ships with **an aftercare plan**, and that plan is what the monthly fee pays for.

## 2. Why systems decay, even when nobody touches them

| What changes | Real example | If nobody looks | What Kovela does |
|---|---|---|---|
| **Models retire** | OpenAI and Anthropic publish retirement dates. After that date, the model stops answering. **Kovela's own case:** Groq shut down Qwen3-32B on 17 July 2026, and Llama 3.3 70B left its free plan in August 2026. Kovela found this while building Fast mode and switched to GPT-OSS-120B (`BUILD_LOG.md` § 10.2). | The system stops on a set date | Watch notices; test the replacement on the client's test set before switching |
| **Models change behaviour** | A Stanford/Berkeley study: GPT-4's accuracy at spotting prime numbers fell from **84% to 51%** between March and June 2023, under the same model name | Accuracy drops silently | Run the test set monthly; pin model versions. Local models (Ollama) don't change unless Kovela changes them. |
| **Security holes are found** | **Ollama "Bleeding Llama"** (CVE-2026-7482, severity 9.1/10): anyone could read the server's memory; about **300,000** servers were exposed. The fix came out in February 2026, but it wasn't labelled as a security fix, so many owners never upgraded. **n8n "Ni8mare"** (CVE-2026-21858, severity 10/10): full takeover without a password; fixed in 1.121.0; attackers used it. | Data stolen or the server taken over | Check security advisories weekly; patch critical holes within days; nothing reachable from the internet |
| **The client's business changes** | A new branch, new products, new staff, a new till system, renamed columns | Wrong numbers, failed imports, "I don't know" answers | Data checks on every import; update the knowledge (examples, nicknames); quarterly review |
| **Laws and platforms change** | **eTIMS:** from 1 January 2026, KRA checks declared income and expenses against eTIMS. **WhatsApp:** Meta banned general-purpose AI chatbots on its Business API from 15 January 2026, and WhatsApp prices in Kenya changed. | Non-compliance, blocked accounts, surprise costs | Monthly check on rules and prices; a contract clause for changes forced by law |
| **Everything underneath ages** | Python libraries, Streamlit, PostgreSQL (each major version is supported for 5 years), certificates, passwords, full disks | Crashes, expired certificates, broken installs | Pin versions; scheduled upgrades; monitor disk space, certificates and backups |
| **People change** | New staff don't know the rules; approvers start clicking "approve" without reading | Mistakes slip past the human check | Training at handover; track approval and override rates; spot checks |

## 3. The care schedule

| How often | What | How |
|---|---|---|
| **All the time** (automatic) | Is it up? Are imports arriving? Error alerts. Cost caps. Nightly encrypted backups. | Monitoring that alerts Kovela's phone |
| **Weekly** | Read flagged answers (👎) and the review queue. Check security advisories for Ollama, n8n, PostgreSQL and Python packages. | 30-60 minutes per client |
| **Monthly** | Run the test set to get an accuracy number. Apply patches. Usage and cost report. **Results report for the client (KES saved).** | Mostly scripted |
| **Quarterly** | Re-run the attack tests (red team). Compare models: is a better or cheaper one available? Restore a backup to prove it works. Review who has logins. Refresh the knowledge (new products, nicknames, examples). | About half a day per client |
| **Yearly** | Data-protection review (impact assessment). Major upgrades (PostgreSQL, Python). Disaster-recovery drill. Price and contract review. | About one day per client |
| **When something happens** | A model retirement notice, a critical security hole, the client changes a system, a new law | The change process in section 4 |

## 4. One rule: no change goes live without passing the tests

Every change (a new model, new examples, a patch, an upgrade) follows the same steps:

1. **Change a copy**, never the live system.
2. **Run the test sets and the attack tests.** Ask Kovela already has them: 46 main questions,
   22 secret questions and 125 attack checks.
3. **Release only if accuracy is at least as good as before and every attack is blocked.**
4. **Release to one client first** (a "canary"), then to the rest.
5. **Keep the previous version ready** to switch back instantly.

## 5. Designing for less care

- **Numbers come from the database**, never from the model's memory, so a drifting model can't invent figures.
- **Pin every version** (model, libraries), so nothing changes by surprise.
- **Local models don't retire.** An Ollama model stays exactly as it is until Kovela chooses to
  upgrade. (Ollama itself still needs security patches.)
- **Plain code where possible**, AI only where it's needed.
- **Nothing reachable from the internet**; signed updates with automatic rollback (the Kovela Box).
- **Nightly self-tests** and as few moving parts as possible.

The aim is less care, never zero care.

## 6. What this means for Ask Kovela today

| Part | Aftercare it needs |
|---|---|
| Model `qwen3:4b-instruct` via Ollama 0.35.1 | Keep Ollama patched (0.35.1 already includes the Bleeding Llama fix from 0.17.1). Never open port 11434 to the network. Run the test sets again before any model change. |
| Knowledge in `ai/knowledge/` (examples, glossary, nicknames, table cards) | Add new products, branches and nicknames when the business changes. Rebuild `ai/index.npz` with `python tools/build_ai_index.py`, which re-checks every example. |
| Review queue (👍/👎 on the page) | Weekly: turn good corrections into worked examples |
| Guard (sqlglot pinned at 26.33.0) | Upgrade only when the red-team test (125 checks) still passes |
| Database views (`db/ai_setup.sql`) | When tables change: apply it again and run `tests/test_ai_database.py` |
| Audit log (`app.ai_log`) | Read monthly; set how long entries are kept |

## 7. Selling aftercare (the monthly fee)

Aftercare is the recurring revenue in the blueprint's prices (`AI_BUSINESS_BLUEPRINT.md` § 11):

| Plan | Includes | Fits |
|---|---|---|
| **Care** | Monitoring, backups, security patches, a monthly health and results report | Single automations (KES 10,000-25,000 a month) |
| **Care + Improve** | Everything in Care, plus the monthly test-set run, small changes, knowledge updates and the weekly review queue | AI workers (KES 25,000-60,000 a month) |
| **Managed** | Everything in Care + Improve, plus a quarterly red team, model upgrades, guaranteed response times and a quarterly review meeting | Corporates (KES 100,000-300,000 a month) |

**Put these in the contract:**
- what's covered, and how fast Kovela responds
- the client's duties: tell Kovela before changing their till or accounting system, and keep approvers trained
- changes forced by a new law or platform rule, beyond small fixes, are quoted separately

**If a client stops paying:** don't leave an unmaintained AI running with access to their data.
Switch it to read-only or off (the kill switch), hand over the data and documents, and say this in
the contract from day one. An unpatched AI system is a liability for the client and a reputation
risk for Kovela.

## Sources

- [Sculley et al., "Hidden Technical Debt in Machine Learning Systems" (NeurIPS 2015)](https://papers.nips.cc/paper/5656-hidden-technical-debt-in-machine-learning-systems)
- [Annual software maintenance cost benchmarks (Edana)](https://edana.ch/en/2026/01/03/estimating-software-maintenance-costs-the-forgotten-key-to-total-cost-of-ownership/) · [Wavect benchmark](https://wavect.io/blog/software-maintenance-cost-benchmark-dach-saas.md) · [AI maintenance after go-live (Team400)](https://team400.ai/blog/2026-04-05-ai-maintenance-costs-after-go-live)
- [Chen, Zaharia & Zou, "How is ChatGPT's behavior changing over time?" (arXiv 2307.09009)](https://arxiv.org/abs/2307.09009)
- [Groq: Qwen3-32B shut down 17 July 2026; Llama left the free tier (Klymentiev, Sept 2026)](https://klymentiev.com/blog/groq-pricing) · [OpenAI deprecations](https://platform.openai.com/docs/deprecations) · [Anthropic model deprecations](https://docs.claude.com/en/docs/about-claude/model-deprecations) · [Anthropic deprecation commitments](https://www.anthropic.com/research/deprecation-commitments)
- [Bleeding Llama, CVE-2026-7482 (Cloud Security Alliance)](https://labs.cloudsecurityalliance.org/research/csa-research-note-ollama-bleeding-llama-cve-2026-7482-ai-inf) · [NYU Shanghai RITS summary](https://rits.shanghai.nyu.edu/ai/bleeding-llama-critical-unauthenticated-memory-leak-hits-300000-ollama-servers/) · [WZ-IT: self-hosted isn't automatically secure](https://wz-it.com/en/blog/bleeding-llama-ollama-cve-2026-7482-self-hosted-ai-hardening/)
- [n8n Ni8mare, CVE-2026-21858 (Australian Cyber Security Centre)](https://www.cyber.gov.au/about-us/view-all-content/alerts-and-advisories/critical-unauthenticated-remote-code-execution-vulnerability-in-n8n-workflow-automation-platform) · [Censys advisory](https://censys.com/advisory/cve-2026-21858)
- [KRA validation of returns against eTIMS from 1 January 2026 (BDO)](https://www.bdo-ea.com/en-gb/insights/kra-to-validate-income-and-expenses-declared-in-tax-returns-effective-1-january-2026) · [EY tax alert](https://taxnews.ey.com/news/2025-2471)
- [WhatsApp general-purpose chatbot ban (respond.io)](https://respond.io/blog/whatsapp-general-purpose-chatbots-ban) · [Gulf News](https://gulfnews.com/technology/no-more-chatgpt-and-perplexity-on-whatsapp-meta-bans-major-ai-chatbots-from-2026-1.500316016)
- [PostgreSQL versioning policy (5 years of support per major version)](https://www.postgresql.org/support/versioning/)
