"""Zones: groups of heads that run together within the water supply's flow.

Units: litres per minute, kPa, litres, seconds.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from prototype.irrigation.heads import PlacedHead

# Allows for floating-point rounding when a zone fills exactly to the limit.
_TOLERANCE_LPM = 1e-9


@dataclass(frozen=True)
class Zone:
    heads: tuple[PlacedHead, ...]

    @property
    def flow_lpm(self) -> float:
        """Total flow when this zone runs, in L/min."""
        return sum(h.flow_lpm for h in self.heads)

    @property
    def required_kpa(self) -> float:
        """Pressure the zone needs: that of its most demanding head, in kPa."""
        return max(h.required_kpa for h in self.heads)


def bucket_test_flow_lpm(litres: float, seconds: float) -> float:
    """Supply flow from timing how long a bucket of known size takes to fill."""
    if litres <= 0 or seconds <= 0:
        raise ValueError("Bucket size and fill time must both be positive.")
    return litres / seconds * 60


def split_into_zones(heads: Sequence[PlacedHead], max_flow_lpm: float) -> list[Zone]:
    """Group heads, in the order given, into zones that each stay within max_flow_lpm.

    Heads are taken in order and a new zone starts when the next head would
    take the current one over the limit. Pass heads in layout order so each
    zone covers a connected patch of garden.
    """
    zones: list[Zone] = []
    current: list[PlacedHead] = []
    current_flow = 0.0
    for head in heads:
        if head.flow_lpm > max_flow_lpm + _TOLERANCE_LPM:
            raise ValueError(
                f"A head needs {head.flow_lpm:.1f} L/min but the supply gives only "
                f"{max_flow_lpm:.1f} L/min."
            )
        if current and current_flow + head.flow_lpm > max_flow_lpm + _TOLERANCE_LPM:
            zones.append(Zone(tuple(current)))
            current, current_flow = [], 0.0
        current.append(head)
        current_flow += head.flow_lpm
    if current:
        zones.append(Zone(tuple(current)))
    return zones
