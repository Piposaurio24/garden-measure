"""CSV export: the head schedule and the bill of materials, for spreadsheets.

With delimiter "," numbers use a decimal point (1234.50). With ";" they use a
decimal comma (1234,50), which Excel in Spanish and many other locales opens
straight into columns.

Both files follow the quote's language ("en" or "es"): column names are in
that language (COLUMNS), and in the bill of materials units are written as on
the quote ("m²"; "unid." for "each" in Spanish) and the subtotal, tax and
total rows use the quote's labels ("IVA (21 %)" in Spanish). Item codes and
descriptions stay as they are in the price list.

Files are UTF-8 with a byte-order mark, so Excel shows accents and ² correctly.
Numbers have no thousands separators.

Takes results from irrigation (zones) and quote (bill of materials, totals);
it writes them and does not recompute them.
"""

import csv
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from prototype.irrigation.zones import Zone
from prototype.quote.bom import BillOfMaterials, QuoteTotals
from prototype.quote.pdf_quote import total_labels, unit_label

# Column names per language. Units stay in the names (x_m, caudal_lpm, ...).
COLUMNS = {
    "en": {
        "heads": ("zone", "head", "x_m", "y_m", "arc_deg", "flow_lpm", "required_kpa"),
        "bom": ("code", "description", "quantity", "unit", "unit_price", "total"),
    },
    "es": {
        "heads": (
            "zona",
            "aspersor",
            "x_m",
            "y_m",
            "arco_grados",
            "caudal_lpm",
            "presión_requerida_kpa",
        ),
        "bom": (
            "código",
            "descripción",
            "cantidad",
            "unidad",
            "precio_unitario",
            "total",
        ),
    },
}
HEAD_COLUMNS = COLUMNS["en"]["heads"]
BOM_COLUMNS = COLUMNS["en"]["bom"]


def column_names(table: str, language: str = "en") -> tuple[str, ...]:
    """Column names for table ("heads" or "bom") in language ("en" or "es")."""
    if language not in COLUMNS:
        raise ValueError(
            f"CSV language '{language}' is not available; use one of "
            f"{', '.join(COLUMNS)}."
        )
    return COLUMNS[language][table]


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
    bom: BillOfMaterials,
    totals: QuoteTotals,
    delimiter: str = ",",
    language: str = "en",
) -> list[list[str]]:
    """Item rows in BOM_COLUMNS order, then subtotal, tax and total rows.

    Units and totals labels are written in language ("en" or "es").
    """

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
                unit_label(line.item.unit, language),
                money(line.item.unit_price),
                money(line.total),
            ]
        )
    amounts = (totals.subtotal, totals.tax, totals.total)
    for label, amount in zip(total_labels(totals, language), amounts, strict=True):
        rows.append(["", label, "", "", "", money(amount)])
    return rows


def write_heads_csv(
    path: str | Path,
    zones: Sequence[Zone],
    delimiter: str = ",",
    language: str = "en",
) -> Path:
    """Write the head schedule, with column names in language, and return the path."""
    header = column_names("heads", language)
    return _write(path, header, head_rows(zones, delimiter), delimiter)


def write_bom_csv(
    path: str | Path,
    bom: BillOfMaterials,
    totals: QuoteTotals,
    delimiter: str = ",",
    language: str = "en",
) -> Path:
    """Write the bill of materials with its totals, in language, and return the path."""
    header = column_names("bom", language)
    rows = bom_rows(bom, totals, delimiter, language)
    return _write(path, header, rows, delimiter)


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
