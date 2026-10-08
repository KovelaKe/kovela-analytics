"""Ask Kovela: the private AI analyst.

The files in this folder, in the order a question passes through them:

    guard.py   checks any SQL the AI writes before it can run           (step 2, built)
    run.py     runs checked SQL on the AI's read-only, branch-filtered
               database login, with time and row limits                  (step 2, built)
    llm.py     talks to the local AI model through Ollama                 (step 4, planned)
    prompts.py the instructions given to the model                        (step 4, planned)
    agent.py   the loop that ties it all together                         (step 4, planned)
    retrieve.py the RAG lookup                                            (step 5, planned)

See docs/ASK_KOVELA_PLAN.md for the whole plan.
"""
