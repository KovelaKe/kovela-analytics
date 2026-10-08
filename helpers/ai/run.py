"""Runs a query for Ask Kovela, safely. This is the ONLY way the AI's SQL ever reaches the database.

WHAT HAPPENS IN run_sql(sql, branch_ids)
    1. GUARD: the SQL goes through guard.check_sql(). If it's rejected, nothing touches the
       database. There's no way to skip this: it's the first line of run_sql().
    2. BRANCHES: the branch ids (which branches the person asking may see) are checked. They
       come from the app, never from the AI, and must look like "BR001". No branches = no answer.
    3. LOG IN as kovela_ai: the AI's own database login (password in .streamlit/secrets.toml,
       written by tools/setup_ai_db.py). It can only read the ai views. A fresh connection is
       used for every query and closed afterwards, so nothing is carried over between queries.
    4. LOCK DOWN this one transaction, whatever the login's own settings say (PostgreSQL lets a
       login change its own defaults, so we never rely on them):
         SET TRANSACTION READ ONLY        nothing can be changed
         SET LOCAL statement_timeout      stopped after 5 seconds
         SET LOCAL search_path            names only resolve to PostgreSQL's built-ins
         set_config('kovela.branches')    the views show only these branches
       "LOCAL" / "true" means: only for this transaction, gone when it ends.
    5. RUN the checked SQL (the guard's clean version, not the original) and fetch at most
       1,000 rows.
    6. ROLL BACK, always, even if something failed, then close the connection. Nothing the
       query did can be kept.

WHAT IT RETURNS
    A Result: ok=True with the answer as a table (a pandas DataFrame), or ok=False with a reason
    and the stage where it stopped ("guard", "branches" or "database"). The reason is written in
    plain words, so it can be shown to the AI to fix its query, and saved in the audit log.

    It never raises an error for a bad query; it always returns a Result.
"""

import re
import time
import tomllib
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pandas as pd
import psycopg2
from psycopg2 import errors

from helpers import client
from helpers.ai.guard import MAX_ROWS, check_sql

ROOT = Path(__file__).resolve().parents[2]          # the project folder
SECRETS = ROOT / ".streamlit" / "secrets.toml"
TIME_LIMIT_SECONDS = client.AI_TIME_LIMIT_SECONDS   # client.toml [ai] time_limit_seconds, normally 5
BRANCH_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")    # e.g. BR001; no commas, quotes or spaces


@dataclass
class Result:
    ok: bool
    frame: pd.DataFrame | None = None   # the answer (only when ok)
    sql: str = ""                       # the checked SQL that ran (empty if the guard refused it)
    reason: str = ""                    # why it failed (only when not ok)
    stage: str = ""                     # where it stopped: "guard", "branches" or "database"
    seconds: float = 0.0                # how long it took
    capped: bool = False                # True if the answer was cut at 1,000 rows


def ai_login():
    """Open a new connection as the AI's own login, kovela_ai."""
    login = tomllib.loads(SECRETS.read_text(encoding="utf-8"))["connections"]["kovela_ai"]
    return psycopg2.connect(host=login["host"], port=login["port"], dbname=login["database"],
                            user=login["username"], password=login["password"],
                            connect_timeout=5, application_name="ask-kovela")


def first_line(error):
    """The database's error message, made short: 'column "x" does not exist'."""
    message = (getattr(error, "pgerror", None) or str(error)).strip().splitlines()[0]
    return message.removeprefix("ERROR:").strip()


def run_sql(sql, branch_ids):
    """Check and run one query for the AI. branch_ids: the branches the asker may see, e.g. ["BR001"]."""
    started = time.perf_counter()

    def stop(stage, reason, checked_sql=""):
        return Result(ok=False, sql=checked_sql, reason=reason, stage=stage,
                      seconds=round(time.perf_counter() - started, 2))

    # --- 1. The guard -------------------------------------------------------------------
    verdict = check_sql(sql)
    if not verdict.ok:
        return stop("guard", verdict.reason)

    # --- 2. The branches ----------------------------------------------------------------
    ids = list(branch_ids or [])
    if not ids or not all(isinstance(i, str) and BRANCH_ID.match(i) for i in ids):
        return stop("branches", "No valid branches were given, so no data can be shown.", verdict.sql)

    # --- 3. Log in as kovela_ai ---------------------------------------------------------
    try:
        connection = ai_login()
    except (OSError, KeyError, psycopg2.Error):
        # The message deliberately doesn't repeat the login details.
        return stop("database", "Could not log in as the AI's database user (kovela_ai). "
                                "Check that PostgreSQL is running and that tools/setup_ai_db.py has been run.",
                    verdict.sql)

    try:
        with connection.cursor() as cursor:
            # --- 4. Lock down this transaction (psycopg2 starts it with the first command) ---
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute(f"SET LOCAL statement_timeout = '{TIME_LIMIT_SECONDS}s'")
            cursor.execute("SET LOCAL search_path = pg_catalog")
            cursor.execute("SELECT set_config('kovela.branches', %s, true)", (",".join(ids),))

            # --- 5. Run the CHECKED query and fetch at most 1,000 rows ----------------------
            # No parameters are passed, so psycopg2 sends the SQL exactly as the guard wrote it.
            cursor.execute(verdict.sql)
            if cursor.description is None:      # can't happen after the guard; just in case
                return stop("database", "The query didn't return a table.", verdict.sql)
            columns = [column.name for column in cursor.description]
            rows = cursor.fetchmany(MAX_ROWS)

    except errors.QueryCanceled:
        return stop("database", f"The query took longer than {TIME_LIMIT_SECONDS} seconds and was "
                                "stopped. Try a simpler query.", verdict.sql)
    except psycopg2.Error as error:
        return stop("database", first_line(error), verdict.sql)
    finally:
        # --- 6. Always roll back and close: nothing the query did is kept ------------------
        try:
            connection.rollback()
        finally:
            connection.close()

    # Exact decimal numbers from PostgreSQL become ordinary numbers, which are easier to work with.
    rows = [[float(v) if isinstance(v, Decimal) else v for v in row] for row in rows]
    return Result(ok=True, frame=pd.DataFrame(rows, columns=columns), sql=verdict.sql,
                  seconds=round(time.perf_counter() - started, 2), capped=len(rows) >= MAX_ROWS)
