"""Hand-verified cases for prototype.irrigation.heads.

Example head type used throughout (generic, not a real product):
    radius 5 m, 10 L/min at full circle, needs 200 kPa.
With matched precipitation, flow scales with arc:
    360 deg -> 10 L/min, 180 deg -> 5 L/min, 90 deg -> 2.5 L/min.
"""

import pytest

from prototype.irrigation.heads import (
    HeadType,
    layout_rectangle,
    precipitation_rate_mm_per_h,
    run_time_minutes,
)

HEAD = HeadType(name="example", radius_m=5, full_circle_flow_lpm=10, required_kpa=200)


def test_flow_scales_with_arc():
    assert HEAD.flow_lpm(360) == pytest.approx(10)
    assert HEAD.flow_lpm(180) == pytest.approx(5)
    assert HEAD.flow_lpm(90) == pytest.approx(2.5)


def test_precipitation_rate_full_circle():
    # PR = 60 * Q * (360 / arc) / (spacing x spacing)
    #    = 60 * 10 * 1 / (5 * 5) = 600 / 25 = 24 mm/h
    assert precipitation_rate_mm_per_h(
        flow_lpm=10, arc_deg=360, spacing_m=5, row_spacing_m=5
    ) == pytest.approx(24)


def test_matched_heads_give_same_rate():
    # Half circle at 5 L/min: 60 * 5 * 2 / 25 = 24 mm/h
    # Quarter circle at 2.5 L/min: 60 * 2.5 * 4 / 25 = 24 mm/h
    half = precipitation_rate_mm_per_h(
        flow_lpm=5, arc_deg=180, spacing_m=5, row_spacing_m=5
    )
    quarter = precipitation_rate_mm_per_h(
        flow_lpm=2.5, arc_deg=90, spacing_m=5, row_spacing_m=5
    )
    assert half == pytest.approx(24)
    assert quarter == pytest.approx(24)


def test_run_time():
    # 10 mm at 24 mm/h: 10 / 24 h = 0.41667 h = 25 minutes
    assert run_time_minutes(depth_mm=10, precipitation_mm_per_h=24) == pytest.approx(25)


def test_layout_10_by_5_lawn():
    # 10 m along x needs ceil(10 / 5) + 1 = 3 columns at 5 m spacing;
    # 5 m along y needs ceil(5 / 5) + 1 = 2 rows at 5 m spacing.
    # 6 heads: 4 corners (90 deg) + 2 mid-edge (180 deg).
    # Total flow 4 * 2.5 + 2 * 5 = 20 L/min.
    layout = layout_rectangle(width_m=10, length_m=5, head=HEAD)
    assert [(h.x_m, h.y_m) for h in layout.heads] == [
        (0, 0), (5, 0), (10, 0),
        (0, 5), (5, 5), (10, 5),
    ]  # fmt: skip
    assert [h.arc_deg for h in layout.heads] == [90, 180, 90, 90, 180, 90]
    assert layout.total_flow_lpm == pytest.approx(20)
    assert layout.precipitation_mm_per_h == pytest.approx(24)


def test_layout_with_origin_is_shifted():
    # Same 10 x 5 lawn with its corner at (2, 3): every head moves by (2, 3),
    # arcs and flows unchanged
    layout = layout_rectangle(width_m=10, length_m=5, head=HEAD, origin_m=(2, 3))
    assert [(h.x_m, h.y_m) for h in layout.heads] == [
        (2, 3), (7, 3), (12, 3),
        (2, 8), (7, 8), (12, 8),
    ]  # fmt: skip
    assert [h.arc_deg for h in layout.heads] == [90, 180, 90, 90, 180, 90]


def test_layout_10_by_10_has_one_full_circle():
    # 3 x 3 grid: 4 corners (90), 4 edges (180), 1 middle (360)
    # Flow 4 * 2.5 + 4 * 5 + 1 * 10 = 40 L/min
    layout = layout_rectangle(width_m=10, length_m=10, head=HEAD)
    arcs = [h.arc_deg for h in layout.heads]
    assert sorted(arcs) == [90] * 4 + [180] * 4 + [360]
    assert arcs[4] == 360  # the middle head, row-by-row order
    assert layout.total_flow_lpm == pytest.approx(40)


def test_layout_spacing_shrinks_to_fit():
    # 12 m won't divide into 5 m steps: ceil(12 / 5) + 1 = 4 columns,
    # spacing 12 / 3 = 4 m. Closer than the radius, so still head-to-head.
    # PR = 60 * 10 / (4 * 5) = 30 mm/h
    layout = layout_rectangle(width_m=12, length_m=5, head=HEAD)
    assert [h.x_m for h in layout.heads[:4]] == pytest.approx([0, 4, 8, 12])
    assert layout.spacing_m == pytest.approx(4)
    assert layout.row_spacing_m == pytest.approx(5)
    assert layout.precipitation_mm_per_h == pytest.approx(30)


def test_layout_rejects_zero_width():
    # A strip with no width can't be laid out on a grid
    with pytest.raises(ValueError):
        layout_rectangle(width_m=0, length_m=5, head=HEAD)


def test_head_type_rejects_bad_values():
    with pytest.raises(ValueError):
        HeadType(name="bad", radius_m=0, full_circle_flow_lpm=10, required_kpa=200)
    with pytest.raises(ValueError):
        HEAD.flow_lpm(0)
