"""Explicit monetary parsing. Ambiguous strings fail closed."""

import re
from decimal import Decimal

from .models import CURRENCIES

SYMBOLS = {
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
    "₩": "KRW",
    "₫": "VND",
    "₺": "TRY",
    "฿": "THB",
    "₱": "PHP",
    "US$": "USD",
    "A$": "AUD",
    "C$": "CAD",
    "R$": "BRL",
    "S$": "SGD",
    "NZ$": "NZD",
    "HK$": "HKD",
    "NT$": "TWD",
    "CN¥": "CNY",
    "JP¥": "JPY",
}
TOKENS = re.compile(
    r"(?<![A-Za-z])(?:"
    + "|".join(map(re.escape, [*CURRENCIES, *sorted(SYMBOLS, key=len, reverse=True)]))
    + r")(?![A-Za-z])",
    re.I,
)
DOLLAR_CODES = {"USD", "AUD", "CAD", "NZD", "HKD", "SGD", "TWD", "MXN"}
SIMPLE = re.compile(r"^(?:[0-9]+|[0-9]{1,3}(?:[ '][0-9]{3})+)$")


def currency_codes(text: str) -> set[str]:
    return {SYMBOLS.get(t.upper(), t.upper()) for t in TOKENS.findall(text)}


def unmark(text: str) -> str:
    return TOKENS.sub("", text).replace("$", "").replace("¥", "").replace("￥", "").strip()


def infer_style(values: list[str]) -> str:
    """Use clear decimal or grouping evidence. Never infer from a lone 1,234."""
    styles: set[str] = set()
    for value in values:
        text = unmark(value).strip("()-% +")
        if not re.fullmatch(r"[0-9., '\u00a0\u202f]+", text):
            continue
        if "." in text and "," in text:
            styles.add("dot" if text.rfind(".") > text.rfind(",") else "comma")
        elif "." in text or "," in text:
            sep = "." if "." in text else ","
            if text.count(sep) == 1:
                if len(text.rsplit(sep, 1)[1]) != 3:
                    styles.add("dot" if sep == "." else "comma")
            elif re.fullmatch(r"[0-9]{1,3}(?:" + re.escape(sep) + r"[0-9]{3})+", text):
                styles.add("comma" if sep == "." else "dot")
    if len(styles) > 1:
        return "mixed"
    return next(iter(styles), "auto")


def parse(text: str, style: str, digits: int = 6, money: bool = True) -> Decimal:
    """Read a number without converting through a binary float."""
    if not text.strip():
        raise ValueError("is missing")
    if len(text) > 70:
        raise ValueError("is too long")
    raw = text.strip().replace("\u2212", "-").replace("\u2019", "'")
    if money:
        digits_in_number = list(re.finditer(r"[0-9]", raw))
        markers = TOKENS.findall(raw)
        bare = re.findall(r"[$¥￥]", TOKENS.sub("", raw))
        middle = (
            raw[digits_in_number[0].start() : digits_in_number[-1].end()] if digits_in_number else ""
        )
        if len(markers) > 1 or len(bare) > 1 or TOKENS.search(middle) or re.search(r"[$¥￥]", middle):
            raise ValueError("has an unexpected currency marker")
    value = unmark(raw) if money else raw
    if not value or value.startswith(("-", "(")):
        raise ValueError("needs a nonnegative value")
    if style == "mixed" and ("." in value or "," in value):
        raise ValueError("uses a conflicting number format")
    if style == "auto":
        choice = infer_style([value])
        if choice == "auto" and any(s in value for s in ".,"):
            raise ValueError("has an ambiguous separator")
        style = choice
    dec, group = (",", ".") if style == "comma" else (".", ",")
    whole, _, tail = re.sub(r"[\u00a0\u202f]", " ", value).partition(dec)
    if group in whole:
        if not re.fullmatch(r"[0-9]{1,3}(?:" + re.escape(group) + r"[0-9]{3})+", whole):
            raise ValueError("has inconsistent grouping")
        whole = whole.replace(group, "")
    if not SIMPLE.fullmatch(whole) or (dec in value and not re.fullmatch(r"[0-9]+", tail)):
        raise ValueError("is not a supported number")
    whole = whole.replace(" ", "").replace("'", "")
    if len(tail) > digits:
        raise ValueError(f"has more than {digits} decimal places")
    if len(whole) > 14:
        raise ValueError("is too large to verify")
    return Decimal(whole + ("." + tail if tail else ""))
