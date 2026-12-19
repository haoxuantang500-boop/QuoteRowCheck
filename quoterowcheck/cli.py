"""Command-line entry points for batch reviews and the local application."""

import argparse
import json
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from pydantic import ValidationError

from . import __version__
from .compare import compare
from .engine import evaluate
from .ingest import read_document
from .models import MAX_BYTES, InputError, Settings
from .reports import comparison_csv, export, restore


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="quoterowcheck", description="Check a supplier quote on this computer."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Run the local browser app")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--open", action="store_true", help="Open the local app in a browser when ready")
    for command, help_text in [
        ("check", "Check one quote"),
        ("compare", "Compare two quote revisions"),
    ]:
        task = commands.add_parser(command, help=help_text)
        task.add_argument("source", type=Path)
        if command == "compare":
            task.add_argument("revised", type=Path)
            task.add_argument("--by", choices=["auto", "sku", "item"], default="auto")
        task.add_argument(
            "--currency", default="AUTO", help="Three-letter code such as USD, GBP or EUR"
        )
        task.add_argument("--number-style", choices=["auto", "dot", "comma"], default="auto")
        task.add_argument("--ocr", choices=["auto", "always", "never"], default="auto")
        task.add_argument(
            "--cross-check", action="store_true", help="Compare PDF text to OCR of the same pages"
        )
        task.add_argument("--sheet", default="", help="Name of a visible Excel sheet")
        task.add_argument(
            "--header-row", type=int, default=0, help="One-based row in a CSV or spreadsheet"
        )
        task.add_argument("-o", "--output", type=Path, help="Write a report selected by file extension")
        task.add_argument("--json", action="store_true", help="Print machine-readable output")
        task.add_argument(
            "--fail-on-review",
            action="store_true",
            help="Return code 1 for flags or unresolved matches",
        )
    return parser.parse_args(argv)


def read(path, args):
    saved = path.suffix.lower() == ".json"
    limit = 48 * 1024**2 if saved else MAX_BYTES
    if not path.is_file() or path.stat().st_size > limit:
        raise InputError(f"Choose a readable file up to {limit // 1024**2} MiB.")
    if saved:
        return restore(path.read_bytes())
    if not 0 <= args.header_row <= 200000:
        raise InputError("Select a valid header row.")
    review, _ = read_document(
        path.read_bytes(),
        path.name,
        settings=Settings(currency=args.currency, number_style=args.number_style),
        ocr=args.ocr,
        cross_check=args.cross_check,
        sheet=args.sheet,
        header_row=args.header_row,
    )
    return review


def save(path, data):
    try:
        with path.open("xb") as f:
            f.write(data)
    except FileExistsError as exc:
        raise InputError(
            "The output already exists. Choose a new filename to keep the original safe."
        ) from exc


def print_report(review, report):
    stats, code = report["summary"], report["currency"]
    print(f"{review.source.filename}  |  {review.source.method}  |  {code}")
    print(
        f"{stats['checked']} included  ·  {stats['mismatches']} mismatches  ·  {stats['review']} to review  ·  {stats['excluded']} excluded"
    )
    for line in report["rows"]:
        if line["status"] in ("review", "mismatch"):
            v = line["values"]
            print(
                f"  p{line['page']} line {line['line']}  {v.get('item', '?')}  {v.get('amount', '?')} → {line['expected'] or '?'}  |  {' '.join(line['issues'])}"
            )
    if stats["quoted"] is not None:
        print(
            f"Quoted {stats['quoted']}  ·  Calculated {stats['calculated']}  ·  Net {stats['difference']}"
        )
        print(f"Above {stats['over']}  ·  Below {stats['under']}")
    if proof := report.get("evidence"):
        print(
            f"Text vs OCR  ·  {proof['different']} different  ·  {proof['agreed']} agree  ·  {proof['uncertain']} uncertain  ·  {proof['unresolved']} unresolved"
        )
    for warning in report["warnings"]:
        print(f"  ! {warning}")


def open_ready(port):
    url = f"http://127.0.0.1:{port}/"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(60):
        try:
            with opener.open(url + "api/health", timeout=0.5) as r:
                if json.load(r).get("app") == "QuoteRowCheck":
                    webbrowser.open(url)
                    return
        except (OSError, ValueError):
            time.sleep(0.15)


def run(args):
    if args.command == "serve":
        import uvicorn

        if not 1 <= args.port <= 65535:
            raise InputError("Use a port between 1 and 65535.")
        if args.open:
            threading.Thread(target=open_ready, args=(args.port,), daemon=True).start()
        print(
            f"QuoteRowCheck is starting at http://127.0.0.1:{args.port}/  ·  Press Ctrl+C to stop.",
            flush=True,
        )
        uvicorn.run(
            "quoterowcheck.api:app",
            host="127.0.0.1",
            port=args.port,
            access_log=False,
            proxy_headers=False,
        )
        return 0
    original = read(args.source, args)
    left = evaluate(original)
    kind = args.output.suffix[1:].lower() if args.output else ""
    flagged = left["needs_review"]
    if args.command == "check":
        if args.output:
            save(args.output, export(original, kind))
        if args.json:
            print(export(original, "json").decode())
        else:
            print_report(original, left)
    else:
        revised = read(args.revised, args)
        right = evaluate(revised)
        diff = compare(original, revised, args.by)
        flagged |= (
            right["needs_review"] or bool(diff["counts"]["ambiguous"]) or not diff["same_currency"]
        )
        data = json.dumps(
            {"comparison": diff, "before": left, "after": right}, ensure_ascii=False, indent=2
        )
        if args.output:
            if kind not in {"json", "csv"}:
                raise InputError("Choose CSV or JSON to export changes.")
            save(
                args.output,
                data.encode() if kind == "json" else comparison_csv(original, revised, args.by),
            )
        if args.json:
            print(data)
        else:
            print(
                f"Matched by {diff['by']}  |  "
                + "  ·  ".join(f"{v} {k}" for k, v in diff["counts"].items())
            )
            for line in diff["rows"]:
                if line["match"] != "unchanged":
                    print(
                        f"  {line['key'] or '(missing key)'}  {line['match']}  {', '.join(line['changed'])}"
                    )
            print(
                "Change in quoted total  "
                + (
                    f"{left['currency']} {diff['total_change']}"
                    if diff["total_change"] is not None
                    else "withheld"
                )
            )
            if flagged:
                print(
                    "Check the individual quotes and unresolved matches before relying on this comparison."
                )
    if args.output:
        print(f"Saved {args.output}", file=sys.stderr)
    return int(args.fail_on_review and flagged)


def main(argv=None):
    try:
        return run(parse_args(argv))
    except ValidationError:
        print("Check the currency and input options.", file=sys.stderr)
    except (InputError, OSError) as exc:
        print(str(exc), file=sys.stderr)
    return 2
