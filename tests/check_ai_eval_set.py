"""Check that the Ask Kovela test questions (tests/ai_eval_questions.jsonl) have the right answers.

    python tests/check_ai_eval_set.py            check every question
    python tests/check_ai_eval_set.py --update   also save the agreed answers as "expected"

No AI model is involved. The test questions are the yardstick every later step is measured
with (step 4 onwards: does the AI get these right?), so the yardstick itself must be right first.

WHAT'S IN THE QUESTIONS FILE
    One question per line, in JSON (a "JSON lines" file):
        id, topic    a short name and a group, e.g. "s01", "sales"
        question     what the person types
        branches     "all", or the branch ids the person asking may see, e.g. ["BR002"]
        compare      how answers are compared:
                       number   the first value of the first row (with a small tolerance)
                       label    the first value of the first row, as text (e.g. a branch name)
                       ranking  the first column of every row, in order
        sql          the query a perfect AI would write, on the ai views
        check        the same question answered a DIFFERENT way, written separately, on the raw tables
        expected     the correct answer
        note         (optional) what exactly the question means, e.g. how "last 30 days" is counted

WHAT THIS SCRIPT CHECKS, FOR EACH QUESTION
    1. The "sql" passes the guard and runs through run_sql, as the AI login, with the question's
       branches: exactly the way the AI's own queries will run.
    2. The "check" runs on the raw tables as the administrator (in a read-only session).
    3. The two answers AGREE. They're written differently against different tables, so if they
       agree, the answer is very unlikely to be a mistake in either.
    4. They match "expected". (With --update, "expected" is filled in from the agreed answer
       instead: use it after adding questions, or after loading new data.)

AND ONCE, FOR THE WHOLE SET
    No worked example in ai/knowledge/examples.jsonl repeats a test question (or a close
    rewording of one) or its SQL. Otherwise the AI would see the answers before the test.
"""

import difflib
import json
import math
import sys
import tomllib
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))      # so "helpers" can be imported when run from anywhere

from helpers.ai.run import run_sql   # noqa: E402

# Two sets: the main test questions, and the secret ("held-out") set that is never looked at while
# improving Ask Kovela, so its score shows how well it does on questions nobody tuned it for.
#     python tests/check_ai_eval_set.py holdout [--update]
SETS = {"main": "ai_eval_questions.jsonl", "holdout": "ai_eval_holdout.jsonl"}
QUESTIONS = ROOT / "tests" / SETS[next((a for a in sys.argv[1:] if a in SETS), "main")]
REQUIRED = ["id", "topic", "question", "branches", "compare", "sql", "check", "expected"]
COMPARES = {"number", "label", "ranking"}
UPDATE = "--update" in sys.argv

login = tomllib.loads((ROOT / ".streamlit" / "secrets.toml").read_text(encoding="utf-8"))["connections"]["kovela"]
admin = psycopg2.connect(host=login["host"], port=login["port"], dbname=login["database"],
                         user=login["username"], password=login["password"])
admin.set_session(readonly=True, autocommit=True)     # the check queries can only read
with admin.cursor() as cur:
    cur.execute("SELECT array_agg(source_id ORDER BY source_id) FROM raw.branches")
    ALL = cur.fetchone()[0]


def answer_from(rows, compare):
    """Pull the answer out of a result (a list of rows) the way the question says to compare it."""
    if not rows:
        return None
    if compare == "number":
        value = rows[0][0]
        return None if value is None else float(value)
    if compare == "label":
        return str(rows[0][0])
    return [str(row[0]) for row in rows]          # ranking


def same(a, b, compare):
    """Do two answers agree? Numbers may differ by up to 0.01 (expected answers are saved to
    2 decimal places); text and rankings must match exactly."""
    if compare == "number" and a is not None and b is not None:
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=0.01)
    return a == b


def tidy(answer):
    """How an answer is saved: numbers to 2 decimal places (whole numbers without decimals)."""
    if isinstance(answer, float):
        answer = round(answer, 2)
        return int(answer) if answer.is_integer() else answer
    return answer


def shown(answer):
    if isinstance(answer, (int, float)):
        return f"{answer:,.2f}".removesuffix(".00")
    return " > ".join(answer) if isinstance(answer, list) else str(answer)


# ---------------------------------------------------------------------------------------
lines = [line for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
questions = [json.loads(line) for line in lines]
failures = 0


def report(q, passed, detail):
    global failures
    failures += not passed
    print(f"[{' ok ' if passed else 'FAIL'}] {q.get('id', '?'):4} {q.get('question', '')[:62]:62}  {detail}")


ids = [q.get("id") for q in questions]
if len(set(ids)) != len(ids):
    failures += 1
    print("[FAIL] every id must be different:", sorted({i for i in ids if ids.count(i) > 1}))

for q in questions:
    # --- The question itself is complete and sensible ---------------------------------
    missing = [key for key in REQUIRED if key not in q]
    if missing or q["compare"] not in COMPARES:
        report(q, False, f"missing {missing}" if missing else f"unknown compare type '{q['compare']}'")
        continue
    branches = ALL if q["branches"] == "all" else q["branches"]
    if not set(branches) <= set(ALL):
        report(q, False, f"unknown branches {sorted(set(branches) - set(ALL))}")
        continue

    # --- 1. The reference SQL, the way the AI's queries run -----------------------------
    result = run_sql(q["sql"], branches)
    if not result.ok:
        report(q, False, f"reference SQL failed at the {result.stage}: {result.reason}")
        continue
    from_views = answer_from(result.frame.values.tolist(), q["compare"])

    # --- 2. The independent check on the raw tables ---------------------------------------
    try:
        with admin.cursor() as cur:
            cur.execute(q["check"])
            from_raw = answer_from(cur.fetchall(), q["compare"])
    except psycopg2.Error as error:
        report(q, False, f"check SQL failed: {str(error).strip().splitlines()[0]}")
        continue

    # --- 3. They agree -----------------------------------------------------------------
    if not same(from_views, from_raw, q["compare"]):
        report(q, False, f"views say {shown(from_views)}, raw tables say {shown(from_raw)}")
        continue

    # --- 4. They match the expected answer (or it gets saved) ------------------------------
    if UPDATE:
        q["expected"] = tidy(from_raw)
    if q["expected"] is None:
        report(q, False, f"no expected answer yet (agreed answer: {shown(from_raw)}; run with --update)")
    elif not same(from_views, q["expected"], q["compare"]):
        report(q, False, f"expected {shown(q['expected'])}, got {shown(from_views)}")
    else:
        report(q, True, f"= {shown(q['expected'])}")

# --- Keep the exam secret: no worked example may repeat a test question or its SQL ------------
# The worked examples (ai/knowledge/examples.jsonl) are shown to the AI. If one were a test
# question, the AI would be shown the answer before the test, and the score would mean nothing.
EXAMPLES = ROOT / "ai" / "knowledge" / "examples.jsonl"
if EXAMPLES.exists():
    def plain(text):
        return " ".join(text.lower().replace(";", " ").split())
    examples = [json.loads(line) for line in EXAMPLES.read_text(encoding="utf-8").splitlines() if line.strip()]
    leaks = []
    for e in examples:
        for q in questions:
            similar = difflib.SequenceMatcher(None, plain(e["question"]), plain(q.get("question", ""))).ratio()
            if similar >= 0.85 or plain(e["sql"]) == plain(q.get("sql", "")):
                leaks.append(f"{q.get('id')} ~ example \"{e['question']}\"")
    failures += bool(leaks)
    print(f"[{' ok ' if not leaks else 'FAIL'}] none of the {len(examples)} worked examples repeats a test question or its SQL"
          + (": " + "; ".join(leaks) if leaks else ""))

if UPDATE:
    QUESTIONS.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in questions), encoding="utf-8")
    print(f"\nSaved the expected answers to {QUESTIONS.name}")

topics = {}
for q in questions:
    topics[q.get("topic")] = topics.get(q.get("topic"), 0) + 1
print(f"\n{len(questions)} questions: " + ", ".join(f"{n} {t}" for t, n in topics.items()))
admin.close()
print(f"{failures} failure(s)")
sys.exit(1 if failures else 0)
