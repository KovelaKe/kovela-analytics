"""Show PRIVATE mode to someone far away, for free: a temporary web link to this computer's dashboard.

    python tools/share_private_demo.py               # a link that closes itself after 2 hours
    python tools/share_private_demo.py --minutes 30  # or sooner

WHAT IT DOES, STEP BY STEP
    1. SAFETY FIRST: it only shares the fictional demo data. It uses the same check as fast mode's
       lock (helpers/ai/modes.py): client.toml says demo = true AND the database is exactly the
       demo data. A real client's data is never shared this way.
    2. Starts the dashboard (streamlit run app.py) if it isn't already running on port 8501.
    3. The first time, downloads Cloudflare's free tunnel program (cloudflared) into tools/bin/
       (kept out of git). No Cloudflare account is needed: it opens a "quick tunnel".
    4. Opens the tunnel to the DASHBOARD ONLY (port 8501). Ollama (port 11434) is never shared: a
       visitor reaches the AI only through the dashboard, with every check in place.
    5. Prints the link (https://<random words>.trycloudflare.com). Send it to the person.
    6. Closes the link when you press Ctrl+C, or by itself after --minutes (default 120), so it's
       never left open by mistake. If this script started the dashboard, it stops it too.

WHAT THE VISITOR SEES
    The whole dashboard and Ask Kovela, answered by the model on THIS computer (private mode:
    nothing leaves it except the finished page). It only works while this computer is on and this
    script is running. Answers take about as long as on the laptop, one question at a time.
"""

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))      # so "helpers" can be imported when run from anywhere

from helpers import client         # noqa: E402
from helpers.ai import modes       # noqa: E402

BIN = ROOT / "tools" / "bin"
DOWNLOADS = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
LINK = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def dashboard_is_up(port):
    """Does Streamlit answer on this port? (It has a health check address for exactly this.)"""
    try:
        return httpx.get(f"http://localhost:{port}/_stcore/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


def start_dashboard(port):
    """Start the dashboard in the background and wait (up to a minute) until it answers."""
    print(f"- starting the dashboard on port {port}")
    process = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless", "true",
                                "--server.port", str(port)], cwd=ROOT,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if dashboard_is_up(port):
            return process
        time.sleep(1)
    process.terminate()
    sys.exit("! The dashboard didn't start. Try: streamlit run app.py, and look for an error.")


def cloudflared():
    """The tunnel program: already installed, already downloaded, or downloaded now (about 60 MB)."""
    found = shutil.which("cloudflared")
    if found:
        return found
    system, machine = platform.system(), platform.machine().lower()
    arch = "arm64" if machine in ("arm64", "aarch64") else "amd64"
    if system == "Windows":
        name, target = f"cloudflared-windows-{arch}.exe", BIN / "cloudflared.exe"
    elif system == "Linux":
        name, target = f"cloudflared-linux-{arch}", BIN / "cloudflared"
    else:
        sys.exit("! On a Mac, install it once with: brew install cloudflared   then run this again.")
    if not target.exists():
        print("- downloading Cloudflare's tunnel program (once; about 55 MB)")
        BIN.mkdir(parents=True, exist_ok=True)
        download(DOWNLOADS + name, target)
        target.chmod(0o755)
    return str(target)


def download(url, target, attempts=10):
    """Download a big file that survives a slow or broken connection: if the server cuts it off
    (measured on the development laptop: cut at 20 of 55 MB), it carries on from where it stopped
    (an HTTP "Range" request) instead of starting again. The unfinished file is kept as .partial,
    so running the script again also carries on.

    If the internet drops for a while, it waits a little longer before each new try (5 s, 10 s,
    15 s … up to 30 s: about 4 minutes in all), and any progress resets the count. (Measured: eight
    quick tries 3 seconds apart weren't enough to ride out a short drop.)"""
    partial = target.with_suffix(".partial")
    attempt = 0
    while True:
        have = partial.stat().st_size if partial.exists() else 0
        problem = "the connection closed early"
        try:
            headers = {"Range": f"bytes={have}-"} if have else {}
            with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=60) as response:
                if response.status_code == 416:            # "nothing left to send": it's complete
                    break
                response.raise_for_status()
                if have and response.status_code != 206:    # the server ignored "carry on": start again
                    have = 0
                total = have + int(response.headers.get("content-length", 0))
                with partial.open("ab" if have else "wb") as file:
                    for block in response.iter_bytes():
                        file.write(block)
            if total and partial.stat().st_size >= total:
                break
        except httpx.HTTPError as error:
            problem = type(error).__name__
        now = partial.stat().st_size if partial.exists() else 0
        attempt = 0 if now > have else attempt + 1        # progress was made: start counting again
        if attempt >= attempts:
            sys.exit("! The download kept failing. Check the internet connection and run this again: "
                     "it carries on from where it stopped.")
        wait = min(5 * max(attempt, 1), 30)
        print(f"  interrupted at {now / 1e6:.0f} MB ({problem}): carrying on in {wait} s")
        time.sleep(wait)
    partial.replace(target)


def open_tunnel(program, port):
    """Start the quick tunnel to the dashboard's port, and wait (up to a minute) for its link."""
    process = subprocess.Popen([program, "tunnel", "--url", f"http://localhost:{port}", "--no-autoupdate"],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                               errors="replace")
    found = {}

    def read():                                  # cloudflared writes the link in its log
        for line in process.stdout:
            match = LINK.search(line)
            if match and "link" not in found:
                found["link"] = match.group(0)

    threading.Thread(target=read, daemon=True).start()
    for _ in range(60):
        if "link" in found:
            return process, found["link"]
        if process.poll() is not None:
            break
        time.sleep(1)
    process.terminate()
    sys.exit("! Cloudflare didn't give a link. Check the internet connection and try again.")


def main():
    parser = argparse.ArgumentParser(description="Share this computer's dashboard (private mode) through a temporary link.")
    parser.add_argument("--minutes", type=float, default=120, help="close the link by itself after this long (default 120)")
    parser.add_argument("--port", type=int, default=8501, help="the dashboard's port (default 8501)")
    options = parser.parse_args()

    print("Kovela: share private mode through a temporary link\n")
    # --- 1. Only ever the fictional demo data ------------------------------------------------
    if not (client.DEMO and modes.is_demo_data()):
        sys.exit("! This only shares the fictional demo data, and this database isn't it. Nothing was shared.")
    print("- checked: this is the fictional demo data")
    ollama_host = os.environ.get("OLLAMA_HOST", "")
    if ollama_host and not any(name in ollama_host for name in ("127.0.0.1", "localhost")):
        print(f"  note: Ollama is set to listen beyond this computer (OLLAMA_HOST={ollama_host}). The link doesn't "
              "share it, but on a shared network you may want to remove that setting.")

    # --- 2-4. The dashboard, the tunnel program, the tunnel -------------------------------------
    started = None if dashboard_is_up(options.port) else start_dashboard(options.port)
    if not started:
        print(f"- the dashboard is already running on port {options.port}")
    tunnel, link = open_tunnel(cloudflared(), options.port)

    # --- 5-6. Show the link; close it on Ctrl+C or after the time limit -------------------------
    closes = time.time() + options.minutes * 60
    print("\n" + "=" * 64)
    print(f"  Send this link:  {link}")
    print(f"  Open until {time.strftime('%H:%M', time.localtime(closes))} (or press Ctrl+C to close it now).")
    print("  It works while this computer is on and this window stays open.")
    print("=" * 64 + "\n")
    try:
        while time.time() < closes and tunnel.poll() is None:
            time.sleep(1)
        print("- time's up: closing the link" if tunnel.poll() is None else "! the tunnel stopped by itself")
    except KeyboardInterrupt:
        print("- closing the link")
    finally:
        tunnel.terminate()
        if started:
            started.terminate()
            print("- stopped the dashboard this script had started")
    print("Closed. The link no longer works.")


if __name__ == "__main__":
    main()
