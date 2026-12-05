"""SVG plan: the irrigation design as a picture, for the customer.

Draws, seen from above with x to the right and y up the page:
    the garden boundary (dark outline)
    each lawn (light green, its name on it)
    pipe runs between each zone's heads (thin, in the zone's colour)
    supply pipe runs from the water source (grey, dashed)
    sprinkler heads (dots in their zone's colour)
    the water source (dark blue square)
then a legend, one line per zone, and a scale bar.

The same SVG is written as plan.svg and drawn on the quote's plan page, so it
keeps to what fpdf2 can draw: shapes, lines and plain text in Helvetica.

Takes results from geometry (boundary, lawns) and irrigation (zones, pipe
estimate); it draws them and does not recompute them. Units: plan
coordinates in metres; the drawing in SVG pixels (px), PlanFrame converts.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from prototype.geometry.measure import Point2D, distance_m
from prototype.geometry.polygon import contains, distance_to_edge_m
from prototype.irrigation.pipe import PipeEstimate
from prototype.irrigation.zones import Zone
from prototype.messages import InputError

WIDTH_PX = 700
PLAN_MAX_HEIGHT_PX = 600
MARGIN_PX = 24
TITLE_HEIGHT_PX = 40
LEGEND_LINE_PX = 22
HEAD_RADIUS_PX = 5
SOURCE_SIDE_PX = 12

# Zone colours, strong enough to read on the light-green lawns and on white.
ZONE_COLOURS = ("#c0392b", "#1f6fb2", "#e08e0b", "#7d3c98", "#138d90", "#8e5b3a")
LAWN_FILL = "#e3f1d8"
LAWN_EDGE = "#9cc58a"
BOUNDARY_COLOUR = "#333333"
SUPPLY_COLOUR = "#777777"
SOURCE_COLOUR = "#1f4e79"
TEXT_COLOUR = "#222222"

# Scale-bar lengths to choose from, in metres.
SCALE_BAR_LENGTHS_M = (1, 2, 5, 10, 20, 50, 100)


@dataclass(frozen=True)
class PlanText:
    """Every piece of fixed text on the plan, in one language."""

    title: str  # {name} is replaced by the site's name
    zone: str  # {number}, {area}, {heads} (count and word), {flow}
    head_words: tuple[str, str]  # one head, several heads
    source: str
    supply: str
    scale: str  # {length}


PLAN_TEXT = {
    "en": PlanText(
        title="Irrigation plan: {name}",
        zone="Zone {number}: {area}, {heads}, {flow} L/min",
        head_words=("head", "heads"),
        source="Water source",
        supply="Supply pipe",
        scale="{length} m",
    ),
    "es": PlanText(
        title="Plano de riego: {name}",
        zone="Zona {number}: {area}, {heads}, {flow} L/min",
        head_words=("aspersor", "aspersores"),
        source="Toma de agua",
        supply="Caño de alimentación",
        scale="{length} m",
    ),
}


@dataclass(frozen=True)
class PlanFrame:
    """How plan metres map to drawing pixels: scale_px_per_m, with the plan's
    lowest x and highest y at (left_px, top_px). y is flipped, since y goes up
    on the plan and down in SVG."""

    min_x_m: float
    max_y_m: float
    scale_px_per_m: float
    left_px: float
    top_px: float

    def to_px(self, point: Point2D) -> Point2D:
        x, y = point
        return (
            self.left_px + (x - self.min_x_m) * self.scale_px_per_m,
            self.top_px + (self.max_y_m - y) * self.scale_px_per_m,
        )


def plan_frame(
    points_m: Sequence[Point2D],
    max_width_px: float,
    max_height_px: float,
    left_px: float = 0,
    top_px: float = 0,
) -> PlanFrame:
    """The largest scale that fits every point in max_width_px x max_height_px."""
    xs = [x for x, _ in points_m]
    ys = [y for _, y in points_m]
    span_x, span_y = max(xs) - min(xs), max(ys) - min(ys)
    if span_x <= 0 and span_y <= 0:
        raise InputError("plan_no_extent")
    scales = []
    if span_x > 0:
        scales.append(max_width_px / span_x)
    if span_y > 0:
        scales.append(max_height_px / span_y)
    return PlanFrame(min(xs), max(ys), min(scales), left_px, top_px)


def scale_bar_m(plan_width_m: float) -> float:
    """The longest of SCALE_BAR_LENGTHS_M no more than a quarter of the plan's
    width (the shortest one if the plan is narrower than 4 m)."""
    fitting = [m for m in SCALE_BAR_LENGTHS_M if m <= plan_width_m / 4]
    return fitting[-1] if fitting else SCALE_BAR_LENGTHS_M[0]


def zone_colour(zone_index: int) -> str:
    """Colour for the zone at zone_index (0 for zone 1)."""
    return ZONE_COLOURS[zone_index % len(ZONE_COLOURS)]


def plan_svg(
    *,
    site_name: str,
    boundary_m: Sequence[Point2D],
    lawns: Sequence[tuple[str, Sequence[Point2D]]],
    zones: Sequence[Zone],
    zone_areas: Sequence[str],
    pipe: PipeEstimate,
    source_m: Point2D,
    language: str = "en",
) -> str:
    """The plan as an SVG document.

    lawns: (name, corners) for each lawn. zone_areas: the lawn name for each
    zone, in the same order as zones. pipe must come from estimate_pipe for
    the same zones.
    """
    if language not in PLAN_TEXT:
        raise InputError(
            "plan_language", language=language, options=", ".join(PLAN_TEXT)
        )
    if len(boundary_m) < 3:
        raise InputError("boundary_too_few", count=len(boundary_m))
    if len(pipe.zones) != len(zones):
        raise InputError(
            "dxf_pipe_mismatch", pipe_zones=len(pipe.zones), zones=len(zones)
        )
    if len(zone_areas) != len(zones):
        raise InputError("plan_zone_names", names=len(zone_areas), zones=len(zones))
    text = PLAN_TEXT[language]

    everything = [*boundary_m, source_m]
    everything += [p for _, corners in lawns for p in corners]
    everything += [(h.x_m, h.y_m) for zone in zones for h in zone.heads]
    plan_width_px = WIDTH_PX - 2 * MARGIN_PX
    frame = plan_frame(
        everything,
        plan_width_px,
        PLAN_MAX_HEIGHT_PX,
        left_px=MARGIN_PX,
        top_px=MARGIN_PX + TITLE_HEIGHT_PX,
    )
    plan_bottom = max(frame.to_px(p)[1] for p in everything)
    legend_top = plan_bottom + MARGIN_PX
    legend_lines = len(zones) + 3  # zones, source, supply pipe, scale bar
    height = legend_top + legend_lines * LEGEND_LINE_PX + MARGIN_PX

    out = [
        (
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{WIDTH_PX}' "
            f"height='{height:.0f}' viewBox='0 0 {WIDTH_PX} {height:.0f}' "
            "font-family='Helvetica, Arial, sans-serif'>"
        ),
        f"<rect x='0' y='0' width='{WIDTH_PX}' height='{height:.0f}' fill='#ffffff'/>",
        _text(
            MARGIN_PX, MARGIN_PX + 20, text.title.format(name=site_name), 20, bold=True
        ),
    ]

    for name, corners in lawns:
        out.append(_polygon(frame, corners, fill=LAWN_FILL, stroke=LAWN_EDGE, width=1))
    out.append(
        _polygon(frame, boundary_m, fill="none", stroke=BOUNDARY_COLOUR, width=2)
    )
    for name, corners in lawns:
        x, y = frame.to_px(label_point(corners))
        out.append(_text(x, y, name, 12, anchor="middle", colour="#4f7a3f"))

    for index, zone_pipe in enumerate(pipe.zones):
        for start, end in zone_pipe.lateral_runs:
            out.append(_line(frame, start, end, zone_colour(index), 1.5))
    for zone_pipe in pipe.zones:
        if distance_m(*zone_pipe.supply_run) > 0:  # source may sit on a head
            out.append(
                _line(frame, *zone_pipe.supply_run, SUPPLY_COLOUR, 1.5, dash=True)
            )

    # The source goes under the heads: a head often sits on the tap
    out.append(_source_square(*frame.to_px(source_m)))
    for index, zone in enumerate(zones):
        for head in zone.heads:
            x, y = frame.to_px((head.x_m, head.y_m))
            out.append(
                f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{HEAD_RADIUS_PX}' "
                f"fill='{zone_colour(index)}' stroke='#ffffff' stroke-width='1'/>"
            )

    # Legend: a key mark at x0, its words at x1
    x0, x1 = MARGIN_PX + 8, MARGIN_PX + 28
    y = legend_top + LEGEND_LINE_PX / 2
    for index, (zone, area) in enumerate(zip(zones, zone_areas, strict=True)):
        out.append(
            f"<circle cx='{x0}' cy='{y:.1f}' r='{HEAD_RADIUS_PX}' "
            f"fill='{zone_colour(index)}'/>"
        )
        words = text.zone.format(
            number=index + 1,
            area=area,
            heads=(f"{len(zone.heads)} {text.head_words[len(zone.heads) != 1]}"),
            flow=_decimal(zone.flow_lpm, 1, language),
        )
        out.append(_text(x1, y + 4, words, 12))
        y += LEGEND_LINE_PX
    out.append(_source_square(x0, y))
    out.append(_text(x1, y + 4, text.source, 12))
    y += LEGEND_LINE_PX
    out.append(
        f"<line x1='{x0 - 8}' y1='{y:.1f}' x2='{x0 + 8}' y2='{y:.1f}' "
        f"stroke='{SUPPLY_COLOUR}' stroke-width='1.5' stroke-dasharray='4 3'/>"
    )
    out.append(_text(x1, y + 4, text.supply, 12))
    y += LEGEND_LINE_PX

    bar_m = scale_bar_m(plan_width_px / frame.scale_px_per_m)
    bar_px = bar_m * frame.scale_px_per_m
    left = x0 - 8
    out.append(
        f"<path d='M {left} {y - 4:.1f} V {y + 2:.1f} H {left + bar_px:.1f} "
        f"V {y - 4:.1f}' fill='none' stroke='{TEXT_COLOUR}' stroke-width='1.5'/>"
    )
    out.append(_text(left + bar_px + 8, y + 4, text.scale.format(length=bar_m), 12))

    out.append("</svg>")
    return "\n".join(out) + "\n"


def write_plan_svg(path: str | Path, svg: str) -> Path:
    """Write an SVG made by plan_svg to path (UTF-8) and return the path."""
    path = Path(path)
    path.write_text(svg, encoding="utf-8")
    return path


def _polygon(
    frame: PlanFrame,
    corners: Sequence[Point2D],
    *,
    fill: str,
    stroke: str,
    width: float,
) -> str:
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in map(frame.to_px, corners))
    return (
        f"<polygon points='{points}' fill='{fill}' stroke='{stroke}' "
        f"stroke-width='{width}' stroke-linejoin='round'/>"
    )


def _line(
    frame: PlanFrame,
    start: Point2D,
    end: Point2D,
    colour: str,
    width: float,
    dash: bool = False,
) -> str:
    (x1, y1), (x2, y2) = frame.to_px(start), frame.to_px(end)
    dashes = " stroke-dasharray='4 3'" if dash else ""
    return (
        f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
        f"stroke='{colour}' stroke-width='{width}'{dashes}/>"
    )


def _source_square(x: float, y: float) -> str:
    half = SOURCE_SIDE_PX / 2
    return (
        f"<rect x='{x - half:.1f}' y='{y - half:.1f}' width='{SOURCE_SIDE_PX}' "
        f"height='{SOURCE_SIDE_PX}' fill='{SOURCE_COLOUR}'/>"
    )


def _text(
    x: float,
    y: float,
    words: str,
    size: int,
    *,
    anchor: str = "start",
    bold: bool = False,
    colour: str = TEXT_COLOUR,
) -> str:
    weight = " font-weight='bold'" if bold else ""
    return (
        f"<text x='{x:.1f}' y='{y:.1f}' font-size='{size}' fill='{colour}' "
        f"text-anchor='{anchor}'{weight}>{escape(words)}</text>"
    )


def label_point(corners: Sequence[Point2D]) -> Point2D:
    """Where a lawn's name is written: of a 21 x 21 grid of points across its
    x/y extent, the one inside the lawn furthest from its edge (the middle of a
    rectangle; inside the L of an L-shaped lawn, unlike its extent's middle).
    Of points equally far in, the one nearest the extent's middle."""
    xs = [x for x, _ in corners]
    ys = [y for _, y in corners]
    middle = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    grid = [
        (min(xs) + (max(xs) - min(xs)) * i / 20, min(ys) + (max(ys) - min(ys)) * j / 20)
        for j in range(21)
        for i in range(21)
    ]
    return max(
        (p for p in grid if contains(corners, p)),
        key=lambda p: (
            round(distance_to_edge_m(p, corners), 6),
            -distance_m(p, middle),
        ),
    )


def _decimal(value: float, decimals: int, language: str) -> str:
    text = f"{value:.{decimals}f}"
    return text.replace(".", ",") if language == "es" else text
