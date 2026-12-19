import csv
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from quoterowcheck.api import app
from quoterowcheck.cli import main
from quoterowcheck.ingest import read_document
from quoterowcheck.models import Edit, InputError
from quoterowcheck.reports import export, restore

SAMPLES = Path(__file__).resolve().parents[1] / "quoterowcheck" / "samples"
LOCAL = "http://127.0.0.1:8765"
client = TestClient(app, base_url=LOCAL)
CSV = b"Item,Quantity,Price (USD),Amount\nWire,2,10,25\n"


def post(file, data=None):
    return client.post("/api/import", files={"file": file}, data=data or {})


def get_review(name="materials.pdf"):
    return client.get("/api/sample/" + name).json()["review"]


def test_api_config_and_samples():
    assert client.get("/api/health").json()["app"] == "QuoteRowCheck"
    config = client.get("/api/config").json()
    assert "GBP" in config["currencies"]
    for filename in config["samples"]:
        assert client.get("/api/samples/" + filename).content == (SAMPLES / filename).read_bytes()
    assert client.get("/api/samples/README.md").status_code == 422
    assert client.get("/api/sample/unknown").status_code == 422


def test_restrict_browser_requests():
    assert client.get("/api/health", headers={"Host": "example.org"}).status_code == 400
    assert client.get("/api/health", headers={"Origin": "https://example.org"}).status_code == 403
    response = client.get("/api/health", headers={"Origin": LOCAL})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert client.post("/api/check", content="{}").status_code == 415
    assert client.post("/api/check", json={}, headers={"Content-Length": "53000000"}).status_code == 413


def test_input_errors_are_readable():
    for file in [("bad.pdf", b"bad"), ("test.json", b"[]"), ("quotes.xls", CSV), ("empty.csv", b"")]:
        result = post(file)
        assert result.status_code == 422 and isinstance(result.json()["detail"], str)
    assert post(("q.csv", CSV), {"currency": "ABC"}).status_code == 422
    result = client.post("/api/check", json={"source": "not a document"})
    assert result.status_code == 422 and "not a document" not in result.text
    doc = get_review()
    doc["edits"] = {"0": {"excluded": True}}
    response = client.post("/api/check", json=doc)
    assert response.status_code == 422 and "reason" in response.json()["detail"]


def test_import_and_check():
    result = post(("x.csv", CSV))
    assert result.status_code == 200
    data = result.json()
    assert not data["previews"]
    assert data["report"]["summary"]["difference"] == "5.00"
    doc = data["review"]
    doc["edits"] = {"0": {"values": {"amount": "20"}}}
    result = client.post("/api/check", json=doc).json()
    assert result["summary"]["edited"] == 1
    assert not result["needs_review"]
    assert result["rows"][0]["original"]["amount"] == "25"


def test_excel_values_and_formulas(tmp_path):
    xlsx = Workbook()
    xlsx.active.title = "Notes"
    xlsx.active.append(["Read this first"])
    sheet = xlsx.create_sheet("Quote")
    sheet.append(["Item", "Qty", "Unit price", "Discount", "Amount (EUR)"])
    sheet.append(["Door", 2, 75, 0.05, 142.5])
    sheet["D2"].number_format = "0.00%"
    sheet.append(["Hinge", 200, 1, 0, "=B3*C3"])
    path = tmp_path / "quote.xlsx"
    xlsx.save(path)
    file = (path.name, path.read_bytes())
    data = post(file, {"sheet": "Quote"}).json()
    assert data["review"]["source"]["sheets"] == ["Notes", "Quote"]
    assert data["report"]["rows"][0]["expected"] == "142.50"
    assert data["report"]["rows"][1]["values"]["amount"] == "[formula]"
    assert data["report"]["summary"]["quoted"] is None
    assert post(file, {"sheet": "missing"}).status_code == 422


def test_api_compare_and_export():
    doc = get_review()
    second = get_review("revision.pdf")
    payload = {"before": doc, "after": second}
    response = client.post("/api/compare", json=payload)
    assert response.json()["total_change"] == "-5.00"
    changes = client.post("/api/comparison.csv", json=payload)
    records = list(csv.DictReader(io.StringIO(changes.content.decode("utf-8-sig"))))
    assert len(records) == 13
    assert any(x["Changed fields"] == "unit" for x in records)
    assert all(None not in x for x in records)
    for kind in ["xlsx", "csv", "json"]:
        out = client.post("/api/export/" + kind, json=doc)
        assert out.status_code == 200 and len(out.content) > 100
        assert kind in out.headers["content-disposition"]


def test_excel_report_references_and_decisions():
    doc = get_review()
    doc["edits"] = {"1": {"values": {"amount": "250.00"}, "note": "Confirmed by supplier."}}
    out = client.post("/api/export/xlsx", json=doc)
    book = load_workbook(io.BytesIO(out.content))
    assert book.sheetnames == ["Review", "Checks", "Source", "Decisions"]
    main = book["Review"]
    assert main["A10"].value == "P1 L2"
    assert main["G10"].value == 250 and main["H10"].value == 0
    assert main["H16"].value == -25 and main["H5"].value == -25
    assert book["Source"]["I6"].value == "275.00"
    assert book["Decisions"]["E5"].value == "250.00"
    assert main.freeze_panes == "C9"
    assert main.auto_filter.ref == "A8:N20"


def test_formula_like_inputs_remain_inert():
    doc, _ = read_document(b"Item,Qty,Price,Amount\n=2+5,1,2,3\n", "test.csv")
    doc.edits[0] = Edit(note="  +1+3")
    book = load_workbook(io.BytesIO(export(doc, "xlsx")))
    assert book["Review"]["C9"].value == "=2+5"
    assert not any(c.data_type == "f" for sheet in book for row in sheet for c in row)
    row = next(csv.DictReader(io.StringIO(export(doc, "csv").decode("utf-8-sig"))))
    assert row["Item"] == "'=2+5"
    assert row["Note"].startswith("'")
    assert row["Difference"] == "1.00"


def test_snapshot_restores_and_recomputes():
    q = get_review("quote.pdf")
    q["edits"] = {"2": {"note": "Asked for details.", "verified": True}}
    out = client.post("/api/export/json", json=q).json()
    out["report"]["summary"]["quoted"] = "1000000.00"
    restored = post(("saved.json", json.dumps(out).encode())).json()
    assert restored["report"]["summary"]["quoted"] == "270.00"
    assert restored["review"]["edits"]["2"]["verified"]
    assert not restored["previews"]
    with pytest.raises(InputError):
        restore(b"{}")


def test_cli_paths_and_exit_codes(tmp_path, capsys):
    file = tmp_path / "x.csv"
    file.write_bytes(CSV)
    dest = tmp_path / "report.json"
    assert main(["check", str(file), "-o", str(dest), "--fail-on-review"]) == 1
    assert "mismatch" in capsys.readouterr().out
    assert main(["check", str(dest), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["report"]["summary"]["difference"] == "5.00"
    assert main(["check", str(file), "-o", str(file)]) == 2
    assert file.read_bytes() == CSV
    assert main(["check", str(file), "--currency", "ABC"]) == 2
    assert main(["check", str(file), "-o", str(tmp_path / "bad.zip")]) == 2
    assert main(["check", str(file) + "x"]) == 2


def test_cli_compare(tmp_path, capsys):
    out = tmp_path / "revisions.csv"
    assert (
        main(["compare", str(SAMPLES / "materials.pdf"), str(SAMPLES / "revision.pdf"), "-o", str(out)])
        == 0
    )
    assert "3 changed" in capsys.readouterr().out
    assert "pw-109" in out.read_text()
