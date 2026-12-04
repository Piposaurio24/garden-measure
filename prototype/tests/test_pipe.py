"""Hand-worked cases for prototype.irrigation.pipe.

Uses the 10 m x 10 m lawn from test_zones.py (radius-5 m heads on a 5 m grid),
split at 20 L/min into 3 zones. Head positions (x, y) in metres:
    zone 1: (0,0) (5,0) (10,0) (0,5)
    zone 2: (5,5) (10,5) (0,10)
    zone 3: (5,10) (10,10)
Water source at the (0, 0) corner.
"""

from math import sqrt

import pytest

from prototype.irrigation.heads import HeadType, PlacedHead, layout_rectangle
from prototype.irrigation.pipe import estimate_pipe, spanning_tree_length_m
from prototype.irrigation.zones import Zone, split_into_zones

HEAD = HeadType(name="example", radius_m=5, full_circle_flow_lpm=10, required_kpa=200)
ZONES = split_into_zones(layout_rectangle(10, 10, HEAD).heads, max_flow_lpm=20)


def test_zones_are_the_ones_worked_out_above():
    positions = [[(h.x_m, h.y_m) for h in z.heads] for z in ZONES]
    assert positions == [
        [(0, 0), (5, 0), (10, 0), (0, 5)],
        [(5, 5), (10, 5), (0, 10)],
        [(5, 10), (10, 10)],
    ]


def test_spanning_tree_of_a_square():
    # 4 corners of a 5 m square: 3 sides join them all, 3 x 5 = 15 m
    # (not 4 sides, and never a 7.07 m diagonal)
    assert spanning_tree_length_m([(0, 0), (5, 0), (5, 5), (0, 5)]) == pytest.approx(15)


def test_spanning_tree_ignores_order():
    # Heads listed zigzag: following the list would be 5 + 11.18 + 5 = 21.18 m,
    # the tree joins them along the line: 3 x 5 = 15 m
    assert spanning_tree_length_m([(0, 0), (10, 0), (5, 0), (15, 0)]) == pytest.approx(
        15
    )


def test_spanning_tree_of_one_point_is_zero():
    assert spanning_tree_length_m([(3, 4)]) == 0


def test_pipe_for_10_by_10_lawn():
    # Laterals:
    #   zone 1: (0,0)-(5,0)-(10,0) and (0,0)-(0,5): 5 + 5 + 5   = 15
    #   zone 2: (5,5)-(10,5) = 5, (0,10)-(5,5) = sqrt(50)       = 12.071
    #   zone 3: (5,10)-(10,10)                                  = 5
    # Supply from (0,0) to each zone's nearest head:
    #   zone 1: (0,0) itself                                    = 0
    #   zone 2: (5,5), sqrt(50) = 7.071 (nearer than (0,10) at 10)
    #   zone 3: (5,10), sqrt(125) = 11.180
    # Total: 15 + 12.071 + 5 + 0 + 7.071 + 11.180 = 50.322 m
    pipe = estimate_pipe(ZONES, source_xy_m=(0, 0))
    assert [z.lateral_m for z in pipe.zones] == pytest.approx([15, 5 + sqrt(50), 5])
    assert [z.supply_m for z in pipe.zones] == pytest.approx([0, sqrt(50), sqrt(125)])
    assert pipe.lateral_m == pytest.approx(25 + sqrt(50))
    assert pipe.supply_m == pytest.approx(sqrt(50) + sqrt(125))
    assert pipe.total_m == pytest.approx(50.322, abs=0.001)


def test_source_outside_the_lawn():
    # Tap 3 m out from the (0, 0) corner, at (0, -3). Nearest head per zone:
    #   zone 1 nearest (0,0): 3
    #   zone 2 nearest (5,5): sqrt(25 + 64) = 9.434
    #   zone 3 nearest (5,10): sqrt(25 + 169) = 13.928
    pipe = estimate_pipe(ZONES, source_xy_m=(0, -3))
    assert [z.supply_m for z in pipe.zones] == pytest.approx([3, sqrt(89), sqrt(194)])


def test_single_head_zone_needs_only_supply():
    head = PlacedHead(x_m=6, y_m=8, arc_deg=360, flow_lpm=10, required_kpa=200)
    pipe = estimate_pipe([Zone((head,))], source_xy_m=(0, 0))
    # 6-8-10 triangle: supply 10 m, no laterals
    assert pipe.zones[0].lateral_m == 0
    assert pipe.total_m == pytest.approx(10)


def test_empty_zone_is_an_error():
    with pytest.raises(ValueError, match="no heads"):
        estimate_pipe([Zone(())], source_xy_m=(0, 0))


def test_estimate_feeds_the_bill_of_materials():
    # 50.322 m x 1.10 waste = 55.354 m -> 56 m of pipe on the quote
    from prototype.quote.bom import build_bom
    from prototype.tests.test_bom import MATERIALS, PRICES

    pipe = estimate_pipe(ZONES, source_xy_m=(0, 0))
    bom = build_bom(
        PRICES, MATERIALS, zones=ZONES, pipe_length_m=pipe.total_m, area_m2=100
    )
    assert {line.item.code: line.quantity for line in bom.lines}["PIPE"] == 56
