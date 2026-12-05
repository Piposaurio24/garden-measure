"""Cases for prototype.export.svg_plan, checked by hand.

The plan used here is the 10 x 5 lawn of test_heads.test_layout_10_by_5_lawn:
6 heads, 20 L/min, split at 10 L/min into 2 zones of 3 heads (a row each),
with the tap at (0, 0).

Drawing scale: the plan area is 700 - 2 x 24 = 652 px wide and at most 600 px
tall. The points span 10 m x 5 m, so the scale is min(652/10, 600/5) =
65.2 px/m. The plan's top-left, x = 0 m and y = 5 m, is drawn at (24, 64): the
margin, and the margin plus the 40 px title strip.
"""

import xml.etree.ElementTree as ET

import pytest

from prototype.export.svg_plan import (
    ZONE_COLOURS,
    label_point,
    plan_frame,
    plan_svg,
    scale_bar_m,
    write_plan_svg,
)
from prototype.irrigation.heads import HeadType, layout_rectangle
from prototype.irrigation.pipe import estimate_pipe
from prototype.irrigation.zones import split_into_zones

SVG = "{http://www.w3.org/2000/svg}"
HEAD = HeadType(name="example", radius_m=5, full_circle_flow_lpm=10, required_kpa=200)
LAWN = [(0, 0), (10, 0), (10, 5), (0, 5)]
ZONES = split_into_zones(layout_rectangle(10, 5, HEAD).heads, max_flow_lpm=10)
PIPE = estimate_pipe(ZONES, (0, 0))


def make_plan(language="en", lawn_name="Front lawn"):
    return plan_svg(
        site_name="Example & Co garden",
        boundary_m=LAWN,
        lawns=[(lawn_name, LAWN)],
        zones=ZONES,
        zone_areas=[lawn_name] * len(ZONES),
        pipe=PIPE,
        source_m=(0, 0),
        language=language,
    )


def test_plan_frame_fits_the_tighter_side():
    # 10 x 4 m into 600 x 300 px: min(600/10, 300/4) = min(60, 75) = 60 px/m.
    # y flips: y = 4 (the top) is drawn at top_px, y = 0 at 20 + 4 x 60 = 260.
    frame = plan_frame([(0, 0), (10, 0), (10, 4), (0, 4)], 600, 300, 10, 20)
    assert frame.scale_px_per_m == pytest.approx(60)
    assert frame.to_px((0, 0)) == pytest.approx((10, 260))
    assert frame.to_px((10, 4)) == pytest.approx((610, 20))


def test_plan_frame_needs_some_size():
    with pytest.raises(ValueError):
        plan_frame([(1, 1), (1, 1)], 600, 300)


@pytest.mark.parametrize(
    ("width_m", "bar_m"),
    [(3, 1), (10.87, 2), (40, 10), (100, 20)],  # longest bar <= width / 4
)
def test_scale_bar(width_m, bar_m):
    assert scale_bar_m(width_m) == bar_m


def test_label_point():
    # Rectangle 10 x 5: points from (2.5, 2.5) to (7.5, 2.5) are all 2.5 m
    # from the edge; the middle one wins. L (the example garden): its extent's middle (5, 5)
    # is in the notch, outside; (2.5, 2.5) is 2.12 m from the inner corner
    # (4, 4) and 2.5 m from the outer sides, further in than any other grid
    # point (the long arm is only 4 m wide: 2 m at most).
    assert label_point(LAWN) == pytest.approx((5, 2.5))
    l_shape = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
    assert label_point(l_shape) == pytest.approx((2.5, 2.5))


def test_plan_is_valid_svg_with_every_head_in_its_zone_colour():
    root = ET.fromstring(make_plan())
    plan_circles = [c for c in root.iter(f"{SVG}circle") if c.get("stroke")]
    assert len(plan_circles) == 6
    # Zone 1 is the first row (y = 0), zone 2 the second (y = 5)
    colours = [c.get("fill") for c in plan_circles]
    assert colours == [ZONE_COLOURS[0]] * 3 + [ZONE_COLOURS[1]] * 3


def test_plan_positions():
    # Head (0, 0): (24 + 0, 64 + 5 x 65.2) = (24, 390); head (10, 5): (676, 64)
    root = ET.fromstring(make_plan())
    centres = [
        (float(c.get("cx")), float(c.get("cy")))
        for c in root.iter(f"{SVG}circle")
        if c.get("stroke")
    ]
    assert centres[0] == pytest.approx((24, 390))
    assert centres[-1] == pytest.approx((676, 64))


def test_legend_in_english():
    words = [t.text for t in ET.fromstring(make_plan()).iter(f"{SVG}text")]
    assert words[0] == "Irrigation plan: Example & Co garden"  # & escaped, read back
    assert "Zone 1: Front lawn, 3 heads, 10.0 L/min" in words
    assert "Water source" in words
    assert "Supply pipe" in words
    assert "2 m" in words  # 652 px / 65.2 px/m = 10 m wide -> bar 2 m


def test_legend_in_spanish():
    words = [
        t.text for t in ET.fromstring(make_plan("es", "Césped")).iter(f"{SVG}text")
    ]
    assert words[0] == "Plano de riego: Example & Co garden"
    assert "Zona 2: Césped, 3 aspersores, 10,0 L/min" in words
    assert "Toma de agua" in words
    assert "Caño de alimentación" in words


def test_one_head_is_singular():
    # At 5 L/min the corner head (2.5) can't take the next, a 5 L/min half
    # circle, so zone 1 is that one head
    zones = split_into_zones(layout_rectangle(10, 5, HEAD).heads, max_flow_lpm=5)
    svg = plan_svg(
        site_name="x",
        boundary_m=LAWN,
        lawns=[("Lawn", LAWN)],
        zones=zones,
        zone_areas=["Lawn"] * len(zones),
        pipe=estimate_pipe(zones, (0, 0)),
        source_m=(0, 0),
    )
    assert "Zone 1: Lawn, 1 head, 2.5 L/min" in svg


def test_zone_names_must_match_zones():
    with pytest.raises(ValueError, match="2 zones"):
        plan_svg(
            site_name="x",
            boundary_m=LAWN,
            lawns=[],
            zones=ZONES,
            zone_areas=["only one"],
            pipe=PIPE,
            source_m=(0, 0),
        )


def test_write_plan_svg(tmp_path):
    path = write_plan_svg(tmp_path / "plan.svg", make_plan("es", "Césped"))
    assert "Césped" in path.read_text(encoding="utf-8")
