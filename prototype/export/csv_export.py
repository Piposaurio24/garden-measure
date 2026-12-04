"""CSV export: the head schedule and the bill of materials, for spreadsheets.

With delimiter "," numbers use a decimal point (1234.50). With ";" they use a
decimal comma (1234,50), which Excel in Spanish and many other locales opens
straight into columns. Files are UTF-8 with a byte-order mark, so Excel shows
accents and ² correctly. Numbers have no thousands separators.

Takes results from irrigation (zones) and quote (bill of materials, totals);
it writes them and does not recompute them.
"""

import csv
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from prototype.irrigation.zones import Zone
from prototype.quote.bom import BillOfMaterials, QuoteTotals
from prototype.quote.pdf_quote import format_percent

HEAD_COLUMNS = ("zone", "head", "x_m", "y_m", "arc_deg", "flow_lpm", "required_kpa")
BOM_COLUMNS = ("code", "description", "quantity", "unit", "unit_price", "total")


def format_number(value: float | Decimal, decimals: int, delimiter: str) -> str:
    """Fixed decimals, decimal comma when the delimiter is ";"."""
    text = f"{value:.{decimals}f}"
    if float(text) == 0:
        text = text.lstrip("-")  # -0.00 from rounding a tiny negative is just 0.00
    return text.replace(".", ",") if delimiter == ";" else text


def head_rows(zones: Sequence[Zone], delimiter: str = ",") -> list[list[str]]:
    """One row per head, numbered from 1 within each zone, in HEAD_COLUMNS order."""

    def number(value: float, decimals: int) -> str:
        return format_number(value, decimals, delimiter)

    rows = []
    for zone_number, zone in enumerate(zones, start=1):
        for head_number, head in enumerate(zone.heads, start=1):
            rows.append(
                [
                    str(zone_number),
                    str(head_number),
                    number(head.x_m, 2),
                    number(head.y_m, 2),
                    number(head.arc_deg, 0),
                    number(head.flow_lpm, 2),
                    number(head.required_kpa, 1),
                ]
            )
    return rows


def bom_rows(
    bom: BillOfMaterials, totals: QuoteTotals, delimiter: str = ","
) -> list[list[str]]:
    """Item rows in BOM_COLUMNS order, then subtotal, tax and total rows."""

    def money(value: Decimal) -> str:
        return format_number(value, 2, delimiter)

    rows = []
    for line in bom.lines:
        quantity_decimals = (
            0 if line.quantity == line.quantity.to_integral_value() else 2
        )
        rows.append(
            [
                line.item.code,
                line.item.description,
                format_number(line.quantity, quantity_decimals, delimiter),
                line.item.unit,
                money(line.item.unit_price),
                money(line.total),
            ]
        )
    rows += [
        ["", "Subtotal", "", "", "", money(totals.subtotal)],
        [
            "",
            f"Tax ({format_percent(totals.tax_percent)})",
            "",
            "",
            "",
            money(totals.tax),
        ],
        ["", "Total", "", "", "", money(totals.total)],
    ]
    return rows


def write_heads_csv(
    path: str | Path, zones: Sequence[Zone], delimiter: str = ","
) -> Path:
    """Write the head schedule (HEAD_COLUMNS) and return the path."""
    return _write(path, HEAD_COLUMNS, head_rows(zones, delimiter), delimiter)


def write_bom_csv(
    path: str | Path,
    bom: BillOfMaterials,
    totals: QuoteTotals,
    delimiter: str = ",",
) -> Path:
    """Write the bill of materials with its totals (BOM_COLUMNS) and return the path."""
    return _write(path, BOM_COLUMNS, bom_rows(bom, totals, delimiter), delimiter)


def _write(
    path: str | Path, header: Sequence[str], rows: list[list[str]], delimiter: str
) -> Path:
    if delimiter not in (",", ";"):
        raise ValueError(f'Delimiter must be "," or ";", got {delimiter!r}.')
    path = Path(path)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=delimiter)
        writer.writerow(header)
        writer.writerows(rows)
    return path
