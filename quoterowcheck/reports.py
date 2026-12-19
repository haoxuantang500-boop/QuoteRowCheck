"""Generate self-contained review snapshots without executing any source content."""

import csv
import io
import json
import re
from decimal import Decimal

import xlsxwriter

from . import __version__
from .compare import compare
from .engine import evaluate
from .fields import LABELS
from .models import Edit, InputError, Review

MIME = {
    "csv": "text/csv",
    "json": "application/json",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
STATUS = {"match": "Matches", "mismatch": "Mismatch", "excluded": "Excluded", "review": "Review"}
FIELDS = ("sku", "item", "qty", "unit", "price", "discount", "amount", "currency")
RULE = "Line amount = quantity × unit price less the line discount, rounded half up. Difference = quoted − calculated."


def encode_csv(rows):
    """Prefix formula-like text. Only numbers computed by the engine bypass this guard."""
    out = io.StringIO(newline="")
    writer = csv.writer(out)

    def safe(value):
        if isinstance(value, str) and re.match(r"^[\s\ufeff]*[=+\-@＝＋－＠]", value):
            return "'" + value
        return value

    for row in rows:
        writer.writerow(map(safe, row))
    return out.getvalue().encode("utf-8-sig")


def decimal(text):
    return Decimal(text) if text is not None else None


def flat_rows(review, report):
    yield [
        "File",
        "Page",
        "Line",
        "Status",
        "Review currency",
        *(LABELS[f] for f in FIELDS),
        "Calculated",
        "Difference",
        "Issues",
        "Note",
        "Verified",
        "Changed fields",
        "OCR score",
        *("Original " + LABELS[f].lower() for f in FIELDS),
        "File warnings",
        "Applied discount",
        "Cross-check",
        "OCR differences",
        *("OCR " + LABELS[f].lower() for f in FIELDS),
    ]
    for row in report["rows"]:
        i = row["index"]
        edit = review.edits.get(i, Edit())
        witness = report["evidence"]["rows"][i] if report["evidence"] else {}
        yield [
            review.source.filename,
            row["page"],
            row["line"],
            STATUS[row["status"]],
            report["currency"],
            *(row["values"].get(f, "") for f in FIELDS),
            decimal(row["expected"]),
            decimal(row["gap"]),
            " ".join(row["issues"]),
            edit.note,
            "Yes" if edit.verified else "No",
            ", ".join(LABELS[k] for k in row["changed"]),
            witness.get("confidence") if witness else review.source.rows[i].confidence,
            *(row["original"].get(f, "") for f in FIELDS),
            " ".join(report["warnings"]),
            row["applied_discount"],
            witness.get("status", ""),
            ", ".join(witness.get("changed", [])),
            *(witness.get("values", {}).get(f, "") for f in FIELDS),
        ]


def comparison_csv(before, after, by="auto"):
    comparison = compare(before, after, by)
    left, right = evaluate(before), evaluate(after)
    rows = [
        [
            "Original file",
            "Revised file",
            "Matched by",
            "Key",
            "Status",
            "Changed fields",
            "Difference",
            "Original currency",
            "Revised currency",
            *[
                f"{prefix} {label}"
                for prefix in ("Original", "Revised")
                for label in [
                    "references",
                    *(LABELS[k].lower() for k in FIELDS),
                    "applied discount",
                    "review status",
                ]
            ],
            "Original warnings",
            "Revised warnings",
        ]
    ]

    def side(report, indices):
        group = [report["rows"][i] for i in indices]
        return [
            " | ".join(f"p{r['page']} line {r['line']}" for r in group),
            *(" | ".join(r["values"].get(f, "") for r in group) for f in FIELDS),
            " | ".join(r["applied_discount"] or "" for r in group),
            " | ".join(STATUS[r["status"]] for r in group),
        ]

    for pair in comparison["rows"]:
        rows.append(
            [
                before.source.filename,
                after.source.filename,
                comparison["by"],
                pair["key"],
                pair["match"],
                ", ".join(pair["changed"]),
                decimal(pair["delta"]),
                left["currency"],
                right["currency"],
                *side(left, pair["before"]),
                *side(right, pair["after"]),
                " ".join(left["warnings"]),
                " ".join(right["warnings"]),
            ]
        )
    return encode_csv(rows)


def write_decimal(sheet, row, col, value, fmt, fallback):
    if value is None:
        sheet.write_blank(row, col, None, fmt)
    elif len(Decimal(value).as_tuple().digits) > 15:
        sheet.write_string(row, col, str(value), fallback)
    else:
        sheet.write_number(row, col, Decimal(value), fmt)


def workbook(review, report):
    output = io.BytesIO()
    book = xlsxwriter.Workbook(
        output,
        {
            "in_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
            "strings_to_numbers": False,
        },
    )
    book.set_properties({"title": "Quote review", "author": "QuoteRowCheck"})
    ink = "#172C37"
    slate = "#475F68"
    green = "#08665B"
    forest = "#0D3938"
    border = "#DFE8E7"
    source, stats = review.source, report["summary"]
    precision = report["precision"]
    pattern = "#,##0" + ("." + "0" * precision if precision else "")
    diff = "+" + pattern + ";-" + pattern + ";" + pattern
    unit_fmt = (
        "#,##0.00####"
        if precision == 2
        else pattern + ("." if not precision else "") + "#" * (6 - precision)
    )

    def style(**options):
        return book.add_format(
            dict(
                {"font_name": "Calibri", "font_size": 11, "font_color": ink, "valign": "vcenter"},
                **options,
            )
        )

    title = style(bold=True, bg_color=forest, font_color="white", font_size=16, indent=1)
    meta = style(bg_color="#EEF5F3", font_color=slate, indent=1, text_wrap=True)
    key = style(bold=True, font_color=green, bg_color="#E4F2EE", indent=1)
    kpi = style(bold=True, bg_color="#F3F8F7", font_size=14, indent=1)
    value = style(
        bold=True, bg_color="#F3F8F7", font_size=14, num_format=pattern, align="left", indent=1
    )
    signed = style(bold=True, bg_color="#F3F8F7", font_size=14, num_format=diff, align="left", indent=1)
    heading = style(bold=True, bg_color=green, font_color="white", indent=1)
    warn = style(bg_color="#FFF4DE", font_color="#8B4B11", indent=1, text_wrap=True)
    bands = []
    for bg in ["#FFFFFF", "#F5F8F9"]:
        common = dict(bg_color=bg, bottom=1, bottom_color=border, indent=1)
        bands.append(
            {
                "text": style(**common, text_wrap=True),
                "label": style(**common, font_color=slate, text_wrap=True),
                "qty": style(**common, num_format="General", align="right"),
                "price": style(**common, num_format=unit_fmt, align="right"),
                "amount": style(**common, num_format=pattern, align="right"),
                "gap": style(**common, num_format=diff, align="right"),
                "score": style(**common, num_format="0.0%", align="right"),
            }
        )
    statuses = {
        state: style(bold=True, font_color=color, bg_color=bg, indent=1, bottom=1, bottom_color=border)
        for state, color, bg in [
            ("match", green, "#E9F7F1"),
            ("mismatch", "#A93829", "#FCE9E4"),
            ("review", "#95570A", "#FFF3D6"),
            ("excluded", slate, "#EDEFF2"),
        ]
    }

    def tab(name, widths, caption, sub, color=green):
        sheet = book.add_worksheet(name)
        sheet.hide_gridlines(2)
        sheet.set_tab_color(color)
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
        sheet.set_zoom(90)
        sheet.set_footer("&LQuoteRowCheck  /  " + name + "&RPage &P of &N")
        sheet.set_margins(left=0.25, right=0.25, top=0.45, bottom=0.55)
        for idx, width in enumerate(widths):
            sheet.set_column(idx, idx, width)
        last = min(8, len(widths) - 1)
        sheet.merge_range(0, 0, 0, last, "QuoteRowCheck   /   " + caption, title)
        sheet.set_row(0, 34)
        sheet.merge_range(1, 0, 1, last, sub, meta)
        sheet.set_row(1, max(28, 15 * (1 + len(sub) // 110)))
        return sheet

    def head(sheet, line, labels, count, freeze):
        sheet.set_row(line, 25)
        sheet.write_row(line, 0, labels, heading)
        sheet.freeze_panes(line + 1, freeze)
        sheet.repeat_rows(line)
        if count:
            sheet.autofilter(line, 0, line + count, len(labels) - 1)

    label = "Review required" if report["needs_review"] else "No arithmetic flags"
    details = f"{source.filename}   /   {source.method}   /   {report['currency']}   /   {label}"
    main = tab(
        "Review", [12, 17, 30, 13, 17, 17, 17, 17, 16, 18, 13, 17, 44, 34], "Line review", details
    )
    for start, end, field, metric, fmt in [
        (0, 1, "Included lines", "checked", kpi),
        (2, 2, "Mismatches", "mismatches", kpi),
        (3, 4, "Quoted", "quoted", value),
        (5, 6, "Calculated", "calculated", value),
        (7, 8, "Net difference", "difference", signed),
    ]:
        if start < end:
            main.merge_range(3, start, 3, end, field, key)
            main.merge_range(4, start, 4, end, "", fmt)
        else:
            main.write_string(3, start, field, key)
        if stats[metric] is None:
            main.write_string(4, start, "Withheld", kpi)
        else:
            write_decimal(main, 4, start, stats[metric], fmt, kpi)
    main.set_row(2, 8)
    main.set_row(3, 20)
    main.set_row(4, 28)
    main.set_row(5, 27)
    main.merge_range(5, 0, 5, 8, RULE, meta)
    main.set_row(6, 27)
    note = (
        f"Above calculation  {stats['over']}     /     Below calculation  {stats['under']}"
        if stats["over"] is not None
        else "Totals withheld"
    )
    note += f"     /     Review  {stats['review']}     /     Excluded  {stats['excluded']}     /     See Checks for document warnings."
    main.merge_range(6, 0, 6, 8, note, warn if report["needs_review"] else meta)
    head(
        main,
        7,
        [
            "Ref",
            "Status",
            "Item",
            "Qty",
            "Unit price",
            "Quoted",
            "Calculated",
            "Difference",
            "Discount",
            "Item code",
            "Unit",
            "OCR score",
            "Findings",
            "Note",
        ],
        stats["total"],
        2,
    )
    checks = tab("Checks", [28, 23, 20, 20, 22, 22], "Document checks", details, "#C1823A")
    options = [
        ("Input", source.filename),
        ("Worksheet", source.sheet or "N/A"),
        (
            "Currency",
            report["currency"] + (" (auto)" if review.settings.currency == "AUTO" else " (selected)"),
        ),
        ("Number format", report["style"]),
        ("Printed subtotal", stats["subtotal"]),
        ("Quoted less printed", stats["printed_gap"]),
        ("Above calculation", stats["over"]),
        ("Below calculation", stats["under"]),
        ("Lines with edits", stats["edited"]),
        (
            "Verification",
            "Match the extracted lines to every page. Missing items and incorrect quantities can still balance.",
        ),
        (
            "Scope",
            "Pre-tax amounts only. Extra fees, tax and document-level discounts are outside this check.",
        ),
        (
            "Snapshot",
            f"QuoteRowCheck {__version__}  /  Calculated on export. Editing this workbook will not recalculate it.",
        ),
        (
            "Precision",
            "Values with over 15 digits are text. Source cells show normalized extraction, before review edits.",
        ),
        (
            "References",
            "For PDFs and images P is the page and L is the extracted line. For CSV or XLSX, L is the source row.",
        ),
        *[("Warning", message) for message in report["warnings"]],
        *[
            (LABELS[k] + " column", str(i + 1) + "  /  " + source.headers[i])
            for k, i in review.mapping.items()
        ],
    ]
    for n, (field, text) in enumerate(options, 3):
        checks.set_row(n, min(400, max(28, 16 * (1 + len(str(text)) // 82))))
        checks.write_string(n, 0, field, key)
        checks.merge_range(
            n,
            1,
            n,
            5,
            str(text) if text is not None else "Unavailable",
            warn if field == "Warning" else bands[n % 2]["text"],
        )

    raw = tab(
        "Source",
        [12, 12, 12] + [max(18, min(38, len(h) + 8)) for h in source.headers],
        "Extracted source",
        "Normalized cells before review edits. Keep the original document with this report.",
        "#55758B",
    )
    head(
        raw,
        3,
        ["Ref", "Page", "Line", *(h or f"Column {k + 1}" for k, h in enumerate(source.headers))],
        stats["total"],
        1,
    )

    log = tab(
        "Decisions",
        [12, 18, 22, 26, 26, 44],
        "Review decisions",
        "Current overrides, verification and exclusions. No transaction history is stored.",
        "#55758B",
    )
    decisions = []
    for i, row in enumerate(report["rows"]):
        entry = source.rows[i]
        ref = f"P{entry.page} L{entry.line}" if source.kind in ("pdf", "image") else f"L{entry.line}"
        band = bands[i % 2]
        n, v = 8 + i, row["values"]
        edit = review.edits.get(i, Edit())
        findings = " ".join(row["issues"])
        main.set_row(
            n,
            min(
                400,
                max(
                    29,
                    16
                    * (
                        1 + max(len(findings) // 38, len(edit.note) // 28, len(v.get("item", "")) // 24)
                    ),
                ),
            ),
        )
        main.write_string(n, 0, ref, band["label"])
        main.write_string(n, 1, STATUS[row["status"]], statuses[row["status"]])
        for col, data in [
            (2, v.get("item", "")),
            (8, row["applied_discount"] or v.get("discount", "")),
            (9, v.get("sku", "")),
            (10, v.get("unit", "")),
            (12, findings),
            (13, edit.note),
        ]:
            main.write_string(n, col, data, band["text"])
        for col, field in [(3, "qty"), (4, "price"), (5, "amount")]:
            if row["parsed"][field] is None:
                main.write_string(n, col, v.get(field, ""), band["text"])
            else:
                write_decimal(main, n, col, row["parsed"][field], band[field], band["text"])
        write_decimal(main, n, 6, row["expected"], band["amount"], band["text"])
        write_decimal(main, n, 7, row["gap"], band["gap"], band["text"])
        score = report["evidence"]["rows"][i]["confidence"] if report["evidence"] else entry.confidence
        main.write(n, 11, score, band["score"])
        raw.set_row(i + 4, min(400, 18 * (2 + max(map(len, entry.cells)) // 17)))
        raw.write_row(i + 4, 0, [ref, entry.page, entry.line, *entry.cells], band["text"])
        if i in review.edits:
            action = (
                "Excluded"
                if edit.excluded
                else "Verified"
                if edit.verified
                else "Edited"
                if row["changed"]
                else "Note"
            )
            for f in row["changed"] or [None]:
                decisions.append(
                    [
                        ref,
                        action,
                        LABELS.get(f, ""),
                        row["original"].get(f, ""),
                        v.get(f, ""),
                        edit.note,
                    ]
                )
    head(
        log,
        3,
        ["Ref", "Decision", "Field", "Extracted", "Reviewed", "Reason or note"],
        len(decisions),
        1,
    )
    if not decisions:
        log.merge_range(4, 0, 4, 5, "No manual decisions were recorded.", meta)
        log.set_row(4, 32)
    for i, record in enumerate(decisions):
        log.set_row(4 + i, min(400, max(30, 16 * (1 + max(map(len, record)) // 22))))
        log.write_row(4 + i, 0, record, bands[i % 2]["text"])
    if proof := report["evidence"]:
        secondary = review.verification
        audit = tab(
            "Cross-check",
            [14, 18, 29, 16, 22, 30, 30, 30],
            "PDF text compared with OCR",
            f"Original extraction before edits. PDF subtotal  {source.subtotal or 'Unavailable'}    /    OCR subtotal  {secondary.subtotal or 'Unavailable'}",
            "#A07028",
        )
        differences = []
        for check in proof["rows"]:
            i, j = check["index"], check["ocr_index"]
            ref = f"P{source.rows[i].page} L{source.rows[i].line}"
            original = report["rows"][i]["original"]
            for field in check["changed"] or [None]:
                differences.append(
                    [
                        ref,
                        check["status"].title(),
                        original.get("item", ""),
                        check["confidence"],
                        LABELS.get(field, ""),
                        original.get(field, ""),
                        check["values"].get(field, ""),
                        check["message"],
                    ]
                )
        for j in proof["unpaired"]:
            unpaired = secondary.rows[j]
            differences.append(
                [
                    f"P{unpaired.page} L{unpaired.line}",
                    "OCR only",
                    "",
                    unpaired.confidence,
                    "",
                    "",
                    " • ".join(unpaired.cells),
                    "Check the source for missed rows.",
                ]
            )
        head(
            audit,
            3,
            ["Ref", "Result", "Item", "OCR score", "Field", "PDF text", "OCR reading", "Finding"],
            len(differences),
            1,
        )
        for k, record in enumerate(differences):
            band = bands[k % 2]
            audit.set_row(k + 4, min(400, max(33, 16 * (1 + max(len(str(x)) for x in record) // 25))))
            audit.write_row(k + 4, 0, record, band["text"])
            audit.write_string(
                k + 4, 1, record[1], statuses["match" if record[1] == "Agree" else "review"]
            )
            audit.write(k + 4, 3, record[3], band["score"])
    book.close()
    return output.getvalue()


def export(review: Review, kind: str) -> bytes:
    report = evaluate(review)
    if kind == "json":
        return json.dumps(
            {
                "schema": "quoterowcheck/v1",
                "version": __version__,
                "review": review.model_dump(mode="json"),
                "report": report,
            },
            ensure_ascii=False,
            indent=2,
        ).encode()
    if kind == "csv":
        return encode_csv(flat_rows(review, report))
    if kind == "xlsx":
        return workbook(review, report)
    raise InputError("Choose XLSX, CSV or JSON.")


def restore(data: bytes) -> Review:
    """Recompute results from validated inputs. Ignore any saved totals."""
    try:
        blob = json.loads(data)
        if blob["schema"] == "quoterowcheck/v1":
            return Review.model_validate(blob["review"])
    except (ValueError, TypeError, KeyError, RecursionError):
        pass
    raise InputError("Open a QuoteRowCheck v1 JSON report to restore an extracted table.")
