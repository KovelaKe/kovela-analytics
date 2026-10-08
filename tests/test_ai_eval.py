"""Score the Ask Kovela agent on the test questions: how often is it right, and how fast?

    python tests/test_ai_eval.py                              every question, settings from client.toml
    python tests/test_ai_eval.py --knowledge none             no lookup at all (step 4's starting point)
    python tests/test_ai_eval.py --knowledge examples,glossary   only some lookup parts
    python tests/test_ai_eval.py --model llama3.2             another model (the bake-off)
    python tests/test_ai_eval.py --only s01,p03 --explain     a few questions, with explanations

This is how every change to Ask Kovela is measured (a better prompt, more worked examples, another
model): run it before and after, and compare the score. It needs Ollama running. It takes a while
on a laptop (roughly 15-60 seconds a question), so run it in its own terminal.

HOW AN ANSWER IS MARKED (the agent's result table against tests/ai_eval_questions.jsonl)
    number   a number in the first row matches the expected one (within 0.5%). A share written as a
             fraction (0.4556 for 45.56%) also counts. An empty answer counts as 0.
    label    the expected name is in the first row (a month may be written as 2026-07, a date in
             July 2026, or "July 2026")
    ranking  one column lists the expected names, in the same order
    The numbers are what's marked, not the wording of the explanation.

Each run is saved in tests/eval_runs/ (not shared in the repository), so runs can be compared.
"""

import argparse
import datetime as dt
import json
import math
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))      # so "helpers" can be imported when run from anywhere

from helpers import client                 # noqa: E402
from helpers.ai import llm, prompts         # noqa: E402
from helpers.ai.agent import ask            # noqa: E402

QUESTIONS = ROOT / "tests" / "ai_eval_questions.jsonl"
RUNS = ROOT / "tests" / "eval_runs"
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]


# ---------------------------------------------------------------------------------------
# Marking
# ---------------------------------------------------------------------------------------

def numbers(row):
    """Every number in a row of the result."""
    found = []
    for v in row:
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, (int, float, Decimal)) and not (isinstance(v, float) and math.isnan(v)):
            found.append(float(v))
    return found


def close(value, expected):
    if expected == 0:
        return abs(value) < 0.005
    return abs(value - expected) <= max(0.005 * abs(expected), 0.01)


def same_label(value, expected):
    """Does one cell of the result say the expected name (or month)?"""
    if value is None:
        return False
    expected_text = str(expected).strip().lower()
    if len(expected_text) == 7 and expected_text[4] == "-" and expected_text.replace("-", "").isdigit():
        year, month = int(expected_text[:4]), int(expected_text[5:])          # a month like 2026-07
        if isinstance(value, (dt.date, dt.datetime, pd.Timestamp)):
            return value.year == year and value.month == month
        text = str(value).strip().lower()
        name = MONTHS[month - 1]
        return text.startswith(expected_text) or ((name in text or name[:3] in text.split()) and str(year) in text)
    return str(value).strip().lower() == expected_text


def mark(q, answer):
    """True if the agent's result table gives the expected answer."""
    frame, expected = answer.frame, q["expected"]
    if answer.status != "answered" or frame is None:
        return False
    rows = frame.astype(object).where(frame.notna(), None).values.tolist()
    if q["compare"] == "number":
        if not rows or all(v is None for v in rows[0]):
            return expected == 0                      # "nothing" is the right answer when it's 0
        values = numbers(rows[0])
        share = any(w in (q["question"] + q.get("note", "")).lower() for w in ("percent", "share", "margin", "%"))
        return any(close(v, expected) or (share and close(v * 100, expected)) for v in values)
    if q["compare"] == "label":
        return bool(rows) and any(same_label(v, expected) for v in rows[0])
    if q["compare"] == "ranking":
        if len(rows) < len(expected):
            return False
        for column in range(len(rows[0])):
            if all(same_label(rows[i][column], expected[i]) for i in range(len(expected))):
                return True
        return False
    return False


# ---------------------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=client.AI_MODEL)
    parser.add_argument("--knowledge", default=None, help='"none", or a list like examples,glossary,names (default: client.toml)')
    parser.add_argument("--only", default="", help="question ids or topics, e.g. s01,p03 or sales")
    parser.add_argument("--explain", action="store_true", help="also write the explanations (slower)")
    parser.add_argument("--questions", default="main", choices=["main", "holdout"],
                        help="main: the 46 test questions; holdout: the secret set never used while improving")
    parser.add_argument("--no-self-check", action="store_true",
                        help="skip the self-check step, to measure what it adds (client.toml [ai] self_check)")
    args = parser.parse_args()
    questions_file = QUESTIONS if args.questions == "main" else ROOT / "tests" / "ai_eval_holdout.jsonl"

    knowledge = client.AI_KNOWLEDGE if args.knowledge is None else \
        ([] if args.knowledge == "none" else [k.strip() for k in args.knowledge.split(",") if k.strip()])
    questions = [json.loads(line) for line in questions_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.only:
        wanted = {w.strip() for w in args.only.split(",")}
        questions = [q for q in questions if q["id"] in wanted or q["topic"] in wanted]
    all_branches = ["BR001", "BR002", "BR003", "BR004", "BR005"]

    ready, problem = llm.is_running()
    if not ready and args.model == client.AI_MODEL:
        sys.exit(problem)

    print(f"Model {args.model} | lookup: {', '.join(knowledge) or 'none'} | {len(questions)} questions")
    # Warm up: load the model and read the fixed instructions once, so the timings below are
    # what a person would see once the app has been running for a while.
    warm = time.perf_counter()
    llm.chat(prompts.sql_messages("How many branches are there?"), model=args.model, max_tokens=60)
    print(f"(warm-up: {time.perf_counter() - warm:.0f} s, not counted)\n")

    results = []
    for q in questions:
        branches = all_branches if q["branches"] == "all" else q["branches"]
        answer = ask(q["question"], branches, knowledge=knowledge, explain=args.explain, audit=False, model=args.model,
                     self_check=False if args.no_self_check else None)
        correct = mark(q, answer)
        results.append({"id": q["id"], "topic": q["topic"], "question": q["question"], "correct": correct,
                        "status": answer.status, "attempts": answer.attempts, "seconds": answer.seconds,
                        "self_check": getattr(answer, "checked", ""),
                        "timings": answer.timings, "sql": answer.sql, "reason": answer.reason,
                        "explanation": answer.text, "expected": q["expected"],
                        "got": answer.frame.head(5).astype(str).values.tolist() if answer.frame is not None else None})
        label = " ok  " if correct else ("WRONG" if answer.status == "answered" else answer.status.upper()[:5])
        print(f"[{label}] {q['id']:4} {answer.seconds:5.0f}s  {q['question'][:70]}")
        if not correct:
            got = results[-1]["got"][:2] if results[-1]["got"] else answer.reason
            print(f"         expected {q['expected']!r}, got {got}")
            print(f"         SQL: {' '.join(answer.sql.split())[:400]}")

    # --- Summary ---------------------------------------------------------------------------
    right = sum(r["correct"] for r in results)
    times = [r["seconds"] for r in results]
    print(f"\nAccuracy: {right} of {len(results)} = {100 * right / len(results):.0f}%")
    topics = {}
    for r in results:
        topics.setdefault(r["topic"], []).append(r["correct"])
    print("By topic: " + ", ".join(f"{t} {sum(v)}/{len(v)}" for t, v in topics.items()))
    print(f"Time per question: median {statistics.median(times):.0f} s, average {statistics.mean(times):.0f} s, "
          f"slowest {max(times):.0f} s | needed a retry: {sum(r['attempts'] > 1 for r in results)} | "
          f"self-check corrected the query: {sum(r['self_check'] == 'corrected' for r in results)}")

    RUNS.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    check = "_no-self-check" if args.no_self_check else ""
    path = RUNS / f"{stamp}_{args.questions}_{args.model.replace(':', '-')}_{'-'.join(knowledge) or 'none'}{check}.json"
    path.write_text(json.dumps({"model": args.model, "knowledge": knowledge, "explain": args.explain,
                                "accuracy": right / len(results), "results": results}, indent=1, default=str),
                    encoding="utf-8")
    print(f"Saved: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
