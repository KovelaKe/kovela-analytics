"""Ask Kovela: the AI analyst (page 9).

The files in this folder, roughly in the order a question passes through them:

    modes.py    the two modes, Fast (a cloud model, demo data only) and Private (this computer),
                and the lock that keeps a real client's data off the cloud
    retrieve.py the RAG lookup: similar worked examples, and the real names the question mentions
    prompts.py  the instructions given to the model
    llm.py      talks to the model: Ollama on this computer (private), or Groq (fast)
    guard.py    checks any SQL the AI writes before it can run
    run.py      runs checked SQL on the AI's read-only, branch-filtered database login, with time
                and row limits
    agent.py    the loop that ties it all together, and the audit log

See docs/ASK_KOVELA_PLAN.md for the whole plan, and docs/GOING_ONLINE.md for the two modes.
"""
