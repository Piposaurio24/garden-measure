"""Field-test helper: read a garden's corner points from a CSV and print its measurements.

Usage:
    python -m prototype.field_test data/field-tests/example-garden.csv
    python -m prototype.field_test data/field-tests/example-garden.csv --language es

--language es prints the report and any error in Spanish, with decimal commas.

CSV columns (header row required, any order):
    point  optional label for the corner (A, B, ...); numbered 1, 2, ... if absent
    x_m    distance along your reference line, in metres
    y_m    distance out from the reference line at a right angle, in metres
    z_m    optional height, in metres (only differences matter, so any datum works)

List the corners in order around the boundary. Columns may be separated by commas
or semicolons; with semicolons, decimal commas (4,2) are accepted, as saved by
Excel in Spanish and many other locales.
"""

import argparse
import csv
import io
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from prototype.cli import help_text, make_parser, option_value, parse_args
from prototype.geometry.measure import (
    distance_m,
    perimeter_m,
    polygon_area_m2,
    slope_percent,
)
from prototype.geometry.plane import fit_plane
from prototype.messages import LANGUAGES, InputError, error_message
from prototype.quote.pdf_quote import format_fixed


@dataclass(frozen=True)
class ReportText:
    """Every piece of fixed text in the report, in one language."""

    titled: str
    untitled: str
    side: str
    length: str
    slope: str
    perimeter: str
    area: str
    height_range: str
    plane_needs_heights: str
    plane: str
    level: str
    falls_toward: str
    off_plane: str
    no_height: str
    up: str
    down: str
    flat: str


REPORT_TEXT = {
    "en": ReportText(
        titled="Garden: {name} ({count} points)",
        untitled="{count} points",
        side="Side",
        length="Length (m)",
        slope="Slope (%)",
        perimeter="Perimeter: {perimeter} m",
        area="Area: {area} m²",
        height_range="Height range: {range} m (lowest {low}, highest {high})",
        plane_needs_heights=(
            "Ground plane: needs heights at 3 or more points not in a line"
        ),
        plane="Ground plane: slope {slope} %, {falls}",
        level="level",
        falls_toward="falls toward {direction}° (0° = +x, 90° = +y)",
        off_plane=(
            "Points off the plane: typical {typical} m, largest {largest} m ({label})"
        ),
        no_height="no height",
        up="up",
        down="down",
        flat="flat",
    ),
    "es": ReportText(
        titled="Jardín: {name} ({count} puntos)",
        untitled="{count} puntos",
        side="Lado",
        length="Longitud (m)",
        slope="Pendiente (%)",
        perimeter="Perímetro: {perimeter} m",
        area="Área: {area} m²",
        height_range="Desnivel: {range} m (más bajo {low}, más alto {high})",
        plane_needs_heights=(
            "Plano del terreno: necesita alturas en 3 o más puntos que no estén "
            "en línea"
        ),
        plane="Plano del terreno: pendiente {slope} %, {falls}",
        level="plano",
        falls_toward="baja hacia {direction}° (0° = +x, 90° = +y)",
        off_plane=(
            "Puntos fuera del plano: típico {typical} m, máximo {largest} m ({label})"
        ),
        no_height="sin altura",
        up="sube",
        down="baja",
        flat="plano",
    ),
}


@dataclass(frozen=True)
class FieldPoint:
    label: str
    x_m: float
    y_m: float
    z_m: float | None


def read_points(path: str | Path) -> list[FieldPoint]:
    """Read corner points from a field-test CSV. Raises ValueError on bad content."""
    text = Path(path).read_text(encoding="utf-8-sig")  # -sig: tolerate Excel's BOM
    lines = text.splitlines()
    header_line = lines[0] if lines else ""
    delimiter = ";" if header_line.count(";") > header_line.count(",") else ","

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if reader.fieldnames is None:
        raise InputError("file_empty")
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames]
    for required in ("x_m", "y_m"):
        if required not in reader.fieldnames:
            raise InputError(
                "missing_column", column=required, found=", ".join(reader.fieldnames)
            )

    points: list[FieldPoint] = []
    for row in reader:
        if all(not (value or "").strip() for value in row.values()):
            continue  # blank line or a row of empty cells

        def number(column: str, row=row) -> float | None:
            raw = (row.get(column) or "").strip()
            if not raw:
                return None
            if delimiter == ";":
                raw = raw.replace(",", ".")
            try:
                return float(raw)
            except ValueError:
                raise InputError(
                    "field_not_number", line=reader.line_num, column=column, raw=raw
                ) from None

        x, y = number("x_m"), number("y_m")
        if x is None or y is None:
            raise InputError("field_xy_required", line=reader.line_num)
        label = (row.get("point") or "").strip() or str(len(points) + 1)
        points.append(FieldPoint(label, x, y, number("z_m")))
    return points


def build_report(
    points: Sequence[FieldPoint], name: str = "", language: str = "en"
) -> str:
    """Side lengths, slopes, perimeter, area and height range, as printable text
    in language ("en" or "es")."""
    text = REPORT_TEXT[language]

    def metres(value: float) -> str:
        return format_fixed(value, 2, language)

    corners = [(p.x_m, p.y_m) for p in points]
    area = polygon_area_m2(corners)  # also checks there are at least 3 points
    has_heights = any(p.z_m is not None for p in points)

    title = (
        text.titled.format(name=name, count=len(points))
        if name
        else text.untitled.format(count=len(points))
    )
    out = [title, ""]
    out.append(
        f"{text.side:<14}{text.length:>12}"
        + (f"{text.slope:>16}" if has_heights else "")
    )
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        length = distance_m((a.x_m, a.y_m), (b.x_m, b.y_m))
        row = f"{a.label + ' -> ' + b.label:<14}{metres(length):>12}"
        if has_heights:
            row += f"{_slope_text(a, b, text, language):>16}"
        out.append(row)

    out += [
        "",
        text.perimeter.format(perimeter=metres(perimeter_m(corners))),
        text.area.format(area=metres(area)),
    ]
    measured = [p for p in points if p.z_m is not None]
    if measured:
        low = min(measured, key=lambda p: p.z_m)
        high = max(measured, key=lambda p: p.z_m)
        out.append(
            text.height_range.format(
                range=metres(high.z_m - low.z_m), low=low.label, high=high.label
            )
        )
        out += _plane_lines(measured, text, language)
    return "\n".join(out)


def _plane_lines(
    measured: Sequence[FieldPoint], text: ReportText, language: str
) -> list[str]:
    """Best-fit ground plane through the points that have heights."""
    try:
        plane = fit_plane([(p.x_m, p.y_m, p.z_m) for p in measured])
    except ValueError:
        return [text.plane_needs_heights]
    direction = plane.downhill_direction_deg
    falls = (
        text.level
        if direction is None
        # round first, so 359.6 shows as 0, not 360
        else text.falls_toward.format(direction=round(direction) % 360)
    )
    worst = max(range(len(measured)), key=lambda i: abs(plane.residuals_m[i]))
    return [
        text.plane.format(
            slope=format_fixed(plane.slope_percent, 2, language), falls=falls
        ),
        text.off_plane.format(
            typical=format_fixed(plane.rms_residual_m, 2, language),
            largest=format_fixed(plane.max_residual_m, 2, language),
            label=measured[worst].label,
        ),
    ]


def _slope_text(a: FieldPoint, b: FieldPoint, text: ReportText, language: str) -> str:
    if a.z_m is None or b.z_m is None:
        return text.no_height
    percent = slope_percent((a.x_m, a.y_m, a.z_m), (b.x_m, b.y_m, b.z_m))
    direction = text.up if b.z_m > a.z_m else text.down if b.z_m < a.z_m else text.flat
    return f"{format_fixed(percent, 2, language)} {direction}"


def build_parser(language: str = "en") -> argparse.ArgumentParser:
    """The command-line parser, with its --help text in language."""
    parser = make_parser("field_test", language)
    parser.add_argument("csv_file", help=help_text("field_test.csv_file", language))
    parser.add_argument(
        "--language",
        choices=LANGUAGES,
        default="en",
        help=help_text("field_test.language", language),
    )
    return parser


def help_language(argv: Sequence[str] | None) -> str:
    """The language for --help and command-line errors: the --language given,
    if it is available; otherwise English. Read before the command line is
    parsed, so it applies wherever --language appears."""
    language = option_value(argv, "--language")
    return language if language in LANGUAGES else "en"


def main(argv: Sequence[str] | None = None) -> int:
    language = help_language(argv)
    args = parse_args(build_parser(language), argv, language)
    try:
        points = read_points(args.csv_file)
        print(
            build_report(points, name=Path(args.csv_file).name, language=args.language)
        )
    except (OSError, ValueError) as error:
        print(f"Error: {error_message(error, args.language)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
