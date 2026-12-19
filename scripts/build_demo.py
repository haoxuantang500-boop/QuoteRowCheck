"""Bundle a read-only offline tour from real reviews of the fictional samples."""

import base64
import json
from pathlib import Path

from quoterowcheck.compare import compare
from quoterowcheck.engine import evaluate
from quoterowcheck.ingest import read_document
from quoterowcheck.reports import export

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "build" / "demo"


def embedded(data):
    return base64.b64encode(data).decode("ascii")


def make(name):
    data = (ROOT / "quoterowcheck" / "samples" / name).read_bytes()
    review, previews = read_document(data, name, previews=True, cross_check=name == "layers.pdf")
    return {
        "review": review.model_dump(mode="json"),
        "report": evaluate(review),
        "previews": previews,
        "fileUrl": "data:application/pdf;base64," + embedded(data),
        "workbook": "data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,"
        + embedded(export(review, "xlsx")),
    }, review


def build():
    js = (DIST / "demo.js").read_text()
    css = (DIST / "demo.css").read_text()
    first, before = make("materials.pdf")
    second, after = make("revision.pdf")
    challenge, _ = make("layers.pdf")
    payload = json.dumps(
        {
            "materials": first,
            "revision": second,
            "layers": challenge,
            "comparison": compare(before, after),
            "logo": "data:image/svg+xml;base64,"
            + embedded((ROOT / "frontend" / "public" / "logo.svg").read_bytes()),
        },
        separators=(",", ":"),
    ).replace("<", r"\u003c")
    licenses = (
        (ROOT / "LICENSE").read_text()
        + "\n"
        + (ROOT / "frontend" / "public" / "THIRD-PARTY.txt").read_text()
    )
    html = (
        """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; font-src data:; style-src 'unsafe-inline'; img-src data:; base-uri 'none'">
<title>QuoteRowCheck · Interactive demo</title>
<meta name="description" content="Explore three fictional quotes with offsetting errors, conflicting OCR text and a changed order unit. Runs entirely offline.">
<style>"""
        + css
        + """</style></head><body>
<div id="root"></div><noscript>Enable JavaScript to explore the sample quotes.</noscript>
<script type="application/json" id="demo-data">"""
        + payload
        + """</script>
<script>"""
        + js.replace("</script>", r"<\/script>")
        + """</script>
</body></html>"""
    )
    html = html.replace(
        "</body>",
        '<script type="text/plain" id="licenses">'
        + licenses.replace("<", r"\u003c")
        + "</script></body>",
    )
    path = ROOT / "index.html"
    path.write_text(html)
    print(f"Built {path.name} ({len(html.encode()):,} bytes)")


if __name__ == "__main__":
    build()
