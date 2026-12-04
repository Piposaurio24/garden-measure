"""Plane fitting: the flat ground surface that best matches measured heights.

Fits z = a*x + b*y + c to 3D ground points by least squares (the plane that
makes the sum of squared height differences smallest). Coordinates and
heights in metres; slopes in percent; directions in degrees.

Directions are on the plan: 0 deg points along +x, 90 deg along +y
(anticlockwise from the x axis), the same axes as the measured points.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import atan2, degrees, hypot, sqrt

import numpy as np

from prototype.geometry.measure import Point3D

# Below this, the ground counts as level and has no direction of fall.
_LEVEL_GRADIENT = 1e-12


@dataclass(frozen=True)
class Plane:
    """Ground plane z = gradient_x * x + gradient_y * y + height_at_origin_m."""

    gradient_x: float  # metres of rise per metre along +x
    gradient_y: float  # metres of rise per metre along +y
    height_at_origin_m: float
    residuals_m: tuple[float, ...]  # measured z minus plane z, per point, in order

    def height_at_m(self, x_m: float, y_m: float) -> float:
        """Height of the plane above (x_m, y_m), in metres."""
        return self.gradient_x * x_m + self.gradient_y * y_m + self.height_at_origin_m

    @property
    def slope_percent(self) -> float:
        """Steepest slope of the plane: rise over run along the fall line, x 100."""
        return hypot(self.gradient_x, self.gradient_y) * 100

    @property
    def downhill_direction_deg(self) -> float | None:
        """Plan direction the ground falls toward, 0-360 deg; None if level."""
        if hypot(self.gradient_x, self.gradient_y) < _LEVEL_GRADIENT:
            return None
        return degrees(atan2(-self.gradient_y, -self.gradient_x)) % 360

    @property
    def rms_residual_m(self) -> float:
        """Typical distance of the measured points from the plane, in metres."""
        return sqrt(sum(r * r for r in self.residuals_m) / len(self.residuals_m))

    @property
    def max_residual_m(self) -> float:
        """Largest distance of any measured point from the plane, in metres."""
        return max(abs(r) for r in self.residuals_m)


def fit_plane(points: Sequence[Point3D]) -> Plane:
    """Least-squares plane through ground points (x, y, z) in metres.

    Needs at least 3 points that do not all lie on one straight line on the
    plan; otherwise the tilt across that line cannot be known.
    """
    if len(points) < 3:
        raise ValueError(f"A plane needs at least 3 points, got {len(points)}.")
    xyz = np.asarray(points, dtype=float)
    design = np.column_stack([xyz[:, 0], xyz[:, 1], np.ones(len(xyz))])
    coefficients, _, rank, _ = np.linalg.lstsq(design, xyz[:, 2], rcond=None)
    if rank < 3:
        raise ValueError(
            "The points lie on one straight line on the plan, so the slope "
            "across that line is unknown. Measure at least one point off the line."
        )
    a, b, c = (float(v) for v in coefficients)
    residuals = xyz[:, 2] - design @ coefficients
    return Plane(a, b, c, tuple(float(r) for r in residuals))
