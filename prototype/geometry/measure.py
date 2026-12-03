"""Basic garden measurements: lengths, areas and slope.

Coordinates are in metres. 2D points are (x, y); 3D points are (x, y, z)
where z is height. Results are in metres, square metres, or percent.
"""

from collections.abc import Sequence
from math import hypot

Point2D = tuple[float, float]
Point3D = tuple[float, float, float]


def distance_m(a: Point2D, b: Point2D) -> float:
    """Straight-line horizontal distance between two points, in metres."""
    return hypot(b[0] - a[0], b[1] - a[1])


def polyline_length_m(points: Sequence[Point2D]) -> float:
    """Total length of an open path (e.g. a pipe run or edging), in metres."""
    return sum(distance_m(points[i], points[i + 1]) for i in range(len(points) - 1))


def perimeter_m(polygon: Sequence[Point2D]) -> float:
    """Length around a closed boundary, including the side back to the start, in metres."""
    _require_polygon(polygon)
    return polyline_length_m([*polygon, polygon[0]])


def polygon_area_m2(polygon: Sequence[Point2D]) -> float:
    """Area enclosed by a boundary, in square metres (shoelace formula).

    Points can be listed clockwise or anticlockwise. The boundary must not
    cross itself.
    """
    _require_polygon(polygon)
    twice_area = 0.0
    for i, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(i + 1) % len(polygon)]
        twice_area += x1 * y2 - x2 * y1
    return abs(twice_area) / 2


def slope_percent(a: Point3D, b: Point3D) -> float:
    """Gradient between two ground points: rise over horizontal run, x 100.

    Always positive: it is the steepness, uphill or downhill. Compare the two
    z values to know which way the ground falls.
    """
    run = distance_m((a[0], a[1]), (b[0], b[1]))
    if run == 0:
        raise ValueError("Points are directly above each other; slope is undefined.")
    return abs(b[2] - a[2]) / run * 100


def _require_polygon(polygon: Sequence[Point2D]) -> None:
    if len(polygon) < 3:
        raise ValueError(f"A boundary needs at least 3 points, got {len(polygon)}.")
