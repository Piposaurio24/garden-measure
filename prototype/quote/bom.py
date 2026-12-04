"""Bill of materials: turn an irrigation design into priced line items and totals.

Takes results from geometry (area in m²) and irrigation (zones, pipe length in m)
as input; it does not recompute them. Money is Decimal, rounded to the cent
(half up) on each line, in the price list's currency.

Quantities:
    heads       one per placed head, all of one head model
    valves      one per zone
    controller  one for the whole system
    pipe        pipe length plus a waste allowance, rounded up to whole metres
    labour      optional, per m² of watered area, to the hundredth of a m²
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from prototype.irrigation.zones import Zone
from prototype.quote.price_list import PriceItem, PriceList

CENT = Decimal("0.01")
DEFAULT_PIPE_WASTE_PERCENT = 10


@dataclass(frozen=True)
class Materials:
    """Which price-list item fills each role in the design, by code."""

    head_code: str
    valve_code: str
    controller_code: str
    pipe_code: str
    labour_code: str | None = None  # priced per m²; None leaves labour off the quote


@dataclass(frozen=True)
class BomLine:
    item: PriceItem
    quantity: Decimal  # in the item's unit

    @property
    def total(self) -> Decimal:
        """quantity x unit price, rounded to the cent, excluding tax."""
        return (self.quantity * self.item.unit_price).quantize(CENT, ROUND_HALF_UP)


@dataclass(frozen=True)
class BillOfMaterials:
    lines: tuple[BomLine, ...]

    @property
    def subtotal(self) -> Decimal:
        """Sum of line totals, excluding tax."""
        return sum((line.total for line in self.lines), Decimal(0))


@dataclass(frozen=True)
class QuoteTotals:
    subtotal: Decimal
    tax_percent: Decimal
    tax: Decimal
    total: Decimal


def build_bom(
    price_list: PriceList,
    materials: Materials,
    *,
    zones: Sequence[Zone],
    pipe_length_m: float,
    area_m2: float,
    pipe_waste_percent: float = DEFAULT_PIPE_WASTE_PERCENT,
) -> BillOfMaterials:
    """Price an irrigation design.

    zones: from prototype.irrigation.zones.split_into_zones.
    pipe_length_m: total pipe run in metres, before waste.
    area_m2: watered area in m², from prototype.geometry; used for labour only.
    pipe_waste_percent: extra pipe for offcuts and bends, as a percentage.
    """
    if not zones:
        raise ValueError("The design has no zones, so there is nothing to quote.")
    if pipe_length_m < 0 or area_m2 < 0 or pipe_waste_percent < 0:
        raise ValueError("Pipe length, area and pipe waste cannot be negative.")

    head_count = sum(len(zone.heads) for zone in zones)
    pipe_m = (
        _decimal(pipe_length_m) * (1 + _decimal(pipe_waste_percent) / 100)
    ).quantize(Decimal(1), ROUND_CEILING)

    lines = [
        _line(price_list, materials.head_code, "each", Decimal(head_count)),
        _line(price_list, materials.valve_code, "each", Decimal(len(zones))),
        _line(price_list, materials.controller_code, "each", Decimal(1)),
        _line(price_list, materials.pipe_code, "m", pipe_m),
    ]
    if materials.labour_code is not None:
        area = _decimal(area_m2).quantize(CENT, ROUND_HALF_UP)
        lines.append(_line(price_list, materials.labour_code, "m2", area))
    return BillOfMaterials(tuple(lines))


def quote_totals(bom: BillOfMaterials, tax_percent: float) -> QuoteTotals:
    """Subtotal, tax at tax_percent (e.g. 21 for 21 %) rounded to the cent, and total."""
    if tax_percent < 0:
        raise ValueError(f"Tax cannot be negative, got {tax_percent} %.")
    rate = _decimal(tax_percent)
    subtotal = bom.subtotal
    tax = (subtotal * rate / 100).quantize(CENT, ROUND_HALF_UP)
    return QuoteTotals(subtotal, rate, tax, subtotal + tax)


def _line(price_list: PriceList, code: str, unit: str, quantity: Decimal) -> BomLine:
    item = price_list[code]
    if item.unit != unit:
        raise ValueError(
            f"Item '{code}' is priced per {item.unit}, but this role needs "
            f"a price per {unit}."
        )
    return BomLine(item, quantity)


def _decimal(value: float) -> Decimal:
    # Via str, so 1.1 becomes Decimal("1.1") rather than 1.100000000000000088...
    return Decimal(str(value))
