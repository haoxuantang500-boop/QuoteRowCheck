# QuoteRowCheck

**Catch line errors that a correct subtotal hides.** Open a supplier quote, recalculate the amounts and jump to the original page. Compare revisions and check whether a PDF’s searchable text agrees with the page you see.

**[Try the interactive demo](https://haoxuantang500-boop.github.io/QuoteRowCheck/demo/)** · [45-second tour](https://haoxuantang500-boop.github.io/QuoteRowCheck/assets/QuoteRowCheck-demo.mp4) · [Download v0.1.0](https://github.com/haoxuantang500-boop/QuoteRowCheck/releases/tag/v0.1.0) · [Quick start](START_HERE.md) · [Benchmark](benchmarks/README.md)

[![QuoteRowCheck highlights a £25 discrepancy in a supplier PDF alongside the extracted line and calculation.](docs/images/review.png)](https://haoxuantang500-boop.github.io/QuoteRowCheck/demo/)

## Try it in a minute

Choose one of three fictional cases in the [browser demo](https://haoxuantang500-boop.github.io/QuoteRowCheck/demo/). No installation or account is required.

- [Line arithmetic](https://haoxuantang500-boop.github.io/QuoteRowCheck/demo/#arithmetic) shows how two £25 errors cancel out.
- [PDF text vs OCR](https://haoxuantang500-boop.github.io/QuoteRowCheck/demo/#ocr) highlights a stale searchable layer.
- [Revision comparison](https://haoxuantang500-boop.github.io/QuoteRowCheck/demo/#revision) reveals a change in unit with no change in price.

The demo includes sample documents and downloadable Excel reports. For offline use, download the project and open [index.html](index.html) in a browser. Run the full app on your own computer to review real documents.

[Tell us what you would change](https://github.com/haoxuantang500-boop/QuoteRowCheck/issues/new?template=demo-feedback.yml) after trying a case. GitHub issues are public, so please use fictional examples and keep real quotes private.

### Run the full app

Open **Start.command** on macOS or **Start.cmd** on Windows with Python 3.12 or uv installed. The first run installs dependencies into a project-local environment. The browser interface is already built.

From a source checkout with uv on macOS, Linux or Windows, run

```sh
uv run --frozen --python 3.12 --extra ocr quoterowcheck serve --open
```

The app listens on [127.0.0.1:8765](http://127.0.0.1:8765/). Omit `--extra ocr` for a lighter install with text PDFs, CSV, TSV and XLSX. The OCR extra adds scan, JPG and PNG support. See the [installation guide](START_HERE.md) for pip and troubleshooting.

### Why a correct total can be misleading

In this [two-page quote](quoterowcheck/samples/materials.pdf), the supplier and the calculation both reach **£1,486.10**. Two line errors cancel each other out.

| Item | Quantity × unit price | Quoted | Calculated | Difference |
| --- | ---: | ---: | ---: | ---: |
| Oak worktop | 2 × £125.00 | £275.00 | £250.00 | +£25.00 |
| Birch shelving | 4 × £72.00 | £263.00 | £288.00 | −£25.00 |

Choose **Next flag** to jump between the pages. If the supplier printed a disputed amount, keep the original number and add a question. If extraction misread the document, record a correction. The source values stay available.

### When both versions of a PDF add up

A scanned PDF can contain an outdated text layer. In [this fictional scan](quoterowcheck/samples/layers.pdf), the visible page shows two worktops at £125 each. The searchable text says three. Both calculations are internally consistent.

Open **Import quote → Text vs image → Cross-check → Run local OCR**. QuoteRowCheck renders the pages, reads them with an on-device OCR model and pairs rows by location. It shows disagreements without automatically rewriting either reading.

![The cross-check identifies a quantity of three in the PDF text and two on the visible page.](docs/images/cross-check.png)

### Compare a supplier revision

Open **Compare → Try sample revision** from the initial quote. The [revision](quoterowcheck/samples/revision.pdf) corrects both amounts and reduces the total by £5. It also switches one product from litres to cans without changing its price. Select an amount to inspect the source. Missing or duplicate keys stay unresolved.

[View comparison screenshot](docs/images/compare.png) · [Read the technical walkthrough](docs/walkthrough.md)

## Command line

After activating an installed environment, use the same calculation engine from scripts.

```sh
quoterowcheck check quoterowcheck/samples/materials.pdf -o materials-review.xlsx
quoterowcheck check quoterowcheck/samples/layers.pdf --cross-check --json
quoterowcheck compare quoterowcheck/samples/materials.pdf quoterowcheck/samples/revision.pdf -o changes.csv
```

Use `--currency EUR` and `--number-style comma` to set known conventions. Use `--fail-on-review` for automation. The default successful exit is 0, review findings return 1 when requested, and input errors return 2. An existing output file is never overwritten.

## What is checked

| Check | Behavior |
| --- | --- |
| Arithmetic | Quantity × unit price less a fixed or percentage line discount, rounded half up per line. Difference is quoted minus calculated. |
| Number format | Ambiguous and conflicting separators are flagged. Conflicting currency markers block totals. When no currency is identified, USD is shown as an explicit assumption. |
| Evidence | Source page, highlighted region or spreadsheet row, normalized input values, review notes and current overrides. |
| Document | Where a subtotal can be identified, compare it with the sum of included quoted lines. |
| Exports | XLSX for review, CSV for line data, JSON to resume. For a comparison, download a CSV of all matched and unmatched keys. |

## Evidence and limits

The [reproducible benchmark](benchmarks/README.md) uses **14 synthetic quotes, 104 lines and 24 planted errors**. After fixing stacked headers and currency labels, the tested OCR run found all 24 arithmetic errors with zero false arithmetic flags. Only 80 of 104 item descriptions matched exactly. The fixtures were used during development. New suppliers, photographs and unfamiliar layouts can perform differently.

- Designed for English column labels and nonnegative per-unit pricing. Input limits are 12 MiB, 15 PDF pages, 2,000 lines and 60 columns.
- Taxes, freight, document-wide discounts, currency conversion and contract terms need separate review. Excel formulas are flagged without execution. Confirm the worksheet, columns and number format.
- A missing item, misread quantity or changed unit can still balance. Check every page and confirm pricing with the supplier before acting.

## Data handling

The app uses a loopback Python process and locally bundled web assets. It has no cloud OCR, account system, model API key or document database. File parsing can use temporary files. The current review lives in the browser tab. Save JSON before leaving and keep exports private. Reattach the unchanged original to restore page previews.

## Development

The project uses Python, FastAPI, Decimal, pdfplumber, PDFium, RapidOCR with ONNX Runtime, React and TypeScript.

[Developer setup](CONTRIBUTING.md) · [Architecture](docs/architecture.md) · [Small Python exercise](tutorial/README.md) · [Third-party notices](NOTICE.md) · [MIT license](LICENSE)
