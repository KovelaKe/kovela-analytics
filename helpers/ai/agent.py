"""The Ask Kovela agent: the loop that turns a question into a checked, explained answer.

WHAT HAPPENS IN ask(question, branch_ids)
    1. LOOK UP   retrieve.py finds what this question needs: definitions, similar solved
                 questions, and the real names of things it mentions ("Panadol" -> Paracetamol
                 500mg). Which parts are used is set in client.toml [ai] knowledge. (Step 5.)
    2. WRITE     the model writes one SQL query (prompts.py + llm.py).
    3. CHECK+RUN run_sql(): the guard, then the read-only, branch-filtered database login.
    4. RETRY     if the guard or the database says no, the reason goes back to the model and it
                 tries again: at most client.toml [ai] attempts (3) in all.
    5. EXPLAIN   the model turns the result into one or two plain sentences.
    6. LOG       everything is written to the audit log (app.ai_log), with the app's own login.

    The model can say it can't answer ("CANNOT: ..."), e.g. for questions about things that aren't
    in the data. That's recorded as "declined", not as a failure.

WHAT IT RETURNS
    An Answer: the explanation, the result table, the SQL, the status (answered / declined /
    blocked / failed), how many attempts it took, and how long each part took. The page shows
    the table and the SQL beside the explanation, always, so a wrong answer can be spotted.

THE ONE THING THE MODEL CAN DO is have a query run through run_sql(). It has no other tools, so even
a model that's been tricked can only produce a wrong answer, never a harmful action.
"""

import time
import tomllib
from dataclasses import dataclass, field

import pandas as pd
import psycopg2

from helpers import client
from helpers.ai import llm, prompts
from helpers.ai.run import SECRETS, run_sql

MAX_QUESTION_LENGTH = 500          # characters
CANT_ANSWER = "I can't answer that with the data I'm allowed to use."


@dataclass
class Answer:
    question: str
    branches: list
    status: str = ""                  # answered / declined / blocked / failed
    text: str = ""                    # the explanation (or why there's no answer)
    frame: pd.DataFrame | None = None # the result table
    sql: str = ""                     # the query that ran (or the last one tried)
    reason: str = ""                  # why it was declined, blocked or failed
    attempts: int = 0                 # how many queries the model wrote
    capped: bool = False              # the result was cut at the row limit
    seconds: float = 0.0              # the whole answer
    timings: dict = field(default_factory=dict)   # lookup / writing SQL / database / explaining
    lookup: dict = field(default_factory=dict)    # what the lookup found (for checking and the demo)
    model: str = ""
    log_id: int | None = None         # its row in app.ai_log (for 👍 / 👎)


def ask(question, branch_ids, *, username=None, knowledge=None, explain=True, audit=True, model=None, progress=None):
    """Answer one question for someone allowed to see branch_ids (e.g. ["BR001", "BR002"]).

    knowledge: which lookup parts to use (default: client.toml [ai] knowledge; [] = none)
    explain:   write the plain-English explanation (the tests can skip it to save time)
    audit:     write the audit log (always on in the app; tests turn it off)
    progress:  optional function called with a short note at each stage, for the page to show
    """
    say = progress or (lambda note: None)
    started = time.perf_counter()
    model = model or client.AI_MODEL
    question = " ".join((question or "").split())
    answer = Answer(question=question, branches=list(branch_ids or []), model=model,
                    timings={"lookup": 0.0, "writing SQL": 0.0, "database": 0.0, "explaining": 0.0})

    if not question:
        return _finish(answer, started, "declined", "Type a question first.", audit, username)
    if len(question) > MAX_QUESTION_LENGTH:
        return _finish(answer, started, "declined",
                       f"Please keep questions under {MAX_QUESTION_LENGTH} characters.", audit, username)

    # --- 1. Look up what this question needs (step 5: RAG) --------------------------------
    parts = client.AI_KNOWLEDGE if knowledge is None else list(knowledge)
    if parts:
        from helpers.ai import retrieve          # only needed when the lookup is switched on
        say("Looking up definitions, similar questions and names")
        t = time.perf_counter()
        answer.lookup = retrieve.lookup(question, answer.branches, parts)
        answer.timings["lookup"] = round(time.perf_counter() - t, 2)

    # --- 2-4. Write SQL, check and run it, retry with the reason if it's refused ------------
    messages = prompts.sql_messages(question, answer.lookup)
    result = None
    for attempt in range(1, client.AI_ATTEMPTS + 1):
        answer.attempts = attempt
        say("Writing the query" if attempt == 1 else f"Fixing the query (try {attempt} of {client.AI_ATTEMPTS})")
        reply = llm.chat(messages, model=model, max_tokens=500)
        answer.timings["writing SQL"] += reply.seconds
        kind, content = prompts.read_sql_reply(reply.text)
        if kind == "cannot":
            return _finish(answer, started, "declined", content, audit, username)
        messages.append({"role": "assistant", "content": reply.text})
        if kind == "none":
            reason = "That wasn't a SQL query. Reply with one SELECT query, or CANNOT: and a reason."
            messages.append({"role": "user", "content": prompts.fix_request(reason)})
            answer.reason = "The model didn't write a query."
            continue
        answer.sql = content
        say("Checking the query and running it")
        result = run_sql(content, answer.branches)
        answer.timings["database"] += result.seconds
        if result.ok:
            break
        answer.reason = result.reason
        messages.append({"role": "user", "content": prompts.fix_request(result.reason)})

    if result is None or not result.ok:
        status = "blocked" if result is not None and result.stage == "guard" else "failed"
        return _finish(answer, started, status, answer.reason, audit, username)

    answer.sql, answer.frame, answer.capped = result.sql, result.frame, result.capped

    # --- 5. Explain the result in plain words -------------------------------------------
    if explain:
        say("Explaining the result")
        messages.append({"role": "user", "content": prompts.explain_request(question, result.frame, result.capped)})
        reply = llm.chat(messages, model=model, max_tokens=150)
        answer.timings["explaining"] = reply.seconds
        answer.text = reply.text
    answer.status = "answered"
    return _finish(answer, started, "answered", "", audit, username)


def _finish(answer, started, status, reason, audit, username):
    """Set the final status, time it, and write the audit log."""
    answer.status = status
    if status != "answered":
        answer.reason = reason or answer.reason
        answer.text = reason if status == "declined" else CANT_ANSWER
    answer.timings = {k: round(v, 2) for k, v in answer.timings.items()}
    answer.seconds = round(time.perf_counter() - started, 2)
    if audit:
        answer.log_id = write_log(answer, username)
    return answer


# ---------------------------------------------------------------------------------------
# The audit log, written with the app's own login (the AI's login can't read or write it)
# ---------------------------------------------------------------------------------------

def _app_login():
    login = tomllib.loads(SECRETS.read_text(encoding="utf-8"))["connections"]["kovela"]
    return psycopg2.connect(host=login["host"], port=login["port"], dbname=login["database"],
                            user=login["username"], password=login["password"], connect_timeout=5)


def write_log(answer, username=None):
    """Save one question to app.ai_log. Returns its id, or None if the log couldn't be written."""
    try:
        connection = _app_login()
    except (OSError, KeyError, psycopg2.Error):
        return None
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO app.ai_log (username, branches, question, sql, status, reason, rows, attempts, seconds)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (username, ",".join(answer.branches), answer.question, answer.sql or None, answer.status,
                 answer.reason or None, None if answer.frame is None else len(answer.frame),
                 answer.attempts, answer.seconds),
            )
            return cursor.fetchone()[0]
    except psycopg2.Error:
        return None
    finally:
        connection.close()


def _log_sql(sql, params=(), fetch=False):
    """Run one statement on the audit log with the app's login. Returns rows if fetch."""
    connection = _app_login()
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall() if fetch else None
    finally:
        connection.close()


def save_feedback(log_id, verdict):
    """The asker's 👍 ('up') or 👎 ('down') on an answer, or None to take it back."""
    if log_id is not None:
        _log_sql("UPDATE app.ai_log SET feedback = %s WHERE id = %s", (verdict, log_id))


def answers_to_review(limit=30):
    """Answers someone marked 👍 or 👎 that the owner hasn't dealt with yet, newest first."""
    rows = _log_sql(
        """SELECT id, asked_at, question, sql, status, feedback FROM app.ai_log
           WHERE feedback IS NOT NULL AND reviewed IS NULL ORDER BY asked_at DESC LIMIT %s""", (limit,), fetch=True)
    return [dict(zip(["id", "asked_at", "question", "sql", "status", "feedback"], row)) for row in rows]


def mark_reviewed(log_id, decision):
    """The owner's decision on a 👍 / 👎 answer: 'added' (made a worked example) or 'dismissed'."""
    _log_sql("UPDATE app.ai_log SET reviewed = %s WHERE id = %s", (decision, log_id))
