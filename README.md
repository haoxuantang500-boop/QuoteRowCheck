# QuoteRowCheck

Find supplier quote lines where quantity × unit price differs from the printed amount. Review the exact difference before you import a quote into a purchasing system.

**[Sample PDF](examples/quote.pdf) · [Sample CSV](examples/quote.csv) · [First exercise](START_HERE.md)**

Open `index.html` locally to try the interactive example. The browser demo contains a fictional quote. Use the Python command below to check your own supported files.

## The $10 discrepancy

The four printed amounts add up to the printed subtotal of $270.00. Checking each line tells a different story.

| Item | Quantity | Unit price | Quoted | Calculated | Difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| USB-C cables | 12 | $7.50 | $100.00 | $90.00 | +$10.00 |
| USB hubs | 3 | $25.00 | $75.00 | $75.00 | $0.00 |
| Laptop stands | 4 | $18.00 | $72.00 | $72.00 | $0.00 |
| Cable clips (pack) | 5 | $4.60 | $23.00 | $23.00 | $0.00 |

A buyer could ask the supplier to confirm the quantity, unit price and any unlisted charges. The arithmetic alone cannot tell you which field needs to change.

## Run locally

Start in this folder with Python 3.10 or later. CSV mode uses the standard library. On Windows, use `py` in place of `python3`.

```sh
python3 check.py examples/quote.csv
python3 -m unittest -v
```

The sample intentionally exits with code 1 because it found a mismatch. Run the commands on separate lines. The optional PDF test is skipped until you install the PDF reader.

| Exit code | Meaning |
| --- | --- |
| 0 | All extracted line calculations match. |
| 1 | At least one row needs human review. |
| 2 | The input or setup needs attention. |

### Optional PDF reader

On macOS or Linux, create a project environment and install the reader once.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check.py examples/quote.pdf
.venv/bin/python -m unittest -v
```

On Windows, create the environment with `py -m venv .venv` and use `.venv\Scripts\python.exe` for the next three commands.

## Input contract

- Use a UTF-8 CSV or a one-page, text-based PDF containing one table with visible cell borders. The headers must be exactly `Item,Qty,Unit price,Amount` in that order.
- Use positive whole quantities up to eight digits. Use nonnegative prices and amounts with up to sixteen whole digits and two decimal places. Use a decimal point, with no thousands separator or currency symbol.
- The prototype assumes USD and simple per-unit pricing. It has no tax, discount, conversion, OCR or language model component. A currency label outside the table is not detected.
- Blank or unsupported fields trigger review. Incomplete data suppresses totals. The two totals sum the extracted line items and their calculated equivalents. The program does not read a printed subtotal outside the table or guarantee all rows were extracted.

All checking runs locally. To share a failing case, make a fictional example that reproduces the problem and include your expected result. Keep real vendor documents and customer details private.
