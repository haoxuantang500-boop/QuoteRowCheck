"""Check one four-column quote table. All example prices use USD."""
import argparse
import csv
import re
from decimal import Decimal
from pathlib import Path

HEADERS = ["Item", "Qty", "Unit price", "Amount"]
SAMPLE = Path(__file__).parent / "examples" / "quote.csv"


def check_row(row):
    """Return (expected amount, quoted minus expected, reason to review)."""
    if len(row) != 4:
        return None, None, "Expected four columns"
    item, qty, price, amount = [(cell or "").strip() for cell in row]
    if not item:
        return None, None, "Missing item"
    if not re.fullmatch(r"[0-9]{1,8}", qty) or int(qty) == 0:
        return None, None, "Check quantity"
    for field, value in [("unit price", price), ("amount", amount)]:
        if not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", value):
            return None, None, f"Check {field}"

    # Convert the original strings directly to decimals to preserve cents.
    expected = int(qty) * Decimal(price)
    difference = Decimal(amount) - expected
    return expected, difference, "Amount mismatch" if difference else ""


def load_rows(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            table = list(csv.reader(f, strict=True))
    elif path.suffix.lower() == ".pdf":
        try:
            import pdfplumber
        except ImportError as error:
            raise ValueError("For PDF input, follow the setup in README.md.") from error
        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) != 1:
                raise ValueError("Use a one-page PDF.")
            # Ignore decorative boxes that contain no text.
            tables = [t for t in pdf.pages[0].extract_tables()
                      if any(cell for row in t for cell in row)]
        if len(tables) != 1:
            raise ValueError("Expected a single ruled table with selectable text.")
        table = tables[0]
    else:
        raise ValueError("Please select a CSV or PDF file.")
    if len(table) < 2 or table[0] != HEADERS:
        raise ValueError("Include at least one row under Item,Qty,Unit price,Amount.")
    return table[1:]


def review(rows):
    flagged = 0
    quoted = calculated = Decimal("0")
    complete = True
    for index, row in enumerate(rows, 1):
        expected, delta, reason = check_row(row)
        item = (row[0] if row else None) or "Unnamed item"
        if reason:
            flagged += 1
        if expected is None:
            complete = False
            print(f"REVIEW  {index}  {item}  |  {reason}")
            continue
        calculated += expected
        quoted += expected + delta
        status = "REVIEW" if reason else "OK    "
        print(f"{status}  {index}  {item}  |  Expected {expected:.2f}  |  Gap {delta:+.2f}")
    print(f"Rows checked  {len(rows)}   |   Rows to review  {flagged}")
    if complete:
        print(f"Quoted lines  {quoted:.2f} USD   |   Recalculated  {calculated:.2f} USD")
    else:
        print("Totals withheld until all rows can be checked.")
    return flagged


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, default=SAMPLE)
    args = parser.parse_args()
    try:
        count = review(load_rows(args.file))
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))
    # 1 means a review was requested. 2 means the input could not be read.
    raise SystemExit(1 if count else 0)
