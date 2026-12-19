"""Local-only extraction. Image previews never need to leave the client after import."""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import io
import threading
from functools import lru_cache
from pathlib import Path

from .fields import map_columns
from .layout import Word, attach_loose_rows, attach_ruled, lines
from .models import MAX_BYTES, MAX_PAGES, InputError, OCRMode, Review, Settings
from .tabular import Table, tabular

EXTENSIONS = {".csv", ".tsv", ".xlsx", ".pdf", ".jpg", ".jpeg", ".png"}
# PDFium is not thread-safe. Serializing document work also bounds OCR memory.
render_lock = threading.Lock()


def ocr_available():
    return importlib.util.find_spec("rapidocr_onnxruntime") is not None


@lru_cache(maxsize=1)
def _reader():
    try:
        from rapidocr_onnxruntime import RapidOCR

        return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1, det_limit_side_len=1600)
    except (ImportError, OSError) as exc:
        raise InputError(
            "This installation needs the optional OCR package to read images. See the local setup guide."
        ) from exc


def recognize(image):
    if not ocr_available():
        raise InputError(
            "This installation needs the optional OCR package for scans. Use a text PDF or CSV instead."
        )
    import numpy as np

    result, _ = _reader()(np.asarray(image)[:, :, ::-1].copy(), use_cls=False)
    words = []
    for box, word, confidence in result or ():
        xx, yy = zip(*box, strict=False)
        words.append(
            Word(min(xx), min(yy), max(xx), max(yy), word.strip(), round(float(confidence), 4))
        )
    return words


def preview(image):
    reduced = image.copy()
    reduced.thumbnail((1260, 1630))
    data = io.BytesIO()
    reduced.save(data, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(data.getvalue()).decode("ascii")


def render(pdfpage):
    width, height = pdfpage.get_size()
    if min(width, height) < 2 or max(width, height) > 20000:
        raise InputError("Unsupported page dimensions. Use a standard page size.")
    scale = min(3.0, 2100 / max(width, height))
    bitmap = pdfpage.render(scale=scale)
    try:
        return bitmap.to_pil().convert("RGB")
    finally:
        bitmap.close()


def parse_pdf(data, filename, ocr, show):
    import pdfplumber
    import pypdfium2 as pdfium

    table = Table(filename, "pdf", "PDF text")
    images = []
    methods = set()
    with pdfium.PdfDocument(data) as rendered, pdfplumber.open(io.BytesIO(data)) as doc:
        if not (1 <= len(rendered) <= MAX_PAGES):
            raise InputError(f"Select a PDF with 1 to {MAX_PAGES} pages.")
        if len(doc.pages) != len(rendered):
            raise InputError("Page count differs between PDF readers. Please re-export the document.")
        table.pages = len(doc.pages)
        for i, page in enumerate(doc.pages, 1):
            if len(page.chars) > 150000 or len(page.edges) > 22000:
                raise InputError("This page is too complex to read. Export the table to CSV.")
            matched = False
            words = []
            if ocr != "always":
                words = [
                    Word(w["x0"], w["top"], w["x1"], w["bottom"], w["text"])
                    for w in page.extract_words()
                ]
                groups = lines(words)
                matched = attach_ruled(table, page, groups, i)
                if matched:
                    methods.add("PDF grid")
                else:
                    matched = attach_loose_rows(table, groups, i, page.width, page.height)
                    if matched:
                        methods.add("PDF text")
            use_ocr = ocr == "always" or (
                ocr == "auto" and not matched and (len(words) < 5 or bool(page.images))
            )
            if matched and any(
                float(img.get("width", 0)) * float(img.get("height", 0))
                > 0.65 * page.width * page.height
                for img in page.images
            ):
                table.warn(
                    f"Page {i} combines searchable text with a large image. Cross-check the visible page against the text."
                )
            if show or use_ocr:
                p = rendered[i - 1]
                try:
                    image = render(p)
                finally:
                    p.close()
                if show:
                    images.append(preview(image))
                if use_ocr:
                    if not ocr_available() and table.rows and ocr == "auto":
                        table.warn(f"Page {i} needs OCR and was not read.")
                    else:
                        matched = attach_loose_rows(
                            table, lines(recognize(image)), i, *image.size, ocr=True
                        )
                        if matched:
                            methods.add("Local OCR")
            if not matched:
                table.warn(f"No quote rows detected on page {i}. Check for missed items.")
            page.close()
    if not table.rows:
        raise InputError(
            "No usable quote table found. Look for Item, Qty, Unit price and Amount headers, or try a CSV export."
        )
    table.method = " + ".join(sorted(methods))
    return table.build(), images


def parse_image(data, filename, ocr, show):
    from PIL import Image, ImageOps

    if ocr == "never":
        raise InputError("Image files need OCR. Choose Automatic or Always.")
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as original:
        if original.width * original.height > 22_000_000:
            raise InputError("Reduce the image to 22 megapixels or fewer.")
        img = ImageOps.exif_transpose(original)
        if img.mode in ("RGBA", "LA", "P"):
            rgba = img.convert("RGBA")
            img = Image.new("RGB", rgba.size, "white")
            img.paste(rgba, mask=rgba.getchannel("A"))
        else:
            img = img.convert("RGB")
    img.thumbnail((2200, 2200))
    table = Table(filename, "image", "Local OCR")
    if not attach_loose_rows(table, lines(recognize(img)), 1, *img.size, ocr=True):
        raise InputError(
            "Could not locate quote rows. Use a clear, upright image with visible column headings."
        )
    return table.build(), [preview(img)] if show else []


def read_document(
    data: bytes,
    filename: str,
    *,
    settings: Settings | None = None,
    ocr: OCRMode = "auto",
    previews=False,
    sheet="",
    header_row=0,
    cross_check=False,
):
    filename = Path(filename.replace("\\", "/")).name
    suffix = Path(filename).suffix.lower()
    if not filename or len(filename) > 256 or suffix not in EXTENSIONS:
        raise InputError("Select a PDF, CSV, TSV, XLSX, JPG or PNG file.")
    if not data or len(data) > MAX_BYTES:
        raise InputError("Select a nonempty file up to 12 MiB.")
    try:
        if suffix in (".csv", ".tsv", ".xlsx"):
            source = tabular(data, filename, sheet, header_row)
            images = []
        else:
            with render_lock:
                if suffix == ".pdf":
                    source, images = parse_pdf(data, filename, ocr, previews)
                else:
                    source, images = parse_image(data, filename, ocr, previews)
    except InputError:
        raise
    except Exception as exc:
        raise InputError(
            "Could not read this file. Try an unlocked PDF, a clean image or a UTF-8 CSV."
        ) from exc
    source.fingerprint = hashlib.sha256(data).hexdigest()
    secondary = None
    if cross_check:
        if suffix != ".pdf" or "OCR" in source.method:
            raise InputError(
                "Cross-check a text PDF. An OCR-only scan has no separate text layer to compare."
            )
        secondary = read_document(data, filename, ocr="always")[0].source
    return Review(
        source=source,
        mapping=map_columns(source.headers),
        settings=settings or Settings(),
        verification=secondary,
    ), images
