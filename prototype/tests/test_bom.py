"""Hand-worked cases for prototype.quote.bom.

Design used throughout: the 10 m x 10 m lawn from test_zones.py (radius-5 m
head, 10 L/min full circle), split at 20 L/min into 3 zones of 4, 3 and 2
heads: 9 heads in all.

Prices (from the PRICES table below, same as data/price-lists/example-prices.csv):
    head 8.50 each, valve 32.00 each, controller 120.00 each,
    pipe 1.35 per m, labour 2.75 per m²
"""

from decimal import Decimal

import pytest

from prototype.irrigation.heads import HeadType, layout_rectangle
from prototype.irrigation.zones import split_into_zones
from prototype.quote.bom import Materials, build_bom, quote_totals
from prototype.quote.price_list import PriceItem, PriceList

PRICES = PriceList(
    [
        PriceItem("HEAD", "Spray head", "each", Decimal("8.50")),
        PriceItem("VALVE", "Valve", "each", Decimal("32.00")),
        PriceItem("CTRL", "Controller", "each", Decimal("120.00")),
        PriceItem("PIPE", "PE pipe", "m", Decimal("1.35")),
        PriceItem("LABOUR", "Labour", "m2", Decimal("2.75")),
    ]
)
MATERIALS = Materials("HEAD", "VALVE", "CTRL", "PIPE", labour_code="LABOUR")
HEAD = HeadType(name="example", radius_m=5, full_circle_flow_lpm=10, required_kpa=200)
ZONES = split_into_zones(layout_rectangle(10, 10, HEAD).heads, max_flow_lpm=20)


def quantities(bom):
    return {line.item.code: line.quantity for line in bom.lines}


def test_full_quote_for_10_by_10_lawn():
    # 50 m of pipe + 10 % waste = 55 m; area 100 m²
    #   heads       9 x   8.50 =  76.50
    #   valves      3 x  32.00 =  96.00
    #   controller  1 x 120.00 = 120.00
    #   pipe       55 x   1.35 =  74.25
    #   labour    100 x   2.75 = 275.00
    #   subtotal                 641.75
    #   tax 21 %: 641.75 x 0.21 = 134.7675 -> 134.77
    #   total: 641.75 + 134.77 = 776.52
    bom = build_bom(PRICES, MATERIALS, zones=ZONES, pipe_length_m=50, area_m2=100)
    assert quantities(bom) == {
        "HEAD": 9,
        "VALVE": 3,
        "CTRL": 1,
        "PIPE": 55,
        "LABOUR": 100,
    }
    assert [line.total for line in bom.lines] == [
        Decimal("76.50"),
        Decimal("96.00"),
        Decimal("120.00"),
        Decimal("74.25"),
        Decimal("275.00"),
    ]
    totals = quote_totals(bom, tax_percent=21)
    assert totals.subtotal == Decimal("641.75")
    assert totals.tax == Decimal("134.77")
    assert totals.total == Decimal("776.52")


def test_pipe_with_waste_rounds_up_to_whole_metres():
    # 50.1 m x 1.10 = 55.11 m -> 56 m
    bom = build_bom(PRICES, MATERIALS, zones=ZONES, pipe_length_m=50.1, area_m2=100)
    assert quantities(bom)["PIPE"] == 56


def test_exact_metre_after_waste_is_not_rounded_up():
    # 50 x 1.1 is 55.000000000000007 in floating point; it must stay 55 m, not 56
    bom = build_bom(PRICES, MATERIALS, zones=ZONES, pipe_length_m=50, area_m2=100)
    assert quantities(bom)["PIPE"] == 55


def test_no_waste():
    bom = build_bom(
        PRICES,
        MATERIALS,
        zones=ZONES,
        pipe_length_m=50,
        area_m2=100,
        pipe_waste_percent=0,
    )
    assert quantities(bom)["PIPE"] == 50


def test_labour_area_and_line_total_round_half_up():
    # area 10.005 m² -> 10.01 m²; 10.01 x 2.75 = 27.5275 -> 27.53
    bom = build_bom(PRICES, MATERIALS, zones=ZONES, pipe_length_m=0, area_m2=10.005)
    labour = bom.lines[-1]
    assert labour.quantity == Decimal("10.01")
    assert labour.total == Decimal("27.53")


def test_labour_is_optional():
    materials = Materials("HEAD", "VALVE", "CTRL", "PIPE")
    bom = build_bom(PRICES, materials, zones=ZONES, pipe_length_m=50, area_m2=100)
    assert "LABOUR" not in quantities(bom)
    # 641.75 - 275.00 labour = 366.75
    assert bom.subtotal == Decimal("366.75")


def test_tax_rounds_half_up():
    # 0.50 x 21 % = 0.105 -> 0.11 (half up, not half to even, which would give 0.10)
    prices = PriceList(
        [
            PriceItem("HEAD", "h", "each", Decimal(0)),
            PriceItem("VALVE", "v", "each", Decimal(0)),
            PriceItem("CTRL", "c", "each", Decimal("0.50")),
            PriceItem("PIPE", "p", "m", Decimal(0)),
        ]
    )
    materials = Materials("HEAD", "VALVE", "CTRL", "PIPE")
    bom = build_bom(prices, materials, zones=ZONES, pipe_length_m=0, area_m2=0)
    totals = quote_totals(bom, tax_percent=21)
    assert totals.tax == Decimal("0.11")
    assert totals.total == Decimal("0.61")


def test_no_tax():
    bom = build_bom(PRICES, MATERIALS, zones=ZONES, pipe_length_m=50, area_m2=100)
    totals = quote_totals(bom, tax_percent=0)
    assert totals.tax == 0
    assert totals.total == Decimal("641.75")


def test_item_with_wrong_unit_is_an_error():
    # Pipe priced per metre cannot fill the head role, which is counted per head
    materials = Materials("PIPE", "VALVE", "CTRL", "PIPE")
    with pytest.raises(ValueError, match="per m.*per each"):
        build_bom(PRICES, materials, zones=ZONES, pipe_length_m=50, area_m2=100)


def test_unknown_code_is_an_error():
    materials = Materials("NOPE", "VALVE", "CTRL", "PIPE")
    with pytest.raises(KeyError, match="NOPE"):
        build_bom(PRICES, materials, zones=ZONES, pipe_length_m=50, area_m2=100)


def test_no_zones_is_an_error():
    with pytest.raises(ValueError, match="no zones"):
        build_bom(PRICES, MATERIALS, zones=[], pipe_length_m=50, area_m2=100)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"pipe_length_m": -1, "area_m2": 100},
        {"pipe_length_m": 50, "area_m2": -1},
        {"pipe_length_m": 50, "area_m2": 100, "pipe_waste_percent": -5},
    ],
)
def test_negative_inputs_are_errors(kwargs):
    with pytest.raises(ValueError, match="negative"):
        build_bom(PRICES, MATERIALS, zones=ZONES, **kwargs)


def test_negative_tax_is_an_error():
    bom = build_bom(PRICES, MATERIALS, zones=ZONES, pipe_length_m=50, area_m2=100)
    with pytest.raises(ValueError):
        quote_totals(bom, tax_percent=-1)
