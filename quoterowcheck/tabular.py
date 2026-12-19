"""Import CSV and spreadsheet tables while retaining the original row references."""

import csv
import io
import re
import zipfile
from decimal import Decimal
from pathlib import Path

from .fields import clean, label_kind, map_columns, score_header
from .models import MAX_COLS, MAX_ROWS, InputError, RawRow, Source
from .numbers import TOKENS, currency_codes


def human_money(text):
    return bool(re.search(r"\d", text))


def collect_hints(text):
    # OCR occasionally joins a recognized label to its code, e.g. CurrencyEUR.
    text = re.sub(r"(?i)\b(currency|ccy|subtotal|total)([a-z]{3})\b", r"\1 \2", text)
    result = set(currency_codes(text))
    unmarked = TOKENS.sub("", text)
    if "¥" in unmarked or "￥" in unmarked:
        result.add("¥")
    if "$" in unmarked:
        result.add("$")
    return sorted(result)


class Table:
    def __init__(self, filename, kind, method):
        self.filename = filename
        self.kind = kind
        self.method = method
        self.headers = []
        self.rows = []
        self.hints = set()
        self.warnings = []
        self.footer = []
        self.adjustments = False
        self.pages = 1
        self.sheet = ""
        self.sheets = []

    def warn(self, message):
        if message not in self.warnings and len(self.warnings) < 90:
            self.warnings.append(message)

    def hint(self, text):
        self.hints.update(collect_hints(text))

    def add_headers(self, labels):
        labels = [clean(x) for x in labels]
        if max(map(len, labels), default=0) > 1500 or len(labels) > MAX_COLS:
            raise InputError(f"Use up to {MAX_COLS} columns and shorter headings.")
        if not self.headers:
            self.headers = labels
        self.hint(" ".join(labels))

    def add(self, cells, page=1, line=1, bbox=None, confidence=None, flags=None, numeric=None):
        flags = list(flags or [])
        if not any(cells):
            return
        cells = [clean(c) for c in cells]
        if len(cells) > MAX_COLS or max(map(len, cells), default=0) > 1500:
            raise InputError("A row is too wide. Limit it to 60 fields of 1,500 characters each.")
        if score_header(cells) >= 3 and not any(human_money(c) for c in cells):
            if map_columns(cells) != map_columns(self.headers):
                raise InputError(
                    "The column order changes within this file. Split the tables and check each one."
                )
            self.hint(" ".join(cells))
            return
        nonempty = [c for c in cells if c]
        if len(nonempty) >= 2:
            kind = label_kind(" ".join(nonempty[:-1]))
            if kind and human_money(nonempty[-1]):
                self.hint(" ".join(nonempty[:-1]))
                last = max(i for i, value in enumerate(cells) if value)
                self.add_footer(kind, nonempty[-1], last in (numeric or []))
                return
        if len(cells) != len(self.headers):
            flags.append("Column count differs from the header. Verify the alignment.")
        if len(self.rows) >= MAX_ROWS:
            raise InputError(f"Too many items. Split this quote into groups of up to {MAX_ROWS} lines.")
        if len(cells) > len(self.headers):
            self.headers += [""] * (len(cells) - len(self.headers))
        self.rows.append(
            RawRow(
                cells=cells,
                page=page,
                line=line,
                bbox=bbox,
                confidence=confidence,
                flags=flags,
                numeric_columns=numeric or [],
            )
        )

    def add_footer(self, kind, value, numeric=False):
        if kind == "adjustment":
            self.adjustments = True
            self.warn(
                "Additional charges, tax or discounts outside the line table are not included in the calculation."
            )
        elif kind != "carry":
            self.footer.append((kind, value, numeric))
            self.hint(value)

    def build(self):
        if not self.headers or not self.rows:
            raise InputError("No item rows found. Try a CSV with a header and at least one item.")
        subs = [(v, n) for k, v, n in self.footer if k == "subtotal"]
        totals = subs or (
            [] if self.adjustments else [(v, n) for k, v, n in self.footer if k == "total"]
        )
        if len(totals) > 1:
            self.warn("Multiple subtotals found. Only the sum of extracted lines is shown.")
        return Source(
            filename=self.filename,
            kind=self.kind,
            method=self.method,
            headers=self.headers,
            rows=self.rows,
            subtotal=totals[0][0] if len(totals) == 1 else "",
            numeric_subtotal=len(totals) == 1 and totals[0][1],
            hints=sorted(self.hints),
            warnings=self.warnings,
            pages=self.pages,
            sheet=self.sheet,
            sheets=self.sheets,
        )


def read_csv(data):
    try:
        text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputError("Please save the file as a UTF-8 CSV and try again.") from exc
    if "\x00" in text:
        raise InputError("This file does not look like CSV text.")
    # Choose the delimiter with the most recognizable header, then widest regular row.
    choices = []
    for sep in [",", ";", "\t", "|"]:
        try:
            from itertools import islice

            rows = list(islice(csv.reader(io.StringIO(text[:64000]), delimiter=sep), 30))
            widths = sorted(len(r) for r in rows if len(r) > 1)
            rank = (
                max((score_header(r) for r in rows), default=0),
                len(widths),
                widths[len(widths) // 2] if widths else 0,
            )
            choices.append((rank, sep))
        except csv.Error:
            continue
    if not choices:
        raise InputError("Could not read the separators. Try a comma-separated UTF-8 file.")
    sep = max(choices, key=lambda item: item[0])[1]
    try:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=sep, strict=True)
        for cells in reader:
            if any(c.strip() for c in cells):
                yield reader.line_num, cells, [], []
    except csv.Error as exc:
        raise InputError("A CSV field is too long or has unmatched quotes.") from exc


def inspect_workbook(data, table, requested):
    from openpyxl import load_workbook

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            parts = archive.infolist()
            if len(parts) > 1500 or sum(i.file_size for i in parts) > 36 * 1024 * 1024:
                raise InputError(
                    "This workbook is too large after decompression. Export one sheet as CSV."
                )
            if any(i.filename.lower().endswith("vbaproject.bin") for i in parts):
                raise InputError("Macro-enabled workbooks are not supported.")
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        visible = [ws.title for ws in book.worksheets if ws.sheet_state == "visible"]
        if not visible or len(visible) > 128:
            raise InputError("Choose a workbook with 1 to 128 visible worksheets.")
        if requested and requested not in visible:
            raise InputError("Choose a visible sheet in this workbook.")
        table.sheets = visible
        # Prefer a sheet with a recognizable header over a cover or instructions page.
        table.sheet = requested or visible[0]
        if not requested and len(visible) > 1:
            for title in visible:
                probe = book[title]
                if (probe.max_column or 0) > MAX_COLS or (probe.max_row or 0) > 10000:
                    continue
                rows = probe.iter_rows(max_row=30, max_col=MAX_COLS, values_only=True)
                if any(score_header([str(x or "") for x in row]) >= 3 for row in rows):
                    table.sheet = title
                    break
        ws = book[table.sheet]
        if (ws.max_row or 0) > 10000 or (ws.max_column or 0) > MAX_COLS:
            raise InputError("Too many cells. Save the quote area separately and retry.")
        if len(visible) > 1:
            table.warn(
                f"Checking only the selected sheet ({table.sheet}). Other sheets have not been included."
            )
        # Never execute formulas or infer a price from stale cached results.
        for line, row in enumerate(ws.iter_rows(), 1):
            if line > 10000:
                raise InputError("The selected sheet has too many rows.")
            values = []
            flags = []
            numeric = []
            for cell in row:
                value = cell.value
                if cell.data_type in ("f", "e"):
                    value = "[formula]" if cell.data_type == "f" else "[cell error]"
                    if not flags:
                        flags.append(
                            "Contains a formula or spreadsheet error. Supply a verified value."
                        )
                    table.warn(
                        "Formula and error cells need manual review. Export values as CSV for calculated sheets."
                    )
                elif value is None:
                    value = ""
                elif isinstance(value, (int, float)) and not isinstance(value, bool):
                    numeric.append(len(values))
                    fmt = cell.number_format or ""
                    if fmt and fmt != "General":
                        # Strip the Excel locale prefix from formats such as [$€-407].
                        table.hint(re.sub(r"\[\$([^\]-]*)-[A-Fa-f0-9]+\]", r"\1", fmt))
                    if "%" in fmt:
                        value = format(Decimal(str(value)) * 100, "f") + "%"
                    else:
                        value = format(Decimal(str(value)), "f")
                values.append(str(value))
            while values and not values[-1].strip():
                values.pop()
            if values:
                yield line, values, flags, numeric
        book.close()
    except InputError:
        raise
    except Exception as exc:
        raise InputError(
            "The workbook could not be read. Use an unencrypted .xlsx or export a CSV."
        ) from exc


def tabular(data, filename, sheet="", header_row=0):
    excel = Path(filename).suffix.lower() == ".xlsx"
    table = Table(filename, "xlsx" if excel else "csv", "Excel table" if excel else "Delimited text")
    records = []
    source = inspect_workbook(data, table, sheet) if excel else read_csv(data)
    for line, cells, flags, numeric in source:
        if len(cells) > MAX_COLS or line > 200000:
            raise InputError("The table is too wide or long. Export only the quote area.")
        if len(records) > MAX_ROWS + 100:
            raise InputError("Use a smaller file with up to 2,000 item rows.")
        records.append((line, cells, flags, numeric))
    if len(records) < 2:
        raise InputError("Provide a header row followed by at least one item.")
    if header_row:
        idx = next((i for i, row in enumerate(records) if row[0] == header_row), None)
        if idx is None:
            raise InputError("The chosen header row is blank or outside the sheet.")
    else:
        idx = max(range(min(30, len(records))), key=lambda i: score_header(records[i][1]))
        if score_header(records[idx][1]) < 2:
            idx = next((i for i, row in enumerate(records) if len(row[1]) >= 3), 0)
    line, labels, _, _ = records[idx]
    if len(labels) < 2:
        raise InputError(
            "No column separators found. Try a CSV with headers Item, Qty, Unit price, Amount."
        )
    table.add_headers(labels)
    for _, cells, _, _ in records[:idx]:
        table.hint(" ".join(cells))
    for line, cells, flags, numeric in records[idx + 1 :]:
        if excel and len(cells) < len(labels):
            cells = cells + [""] * (len(labels) - len(cells))
        table.add(cells, line=line, flags=flags, numeric=numeric)
    return table.build()
