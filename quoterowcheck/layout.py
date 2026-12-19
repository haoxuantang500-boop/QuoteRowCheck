"""Build rows from text boxes produced by both native PDF extraction and OCR."""

import re
from dataclasses import dataclass
from statistics import median

from .fields import clean, header, label_kind, map_columns, normalize, score_header
from .models import InputError
from .tabular import human_money


@dataclass(frozen=True)
class Word:
    x: float
    y: float
    right: float
    bottom: float
    text: str
    confidence: float | None = None

    @property
    def cy(self):
        return (self.y + self.bottom) / 2

    @property
    def cx(self):
        return (self.x + self.right) / 2


def joined(words):
    return clean(" ".join(w.text for w in words))


def lines(words):
    if len(words) > 16000:
        raise InputError("There are too many text boxes on this page. Export the table to CSV.")
    ordered = sorted(words, key=lambda w: w.cy)
    if not ordered:
        return []
    tolerance = median(w.bottom - w.y for w in words) * 0.62
    rows = [[ordered[0]]]
    for word in ordered[1:]:
        if abs(word.cy - rows[-1][0].cy) > tolerance:
            rows.append([])
        rows[-1].append(word)
    return [sorted(r, key=lambda w: w.x) for r in rows]


def normalized_box(rect, width, height):
    return tuple(
        round(max(0, min(1, x / b)), 6)
        for x, b in zip(rect, (width, height, width, height), strict=False)
    )


def bounds(group, width, height):
    return normalized_box(
        (
            min(w.x for w in group),
            min(w.y for w in group),
            max(w.right for w in group),
            max(w.bottom for w in group),
        ),
        width,
        height,
    )


def header_tokens(group):
    """Group multi-word labels while preserving their true horizontal positions."""
    if len(group) < 3 or len(group) > 64:
        return []
    fields = []
    i = 0
    while i < len(group):
        w = group[i]
        end = i + 1
        for stop in range(min(i + 4, len(group)), i, -1):
            section = group[i:stop]
            if any(
                right.x - left.right > 1.5 * (w.bottom - w.y)
                for left, right in zip(section, section[1:], strict=False)
            ):
                continue
            if header(joined(section)):
                end = stop
                break
        fields.append(Word(w.x, w.y, group[end - 1].right, w.bottom, joined(group[i:end])))
        i = end
    return fields


def extend_header(fields, continuation):
    """Join nearby vertically stacked label fragments only if more fields are resolved."""
    if not fields or not continuation or len(continuation) > len(fields):
        return fields
    before = score_header([f.text for f in fields])
    if before < 2 or any(human_money(w.text) for w in continuation):
        return fields
    updated = list(fields)
    for word in continuation:
        i = min(range(len(fields)), key=lambda pos: abs(word.cx - fields[pos].cx))
        prior = updated[i]
        if (
            word.x > prior.right
            or word.right < prior.x
            or word.cy - prior.cy > 2.0 * max(word.bottom - word.y, prior.bottom - prior.y)
        ):
            return fields
        combined = prior.text + " " + word.text
        if not header(combined):
            return fields
        updated[i] = Word(
            min(word.x, prior.x),
            prior.y,
            max(word.right, prior.right),
            max(word.bottom, prior.bottom),
            combined,
        )
    return updated if score_header([f.text for f in updated]) > before else fields


def footer_line(group):
    """Return a labeled subtotal or total when the amount is a separate field."""
    if len(group) < 2:
        return None
    for offset in range(1, min(4, len(group))):
        kind = label_kind(joined(group[:-offset]))
        value = joined(group[-offset:])
        if kind and human_money(value) and len(re.findall(r"\d[\d.,]*", value)) == 1:
            return kind, value
    return None


def page_marker(text, data, mapping, top):
    """Page labels often contain a document ID, a slash and a page number."""
    compact = re.sub(r"\s+", "", text.lower())
    if re.fullmatch(r"continued(?:on|to)?(?:the)?nextpage[.>]*", compact):
        return True
    if top < 0.84 or any(
        human_money(data[mapping[field]]) for field in ("qty", "price") if field in mapping
    ):
        return False
    return bool(re.search(r"(?:page\d+(?:of\d+)?|[/|]\d{1,3})$", compact))


def attach_loose_rows(table, groups, page_no, width, height, ocr=False):
    """Fallback for borderless text tables. Header centers anchor the numeric columns."""
    possible = []
    for n, g in enumerate(groups):
        if len(g) < 3 or len(g) > 64:
            continue
        fields = header_tokens(g)
        last = n
        if n + 1 < len(groups):
            extended = extend_header(fields, groups[n + 1])
            if extended is not fields:
                fields = extended
                last += 1
        labels = [w.text for w in fields]
        if score_header(labels) >= 3 and "item" in map_columns(labels):
            possible.append((last, fields))
    if not possible:
        return False
    n, fields = possible[0]
    labels = [f.text for f in fields]
    if table.headers and [header(x) or normalize(x) for x in labels] != [
        header(x) or normalize(x) for x in table.headers
    ]:
        table.warn(f"Page {page_no} has a different header layout. Review it separately.")
        return False
    table.add_headers(labels)
    for g in groups[:n]:
        table.hint(joined(g))
    mapping = map_columns(labels)
    anchors = [f.cx for f in fields]
    item = mapping["item"]
    prior_rows = len(table.rows)
    in_footer = False
    for group in groups[n + 1 :]:
        text = joined(group)
        if not text:
            continue
        if score_header([w.text for w in header_tokens(group)]) >= 3:
            in_footer = False
            continue
        footer = footer_line(group)
        if footer:
            table.hint(joined(group))
            table.add_footer(*footer)
            in_footer = True
            continue
        if in_footer:
            continue
        cells = [[] for _ in fields]
        for w in group:
            ix = min(range(len(fields)), key=lambda i: abs(w.cx - anchors[i]))
            # Descriptions extend further to the right than their heading.
            if (
                item + 1 < len(fields)
                and anchors[item]
                <= w.cx
                < fields[item + 1].x - (fields[item + 1].bottom - fields[item + 1].y) * 0.9
            ):
                ix = item
            if item == 0 and w.cx < anchors[item]:
                ix = 0
            cells[ix].append(w)
        data = [joined(c) for c in cells]
        if page_marker(text, data, mapping, min(w.y for w in group) / height):
            continue
        populated = sum(bool(value) for value in data)
        if (
            populated == 1
            and data[item]
            and len(table.rows) > prior_rows
            and not re.match(r"^(?:terms|notes|payment|validity|delivery time)\b", data[item], re.I)
        ):
            last = table.rows[-1]
            rect = bounds(group, width, height)
            # Only join a wrapped description when it sits just below the row.
            if (
                last.bbox
                and 0 <= rect[1] - last.bbox[3] < 0.012
                and len(last.cells[item]) + len(data[item]) < 1400
            ):
                last.cells[item] += " " + data[item]
                last.bbox = (last.bbox[0], last.bbox[1], last.bbox[2], rect[3])
                if "Verify the wrapped description." not in last.flags:
                    last.flags.append("Verify the wrapped description.")
            else:
                table.warn(
                    f"Page {page_no} contains text outside the detected rows. Check line coverage."
                )
            continue
        if populated < 2 or not any(human_money(data[i]) for i in range(len(data)) if i != item):
            if populated >= 2:
                table.warn(f"Page {page_no} includes an unrecognized line. Verify the source.")
            continue
        confidence = min((w.confidence for w in group if w.confidence is not None), default=None)
        rect = bounds(group, width, height)
        flags = []
        for field, name in [("unit", "unit"), ("sku", "item code")]:
            if ocr and field in mapping and not data[mapping[field]]:
                flags.append(f"Check the blank {name} against the source.")
        if not ocr and any(
            not data[i] for key, i in mapping.items() if key in ("price", "amount", "qty")
        ):
            flags.append("Check the detected column boundaries.")
        table.add(
            data,
            page=page_no,
            line=len(table.rows) - prior_rows + 1,
            bbox=rect,
            confidence=confidence,
            flags=flags,
        )
    return len(table.rows) > prior_rows


def attach_ruled(table, page, groups, page_no):
    """Use PDF grid lines where available, including repeated headers on later pages."""
    old_count = len(table.rows)
    bottom = None
    found = []
    for block in page.find_tables():
        if len(block.rows) > 2100:
            raise InputError("This table is too tall. Split the source and retry.")
        raw = block.extract()
        if not raw or not any(clean(c) for row in raw for c in row):
            continue
        cells = [[clean(c) for c in row] for row in raw]
        start = max(range(min(8, len(cells))), key=lambda i: score_header(cells[i]))
        labels = cells[start]
        if score_header(labels) >= 3:
            if table.headers and [header(x) or normalize(x) for x in table.headers] != [
                header(x) or normalize(x) for x in labels
            ]:
                table.warn(f"A table on page {page_no} uses a different layout and was skipped.")
                continue
            table.add_headers(labels)
            start += 1
        elif (
            table.headers
            and len(cells[0]) == len(table.headers)
            and not found
            and page_no > 1
            and sum(human_money(c) for c in cells[0]) >= 2
        ):
            start = 0
            table.warn(
                f"Page {page_no} uses column positions from the preceding page. Verify the alignment."
            )
        else:
            if len(cells) >= 2 and len(cells[0]) >= 4:
                found.append(False)
            continue
        found.append(True)
        for ri, row in enumerate(cells[start:], start):
            table.add(
                row,
                page=page_no,
                line=len(table.rows) - old_count + 1,
                bbox=normalized_box(block.rows[ri].bbox, page.width, page.height),
            )
        bottom = block.bbox[3]
    if bottom is None or old_count == len(table.rows):
        return False
    if False in found:
        table.warn(f"An additional grid on page {page_no} was skipped. Verify line coverage.")
    for group in groups:
        if group[0].y < bottom:
            if group[0].y < page.height * 0.33:
                table.hint(joined(group))
            continue
        footer = footer_line(group)
        if footer:
            table.hint(joined(group))
            table.add_footer(*footer)
    return True
