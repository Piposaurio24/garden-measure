"""Hand-verified cases for prototype.geometry.measure.

Every expected value below was worked out by hand; the working is in each test.
All lengths in metres, areas in square metres.
"""

import pytest

from prototype.geometry.measure import (
    distance_m,
    perimeter_m,
    polygon_area_m2,
    polyline_length_m,
    slope_percent,
)


def test_distance_3_4_5_triangle():
    # Classic right triangle: sqrt(3^2 + 4^2) = sqrt(25) = 5
    assert distance_m((0, 0), (3, 4)) == pytest.approx(5.0)


def test_distance_same_point_is_zero():
    assert distance_m((2.5, 7.0), (2.5, 7.0)) == 0.0


def test_polyline_length_two_segments():
    # (0,0)->(3,4) is 5 m, (3,4)->(3,10) is 6 m: total 11 m
    assert polyline_length_m([(0, 0), (3, 4), (3, 10)]) == pytest.approx(11.0)


def test_rectangle_area():
    # 10 m x 5 m lawn = 50 m^2
    rect = [(0, 0), (10, 0), (10, 5), (0, 5)]
    assert polygon_area_m2(rect) == pytest.approx(50.0)


def test_area_same_whichever_way_round():
    # Walking the boundary clockwise instead of anticlockwise must not change the area
    rect_clockwise = [(0, 0), (0, 5), (10, 5), (10, 0)]
    assert polygon_area_m2(rect_clockwise) == pytest.approx(50.0)


def test_l_shaped_garden_area():
    # L shape = 10x4 rectangle + 4x6 rectangle on top of its left end:
    # 40 + 24 = 64 m^2
    l_shape = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
    assert polygon_area_m2(l_shape) == pytest.approx(64.0)


def test_triangle_area():
    # Base 6 m, height 4 m: 6 * 4 / 2 = 12 m^2
    assert polygon_area_m2([(0, 0), (6, 0), (2, 4)]) == pytest.approx(12.0)


def test_rectangle_perimeter():
    # 2 * (10 + 5) = 30 m, including the closing side back to the start
    rect = [(0, 0), (10, 0), (10, 5), (0, 5)]
    assert perimeter_m(rect) == pytest.approx(30.0)


def test_slope_percent():
    # Ground drops 0.5 m over 10 m horizontal: 0.5 / 10 = 5 %
    assert slope_percent((0, 0, 2.0), (10, 0, 1.5)) == pytest.approx(5.0)


def test_slope_on_diagonal_uses_horizontal_run():
    # Horizontal run is the 3-4-5 hypotenuse = 5 m; rise 0.25 m: 0.25 / 5 = 5 %
    assert slope_percent((0, 0, 0.0), (3, 4, 0.25)) == pytest.approx(5.0)


def test_polygon_needs_three_points():
    with pytest.raises(ValueError):
        polygon_area_m2([(0, 0), (1, 1)])


def test_slope_with_no_horizontal_run_is_an_error():
    with pytest.raises(ValueError):
        slope_percent((1, 1, 0.0), (1, 1, 2.0))
