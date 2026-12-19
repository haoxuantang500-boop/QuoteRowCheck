"""Generate fictional quotes with known discrepancies for reproducible integration tests."""

from decimal import Decimal
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

OUT = Path(__file__).resolve().parents[1] / "quoterowcheck" / "samples"
OUT.mkdir(parents=True, exist_ok=True)
INK = "#152f38"
ACCENT = "#006b59"
SECOND = "#4f666a"
PALE = "#e4f2eb"
BORDER = "#cad7d2"


def draw(c, x, y, text, size=10, bold=False, color=INK, right=False):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    (c.drawRightString if right else c.drawString)(x, A4[1] - y, text)


def rect(c, x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, A4[1] - y - h, w, h, fill=1, stroke=0)


def quote(name, pages, quote_id, total, ruled=True, page_scan=None):
    c = Canvas(str(OUT / name), pagesize=A4, invariant=True)
    c.setTitle(f"Sample supply quote {quote_id}")
    c.setAuthor("QuoteRowCheck")
    for n, rows in enumerate(pages, 1):
        rect(c, 0, 0, A4[0], 7, ACCENT)
        draw(c, 36, 60, "PINE / WORKS", 17, True, ACCENT)
        draw(c, 559, 59, "FICTIONAL SUPPLIER", 9, True, SECOND, True)
        draw(c, 36, 121, "Materials quotation", 25, True)
        draw(c, 559, 119, quote_id, 17, True, ACCENT, True)
        rect(c, 36, 145, 523, 1, BORDER)
        for x, key, val in [
            (36, "PROJECT", "Studio renovation"),
            (220, "ISSUED", "18 Dec 2026"),
            (356, "CURRENCY", "GBP"),
            (490, "PAGE", f"{n} of {len(pages)}"),
        ]:
            draw(c, x, 173, key, 8, True, SECOND)
            draw(c, x, 192, val, 11, True)
        header = ["SKU", "Description", "Unit", "Qty", "Unit price", "Amount"]
        xs = [36, 106, 272, 336, 391, 477, 559]
        start = 234
        h = 34
        rect(c, 36, start, 523, h, PALE)
        for ri, row in enumerate([header] + rows):
            for j, text in enumerate(row):
                draw(
                    c,
                    xs[j + 1] - 9 if j >= 3 else xs[j] + 9,
                    start + ri * h + 21,
                    text,
                    9.5,
                    ri == 0,
                    INK,
                    j >= 3,
                )
        if ruled:
            c.setStrokeColor(HexColor(BORDER))
            c.setLineWidth(0.6)
            for x in xs:
                c.line(x, A4[1] - start, x, A4[1] - start - h * (len(rows) + 1))
            for y in range(start, start + h * (len(rows) + 1) + 1, h):
                c.line(36, A4[1] - y, 559, A4[1] - y)
        if n == len(pages):
            y = start + h * (len(rows) + 1) + 20
            rect(c, 312, y, 247, 39, INK)
            draw(c, 325, y + 24, "Subtotal (GBP)", 11, True, "#ffffff")
            draw(c, 546, y + 25, total, 13, True, "#ffffff", True)
        else:
            draw(
                c,
                559,
                start + h * (len(rows) + 1) + 31,
                "Continued on the next page",
                10,
                False,
                SECOND,
                True,
            )
        rect(c, 36, 753, 523, 1, BORDER)
        draw(c, 36, 777, "Prices exclude VAT and shipping. All amounts are in GBP.", 10, False, SECOND)
        draw(c, 36, 797, "Synthetic data for testing only.", 9, False, SECOND)
        draw(c, 559, 797, f"{quote_id}  /  {n}", 9, True, SECOND, True)
        if page_scan is not None:
            c.drawImage(ImageReader(page_scan), 0, 0, width=A4[0], height=A4[1])
        c.showPage()
    c.save()


def scan():
    with pdfium.PdfDocument(OUT / "quote.pdf") as doc:
        page = doc[0]
        bitmap = page.render(scale=2.3)
        bitmap.to_pil().save(OUT / "scan.png")
        bitmap.close()
        page.close()


def build():
    a = [
        ["PW-101", "Acoustic panels", "pc", "8", "42.50", "340.00"],
        ["PW-102", "Oak worktop", "pc", "2", "125.00", "275.00"],
        ["PW-103", "Cable tray", "m", "12", "4.80", "57.60"],
        ["PW-104", "LED strip", "m", "7.5", "8.00", "60.00"],
        ["PW-105", "Hinge set", "pair", "10", "6.30", "63.00"],
        ["PW-106", "Floor underlay", "roll", "3", "41.00", "123.00"],
    ]
    b = [
        ["PW-107", "Wall brackets", "pc", "14", "6.50", "91.00"],
        ["PW-108", "Birch shelving", "pc", "4", "72.00", "263.00"],
        ["PW-109", "Matte varnish", "L", "6", "16.25", "97.50"],
        ["PW-110", "Fastener kit", "box", "5", "8.40", "42.00"],
        ["PW-111", "Door stop", "pc", "4", "5.00", "20.00"],
        ["PW-112", "Edge trim", "m", "6", "9.00", "54.00"],
    ]

    def subtotal(rows):
        return f"{sum(Decimal(r[5]) for r in rows):,.2f}"

    quote("materials.pdf", [a, b], "PW-284", subtotal(a + b))
    a[1][-1] = "250.00"
    b[1][-1] = "288.00"
    b[2][2] = "can"
    b[4] = ["PW-121", "Cable ties", "pack", "3", "5.00", "15.00"]
    quote("revision.pdf", [a, b], "PW-284-R2", subtotal(a + b))
    quote("borderless.pdf", [a], "PW-285", subtotal(a), ruled=False)
    # Emulate a scanned quote with a stale searchable text layer. Both versions
    # balance independently. The visible page contains two worktops, not three.
    with pdfium.PdfDocument(OUT / "borderless.pdf") as doc:
        page = doc[0]
        bitmap = page.render(scale=2.5)
        image = bitmap.to_pil().convert("RGB")
        bitmap.close()
        page.close()
    a[1][3], a[1][5] = "3", "375.00"
    quote("layers.pdf", [a], "PW-285", subtotal(a), ruled=False, page_scan=image)
    scan()


if __name__ == "__main__":
    build()
