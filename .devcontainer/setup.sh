#!/usr/bin/env bash
# The sandbox's one-time set-up. Runs automatically when a codespace is first created
# (devcontainer.json "postCreateCommand"); the sandbox opens when it has finished.
#
# It does, in order, what a person would do by hand on a laptop (README.md, "Run it"):
#   1. install the Python packages
#   2. write a sandbox-only database login (.streamlit/secrets.toml; never shared)
#   3. wait for the demo data to finish loading (db-init/10-load-demo-data.sh does the loading)
#   4. download the two AI models into Ollama, inside the cloud machine (about 2.8 GB)
#   5. create the AI's own read-only database login and safe views (tools/setup_ai_db.py)
#   6. build the lookup index (tools/build_ai_index.py)
#   7. run the quick safety tests, so a broken sandbox is noticed straight away
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1/7 Installing the Python packages"
python -m pip install --user --quiet --disable-pip-version-check -r requirements.txt

echo "== 2/7 Writing the sandbox's database login"
if [ ! -f .streamlit/secrets.toml ]; then
  cat > .streamlit/secrets.toml <<'TOML'
# Sandbox only, written by .devcontainer/setup.sh. The sandbox holds demo data, and this database
# can't be reached from outside it. On a real installation, use your own strong password.
[connections.kovela]
dialect = "postgresql"
host = "localhost"
port = 5432
database = "kovela_analytics"
username = "postgres"
password = "kovela-sandbox"
TOML
fi

echo "== 3/7 Waiting for the demo data to load"
python - <<'PY'
import time
import psycopg2
for _ in range(150):
    try:
        with psycopg2.connect(host="localhost", port=5432, dbname="kovela_analytics",
                              user="postgres", password="kovela-sandbox") as c, c.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM raw.sales")
            sales = cur.fetchone()[0]
            if sales:
                print(f"   {sales:,} sales loaded")
                break
    except Exception:
        pass
    time.sleep(2)
else:
    raise SystemExit("The demo data didn't load. Look at the 'db' container's log.")
PY

echo "== 4/7 Downloading the AI models (about 2.8 GB; a few minutes)"
python - <<'PY'
import sys, time
sys.path.insert(0, ".")
import ollama
from helpers import client
for _ in range(60):                                    # wait for Ollama to start
    try:
        ollama.list()
        break
    except Exception:
        time.sleep(2)
for model in (client.AI_MODEL, client.AI_EMBED_MODEL):
    print(f"   {model}", flush=True)
    last = ""
    for progress in ollama.pull(model, stream=True):
        status = progress.status or ""
        if status != last and not status.startswith("pulling "):
            print(f"     {status}", flush=True)
        last = status
PY

echo "== 5/7 Creating the AI's read-only database login and safe views"
python tools/setup_ai_db.py

echo "== 6/7 Building the lookup index"
python tools/build_ai_index.py

echo "== 7/7 Quick safety tests"
python tests/test_ai_database.py | tail -1
python tests/test_ai_redteam.py | tail -1

echo
echo "Ready. Kovela Analytics opens on port 8501 (see the PORTS tab if it doesn't open by itself)."
