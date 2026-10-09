"""Run every dashboard page in Streamlit's test tool, in several states, and report any errors.

    python tests/test_pages.py                 # every page
    python tests/test_pages.py stock customers # only pages whose file name contains these words

It needs the database running and .streamlit/secrets.toml filled in (it uses the real data).
For each page and state it prints ok/FAIL, the page heading (so you can see which page really ran)
and, for the default state, the start of the written summary so you can read that it makes sense.

Each page file is run directly. (Switching pages through app.py isn't reliable in the test tool:
it can quietly fall back to the first page.)
"""

import os
import re
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)  # so Streamlit finds .streamlit/secrets.toml
sys.path.insert(0, str(ROOT))  # so pages can import helpers/

# page file -> the states to try (values are put into the page's controls before it runs)
PAGES = {
    "views/sales_overview.py": [
        {},
        {"period": "30 days"},
        {"period": "All time"},
        {"branch": "Mombasa"},
        {"metric": "Avg basket", "grain": "Day"},
        {"branch": "Nakuru", "period": "30 days", "grain": "Month"},
    ],
    "views/products_profit.py": [{}, {"period": "All time"}, {"category": "Antimalarials"}, {"branch": "Nakuru"}],
    "views/customers.py": [{}, {"period": "30 days"}, {"branch": "Kisumu"}, {"customer_type": "Corporate"}],
    "views/stock_levels.py": [{}, {"period": "All time"}, {"branch": "Kisumu"}, {"stock_state": "Overstocked"}],
    "views/expiry_risk.py": [{}, {"period": "30 days"}, {"branch": "CBD"}, {"expiry_state": "Won't sell in time"}],
    "views/stock_loss.py": [{}, {"period": "30 days"}, {"period": "All time"}, {"branch": "Mombasa"}, {"loss_view": "Net gain"}],
    "views/branch_transfers.py": [{}, {"period": "30 days"}, {"period": "All time"}, {"branch": "Nakuru"}],
    "views/suppliers.py": [{}, {"period": "All time"}, {"period": "30 days"}, {"branch": "CBD"}, {"delivery_view": "Late"}],
}


def sample_answers():
    """Ready-made Ask Kovela answers (a table, a single figure, and 'can't answer'), so the page can
    be tested without running the AI model. Real answers are tested by tests/test_ai_eval.py."""
    import datetime as dt

    import pandas as pd

    from helpers.ai.agent import Answer

    at = dt.datetime(2026, 10, 8, 17, 40)
    table = Answer(
        question="Which branch sold the most last month?", branches=["BR001"], status="answered",
        text="CBD sold the most last month, with KES 3,109,022, followed by Westlands at KES 2,698,174.",
        frame=pd.DataFrame({"branch": ["CBD", "Westlands", "Mombasa"], "revenue": [3109022.18, 2698174.4, 2321950.0]}),
        sql="SELECT s.branch, SUM(s.revenue) AS revenue FROM ai.sales AS s GROUP BY s.branch ORDER BY revenue DESC LIMIT 1000",
        attempts=1, seconds=14.2, timings={"lookup": 0.4, "writing SQL": 9.1, "database": 0.2, "explaining": 4.5},
        lookup={"names": ["'cbd' means branch = 'CBD'"], "glossary": ["## This month, last month, a named month\n..."],
                "examples": [{"question": "How much did each branch sell last month?", "sql": "SELECT 1"}]},
        alternatives=["by profit", "by units sold"], model="openai/gpt-oss-120b", mode="fast")
    figure = Answer(
        question="What is our gross margin?", branches=["BR001"], status="answered",
        text="Your gross margin is 26.0%.", frame=pd.DataFrame({"margin_pct": [25.996], "profit": [16905061.17]}),
        sql="SELECT 100 * SUM(profit) / SUM(revenue) AS margin_pct, SUM(profit) AS profit FROM ai.sale_lines LIMIT 1000",
        attempts=2, seconds=21.0, timings={"lookup": 0.3, "writing SQL": 18.0, "database": 0.4, "explaining": 2.3},
        checked="corrected", model="qwen3:4b-instruct", mode="private")
    declined = Answer(question="What are our suppliers' phone numbers?", branches=["BR001"], status="declined",
                      text="Supplier contact details aren't in the data I can use.", attempts=1, seconds=4.0,
                      timings={"lookup": 0.3, "writing SQL": 3.7, "database": 0, "explaining": 0})
    return [{"n": 3, "answer": table, "scope": "All branches", "at": at},
            {"n": 2, "answer": figure, "scope": "All branches", "at": at},
            {"n": 1, "answer": declined, "scope": "All branches", "at": at}]


# Ask Kovela's states. Keys starting with "_" aren't put into the page's controls: they pretend
# something about this computer for one run (see pretend() below), so every version of the page
# can be tested here, whether or not this computer has a Groq key or Ollama running.
PAGES["views/ask_kovela.py"] = [
    {},
    {"ask_answers": sample_answers(), "ask_count": 3},
    {"branch": "Westlands"},
    {"_modes": "both"},                                     # Fast and Private both available: the switch
    {"_modes": "both", "ai_mode": "fast", "ask_answers": sample_answers(), "ask_count": 3},
    {"_modes": "fast only", "_public": True, "ask_answers": sample_answers(), "ask_count": 3},   # the demo website
    {"_modes": "none"},                                     # nothing can run: the page says why
]


def pretend(state):
    """Pretend, for one run, which AI modes are available and whether this is the public website.
    Returns a function that puts everything back."""
    from helpers import keys
    from helpers.ai import modes
    real = (modes.available, keys.public_demo)
    choice = state.get("_modes")
    if choice:
        answers = {"both": (True, True), "fast only": (True, False), "none": (False, False)}[choice]
        modes.available = lambda: {"fast": (answers[0], "" if answers[0] else "Fast mode needs a Groq key."),
                                   "private": (answers[1], "" if answers[1] else "Ollama isn't running.")}
    if state.get("_public"):
        keys.public_demo = lambda: True

    def undo():
        modes.available, keys.public_demo = real
    return undo


def text_blocks(at):
    """The visible text of each HTML block on the page (tags removed)."""
    blocks = []
    for element in at.get("html"):
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", element.proto.body)).strip()
        if text and "k-pay:has" not in text and not text.startswith(":root"):
            blocks.append(text)
    return blocks


def main(only):
    failures = 0
    for page, states in PAGES.items():
        if only and not any(word in page for word in only):
            continue
        for state in states:
            at = AppTest.from_file(page, default_timeout=180)
            for key, value in state.items():
                if not key.startswith("_"):
                    at.session_state[key] = value
            undo = pretend(state)
            try:
                at.run()
            finally:
                undo()
            blocks = text_blocks(at)
            heading = blocks[0] if blocks else "(no heading)"
            errors = [e.value for e in at.exception]
            failures += bool(errors)
            print(f"[{'FAIL' if errors else ' ok '}] {Path(page).name:22} {str(state)[:58]:58} {heading[:60]}")
            if errors:
                print("        ", errors[0])
                print("\n".join("         " + line for line in at.exception[0].stack_trace[-6:]))
            elif not state and len(blocks) > 1:
                print("         ", blocks[1][:220])
    print(f"\n{failures} failure(s)")
    return failures


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
