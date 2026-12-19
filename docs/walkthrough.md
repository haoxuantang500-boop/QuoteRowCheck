# A quote can balance and still be wrong

A buyer wants to understand a price change before asking a supplier for clarification. Here are three checks you can reproduce with the included fictional quotes. Each one answers a different question.

Use [the local app](../START_HERE.md) to run the checks yourself. To explore precomputed results without installing anything, download and open [the offline tour](../index.html).

## 1. Does each line add up?

Start with [materials.pdf](../quoterowcheck/samples/materials.pdf). The quoted total and the independently calculated total both read **£1,486.10**. The net difference is zero.

Select **Flagged**. The oak worktop was quoted at £275. Two at £125 should cost £250. Click **Next flag** to jump to the second page. Four sets of birch shelving at £72 should cost £288. The quote says £263. The two £25 errors cancel.

In **Edit line**, add a note asking the supplier to confirm the price. Preserve the printed amount when it has been copied accurately. A useful question for the supplier is “Can you confirm the price basis for PW-102 and PW-108? The extended amounts differ from quantity times unit price by £25 in opposite directions.”

**Design choice.** The engine keeps the sum of positive and negative differences separately. A total-only check would miss both lines. These discrepancies alone do not establish a financial loss.

## 2. Did the terms change?

From the initial document, open **Compare → Try sample revision**. The [revised quote](../quoterowcheck/samples/revision.pdf) is £5 less. Open the five differences.

| Item | Change | Effect |
| --- | --- | ---: |
| Oak worktop | Corrected from £275 to £250 | −£25.00 |
| Birch shelving | Corrected from £263 to £288 | +£25.00 |
| Matte varnish | Unit changed from L to can | £0.00 |
| Cable ties | Added | +£15.00 |
| Door stop | Removed | −£20.00 |

Click either version of the matte varnish line. A can may contain more or less than a litre. Ask for the pack size before treating the two offers as equivalent.

![A revision comparison highlights the unchanged £97.50 line with a new unit.](images/compare.png)

**Design choice.** The comparison joins stable item codes, so reordering the quote does not create a change. A duplicate key is ambiguous. Matching by position could produce a confident difference for the wrong product.

## 3. Did we read the page correctly?

Open **Review → Import quote → Text vs image**. In [layers.pdf](../quoterowcheck/samples/layers.pdf), a fictional scan has an intentionally stale searchable layer. Both readings satisfy the arithmetic rule.

Select **Cross-check → Run local OCR**. This step needs the OCR extra. Choose **Inspect line 2** and examine the worktop row.

| Reading | Quantity | Unit price | Amount | Document subtotal |
| --- | ---: | ---: | ---: | ---: |
| Searchable text | 3 | £125.00 | £375.00 | £1,018.60 |
| Visible page | 2 | £125.00 | £250.00 | £893.60 |

After checking the image, choose **Edit line**. Copy the OCR quantity and amount, record what you verified and save. The current sum becomes £893.60. The original embedded subtotal remains £1,018.60. The warning about the discrepancy stays available.

Open **OCR results** to see both original readings again. Export the workbook and examine **Decisions** and **Cross-check**. Save the JSON to resume the review.

**Design choice.** Comparing line numbers directly would misalign later rows after one missed detection. The app pairs overlapping regions only when both readings have a single candidate. Two readers can still miss the same row. A human should check the page.

## Reproduce from the command line

In the activated project environment, run the following commands from the project root.

```sh
quoterowcheck check quoterowcheck/samples/materials.pdf
quoterowcheck compare quoterowcheck/samples/materials.pdf quoterowcheck/samples/revision.pdf
quoterowcheck check quoterowcheck/samples/layers.pdf --cross-check -o layer-review.xlsx
```

The workbook represents the inputs at the time of export. The last command reads the original PDF, so it does not include changes made in your browser. Use a saved review JSON as the CLI input to include those changes.

[See the benchmark](../benchmarks/README.md) · [Inspect the matching rules](architecture.md) · [Return to the project](../README.md)
