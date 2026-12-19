# How QuoteRowCheck works

The unit of review is an extracted row tied to an original location. A row can pass arithmetic while a separate check questions its transcription. Keeping those findings separate lets a reviewer explain why a value changed.

```mermaid
flowchart LR
    PDF[PDF or image] --> Layout[Text grid or OCR layout]
    Tables[CSV or XLSX] --> Cells[Cells and data types]
    Layout --> Source[Source rows with locations]
    Cells --> Source
    Source --> Review[Review]
    Decisions[Mapping, settings and edits] --> Review
    OCR[Second PDF reading] --> Review
    Review --> Engine[Decimal checks and evidence]
    Engine --> Results[Line results and totals]
    Results --> UI[Browser and CLI]
    Results --> Export[Excel, CSV and JSON]
    Results --> Versions[Compare revisions]
```

## Read a document

[ingest.py](../quoterowcheck/ingest.py) accepts file bytes and returns a validated review plus optional preview images. Source files are never modified.

| Reader | Row reconstruction | Evidence |
| --- | --- | --- |
| Searchable PDF | pdfplumber tries a ruled grid, then groups words under inferred headers. | One-based page and line, normalized rectangle. |
| Scan or image | PDFium renders PDF pages. RapidOCR returns words, positions and scores. The layout code groups words into rows. | Rectangle, page and recognition score. |
| CSV or TSV | Decode text, compare delimiter candidates and locate a header. | Original record location and cells. |
| Excel | Inspect the selected visible sheet in read-only mode. Preserve which cells were actual numbers, including a numeric subtotal. | Sheet name, row and extracted cells. Formulas become explicit placeholders. |

[layout.py](../quoterowcheck/layout.py) handles repeated headers, stacked labels, aligned words and footers. A missing table on a PDF page generates a warning. A document with no usable rows fails import. Automatic OCR is attempted when a page has no match and contains an image or very little text. Users can explicitly force OCR.

[tabular.py](../quoterowcheck/tabular.py) separates row amounts from subtotals, carry lines, taxes and other adjustments. A single recognized subtotal takes precedence over a final total. Multiple candidate subtotals produce a warning. Format cues and common label aliases are heuristics. Confirm the mapping before interpreting totals.

## Preserve the original and recompute

[models.py](../quoterowcheck/models.py) defines the review shared by the CLI, browser and JSON format.

- `source` contains extracted headers, rows and locations. The original bytes stay separate.
- `mapping` maps field names to zero-based column positions. The required names are `item`, `qty`, `price` and `amount`.
- `settings` stores the currency and number style. `edits` stores per-row overrides, a note, verification and exclusion. Exclusions require a reason.
- `verification` optionally contains another reading of the same PDF. It must agree on page count and file fingerprint.

The browser changes decisions and submits the review again. [engine.py](../quoterowcheck/engine.py) overlays the edits, normalizes numbers and returns a new report. Verification can acknowledge a low OCR score. A nonzero arithmetic gap remains a mismatch. The report includes both the original and the current values.

For each included row, the engine computes

```text
gross      = quantity × unit price
discount   = fixed amount or gross × rate / 100
calculated = round_half_up(gross − discount, currency precision)
difference = quoted − calculated
```

[numbers.py](../quoterowcheck/numbers.py) parses decimal strings. A native Excel number bypasses text separator inference. A corrected text value uses the selected separators. JSON transmits decimal quantities and money as strings so the UI can format them without losing precision.

Separate positive and negative sums expose offsetting errors. Missing required columns, conflicting currency markers or an unusable included amount can withhold totals. Comparing the included quoted sum to a printed subtotal is a separate check. A document-level warning can remain even if every row adds up.

## Two different matching problems

**One PDF, two readings.** [evidence.py](../quoterowcheck/evidence.py) compares the original searchable text against OCR of the page. It considers only rows on the same page. Both horizontal and vertical overlap must reach 45% of the smaller span on that axis. A pair is accepted only when each row has exactly one candidate in the other reading. Unpaired rows remain visible. The comparison uses original values before corrections. An OCR score is a signal to inspect a line, never a calibrated probability of correctness.

**Two revisions.** [compare.py](../quoterowcheck/compare.py) groups included lines by normalized item code when both quotes have that field, otherwise by normalized name. It gives explicit SKU labels priority and leaves line numbers out of automatic matching. It folds case and repeated whitespace. A missing or repeated key yields an ambiguous group. Numbers are compared as decimals. A fixed discount and a percentage remain distinct even when they happen to give the same amount. The total change is the revised quoted sum minus the original quoted sum when both totals are available in the same currency.

## Local interface

[api.py](../quoterowcheck/api.py) serves the compiled web interface and a stateless API. Start the app with `quoterowcheck serve`. For a first request, try the following command on the same computer.

```sh
curl -sS -F "file=@quoterowcheck/samples/materials.pdf" http://127.0.0.1:8765/api/import
```

| Method and path | Input and output |
| --- | --- |
| `GET /api/health` and `GET /api/config` | Version, supported settings and installed OCR capability. |
| `GET /api/sample/{name}` | A sample bundle with `review`, `report` and `previews`. Use `/api/samples/{name}` to download the document. |
| `POST /api/import` | Multipart `file` plus optional `ocr`, `currency`, `number_style`, `sheet` and `header_row`. Returns a bundle. |
| `POST /api/check` | The `review` object alone. Returns the computed report. |
| `POST /api/compare` | Two reviews named `before` and `after` plus `by` set to `auto`, `sku` or `item`. Returns groups and counts. |
| `POST /api/export/{kind}` | A review. Returns an XLSX, CSV or JSON download. Use lowercase file extensions. |
| `POST /api/comparison.csv` | The comparison input. Returns the complete comparison, including unchanged keys. |

Use JSON for POST requests other than import. The server expects a fixed content length. The CLI uses the same Python functions without starting an HTTP server.

## Storage and limits

[reports.py](../quoterowcheck/reports.py) builds a workbook containing **Review**, **Checks**, **Source**, **Decisions** and, when available, **Cross-check**. Workbooks are snapshots. They contain no live calculation formulas. CSV output prefixes formula-like untrusted text. Saved JSON uses the `quoterowcheck/v1` schema. On import, the app validates the review inputs and ignores stored results. It recomputes the report and omits preview images until the original is attached.

The server binds to loopback, checks host and browser origin, and keeps no document database. Uploaded files may use temporary disk storage. There is no login, authorization layer, signed audit log or isolated document-processing sandbox. A matching fingerprint helps reattach the same bytes. Anyone who edits a JSON file can alter its inputs. Keep the original and review sensitive data on a trusted machine. Do not expose the local server to a shared network.

Page rendering and OCR share a lock. This constrains memory use and protects the PDF renderer from concurrent access. It also means one long OCR job can delay another. This design suits a local reviewer working with small documents.

[Run the examples](walkthrough.md) · [Measurement details](../benchmarks/README.md) · [Development](../CONTRIBUTING.md)
