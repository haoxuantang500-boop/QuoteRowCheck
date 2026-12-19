# Extraction benchmark

A quote can pass a subtotal check while individual rows are wrong. This benchmark measures how much of the table survives extraction, then scores the arithmetic check against known line errors.

## Measured results

The fixture generator makes 14 fictional English quotes with 104 lines. Eleven documents contain offsetting errors. Three have clean arithmetic. Each affected page adds 425 minor units to one line and subtracts 425 from another. This plants 24 errors and leaves the document subtotal unchanged.

| Reader | Located rows | Exact numeric inputs and currency | Exact item descriptions | Errors detected | False arithmetic flags | Other review flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Native PDF | 104/104 | 104/104 | 104/104 | 24/24 | 0 | 0 |
| OCR before layout fixes | 104/104 | 72/104 | 80/104 | 22/24 | 0 | 22 |
| OCR after layout fixes | 104/104 | 104/104 | 80/104 | 24/24 | 0 | 2 |

[Baseline measurements](baseline.json) · [Current results by case](results.json) · [Generator](cases.py) · [Scoring code](run.py)

Run on Apple silicon with Python 3.12. The JSON records package versions. Both OCR runs use RapidOCR 1.4.4 and the same model weights. The changes were in layout handling and currency detection. The fixtures helped diagnose those changes, so treat these numbers as regression results on known synthetic layouts. They do not estimate accuracy on incoming supplier documents.

### Where the 32 rows came from

| Failure | Affected rows | What changed |
| --- | ---: | --- |
| Currency joined to a label in two files | 12 | Read compact currency labels and examine the currency printed alongside the subtotal. |
| A two-line unit price header | 6 | Join vertically adjacent header words only when aligned and when more required fields become recognizable. |
| A compact unit rate header | 14 | Resolve recognized multiword labels when OCR removes a space. |

In the stacked header case, two real arithmetic errors went undetected because the unit price column was missing. The application withheld totals on that input. The dense grid was a clean control. A false review is inconvenient even when it does not produce a false arithmetic error.

### A remaining weakness

The OCR reader sometimes removes word boundaries. Exact description matching counts “Floor panel” and “Floorpanel” as different. That matters when a purchasing system uses descriptions as identifiers. Review the source and prefer stable item codes for revisions. The page cross-check tolerates spaces in item descriptions to reduce noise. It preserves both readings for inspection.

## Separate image check

Three additional fictional, one-page quotes contain 20 lines and six errors. The image runner renders the same pages at two resolutions and sends PNG files through the image import path. The targets are repeated across resolutions.

| Input | Exact numeric inputs and currency | Exact descriptions | Detected | False arithmetic flags | Other review flags |
| --- | ---: | ---: | ---: | ---: | ---: |
| 72 dpi | 20/20 | 20/20 | 6/6 | 0 | 1 |
| 144 dpi | 20/20 | 11/20 | 6/6 | 0 | 2 |

[Image results](scans.json) · [Image runner](scans.py)

The lower-resolution run happened to preserve more spaces on these three layouts. This small result cannot establish a better scan resolution. The fixtures are clean digital renders and do not represent glare, severe skew, camera shadows, handwriting or damaged paper.

## How the scoring works

1. The generator fixes document layout, item descriptions, numbers and injected differences **before** drawing any pages. Integer cents and integer tenths of a unit provide the reference calculation independently of the application’s Decimal arithmetic.
2. The native pass reads the text. The OCR pass renders the same PDF pages first. Both use the public document reader.
3. The scorer pairs outputs by page and center position within 43% of the known row pitch. Each reference row needs exactly one output. A dropped line cannot shift all subsequent scores.
4. A numeric success requires exact quantity, unit price, quoted amount and currency. Exact descriptions include whitespace and capitalization. Discount interpretation is also exercised through the final arithmetic comparison.
5. A true positive requires a planted error and a `mismatch` state on its paired row. A missed row counts against recall. Unexpected mismatches count against precision. The scorer also counts any detected errors whose signed difference is wrong. The current run has zero wrong signed differences.
6. The final column counts lines marked `review`. It excludes file-level reminders to check OCR coverage. Every OCR document carries such a reminder.

## Reproduce locally

From the project root, install the locked dependencies and run the measurements.

```sh
uv sync --frozen --extra test --extra ocr
uv run --no-sync python -m benchmarks.run --ocr --output build-results.json
uv run --no-sync python -m benchmarks.scans
```

Without OCR, run `python -m benchmarks.run` in the project environment. Pass `--write` to either full runner only when intentionally updating the tracked snapshot. The live results can vary with hardware or OCR library versions. The native fixtures are also covered by the Python tests.

## Next evaluation

The most valuable addition is a frozen test set of independently authored, redacted supply quotes with permission to redistribute. Separate it by supplier before tuning. Record missing rows, extra rows, wrong units, number and currency errors, false alarms and reviewer time. Never place a real quote in a public issue.
