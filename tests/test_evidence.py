import csv
import io
from pathlib import Path

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from quoterowcheck.engine import evaluate
from quoterowcheck.evidence import differs
from quoterowcheck.ingest import ocr_available, read_document
from quoterowcheck.models import Edit, InputError, Review
from quoterowcheck.reports import export, restore

SAMPLES = Path(__file__).parents[1] / "quoterowcheck" / "samples"


def native():
    return read_document((SAMPLES / "layers.pdf").read_bytes(), "layers.pdf", ocr="never")[0]


def with_reading():
    review = native()
    other = review.source.model_copy(deep=True)
    other.method = "Local OCR"
    other.warnings = []
    other.rows[1].cells[3] = "2"
    other.rows[1].cells[5] = "250.00"
    other.subtotal = "893.60"
    return Review(**{**review.model_dump(), "verification": other})


def test_pdf_with_a_large_image_does_not_silently_pass():
    report = evaluate(native())
    assert report["summary"]["mismatches"] == 0
    assert report["needs_review"] and "searchable text" in report["warnings"][0]


def test_compare_before_edits_and_keep_evidence():
    review = with_reading()
    result = evaluate(review)
    assert result["evidence"]["different"] == 1
    assert result["evidence"]["agreed"] == 5
    assert result["evidence"]["rows"][1]["changed"] == ["qty", "amount"]
    assert result["rows"][1]["status"] == "review"
    assert result["summary"]["review"] == 1
    assert "subtotal" in result["evidence"]["warnings"][0]
    review.edits[1] = Edit(values={"qty": "2", "amount": "250.00"}, verified=True)
    corrected = evaluate(review)
    assert corrected["rows"][1]["status"] == "match"
    assert corrected["summary"]["quoted"] == "893.60"
    assert corrected["evidence"]["different"] == 1
    assert corrected["summary"]["printed_gap"] == "-125.00"
    assert restore(export(review, "json")) == review
    book = load_workbook(io.BytesIO(export(review, "xlsx")))
    assert book["Cross-check"]["F6"].value == "3"
    assert book["Cross-check"]["G6"].value == "2"
    rows = list(csv.DictReader(io.StringIO(export(review, "csv").decode("utf-8-sig"))))
    assert rows[1]["OCR amount"] == "250.00"
    assert rows[1]["Original amount"] == "375.00"


def test_dropped_or_extra_ocr_lines_cannot_shift_other_pairs():
    r = with_reading()
    r.verification.rows.pop(0)
    result = evaluate(r)["evidence"]
    assert result["rows"][0]["status"] == "missing"
    assert result["rows"][1]["ocr_index"] == 0
    assert result["rows"][2]["status"] == "agree"
    r.verification.rows.insert(1, r.verification.rows[0].model_copy())
    result = evaluate(r)["evidence"]
    assert result["rows"][1]["status"] == "ambiguous"
    assert result["unpaired"] == [0, 1]
    assert result["rows"][2]["ocr_index"] == 2


def test_missing_columns_and_low_scores():
    r = with_reading()
    r.verification.rows[2].confidence = 0.51
    assert evaluate(r)["evidence"]["rows"][2]["status"] == "uncertain"
    assert evaluate(r)["rows"][2]["status"] == "review"
    r.verification.headers[4] = "Unknown"
    assert evaluate(r)["evidence"]["different"] == 6


def test_cannot_compare_unrelated_sources():
    a = with_reading()
    a.verification.fingerprint = "a" * 64
    with pytest.raises(ValidationError):
        Review.model_validate(a.model_dump())
    with pytest.raises(InputError):
        read_document((SAMPLES / "quote.csv").read_bytes(), "quote.csv", cross_check=True)


def test_safe_normalizations():
    assert not differs("qty", "12.00", "12", "dot")
    assert not differs("item", "USB hubs", "USBhubs", "dot")
    assert differs("sku", "001", "1", "dot")
    assert differs("qty", "1,000", "1", "dot")
    assert differs("unit", "mL", "ML", "dot")


@pytest.mark.ocr
@pytest.mark.skipif(not ocr_available(), reason="Install the OCR extra")
def test_ocr_catches_an_arithmetically_consistent_text_layer():
    doc, _ = read_document((SAMPLES / "layers.pdf").read_bytes(), "layers.pdf", cross_check=True)
    result = evaluate(doc)
    assert result["summary"]["mismatches"] == 0
    issue = result["evidence"]["rows"][1]
    assert issue["status"] == "different"
    assert "amount" in issue["changed"] and "qty" in issue["changed"]
    assert issue["values"]["qty"] == "2" and issue["values"]["amount"] == "250.00"
