"""Sprinkler heads: flow per arc, precipitation rate, run time, and grid layout.

Units: metres, litres per minute, kPa, degrees, millimetres of water per hour.

Heads are assumed to have matched precipitation: a head's flow is proportional
to its arc, so quarter, half and full circles all water at the same rate.
"""

from dataclasses import dataclass
from math import ceil

from prototype.geometry.measure import Point2D


@dataclass(frozen=True)
class HeadType:
    """A sprinkler model, from its datasheet at its working pressure."""

    name: str
    radius_m: float
    full_circle_flow_lpm: float
    required_kpa: float

    def __post_init__(self) -> None:
        if self.radius_m <= 0:
            raise ValueError(f"Throw radius must be positive, got {self.radius_m} m.")
        if self.full_circle_flow_lpm <= 0:
            raise ValueError(
                f"Flow must be positive, got {self.full_circle_flow_lpm} L/min."
            )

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
    """Heads laid out on a grid, row by row from the (0, 0) corner."""

    heads: tuple[PlacedHead, ...]
    spacing_m: float  # between heads along x
    row_spacing_m: float  # between rows along y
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
        raise ValueError("Head spacings must be positive.")
    return 60 * flow_lpm * (360 / arc_deg) / (spacing_m * row_spacing_m)


def run_time_minutes(depth_mm: float, precipitation_mm_per_h: float) -> float:
    """Minutes needed to apply depth_mm of water at a given precipitation rate."""
    if precipitation_mm_per_h <= 0:
        raise ValueError("Precipitation rate must be positive.")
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
        raise ValueError(
            f"Area must have positive width and length, got {width_m} x {length_m} m."
        )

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


def _require_arc(arc_deg: float) -> None:
    if not 0 < arc_deg <= 360:
        raise ValueError(f"Arc must be between 0 and 360 degrees, got {arc_deg}.")
