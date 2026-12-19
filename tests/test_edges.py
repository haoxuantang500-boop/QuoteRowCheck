"""Boundaries where a plausible looking amount should stay unconfirmed."""

import io
import json
import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from quoterowcheck.cli import main
from quoterowcheck.compare import compare
from quoterowcheck.engine import evaluate
from quoterowcheck.ingest import read_document
from quoterowcheck.models import Edit, InputError, Review, Settings
from quoterowcheck.reports import export, restore

SAMPLES = Path(__file__).parents[1] / "quoterowcheck" / "samples"


def doc(text, **kwargs):
    return read_document(text.encode(), "quote.csv", settings=Settings(currency="USD"), **kwargs)[0]


HEADER = "Item,Qty,Unit price,Amount\n"


@pytest.mark.parametrize(
    "body",
    [
        "Part,0,3,0",
        ",3,2,6",
        "Tape,2,3",
        "Tape,2,3,6,extra",
        "Tape,2,3.10,6.200",
        "Tape,1,USD5 EUR,5",
        "Tape,3,1.111,3.333",
    ],
)
def test_never_clear_a_malformed_line(body):
    assert evaluate(doc(HEADER + body))["needs_review"]


@pytest.mark.parametrize("rebate", ["101%", "-10%", "10%%", "25", "??"])
def test_discount_must_not_exceed_gross_or_fail_silently(rebate):
    r = evaluate(doc("Item,Qty,Price,Discount,Amount\nPanel,2,10," + rebate + ",0"))
    assert r["summary"]["quoted"] is None
    assert r["rows"][0]["status"] == "review"


def test_no_aggregation_of_mixed_styles():
    q = doc("Item;Qty;Price;Amount\nA;1;1.50;1.50\nB;1;1,50;1,50")
    out = evaluate(q)
    assert out["style"] == "mixed" and out["summary"]["quoted"] is None


def test_line_taxes_do_not_become_a_discount():
    q = doc("Item,Qty,Unit price,VAT,Amount\nA,2,5,1,10\nVAT,,,,1\nTotal,,,,11")
    r = evaluate(q)
    assert r["summary"]["subtotal"] is None
    assert r["summary"]["calculated"] == "10.00"
    assert any("Tax columns" in warning for warning in r["warnings"])


def test_running_subtotals_do_not_double_count():
    q = doc(HEADER + "A,1,2,2\nPage total,,,2\nSubtotal,,,2\nB,1,4,4\nSubtotal,,,4")
    result = evaluate(q)
    assert result["summary"]["quoted"] == "6.00"
    assert result["summary"]["subtotal"] is None
    assert result["warnings"]


def test_repeated_column_order_change_requires_separate_review():
    with pytest.raises(InputError, match="column order"):
        doc(HEADER + "Pen,2,5,10\nItem,Unit price,Qty,Amount\nTape,1,6,6")
    same = doc(HEADER + "Pen,2,5,10\n" + HEADER + "Tape,1,6,6")
    assert evaluate(same)["summary"]["matches"] == 2


def test_repeated_identifiers_cannot_be_cleared_as_a_group():
    q = doc("SKU,Item,Qty,Price,Amount\nA,Desk,2,1,2\nA,Desk,1,2,2")
    assert evaluate(q)["summary"]["review"] == 2
    q.edits[0] = Edit(verified=True)
    assert evaluate(q)["summary"]["review"] == 1
    q.edits[1] = Edit(excluded=True, note="Duplicate")
    assert compare(q, q)["counts"]["unchanged"] == 1
    with pytest.raises(InputError):
        compare(q, q, "description")


def test_compare_requires_mapped_identity():
    a = doc(HEADER + "Tube,4,1,4")
    with pytest.raises(InputError):
        compare(a, a, "sku")
    a.mapping.pop("qty")
    with pytest.raises(InputError):
        compare(a, a)


def test_tsv_utf16_header_row_and_source_position():
    text = "Reference 14\n\nItem\tQty\tUnit price\tAmount\nPipe\t2\t5.50\t11.00\n"
    r = read_document(text.encode("utf-16"), "quote.tsv", header_row=3)[0]
    assert r.source.rows[0].line == 4
    assert evaluate(r)["summary"]["matches"] == 1
    with pytest.raises(InputError):
        doc(text, header_row=2)


def test_resource_limits():
    invalid = [
        (b"\xff\xaa", "x.csv"),
        (b"\x00\x00\x00", "x.tsv"),
        (b"X" * 1501 + b",1\nA,1", "x.csv"),
        ((HEADER + "Part,1,1,1\n" * 2001).encode(), "x.csv"),
        ((",".join(["c"] * 61) + "\nY,1\n").encode(), "x.csv"),
    ]
    for data, name in invalid:
        with pytest.raises(InputError):
            read_document(data, name)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/vbaProject.bin", b"")
    with pytest.raises(InputError, match="Macro"):
        read_document(buf.getvalue(), "x.xlsx")


def test_export_caps_excel_numeric_precision():
    q = doc(HEADER + "Panel,1,99999999999999.55,99999999999999.55")
    book = load_workbook(io.BytesIO(export(q, "xlsx")))
    assert book["Review"]["F9"].value == "99999999999999.55"
    assert book["Review"]["F9"].data_type == "s"


def test_invalid_source_coordinates_and_edits():
    q = doc(HEADER + "Panel,1,2,2")
    with pytest.raises(ValidationError):
        Review(source=q.source, mapping=q.mapping, edits={3: Edit()})
    for field, value in [
        ("page", 2),
        ("bbox", [1, 0, 0, 1]),
        ("cells", ["X"] * 6),
        ("numeric_columns", [41]),
    ]:
        blob = json.loads(export(q, "json"))
        blob["review"]["source"]["rows"][0][field] = value
        with pytest.raises(InputError):
            restore(json.dumps(blob).encode())


def test_cli_options_and_report_types(tmp_path, capsys):
    file = str(SAMPLES / "materials.pdf")
    revision = str(SAMPLES / "revision.pdf")
    assert main(["serve", "--port", "99999"]) == 2
    assert main(["check", file, "--header-row", "-1"]) == 2
    assert main(["compare", file, revision, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["comparison"]["total_change"] == "-5.00"
    assert main(["compare", file, revision, "-o", str(tmp_path / "unsupported.xlsx")]) == 2
    assert main(["check", str(SAMPLES / "scan.png"), "--ocr", "never"]) == 2
