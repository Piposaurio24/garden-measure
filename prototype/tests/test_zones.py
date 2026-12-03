"""Hand-verified cases for prototype.irrigation.zones.

Uses the 10 m x 10 m layout from test_heads.py (radius-5 m head, 10 L/min full
circle). In row-by-row order the head flows are:
    row 0: 2.5, 5, 2.5
    row 1: 5,  10, 5
    row 2: 2.5, 5, 2.5      (total 40 L/min)
"""

import pytest

from prototype.irrigation.heads import HeadType, PlacedHead, layout_rectangle
from prototype.irrigation.zones import bucket_test_flow_lpm, split_into_zones

HEAD = HeadType(name="example", radius_m=5, full_circle_flow_lpm=10, required_kpa=200)
GRID_10X10 = layout_rectangle(width_m=10, length_m=10, head=HEAD).heads


def test_bucket_test():
    # 10 L bucket fills in 20 s: 10 / 20 = 0.5 L/s * 60 = 30 L/min
    assert bucket_test_flow_lpm(litres=10, seconds=20) == pytest.approx(30)


def test_split_into_zones_at_20_lpm():
    # Fill each zone in order until the next head would exceed 20 L/min:
    #   zone 1: 2.5 + 5 + 2.5 + 5 = 15   (+10 would make 25 > 20)
    #   zone 2: 10 + 5 + 2.5   = 17.5    (+5 would make 22.5 > 20)
    #   zone 3: 5 + 2.5        = 7.5
    zones = split_into_zones(GRID_10X10, max_flow_lpm=20)
    assert [len(z.heads) for z in zones] == [4, 3, 2]
    assert [z.flow_lpm for z in zones] == pytest.approx([15, 17.5, 7.5])


def test_everything_fits_in_one_zone():
    zones = split_into_zones(GRID_10X10, max_flow_lpm=40)
    assert len(zones) == 1
    assert zones[0].flow_lpm == pytest.approx(40)


def test_zone_needs_the_highest_head_pressure():
    # Two head types in one zone: the zone needs the higher of 200 and 250 kPa
    low = PlacedHead(x_m=0, y_m=0, arc_deg=360, flow_lpm=10, required_kpa=200)
    high = PlacedHead(x_m=5, y_m=0, arc_deg=360, flow_lpm=10, required_kpa=250)
    zones = split_into_zones([low, high], max_flow_lpm=30)
    assert zones[0].required_kpa == 250


def test_head_bigger_than_supply_is_an_error():
    # A 10 L/min head can never run on an 8 L/min supply
    with pytest.raises(ValueError, match="10.0 L/min"):
        split_into_zones(GRID_10X10, max_flow_lpm=8)


def test_bucket_test_rejects_zero_time():
    with pytest.raises(ValueError):
        bucket_test_flow_lpm(litres=10, seconds=0)
