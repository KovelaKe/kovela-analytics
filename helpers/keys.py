"""Reads the private settings: database logins, the Groq key, and whether this copy is the public demo.

WHERE THEY COME FROM
    On a computer:                 .streamlit/secrets.toml (never in git; see secrets.example.toml)
    On Streamlit Community Cloud:  the app's "Secrets" box. Streamlit hands it over as st.secrets,
                                   and there's no file.
    This file tries the file first, then st.secrets, so the same code runs in both places, and in
    the tests and tools, which run without Streamlit.

WHAT'S IN IT
    connect_args(name)   the login [connections.<name>] as arguments for psycopg2.connect()
    groq_key()           the key for fast mode ([groq] api_key), or "" if there isn't one
    public_demo()        True on the public demo website ([app] public_demo = true): the page then
                         hides the owner-only parts, because anyone on the internet can open it
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / ".streamlit" / "secrets.toml"


def settings():
    """Every private setting, as a dictionary. Read fresh each time: tools/setup_ai_db.py rewrites
    the file, and it's tiny."""
    if FILE.exists():
        return tomllib.loads(FILE.read_text(encoding="utf-8"))
    try:
        import streamlit as st
        return st.secrets.to_dict()        # Streamlit Community Cloud
    except Exception:                      # no file and no Streamlit secrets: nothing set
        return {}


def connect_args(name):
    """The login [connections.<name>] as keyword arguments for psycopg2.connect().

    Online databases such as Neon only accept encrypted connections. Their login says so with
    sslmode = "require" (or query = { sslmode = "require" }, the form st.connection reads), and
    that's passed on here. Raises KeyError if the login isn't set.
    """
    login = settings()["connections"][name]
    args = {"host": login["host"], "port": login.get("port", 5432), "dbname": login["database"],
            "user": login["username"], "password": login["password"]}
    sslmode = login.get("sslmode") or (login.get("query") or {}).get("sslmode")
    if sslmode:
        args["sslmode"] = sslmode
    return args


def groq_key():
    """The Groq key for fast mode, or "" when there isn't one (fast mode is then off)."""
    return str((settings().get("groq") or {}).get("api_key", "")).strip()


def public_demo():
    """True when this copy is the public demo website: anyone can open it, so owner-only parts
    (like turning answers into worked examples) are hidden."""
    return bool((settings().get("app") or {}).get("public_demo", False))
