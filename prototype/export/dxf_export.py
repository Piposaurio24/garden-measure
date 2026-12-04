"""DXF export: the irrigation plan as a drawing for CAD programs.

Drawing units are metres, with the same x/y as the measured plan. Layers:
    BOUNDARY      garden boundary, a closed polyline
    HEADS         a 0.15 m circle at each sprinkler head, coloured by zone
    ZONE-LABELS   zone number beside each head ("Z1", "Z2", ...), coloured by zone
    PIPE-LATERAL  pipe runs joining each zone's heads, coloured by zone
    PIPE-SUPPLY   pipe runs from the water source to each zone
    SOURCE        a 0.3 m circle at the water source

Takes results from geometry (boundary) and irrigation (zones, pipe estimate);
it draws them and does not recompute them.
"""

from collections.abc import Sequence
from pathlib import Path

import ezdxf
from ezdxf import units

from prototype.geometry.measure import Point2D, distance_m
from prototype.irrigation.pipe import PipeEstimate
from prototype.irrigation.zones import Zone

HEAD_MARKER_RADIUS_M = 0.15
SOURCE_MARKER_RADIUS_M = 0.3
LABEL_HEIGHT_M = 0.25

# AutoCAD colour index: 1 red, 2 yellow, 3 green, 4 cyan, 5 blue, 6 magenta.
# 7 (white/black) and 8 (grey) are left for the boundary and supply.
ZONE_COLOURS = (1, 3, 5, 6, 4, 2)
LAYERS = {
    "BOUNDARY": 7,
    "HEADS": 7,
    "ZONE-LABELS": 7,
    "PIPE-LATERAL": 7,
    "PIPE-SUPPLY": 8,
    "SOURCE": 8,
}


def zone_colour(zone_index: int) -> int:
    """AutoCAD colour index for the zone at zone_index (0 for zone 1)."""
    return ZONE_COLOURS[zone_index % len(ZONE_COLOURS)]


def write_plan_dxf(
    path: str | Path,
    *,
    boundary_m: Sequence[Point2D],
    zones: Sequence[Zone],
    pipe: PipeEstimate,
) -> Path:
    """Write the plan as a DXF (AutoCAD 2010 format) at path and return the path.

    boundary_m: garden corners in order, metres. pipe must come from
    estimate_pipe for the same zones, so they line up zone by zone.
    """
    if len(boundary_m) < 3:
        raise ValueError(f"A boundary needs at least 3 points, got {len(boundary_m)}.")
    if len(pipe.zones) != len(zones):
        raise ValueError(
            f"The pipe estimate has {len(pipe.zones)} zones but the design has "
            f"{len(zones)}; estimate the pipe for these zones."
        )

    doc = ezdxf.new("R2010", units=units.M)
    doc.header["$MEASUREMENT"] = 1  # metric
    for name, colour in LAYERS.items():
        doc.layers.add(name, color=colour)
    msp = doc.modelspace()

    msp.add_lwpolyline(boundary_m, close=True, dxfattribs={"layer": "BOUNDARY"})

    for index, (zone, zone_pipe) in enumerate(zip(zones, pipe.zones, strict=True)):
        colour = zone_colour(index)
        for head in zone.heads:
            centre = (head.x_m, head.y_m)
            msp.add_circle(
                centre,
                HEAD_MARKER_RADIUS_M,
                dxfattribs={"layer": "HEADS", "color": colour},
            )
            msp.add_text(
                f"Z{index + 1}",
                height=LABEL_HEIGHT_M,
                dxfattribs={"layer": "ZONE-LABELS", "color": colour},
            ).set_placement((head.x_m + 0.2, head.y_m + 0.2))
        for start, end in zone_pipe.lateral_runs:
            msp.add_line(
                start, end, dxfattribs={"layer": "PIPE-LATERAL", "color": colour}
            )
        if distance_m(*zone_pipe.supply_run) > 0:  # source may sit on a head
            msp.add_line(*zone_pipe.supply_run, dxfattribs={"layer": "PIPE-SUPPLY"})

    if pipe.zones:
        source = pipe.zones[0].supply_run[0]
        msp.add_circle(source, SOURCE_MARKER_RADIUS_M, dxfattribs={"layer": "SOURCE"})

    path = Path(path)
    doc.saveas(path)
    return path
