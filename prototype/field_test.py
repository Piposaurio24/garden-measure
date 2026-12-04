"""Field-test helper: read a garden's corner points from a CSV and print its measurements.

Usage:
    python -m prototype.field_test data/field-tests/example-garden.csv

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

from prototype.geometry.measure import (
    distance_m,
    perimeter_m,
    polygon_area_m2,
    slope_percent,
)
from prototype.geometry.plane import fit_plane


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
        raise ValueError("The file is empty.")
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames]
    for required in ("x_m", "y_m"):
        if required not in reader.fieldnames:
            raise ValueError(
                f"Missing column '{required}'. Found: {', '.join(reader.fieldnames)}."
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
                raise ValueError(
                    f"line {reader.line_num}, column {column}: '{raw}' is not a number."
                ) from None

        x, y = number("x_m"), number("y_m")
        if x is None or y is None:
            raise ValueError(f"line {reader.line_num}: x_m and y_m are both required.")
        label = (row.get("point") or "").strip() or str(len(points) + 1)
        points.append(FieldPoint(label, x, y, number("z_m")))
    return points


def build_report(points: Sequence[FieldPoint], name: str = "") -> str:
    """Side lengths, slopes, perimeter, area and height range, as printable text."""
    corners = [(p.x_m, p.y_m) for p in points]
    area = polygon_area_m2(corners)  # also checks there are at least 3 points
    has_heights = any(p.z_m is not None for p in points)

    title = (
        f"Garden: {name} ({len(points)} points)" if name else f"{len(points)} points"
    )
    out = [title, ""]
    out.append(
        f"{'Side':<14}{'Length (m)':>12}"
        + (f"{'Slope (%)':>16}" if has_heights else "")
    )
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        row = f"{a.label + ' -> ' + b.label:<14}{distance_m((a.x_m, a.y_m), (b.x_m, b.y_m)):>12.2f}"
        if has_heights:
            row += f"{_slope_text(a, b):>16}"
        out.append(row)

    out += ["", f"Perimeter: {perimeter_m(corners):.2f} m", f"Area: {area:.2f} m²"]
    measured = [p for p in points if p.z_m is not None]
    if measured:
        low = min(measured, key=lambda p: p.z_m)
        high = max(measured, key=lambda p: p.z_m)
        out.append(
            f"Height range: {high.z_m - low.z_m:.2f} m (lowest {low.label}, highest {high.label})"
        )
        out += _plane_lines(measured)
    return "\n".join(out)


def _plane_lines(measured: Sequence[FieldPoint]) -> list[str]:
    """Best-fit ground plane through the points that have heights."""
    try:
        plane = fit_plane([(p.x_m, p.y_m, p.z_m) for p in measured])
    except ValueError:
        return ["Ground plane: needs heights at 3 or more points not in a line"]
    direction = plane.downhill_direction_deg
    falls = (
        "level"
        if direction is None
        # round first, so 359.6 shows as 0, not 360
        else f"falls toward {round(direction) % 360}° (0° = +x, 90° = +y)"
    )
    worst = max(range(len(measured)), key=lambda i: abs(plane.residuals_m[i]))
    off_plane = (
        f"Points off the plane: typical {plane.rms_residual_m:.2f} m, "
        f"largest {plane.max_residual_m:.2f} m ({measured[worst].label})"
    )
    return [f"Ground plane: slope {plane.slope_percent:.2f} %, {falls}", off_plane]


def _slope_text(a: FieldPoint, b: FieldPoint) -> str:
    if a.z_m is None or b.z_m is None:
        return "no height"
    percent = slope_percent((a.x_m, a.y_m, a.z_m), (b.x_m, b.y_m, b.z_m))
    direction = "up" if b.z_m > a.z_m else "down" if b.z_m < a.z_m else "flat"
    return f"{percent:.2f} {direction}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Print measurements for a garden from a CSV of corner points."
    )
    parser.add_argument("csv_file", help="path to the field-test CSV")
    args = parser.parse_args(argv)
    try:
        points = read_points(args.csv_file)
        print(build_report(points, name=Path(args.csv_file).name))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
