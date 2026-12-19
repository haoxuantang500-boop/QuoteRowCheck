"""Launch the app or reuse the existing loopback server. Requires only stdlib."""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def existing_server(port):
    url = f"http://127.0.0.1:{port}/api/health"
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            pass
    except OSError:
        return False
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=1) as response:
            return json.loads(response.read(4096))["app"] == "QuoteRowCheck" or None
    except (ValueError, KeyError, TypeError, OSError):
        return None


def setup(core_only):
    if PYTHON.is_file():
        ready = subprocess.run(
            [
                str(PYTHON),
                "-c",
                "import quoterowcheck.api, pdfplumber, pypdfium2, uvicorn, openpyxl, PIL",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if ready.returncode == 0:
            return
    print(
        "Setting up QuoteRowCheck inside .venv. First launch requires an internet connection.",
        flush=True,
    )
    if shutil.which("uv"):
        args = ["uv", "sync", "--frozen", "--python", "3.12", "--inexact"]
        if not core_only:
            args.extend(["--extra", "ocr"])
        subprocess.run(args, check=True)
        return
    if not (3, 11) <= sys.version_info[:2] < (3, 15):
        raise RuntimeError("Install Python 3.12 or uv, then open the launcher again.")
    if not PYTHON.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(ENV)], check=True)
    subprocess.run(
        [str(PYTHON), "-m", "pip", "install", "-e", "." if core_only else ".[ocr]"], check=True
    )


def main():
    parser = argparse.ArgumentParser(description="Start QuoteRowCheck locally.")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--core-only", action="store_true", help="Omit the OCR extra during first setup."
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    os.chdir(ROOT)
    if not 1 <= args.port <= 65535:
        parser.error("Use a port between 1 and 65535.")
    url = f"http://127.0.0.1:{args.port}/"
    running = existing_server(args.port)
    if running:
        print("QuoteRowCheck is already running at " + url)
        if not args.no_browser:
            webbrowser.open(url)
        return 0
    if running is None:
        print(
            "Another application is using this port. Run the launcher with --port 8766.",
            file=sys.stderr,
        )
        return 1
    try:
        setup(args.core_only)
        params = [str(PYTHON), "-m", "quoterowcheck", "serve", "--port", str(args.port)]
        if not args.no_browser:
            params.append("--open")
        os.execv(str(PYTHON), params)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Setup failed. {exc}", file=sys.stderr)
        print("Check START_HERE.md for installation help.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
