"""Put the demo online: load the demo data into a free Neon database and set up Ask Kovela there.

    python tools/setup_online_db.py

BEFORE YOU RUN IT (docs/GOING_ONLINE.md, "Your steps")
    1. Make a free account and project at https://neon.com (no card needed).
    2. On the project's dashboard press "Connect" and copy the connection string. It looks like
           postgresql://neondb_owner:XXXX@ep-something.aws.neon.tech/neondb?sslmode=require
    3. Optional, for fast mode: a free Groq key from https://console.groq.com/keys
    This script asks for both. You don't paste anything: you COPY each one (Neon's Copy button),
    come back and press Enter, and the script reads it from the clipboard. It then shows the start
    of what it got, with the password hidden, so you can see it worked. (The first version asked
    for them hidden, like a password, and in VS Code's terminal nothing could be pasted or seen.)

WHAT IT DOES, STEP BY STEP
    1. Connects to Neon and looks at what's there: nothing yet, exactly the demo data, or
       something else (then it stops, so it never overwrites data it doesn't recognise).
    2. Loads the demo data (data/kovela_analytics_demo.dump) with PostgreSQL's pg_restore.
       Skipped when the demo data is already there.
    3. Sets up Ask Kovela there exactly as on this computer (tools/setup_ai_db.py): the ai views,
       the audit table, and the AI's own read-only login, kovela_ai, with a new random password.
    4. Creates a LIMITED login for the website itself, kovela_app: it can read the raw tables and
       write the audit log, nothing else. The website never uses Neon's owner login, so even if
       the website were misused, nobody could change or delete the data through it.
    5. Checks both logins can do what they need, and can't do what they mustn't.
    6. Writes .streamlit/secrets.online.toml (kept out of git): everything to paste into
       Streamlit Community Cloud's "Secrets" box. Passwords are never printed on the screen, and
       Neon's owner password isn't saved anywhere.

Safe to run again: it gives the two logins new passwords and rebuilds the ai views. No data is lost.

For testing on this computer (tests only): --allow-local lets it use a local database, and
--role-suffix _test gives the logins other names, so the real kovela_ai login isn't touched.
"""

import argparse
import datetime as dt
import glob
import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import psycopg2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))      # so "helpers" and "tools" can be imported when run from anywhere

from helpers.ai import modes                         # noqa: E402  (the demo data's fingerprint)
from tools.setup_ai_db import check, install         # noqa: E402  (the same AI setup as on this computer)

DUMP = ROOT / "data" / "kovela_analytics_demo.dump"
OUT = ROOT / ".streamlit" / "secrets.online.toml"
LOCAL = {"localhost", "127.0.0.1", "::1"}


# ---------------------------------------------------------------------------------------
# Reading what was pasted
# ---------------------------------------------------------------------------------------

def login_from_url(url):
    """Neon's connection string -> psycopg2.connect() arguments. Raises ValueError if it isn't one."""
    parts = urlparse(url.strip())
    if parts.scheme not in ("postgres", "postgresql") or not (parts.hostname and parts.username and parts.password):
        raise ValueError("That doesn't look like a connection string. It should start with postgresql:// "
                         "(copy it from Neon's \"Connect\" button).")
    query = parse_qs(parts.query)
    return {"host": parts.hostname, "port": parts.port or 5432, "dbname": parts.path.lstrip("/") or "neondb",
            "user": unquote(parts.username), "password": unquote(parts.password),
            "sslmode": query.get("sslmode", ["require"])[0]}


def from_clipboard():
    """The text that was just copied, or "" if it can't be read. Uses tkinter, which comes with
    Python on Windows and Mac, so nothing extra is installed."""
    try:
        import tkinter
        window = tkinter.Tk()
        window.withdraw()                    # no window appears
        try:
            return window.clipboard_get().strip()
        finally:
            window.destroy()
    except Exception:
        return ""


def hide_password(url):
    """postgresql://neondb_owner:SECRET@ep-x.neon.tech/neondb -> postgresql://neondb_owner:****@ep-x.neon.tech/neondb"""
    parts = urlparse(url)
    return url.replace(f":{parts.password}@", ":****@") if parts.password else url


def get_neon_url():
    """Neon's connection string: read from the clipboard after the person presses Enter. If the
    clipboard holds something else, they can copy it again, or paste it (visibly) instead."""
    if os.environ.get("NEON_URL") is not None:       # the tests pass it this way
        return os.environ["NEON_URL"]
    input("In Neon: press Connect, then Copy the connection string.\n"
          "Then come back here and press Enter... ")
    text = from_clipboard()
    while not text.startswith(("postgres://", "postgresql://")):
        print("  What you copied isn't a connection string (it should start with postgresql://).")
        typed = input("  Copy it again and press Enter, or paste it here (right-click or Ctrl+V) and press Enter: ").strip()
        text = typed or from_clipboard()
    print(f"  Got it: {hide_password(text)}")
    return text


def get_groq_key():
    """The Groq key the same way, or "" to skip (fast mode then stays off; add it later)."""
    if os.environ.get("GROQ_API_KEY") is not None:   # the tests pass it this way
        return os.environ["GROQ_API_KEY"].strip()
    while True:
        typed = input("\nOptional, for Fast mode: copy your Groq key (it starts with gsk_), then press Enter.\n"
                      "No key yet? Type s and press Enter to skip: ").strip()
        if typed.lower() in ("s", "skip"):
            print("  Skipped: Fast mode stays off for now.")
            return ""
        key = typed if typed.startswith("gsk_") else from_clipboard()
        if key.startswith("gsk_"):
            print(f"  Got it: gsk_...{key[-4:]}")
            return key
        print("  What you copied isn't a Groq key (it should start with gsk_).")


# ---------------------------------------------------------------------------------------
# Step 1: what's in the database already?
# ---------------------------------------------------------------------------------------

def what_is_there(admin):
    """'empty', 'demo' (exactly the demo data) or 'other' (something else: don't touch it)."""
    con = psycopg2.connect(**admin, connect_timeout=15)
    try:
        with con.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'raw'")
            if cur.fetchone()[0] == 0:
                return "empty"
            try:
                cur.execute("SELECT branch_name FROM raw.branches ORDER BY branch_name")
                names = [row[0] for row in cur.fetchall()]
                cur.execute("SELECT (SELECT COUNT(*) FROM raw.sales), (SELECT COUNT(*) FROM raw.sale_items)")
                sales, lines = cur.fetchone()
            except psycopg2.Error:
                return "other"
        same = (names, sales, lines) == (modes.DEMO_BRANCHES, modes.DEMO_SALES, modes.DEMO_SALE_LINES)
        return "demo" if same else "other"
    finally:
        con.close()


# ---------------------------------------------------------------------------------------
# Step 2: load the demo data
# ---------------------------------------------------------------------------------------

def find_pg_restore():
    """PostgreSQL's restore program: on the PATH, or in the usual Windows install folder (newest version)."""
    found = shutil.which("pg_restore")
    if found:
        return found
    candidates = glob.glob("C:/Program Files/PostgreSQL/*/bin/pg_restore.exe")
    candidates.sort(key=lambda p: int(Path(p).parts[-3]) if Path(p).parts[-3].isdigit() else 0)
    return candidates[-1] if candidates else None


def load_demo(admin):
    """Restore the demo backup into the online database.

    --no-owner / --no-privileges: the backup names this computer's logins (postgres), which don't
    exist on Neon, so the tables simply belong to whoever loads them. --exit-on-error: stop at the
    first problem rather than half-load. The password goes in through the environment, not the
    command line, so it never shows in the list of running programs.
    """
    program = find_pg_restore()
    if not program:
        sys.exit("! Can't find pg_restore. It comes with PostgreSQL: install PostgreSQL 18, then run this again.")
    command = [program, "--no-owner", "--no-privileges", "--exit-on-error",
               "--host", admin["host"], "--port", str(admin["port"]), "--username", admin["user"],
               "--dbname", admin["dbname"], str(DUMP)]
    env = {**os.environ, "PGPASSWORD": admin["password"], "PGSSLMODE": admin.get("sslmode", "require")}
    finished = subprocess.run(command, env=env, capture_output=True, text=True)
    if finished.returncode != 0:
        sys.exit("! Loading the demo data failed:\n" + (finished.stderr or finished.stdout).strip()[-1500:])


# ---------------------------------------------------------------------------------------
# Step 4: the website's own limited login
# ---------------------------------------------------------------------------------------

def make_app_login(admin, app_role):
    """Create the website's login (or give it a new password). It may only read the raw tables and
    write the audit log. Returns its new random password."""
    password = secrets.token_urlsafe(24)
    con = psycopg2.connect(**admin)
    try:
        with con, con.cursor() as cur:      # one transaction: all of it, or none of it
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (app_role,))
            if cur.fetchone():
                print(f"- {app_role} login exists: giving it a new password")
                cur.execute(f"ALTER ROLE {app_role} WITH LOGIN PASSWORD %s", (password,))
            else:
                print(f"- creating the {app_role} login (the website's own, limited login)")
                cur.execute(f"CREATE ROLE {app_role} WITH LOGIN PASSWORD %s "
                            "NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT CONNECTION LIMIT 20", (password,))
            for statement in (
                f"GRANT USAGE ON SCHEMA raw TO {app_role}",                    # the dashboard reads the data...
                f"GRANT SELECT ON ALL TABLES IN SCHEMA raw TO {app_role}",
                f"GRANT USAGE ON SCHEMA app TO {app_role}",                    # ...and Ask Kovela writes its audit log
                f"GRANT SELECT, INSERT, UPDATE ON app.ai_log TO {app_role}",
                f"GRANT USAGE ON SEQUENCE app.ai_log_id_seq TO {app_role}",
                f"ALTER ROLE {app_role} SET statement_timeout = '30s'",         # no query can hog the free database
            ):
                cur.execute(statement)
    finally:
        con.close()
    return password


def check_app_login(admin, app_role, password):
    """Log in AS the website and try what it needs (must work) and what it mustn't do (must fail)."""
    con = psycopg2.connect(**{**admin, "user": app_role, "password": password})
    try:
        with con.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM raw.sales")
            print(f"- check: {app_role} can read the data ({cur.fetchone()[0]:,} sales)")
            cur.execute("INSERT INTO app.ai_log (username, branches, question, status, attempts, seconds) "
                        "VALUES (NULL, '', 'setup check', 'declined', 0, 0) RETURNING id")
            print(f"- check: {app_role} can write the audit log (the test row isn't kept)")
        con.rollback()
        for what, sql in (("change the data", "DELETE FROM raw.sales"),
                          ("create tables", "CREATE TABLE raw.not_allowed (id int)"),
                          ("read the AI's views", "SELECT * FROM ai.data_dates")):
            try:
                with con.cursor() as cur:
                    cur.execute(sql)
                con.rollback()
                sys.exit(f"! PROBLEM: {app_role} was able to {what}. It should not be.")
            except psycopg2.Error as error:
                con.rollback()
                print(f"- check: {app_role} can't {what} ({error.pgerror.strip().splitlines()[0]})")
    finally:
        con.close()


# ---------------------------------------------------------------------------------------
# Step 6: the settings to paste into Streamlit Cloud
# ---------------------------------------------------------------------------------------

def secrets_text(admin, app_role, app_password, ai_role, ai_password, groq_key):
    """The whole "Secrets" box, as text. (A TOML string is quoted the same way as a JSON string.)"""
    q = json.dumps

    def login(title, comment, user, password):
        return (f"# {comment}\n[connections.{title}]\n"
                f'dialect = "postgresql"\nhost = {q(admin["host"])}\nport = {admin["port"]}\n'
                f"database = {q(admin['dbname'])}\nusername = {q(user)}\npassword = {q(password)}\n"
                f"query = {{ sslmode = {q(admin.get('sslmode', 'require'))} }}\n")

    groq = (f"[groq]\napi_key = {q(groq_key)}\n" if groq_key else
            "# [groq]\n# api_key = \"gsk_...\"   # add a free key from https://console.groq.com/keys for fast mode\n")
    return (
        "# Paste ALL of this into Streamlit Community Cloud: your app -> Settings -> Secrets, then Save.\n"
        f"# Written by tools/setup_online_db.py on {dt.date.today():%d %b %Y}. PRIVATE: never share it or put it in git.\n\n"
        + login("kovela", "The website's own login: reads the demo data and writes the audit log. Nothing else.",
                app_role, app_password)
        + "\n"
        + login("kovela_ai", "Ask Kovela's login: read-only, and only the ai views.", ai_role, ai_password)
        + "\n# Fast mode: the bigger cloud model (only ever allowed on the demo data)\n" + groq
        + "\n# This is the public demo website: hide the owner-only parts of Ask Kovela\n[app]\npublic_demo = true\n"
    )


# ---------------------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Load the demo into Neon and set up Ask Kovela there.")
    parser.add_argument("--allow-local", action="store_true", help="tests only: allow a database on this computer")
    parser.add_argument("--role-suffix", default="", help="tests only: e.g. _test, so the real logins aren't touched")
    parser.add_argument("--out", default=str(OUT), help="where to write the Secrets text")
    options = parser.parse_args()
    ai_role, app_role = "kovela_ai" + options.role_suffix, "kovela_app" + options.role_suffix

    print("Kovela: put the demo online\n")
    try:
        admin = login_from_url(get_neon_url())
    except ValueError as problem:
        sys.exit(f"! {problem}")
    if admin["host"] in LOCAL and not options.allow_local:
        sys.exit("! That's a database on this computer. Copy the connection string from Neon instead.")
    groq_key = get_groq_key()

    print(f"\n1. Looking at the online database ({admin['host']})")
    try:
        state = what_is_there(admin)
    except psycopg2.Error as error:
        sys.exit(f"! Couldn't connect: {str(error).strip().splitlines()[0]}")
    if state == "other":
        sys.exit("! That database already holds other data, so nothing was changed. "
                 "Use a new, empty Neon project for the demo.")
    print("- it already holds the demo data" if state == "demo" else "- it's empty")

    print("\n2. Loading the demo data")
    if state == "empty":
        load_demo(admin)
        if what_is_there(admin) != "demo":
            sys.exit("! The data loaded, but it doesn't match the demo exactly. Nothing else was changed.")
        print("- loaded, and it matches the demo data exactly (5 branches, "
              f"{modes.DEMO_SALES:,} sales, {modes.DEMO_SALE_LINES:,} sale lines)")
    else:
        print("- already there: skipped")

    print("\n3. Setting up Ask Kovela (the ai views, the audit table, the AI's read-only login)")
    from helpers import client
    ai_password, all_branches = install(admin, client.BRANCH_PREFIX, ai_role=ai_role)
    check(admin, ai_password, all_branches, ai_role=ai_role)

    print("\n4. The website's own limited login")
    app_password = make_app_login(admin, app_role)

    print("\n5. Checking it")
    check_app_login(admin, app_role, app_password)

    print("\n6. Writing the settings to paste into Streamlit Cloud")
    out = Path(options.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(secrets_text(admin, app_role, app_password, ai_role, ai_password, groq_key), encoding="utf-8")
    print(f"- saved {out} (private; kept out of git). Passwords aren't shown here.")
    con = psycopg2.connect(**admin)
    try:
        with con.cursor() as cur:
            cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
            print(f"- the online database now uses {cur.fetchone()[0]} (Neon's free plan allows 0.5 GB)")
    finally:
        con.close()
    print("\nDone. Next: open that file, copy everything in it, and paste it into Streamlit Cloud "
          "(docs/GOING_ONLINE.md, \"Your steps\").")


if __name__ == "__main__":
    main()
