"""Polygon tests for lawn shapes: corner angles, inside or not, distance to
the edge, and whether two shapes touch.

Coordinates are in metres on the plan, (x, y). A polygon is its corners in
order around the edge, clockwise or anticlockwise, without repeating the first
corner at the end. Angles are in degrees.
"""

from collections.abc import Sequence
from math import atan2, degrees, hypot

from prototype.geometry.measure import Point2D
from prototype.messages import InputError

# Lengths closer than this (1 micrometre) count as equal, to absorb rounding.
TOLERANCE_M = 1e-6


def signed_area_m2(polygon: Sequence[Point2D]) -> float:
    """Shoelace area in m²: positive if the corners run anticlockwise."""
    twice = 0.0
    for i, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(i + 1) % len(polygon)]
        twice += x1 * y2 - x2 * y1
    return twice / 2


def edges(polygon: Sequence[Point2D]) -> list[tuple[Point2D, Point2D]]:
    """Each side as (start, end), the last one closing back to the first corner."""
    return [(polygon[i], polygon[(i + 1) % len(polygon)]) for i in range(len(polygon))]


def interior_angles_deg(polygon: Sequence[Point2D]) -> list[float]:
    """The angle inside the shape at each corner, in degrees (0 to 360).

    90 at a rectangle's corners; 270 at the inner corner of an L. Found from
    how far the edge turns at each corner: inside angle = 180 - turn, with
    left turns positive when walking anticlockwise.
    """
    direction = 1 if signed_area_m2(polygon) > 0 else -1
    angles = []
    for i, b in enumerate(polygon):
        a = polygon[i - 1]
        c = polygon[(i + 1) % len(polygon)]
        heading_in = atan2(b[1] - a[1], b[0] - a[0])
        heading_out = atan2(c[1] - b[1], c[0] - b[0])
        turn = degrees(heading_out - heading_in)
        turn = (turn + 180) % 360 - 180  # into -180..180; left turns positive
        angles.append(180 - direction * turn)
    return angles


def point_segment_distance_m(p: Point2D, a: Point2D, b: Point2D) -> float:
    """Shortest distance from point p to the segment a-b, in metres."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return hypot(p[0] - a[0], p[1] - a[1])
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_sq
    t = max(0.0, min(1.0, t))
    return hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def distance_to_edge_m(p: Point2D, polygon: Sequence[Point2D]) -> float:
    """Shortest distance from p to the polygon's edge, in metres (inside or out)."""
    return min(point_segment_distance_m(p, a, b) for a, b in edges(polygon))


def contains(polygon: Sequence[Point2D], p: Point2D) -> bool:
    """True if p is inside the polygon or on its edge."""
    if distance_to_edge_m(p, polygon) <= TOLERANCE_M:
        return True
    inside = False  # even-odd rule: count edges crossed by a ray towards +x
    for (x1, y1), (x2, y2) in edges(polygon):
        if (y1 > p[1]) != (y2 > p[1]):
            x_cross = x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1)
            if x_cross > p[0]:
                inside = not inside
    return inside


def segments_touch(a1: Point2D, a2: Point2D, b1: Point2D, b2: Point2D) -> bool:
    """True if segments a1-a2 and b1-b2 cross or touch, ends included."""
    return min(
        point_segment_distance_m(a1, b1, b2),
        point_segment_distance_m(a2, b1, b2),
        point_segment_distance_m(b1, a1, a2),
        point_segment_distance_m(b2, a1, a2),
    ) <= TOLERANCE_M or _segments_cross(a1, a2, b1, b2)


def polygons_apart(a: Sequence[Point2D], b: Sequence[Point2D]) -> bool:
    """True if two polygons neither touch, overlap, nor sit one inside the other."""
    for a1, a2 in edges(a):
        for b1, b2 in edges(b):
            if segments_touch(a1, a2, b1, b2):
                return False
    # No edges meet, so either they are apart or one lies wholly inside the other
    return not contains(a, b[0]) and not contains(b, a[0])


def check_simple_polygon(polygon: Sequence[Point2D]) -> None:
    """Raise InputError unless the polygon is a usable shape: 3 or more corners,
    no two corners in a row at the same place, some area, and no side crossing
    or touching another (except neighbours at their shared corner)."""
    count = len(polygon)
    if count < 3:
        raise InputError("boundary_too_few", count=count)
    sides = edges(polygon)
    for i, (start, end) in enumerate(sides):
        if hypot(end[0] - start[0], end[1] - start[1]) <= TOLERANCE_M:
            raise InputError("polygon_repeated_corner", a=i + 1, b=(i + 1) % count + 1)
    if abs(signed_area_m2(polygon)) <= TOLERANCE_M:
        raise InputError("polygon_no_area")
    angles = interior_angles_deg(polygon)
    for i in range(count):
        for j in range(i + 1, count):
            if j == i + 1 or (i == 0 and j == count - 1):
                # Neighbours share a corner (corner j, or corner 0 for the last
                # side and the first); they only overlap if the edge doubles back
                angle = angles[j if j == i + 1 else 0]
                if angle <= 1e-9 or angle >= 360 - 1e-9:
                    raise InputError("polygon_crosses_itself", a=i + 1, b=j + 1)
            elif segments_touch(*sides[i], *sides[j]):
                raise InputError("polygon_crosses_itself", a=i + 1, b=j + 1)


def _segments_cross(a1: Point2D, a2: Point2D, b1: Point2D, b2: Point2D) -> bool:
    """True if the segments cross at a point inside both (the ends are checked
    separately, by distance)."""

    def side(p: Point2D, q: Point2D, r: Point2D) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1, d2 = side(b1, b2, a1), side(b1, b2, a2)
    d3, d4 = side(a1, a2, b1), side(a1, a2, b2)
    return d1 * d2 < 0 and d3 * d4 < 0
