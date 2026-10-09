"""Reads client.toml: the client's name, opening hours and payment methods."""

import tomllib
from pathlib import Path
from urllib.parse import urlparse

_settings = tomllib.loads(Path(__file__).parent.parent.joinpath("client.toml").read_text(encoding="utf-8"))

NAME = _settings["name"]
DEMO = _settings.get("demo", False)
BRANCH_PREFIX = _settings.get("branch_prefix", "")
OPEN_HOURS = range(*_settings.get("opening_hours", [0, 24]))
PAYMENTS = _settings.get("payments", {})
STOCK_LOW_DAYS = _settings.get("stock", {}).get("low_days", 30)
STOCK_HIGH_DAYS = _settings.get("stock", {}).get("high_days", 90)
STOCK_VERY_HIGH_DAYS = _settings.get("stock", {}).get("very_high_days", 180)
TRANSIT_DAYS = _settings.get("transfers", {}).get("transit_days", 2)
MIN_TRANSFER_SAVING = _settings.get("transfers", {}).get("min_saving", 5000)
_suppliers = _settings.get("suppliers", {})
FILL_TARGET = _suppliers.get("fill_target", 0.95)
ON_TIME_TARGET = _suppliers.get("on_time_target", 0.90)
MIN_SHELF_LIFE_DAYS = _suppliers.get("min_shelf_life_days", 180)
PRICE_GAP_WATCH = _suppliers.get("price_gap_watch", 0.05)
PRICE_GAP_POOR = _suppliers.get("price_gap_poor", 0.10)

# Ask Kovela settings. The limits are kept within safe bounds whatever the file says.
_ai = _settings.get("ai", {})
AI_MODEL = _ai.get("model", "qwen3:4b-instruct")
AI_EMBED_MODEL = _ai.get("embed_model", "nomic-embed-text")
AI_OLLAMA_URL = _ai.get("ollama_url", "http://localhost:11434")
AI_CONTEXT = int(_ai.get("context_words", 8192))
AI_MAX_ROWS = min(max(int(_ai.get("max_rows", 1000)), 1), 5000)
AI_TIME_LIMIT_SECONDS = min(max(int(_ai.get("time_limit_seconds", 5)), 1), 30)
AI_ATTEMPTS = min(max(int(_ai.get("attempts", 3)), 1), 5)
AI_KNOWLEDGE = list(_ai.get("knowledge", ["examples", "names"]))
AI_GLOSSARY_IN_INSTRUCTIONS = bool(_ai.get("glossary_in_instructions", True))
AI_SELF_CHECK = bool(_ai.get("self_check", False))
# The two modes (see client.toml and helpers/ai/modes.py)
AI_MODE = _ai.get("mode", "private") if _ai.get("mode") in ("private", "fast") else "private"
AI_FAST_MODEL = _ai.get("fast_model", "openai/gpt-oss-120b")
AI_FAST_URL = _ai.get("fast_url", "https://api.groq.com/openai/v1").rstrip("/")
AI_FAST_EMBED_MODEL = _ai.get("fast_embed_model", "nomic-ai/nomic-embed-text-v1.5-Q")
if urlparse(AI_FAST_URL).scheme != "https":      # the key and the data must travel encrypted
    raise RuntimeError("client.toml [ai] fast_url must start with https://")


def short_branch(name):
    """'Central Pharmacy CBD' -> 'CBD'."""
    return name.removeprefix(BRANCH_PREFIX) if BRANCH_PREFIX else name


def payment(method):
    """(display name, 'now' or 'later') for a payment method code like 'MPESA'.

    A method missing from client.toml is shown as-is and counted as paid at the till.
    """
    info = PAYMENTS.get(method, {})
    return info.get("name", str(method).title()), info.get("paid", "now")


def demo_note():
    return f"Demo data for {NAME}." if DEMO else ""
