"""Column discovery shared between tabular files, PDF text and OCR."""

import re
import unicodedata

from .models import REQUIRED
from .numbers import TOKENS

LABELS = {
    "item": "Item",
    "qty": "Quantity",
    "price": "Unit price",
    "amount": "Amount",
    "unit": "Unit",
    "sku": "Item code",
    "discount": "Discount",
    "currency": "Currency",
}
ALIASES = {
    "item": "item|description|name|item name|product|product name|line item|service|material|details|goods|part description|item description|product description|description of goods|description of work|work description|service description|article|designation|item details|work item|material description|product service|scope of work|description of item|description of services",
    "qty": "qty|quantity|quantities|order qty|order quantity|q ty|units|count|ordered|quantity ordered|estimated quantity|no of units|qty ordered|order q ty|volume|quantity qty|pcs",
    "price": "unit price|price|rate|unit cost|unit rate|price per unit|cost per unit|unitprice|u price|price each|each|rate per unit|unit value|price unit|price per item|unit selling price|unit price excl vat|unit price ex vat|price per piece|list price|unit rate price",
    "amount": "amount|line total|total|total amount|extended price|total price|value|total cost|line amount|line value|subtotal|sub total|ext price|extended cost|net amount|net total|quoted amount|line subtotal|extension|item total|net value|line cost|ext cost|price total|amount excl vat|line price|final amount",
    "sku": "sku|code|product code|item code|item number|part number|part no|item no|ref|reference|part|id|product id|item id|article no|catalog no",
    # Keep row numbers as layout anchors. They change when a supplier reorders products.
    "position": "line no|line number|number|no|s n|s no|sl no|line|sr no|pos|position|row|row no|row number",
    "unit": "uom|u m|unit|unit of measure|unit of measurement|measure|u o m|pack size|uom unit",
    "discount": "discount|discount rate|disc|disc rate|discount amount|rebate|rebate rate|discount pct|discount percent",
    "currency": "currency|ccy|currency code|curr",
}
NORMALIZED = {alias: k for k, aliases in ALIASES.items() for alias in aliases.split("|")}
# Some OCR engines remove the space inside a single column label.
COMPACT = {label.replace(" ", ""): field for label, field in NORMALIZED.items()}
TOTAL = re.compile(
    r"^(?:sub\s*total|grand\s*total|total(?:\s+(?:amount|excluding tax|before tax|net|excl vat|due|cost|price|value|ex vat|excl tax|for all items))?|net\s+total|net amount|amount due|balance due|carried forward|brought forward|tax(?:es)?(?:\s*\d+\s*%)?|sales tax|vat(?:\s*\d+\s*%)?|gst|page total|shipping|delivery charge|freight|discount)\s*$",
    re.I,
)


def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def normalize(label):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKC", label).lower()).strip()


def header(value):
    label = normalize(TOKENS.sub(" ", value))
    return NORMALIZED.get(label) or COMPACT.get(label)


def map_columns(labels):
    """Prefer explicit product identifiers. Keep position labels in the raw table."""
    mapping = {}
    for i, label in sorted(enumerate(labels), key=lambda it: -len(normalize(it[1]))):
        name = header(label)
        if name == "position":
            continue
        if name == "sku" and normalize(label) == "sku":
            mapping[name] = i
        elif name and name not in mapping:
            mapping[name] = i
    return mapping


def score_header(row):
    matches = map_columns(row)
    return sum(field in matches for field in REQUIRED)


def label_kind(value):
    stripped = TOKENS.sub("", clean(value)).strip(" :$£€¥￥()-")
    if not TOTAL.fullmatch(stripped):
        return ""
    kind = normalize(stripped)
    if kind in {
        "subtotal",
        "sub total",
        "total before tax",
        "total excluding tax",
        "total excl vat",
        "total ex vat",
        "net total",
        "net amount",
    }:
        return "subtotal"
    if kind in {"carried forward", "brought forward", "page total"}:
        return "carry"
    if kind in {
        "total",
        "grand total",
        "total price",
        "total amount",
        "total value",
        "total cost",
        "amount due",
        "balance due",
        "total due",
    }:
        return "total"
    return "adjustment"
