"""Compare quote revisions by item identity. Never pair duplicates by position."""

import re
import unicodedata
from collections import defaultdict
from decimal import Decimal

from .engine import evaluate
from .models import InputError, Review


def match_key(text):
    clean = unicodedata.normalize("NFKC", text).casefold().strip()
    return re.sub(r"\s+", " ", clean)


def discount_key(row):
    """A 5% rate and a 5-unit reduction can agree at one price but differ at the next."""
    value = row["applied_discount"]
    if value is None:
        return "raw", row["values"].get("discount", "").strip()
    return ("rate" if value.endswith("%") else "fixed", Decimal(value.removesuffix("%")))


def compare(before: Review, after: Review, by="auto"):
    left, right = evaluate(before), evaluate(after)
    if left["missing"] or right["missing"]:
        raise InputError("Map all four required columns in both quotes before comparing.")
    if by not in ("auto", "sku", "item"):
        raise InputError("Match by item name or item code.")
    if by == "auto":
        by = "sku" if "sku" in before.mapping and "sku" in after.mapping else "item"
    if by == "sku" and ("sku" not in before.mapping or "sku" not in after.mapping):
        raise InputError("Map an item code column in both files or choose item name.")
    groups = defaultdict(lambda: [[], []])
    for n, side in enumerate((left, right)):
        for row in side["rows"]:
            if row["status"] == "excluded":
                continue
            key = match_key(row["values"].get(by, ""))
            groups[key][n].append(row)

    same_currency = left["currency"] == right["currency"]
    results = []
    counts = {k: 0 for k in ["added", "removed", "changed", "unchanged", "ambiguous"]}
    for key, (a, b) in groups.items():
        changed = []
        delta = None
        if not key or max(len(a), len(b)) > 1:
            state = "ambiguous"
        elif not a:
            state = "added"
        elif not b:
            state = "removed"
        else:
            old, new = a[0], b[0]
            for field in ("sku", "item", "unit", "qty", "price", "discount", "amount", "currency"):
                if field == "discount":
                    if discount_key(old) != discount_key(new):
                        changed.append(field)
                    continue
                x = old["parsed"].get(field)
                y = new["parsed"].get(field)
                if x is not None and y is not None:
                    if Decimal(x) != Decimal(y):
                        changed.append(field)
                elif old["values"].get(field, "").strip() != new["values"].get(field, "").strip():
                    changed.append(field)
            if not same_currency and "currency" not in changed:
                changed.append("currency")
            if old["expected"] != new["expected"] and not changed:
                changed.append("calculation")
            state = "changed" if changed else "unchanged"
            if (
                same_currency
                and old["parsed"]["amount"] is not None
                and new["parsed"]["amount"] is not None
                and old["gap"] is not None
                and new["gap"] is not None
            ):
                delta = str(Decimal(new["parsed"]["amount"]) - Decimal(old["parsed"]["amount"]))
        counts[state] += 1
        results.append(
            dict(
                key=key,
                match=state,
                changed=changed,
                delta=delta,
                before=[r["index"] for r in a],
                after=[r["index"] for r in b],
            )
        )
    total = None
    if same_currency and all(d["summary"]["quoted"] is not None for d in [left, right]):
        total = str(Decimal(right["summary"]["quoted"]) - Decimal(left["summary"]["quoted"]))
    return dict(by=by, rows=results, counts=counts, total_change=total, same_currency=same_currency)
