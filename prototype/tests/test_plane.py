"""Hand-worked cases for prototype.geometry.plane.

Coordinates and heights in metres. Directions: 0 deg = +x, 90 deg = +y.
"""

from math import atan2, degrees, sqrt

import pytest

from prototype.geometry.plane import fit_plane


def test_ramp_rising_along_y():
    # Heights 1 m along y = 0 and 2 m along y = 10: z = 0.1 y + 1
    # Slope 0.1 x 100 = 10 %; falls toward -y, which is 270 deg
    plane = fit_plane([(0, 0, 1), (10, 0, 1), (0, 10, 2), (10, 10, 2)])
    assert plane.gradient_x == pytest.approx(0, abs=1e-12)
    assert plane.gradient_y == pytest.approx(0.1)
    assert plane.height_at_origin_m == pytest.approx(1)
    assert plane.slope_percent == pytest.approx(10)
    assert plane.downhill_direction_deg == pytest.approx(270)
    assert plane.max_residual_m == pytest.approx(0, abs=1e-12)


def test_diagonal_slope_3_4_5():
    # z = 0.03 x + 0.04 y: steepest slope sqrt(0.03^2 + 0.04^2) = 0.05 -> 5 %
    # Falls toward (-0.03, -0.04): atan2(-4, -3) = 180 + 53.13 = 233.13 deg
    points = [
        (x, y, 0.03 * x + 0.04 * y) for x, y in [(0, 0), (10, 0), (0, 10), (7, 3)]
    ]
    plane = fit_plane(points)
    assert plane.slope_percent == pytest.approx(5)
    assert plane.downhill_direction_deg == pytest.approx(180 + degrees(atan2(4, 3)))
    assert plane.downhill_direction_deg == pytest.approx(233.13, abs=0.01)


def test_one_corner_raised_square():
    # 1 m square, three corners at 0 m and (1, 1) at 1 m. Normal equations,
    # with sums n=4, Sx=Sy=2, Sxx=Syy=2, Sxy=1, Sz=1, Sxz=Syz=1:
    #   2a +  b + 2c = 1
    #    a + 2b + 2c = 1
    #   2a + 2b + 4c = 1
    # Symmetry gives a = b; then 3a + 2c = 1 and 4a + 4c = 1 -> a = 0.5, c = -0.25
    # Plane z = 0.5 x + 0.5 y - 0.25. Residuals (measured - plane):
    #   (0,0): 0 - (-0.25) = +0.25    (1,0): 0 - 0.25 = -0.25
    #   (0,1): 0 - 0.25    = -0.25    (1,1): 1 - 0.75 = +0.25
    # RMS 0.25, max 0.25; slope sqrt(0.5^2 + 0.5^2) x 100 = 70.71 %
    plane = fit_plane([(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 1)])
    assert (plane.gradient_x, plane.gradient_y) == pytest.approx((0.5, 0.5))
    assert plane.height_at_origin_m == pytest.approx(-0.25)
    assert plane.residuals_m == pytest.approx((0.25, -0.25, -0.25, 0.25))
    assert plane.rms_residual_m == pytest.approx(0.25)
    assert plane.max_residual_m == pytest.approx(0.25)
    assert plane.slope_percent == pytest.approx(100 * sqrt(0.5))


def test_height_at_a_point():
    # Field-test reference rectangle: z = 1.0 - 0.02 x
    # At x = 2.5: 1.0 - 0.05 = 0.95 m; falls toward +x (0 deg) at 2 %
    plane = fit_plane([(0, 0, 1.0), (10, 0, 0.8), (10, 5, 0.8), (0, 5, 1.0)])
    assert plane.height_at_m(2.5, 4) == pytest.approx(0.95)
    assert plane.slope_percent == pytest.approx(2)
    assert plane.downhill_direction_deg == pytest.approx(0, abs=1e-9)


def test_level_ground_has_no_direction():
    plane = fit_plane([(0, 0, 1.5), (4, 0, 1.5), (0, 3, 1.5)])
    assert plane.slope_percent == pytest.approx(0, abs=1e-9)
    assert plane.downhill_direction_deg is None


def test_too_few_points_is_an_error():
    with pytest.raises(ValueError, match="at least 3"):
        fit_plane([(0, 0, 0), (1, 0, 0)])


def test_points_on_one_line_is_an_error():
    with pytest.raises(ValueError, match="one straight line"):
        fit_plane([(0, 0, 0), (1, 1, 0.1), (2, 2, 0.2), (3, 3, 0.3)])
