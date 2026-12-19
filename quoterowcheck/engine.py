"""Pure review functions. Neither the input table nor the source document is mutated."""

from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, localcontext

from .evidence import verify
from .fields import LABELS, header, normalize
from .models import COLUMNS, PRECISION, REQUIRED, Edit, Review
from .numbers import DOLLAR_CODES, TOKENS, currency_codes, infer_style, parse


def extract_values(row, mapping):
    return {
        field: row.cells[col].strip() if col < len(row.cells) else "" for field, col in mapping.items()
    }


def number(value):
    return None if value is None else format(value, "f")


def as_money(value, places):
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def document_options(review, records, style_inputs):
    warnings = list(review.source.warnings)
    choices = review.settings
    fields = [
        value.get(field, "")
        for value in records
        for field in ("price", "amount", "currency", "discount")
    ]
    fields.append(review.source.subtotal)
    codes = set()
    for token in review.source.hints + fields:
        codes.update(currency_codes(token))
    requested = choices.currency
    selected = requested if requested != "AUTO" else next(iter(sorted(codes)), "USD")
    if not codes and requested == "AUTO":
        warnings.append(
            "Currency was not specified. USD is an assumption. Set the currency before relying on totals."
        )
    if codes and requested == "AUTO" and len(codes) > 1:
        selected = "USD" if "USD" in codes else sorted(codes)[0]
    symbols = {
        ch for text in review.source.hints + fields for ch in TOKENS.sub("", text) if ch in "¥￥$"
    }
    inconsistent = (
        any(c != selected for c in codes)
        or bool(symbols.intersection({"¥", "￥"}))
        and selected not in ("CNY", "JPY")
        or "$" in symbols
        and selected not in DOLLAR_CODES
    )
    if inconsistent:
        warnings.append(
            "The currency markers conflict. Totals are withheld. Check your currency setting or split the quote."
        )
    style = choices.number_style
    if style == "auto":
        style = infer_style(style_inputs)
        if style == "mixed":
            warnings.append(
                "Number formats conflict. Check the separators in the source and choose a number format."
            )
    return selected, style, inconsistent, warnings


def calculate(row, values, edit, style, currency, rate, repeats, typed):
    issues = []
    if not values.get("item", "").strip():
        issues.append("Item is missing.")
    if not edit.verified:
        issues.extend(row.flags)
        if row.confidence is not None and row.confidence < 0.92:
            issues.append("Check the OCR text against the source.")
        if values.get("sku") and repeats[values["sku"].casefold()] > 1:
            issues.append("Repeated item code. Check for a duplicate or split line.")
    parsed = {}
    for k in ("qty", "price", "amount"):
        text = values.get(k, "").strip()
        try:
            parsed[k] = parse(
                text,
                "dot" if k in typed else style,
                PRECISION.get(currency, 2) if k == "amount" else 6,
                k != "qty",
            )
            if k == "qty" and parsed[k] <= 0:
                raise ValueError("must be greater than zero")
        except ValueError as exc:
            parsed[k] = None
            issues.append(f"{LABELS[k]} {exc}.")
    field = values.get("currency", "").strip()
    if field and field.upper() != currency and currency_codes(field) != {currency}:
        issues.append("Currency column needs review.")
    gross = parsed["qty"] * parsed["price"] if None not in (parsed["qty"], parsed["price"]) else None
    discount = values.get("discount", "").strip()
    rebate = Decimal(0)
    applied_discount = None
    if discount:
        percent = discount.endswith("%") or rate
        try:
            value = parse(
                discount.removesuffix("%"), "dot" if "discount" in typed else style, 6, not percent
            )
            if percent and value > 100:
                raise ValueError("must be between 0% and 100%")
            applied_discount = number(value) + ("%" if percent else "")
            if gross is not None:
                rebate = gross * value / 100 if percent else value
                if rebate > gross:
                    raise ValueError("exceeds the line amount")
        except ValueError as exc:
            issues.append(f"Discount {exc}.")
            gross = None
    places = PRECISION.get(currency, 2)
    expected = as_money(gross - rebate, places) if gross is not None else None
    gap = parsed["amount"] - expected if parsed["amount"] is not None and expected is not None else None
    if gap:
        issues.insert(
            0,
            "Quoted amount is higher than calculated."
            if gap > 0
            else "Quoted amount is lower than calculated.",
        )
    status = "excluded" if edit.excluded else "mismatch" if gap else "review" if issues else "match"
    return dict(
        status=status,
        issues=issues,
        expected=number(expected),
        gap=number(gap),
        applied_discount=applied_discount,
        parsed={k: number(v) for k, v in parsed.items()},
    )


def evaluate(review: Review):
    with localcontext() as context:
        context.prec = 50
        return _evaluate(review)


def _evaluate(review):
    source = review.source
    mapping = review.mapping
    missing = [k for k in REQUIRED if k not in mapping]
    originals = [extract_values(row, mapping) for row in source.rows]
    edits = [review.edits.get(i, Edit()) for i in range(len(originals))]
    records = [dict(raw, **edit.values) for raw, edit in zip(originals, edits, strict=True)]
    active = [r for r, edit in zip(records, edits, strict=True) if not edit.excluded]
    typed = [
        {k for k, col in mapping.items() if col in row.numeric_columns and k not in edit.values}
        for row, edit in zip(source.rows, edits, strict=True)
    ]
    style_inputs = [
        item.get(k, "")
        for item, numeric, edit in zip(records, typed, edits, strict=True)
        for k in ("price", "amount", "qty", "discount")
        if k not in numeric and not edit.excluded
    ]
    if not source.numeric_subtotal:
        style_inputs.append(source.subtotal)
    currency, style, conflict, warnings = document_options(review, active, style_inputs)
    evidence = verify(review, originals, style)
    if evidence:
        warnings = [w for w in warnings if "combines searchable text with a large image" not in w]
        warnings.extend(evidence["warnings"])
        warnings.append(
            "Both readers can miss the same detail. Check the page before acting on a result."
        )
    places = PRECISION.get(currency, 2)
    repeats = Counter(r.get("sku", "").casefold() for r in active)
    rate = False
    if "discount" in mapping:
        label = source.headers[mapping["discount"]].lower()
        rate = any(k in label for k in ("%", "percent", "pct", "rate"))
    header_counts = Counter(header(label) for label in source.headers)
    for key in REQUIRED:
        if header_counts[key] > 1:
            warnings.append(
                f"Several columns could represent {LABELS[key].lower()}. Confirm the mapping in Settings."
            )
    if missing:
        warnings.append("Map the required fields before checking this file.")
    if not active:
        warnings.append("Every line is excluded. No totals can be calculated.")
    if any(row.confidence is not None for row in source.rows):
        warnings.append("OCR can omit or misread lines. Compare the extracted rows with every page.")
    if any(normalize(h) in ("tax", "vat", "gst", "sales tax", "tax rate") for h in source.headers):
        warnings.append("Tax columns are not included. Map Amount to the line amount before tax.")
    sums = {"quoted": Decimal(0), "calculated": Decimal(0), "over": Decimal(0), "under": Decimal(0)}
    complete = bool(active) and not missing and not conflict
    results = []
    for i, (row, original, values, edit) in enumerate(
        zip(source.rows, originals, records, edits, strict=True)
    ):
        calc = calculate(row, values, edit, style, currency, rate, repeats, typed[i])
        if evidence and evidence["rows"][i]["message"] and not edit.verified:
            calc["issues"].append(evidence["rows"][i]["message"])
            if calc["status"] == "match":
                calc["status"] = "review"
        if not edit.excluded:
            if conflict or missing:
                calc.update(expected=None, gap=None, status="review")
                calc["issues"].insert(0, "Check the currency or required columns.")
            if calc["gap"] is None or any("Currency column" in s for s in calc["issues"]):
                complete = False
            else:
                gap = Decimal(calc["gap"])
                sums["quoted"] += Decimal(calc["parsed"]["amount"])
                sums["calculated"] += Decimal(calc["expected"])
                sums["over"] += max(Decimal(0), gap)
                sums["under"] += min(Decimal(0), gap)
        changed = [k for k in COLUMNS if values.get(k, "") != original.get(k, "")]
        results.append(
            dict(
                index=i,
                page=row.page,
                line=row.line,
                original=original,
                values=values,
                changed=changed,
                **calc,
            )
        )
    if not complete and active and not missing and not conflict:
        warnings.append(
            "Totals are withheld until every included line has usable numbers and a consistent currency."
        )
    subtotal = gap_to_print = None
    if source.subtotal and not conflict:
        try:
            subtotal = parse(source.subtotal, "dot" if source.numeric_subtotal else style, places)
            if complete:
                gap_to_print = as_money(sums["quoted"] - subtotal, places)
                if gap_to_print:
                    warnings.append(
                        "The sum of included amounts differs from the printed subtotal. Check for missing lines or edits."
                    )
        except ValueError:
            warnings.append("The printed subtotal could not be read. Check it against the source.")
    counts = Counter(r["status"] for r in results)
    sums["difference"] = sums["quoted"] - sums["calculated"]
    summary = {key: number(as_money(val, places)) if complete else None for key, val in sums.items()}
    summary.update(
        total=len(results),
        checked=len(active),
        mismatches=counts["mismatch"],
        review=counts["review"],
        matches=counts["match"],
        excluded=counts["excluded"],
        edited=sum(bool(r["changed"]) for r in results),
        subtotal=number(subtotal),
        printed_gap=number(gap_to_print),
    )
    return dict(
        rows=results,
        evidence=evidence,
        summary=summary,
        currency=currency,
        precision=places,
        style=style,
        warnings=list(dict.fromkeys(warnings)),
        missing=missing,
        needs_review=bool(counts["mismatch"] or counts["review"] or warnings or not complete),
    )
