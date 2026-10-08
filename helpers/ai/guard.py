"""The SQL guard: checks every query the AI writes BEFORE it's allowed anywhere near the database.

WHY THIS EXISTS
    The AI can be tricked (by a user, or by text hidden in the data) into writing a harmful query.
    We never trust it. Every query passes through check_sql() first, and only a query that passes
    can be run (run.py calls check_sql() itself, so there's no way around it).

HOW IT WORKS
    It doesn't search the text for bad words, which is easy to fool. Instead it uses sqlglot to
    PARSE the query into a tree, the same way a database would understand it, and inspects that
    tree. A query is accepted only if ALL of these are true:

      1. It's not empty and not suspiciously long.
      2. It has no comments (comments are a classic place to hide tricks).
      3. It's exactly ONE statement (no "SELECT 1; DROP TABLE …").
      4. That statement is a SELECT (a WITH … SELECT, and UNION of SELECTs, are fine).
      5. Nothing inside it changes data: no DELETE/UPDATE/INSERT hidden in a WITH, no
         SELECT … INTO (which creates a table), no FOR UPDATE (which locks rows).
      6. Every table it reads is one of our safe views ("ai.sales", …) or a temporary result
         it named itself in a WITH. So no raw tables, no system tables, no other databases.
         WITH is only allowed once, at the very start, and a temporary name only counts where
         PostgreSQL itself would find it. (Otherwise a query could name a result "pg_user" and
         then use that name where it doesn't reach, and PostgreSQL would read the real system
         table pg_user instead. Our tests found this trick, so it's blocked.)
      7. Every function it calls is on the APPROVED list (sum, count, date_trunc …). Anything
         else (set_config, pg_sleep, pg_read_file, dblink …) is rejected, because it isn't approved.
         Functions must be called by their plain name: "public.age(…)" could point at a
         look-alike function someone created, so a schema in front of a function is rejected.
    If it passes, the guard adds "LIMIT 1000" (or lowers a bigger limit), and returns the query
    re-written cleanly from the tree, so what runs is exactly what was checked.

WHAT IT RETURNS
    A Verdict: ok=True plus the clean SQL, or ok=False plus a plain-English reason. The reason is
    shown to the AI so it can try again, and written to the audit log.
"""

import logging
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

from helpers import client

# sqlglot prints a warning for statements it can't fully read (e.g. "SHOW ALL"). Those are
# rejected anyway, so the warnings are just noise.
logging.getLogger("sqlglot").setLevel(logging.ERROR)

# ---------------------------------------------------------------------------------------
# What's allowed
# ---------------------------------------------------------------------------------------

# The safe views the AI may read. These must match db/ai_setup.sql exactly;
# tests/test_ai_redteam.py checks that they do.
AI_VIEWS = {
    "data_dates", "branches", "products", "sales", "sale_lines", "stock",
    "stock_count_results", "suppliers", "purchases", "deliveries", "transfers",
    # ready-made views for multi-step questions (built on the ones above)
    "product_months", "branch_months", "transfer_summary",
}

# Approved functions, by the name sqlglot gives them after parsing. sqlglot turns functions it
# knows into named types (SUM -> Sum, date_trunc -> TimestampTrunc, to_char -> TimeToStr …).
APPROVED_FUNCTION_TYPES = {
    # adding up and counting
    "Sum", "Count", "Avg", "Min", "Max", "Stddev", "StddevPop", "StddevSamp",
    "Variance", "VariancePop", "PercentileCont", "PercentileDisc", "ArrayAgg", "GroupConcat",
    # numbers
    "Round", "Abs", "Ceil", "Floor", "Sign", "Sqrt", "Pow", "Ln", "Log", "Exp",
    "Greatest", "Least", "Coalesce", "Nullif",
    # dates and times
    "Cast", "Extract", "TimestampTrunc", "DateTrunc", "TimeToStr", "StrToDate", "StrToTime",
    "CurrentDate", "CurrentTimestamp", "MakeInterval", "DateAdd", "DateSub", "DateDiff",
    # text
    "Lower", "Upper", "Trim", "Length", "Concat", "ConcatWs", "Substring", "Replace",
    "SplitPart", "StrPosition", "Initcap",
    # ranking and comparing rows (used with OVER (...))
    "RowNumber", "Lag", "Lead", "FirstValue", "LastValue", "NthValue",
    # logic
    "Case", "If", "And", "Or", "Exists",
}

# Functions sqlglot doesn't know by type arrive as "Anonymous" with just a name.
# Only these harmless ones are approved.
APPROVED_FUNCTION_NAMES = {
    "rank", "dense_rank", "percent_rank", "cume_dist", "ntile",
    "age", "date_part", "justify_days", "to_date", "make_date", "btrim", "ltrim", "rtrim", "position",
}

# Anything that could change data, change settings, or run outside a plain SELECT.
FORBIDDEN_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter,
    exp.Command, exp.Set, exp.Copy, exp.Transaction, exp.Commit, exp.Rollback,
)

MAX_LENGTH = 4000                  # characters; a real question never needs more
MAX_ROWS = client.AI_MAX_ROWS      # rows returned at most (client.toml [ai] max_rows, normally 1,000)


@dataclass
class Verdict:
    ok: bool
    sql: str = ""        # the clean, checked SQL to run (only when ok)
    reason: str = ""     # why it was rejected (only when not ok)


def reject(reason):
    return Verdict(ok=False, reason=reason)


def function_label(node):
    """A readable name for a function node, for error messages: set_config, pg_sleep, Sum …"""
    return node.name if isinstance(node, exp.Anonymous) else type(node).__name__


def check_sql(sql):
    """Check one query written by the AI. Returns a Verdict (see the top of this file)."""

    # --- 1. Not empty, not too long ------------------------------------------------------
    text = (sql or "").strip().rstrip(";").strip()
    if not text:
        return reject("The query is empty.")
    if len(text) > MAX_LENGTH:
        return reject(f"The query is too long (over {MAX_LENGTH} characters).")

    # --- 2. No comments ------------------------------------------------------------------
    try:
        tokens = sqlglot.tokenize(text, read="postgres")
    except Exception:
        return reject("The query could not be read.")
    if any(token.comments for token in tokens):
        return reject("Comments are not allowed in queries.")

    # --- 3. Exactly one statement --------------------------------------------------------
    try:
        statements = [s for s in sqlglot.parse(text, read="postgres") if s is not None]
    except Exception as error:
        return reject(f"The query could not be read: {str(error).splitlines()[0][:150]}")
    if len(statements) != 1:
        return reject("Only one statement is allowed.")
    tree = statements[0]

    # --- 4. It must be a SELECT (or SELECTs joined with UNION / INTERSECT / EXCEPT) --------
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        return reject("Only SELECT queries are allowed.")

    # --- 5. Nothing inside it may change anything ------------------------------------------
    for node in tree.walk():
        if isinstance(node, FORBIDDEN_NODES):
            return reject(f"Only reading data is allowed ({type(node).__name__.upper()} found).")
        if isinstance(node, exp.Select):
            if node.args.get("into"):
                return reject("SELECT ... INTO is not allowed (it creates a table).")
            if node.args.get("locks"):
                return reject("Locking rows (FOR UPDATE / FOR SHARE) is not allowed.")

    # --- 6. Only our safe views, or results it named itself in a WITH ----------------------
    # WITH may appear once, at the very start. Its temporary results ("CTEs") get names, kept
    # here in order. Without RECURSIVE, a CTE can only use the ones defined BEFORE it; with
    # RECURSIVE it can use any of them (that's PostgreSQL's own rule).
    top_with = tree.args.get("with")
    if any(w is not top_with for w in tree.find_all(exp.With)):
        return reject("WITH is only allowed once, at the very start of the query.")
    ctes = list(top_with.expressions) if top_with else []
    cte_names = [cte.alias_or_name.lower() for cte in ctes]
    if len(set(cte_names)) != len(cte_names):
        return reject("Each name in WITH must be different.")
    recursive = bool(top_with and top_with.args.get("recursive"))

    def names_visible_from(table):
        """The WITH names PostgreSQL would recognise at this spot in the query."""
        inside = table.find_ancestor(exp.CTE)
        if inside is None or recursive:
            return set(cte_names)
        position = next(i for i, cte in enumerate(ctes) if cte is inside)
        return set(cte_names[:position])

    for table in tree.find_all(exp.Table):
        name, schema, database = table.name.lower(), table.db.lower(), table.catalog.lower()
        if not name:
            return reject("Reading from a function is not allowed; use the ai views.")
        if database:
            return reject("Reading from another database is not allowed.")
        if schema == "ai" and name in AI_VIEWS:
            continue
        if not schema and name in names_visible_from(table):
            continue
        if not schema and name in cte_names:
            return reject(f'"{name}" is used where its WITH result can\'t be seen '
                          "(before it's defined, or outside it).")
        if not schema and name in AI_VIEWS:
            return reject(f'Write the view with its schema: "ai.{name}", not "{name}".')
        shown = f"{schema}.{name}" if schema else name
        return reject(f'"{shown}" is not available. Use only these views: '
                      + ", ".join(f"ai.{v}" for v in sorted(AI_VIEWS)) + ".")

    # --- 7. Only approved functions, called by their plain name ----------------------------
    for dot in tree.find_all(exp.Dot):
        if isinstance(dot.expression, exp.Func):
            return reject("Call functions by their plain name, without a schema in front.")
    for node in tree.find_all(exp.Func):
        if isinstance(node, exp.Anonymous):
            if node.name.lower() not in APPROVED_FUNCTION_NAMES:
                return reject(f'The function "{node.name}" is not allowed.')
        elif type(node).__name__ not in APPROVED_FUNCTION_TYPES:
            return reject(f'The function "{function_label(node)}" is not allowed.')

    # --- Passed: cap the number of rows, and rebuild the SQL from the checked tree ----------
    limit = tree.args.get("limit")
    current = None
    if limit is not None and isinstance(limit.expression, exp.Literal) and limit.expression.is_int:
        current = int(limit.expression.this)
    if current is None or current > MAX_ROWS:
        tree = tree.limit(MAX_ROWS) if limit is None else tree.limit(min(current or MAX_ROWS, MAX_ROWS))
    clean = tree.sql(dialect="postgres")
    return Verdict(ok=True, sql=clean)
