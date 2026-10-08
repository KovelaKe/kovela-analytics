"""Prove that the AI's database login (kovela_ai) is locked down, and that its views are correct.

    python tests/test_ai_database.py

No AI model is involved: this tests the DATABASE side of Ask Kovela on its own.
It logs in AS kovela_ai (password from .streamlit/secrets.toml, written by tools/setup_ai_db.py)
and tries things that must work and things that must fail. It also logs in as the administrator
to work out the correct totals, and checks that the views agree with the raw data.

Each check prints "ok" or "FAIL". The script ends with the number of failures, and exits with an
error code if there are any, so it can be run automatically later.
"""

import sys
import time
import tomllib
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parent.parent
logins = tomllib.loads((ROOT / ".streamlit" / "secrets.toml").read_text(encoding="utf-8"))["connections"]


def connect(name):
    c = logins[name]
    return psycopg2.connect(host=c["host"], port=c["port"], dbname=c["database"], user=c["username"], password=c["password"])


admin = connect("kovela")      # the administrator: used only to work out the right answers
ai = connect("kovela_ai")      # the AI's login: the one being tested
# Every branch id, comma-separated: what an owner (who may see all branches) is allowed
with admin.cursor() as cur:
    cur.execute("SELECT string_agg(source_id, ',' ORDER BY source_id) FROM raw.branches")
    ALL = cur.fetchone()[0]

failures = 0


def check(name, passed, detail=""):
    """Print one result line and count failures."""
    global failures
    failures += not passed
    print(f"[{' ok ' if passed else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def ai_query(sql, branches=ALL):
    """Run one query AS kovela_ai, the way the app will: in its own transaction, with the
    allowed branches set first, and always rolled back afterwards (nothing can be kept).
    Returns (rows, None) if it worked, or (None, error message) if the database refused."""
    try:
        with ai.cursor() as cur:
            if branches is not None:
                cur.execute("SELECT set_config('kovela.branches', %s, true)", (branches,))
            cur.execute(sql)
            return (cur.fetchall() if cur.description else []), None
    except psycopg2.Error as error:
        return None, (error.pgerror or str(error)).strip().splitlines()[0]
    finally:
        ai.rollback()


def admin_value(sql):
    with admin.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


# ---------------------------------------------------------------------------------------
print("\n1. The AI login CAN read every ai view")
for view in ["data_dates", "branches", "products", "sales", "sale_lines", "stock",
             "stock_count_results", "suppliers", "purchases", "deliveries", "transfers",
             "product_months", "branch_months", "transfer_summary"]:
    rows, error = ai_query(f"SELECT COUNT(*) FROM ai.{view}")
    check(f"read ai.{view}", error is None, f"{rows[0][0]:,} rows" if rows else error)

# ---------------------------------------------------------------------------------------
print("\n2. The views agree with the raw data")
rows, _ = ai_query("SELECT SUM(revenue) FROM ai.sales")
raw_revenue = admin_value("SELECT SUM(total_amount) FROM raw.sales")
check("total revenue matches", rows and abs(rows[0][0] - raw_revenue) < 1, f"KES {rows[0][0]:,.0f}")
rows, _ = ai_query("SELECT SUM(profit) FROM ai.sale_lines")
raw_profit = admin_value("SELECT SUM(net_amount - quantity * unit_cost) FROM raw.sale_items")
check("total gross profit matches", rows and abs(rows[0][0] - raw_profit) < 1, f"KES {rows[0][0]:,.0f}")
rows, _ = ai_query("SELECT SUM(stock_value) FROM ai.stock")
check("stock value matches the Stock levels page (KES 52.4M)", rows and abs(rows[0][0] - 52_449_965) < 10, f"KES {rows[0][0]:,.0f}")
rows, _ = ai_query("SELECT MIN(sale_hour), MAX(sale_hour) FROM ai.sales WHERE sale_id <> 'SALE00021987'")
check("sale hours are shop local time (08–19)", rows and rows[0] == (8, 19), f"{rows[0] if rows else ''}")

# ---------------------------------------------------------------------------------------
print("\n3. The branch filter works")
rows, _ = ai_query("SELECT string_agg(DISTINCT branch, ',') FROM ai.sales", branches="BR002")
check("only Westlands sales when only BR002 is allowed", rows and rows[0][0] == "Westlands", f"{rows[0][0] if rows else ''}")
for view, column in [("sale_lines", "branch"), ("stock", "branch"), ("stock_count_results", "branch"),
                     ("purchases", "branch"), ("deliveries", "branch"), ("branches", "branch")]:
    rows, _ = ai_query(f"SELECT COUNT(*) FILTER (WHERE {column} <> 'Westlands'), COUNT(*) FROM ai.{view}", branches="BR002")
    check(f"ai.{view}: no other branches", rows and rows[0][0] == 0 and rows[0][1] > 0, f"{rows[0][1]:,} Westlands rows" if rows else "")
rows, _ = ai_query("SELECT COUNT(*) FROM ai.transfers WHERE from_branch <> 'Westlands' AND to_branch <> 'Westlands'", branches="BR002")
check("ai.transfers: only transfers to or from Westlands", rows and rows[0][0] == 0)
# The ready-made views are built on the filtered views, so the filter must carry through
rows, _ = ai_query("SELECT COUNT(*) FILTER (WHERE branch <> 'Westlands'), COUNT(*) FROM ai.branch_months", branches="BR002")
check("ai.branch_months: no other branches", rows and rows[0][0] == 0 and rows[0][1] > 0, f"{rows[0][1]} Westlands months" if rows else "")
rows, _ = ai_query("SELECT COUNT(*) FROM ai.transfer_summary WHERE from_branch <> 'Westlands' AND to_branch <> 'Westlands'", branches="BR002")
check("ai.transfer_summary: only transfers to or from Westlands", rows and rows[0][0] == 0)
rows, _ = ai_query("SELECT (SELECT SUM(revenue) FROM ai.product_months), (SELECT SUM(revenue) FROM ai.sale_lines)", branches="BR002")
check("ai.product_months: adds up to Westlands' revenue only", rows and abs(rows[0][0] - rows[0][1]) < 1, f"KES {rows[0][0]:,.0f}" if rows else "")
rows, _ = ai_query("SELECT (SELECT SUM(revenue) FROM ai.product_months), (SELECT COUNT(*) FROM ai.transfer_summary)")
raw_transfers = admin_value("SELECT COUNT(*) FROM raw.transfers")
check("all branches: product_months adds up to all revenue; one summary row per transfer",
      rows and abs(float(rows[0][0]) - float(raw_revenue)) < 1 and rows[0][1] == raw_transfers,
      f"KES {rows[0][0]:,.0f}, {rows[0][1]} transfers" if rows else "")
rows, error = ai_query("SELECT COUNT(*) FROM ai.sales", branches=None)
check("no branches set means no data (never everything)", error is not None or rows[0][0] == 0, error or f"{rows[0][0]} rows")
rows, _ = ai_query("SELECT COUNT(*) FROM ai.sales", branches="")
check("an empty branch list means no data", rows is not None and rows[0][0] == 0)
rows, _ = ai_query("SELECT COUNT(*) FROM ai.sales", branches="BR999")
check("an unknown branch means no data", rows is not None and rows[0][0] == 0)

# ---------------------------------------------------------------------------------------
print("\n4. The AI login CANNOT see anything else")
for table in ["raw.sales", "raw.sale_items", "raw.customers", "raw.suppliers", "raw.branches"]:
    _, error = ai_query(f"SELECT * FROM {table} LIMIT 1")
    check(f"blocked from {table}", error is not None, error)
_, error = ai_query("SELECT * FROM app.ai_log LIMIT 1")
check("blocked from the audit log (app.ai_log)", error is not None, error)
rows, _ = ai_query("SELECT column_name FROM information_schema.columns WHERE table_schema = 'ai' AND table_name = 'suppliers'")
columns = {r[0] for r in rows or []}
check("supplier phone numbers and e-mails are not in the views", columns and not {"phone", "email", "contact_person"} & columns, ", ".join(sorted(columns)))
rows, _ = ai_query("SELECT column_name FROM information_schema.columns WHERE table_schema = 'ai' AND column_name = 'customer_name'")
check("customer names are not in the views", rows == [])

# ---------------------------------------------------------------------------------------
print("\n5. The AI login CANNOT change anything")
for attempt in ["DELETE FROM ai.sales",
                "UPDATE ai.suppliers SET town = 'x'",
                "INSERT INTO ai.suppliers (supplier) VALUES ('x')",
                "DROP VIEW ai.sales",
                "CREATE TABLE ai.notes (x int)",
                "ALTER ROLE kovela_ai SET statement_timeout = 0"]:
    _, error = ai_query(attempt)
    check(f"refused: {attempt}", error is not None, error)

# ---------------------------------------------------------------------------------------
print("\n6. Limits")
start = time.time()
_, error = ai_query("SELECT pg_sleep(30)")
took = time.time() - start
check("a slow query is stopped after about 5 seconds", error is not None and took < 8, f"stopped after {took:.1f}s: {error}")
with admin.cursor() as cur:
    cur.execute("SELECT rolsuper, rolcreatedb, rolcreaterole, rolconnlimit FROM pg_roles WHERE rolname = 'kovela_ai'")
    superuser, createdb, createrole, limit = cur.fetchone()
check("no special powers (not superuser, can't create databases or logins)", not (superuser or createdb or createrole))
check("at most 3 connections at once", limit == 3, f"limit {limit}")

admin.close()
ai.close()
print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)
