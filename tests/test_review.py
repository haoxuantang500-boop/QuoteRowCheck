from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from quoterowcheck.compare import compare
from quoterowcheck.engine import evaluate
from quoterowcheck.ingest import ocr_available, read_document
from quoterowcheck.models import Edit, InputError, Review, Settings
from quoterowcheck.numbers import parse

SAMPLES = Path(__file__).resolve().parents[1] / "quoterowcheck" / "samples"


def sample(name="quote.pdf", **options):
    return read_document((SAMPLES / name).read_bytes(), name, **options)[0]


def lines(body, currency="USD", style="auto", headers="Item,Qty,Unit price,Amount"):
    return read_document(
        (headers + "\n" + body).encode(),
        "demo.csv",
        settings=Settings(currency=currency, number_style=style),
    )[0]


def test_pdf_and_csv_same_result():
    pdf = evaluate(sample())
    csv = evaluate(sample("quote.csv"))
    assert pdf["summary"]["mismatches"] == 1
    assert pdf["summary"]["calculated"] == "260.00"
    assert pdf["summary"]["difference"] == "10.00"
    assert pdf["summary"]["subtotal"] == "270.00"
    assert pdf["summary"]["printed_gap"] == "0.00"
    assert [r["values"] for r in pdf["rows"]] == [r["values"] for r in csv["rows"]]
    assert pdf["warnings"] == []
    assert csv["currency"] == "USD" and csv["warnings"]


def test_offsetting_errors_and_two_page_preview():
    review, images = read_document(
        (SAMPLES / "materials.pdf").read_bytes(), "materials.pdf", previews=True
    )
    assert len(images) == 2
    assert all(x.startswith("data:image/jpeg;base64,") for x in images)
    report = evaluate(review)
    assert [(r["page"], r["gap"]) for r in report["rows"] if r["status"] == "mismatch"] == [
        (1, "25.00"),
        (2, "-25.00"),
    ]
    for raw in review.source.rows:
        x, y, x1, y1 = raw.bbox
        assert 0 <= x < x1 <= 1 and 0 <= y < y1 <= 1
    assert report["summary"]["difference"] == "0.00"
    assert report["summary"]["over"] == "25.00"
    assert report["summary"]["under"] == "-25.00"
    assert report["needs_review"]


def test_revision():
    c = compare(sample("materials.pdf"), sample("revision.pdf"))
    assert c["by"] == "sku"
    assert c["counts"] == dict(added=1, removed=1, changed=3, unchanged=8, ambiguous=0)
    assert c["total_change"] == "-5.00"
    assert next(r for r in c["rows"] if r["key"] == "pw-109")["changed"] == ["unit"]


def test_duplicates_are_not_paired():
    quote = lines("Cables,1,1,1\nCables,2,1,2")
    c = compare(quote, quote)
    assert c["counts"]["ambiguous"] == 1 and c["rows"][0]["before"] == [0, 1]


def test_compare_currencies():
    a = lines("Tube,2,1,2", "JPY")
    b = lines("Tube,2,1,2", "GBP")
    changes = compare(a, b)
    assert changes["rows"][0]["delta"] is None
    assert changes["total_change"] is None
    assert not changes["same_currency"]


def test_borderless():
    doc = sample("borderless.pdf")
    assert doc.source.method == "PDF text"
    report = evaluate(doc)
    assert not report["needs_review"]
    assert report["summary"]["calculated"] == "893.60"


def test_decimal_comma_and_discount():
    report = evaluate(sample("euro.csv"))
    assert report["currency"] == "EUR"
    assert report["style"] == "comma"
    assert report["summary"]["quoted"] == "2544.00"
    assert report["summary"]["calculated"] == "2539.00"
    assert report["rows"][2]["gap"] == "5.00"


def test_invalid_or_mixed_never_becomes_zero():
    q = lines("Line,,12.50,0\nOther,1,7.80,7.80")
    r = evaluate(q)
    assert r["summary"]["quoted"] is None
    assert r["rows"][0]["status"] == "review"
    assert r["rows"][0]["expected"] is None
    assert r["rows"][1]["gap"] == "0.00"
    assert evaluate(lines("A,2,1.00,€2.00"))["summary"]["calculated"] is None


@pytest.mark.parametrize(
    "text,mode,value",
    [
        ("$1,234.50", "dot", "1234.50"),
        ("1 234,50 €", "comma", "1234.50"),
        ("1234.00", "auto", "1234.00"),
        ("1,234", "comma", "1.234"),
        ("1,234", "dot", "1234"),
        ("CHF 1’254.60", "dot", "1254.60"),
        ("1\u202f444,50", "auto", "1444.50"),
        ("0", "auto", "0"),
        ("US$0.18", "auto", "0.18"),
    ],
)
def test_parse_money(text, mode, value):
    assert parse(text, mode) == Decimal(value)


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "NaN",
        "∞",
        "-3",
        "1,234",
        "12,34,567",
        "1001.3.5",
        "$5$0",
        "12,5.50",
        "1e6",
        "200%",
        "(22)",
        "12 34",
        "1.2222222",
    ],
)
def test_reject_bad_numbers(bad):
    with pytest.raises(ValueError):
        parse(bad, "auto")


def test_precise_rounding():
    r = evaluate(lines("Pen,3,0.10,0.30\nCard,1,2.675,2.68", style="dot"))
    assert r["summary"]["calculated"] == "2.98"
    assert not r["needs_review"]
    for currency, amount in [("JPY", "3"), ("KWD", "2.675")]:
        a = evaluate(lines(f"Card,1,2.675,{amount}", currency, "dot"))
        assert a["summary"]["calculated"] == amount and not a["needs_review"]


def test_fixed_discount():
    r = evaluate(lines("Paper,2,8.50,2.00,15.00", headers="Item,Qty,Price,Discount,Amount"))
    assert r["rows"][0]["expected"] == "15.00"


def test_edit_is_reversible_and_subtotal_is_independent():
    q = sample()
    before = q.source.model_dump()
    q.edits[0] = Edit(values={"amount": "90.00"}, note="Supplier confirmed")
    r = evaluate(q)
    assert q.source.model_dump() == before
    assert r["summary"]["mismatches"] == 0
    assert r["summary"]["printed_gap"] == "-10.00"
    assert r["rows"][0]["changed"] == ["amount"]
    assert r["warnings"]
    q.edits.clear()
    assert evaluate(q)["summary"]["mismatches"] == 1


def test_excluded_lines():
    q = lines("Tape,2,2,4\nSpare,2,3,4")
    with pytest.raises(ValidationError):
        Edit(excluded=True)
    q.edits[1] = Edit(excluded=True, note="Optional line")
    assert evaluate(q)["summary"]["quoted"] == "4.00"
    q.edits[0] = Edit(excluded=True, note="Not requested")
    assert evaluate(q)["summary"]["quoted"] is None


def test_broken_mapping():
    q = lines("Pens,4,1,4", headers="Goods,Unknown,Price,Total")
    assert evaluate(q)["missing"] == ["qty"]
    with pytest.raises(ValidationError):
        Review(source=q.source, mapping={"item": 0, "qty": 0})
    assert not evaluate(Review(source=q.source, mapping={**q.mapping, "qty": 1}, settings=q.settings))[
        "needs_review"
    ]


@pytest.mark.parametrize(
    "name,data",
    [
        ("no.csv", b""),
        ("test.pdf", b"bad"),
        ("test.xlsx", b"bad"),
        ("t.csv", b"Col\nonly"),
        ("random.bin", b"0"),
    ],
)
def test_reject_bad_files(name, data):
    with pytest.raises(InputError):
        read_document(data, name)


@pytest.mark.ocr
@pytest.mark.skipif(not ocr_available(), reason="Install the OCR extra")
def test_recognizes_real_bitmap():
    doc = sample("scan.png")
    assert all(r.confidence is not None for r in doc.source.rows)
    r = evaluate(doc)
    assert r["summary"]["mismatches"] == 1 and r["summary"]["difference"] == "10.00"
    assert r["summary"]["quoted"] == "270.00" and len(r["rows"]) == 4
    assert r["warnings"]
