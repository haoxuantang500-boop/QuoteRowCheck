"""Fictional quotes. Truth is calculated with integer cents before rendering."""

import io
from dataclasses import dataclass
from random import Random

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

LABELS = {
    "basic": ("Item", "Qty", "Unit price", "Amount"),
    "code": ("SKU", "Description", "Qty", "Rate", "Line total"),
    "units": ("Item code", "Description", "Unit", "Qty", "Unit cost", "Total"),
    "discount": ("Product", "Quantity", "Unit price", "Discount %", "Net amount"),
    "alias": ("Material", "Qty", "Unit rate", "Value"),
    "wrapped": ("Description", "Quantity", "Unit price", "Amount"),
}
WIDTHS = {
    "basic": [225, 68, 112, 110],
    "code": [79, 180, 65, 85, 106],
    "units": [77, 154, 58, 51, 85, 90],
    "discount": [157, 73, 95, 95, 95],
    "alias": [218, 71, 114, 112],
    "wrapped": [212, 85, 110, 108],
}
ITEMS = [
    "Anchor bolts",
    "Corner bracket",
    "Primer",
    "Floor tile",
    "Blue tape",
    "Oak trim",
    "Wall panel",
    "Hinge pack",
    "Rubber seal",
    "Copper tube",
    "Handle kit",
    "Wire spool",
    "Light switch",
    "Floor mat",
    "Cabinet lock",
    "Drill bit",
    "Pressure gauge",
    "Steel plate",
    "Paper roll",
    "Brass elbow",
    "Steel door",
]


@dataclass(frozen=True)
class Case:
    name: str
    form: str = "basic"
    ruled: bool = True
    code: str = "USD"
    comma: bool = False
    count: int = 6
    size: float = 10.5
    pitch: int = 32
    shade: str = "#243441"
    multi: bool = False
    clean: bool = False
    split_header: bool = False
    fractional: bool = False


CASES = [
    Case("Basic grid"),
    Case("No borders", ruled=False, clean=True),
    Case("Item codes", "code", code="GBP", count=7),
    Case("Unit column", "units", code="GBP", size=9.5),
    Case("Decimal comma", "basic", code="EUR", comma=True),
    Case("EU no borders", "alias", False, "EUR", True, count=7),
    Case("Line discounts", "discount", size=9.5),
    Case("Fractional qty", "basic", code="CAD", fractional=True),
    Case("Compact print", "code", False, size=8, pitch=20, count=10),
    Case("Pale text", "basic", shade="#879399", clean=True),
    Case("Two pages", "units", multi=True, size=9.5),
    Case("Wrapped item", "wrapped", pitch=43, code="GBP"),
    Case("Stacked header", split_header=True),
    Case("Dense grid", "alias", pitch=17, size=7.5, count=14, clean=True),
]


def money(value, comma):
    text = f"{value // 100:,}.{value % 100:02d}"
    return text.translate(str.maketrans(".,", ",.")) if comma else text


def generate(case: Case):
    rng = Random("qrc-bench-v1/" + case.name)
    stream = io.BytesIO()
    canvas = Canvas(stream, pagesize=A4, invariant=True)
    canvas.setTitle("Fictional quote for a local extraction test")
    canvas.setAuthor("QuoteRowCheck")
    width, height = A4
    xs = [40]
    for step in WIDTHS[case.form]:
        xs.append(xs[-1] + step)

    def word(text, x, top, size=10, bold=False, right=False, color="#233847"):
        canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        canvas.setFillColor(HexColor(color))
        (canvas.drawRightString if right else canvas.drawString)(x, height - top, text)

    expected = []
    items = rng.sample(ITEMS, case.count * (1 + int(case.multi)))
    total = 0
    pages = 2 if case.multi else 1
    for p in range(1, pages + 1):
        word("FIELD SUPPLY CO.", 40, 58, 16, True, color="#006D60")
        word("FICTIONAL QUOTE", 555, 58, 11, True, True)
        word("Workshop materials", 40, 112, 21, True)
        word(f"Currency  {case.code}", 40, 147, 11, True)
        word(f"Page {p} of {pages}", 555, 147, 10, False, True)
        start = 186
        pitch = case.pitch
        canvas.setFillColor(HexColor("#e8efef"))
        canvas.rect(40, height - start - pitch, 515, pitch, fill=1, stroke=0)
        if case.ruled:
            canvas.setLineWidth(0.55)
            canvas.setStrokeColor(HexColor("#a2b4b4"))
            for x in xs:
                canvas.line(x, height - start, x, height - start - pitch * (case.count + 1))
            for j in range(case.count + 2):
                y = height - start - j * pitch
                canvas.line(40, y, 555, y)
        for line in range(case.count + 1):
            cy = start + pitch * (line + 0.5)
            if line == 0:
                cells = LABELS[case.form]
            else:
                offset = (p - 1) * case.count + line - 1
                code = f"FS-{301 + offset}"
                item = items[offset]
                qty10 = rng.randint(2, 15) * 10 + (5 if case.fractional and line % 2 else 0)
                cents = rng.randint(201, 24995)
                discount = [0, 5, 10, 15][line % 4] if case.form == "discount" else 0
                # Round from integer tenths of a unit and cents to the nearest cent.
                expected_cents = (qty10 * cents * (100 - discount) + 500) // 1000
                gap = 0 if case.clean else 425 if line == 2 else -425 if line == 5 else 0
                printed = expected_cents + gap
                total += printed
                qty = f"{qty10 // 10}" + (".5" if qty10 % 10 else "")
                numbers = [qty, money(cents, case.comma), money(printed, case.comma)]
                if case.form == "wrapped" and line in (1, 4):
                    item += "\nfor indoor assembly"
                unit = ["pcs", "box", "set", "pack"][offset % 4]
                cells = {
                    "basic": [item, *numbers],
                    "code": [code, item, *numbers],
                    "units": [code, item, unit, *numbers],
                    "discount": [item, *numbers[:2], str(discount) + "%", numbers[2]],
                    "alias": [item, *numbers],
                    "wrapped": [item, *numbers],
                }[case.form]
                expected.append(
                    dict(
                        page=p,
                        cy=cy / height,
                        tolerance=0.43 * pitch / height,
                        item=" ".join(item.split()),
                        qty=qty,
                        price=f"{cents // 100}.{cents % 100:02d}",
                        amount=f"{printed // 100}.{printed % 100:02d}",
                        gap=gap,
                    )
                )
            for i, cell in enumerate(cells):
                if line == 0 and case.split_header and cell == "Unit price":
                    cell = "Unit\nprice"
                numeric = i >= len(cells) - (4 if case.form == "discount" else 3)
                x = xs[i + 1] - 7 if numeric else xs[i] + 7
                parts = cell.splitlines()
                for k, part in enumerate(parts):
                    y = cy + case.size * 0.32 + (k - (len(parts) - 1) / 2) * (case.size + 2)
                    word(part, x, y, case.size, not line, numeric, case.shade)
        bottom = start + pitch * (case.count + 1) + 30
        if p == pages:
            word(f"Subtotal ({case.code})", 342, bottom, 11, True)
            word(money(total, case.comma), 548, bottom, 11, True, True)
        else:
            word("Continued on the next page", 548, bottom, 10, False, True)
        word("Sample document for software testing", 40, 781, 9)
        canvas.showPage()
    canvas.save()
    return stream.getvalue(), expected
