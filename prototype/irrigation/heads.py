"""Sprinkler heads: flow per arc, precipitation rate, run time, and layout on
a rectangular lawn (layout_rectangle) or a lawn of any shape (layout_polygon).

Units: metres, litres per minute, kPa, degrees, millimetres of water per hour.

Heads are assumed to have matched precipitation: a head's flow is proportional
to its arc, so quarter, half and full circles all water at the same rate.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil, sqrt

import numpy as np

from prototype.geometry.measure import Point2D, distance_m
from prototype.geometry.polygon import (
    TOLERANCE_M,
    check_simple_polygon,
    contains,
    distance_to_edge_m,
    edges,
    interior_angles_deg,
)
from prototype.messages import InputError

# layout_polygon makes sure no point of the lawn is further than this many
# throw radii from a head: the most a square head-to-head grid leaves (the
# middle of a square of side r is r / sqrt(2) from its corners).
MAX_GAP_RADII = 1 / sqrt(2)
# Spacing of the points checked for gaps, in throw radii.
GAP_SAMPLE_RADII = 0.1


@dataclass(frozen=True)
class HeadType:
    """A sprinkler model, from its datasheet at its working pressure."""

    name: str
    radius_m: float
    full_circle_flow_lpm: float
    required_kpa: float

    def __post_init__(self) -> None:
        if self.radius_m <= 0:
            raise InputError("radius_not_positive", radius=self.radius_m)
        if self.full_circle_flow_lpm <= 0:
            raise InputError("head_flow_not_positive", flow=self.full_circle_flow_lpm)

    def flow_lpm(self, arc_deg: float) -> float:
        """Flow for this head set to the given arc, in L/min (matched precipitation)."""
        _require_arc(arc_deg)
        return self.full_circle_flow_lpm * arc_deg / 360


@dataclass(frozen=True)
class PlacedHead:
    """One head at a position on the plan, set to an arc."""

    x_m: float
    y_m: float
    arc_deg: float
    flow_lpm: float
    required_kpa: float


@dataclass(frozen=True)
class Layout:
    """Heads laid out on a lawn, row by row along the grid.

    precipitation_mm_per_h is the rate on the grid's spacing; on a lawn of any
    shape, heads near its edge may sit closer than that.
    """

    heads: tuple[PlacedHead, ...]
    spacing_m: float  # between heads along a row (x for a rectangle)
    row_spacing_m: float  # between rows (y for a rectangle)
    precipitation_mm_per_h: float

    @property
    def total_flow_lpm(self) -> float:
        return sum(h.flow_lpm for h in self.heads)


def precipitation_rate_mm_per_h(
    flow_lpm: float, arc_deg: float, spacing_m: float, row_spacing_m: float
) -> float:
    """Water depth a head applies per hour over its share of a grid, in mm/h.

    PR = 60 * Q * (360 / arc) / (spacing * row spacing). The 360/arc factor
    scales a part-circle head up to the full circle its share represents.
    """
    _require_arc(arc_deg)
    if spacing_m <= 0 or row_spacing_m <= 0:
        raise InputError("spacing_not_positive")
    return 60 * flow_lpm * (360 / arc_deg) / (spacing_m * row_spacing_m)


def run_time_minutes(depth_mm: float, precipitation_mm_per_h: float) -> float:
    """Minutes needed to apply depth_mm of water at a given precipitation rate."""
    if precipitation_mm_per_h <= 0:
        raise InputError("precipitation_not_positive")
    return depth_mm / precipitation_mm_per_h * 60


def layout_rectangle(
    width_m: float, length_m: float, head: HeadType, origin_m: Point2D = (0, 0)
) -> Layout:
    """Place heads on a square-ish grid covering a rectangle, head to head.

    The rectangle runs from origin_m to origin_m + (width_m, length_m), with
    sides along the x and y axes. Heads go on every
    corner and edge, with spacing no more than the throw radius so each head
    reaches its neighbours. Corners get 90 deg arcs, edges 180, inside 360.
    """
    if width_m <= 0 or length_m <= 0:
        raise InputError("area_size_not_positive", width=width_m, length=length_m)

    columns = ceil(width_m / head.radius_m) + 1
    rows = ceil(length_m / head.radius_m) + 1
    spacing = width_m / (columns - 1)
    row_spacing = length_m / (rows - 1)

    heads = []
    for j in range(rows):
        for i in range(columns):
            edges_touched = (i in (0, columns - 1)) + (j in (0, rows - 1))
            arc = {2: 90, 1: 180, 0: 360}[edges_touched]
            heads.append(
                PlacedHead(
                    x_m=origin_m[0] + i * spacing,
                    y_m=origin_m[1] + j * row_spacing,
                    arc_deg=arc,
                    flow_lpm=head.flow_lpm(arc),
                    required_kpa=head.required_kpa,
                )
            )

    return Layout(
        heads=tuple(heads),
        spacing_m=spacing,
        row_spacing_m=row_spacing,
        precipitation_mm_per_h=precipitation_rate_mm_per_h(
            head.full_circle_flow_lpm, 360, spacing, row_spacing
        ),
    )


def layout_polygon(corners_m: Sequence[Point2D], head: HeadType) -> Layout:
    """Place heads on a lawn of any shape, given its corners in order (metres).

    1. Edge: a head on every corner, set to the angle inside the lawn there
       (90 deg on a square corner, 270 on the inner corner of an L), and heads
       spaced evenly along each side, no further apart than the throw radius,
       set to 180 deg.
    2. Inside: a grid lined up with the lawn's longest side, spaced as
       layout_rectangle spaces a rectangle the size of the lawn's extent along
       and across that side. Grid points inside the lawn and at least half a
       spacing from its edge get a full-circle head; the rest are left to the
       edge heads.
    3. Gaps: points every GAP_SAMPLE_RADII x radius across the lawn are checked;
       while any is more than MAX_GAP_RADII x radius from every head, a
       full-circle head goes on the worst one. A gap can only be half a radius
       or more from the edge (the edge heads cover up to there), so these heads
       throw at most half a radius past it.

    On a rectangle this gives the same heads as layout_rectangle. Heads come
    row by row across the grid, so split_into_zones makes compact zones.
    """
    polygon = [(float(x), float(y)) for x, y in corners_m]
    check_simple_polygon(polygon)
    radius = head.radius_m

    spots: list[tuple[Point2D, float]] = []  # (position, arc)
    for (start, end), arc in zip(edges(polygon), interior_angles_deg(polygon)):
        spots.append((start, arc))
        steps = _steps(distance_m(start, end), radius)
        for k in range(1, steps):
            t = k / steps
            spots.append(
                (
                    (
                        start[0] + t * (end[0] - start[0]),
                        start[1] + t * (end[1] - start[1]),
                    ),
                    180.0,
                )
            )

    # Grid frame: u along the longest side (the first listed, on a tie, even
    # if rounding makes a later one a hair longer), v across it
    sides = edges(polygon)
    longest = max(distance_m(*side) for side in sides)
    start, end = next(s for s in sides if distance_m(*s) >= longest - TOLERANCE_M)
    length = distance_m(start, end)
    u = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
    v = (-u[1], u[0])

    def to_grid(p: Point2D) -> Point2D:
        return (p[0] * u[0] + p[1] * u[1], p[0] * v[0] + p[1] * v[1])

    def to_plan(s: float, t: float) -> Point2D:
        return (s * u[0] + t * v[0], s * u[1] + t * v[1])

    along = [to_grid(p) for p in polygon]
    s_min, s_max = min(s for s, _ in along), max(s for s, _ in along)
    t_min, t_max = min(t for _, t in along), max(t for _, t in along)
    columns = _steps(s_max - s_min, radius) + 1
    rows = _steps(t_max - t_min, radius) + 1
    spacing = (s_max - s_min) / (columns - 1)
    row_spacing = (t_max - t_min) / (rows - 1)

    margin = min(spacing, row_spacing) / 2
    for j in range(rows):
        for i in range(columns):
            p = to_plan(s_min + i * spacing, t_min + j * row_spacing)
            if (
                contains(polygon, p)
                and distance_to_edge_m(p, polygon) >= margin - TOLERANCE_M
            ):
                spots.append((p, 360.0))

    spots += [(p, 360.0) for p in _gap_heads(polygon, [p for p, _ in spots], radius)]

    def row_order(spot: tuple[Point2D, float]) -> tuple[float, float]:
        s, t = to_grid(spot[0])
        return (round(t, 6), round(s, 6))

    heads = tuple(
        PlacedHead(
            x_m=p[0],
            y_m=p[1],
            arc_deg=arc,
            flow_lpm=head.flow_lpm(arc),
            required_kpa=head.required_kpa,
        )
        for p, arc in sorted(spots, key=row_order)
    )
    return Layout(
        heads=heads,
        spacing_m=spacing,
        row_spacing_m=row_spacing,
        precipitation_mm_per_h=precipitation_rate_mm_per_h(
            head.full_circle_flow_lpm, 360, spacing, row_spacing
        ),
    )


def largest_gap_m(
    polygon: Sequence[Point2D], heads_xy: Sequence[Point2D], step_m: float
) -> float:
    """How far the point of the lawn furthest from any head is from its nearest
    head, in metres, checking points every step_m across the lawn (corners and
    sides included where the step lands on them)."""
    samples = _sample_points(polygon, step_m)
    return float(_nearest_head_m(samples, heads_xy).max())


def _gap_heads(
    polygon: Sequence[Point2D], heads_xy: Sequence[Point2D], radius_m: float
) -> list[Point2D]:
    """Extra heads, each on the worst gap left, until none is over the limit."""
    samples = _sample_points(polygon, radius_m * GAP_SAMPLE_RADII)
    nearest = _nearest_head_m(samples, heads_xy)
    limit = radius_m * MAX_GAP_RADII + TOLERANCE_M
    added: list[Point2D] = []
    while len(samples) and nearest.max() > limit:
        worst = samples[int(nearest.argmax())]
        added.append((float(worst[0]), float(worst[1])))
        nearest = np.minimum(nearest, np.hypot(*(samples - worst).T))
    return added


def _sample_points(polygon: Sequence[Point2D], step_m: float) -> np.ndarray:
    """Points of a square grid, step_m apart from the lowest-left corner of the
    polygon's x/y extent, that lie in the polygon or on its edge."""
    xs = [x for x, _ in polygon]
    ys = [y for _, y in polygon]
    columns = np.arange(min(xs), max(xs) + step_m / 2, step_m)
    rows = np.arange(min(ys), max(ys) + step_m / 2, step_m)
    points = [(x, y) for y in rows for x in columns if contains(polygon, (x, y))]
    return np.array(points, dtype=float).reshape(-1, 2)


def _nearest_head_m(samples: np.ndarray, heads_xy: Sequence[Point2D]) -> np.ndarray:
    """Distance from each sample point to its nearest head, in metres."""
    heads = np.array(heads_xy, dtype=float).reshape(-1, 2)
    gaps = samples[:, None, :] - heads[None, :, :]
    return np.hypot(gaps[..., 0], gaps[..., 1]).min(axis=1)


def _steps(length_m: float, radius_m: float) -> int:
    """Fewest equal steps along length_m with none longer than radius_m (at
    least 1). Allows for rounding: a 10 m side measured as 10.000000001 m with a
    5 m radius is still 2 steps."""
    return max(1, ceil(length_m / radius_m - 1e-9))


def _require_arc(arc_deg: float) -> None:
    if not 0 < arc_deg <= 360:
        raise InputError("arc_out_of_range", arc=arc_deg)
