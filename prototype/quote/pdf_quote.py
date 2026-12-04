"""PDF quote: lay out a bill of materials and its totals as a one-document quote.

The text on the page comes from quote_rows and the format_* helpers, which are
plain functions tested against hand-written values. write_quote_pdf only
arranges that text on A4 pages.

Text uses the PDF's built-in Helvetica font, which covers Latin-1: accents,
ñ and ² work; characters outside it (for example €) raise a ValueError.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from fpdf import FPDF
from fpdf.errors import FPDFUnicodeEncodingException

from prototype.quote.bom import BillOfMaterials, QuoteTotals

UNIT_LABELS = {"each": "each", "m": "m", "m2": "m²"}
TABLE_HEADINGS = ("Description", "Qty", "Unit", "Unit price", "Total")


@dataclass(frozen=True)
class QuoteDetails:
    """Who the quote is from and for. Shown in the header and footer."""

    business_name: str
    customer_name: str
    site_address: str
    quote_number: str
    issue_date: date
    valid_days: int = 30
    currency: str = "$"  # put before every amount, e.g. "$" or "ARS"
    notes: Sequence[str] = field(default_factory=tuple)

    @property
    def valid_until(self) -> date:
        return self.issue_date + timedelta(days=self.valid_days)


def format_money(amount: Decimal, currency: str) -> str:
    """Amount with thousands separators and 2 decimals, e.g. "$ 1,234.50"."""
    return f"{currency} {amount:,.2f}"


def format_quantity(quantity: Decimal) -> str:
    """Whole numbers without decimals ("9"), others with 2 ("100.25")."""
    if quantity == quantity.to_integral_value():
        return f"{quantity:,.0f}"
    return f"{quantity:,.2f}"


def format_percent(percent: Decimal) -> str:
    """21 -> "21 %", 10.5 -> "10.5 %"."""
    text = f"{percent:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"{text} %"


def quote_rows(bom: BillOfMaterials, currency: str) -> list[tuple[str, ...]]:
    """The item table as text: one row per line, in TABLE_HEADINGS order."""
    return [
        (
            line.item.description,
            format_quantity(line.quantity),
            UNIT_LABELS[line.item.unit],
            format_money(line.item.unit_price, currency),
            format_money(line.total, currency),
        )
        for line in bom.lines
    ]


def total_rows(totals: QuoteTotals, currency: str) -> list[tuple[str, str]]:
    """Subtotal, tax and total as (label, amount) text."""
    return [
        ("Subtotal", format_money(totals.subtotal, currency)),
        (
            f"Tax ({format_percent(totals.tax_percent)})",
            format_money(totals.tax, currency),
        ),
        ("Total", format_money(totals.total, currency)),
    ]


def write_quote_pdf(
    path: str | Path,
    details: QuoteDetails,
    bom: BillOfMaterials,
    totals: QuoteTotals,
    *,
    compress: bool = True,
) -> Path:
    """Write the quote as an A4 PDF at path and return the path.

    compress=False leaves the page text readable in the file, for tests.
    """
    pdf = FPDF(format="A4")
    pdf.set_compression(compress)
    pdf.set_title(f"Quote {details.quote_number}")
    pdf.set_author(details.business_name)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.epw  # usable page width, mm

    try:
        _header(pdf, details, width)
        _items(pdf, bom, details.currency, width)
        _totals(pdf, totals, details.currency, width)
        _footer(pdf, details, width)
    except FPDFUnicodeEncodingException as error:
        raise ValueError(
            f"The quote contains a character the PDF font cannot show: {error}"
        ) from None

    path = Path(path)
    pdf.output(str(path))
    return path


def _header(pdf: FPDF, details: QuoteDetails, width: float) -> None:
    pdf.set_font("Helvetica", style="B", size=18)
    pdf.cell(width / 2, 10, details.business_name)
    pdf.cell(width / 2, 10, "QUOTE", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", size=10)
    facts = [
        ("Quote no.", details.quote_number),
        ("Date", details.issue_date.isoformat()),
        ("Valid until", details.valid_until.isoformat()),
    ]
    for label, value in facts:
        pdf.cell(width - 30, 5, f"{label}:", align="R")
        pdf.cell(30, 5, value, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font("Helvetica", style="B", size=10)
    pdf.cell(width, 5, "For", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(width, 5, f"{details.customer_name}\n{details.site_address}")
    pdf.ln(6)


def _items(pdf: FPDF, bom: BillOfMaterials, currency: str, width: float) -> None:
    pdf.set_font("Helvetica", size=10)
    with pdf.table(
        width=width,
        col_widths=(46, 10, 10, 17, 17),
        text_align=("LEFT", "RIGHT", "CENTER", "RIGHT", "RIGHT"),
        line_height=6,
        first_row_as_headings=True,
    ) as table:
        table.row(TABLE_HEADINGS)
        for row in quote_rows(bom, currency):
            table.row(row)
    pdf.ln(4)


def _totals(pdf: FPDF, totals: QuoteTotals, currency: str, width: float) -> None:
    rows = total_rows(totals, currency)
    for i, (label, amount) in enumerate(rows):
        is_total = i == len(rows) - 1
        pdf.set_font(
            "Helvetica", style="B" if is_total else "", size=11 if is_total else 10
        )
        pdf.cell(width - 40, 7, label, align="R")
        pdf.cell(40, 7, amount, align="R", new_x="LMARGIN", new_y="NEXT")


def _footer(pdf: FPDF, details: QuoteDetails, width: float) -> None:
    pdf.ln(8)
    pdf.set_font("Helvetica", size=9)
    validity = (
        "Item prices exclude tax; tax is added in the totals. This quote is "
        f"valid until {details.valid_until.isoformat()}."
    )
    lines = [validity, *details.notes]
    for line in lines:
        pdf.multi_cell(width, 5, line, new_x="LMARGIN", new_y="NEXT")
