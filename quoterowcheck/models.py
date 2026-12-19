"""Request and source models shared by the CLI and the browser."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_ROWS = 2000
MAX_COLS = 60
MAX_PAGES = 15
MAX_BYTES = 12 * 1024 * 1024
CURRENCIES = "USD EUR GBP AUD CAD NZD JPY CNY CHF HKD SGD INR KRW KWD BHD OMR AED SAR SEK DKK NOK ZAR BRL PLN MXN TWD THB IDR VND MYR PHP TRY".split()
PRECISION = {"JPY": 0, "KRW": 0, "VND": 0, "KWD": 3, "BHD": 3, "OMR": 3}
REQUIRED = ("item", "qty", "price", "amount")
COLUMNS = (*REQUIRED, "sku", "unit", "discount", "currency")
Column = Literal["item", "qty", "price", "amount", "sku", "unit", "discount", "currency"]
Cell = Annotated[str, Field(max_length=1500)]
Index = Annotated[int, Field(ge=0, lt=MAX_COLS)]
Coordinate = Annotated[float, Field(ge=0, le=1)]
NumberStyle = Literal["auto", "dot", "comma"]
OCRMode = Literal["auto", "always", "never"]


class InputError(ValueError):
    """A file or configuration that the user can fix."""


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class RawRow(Model):
    cells: list[Cell] = Field(min_length=1, max_length=MAX_COLS)
    numeric_columns: list[Index] = Field(default_factory=list, max_length=MAX_COLS)
    page: int = Field(1, ge=1, le=MAX_PAGES)
    line: int = Field(ge=1, le=200000)
    bbox: tuple[Coordinate, Coordinate, Coordinate, Coordinate] | None = None
    confidence: Coordinate | None = None
    flags: list[Cell] = Field(default_factory=list, max_length=10)


class Source(Model):
    filename: str = Field(max_length=256)
    kind: Literal["pdf", "csv", "xlsx", "image", "example"]
    fingerprint: str = Field(default="", pattern=r"^(?:[0-9a-f]{64})?$")
    method: str = Field(max_length=120)
    pages: int = Field(default=1, ge=1, le=MAX_PAGES)
    headers: list[Cell] = Field(min_length=1, max_length=MAX_COLS)
    rows: list[RawRow] = Field(min_length=1, max_length=MAX_ROWS)
    subtotal: Cell = ""
    numeric_subtotal: bool = False
    hints: list[Cell] = Field(default_factory=list, max_length=100)
    warnings: list[Cell] = Field(default_factory=list, max_length=100)
    sheets: list[Cell] = Field(default_factory=list, max_length=128)
    sheet: Cell = ""

    @model_validator(mode="after")
    def valid_pages(self):
        if any(r.page > self.pages for r in self.rows):
            raise ValueError("Page reference outside the source.")
        for row in self.rows:
            if len(row.cells) > len(self.headers):
                raise ValueError("Some source cells have no column.")
            if row.bbox and (row.bbox[2] <= row.bbox[0] or row.bbox[3] <= row.bbox[1]):
                raise ValueError("A source region is empty or reversed.")
            if any(i >= len(row.cells) for i in row.numeric_columns):
                raise ValueError("A numeric column refers to a missing source cell.")
        return self


class Settings(Model):
    currency: str = "AUTO"
    number_style: NumberStyle = "auto"

    @field_validator("currency")
    @classmethod
    def supported_currency(cls, value):
        value = value.upper()
        if value not in [*CURRENCIES, "AUTO"]:
            raise ValueError("Select a supported currency.")
        return value


class Edit(Model):
    values: dict[Column, Cell] = Field(default_factory=dict)
    note: str = Field(default="", max_length=500)
    verified: bool = False
    excluded: bool = False

    @model_validator(mode="after")
    def require_reason(self):
        if self.excluded and not self.note.strip():
            raise ValueError("Add a reason before excluding a line.")
        return self


class Review(Model):
    source: Source
    verification: Source | None = None
    mapping: dict[Column, Index]
    settings: Settings = Field(default_factory=Settings)
    edits: dict[int, Edit] = Field(default_factory=dict, max_length=MAX_ROWS)

    @model_validator(mode="after")
    def validate_indexes(self):
        other = self.verification
        if other is not None and (
            self.source.kind != "pdf"
            or other.kind != "pdf"
            or not self.source.fingerprint
            or self.source.fingerprint != other.fingerprint
            or self.source.pages != other.pages
            or other.method != "Local OCR"
            or "OCR" in self.source.method
        ):
            raise ValueError("Cross-checks need the text and OCR of the same PDF.")
        indexes = list(self.mapping.values())
        if len(indexes) != len(set(indexes)) or any(i >= len(self.source.headers) for i in indexes):
            raise ValueError("Assign each source column to at most one field.")
        if any(k < 0 or k >= len(self.source.rows) for k in self.edits):
            raise ValueError("Unknown row number.")
        return self
