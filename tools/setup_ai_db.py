"""Set up the database side of Ask Kovela.

Run it once per installation (and again whenever db/ai_setup.sql changes):

    python tools/setup_ai_db.py

WHAT IT DOES, STEP BY STEP
  1. Connects with the administrator login from .streamlit/secrets.toml ([connections.kovela]).
  2. Creates the AI's own database login, "kovela_ai", or resets its password if it already exists.
     The password is random and long, and nobody needs to know it: it's saved straight into
     secrets.toml under [connections.kovela_ai], where the app reads it.
  3. Runs db/ai_setup.sql, which builds the "ai" safe views, the "app.ai_log" audit table, and
     gives kovela_ai permission to read the ai views, and nothing else.
     Before running it, it fills in {{BRANCH_PREFIX}} with this client's prefix from client.toml.
  4. Checks the result by logging in AS kovela_ai and confirming that it CAN read an ai view and
     CANNOT read a raw table.

Everything in steps 2–3 happens in ONE transaction: if anything fails, nothing is changed.
"""

import re
import secrets
import sys
import tomllib
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parent.parent
SECRETS = ROOT / ".streamlit" / "secrets.toml"
SQL_FILE = ROOT / "db" / "ai_setup.sql"
AI_ROLE = "kovela_ai"


def sql_literal(text):
    """Turn Python text into a safe SQL string literal: Central Pharmacy -> 'Central Pharmacy '.

    Single quotes are doubled, which is how SQL writes a quote inside a string.
    """
    return "'" + text.replace("'", "''") + "'"


def save_ai_login(admin, password):
    """Write (or replace) the [connections.kovela_ai] section in secrets.toml.

    The rest of the file (including the administrator login) is left exactly as it was.
    """
    text = SECRETS.read_text(encoding="utf-8")
    # Remove an old [connections.kovela_ai] block, if there is one: from its header up to the
    # next [section] header or the end of the file.
    text = re.sub(r"\n*\[connections\.kovela_ai\].*?(?=\n\[|\Z)", "", text, flags=re.S).rstrip() + "\n"
    text += (
        "\n# The Ask Kovela AI's own login: read-only, can only see the ai views.\n"
        "# Written by tools/setup_ai_db.py. Re-running that script replaces this password.\n"
        "[connections.kovela_ai]\n"
        f'dialect = "postgresql"\n'
        f'host = "{admin["host"]}"\n'
        f'port = {admin["port"]}\n'
        f'database = "{admin["database"]}"\n'
        f'username = "{AI_ROLE}"\n'
        f'password = "{password}"\n'
    )
    SECRETS.write_text(text, encoding="utf-8")


def main():
    # --- Read the settings ------------------------------------------------------------
    admin = tomllib.loads(SECRETS.read_text(encoding="utf-8"))["connections"]["kovela"]
    client = tomllib.loads((ROOT / "client.toml").read_text(encoding="utf-8"))
    prefix = client.get("branch_prefix", "")

    # --- Fill in the client-specific parts of the SQL ------------------------------------
    sql = SQL_FILE.read_text(encoding="utf-8").replace("{{BRANCH_PREFIX}}", sql_literal(prefix))

    # token_urlsafe(24) gives a 32-character random password made of letters, digits, - and _
    password = secrets.token_urlsafe(24)

    # --- Steps 2 and 3, as one transaction --------------------------------------------------
    con = psycopg2.connect(
        host=admin["host"], port=admin["port"], dbname=admin["database"],
        user=admin["username"], password=admin["password"],
    )
    try:
        with con:  # "with con" commits at the end, or rolls everything back if there's an error
            with con.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (AI_ROLE,))
                if cur.fetchone():
                    print(f"- {AI_ROLE} login exists: giving it a new password")
                    cur.execute(f"ALTER ROLE {AI_ROLE} WITH LOGIN PASSWORD %s", (password,))
                else:
                    print(f"- creating the {AI_ROLE} login")
                    # NOSUPERUSER / NOCREATEDB / NOCREATEROLE: it can't gain any special powers.
                    # NOINHERIT: it can't borrow another role's permissions.
                    # CONNECTION LIMIT 3: it can't flood the database with connections.
                    cur.execute(
                        f"CREATE ROLE {AI_ROLE} WITH LOGIN PASSWORD %s "
                        "NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT CONNECTION LIMIT 3",
                        (password,),
                    )
                print("- building the ai views, the audit table and the permissions (db/ai_setup.sql)")
                cur.execute(sql)
                # Every branch id, for the check in step 4 (an owner is allowed to see them all)
                cur.execute("SELECT string_agg(source_id, ',' ORDER BY source_id) FROM raw.branches")
                all_branches = cur.fetchone()[0]
    finally:
        con.close()

    save_ai_login(admin, password)
    print("- saved the kovela_ai login in .streamlit/secrets.toml")

    # --- Step 4: check it, logged in AS the AI ------------------------------------------------
    ai = psycopg2.connect(
        host=admin["host"], port=admin["port"], dbname=admin["database"],
        user=AI_ROLE, password=password,
    )
    try:
        with ai.cursor() as cur:
            # Allow every branch for this check, the way the app will for an owner
            cur.execute("SELECT set_config('kovela.branches', %s, true)", (all_branches,))
            cur.execute("SELECT COUNT(*) FROM ai.sales")
            print(f"- check: kovela_ai can read ai.sales ({cur.fetchone()[0]:,} sales)")
        ai.rollback()
        with ai.cursor() as cur:
            try:
                cur.execute("SELECT COUNT(*) FROM raw.sales")
                print("! PROBLEM: kovela_ai can read raw.sales. It should not be able to.")
                sys.exit(1)
            except psycopg2.Error as error:
                print(f"- check: kovela_ai is blocked from raw.sales ({error.pgerror.strip().splitlines()[0]})")
        ai.rollback()
    finally:
        ai.close()
    print("Done.")


if __name__ == "__main__":
    main()
