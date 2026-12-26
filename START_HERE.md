# Check your first quote

## Try the demo online or offline

[Open the interactive demo](https://haoxuantang500-boop.github.io/QuoteRowCheck/demo/) or [download and extract the project ZIP](https://github.com/haoxuantang500-boop/QuoteRowCheck/releases/tag/v0.1.0). For offline use, open **index.html** in your browser. You can inspect three fictional cases and download their documents and reports. All the examples are built into the file, so it also works on a computer without Python. Opening the HTML source on GitHub shows the code. Download the file first.

## Run the full app

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) or [Python 3.12](https://www.python.org/downloads/) and extract the whole folder to a writable location. Choose one way to start.

| System | From the project folder |
| --- | --- |
| macOS | Double-click **Start.command** in Finder, or run `sh Start.command`. |
| Windows | Double-click **Start.cmd** in File Explorer. |
| Linux | Run `sh Start.command` in a terminal. |
| Any with uv | Run `uv run --frozen --python 3.12 --extra ocr quoterowcheck serve --open`. |

Keep the terminal open. The first start downloads dependencies into `.venv` and may take a few minutes. The browser should open [the local app](http://127.0.0.1:8765/). Once installed, the app processes quotes on this computer. No Node.js, account or model key is required.

The launcher reuses an existing installation. To skip the OCR dependency on first start, run `sh Start.command --core-only` or `Start.cmd --core-only`. You can still use text PDFs, CSV, TSV and Excel workbooks. Add OCR later with `uv sync --frozen --python 3.12 --extra ocr`, or use the pip instructions below. Restart the server after changing dependencies.

## A first review in four steps

1. **Check the source.** The starter quote has two pages. Select **Flagged** and **Next flag**. Two discrepancies of £25 cancel out. Click the rows to see each original line.
2. **Check the assumptions.** In **Settings**, confirm the currency, decimal separator and column assignments. The required fields are item, quantity, unit price and pre-tax amount. Check every page for missed lines.
3. **Record a decision.** Open **Edit line**. If the page itself says £275, keep that value and add a note such as “Ask the supplier to confirm the worktop price.” Change the number only to correct a transcription error. Excluding a line requires a reason. Save the review.
4. **Save your work.** In **Export report**, choose **Excel workbook** to share a snapshot, **CSV table** for line data or **Saved review** to continue later. JSON saves the extracted table, settings and decisions. Save each quote separately during comparison.

To resume, choose **Import quote**, select your JSON file and click **Resume review**. For a PDF or image, use **Attach original** to restore the preview from the same file. Re-saving a PDF can change its file identity. A JSON review is editable and carries no proof of authenticity.

Closing or refreshing the tab can discard unsaved work. The app keeps no review database. Press **Ctrl+C** in the serving terminal after exporting to shut it down. Your operating system and browser may keep temporary or downloaded files. Treat exports as confidential.

## Check your own document

Choose **Import quote**, drop the file in the dialog and select **Open and check**. Start with a fictional file from [samples](quoterowcheck/samples) to learn the controls.

| File | What to check |
| --- | --- |
| PDF | Use automatic extraction first. Use **Cross-check** on searchable PDFs to compare the extracted text with local OCR of the rendered pages. **Always use local OCR** imports the image reading as the primary table. |
| JPG, PNG, scanned PDF | Requires the OCR extra. Use upright, clear pages. Verify numbers, units and row count even when recognition scores are high. |
| CSV, TSV | Use English column labels. Choose the header row if the table starts after a long introduction. Quote cells containing the delimiter. |
| XLSX | Choose a visible sheet when there are several tables. Use a copy with values if the workbook relies on formulas. Formulas are flagged and never executed. |

A small CSV to try

```csv
SKU,Description,Qty,Unit Price,Discount %,Amount,Currency
C-1,Desk light,2,40.00,5,76.00,USD
C-2,Power strip,3,12.00,0,38.00,USD
```

The first line includes a 5% discount. The second line is $2 above the calculated $36. A bare value in a **Discount** column means a fixed amount. Use **Discount %** or an explicit `5%` for a rate.

Source limits are 12 MiB per file, 15 PDF pages, 2,000 rows, 60 columns and 1,500 characters per cell. A saved JSON review can be up to 48 MiB. Split larger files into meaningful sections and check each subtotal. This tool covers line arithmetic before tax. Check units, shipping, rounding terms and any overall discounts separately.

## Install with pip

Use Python 3.11–3.14. Python 3.12 is recommended for OCR. In a new terminal at the project root, create and activate an environment.

macOS or Linux

```sh
python3 -m venv .venv
. .venv/bin/activate
```

Windows Command Prompt

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
```

Then install and run

```sh
python -m pip install -e ".[ocr]"
python -m quoterowcheck serve --open
```

Use `python -m pip install -e .` if OCR packages are unavailable on your platform.

## Troubleshooting

- **Browser opens only the examples.** The root HTML file is the tour. Open the local server address to import files.
- **Port is busy.** Use `sh Start.command --port 8766` or `Start.cmd --port 8766` and open [port 8766](http://127.0.0.1:8766/).
- **A required field is missing.** Check **Settings**. Assign each column once and export JSON before remapping. If the extraction misses a column entirely, try a clearer scan or import a values-only spreadsheet.
- **Totals are unavailable.** Inspect flagged lines and check mixed currencies, separators, missing values and exclusions. A blank total means that the calculation is incomplete.
- **Replaced a quote or reloaded the browser.** Reopen the latest saved JSON. Without an export, the server cannot recover edits.

[Walk through the three examples](docs/walkthrough.md) · [Return to the project](README.md)
