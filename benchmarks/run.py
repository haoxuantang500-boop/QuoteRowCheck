"""Reproducible diagnostics for native and OCR ingestion on identical documents."""

import argparse
import json
from collections import Counter, defaultdict
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path

from quoterowcheck.engine import evaluate
from quoterowcheck.ingest import ocr_available, read_document
from quoterowcheck.models import InputError

from .cases import CASES, generate

ROOT = Path(__file__).parent


def score(case, truth, review, report):
    counts = Counter(
        expected=len(truth),
        errors=sum(bool(t["gap"]) for t in truth),
        found=0,
        exact_amounts=0,
        exact_items=0,
        tp=0,
        fp=0,
        fn=0,
        unmatched=0,
        bad_gap=0,
        review=0,
    )
    problems = []
    owners = defaultdict(list)
    lines = review.source.rows if review else []
    outputs = report["rows"] if report else []
    for i, r in enumerate(lines):
        if r.bbox:
            center = (r.bbox[1] + r.bbox[3]) / 2
            hits = [
                j
                for j, t in enumerate(truth)
                if t["page"] == r.page and abs(t["cy"] - center) < t["tolerance"]
            ]
            if len(hits) == 1:
                owners[hits[0]].append(i)
    used = set()
    for j, t in enumerate(truth):
        if len(owners[j]) != 1:
            problems.append([j + 1, "no unique match"])
            continue
        i = owners[j][0]
        used.add(i)
        counts["found"] += 1
        row = outputs[i]
        exact = all(
            row["parsed"][k] is not None and Decimal(row["parsed"][k]) == Decimal(t[k])
            for k in ["qty", "price", "amount"]
        )
        if report["currency"] != case.code:
            exact = False
        counts["exact_amounts"] += int(exact)
        item_ok = row["values"].get("item") == t["item"]
        counts["exact_items"] += int(item_ok)
        if not exact:
            problems.append([j + 1, "wrong numeric input or currency"])
        if not item_ok:
            problems.append([j + 1, "different description"])
        if row["status"] == "mismatch":
            if t["gap"]:
                counts["tp"] += 1
                if Decimal(row["gap"]) * 100 != t["gap"]:
                    counts["bad_gap"] += 1
            else:
                counts["fp"] += 1
                problems.append([j + 1, "false alarm"])
        elif t["gap"]:
            problems.append([j + 1, "missed arithmetic error"])
    counts["fn"] = counts["errors"] - counts["tp"]
    counts["unmatched"] = len(lines) - len(used)
    counts["fp"] += sum(i not in used and r["status"] == "mismatch" for i, r in enumerate(outputs))
    counts["review"] = sum(r["status"] == "review" for r in outputs)
    return dict(counts), problems


def run(mode):
    total = Counter()
    records = []
    for case in CASES:
        data, truth = generate(case)
        review = report = None
        error = None
        try:
            review, _ = read_document(data, "case.pdf", ocr=mode)
            report = evaluate(review)
        except InputError as exc:
            error = str(exc)
        counts, problems = score(case, truth, review, report)
        total.update(counts)
        records.append(dict(case=case.name, counts=counts, problems=problems, error=error))
        print(
            mode,
            case.name,
            counts["exact_amounts"],
            "/",
            len(truth),
            "missed",
            counts["fn"],
            "false alarms",
            counts["fp"],
            flush=True,
        )
    return dict(totals=dict(total), cases=records)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ocr", action="store_true", help="Run a second pass on visible page pixels")
    p.add_argument("--write", action="store_true", help="Replace the tracked benchmark snapshot")
    p.add_argument("--output", type=Path, help="Write JSON to another path")
    a = p.parse_args()
    if a.write and not a.ocr:
        p.error("The tracked snapshot includes both readers. Add --ocr.")
    if a.ocr and not ocr_available():
        p.error("Install the OCR extra first.")
    packages = ["pdfplumber", "pypdfium2", "reportlab"]
    if a.ocr:
        packages.extend(["rapidocr-onnxruntime", "onnxruntime", "opencv-python"])
    result = {"packages": {name: version(name) for name in packages}, "text": run("never")}
    if a.ocr:
        result["ocr"] = run("always")
    out = ROOT / "results.json" if a.write else a.output
    if out:
        out.write_text(json.dumps(result, indent=2) + "\n")
    for key, record in result.items():
        if key != "packages":
            print(key, record["totals"])


if __name__ == "__main__":
    main()
