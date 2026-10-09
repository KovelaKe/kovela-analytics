"""Ask Kovela's two modes, and the lock that keeps a real client's data private.

THE TWO MODES
    private   client.toml [ai] model, on this computer through Ollama. Nothing leaves the computer.
              About 30 seconds an answer on an ordinary laptop; a second or two with a GPU.
    fast      client.toml [ai] fast_model on Groq (a cloud service that runs open models very
              fast). A few seconds an answer. The question, the worked examples and the result
              rows ARE sent to Groq, so it's only for the fictional demo data.

THE LOCK: why a real client's data can't go to Groq by mistake
    Fast mode is only offered on the page, and llm.chat() only sends anything to Groq, when ALL
    of these are true:
      1. client.toml says demo = true          (a person has declared this is the demo)
      2. the database really is the demo one   (its branches, sales and sale lines match the
                                                Central Pharmacy demo data exactly; a real
                                                client's data won't)
      3. a Groq key is set                     ([groq] api_key in the private settings)
    Check 2 asks the database once and remembers the answer. Copying this project for a client
    and forgetting to change client.toml still can't switch fast mode on: their data fails check 2.

WHAT THE PAGE USES
    available()       {"fast": (True/False, why not), "private": (True/False, why not)}
    starting_mode()   the mode to start in: client.toml [ai] mode if it's available
    LABEL, ABOUT      the words on the switch, and the line under it
"""

import psycopg2

from helpers import client, keys
from helpers.ai import llm

MODES = ("fast", "private")      # the order on the switch

LABEL = {"fast": "Fast", "private": "Private"}
ABOUT = {
    "fast": "A bigger model in the cloud (Groq) answers in seconds. Your question and the result rows "
            "go to Groq, so this mode only works on the fictional demo data.",
    "private": "The model runs on this computer. Nothing leaves it, which is how a real pharmacy's "
               "data stays private. Slower on an ordinary laptop.",
}

# The demo data's fingerprint (data/kovela_analytics_demo.dump)
DEMO_BRANCHES = ["Central Pharmacy CBD", "Central Pharmacy Kisumu", "Central Pharmacy Mombasa",
                 "Central Pharmacy Nakuru", "Central Pharmacy Westlands"]
DEMO_SALES = 21987
DEMO_SALE_LINES = 66024

_demo_checked = {}               # remembers check 2: {"answer": True/False}


def is_demo_data():
    """Check 2: is the database exactly the fictional demo data? Asked once, then remembered."""
    if "answer" not in _demo_checked:
        _demo_checked["answer"] = _fingerprint() == (DEMO_BRANCHES, DEMO_SALES, DEMO_SALE_LINES)
    return _demo_checked["answer"]


def _fingerprint():
    """(branch names, number of sales, number of sale lines), read with the app's own login.
    None if the database can't be reached: then it isn't treated as the demo."""
    try:
        connection = psycopg2.connect(**keys.connect_args("kovela"), connect_timeout=5)
    except (KeyError, OSError, psycopg2.Error):
        return None
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT branch_name FROM raw.branches ORDER BY branch_name")
            names = [row[0] for row in cursor.fetchall()]
            cursor.execute("SELECT (SELECT COUNT(*) FROM raw.sales), (SELECT COUNT(*) FROM raw.sale_items)")
            sales, lines = cursor.fetchone()
        return names, sales, lines
    except psycopg2.Error:
        return None
    finally:
        connection.close()


def fast_ready():
    """(True, "") if fast mode may be used here, else (False, the reason in plain words)."""
    if not client.DEMO:
        return False, "Fast mode is only for the demo data, and client.toml says this isn't the demo."
    if not is_demo_data():
        return False, "This database isn't the demo data, so fast mode is off: the data stays on this computer."
    if not keys.groq_key():
        return False, "Fast mode needs a Groq key ([groq] api_key in the private settings)."
    return True, ""


def available():
    """Which modes can be used right now, each with the reason when it can't."""
    return {"fast": fast_ready(), "private": llm.is_running()}


def starting_mode(usable):
    """The mode to start in: client.toml [ai] mode if it's usable, otherwise the first that is."""
    return client.AI_MODE if client.AI_MODE in usable else usable[0]
