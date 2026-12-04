"""Price list: load a catalog of items and their unit prices from a CSV.

CSV columns (header row required, any order):
    code         unique item code, used to pick items for a bill of materials
    description  text shown on the quote
    unit         what one unit is: "each", "m" (metre) or "m2" (square metre)
    unit_price   price for one unit, excluding tax, in the quote's currency

Columns may be separated by commas or semicolons. With commas, prices use a
decimal point (1234.50). With semicolons, prices use a decimal comma and may use
dots between thousands (1.234,50), as saved by Excel in Spanish and many other
locales.

Prices are kept as Decimal so totals add up to the cent.
"""

import csv
import io
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from prototype.messages import InputError, InputKeyError

UNITS = ("each", "m", "m2")
_REQUIRED_COLUMNS = ("code", "description", "unit", "unit_price")


@dataclass(frozen=True)
class PriceItem:
    code: str
    description: str
    unit: str  # one of UNITS
    unit_price: Decimal  # per unit, excluding tax


class PriceList:
    """Items looked up by code."""

    def __init__(self, items: list[PriceItem]) -> None:
        self._items: dict[str, PriceItem] = {}
        for item in items:
            if item.code in self._items:
                raise InputError("duplicate_code", code=item.code)
            self._items[item.code] = item

    def __getitem__(self, code: str) -> PriceItem:
        try:
            return self._items[code]
        except KeyError:
            raise InputKeyError("unknown_code", code=code) from None

    def __contains__(self, code: str) -> bool:
        return code in self._items

    def __len__(self) -> int:
        return len(self._items)


def read_price_list(path: str | Path) -> PriceList:
    """Read a price-list CSV. Raises ValueError on bad content, naming the line."""
    text = Path(path).read_text(encoding="utf-8-sig")  # -sig: tolerate Excel's BOM
    header_line = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if header_line.count(";") > header_line.count(",") else ","

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if reader.fieldnames is None:
        raise InputError("file_empty")
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames]
    for required in _REQUIRED_COLUMNS:
        if required not in reader.fieldnames:
            raise InputError(
                "missing_column", column=required, found=", ".join(reader.fieldnames)
            )

    items: list[PriceItem] = []
    for row in reader:
        if all(not (value or "").strip() for value in row.values()):
            continue  # blank line or a row of empty cells
        line = reader.line_num
        code = (row["code"] or "").strip()
        if not code:
            raise InputError("code_required", line=line)
        unit = (row["unit"] or "").strip().lower()
        if unit not in UNITS:
            raise InputError(
                "unit_unknown", line=line, unit=unit, options=", ".join(UNITS)
            )
        price = _parse_price((row["unit_price"] or "").strip(), delimiter, line)
        items.append(PriceItem(code, (row["description"] or "").strip(), unit, price))
    return PriceList(items)


def _parse_price(raw: str, delimiter: str, line: int) -> Decimal:
    text = raw.replace(" ", "")
    if delimiter == ";":
        text = text.replace(".", "").replace(",", ".")
    try:
        price = Decimal(text)
    except InvalidOperation:
        raise InputError("price_not_number", line=line, raw=raw) from None
    if not price.is_finite() or price < 0:
        raise InputError("price_negative", line=line, raw=raw)
    return price
