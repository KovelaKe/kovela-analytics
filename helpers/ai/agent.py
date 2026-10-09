"""The Ask Kovela agent: the loop that turns a question into a checked, explained answer.

WHAT HAPPENS IN ask(question, branch_ids)
    1. LOOK UP   retrieve.py finds what this question needs: similar solved questions, and the
                 real names of things it mentions ("Panadol" -> Paracetamol). Which parts are used
                 is set in client.toml [ai] knowledge. The model is also told which branches the
                 person can see, so "our branch" means the right thing.
    2. WRITE     the model writes one SQL query (prompts.py + llm.py).
    3. CHECK+RUN common_mistake() catches mistakes small models often make (CURRENT_DATE, adding up
                 a receipt once per line, joining on the wrong branch column); then run_sql(): the
                 guard, then the read-only, branch-filtered database login.
    4. RETRY     if any of those says no, the reason goes back to the model and it tries again:
                 at most client.toml [ai] attempts (3) in all.
    5. SELF-CHECK the model looks at the first rows and confirms they answer exactly the question
                 (one total vs a breakdown, the right measure), or writes a corrected query.
    6. EXPLAIN   the model turns the result into one or two plain sentences (sent to the page
                 piece by piece as it's written, so the person sees it appear).
    7. LOG       everything is written to the audit log (app.ai_log), with the app's own login.

    The model can say it can't answer ("CANNOT: ..."), e.g. for questions about things that aren't
    in the data. That's recorded as "declined", not as a failure.

WHAT IT RETURNS
    An Answer: the explanation, the result table, the SQL, the status (answered / declined /
    blocked / failed), how many attempts it took, and how long each part took. The page shows
    the table and the SQL beside the explanation, always, so a wrong answer can be spotted.

THE ONE THING THE MODEL CAN DO is have a query run through run_sql(). It has no other tools, so even
a model that's been tricked can only produce a wrong answer, never a harmful action.

WHICH MODEL ANSWERS (mode=)
    "private": the model on this computer (Ollama). "fast": the bigger cloud model (Groq), which
    llm.py only allows on the demo data (see modes.py). Everything else in the loop is the same:
    the same instructions, lookup, guard, read-only login and audit log.
"""

import re
import time
from dataclasses import dataclass, field

import pandas as pd
import psycopg2
import sqlglot
from sqlglot import exp

from helpers import client, keys
from helpers.ai import llm, prompts
from helpers.ai.run import run_sql

MAX_QUESTION_LENGTH = 500          # characters
CANT_ANSWER = "I can't answer that with the data I'm allowed to use."
AI_UNAVAILABLE = ("The AI didn't answer in time. The computer may be busy or short of memory: "
                  "try again in a minute.")
FAST_UNAVAILABLE = "The cloud AI didn't answer. Try again in a minute, or switch to Private."
FAST_BUSY = ("The fast model's free limit is used up for now (it allows a set number of questions a "
             "minute and a day). Try again later, or switch to Private.")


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
    mode: str = ""                    # "private" (this computer) or "fast" (the cloud model)
    log_id: int | None = None         # its row in app.ai_log (for 👍 / 👎)
    checked: str = ""                 # the self-check: "ok", "corrected", or "" (not run)
    alternatives: list = field(default_factory=list)   # other ways to measure a vague question ("by profit")


def ask(question, branch_ids, *, username=None, knowledge=None, explain=True, audit=True, model=None,
        progress=None, stream=None, self_check=None, mode=None):
    """Answer one question for someone allowed to see branch_ids (e.g. ["BR001", "BR002"]).

    knowledge:  which lookup parts to use (default: client.toml [ai] knowledge; [] = none)
    explain:    write the plain-English explanation (the tests can skip it to save time)
    audit:      write the audit log (always on in the app; tests turn it off)
    progress:   optional function called with a short note at each stage, for the page to show
    stream:     optional function called with ("table", the result) as soon as a query works, then
                ("text", a piece of the explanation) as each piece is written
    self_check: check the result answers exactly the question (default: client.toml [ai] self_check)
    mode:       "private" or "fast" (default: client.toml [ai] mode). See modes.py.

    It never crashes: if the model stalls, Ollama stops or the cloud model is busy, the answer
    comes back as "failed" with a plain reason (and is still written to the audit log).
    """
    started = time.perf_counter()
    mode = mode or client.AI_MODE
    model = model or (client.AI_FAST_MODEL if mode == "fast" else client.AI_MODEL)
    try:
        return _ask(question, branch_ids, username=username, knowledge=knowledge, explain=explain, audit=audit,
                    model=model, progress=progress, stream=stream, self_check=self_check, mode=mode, started=started)
    except Exception as problem:            # a stalled, stopped or busy model, not a bad query (those are handled)
        answer = Answer(question=" ".join((question or "").split()), branches=list(branch_ids or []),
                        model=model, mode=mode, timings={})
        if isinstance(problem, llm.Busy):
            message = FAST_BUSY
        elif isinstance(problem, PermissionError):      # the fast-mode lock, or a refused key
            message = str(problem)
        else:
            message = FAST_UNAVAILABLE if mode == "fast" else AI_UNAVAILABLE
        answer.reason = f"{message} ({type(problem).__name__})"
        _finish(answer, started, "failed", answer.reason, audit, username)
        answer.text = message
        return answer


def _ask(question, branch_ids, *, username, knowledge, explain, audit, model, progress, stream, self_check, mode,
         started):
    """The loop itself (see ask() and the top of this file)."""
    say = progress or (lambda note: None)
    show = stream or (lambda kind, value: None)
    self_check = client.AI_SELF_CHECK if self_check is None else self_check
    question = " ".join((question or "").split())
    answer = Answer(question=question, branches=list(branch_ids or []), model=model, mode=mode,
                    timings={"lookup": 0.0, "writing SQL": 0.0, "database": 0.0, "checking": 0.0, "explaining": 0.0})

    if not question:
        return _finish(answer, started, "declined", "Type a question first.", audit, username)
    if len(question) > MAX_QUESTION_LENGTH:
        return _finish(answer, started, "declined",
                       f"Please keep questions under {MAX_QUESTION_LENGTH} characters.", audit, username)

    # --- 1. Look up what this question needs (step 5: RAG), and who's asking -----------------
    parts = client.AI_KNOWLEDGE if knowledge is None else list(knowledge)
    t = time.perf_counter()
    if parts:
        from helpers.ai import retrieve          # only needed when the lookup is switched on
        say("Looking up similar questions and names")
        answer.lookup = retrieve.lookup(question, answer.branches, parts)
    scope = _scope(answer.branches)
    answer.timings["lookup"] = round(time.perf_counter() - t, 2)

    # --- 2-4. Write SQL, check and run it, retry with the reason if it's refused ------------
    messages = prompts.sql_messages(question, answer.lookup, scope)
    result = None
    for attempt in range(1, client.AI_ATTEMPTS + 1):
        answer.attempts = attempt
        say("Writing the query" if attempt == 1 else f"Fixing the query (try {attempt} of {client.AI_ATTEMPTS})")
        reply = llm.chat(messages, model=model, max_tokens=500, mode=mode)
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
        # Common mistakes (fix 2): caught in code, not left to the model to remember
        mistake = common_mistake(content)
        if mistake:
            answer.reason = mistake
            messages.append({"role": "user", "content": prompts.fix_request(mistake)})
            continue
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
    answer.reason = ""

    # --- 5. Self-check: does the result answer exactly the question? (fix 5) ----------------
    if self_check:
        say("Checking the answer fits the question")
        messages.append({"role": "user", "content": prompts.check_request(question, answer.frame)})
        reply = llm.chat(messages, model=model, max_tokens=500, mode=mode)
        answer.timings["checking"] = reply.seconds
        messages.append({"role": "assistant", "content": reply.text})
        kind, content = prompts.read_sql_reply(reply.text)
        answer.checked = "ok"
        if kind == "sql" and not reply.text.strip().upper().startswith("OK") and not common_mistake(content):
            second = run_sql(content, answer.branches)          # the guard checks this one too
            answer.timings["database"] += second.seconds
            if second.ok:
                answer.sql, answer.frame, answer.capped = second.sql, second.frame, second.capped
                answer.checked = "corrected"
    show("table", answer.frame)

    # --- 6. Explain the result in plain words -------------------------------------------
    if explain:
        say("Explaining the result")
        messages.append({"role": "user", "content": prompts.explain_request(question, answer.frame, answer.capped)})
        reply = llm.chat(messages, model=model, max_tokens=150, mode=mode,
                         on_text=(lambda piece: show("text", piece)) if stream else None)
        answer.timings["explaining"] = reply.seconds
        answer.text = reply.text
    answer.alternatives = other_measures(question)
    return _finish(answer, started, "answered", "", audit, username)


# ---------------------------------------------------------------------------------------
# Helpers for the loop
# ---------------------------------------------------------------------------------------

_branch_names = {}        # branch ids -> their names, remembered between questions


def _scope(branch_ids):
    """The line telling the model which branches this person can see (fix 2)."""
    key = tuple(sorted(branch_ids))
    if key not in _branch_names:
        result = run_sql("SELECT branch FROM ai.branches ORDER BY branch", list(key))
        names = result.frame["branch"].tolist() if result.ok else []
        try:
            connection = _app_login()
            with connection, connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM raw.branches")
                total = cursor.fetchone()[0]
            connection.close()
        except Exception:
            total = None
        _branch_names[key] = (names, total is not None and len(names) == total)
    names, everything = _branch_names[key]
    return prompts.scope_line(names, everything) if names else ""


_TODAY_WORDS = re.compile(r"\b(CURRENT_DATE|CURRENT_TIMESTAMP|LOCALTIMESTAMP|NOW\s*\()", re.IGNORECASE)


def common_mistake(sql):
    """Mistakes small models often make that the guard allows (they're not dangerous, just wrong).
    Returns the reason to send back to the model, or "" if none was found."""
    if _TODAY_WORDS.search(sql):
        return ("Don't use CURRENT_DATE or NOW(): the data ends on last_sale_date in ai.data_dates. "
                "Use that day as today.")
    try:
        tree = sqlglot.parse_one(sql, read="postgres")
    except Exception:
        return ""
    views = {table.alias_or_name.lower(): table.name.lower() for table in tree.find_all(exp.Table) if table.db.lower() == "ai"}
    # Adding up a receipt's total after joining its lines counts it once per line
    if {"sales", "sale_lines"} <= set(views.values()):
        sales_names = {alias for alias, view in views.items() if view == "sales"}
        for total in tree.find_all(exp.Sum, exp.Avg):
            for column in total.find_all(exp.Column):
                if column.table.lower() in sales_names and column.name.lower() in ("revenue", "discount"):
                    return ("This joins ai.sales to ai.sale_lines and then adds up ai.sales.revenue, so each "
                            "receipt is counted once for every line on it. Use ai.sale_lines on its own: its "
                            "revenue adds up to the same total.")
    # branch_id is a code ('BR001'); every other view stores the branch's short name
    for equals in tree.find_all(exp.EQ):
        sides = {side.name.lower() for side in (equals.left, equals.right) if isinstance(side, exp.Column)}
        if sides == {"branch_id", "branch"}:
            return ("branch_id is a code like 'BR001', not a branch name, so this join finds nothing. Every "
                    "view already has the branch's short name in its branch column: don't join ai.branches.")
    return ""


_VAGUE = re.compile(r"\b(best|top|biggest|worst|leading|most popular|best-selling|sells? (the )?most|"
                    r"sold (the )?most|selling (the )?most)\b", re.IGNORECASE)
_MEASURED = re.compile(r"\b(revenue|money|kes|shillings|profit|profitable|margin|units?|quantity|value|worth|"
                       r"count|how many|number of|percent|percentage|share|spend|spent)\b", re.IGNORECASE)


def other_measures(question):
    """Fix 6, for vague questions ("best product" by what?): the answer uses the default meaning
    (revenue, from the glossary) and says so; the page offers these other measures as buttons."""
    if _VAGUE.search(question) and not _MEASURED.search(question):
        return ["by profit", "by units sold"]
    return []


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
    return psycopg2.connect(**keys.connect_args("kovela"), connect_timeout=5)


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
