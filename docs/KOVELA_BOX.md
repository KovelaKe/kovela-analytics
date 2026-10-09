# The Kovela Box: private, fast AI for businesses that can't let data leave the building

*Architecture and business case, for the Kovela business plan. Researched October 2026; sources at the end.*

---

## 1. Summary

The **Kovela Box** is a small computer installed at the client's premises. It contains the client's
data, the Kovela dashboard and a private AI analyst ("Ask Kovela"). It answers staff questions in
about **1-3 seconds**, serves **dozens of staff at once**, and **no data ever leaves the building, not
even to Kovela**. The client plugs it in; Kovela keeps it updated without being able to see inside.

| Client requirement | How the Kovela Box meets it |
|---|---|
| Data never leaves the building | All processing on the box; no inbound connections; one allow-listed outbound address for signed updates, or fully offline updates by USB |
| Absolute privacy, even from Kovela | The client holds every key; Kovela has no access path; telemetry off by default and never contains data |
| Fast | A graphics card (GPU) and a high-throughput AI server (vLLM), with a fine-tuned model and reused prompts |
| Many users | "Continuous batching" serves many questions together; a queue gives everyone a fair turn |
| No work for the client | Pre-installed; plug in and connect the till system; updates, backups and self-tests run automatically |
| Accurate, no invented numbers | Numbers only come from the database; checked definitions, verified answers, a number check on every explanation, tests before every update |

## 2. Why this design: the law in Kenya

From the official text of the **Data Protection Act, 2019**:

- **Section 49(1):** "The processing of sensitive personal data out of Kenya shall only be effected
  upon obtaining consent of a data subject and on obtaining confirmation of appropriate safeguards."
  Health data (including what medicines a person buys) is sensitive personal data, so sending it
  abroad would need every customer's consent. Processing it on-site avoids the problem entirely.
- **Section 41:** controllers and processors must build in "data protection by design or by
  default", including "the pseudonymisation and encryption of personal data".
- **Section 46:** health data may only be processed by or under a health-care provider, or a person
  bound by professional secrecy.
- **Registration:** the health sector is in the ODPC's mandatory-registration category. Since 2025,
  health facilities must hold a data handler certificate (fees from KES 4,000 for small entities).

*(This is a business summary, not legal advice. Contracts should be reviewed by a Kenyan data-protection lawyer.)*

## 3. Architecture

```
 CLIENT'S BUILDING ─────────────────────────────────────────────────────────────────
  Staff (phones, laptops, tills) ──HTTPS on the shop network──┐
                                                               ▼
  ┌──────────────────────────────── KOVELA BOX ───────────────────────────────────┐
  │ Web server (HTTPS) → Login + roles → App (dashboard + Ask Kovela)              │
  │                                        │                                       │
  │                 Queue + per-user limits ┤                                       │
  │                                        ▼                                       │
  │   AI server (GPU): fine-tuned model, many users at once, cached prompts        │
  │                                        │ SQL                                   │
  │   Guard → read-only AI login → PostgreSQL (safe views, verified answers,       │
  │                                           audit log)                           │
  │   Connector: copies new data from the till / ERP system every few minutes      │
  │   Encrypted disks · nightly encrypted backups to the client's own drive        │
  │   Self-tests every night (attack tests + accuracy tests)                        │
  └─────────────────────────────────────────────────────────────────────────────────┘
        │ outbound only, one allowed address: signed updates (or USB, fully offline)
 ───────┼────────────────────────────────────────────────────────────────────────────
        ▼
  KOVELA: builds and signs updates, trains models on DEMO data only. Has no way in.
```

## 4. Hardware

| Size | For | Example hardware | Answer time | Approx. cost (before import/VAT) |
|---|---|---|---|---|
| **Small** | One pharmacy or shop, up to ~10 staff | Mac mini M4 Pro, or a small PC with an RTX 4060 Ti 16 GB | ~3-6 s (Mac), ~1-3 s (GPU) | $1,200-2,000 |
| **Medium** | A chain's head office, up to ~50 staff | Workstation with an RTX 5090 (32 GB) or RTX 4090, 64 GB RAM, two mirrored SSDs | ~1-2 s | $3,500-5,000 |
| **Large** | Hospital or large chain, 100+ staff | Server with NVIDIA L4 cards (24 GB, 72 W, built for 24/7), or an NVIDIA DGX Spark (128 GB) | ~1-2 s | $5,000-30,000 |

Every box also gets a **UPS** (power cuts) and mirrored disks.

**Where the speed comes from (published measurements):**
- An 8-billion-parameter model on an RTX 4090 with vLLM writes about **112 tokens per second for one
  user**, and about **2,700 tokens per second in total with 300 users at once**. One Ask Kovela answer
  is about 100 tokens, so it takes roughly one second.
- For comparison: a Mac mini M4 writes about 17 tokens per second, an M4 Pro about 43, and the
  laptop Kovela was built on about 5.

The exact numbers for our model and workload are measured on each box size before it is sold.

## 5. Software on the box

| Part | Choice | Why |
|---|---|---|
| Operating system | Ubuntu Server LTS | Stable, long-term support |
| Disk encryption | LUKS2 + TPM2 chip (`systemd-cryptenroll`) | Unreadable if stolen, yet restarts unattended after a power cut; the client keeps the recovery key |
| Packaging | Docker containers | Every part versioned and replaceable |
| AI server | **vLLM** | Continuous batching and PagedAttention: 2-4x the throughput of naive serving, up to 24x under heavy load. Automatic prefix caching (the shared start of every prompt is computed once). Structured outputs (the model must fill an exact format). Ollama, used during development, handles about 4 requests at once by default and queues the rest. |
| Database | PostgreSQL + connection pooler | Already used by Kovela |
| App | API (FastAPI) + web interface | The current Streamlit interface first; a React interface later |
| Queue and limits | Redis | Fair turns; no single user can hog the AI |
| Login | Local accounts or Keycloak, with roles | Owner, branch manager, pharmacist, cashier; branch limits and customer-name tiers |
| Updates | Mender (signed packages, A/B install, automatic rollback) | A failed update can't break the box; also installs from USB with no internet |
| Connector | One per till / ERP system | Copies the client's data into Kovela's tables |

## 6. Privacy, even from Kovela ("zero access")

1. **No way in.** The box accepts no connections from the internet. Its firewall allows one outbound
   address (the update server), or none at all when updates come by USB.
2. **Signed updates only.** The box installs only packages signed by Kovela (Mender signing, following
   the principles of The Update Framework, TUF).
3. **No data in telemetry.** Health reporting (disk use, version, error counts) is off by default.
   When switched on, it never contains questions, SQL or data, and the client can read what is sent.
4. **Support only when invited:** a session started by the client, time-limited and logged.
5. **The client holds every key:** disk encryption, backups and the administrator password.
6. **Models are trained on demo data only.** Fine-tuning happens at Kovela on demo or synthetic data.
   No client data is ever used.
7. **Provable:** firewall logs and an annual third-party check. "We can't see your data" is something the client can verify, not just a promise.

## 7. Accuracy without invented answers

No AI is 100% accurate, so the system is designed so that it **can't present a made-up number**:

| Safeguard | Status in Kovela |
|---|---|
| Numbers come only from the database: the AI writes a query and never answers from memory | Built |
| A **semantic layer** (friendly views + business definitions). A 2026 study found it raised accuracy by 17-23 points and almost eliminated hallucinations. | Built |
| A **verified answers library**: approved question-to-query pairs, answered identically every time (the approach behind Snowflake Cortex Analyst's 90%+ accuracy) | Partly built (worked examples + owner review) |
| A **fine-tuned SQL model** (QLoRA). A 7B open model trained this way scores 68.9% on the hard public BIRD benchmark, matching 70B models; a narrow domain scores higher. | Planned |
| **Exact answer format** (structured outputs) | To add |
| **Number check**: every number in the written explanation must appear in the result table, or a plain template sentence is shown instead | To add |
| **"I'm not sure"** instead of guessing when a question matches nothing known | Partly built |
| **Accuracy gate**: two test-question sets and an attack test run before every update; release only above target with 100% of attacks blocked | Tests built; automation to add |
| The query and the numbers table are always shown beside the explanation | Built |

**Measured today** (laptop, general-purpose 4B model): **87%** on the main test set and **82%** on a
secret test set never used during tuning, with **125 of 125** attack checks blocked.

## 8. Speed and scale

| Lever | Effect |
|---|---|
| GPU + vLLM | ~1-2 s per answer; dozens of users at once on the Medium box (to be measured) |
| Fine-tuning | Shorter instructions and possibly a smaller model: less work per question |
| No self-check step | Measured: about half the time; the same accuracy on the 46 main questions, but one fewer right on the 22 secret ones (82% → 77%) |
| Answer cache | Repeated questions answered instantly until the data changes |
| Streaming display | The answer appears word by word; waits feel short |

## 9. No work for the client

1. Kovela prepares the box (system, model, connector), delivers it and plugs it in.
2. A short setup wizard: connect the till system and add staff accounts.
3. After that it runs itself: data sync every few minutes, nightly encrypted backups, nightly
   self-tests, signed updates with automatic rollback, and services that restart themselves.

## 10. Business model for the box

- The hardware is **sold or leased**, plus a **monthly subscription** for updates, improvements and support.
- A **setup fee** covers the connector to the client's till or ERP system.
- The box is the **premium, privacy-first tier**. Clients who accept data-minimised cloud processing
  (see `BUSINESS_STRATEGY.md`) can start without hardware.

## 11. Roadmap from today

1. API layer + vLLM + queue + login and roles
2. Number check, verified-answers library, structured outputs
3. Fine-tune on demo data (QLoRA via Unsloth, exported for vLLM and Ollama)
4. Box image: encryption, firewall, signed updates (Mender), backups, self-tests
5. First till/ERP connector
6. Pilot in one real pharmacy chain, measuring speed and accuracy on its data

## 12. Risks

| Risk | Mitigation |
|---|---|
| Hardware cost for small clients | Lease the box; offer the cloud tier first; the Small box uses a Mac mini |
| Power cuts and unstable internet | UPS; the box works offline; sync catches up |
| Each client's till system is different | Start with common systems and spreadsheet exports; build reusable connectors |
| Model accuracy on real data | Pilot measurement, verified answers, human approval for any action |
| Hardware failure | Mirrored disks, nightly encrypted backups, a replacement box restored from backup |

## 13. Lessons from PewDiePie's home AI lab

PewDiePie (Felix Kjellberg) built one of the best-known private AI setups of 2025-2026. It's the
same idea as the Kovela Box, powerful AI on hardware you own with no data leaving, at hobby scale.

### 13.1 What he built

| Part | What it is |
|---|---|
| **Hardware** | 10 GPUs: 2 RTX 4000 Ada cards plus 8 modified RTX 4090s with 48 GB each, about 256 GB of GPU memory in total |
| **ChatOS** | His own chat interface for local models, with web search, voice, memory and RAG (looking things up in documents) |
| **The Council** | 8 copies of gpt-oss-20b, each with a different personality and its own GPU. They answered, debated and voted for the best answer, and weak members were removed. **It failed:** the models started voting to protect each other instead of choosing the best answer. |
| **The Swarm** | Replaced the council: 64 small, fast models (Qwen2.5-3B) working in parallel for speed and breadth, partly to collect data for training his own model |
| **Odysseus** (released 31 May 2026) | A free, open-source, self-hosted AI workspace with about **92,000 GitHub stars** (30,000 in its first three days). Features: chat and agents (tools, MCP, files, shell, memory); a **Cookbook** that recommends models for your hardware; **Deep Research** (multi-step web research with a report); **Compare** (blind side-by-side model tests); documents with AI edits; email triage; notes, tasks and calendar; and two-step login. It works with Ollama, llama.cpp, vLLM or cloud APIs, installs with Docker Compose, and sends no telemetry. **No official hardware requirements:** roughly, 8 GB of GPU memory runs a 7-8B model and 16 GB a 13-14B model. Its security advice: keep login switched on and never expose model ports. Licence: **AGPL-3.0**. |
| **Ajax** (announced about 1 October 2026) | His own model: **Qwen3.5-9B fine-tuned** as an always-on agent for Odysseus (web search, browsing, email, calendar, to-dos). He reports about 90% task completion, not independently checked. Refusals were reduced with the open-source Heretic tool ("uncensored", with limits on harmful requests kept). Part of the training data was **reasoning copied from an OpenAI model** (distillation); **OpenAI banned his account twice**, once citing distillation. As of 2 October the weights weren't downloadable yet, and no licence, benchmarks or hardware needs were published. |

### 13.2 What it teaches

1. **Private AI on owned hardware is practical.** It's real-world proof for the Kovela Box idea.
2. **Voting helps, but models judging models can be gamed.** Research supports voting
   (self-consistency: ask several times and take the most common answer; Wang et al., 2022). The
   vote should be on something **checkable**, not on opinions. Kovela's own tests show a model
   reviewing its own result helps only a little: the self-check step corrected none of the 46 main
   test answers and one of the 22 secret ones.
3. **Many small models in parallel give speed on simple jobs.** Save the big model for hard ones (routing).
4. **Collecting good examples is the road to your own model** (distillation and fine-tuning).
5. **Choose models by blind comparison.** Kovela's bake-off does this with measured numbers.
6. **A small model, fine-tuned for one job, can be a strong agent** (Ajax: 9B, built for one workspace).
   That's the plan for Ask Kovela's own model (`ASK_KOVELA_PLAN.md` § 14.3).
7. **Distil only from models whose licence allows it.** Copying a closed model's outputs to train
   your own breaks its terms (OpenAI banned him for it). Kovela uses open-weight teachers (for
   example Qwen models under Apache 2.0, after checking each licence) or its own verified examples.
8. **Business systems need more guardrails, not fewer.** Ajax removes refusals for a personal
   assistant. A client's AI must do the opposite: narrow scope, read-only, approvals.

### 13.3 How Kovela would use these ideas (ideas, not built)

| Idea | How it would work in Kovela | Worth it? |
|---|---|---|
| **A council that votes on results** | For important questions: write three different queries (two models, or different examples), run all three through the guard (read-only and cheap), and compare **the numbers returned**. If two of three agree, answer and say so. If all differ, say "I'm not sure" and offer options. A vote on database results can't collude. | Only if it raises the test score. It costs about three times the model time, so use it for a "Double-check" button or low-confidence answers. |
| **A swarm to make training data** | Bigger models (on free GPUs) write thousands of question-and-SQL pairs for the demo views. Keep only pairs that pass the guard and return the right result, then fine-tune the small model on them (`ASK_KOVELA_PLAN.md` § 14.3). | **Yes.** The most promising route to a faster, more accurate small model. |
| **Compare mode** | A blind page where the owner picks the better of two answers; the picks feed the test set | Later |
| **A workspace on the Box** | Chat, documents and Ask Kovela on one private box, like Odysseus | Later. **Odysseus is AGPL-3.0:** if Kovela modifies it and offers it to clients over a network, Kovela must give those users the modified source code. Either use it unmodified as a separate part, or build Kovela's own. Get legal advice before shipping it. It's also built as a **personal** workspace: no branch limits, roles or guarded SQL, which is what clients need from Ask Kovela. |
| **Odysseus for the founders** | Use it as-is, internally: Deep Research for market research, email triage, notes | **Yes, now**, on a machine with enough memory. The current laptop (7.7 GB) would only run small models slowly. Keep login on and never expose it to the internet. |
| **Hardware** | Don't copy the scale. Ten GPUs serve one power user's experiments; a client box needs one or two (§ 4). | n/a |

## Sources

- [Kenya Data Protection Act 2019 (official ODPC PDF)](https://www.odpc.go.ke/wp-content/uploads/2024/02/TheDataProtectionAct__No24of2019.pdf)
- [ODPC registration thresholds and fees (Bowmans)](https://bowmanslaw.com/insights/kenya-snapshot-analysis-of-the-data-protection-regulations-the-next-stage-in-data-protection-compliance-in-kenya/) · [Healthcare data handler requirements (Clyde & Co)](https://www.clydeco.com/zh/insights/2025/01/critical-update-for-healthcare-providers-in-kenya)
- [vLLM and PagedAttention, Kwon et al. 2023 (summary)](https://learnopencv.com/vllm-deploy-llms-at-scale-paged-attention/) · [vLLM production deployment](https://introl.com/blog/vllm-production-deployment-inference-serving-architecture)
- [vLLM automatic prefix caching](https://docs.vllm.ai/en/stable/design/v1/prefix_caching.html) · [vLLM structured outputs](https://docs.vllm.ai/en/v0.10.2/features/structured_outputs.html) · [vLLM speculative decoding](https://docs.vllm.ai/en/latest/features/speculative_decoding/index.html)
- [SGLang RadixAttention](https://www.generalcompute.com/blog/sglang-and-radix-attention) · [How Ollama handles parallel requests](https://www.glukhov.org/llm-performance/ollama/how-ollama-handles-parallel-requests/)
- [vLLM + Llama 3.1 8B on RTX 4090](https://markaicode.com/benchmarks/vllm-llama-31-rtx-4090-throughput-benchmark/) · [Dual RTX 4090 vLLM benchmark](https://www.databasemart.com/blog/vllm-gpu-benchmark-dual-rtx4090) · [Mac mini M4, Llama 3.1 8B](https://willitrunai.com/can-run/llama-3.1-8b-on-m4-mini-64gb)
- [NVIDIA L4](https://www.nvidia.com/en-us/data-center/l4/) · [RTX 5090](https://www.pcgamesn.com/nvidia/geforce-rtx-5090-release-date-price-specs-benchmarks) · [NVIDIA DGX Spark](https://www.nvidia.com/en-us/products/workstations/dgx-spark/) · [DGX Spark pricing](https://pi3g.com/nvidia-dgx-spark-price/)
- [Semantic layers and LLM hallucination, paired benchmark (arXiv 2026)](https://arxiv.org/pdf/2604.25149) · [dbt: semantic layer as the data interface for LLMs](https://www.getdbt.com/blog/semantic-layer-as-the-data-interface-for-llms)
- [Snowflake Cortex Analyst verified query repository](https://docs.snowflake.com/LIMITEDACCESS/snowflake-cortex/cortex-analyst-vqr) · [Cortex Analyst behind the scenes](https://www.snowflake.com/en/blog/engineering/snowflake-cortex-analyst-behind-the-scenes/)
- [Arctic-Text2SQL-R1 (arXiv 2505.20315)](https://arxiv.org/abs/2505.20315) · [QLoRA (arXiv 2305.14314)](https://arxiv.org/abs/2305.14314) · [Unsloth fine-tuning](https://unsloth.ai/docs/models/qwen3.5/fine-tune)
- [systemd-cryptenroll (TPM2 + LUKS)](https://manpages.ubuntu.com/manpages/noble/man1/systemd-cryptenroll.1.html)
- [Mender standalone (offline) updates](https://docs.mender.io/artifact-creation/standalone-deployment) · [Mender](https://github.com/mendersoftware/mender) · [The Update Framework](https://blogs.vmware.com/opensource/2020/09/10/tuf-enhancing-software-update-security/)
- PewDiePie's lab (§ 13): [Tom's Hardware](https://www.tomshardware.com/tech-industry/artificial-intelligence/pewdiepie-goes-all-in-on-self-hosting-ai-using-modded-gpus-with-plans-to-build-own-model-soon-youtuber-pits-multiple-sentient-chatbots-against-each-other-to-find-the-best-answers) · [Dexerto: the council](https://www.dexerto.com/entertainment/pewdiepie-builds-his-own-ai-chat-ui-with-a-council-of-bots-that-vote-on-answers-3278189/) · [Council, collusion and the Swarm (ModelFit)](https://modelfit.io/blog/pewdiepie-odysseus-local-ai/) · [Odysseus release (Let's Data Science)](https://letsdatascience.com/news/pewdiepie-releases-open-source-odysseus-ai-workspace-ccad3aef) · [Odysseus review (ChatForest)](https://chatforest.com/reviews/odysseus-pewdiepie-self-hosted-ai-workspace-review-2026/) · [Odysseus on GitHub](https://github.com/odysseus-dev/odysseus) · [Hardware guidance (9bench)](https://9bench.com/articles/can-my-pc-run-pewdiepie-odysseus-2026/)
- Ajax: [tbreak](https://tbreak.com/pewdiepie-ajax-ai-model-local-pcs/) · [Post-Cutoff](http://postcutoff.com/e/2026-10-01-pewdiepie-ajax-openai-distillation-ban/) · [Gadget Review](https://www.gadgetreview.com/pewdiepie-says-openai-banned-him-twice-while-he-built-ajax-his-own-local-ai-model) · [Interesting Engineering](https://interestingengineering.com/ai-robotics/pewdiepie-ajax-ai-model-local-pc-openai-ban)
- [Self-consistency, Wang et al. 2022 (arXiv 2203.11171)](https://arxiv.org/abs/2203.11171)
