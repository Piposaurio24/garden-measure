"""PDF quote: lay out a bill of materials and its totals as a one-document quote.

The text on the page comes from quote_rows and the format_* helpers, which are
plain functions tested against hand-written values. write_quote_pdf only
arranges that text on A4 pages.

Languages: "en" (English, the default) and "es" (Spanish). The language sets
the labels and how numbers and dates are written:
    en  $ 1,234.50   2026-12-04
    es  $ 1.234,50   04/12/2026
Item descriptions come from the price list as they are, so write them in the
customer's language there.

The header can carry the business's logo (PNG or JPG, scaled to fit
LOGO_MAX_WIDTH_MM x LOGO_MAX_HEIGHT_MM) and CUIT (checked, then written
XX-XXXXXXXX-X).

Text uses the PDF's built-in Helvetica font, which covers Latin-1: accents,
ñ, º and ² work; characters outside it (for example €) raise a ValueError.
"""

import io
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from fpdf import FPDF
from fpdf.errors import FPDFUnicodeEncodingException
from PIL import Image, UnidentifiedImageError

from prototype.messages import InputError
from prototype.quote.bom import BillOfMaterials, QuoteTotals
from prototype.quote.cuit import normalise_cuit

LOGO_MAX_WIDTH_MM = 50
LOGO_MAX_HEIGHT_MM = 20


@dataclass(frozen=True)
class QuoteLabels:
    """Every piece of fixed text on the quote, in one language."""

    title: str
    quote_number: str
    date: str
    valid_until: str
    recipient: str
    headings: tuple[str, str, str, str, str]  # description, qty, unit, price, total
    units: dict[str, str]  # price-list unit -> text on the quote
    subtotal: str
    tax: str  # {percent} is replaced by e.g. "21 %"
    total: str
    validity: str  # {date} is replaced by the valid-until date
    decimal_comma: bool  # True: 1.234,50; False: 1,234.50
    day_first: bool  # True: 04/12/2026; False: 2026-12-04


LABELS = {
    "en": QuoteLabels(
        title="QUOTE",
        quote_number="Quote no.",
        date="Date",
        valid_until="Valid until",
        recipient="For",
        headings=("Description", "Qty", "Unit", "Unit price", "Total"),
        units={"each": "each", "m": "m", "m2": "m²"},
        subtotal="Subtotal",
        tax="Tax ({percent})",
        total="Total",
        validity=(
            "Item prices exclude tax; tax is added in the totals. "
            "This quote is valid until {date}."
        ),
        decimal_comma=False,
        day_first=False,
    ),
    "es": QuoteLabels(
        title="PRESUPUESTO",
        quote_number="Presupuesto N.º",
        date="Fecha",
        valid_until="Válido hasta",
        recipient="Cliente",
        headings=("Descripción", "Cant.", "Unidad", "Precio unit.", "Total"),
        units={"each": "unid.", "m": "m", "m2": "m²"},
        subtotal="Subtotal",
        tax="IVA ({percent})",
        total="Total",
        validity=(
            "Los precios no incluyen IVA; el IVA se suma en los totales. "
            "Este presupuesto es válido hasta el {date}."
        ),
        decimal_comma=True,
        day_first=True,
    ),
}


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
    language: str = "en"  # a key of LABELS
    cuit: str | None = None  # business's CUIT; stored as XX-XXXXXXXX-X
    logo_path: Path | None = None  # PNG or JPG

    def __post_init__(self) -> None:
        _labels(self.language)  # fail early on an unknown language
        if self.cuit is not None:
            # frozen dataclass: store the checked, dashed form
            object.__setattr__(self, "cuit", normalise_cuit(self.cuit))

    @property
    def valid_until(self) -> date:
        return self.issue_date + timedelta(days=self.valid_days)


def format_money(amount: Decimal, currency: str, language: str = "en") -> str:
    """Amount with thousands separators and 2 decimals: "$ 1,234.50" / "$ 1.234,50"."""
    return f"{currency} {_localise(f'{amount:,.2f}', language)}"


def format_quantity(quantity: Decimal, language: str = "en") -> str:
    """Whole numbers without decimals ("9"), others with 2 ("100.25" / "100,25")."""
    if quantity == quantity.to_integral_value():
        return _localise(f"{quantity:,.0f}", language)
    return _localise(f"{quantity:,.2f}", language)


def format_percent(percent: Decimal, language: str = "en") -> str:
    """21 -> "21 %", 10.5 -> "10.5 %" ("10,5 %" in Spanish)."""
    text = f"{percent:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"{_localise(text, language)} %"


def format_fixed(value: float, decimals: int, language: str = "en") -> str:
    """A plain number with fixed decimals, no thousands separators:
    64.00 in English, 64,00 in Spanish."""
    return _localise(f"{value:.{decimals}f}", language)


def format_date(day: date, language: str = "en") -> str:
    """2026-12-04 in English; 04/12/2026 (day/month/year) in Spanish."""
    return day.strftime("%d/%m/%Y") if _labels(language).day_first else day.isoformat()


def unit_label(unit: str, language: str = "en") -> str:
    """A price-list unit as written on the quote: "m2" -> "m²"; "each" -> "unid." in Spanish."""
    return _labels(language).units[unit]


def quote_rows(
    bom: BillOfMaterials, currency: str, language: str = "en"
) -> list[tuple[str, ...]]:
    """The item table as text: one row per line, in the order of the headings."""
    return [
        (
            line.item.description,
            format_quantity(line.quantity, language),
            unit_label(line.item.unit, language),
            format_money(line.item.unit_price, currency, language),
            format_money(line.total, currency, language),
        )
        for line in bom.lines
    ]


def total_labels(totals: QuoteTotals, language: str = "en") -> tuple[str, str, str]:
    """Labels for the subtotal, tax and total lines, e.g. "IVA (21 %)" in Spanish."""
    labels = _labels(language)
    percent = format_percent(totals.tax_percent, language)
    return labels.subtotal, labels.tax.format(percent=percent), labels.total


def total_rows(
    totals: QuoteTotals, currency: str, language: str = "en"
) -> list[tuple[str, str]]:
    """Subtotal, tax and total as (label, amount) text."""
    amounts = (totals.subtotal, totals.tax, totals.total)
    return [
        (label, format_money(amount, currency, language))
        for label, amount in zip(total_labels(totals, language), amounts, strict=True)
    ]


def write_quote_pdf(
    path: str | Path,
    details: QuoteDetails,
    bom: BillOfMaterials,
    totals: QuoteTotals,
    *,
    plan_svg: str | None = None,
    compress: bool = True,
) -> Path:
    """Write the quote as an A4 PDF at path and return the path.

    plan_svg: the design drawn as an SVG (export.svg_plan.plan_svg); if given,
    it goes on a page of its own after the quote, scaled to fit the page.
    compress=False leaves the page text readable in the file, for tests.
    """
    labels = _labels(details.language)
    pdf = FPDF(format="A4")
    pdf.set_compression(compress)
    pdf.set_title(f"{labels.title.capitalize()} {details.quote_number}")
    pdf.set_author(details.business_name)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.epw  # usable page width, mm

    try:
        _header(pdf, details, labels, width)
        _items(pdf, bom, details, labels, width)
        _totals(pdf, totals, details, width)
        _footer(pdf, details, labels, width)
        if plan_svg is not None:
            pdf.add_page()
            pdf.image(
                io.BytesIO(plan_svg.encode("utf-8")),
                x=pdf.l_margin,
                y=pdf.t_margin,
                w=width,
                h=pdf.eph,
                keep_aspect_ratio=True,
            )
    except FPDFUnicodeEncodingException as error:
        raise InputError("font_character", detail=str(error)) from None

    path = Path(path)
    pdf.output(str(path))
    return path


def logo_size_mm(width_px: int, height_px: int) -> tuple[float, float]:
    """Width and height in mm for a logo of this many pixels: as large as fits in
    LOGO_MAX_WIDTH_MM x LOGO_MAX_HEIGHT_MM without changing its shape."""
    if width_px <= 0 or height_px <= 0:
        raise InputError("logo_no_size", width=width_px, height=height_px)
    scale = min(LOGO_MAX_WIDTH_MM / width_px, LOGO_MAX_HEIGHT_MM / height_px)
    return width_px * scale, height_px * scale


def _logo_pixels(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as image:
            if image.format not in ("PNG", "JPEG"):
                raise InputError("logo_format", path=path, image_format=image.format)
            return image.size
    except FileNotFoundError:
        raise InputError("logo_not_found", path=path) from None
    except UnidentifiedImageError:
        raise InputError("logo_not_image", path=path) from None


def _labels(language: str) -> QuoteLabels:
    try:
        return LABELS[language]
    except KeyError:
        raise InputError(
            "quote_language", language=language, options=", ".join(LABELS)
        ) from None


def _localise(number_text: str, language: str) -> str:
    """Turn "1,234.50" into "1.234,50" for languages that use a decimal comma."""
    if not _labels(language).decimal_comma:
        return number_text
    return number_text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _header(
    pdf: FPDF, details: QuoteDetails, labels: QuoteLabels, width: float
) -> None:
    left = pdf.l_margin
    half = width / 2
    top = pdf.get_y()

    # Left column: logo, business name, CUIT
    if details.logo_path is not None:
        logo_w, logo_h = logo_size_mm(*_logo_pixels(details.logo_path))
        pdf.image(str(details.logo_path), x=left, y=top, w=logo_w, h=logo_h)
        pdf.set_y(top + logo_h + 2)
    pdf.set_font("Helvetica", style="B", size=18 if details.logo_path is None else 14)
    pdf.cell(half, 10 if details.logo_path is None else 7, details.business_name)
    pdf.ln()
    if details.cuit is not None:
        pdf.set_font("Helvetica", size=10)
        pdf.cell(half, 5, f"CUIT: {details.cuit}")
        pdf.ln()
    left_bottom = pdf.get_y()

    # Right column: title, quote number and dates
    pdf.set_xy(left + half, top)
    pdf.set_font("Helvetica", style="B", size=18)
    pdf.cell(half, 10, labels.title, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    facts = [
        (labels.quote_number, details.quote_number),
        (labels.date, format_date(details.issue_date, details.language)),
        (labels.valid_until, format_date(details.valid_until, details.language)),
    ]
    for label, value in facts:
        pdf.set_x(left + half)
        pdf.cell(half - 30, 5, f"{label}:", align="R")
        pdf.cell(30, 5, value, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(max(left_bottom, pdf.get_y()) + 4)
    pdf.set_font("Helvetica", style="B", size=10)
    pdf.cell(width, 5, labels.recipient, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(width, 5, f"{details.customer_name}\n{details.site_address}")
    pdf.ln(6)


def _items(
    pdf: FPDF,
    bom: BillOfMaterials,
    details: QuoteDetails,
    labels: QuoteLabels,
    width: float,
) -> None:
    pdf.set_font("Helvetica", size=10)
    with pdf.table(
        width=width,
        col_widths=(46, 10, 10, 17, 17),
        text_align=("LEFT", "RIGHT", "CENTER", "RIGHT", "RIGHT"),
        line_height=6,
        first_row_as_headings=True,
    ) as table:
        table.row(labels.headings)
        for row in quote_rows(bom, details.currency, details.language):
            table.row(row)
    pdf.ln(4)


def _totals(
    pdf: FPDF, totals: QuoteTotals, details: QuoteDetails, width: float
) -> None:
    rows = total_rows(totals, details.currency, details.language)
    for i, (label, amount) in enumerate(rows):
        is_total = i == len(rows) - 1
        pdf.set_font(
            "Helvetica", style="B" if is_total else "", size=11 if is_total else 10
        )
        pdf.cell(width - 40, 7, label, align="R")
        pdf.cell(40, 7, amount, align="R", new_x="LMARGIN", new_y="NEXT")


def _footer(
    pdf: FPDF, details: QuoteDetails, labels: QuoteLabels, width: float
) -> None:
    pdf.ln(8)
    pdf.set_font("Helvetica", size=9)
    validity = labels.validity.format(
        date=format_date(details.valid_until, details.language)
    )
    for line in [validity, *details.notes]:
        pdf.multi_cell(width, 5, line, new_x="LMARGIN", new_y="NEXT")
