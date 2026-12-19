"""Challenge the same OCR path with lower-resolution page images."""

import argparse
import io
import json
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium

from quoterowcheck.engine import evaluate
from quoterowcheck.ingest import read_document
from quoterowcheck.models import InputError

from .cases import Case, generate
from .run import score

CASES = [
    Case("Stock room", "units", code="CAD", count=8, size=9.25, pitch=26),
    Case("Supplier rebate", "discount", ruled=False, size=10, pitch=29),
    Case("Trade list", "code", code="EUR", comma=True, size=9.5, pitch=25),
]


def raster(data, dpi):
    out = io.BytesIO()
    with pdfium.PdfDocument(data) as doc:
        page = doc[0]
        bitmap = page.render(scale=dpi / 72)
        bitmap.to_pil().save(out, format="PNG")
        bitmap.close()
        page.close()
    return out.getvalue()


def trial(dpi):
    total = Counter()
    records = []
    for case in CASES:
        pdf, truth = generate(case)
        png = raster(pdf, dpi)
        review = report = error = None
        try:
            review, _ = read_document(png, "scan.png")
            report = evaluate(review)
        except InputError as exc:
            error = str(exc)
        counts, problems = score(case, truth, review, report)
        records.append(dict(case=case.name, counts=counts, problems=problems, error=error))
        total.update(counts)
        print(dpi, case.name, counts, flush=True)
    return {"cases": records, "totals": dict(total)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    out = {str(dpi): trial(dpi) for dpi in (72, 144)}
    if args.write:
        Path(__file__).with_name("scans.json").write_text(json.dumps(out, indent=2) + "\n")
    print({dpi: record["totals"] for dpi, record in out.items()})


if __name__ == "__main__":
    main()
