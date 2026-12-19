from pathlib import Path

import pytest

from quoterowcheck.engine import evaluate
from quoterowcheck.fields import header
from quoterowcheck.ingest import ocr_available, read_document
from quoterowcheck.layout import Word, extend_header, page_marker

SAMPLES = Path(__file__).parents[1] / "quoterowcheck" / "samples"
MAPPING = {"item": 0, "qty": 1, "price": 2, "amount": 3}


def test_page_footers_are_not_products():
    assert page_marker(
        "Terms on reverse Q-123 / 2", ["Terms on reverse", "", "", "Q-123/2"], MAPPING, 0.91
    )
    assert page_marker("Page 1 of 2", ["Page", "", "", "1 of 2"], MAPPING, 0.91)
    assert page_marker(
        "Continued on the next page", ["Continued on the next page", "", "", ""], MAPPING, 0.58
    )
    assert not page_marker("Bracket 1 6/2", ["Bracket", "1", "", "6/2"], MAPPING, 0.95)
    assert not page_marker("Bracket 6/2", ["Bracket", "", "", "6/2"], MAPPING, 0.61)


@pytest.mark.ocr
@pytest.mark.skipif(not ocr_available(), reason="Install the OCR extra")
def test_scanned_materials_have_twelve_items_not_a_footer():
    name = "materials.pdf"
    review, _ = read_document((SAMPLES / name).read_bytes(), name, ocr="always")
    result = evaluate(review)
    assert len(result["rows"]) == 12
    assert result["summary"]["quoted"] == "1486.10"
    assert result["summary"]["mismatches"] == 2
    assert result["summary"]["difference"] == "0.00"
    for row in result["rows"]:
        if not row["values"].get("unit"):
            assert row["status"] in ("review", "mismatch")


def test_stacked_headers_only_join_aligned_words():
    top = [Word(x, 20, x + 30, 30, text) for x, text in enumerate_header()]
    original = list(top)
    extended = extend_header(top, [Word(132, 33, 150, 43, "price")])
    assert header(extended[2].text) == "price"
    assert top == original
    assert extend_header(top, [Word(132, 65, 150, 75, "price")]) == top
    assert extend_header(top, [Word(132, 33, 150, 43, "22.99")]) == top
    assert header("Unitrate") == "price"
    assert header("LineTotal") == "amount"


def enumerate_header():
    return zip((5, 65, 125, 180), ("Item", "Qty", "Unit", "Amount"), strict=True)
