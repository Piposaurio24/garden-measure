"""Pipe length: estimate how much pipe a zoned layout needs, in metres.

Each zone gets:
    lateral  pipe joining all its heads: the shortest network of straight runs
             that connects them (a minimum spanning tree), so the estimate does
             not depend on the order the heads are listed in.
    supply   one straight run from the water source (or valve manifold) to the
             zone's nearest head, as with one line per valve.

Runs are straight lines between points; bends, slack and offcuts are left to
the waste allowance in the bill of materials.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from prototype.geometry.measure import Point2D, distance_m
from prototype.irrigation.zones import Zone


@dataclass(frozen=True)
class ZonePipe:
    lateral_m: float  # joining the zone's heads
    supply_m: float  # from the source to the zone

    @property
    def total_m(self) -> float:
        return self.lateral_m + self.supply_m


@dataclass(frozen=True)
class PipeEstimate:
    zones: tuple[ZonePipe, ...]  # in the same order as the zones given

    @property
    def lateral_m(self) -> float:
        return sum(z.lateral_m for z in self.zones)

    @property
    def supply_m(self) -> float:
        return sum(z.supply_m for z in self.zones)

    @property
    def total_m(self) -> float:
        """All pipe, before waste, in metres."""
        return sum(z.total_m for z in self.zones)


def estimate_pipe(zones: Sequence[Zone], source_xy_m: Point2D) -> PipeEstimate:
    """Pipe for each zone: laterals between its heads plus a supply from source_xy_m.

    source_xy_m: where the water comes from (tap or valve manifold) on the same
    plan coordinates as the heads, in metres.
    """
    estimates = []
    for zone in zones:
        points = [(h.x_m, h.y_m) for h in zone.heads]
        if not points:
            raise ValueError("A zone has no heads.")
        estimates.append(
            ZonePipe(
                lateral_m=spanning_tree_length_m(points),
                supply_m=min(distance_m(source_xy_m, p) for p in points),
            )
        )
    return PipeEstimate(tuple(estimates))


def spanning_tree_length_m(points: Sequence[Point2D]) -> float:
    """Shortest total length of straight runs connecting all points, in metres.

    Prim's algorithm: grow a network from the first point, each time adding the
    nearest point not yet connected. One point needs no pipe.
    """
    if not points:
        return 0.0
    # gap[i]: distance from point i to the nearest point already connected
    gap = {i: distance_m(points[0], points[i]) for i in range(1, len(points))}
    total = 0.0
    while gap:
        nearest = min(gap, key=gap.__getitem__)
        total += gap.pop(nearest)
        for i, current in gap.items():
            gap[i] = min(current, distance_m(points[nearest], points[i]))
    return total
