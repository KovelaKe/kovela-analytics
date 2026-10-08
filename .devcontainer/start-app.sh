#!/usr/bin/env bash
# Starts Kovela Analytics in the background every time the sandbox starts (devcontainer.json
# "postStartCommand"), whether or not anyone has the code editor open. Testers who only want the
# dashboard can then open its address directly. The app's output goes to /tmp/kovela-app.log.
cd "$(dirname "$0")/.."

if pgrep -f "streamlit run app.py" > /dev/null; then
  echo "Kovela Analytics is already running on port 8501."
  exit 0
fi

nohup python -m streamlit run app.py \
  --server.headless true --server.port 8501 \
  --server.enableCORS false --server.enableXsrfProtection false \
  > /tmp/kovela-app.log 2>&1 &
echo "Kovela Analytics is starting on port 8501 (log: /tmp/kovela-app.log)."
