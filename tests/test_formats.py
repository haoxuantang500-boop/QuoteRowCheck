import io
from decimal import Decimal

import pytest
from openpyxl import Workbook

from quoterowcheck.engine import evaluate
from quoterowcheck.ingest import read_document
from quoterowcheck.models import Edit, Settings
from quoterowcheck.numbers import parse
from quoterowcheck.tabular import collect_hints


@pytest.mark.parametrize(
    "weird", ["1 USD 234", "1 ₹ 000", "1 ¥ 000", "$19$", "$$31", "2.0€0", "1 £ 000", "5,2$0"]
)
def test_reject_currency_markers_inside_a_number(weird):
    with pytest.raises(ValueError):
        parse(weird, "auto")


@pytest.mark.parametrize(
    "label,expected",
    [
        ("CurrencyEUR", ["EUR"]),
        ("currencyCAD Page 1", ["CAD"]),
        ("Subtotal (GBP)", ["GBP"]),
        ("TotalUSD", ["USD"]),
        ("SkyCAD", []),
        ("Total price ¥", ["¥"]),
        ("Unit price US$", ["USD"]),
    ],
)
def test_currency_hints(label, expected):
    assert collect_hints(label) == expected


def test_footer_currency_controls_amounts():
    source = b"Item,Qty,Price,Amount\nPads,3,1.50,4.50\nSubtotal (EUR),,,4.50"
    r = evaluate(read_document(source, "quote.csv")[0])
    assert r["currency"] == "EUR" and r["summary"]["printed_gap"] == "0.00"
    assert not r["warnings"]


@pytest.mark.parametrize(
    "text,currency",
    [
        ("Pads,3,$5,0,15", "GBP"),
        ("Pads,3,5,EUR 1,14", "USD"),
        ("Pads,3,5,0,15 CAD", "USD"),
        ("Pads,3,¥10,0,30", "EUR"),
    ],
)
def test_conflicting_currency_markers_stop_aggregation(text, currency):
    data = ("Item,Qty,Price,Discount,Amount\n" + text).encode()
    r = evaluate(read_document(data, "t.csv", settings=Settings(currency=currency))[0])
    assert r["summary"]["calculated"] is None
    assert r["needs_review"]


def test_excel_uses_underlying_numbers_and_recognizes_currency_format():
    book = Workbook()
    book.active.title = "Cover"
    book.active.append(["Vendor sheet"])
    sheet = book.create_sheet("Prices")
    sheet.append(["Item", "Quantity", "Price", "Amount"])
    sheet.append(["Parts", 1000, 1.234, 1234])
    sheet["C2"].number_format = "€#,##0.000"
    stream = io.BytesIO()
    book.save(stream)
    review = read_document(stream.getvalue(), "price.xlsx", settings=Settings(number_style="comma"))[0]
    report = evaluate(review)
    assert review.source.sheet == "Prices"
    assert report["currency"] == "EUR"
    assert report["rows"][0]["parsed"]["price"] == "1.234"
    assert report["summary"]["calculated"] == "1234.00"
    review.edits[0] = Edit(values={"price": "2,515"})
    assert evaluate(review)["summary"]["calculated"] == "2515.00"


def test_currency_precision_and_yen():
    doc = "Item,Qty,Price (¥),Amount\nInk,3,10,30"
    review, _ = read_document(doc.encode(), "t.csv")
    assert evaluate(review)["summary"]["calculated"] is None
    review.settings = Settings(currency="JPY")
    assert evaluate(review)["summary"]["calculated"] == "30"
    assert parse("JP¥500", "auto") == Decimal("500")


@pytest.mark.parametrize("subtotal", [24.5, "24,50"])
def test_excel_subtotal_keeps_its_storage_type_when_decimals_use_commas(subtotal):
    book = Workbook()
    sheet = book.active
    sheet.append(["Item", "Qty", "Unit Price", "Amount (EUR)"])
    sheet.append(["Case", 2, 12.25, 24.50])
    sheet.append(["Subtotal", None, None, subtotal])
    buf = io.BytesIO()
    book.save(buf)
    q, _ = read_document(buf.getvalue(), "parts.xlsx", settings=Settings(number_style="comma"))
    result = evaluate(q)
    assert result["summary"]["printed_gap"] == "0.00"
    assert not result["warnings"]
