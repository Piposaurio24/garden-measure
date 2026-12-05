"""Hand-verified cases for prototype.irrigation.heads.

Example head type used throughout (generic, not a real product):
    radius 5 m, 10 L/min at full circle, needs 200 kPa.
With matched precipitation, flow scales with arc:
    360 deg -> 10 L/min, 180 deg -> 5 L/min, 90 deg -> 2.5 L/min.
"""

import pytest

from prototype.irrigation.heads import (
    HeadType,
    largest_gap_m,
    layout_polygon,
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


# --- lawns of any shape ---

L_SHAPE = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]


def flatten(rows):
    """[(x, y, arc), ...] as one list, which pytest.approx can compare."""
    return [value for row in rows for value in row]


def flat(layout):
    return flatten((h.x_m, h.y_m, h.arc_deg) for h in layout.heads)


def test_layout_l_shaped_lawn():
    # The example garden's L, 5 m heads (worked side by side, A to F):
    #   corners: inside angle 90 everywhere, 270 at D (4, 4), the inner corner
    #   AB 10 m: ceil(10/5) = 2 steps -> 1 head at (5, 0)
    #   BC 4 m: 1 step, no head between    CD 6 m: 2 steps -> (7, 4)
    #   DE 6 m: 2 steps -> (4, 7)           EF 4 m: none   FA 10 m: (0, 5)
    # Grid along AB (the first longest side), extent 10 x 10 -> 3 x 3 at 5 m;
    # its only point not on the edge, (5, 5), is in the notch, outside the L.
    # No gaps: the furthest any point is from a head is under 5 / sqrt(2) m.
    # Flow: 5 corners x 2.5 + 270 deg (7.5) + 4 edges x 5 = 40 L/min.
    layout = layout_polygon(L_SHAPE, HEAD)
    assert flat(layout) == pytest.approx(flatten([
        (0, 0, 90), (5, 0, 180), (10, 0, 90),
        (4, 4, 270), (7, 4, 180), (10, 4, 90),
        (0, 5, 180),
        (4, 7, 180),
        (0, 10, 90), (4, 10, 90),
    ]))  # fmt: skip
    assert layout.total_flow_lpm == pytest.approx(40)
    assert layout.heads[3].flow_lpm == pytest.approx(7.5)  # 10 x 270 / 360
    assert layout.spacing_m == pytest.approx(5)
    assert layout.row_spacing_m == pytest.approx(5)


@pytest.mark.parametrize(("width", "length"), [(10, 5), (12, 5), (10, 10), (20, 20)])
def test_rectangle_by_corners_matches_layout_rectangle(width, length):
    # Same edge steps and the same grid, so the same heads in the same order;
    # layout_rectangle's results are checked by hand above.
    corners = [(0, 0), (width, 0), (width, length), (0, length)]
    by_corners = layout_polygon(corners, HEAD)
    expected = layout_rectangle(width, length, HEAD)
    assert flat(by_corners) == pytest.approx(flat(expected))
    assert by_corners.precipitation_mm_per_h == pytest.approx(
        expected.precipitation_mm_per_h
    )


def test_rotated_rectangle():
    # The 10 x 5 lawn of test_layout_10_by_5_lawn turned 30 deg about (0, 0):
    # (x, y) -> (x cos30 - y sin30, x sin30 + y cos30), cos30 = 0.8660, sin30 = 0.5.
    # Its heads turn with it: 4 corners at 90, 2 mid-edge at 180, 20 L/min.
    c, s = 3**0.5 / 2, 0.5

    def turn(x, y):
        return (x * c - y * s, x * s + y * c)

    corners = [turn(0, 0), turn(10, 0), turn(10, 5), turn(0, 5)]
    layout = layout_polygon(corners, HEAD)
    expected = [
        (*turn(0, 0), 90), (*turn(5, 0), 180), (*turn(10, 0), 90),
        (*turn(0, 5), 90), (*turn(5, 5), 180), (*turn(10, 5), 90),
    ]  # fmt: skip
    assert flat(layout) == pytest.approx(flatten(expected))
    assert layout.total_flow_lpm == pytest.approx(20)


def test_triangle_gets_a_head_in_its_gap():
    # Right triangle with 10 m legs, 5 m heads.
    # Edge: corners at 90 (0, 0), 45 (10, 0), 45 (0, 10); legs 2 steps each ->
    #   (5, 0), (0, 5); hypotenuse 14.14 m, 3 steps -> (6.67, 3.33), (3.33, 6.67).
    # Grid along the hypotenuse: no grid point is both inside and 1.77 m (half
    #   the smaller spacing, 3.54 / 2) from the edge.
    # Gap: along x = y, (3, 3) is 3.61 m from its nearest heads (5, 0) and
    #   (0, 5), over the 5 / sqrt(2) = 3.54 m limit, and the worst of the points
    #   checked every 0.5 m, so a full circle goes there; after that no point
    #   is further than 3.54 m from a head.
    # Flow: 2.5 + 2 x 1.25 + 4 x 5 + 10 = 35 L/min.
    triangle = [(0, 0), (10, 0), (0, 10)]
    layout = layout_polygon(triangle, HEAD)
    by_arc = sorted((h.arc_deg, round(h.x_m, 2), round(h.y_m, 2)) for h in layout.heads)
    assert by_arc == [
        (45, 0, 10), (45, 10, 0), (90, 0, 0),
        (180, 0, 5), (180, 3.33, 6.67), (180, 5, 0), (180, 6.67, 3.33),
        (360, 3, 3),
    ]  # fmt: skip
    assert layout.total_flow_lpm == pytest.approx(35)
    heads = [(h.x_m, h.y_m) for h in layout.heads]
    assert largest_gap_m(triangle, heads, 0.1) <= 5 / 2**0.5


def test_largest_gap():
    # 2 m square, one head at corner (0, 0), points checked every 1 m:
    # the far corner (2, 2) is sqrt(8) = 2.83 m away
    square = [(0, 0), (2, 0), (2, 2), (0, 2)]
    assert largest_gap_m(square, [(0, 0)], 1) == pytest.approx(8**0.5)


def test_layout_polygon_rejects_a_crossed_shape():
    with pytest.raises(ValueError, match="cross"):
        layout_polygon([(0, 0), (4, 4), (4, 0), (0, 2)], HEAD)


def test_head_type_rejects_bad_values():
    with pytest.raises(ValueError):
        HeadType(name="bad", radius_m=0, full_circle_flow_lpm=10, required_kpa=200)
    with pytest.raises(ValueError):
        HEAD.flow_lpm(0)
