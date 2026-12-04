"""Hand-checked cases for prototype.quote.pdf_quote.

Uses the 10 m x 10 m lawn quote worked out in test_bom.py:
    heads 9 x 8.50 = 76.50, valves 3 x 32.00 = 96.00, controller 120.00,
    pipe 55 m x 1.35 = 74.25, labour 100 m² x 2.75 = 275.00
    subtotal 641.75, tax 21 % = 134.77, total 776.52

The PDF tests write the file uncompressed, where the built-in font stores each
piece of text as a Latin-1 "(text) Tj" string that can be searched for.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from prototype.quote.bom import build_bom, quote_totals
from prototype.quote.pdf_quote import (
    QuoteDetails,
    format_date,
    format_money,
    format_percent,
    format_quantity,
    quote_rows,
    total_rows,
    write_quote_pdf,
)
from prototype.tests.test_bom import MATERIALS, PRICES, ZONES

BOM = build_bom(PRICES, MATERIALS, zones=ZONES, pipe_length_m=50, area_m2=100)
TOTALS = quote_totals(BOM, tax_percent=21)
DETAILS = QuoteDetails(
    business_name="Riego Sur",
    customer_name="Ana Pérez",
    site_address="Calle Falsa 123",
    quote_number="Q-0001",
    issue_date=date(2026, 12, 4),
    notes=("Includes trenching and backfill.",),
)


def pdf_text(path) -> bytes:
    return path.read_bytes()


def has_text(path, text: str) -> bool:
    return f"({text})".encode("latin-1") in pdf_text(path)


def test_format_money():
    assert format_money(Decimal("1234.5"), "$") == "$ 1,234.50"
    assert format_money(Decimal(0), "ARS") == "ARS 0.00"


def test_format_quantity():
    assert format_quantity(Decimal(9)) == "9"
    assert format_quantity(Decimal("100.00")) == "100"  # labour area that is whole
    assert format_quantity(Decimal("10.01")) == "10.01"
    assert format_quantity(Decimal(1500)) == "1,500"


def test_format_percent():
    assert format_percent(Decimal(21)) == "21 %"
    assert format_percent(Decimal("10.5")) == "10.5 %"
    assert format_percent(Decimal("10.50")) == "10.5 %"
    assert format_percent(Decimal(0)) == "0 %"


def test_valid_until_is_30_days_after_issue():
    # 4 Dec 2026 + 30 days: 27 days to 31 Dec, 3 more -> 3 Jan 2027
    assert DETAILS.valid_until == date(2027, 1, 3)


def test_quote_rows_for_10_by_10_lawn():
    assert quote_rows(BOM, "$") == [
        ("Spray head", "9", "each", "$ 8.50", "$ 76.50"),
        ("Valve", "3", "each", "$ 32.00", "$ 96.00"),
        ("Controller", "1", "each", "$ 120.00", "$ 120.00"),
        ("PE pipe", "55", "m", "$ 1.35", "$ 74.25"),
        ("Labour", "100", "m²", "$ 2.75", "$ 275.00"),
    ]


def test_total_rows_for_10_by_10_lawn():
    assert total_rows(TOTALS, "$") == [
        ("Subtotal", "$ 641.75"),
        ("Tax (21 %)", "$ 134.77"),
        ("Total", "$ 776.52"),
    ]


def test_pdf_contains_the_quote(tmp_path):
    path = write_quote_pdf(tmp_path / "quote.pdf", DETAILS, BOM, TOTALS, compress=False)
    assert pdf_text(path).startswith(b"%PDF-")
    for text in [
        "Riego Sur",
        "Q-0001",
        "2026-12-04",
        "2027-01-03",
        "Ana Pérez",
        "Calle Falsa 123",
        "Spray head",
        "$ 76.50",
        "m²",
        "$ 641.75",
        "Tax \\(21 %\\)",  # parentheses are escaped inside PDF strings
        "$ 776.52",
        "Includes trenching and backfill.",
    ]:
        assert has_text(path, text), text


def test_compressed_pdf_is_written(tmp_path):
    path = write_quote_pdf(tmp_path / "quote.pdf", DETAILS, BOM, TOTALS)
    assert pdf_text(path).startswith(b"%PDF-")
    assert b"Spray head" not in pdf_text(path)  # page text is compressed


def test_character_outside_the_font_is_a_clear_error(tmp_path):
    details = QuoteDetails(
        business_name="Riego Sur",
        customer_name="Ana",
        site_address="x",
        quote_number="Q-0002",
        issue_date=date(2026, 12, 4),
        currency="€",
    )
    with pytest.raises(ValueError, match="font cannot show"):
        write_quote_pdf(tmp_path / "quote.pdf", details, BOM, TOTALS)


# --- Spanish ---
# Same quote; Spanish writes 1.234,50 (dot thousands, comma decimals) and
# dates day/month/year.

DETAILS_ES = replace(DETAILS, language="es", notes=("Incluye zanjeo y tapado.",))


def test_format_money_spanish():
    assert format_money(Decimal("1234.5"), "$", "es") == "$ 1.234,50"
    assert format_money(Decimal("1234567.89"), "ARS", "es") == "ARS 1.234.567,89"
    assert format_money(Decimal("0.5"), "$", "es") == "$ 0,50"


def test_format_quantity_spanish():
    assert format_quantity(Decimal(9), "es") == "9"
    assert format_quantity(Decimal(1500), "es") == "1.500"
    assert format_quantity(Decimal("10.01"), "es") == "10,01"


def test_format_percent_spanish():
    assert format_percent(Decimal(21), "es") == "21 %"
    assert format_percent(Decimal("10.5"), "es") == "10,5 %"


def test_format_date():
    assert format_date(date(2026, 12, 4)) == "2026-12-04"
    assert format_date(date(2026, 12, 4), "es") == "04/12/2026"


def test_quote_rows_spanish():
    # Descriptions come from the price list unchanged; "each" becomes "unid."
    assert quote_rows(BOM, "$", "es") == [
        ("Spray head", "9", "unid.", "$ 8,50", "$ 76,50"),
        ("Valve", "3", "unid.", "$ 32,00", "$ 96,00"),
        ("Controller", "1", "unid.", "$ 120,00", "$ 120,00"),
        ("PE pipe", "55", "m", "$ 1,35", "$ 74,25"),
        ("Labour", "100", "m²", "$ 2,75", "$ 275,00"),
    ]


def test_total_rows_spanish():
    assert total_rows(TOTALS, "$", "es") == [
        ("Subtotal", "$ 641,75"),
        ("IVA (21 %)", "$ 134,77"),
        ("Total", "$ 776,52"),
    ]


def test_pdf_in_spanish(tmp_path):
    # Valid until: 4 Dec 2026 + 30 days = 3 Jan 2027 -> 03/01/2027
    path = write_quote_pdf(tmp_path / "q.pdf", DETAILS_ES, BOM, TOTALS, compress=False)
    for text in [
        "PRESUPUESTO",
        "Presupuesto N.º:",
        "Fecha:",
        "04/12/2026",
        "Válido hasta:",
        "03/01/2027",
        "Cliente",
        "Descripción",
        "Cant.",
        "Precio unit.",
        "unid.",
        "$ 76,50",
        r"IVA \(21 %\)",  # parentheses are escaped inside PDF strings
        "$ 776,52",
        (
            "Los precios no incluyen IVA; el IVA se suma en los totales. "
            "Este presupuesto es válido hasta el 03/01/2027."
        ),
        "Incluye zanjeo y tapado.",
    ]:
        assert has_text(path, text), text
    for english in ["QUOTE", "Valid until:", "2026-12-04", "$ 776.52"]:
        assert not has_text(path, english), english


def test_unknown_language_is_an_error():
    with pytest.raises(ValueError, match="'fr' is not available; use one of en, es"):
        replace(DETAILS, language="fr")
