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
from prototype.messages import InputError

Run = tuple[Point2D, Point2D]  # one straight length of pipe, start and end


@dataclass(frozen=True)
class ZonePipe:
    lateral_runs: tuple[Run, ...]  # joining the zone's heads
    supply_run: Run  # from the source to the zone's nearest head

    @property
    def lateral_m(self) -> float:
        return sum(distance_m(a, b) for a, b in self.lateral_runs)

    @property
    def supply_m(self) -> float:
        return distance_m(*self.supply_run)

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
            raise InputError("zone_no_heads")
        nearest = min(points, key=lambda p: distance_m(source_xy_m, p))
        estimates.append(
            ZonePipe(
                lateral_runs=spanning_tree_runs(points),
                supply_run=(source_xy_m, nearest),
            )
        )
    return PipeEstimate(tuple(estimates))


def spanning_tree_runs(points: Sequence[Point2D]) -> tuple[Run, ...]:
    """The shortest set of straight runs connecting all points (lengths in metres).

    Prim's algorithm: grow a network from the first point, each time adding the
    nearest point not yet connected, by a run from the connected point it is
    nearest to. One point needs no pipe.
    """
    if not points:
        return ()
    # gap[i]: (distance, index) from point i to the nearest point already connected
    gap = {i: (distance_m(points[0], points[i]), 0) for i in range(1, len(points))}
    runs = []
    while gap:
        nearest = min(gap, key=lambda i: gap[i][0])
        _, connected_to = gap.pop(nearest)
        runs.append((points[connected_to], points[nearest]))
        for i, (current, _) in gap.items():
            d = distance_m(points[nearest], points[i])
            if d < current:
                gap[i] = (d, nearest)
    return tuple(runs)


def spanning_tree_length_m(points: Sequence[Point2D]) -> float:
    """Total length of spanning_tree_runs(points), in metres."""
    return sum(distance_m(a, b) for a, b in spanning_tree_runs(points))
