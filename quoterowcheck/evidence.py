"""Pair native text rows with OCR of the visible page without positional shifts."""

import re
import unicodedata
from collections import defaultdict

from .fields import LABELS, map_columns
from .models import COLUMNS, REQUIRED, Review
from .numbers import parse


def counterparts(a, b):
    """Require overlap in page coordinates along both axes, including unequal row heights."""
    if not a or not b:
        return False
    for i in (0, 1):
        overlap = min(a[i + 2], b[i + 2]) - max(a[i], b[i])
        scale = min(a[i + 2] - a[i], b[i + 2] - b[i])
        if scale <= 0 or overlap < 0.45 * scale:
            return False
    return True


def align(primary, secondary):
    """Only make a pair when the two rows are each other's sole candidate."""
    by_page = defaultdict(list)
    for j, row in enumerate(secondary.rows):
        if row.bbox:
            by_page[row.page].append((row.bbox[1], row.bbox[3], j))
    for records in by_page.values():
        records.sort()
    left, right = defaultdict(list), defaultdict(int)
    for i, row in enumerate(primary.rows):
        if row.bbox:
            for top, bottom, j in by_page[row.page]:
                if top >= row.bbox[3]:
                    break
                if bottom > row.bbox[1] and counterparts(row.bbox, secondary.rows[j].bbox):
                    left[i].append(j)
                    right[j] += 1
    return {
        i: matches[0] if len(matches) == 1 and right[matches[0]] == 1 else None
        for i, matches in left.items()
    }


def normalized(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def differs(k, a, b, style):
    """Separate harmless spaces in item names from different quantities or units."""
    if a == b:
        return False
    if k in ("amount", "price", "qty"):
        try:
            return parse(a, style, 6, k != "qty") != parse(b, style, 6, k != "qty")
        except ValueError:
            return True
    if k == "item":
        return normalized(a).replace(" ", "") != normalized(b).replace(" ", "")
    if k == "unit":
        return a.strip() != b.strip()
    return normalized(a) != normalized(b)


def verify(review: Review, originals: list[dict], style: str):
    scan = review.verification
    if scan is None:
        return None
    mapping = map_columns(scan.headers)
    paired = align(review.source, scan)
    used = set()
    checks = []
    warnings = list(scan.warnings)
    for i, row in enumerate(originals):
        j = paired.get(i)
        other = scan.rows[j] if j is not None else None
        changed = []
        text = {}
        if other is None:
            state = "ambiguous" if i in paired else "missing"
            message = "No unique OCR row at this position. Inspect the page."
        else:
            used.add(j)
            text = {k: other.cells[pos] if pos < len(other.cells) else "" for k, pos in mapping.items()}
            changed = [k for k in COLUMNS if differs(k, row.get(k, ""), text.get(k, ""), style)]
            if changed:
                state = "different"
                message = (
                    "OCR differs from the PDF text in "
                    + ", ".join(LABELS[k].lower() for k in changed)
                    + "."
                )
            elif any(k not in mapping or not text[k] for k in REQUIRED):
                state = "incomplete"
                message = "OCR could not read all required fields."
            elif other.confidence is not None and other.confidence < 0.92:
                state = "uncertain"
                message = "OCR agrees but has a low recognition score."
            else:
                state, message = "agree", ""
        checks.append(
            dict(
                index=i,
                ocr_index=j,
                status=state,
                changed=changed,
                values=text,
                confidence=other.confidence if other else None,
                message=message,
            )
        )
    extra = [j for j in range(len(scan.rows)) if j not in used]
    if extra:
        warnings.append(
            f"{len(extra)} OCR rows could not be paired with a unique text row. Inspect page coverage."
        )
    native = review.source.subtotal
    if native and scan.subtotal and differs("amount", native, scan.subtotal, style):
        warnings.append(
            "The printed subtotal read by OCR differs from the PDF text. Check the page image."
        )
    if native and not scan.subtotal:
        warnings.append("OCR could not confirm the PDF subtotal.")
    return dict(
        rows=checks,
        unpaired=extra,
        warnings=warnings,
        different=sum(c["status"] == "different" for c in checks),
        uncertain=sum(c["status"] == "uncertain" for c in checks),
        agreed=sum(c["status"] == "agree" for c in checks),
        unresolved=sum(c["status"] in ("missing", "ambiguous", "incomplete") for c in checks),
        subtotal=scan.subtotal,
    )
