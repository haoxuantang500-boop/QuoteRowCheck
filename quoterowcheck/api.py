"""Loopback API. All state travels with the request and the response."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .compare import compare
from .engine import evaluate
from .ingest import ocr_available, read_document
from .models import (
    CURRENCIES,
    MAX_BYTES,
    MAX_PAGES,
    MAX_ROWS,
    InputError,
    Model,
    NumberStyle,
    OCRMode,
    Review,
    Settings,
)
from .reports import MIME, comparison_csv, export, restore

BASE = Path(__file__).parent
SAMPLES = {
    "materials.pdf": "Offsetting errors",
    "revision.pdf": "Revised materials",
    "layers.pdf": "Text vs image",
    "quote.pdf": "Office supplies",
    "euro.csv": "Discounts in euros",
    "borderless.pdf": "Borderless table",
    "scan.png": "Scanned quote",
    "quote.csv": "Office supplies CSV",
    "revision.csv": "Revised office supplies",
}
SNAPSHOT_LIMIT = 48 * 1024 * 1024
app = FastAPI(
    title="QuoteRowCheck", version=__version__, openapi_url=None, docs_url=None, redoc_url=None
)


class Comparison(Model):
    before: Review
    after: Review
    by: Literal["auto", "sku", "item"] = "auto"


def problem(detail, status=422):
    return JSONResponse({"detail": detail}, status_code=status)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    origin = request.headers.get("origin", "")
    if origin and origin != f"{request.url.scheme}://{request.headers.get('host', '')}":
        return problem("Open this application directly on this computer.", 403)
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or len(size) > 10 or "transfer-encoding" in request.headers:
            return problem("A fixed request size is required.", 411)
        if int(size) > SNAPSHOT_LIMIT + 65536:
            return problem("This request is too large. Split the table and try again.", 413)
        if (
            request.url.path != "/api/import"
            and request.headers.get("content-type", "").split(";")[0].lower() != "application/json"
        ):
            return problem("Send a JSON review.", 415)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.exception_handler(InputError)
async def invalid_input(request, exc):
    return problem(str(exc))


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid_request(request, exc):
    for error in exc.errors():
        if error["type"] == "value_error" and error["msg"].startswith("Value error, "):
            return problem(error["msg"][13:])
    return problem("This request is invalid. Check the selected file, fields and options.")


@app.get("/api/health")
def health():
    return {"app": "QuoteRowCheck", "version": __version__, "ok": True}


@app.get("/api/config")
def config():
    return dict(
        version=__version__,
        currencies=CURRENCIES,
        ocr=ocr_available(),
        samples=SAMPLES,
        max_pages=MAX_PAGES,
        max_rows=MAX_ROWS,
        max_bytes=MAX_BYTES,
    )


def sample_path(name: str):
    if name not in SAMPLES:
        raise InputError("Select a bundled sample from the list.")
    return BASE / "samples" / name


@app.get("/api/samples/{name}")
def download_sample(name: str):
    return FileResponse(sample_path(name), filename=name)


def bundle(review, previews):
    return {"review": review, "previews": previews, "report": evaluate(review)}


@app.get("/api/sample/{name}")
def open_sample(name: str, ocr: OCRMode = "auto"):
    path = sample_path(name)
    return bundle(*read_document(path.read_bytes(), name, ocr=ocr, previews=True))


@app.post("/api/import")
def import_document(
    file: UploadFile = File(...),
    currency: str = Form("AUTO", max_length=8),
    number_style: NumberStyle = Form("auto"),
    ocr: OCRMode = Form("auto"),
    sheet: str = Form("", max_length=128),
    header_row: int = Form(0, ge=0, le=200000),
):
    name = file.filename or ""
    if name.lower().endswith(".json"):
        data = file.file.read(SNAPSHOT_LIMIT + 1)
        if len(data) > SNAPSHOT_LIMIT:
            raise InputError("Use a saved report under 48 MiB.")
        return bundle(restore(data), [])
    return bundle(
        *read_document(
            file.file.read(MAX_BYTES + 1),
            name,
            previews=True,
            settings=Settings(currency=currency, number_style=number_style),
            ocr=ocr,
            sheet=sheet,
            header_row=header_row,
        )
    )


@app.post("/api/check")
def check(review: Review):
    return evaluate(review)


@app.post("/api/compare")
def compare_reviews(request: Comparison):
    return compare(request.before, request.after, request.by)


def download(data, kind, name):
    return Response(
        data,
        media_type=MIME[kind],
        headers={"Content-Disposition": f'attachment; filename="{name}.{kind}"'},
    )


@app.post("/api/export/{kind}")
def export_review(kind: Literal["xlsx", "json", "csv"], review: Review):
    return download(export(review, kind), kind, "quote-review")


@app.post("/api/comparison.csv")
def export_comparison(request: Comparison):
    return download(comparison_csv(request.before, request.after, request.by), "csv", "quote-changes")


if (BASE / "static").is_dir():
    app.mount("/", StaticFiles(directory=BASE / "static", html=True), name="web")
else:

    @app.get("/")
    def needs_build():
        return problem("Run pnpm build from the frontend directory first.", 503)
