"""Hand-checked cases for prototype.geometry.polygon.

The L used throughout is the example garden's boundary, anticlockwise:
    A (0, 0), B (10, 0), C (10, 4), D (4, 4), E (4, 10), F (0, 10)
Walking it, every corner turns left 90 deg except D, which turns right, so the
inside angles are 90 everywhere and 180 + 90 = 270 at D.
"""

import pytest

from prototype.geometry.polygon import (
    check_simple_polygon,
    contains,
    distance_to_edge_m,
    interior_angles_deg,
    point_segment_distance_m,
    polygons_apart,
    segments_touch,
    signed_area_m2,
)

L_SHAPE = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
SQUARE = [(0, 0), (2, 0), (2, 2), (0, 2)]


def test_signed_area_follows_direction():
    # L: 10 x 4 + 4 x 6 = 64 m², positive anticlockwise, negative clockwise
    assert signed_area_m2(L_SHAPE) == pytest.approx(64)
    assert signed_area_m2(L_SHAPE[::-1]) == pytest.approx(-64)


def test_interior_angles_of_the_l():
    assert interior_angles_deg(L_SHAPE) == pytest.approx([90, 90, 90, 270, 90, 90])


def test_interior_angles_same_either_way_round():
    # Listed clockwise the corners come in reverse order: F, E, D, C, B, A
    assert interior_angles_deg(L_SHAPE[::-1]) == pytest.approx(
        [90, 90, 270, 90, 90, 90]
    )


def test_interior_angles_of_a_right_triangle():
    # Legs of 10 m: 90 at the right angle, (180 - 90) / 2 = 45 at the others
    assert interior_angles_deg([(0, 0), (10, 0), (0, 10)]) == pytest.approx(
        [90, 45, 45]
    )


def test_point_segment_distance():
    # Off the middle: straight down; past an end: to that end, a 3-4-5 triangle
    assert point_segment_distance_m((5, 3), (0, 0), (10, 0)) == pytest.approx(3)
    assert point_segment_distance_m((13, 4), (0, 0), (10, 0)) == pytest.approx(5)


def test_distance_to_edge():
    # (2, 2) is 2 m from sides AB and FA; (6, 2) is 2 m from both AB and CD
    assert distance_to_edge_m((2, 2), L_SHAPE) == pytest.approx(2)
    assert distance_to_edge_m((6, 2), L_SHAPE) == pytest.approx(2)
    # (6, 6) is outside, in the L's notch, 2 m from sides CD (y = 4) and DE (x = 4)
    assert distance_to_edge_m((6, 6), L_SHAPE) == pytest.approx(2)
    # (12, 6) is past corner C (10, 4): sqrt(2² + 2²) away
    assert distance_to_edge_m((12, 6), L_SHAPE) == pytest.approx(8**0.5)


@pytest.mark.parametrize(
    ("point", "inside"),
    [
        ((2, 2), True),
        ((8, 2), True),  # in the long arm
        ((2, 8), True),  # in the tall arm
        ((6, 6), False),  # in the notch
        ((5, 0), True),  # on side AB
        ((4, 4), True),  # on corner D
        ((11, 2), False),
    ],
)
def test_contains(point, inside):
    assert contains(L_SHAPE, point) is inside


def test_segments_touch():
    assert segments_touch((0, 0), (2, 2), (0, 2), (2, 0))  # cross at (1, 1)
    assert segments_touch((0, 0), (2, 0), (2, 0), (2, 2))  # share an end
    assert segments_touch((0, 0), (2, 0), (1, 0), (1, 5))  # end on the other
    assert not segments_touch((0, 0), (2, 0), (0, 1), (2, 1))  # parallel, 1 m apart


def test_polygons_apart():
    beside = [(3, 0), (5, 0), (5, 2), (3, 2)]  # 1 m gap
    touching = [(2, 0), (4, 0), (4, 2), (2, 2)]  # shares side x = 2
    overlapping = [(1, 1), (3, 1), (3, 3), (1, 3)]
    inner = [(0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5)]  # wholly inside
    assert polygons_apart(SQUARE, beside)
    assert not polygons_apart(SQUARE, touching)
    assert not polygons_apart(SQUARE, overlapping)
    assert not polygons_apart(SQUARE, inner)
    assert not polygons_apart(inner, SQUARE)


def test_good_polygons_pass():
    check_simple_polygon(L_SHAPE)
    check_simple_polygon(L_SHAPE[::-1])


@pytest.mark.parametrize(
    ("corners", "code"),
    [
        ([(0, 0), (1, 0)], "boundary_too_few"),
        ([(0, 0), (2, 0), (2, 0), (0, 2)], "polygon_repeated_corner"),
        ([(0, 0), (1, 0), (2, 0)], "polygon_no_area"),
        # Side 1 (0,0)-(4,4) crosses side 3 (4,0)-(0,2) at x = y = 4/3; the two
        # loops are unequal (area -4 m², not 0), so it isn't refused for area
        ([(0, 0), (4, 4), (4, 0), (0, 2)], "polygon_crosses_itself"),
        # Side 5 (0,1)-(0,1.5) doubles back up side 4 (0,2)-(0,1)
        ([(0, 0), (2, 0), (2, 2), (0, 2), (0, 1), (0, 1.5)], "polygon_crosses_itself"),
    ],
)
def test_bad_polygons_are_refused(corners, code):
    with pytest.raises(ValueError) as error:
        check_simple_polygon(corners)
    assert error.value.code == code
