# Learn the arithmetic in 20 minutes

This small exercise is separate from the application. Use the [full project guide](../START_HERE.md) for the live workspace.

**Goal** — Explain how a subtotal can add up even when one line is wrong. Then show the same result in your browser and in Python.

## 1. Check the quote by hand

Open [the supplier quote](examples/quote.pdf). Add the four printed amounts. Next, multiply each quantity by its unit price. Which calculation would you trust, and what would you ask the supplier?

Open [the example](index.html) in a browser. Select **Try $90.00**. The line totals now agree at $260.00. The original document stays unchanged.

## 2. Run your first check

On a Mac, open Terminal. Type `cd` and a space, drag the tutorial folder into Terminal and press Return. Run each command on its own line.

```sh
python3 check.py
python3 -m unittest -v
```

Look for `Rows to review  1` and `Gap +10.00`. Exit code 1 signals a review. Six core tests should pass. The optional PDF check may be skipped.

## 3. Change a copy

```sh
cp examples/quote.csv practice.csv
```

Open `practice.csv` in a code editor. In the USB-C cables row, change only the final value from `100.00` to `90.00`. Save and run the following command.

```sh
python3 check.py practice.csv
```

Expect zero flagged rows and two totals of $260.00. Now remove the quantity, leaving the commas in place. The row should read `USB-C cables,,7.50,90.00`. Run the command again. You should see a request to check the quantity and no totals. Explain why filling a blank with zero would be risky.

## 4. Make a change you can explain

Read `check_row` in `check.py`. Add one test to `test_check.py` for an underquoted line. Use three items at $2.50 each with $7.49 printed. The difference should be -$0.01. Run the tests again. If you use an AI assistant, ask it to review your reasoning after you predict the result.

## 5. Build evidence for your portfolio

- **First commit.** Save your new test and a short explanation of how the sign of the gap works. Keep your work local until you have reviewed the files and chosen a license for public sharing.
- **First AI experiment.** Create ten additional fictional quotes with known rows. Run an OCR model and the PDF reader on the same documents. Record missing rows, wrong values and false alarms separately. Keep a clean comparison set apart from examples you use while coding.
- **First customer interview.** Show the example to a buyer or a developer who imports quotes. Ask which discrepancy they last checked by hand, what evidence they needed and which currency and number formats they encounter. Request no confidential documents.
- **First international feature.** Use the answers to choose one additional number format. Add a failing test before changing the parser. Require an explicit format when a number like `1,234` has more than one interpretation.

For the optional PDF reader, use the Python environment from [the setup guide](../START_HERE.md).
