"""End to end: design and quote a garden from its site file.

Usage:
    python -m prototype.run_site data/sample-sites/example-garden.json \\
        --prices data/price-lists/example-prices.csv

Steps: measure the boundary, fit the ground plane, lay heads out on each lawn
area, split each area's heads into zones within the bucket-test flow, estimate
the pipe, check each zone's pressure and water speed, then price the design.

Writes quote.pdf (with the plan on its last page), plan.svg, plan.dxf,
heads.csv and bom.csv to output/<site file name>/
(or --out) and prints a summary. Exit code 0 if every zone passes its check,
2 if any zone fails (the files are still written, marked by a warning), and
1 if the site or price list cannot be read.

Every calculation is done by the geometry, irrigation and quote modules; this
file only passes results from one to the next.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from prototype.cli import first_positional, help_text, make_parser, parse_args
from prototype.export.csv_export import write_bom_csv, write_heads_csv
from prototype.export.dxf_export import write_plan_dxf
from prototype.export.svg_plan import plan_svg, write_plan_svg
from prototype.geometry.measure import perimeter_m, polygon_area_m2
from prototype.geometry.plane import Plane, fit_plane
from prototype.irrigation.heads import layout_polygon, layout_rectangle
from prototype.irrigation.pipe import PipeEstimate, ZonePipe, estimate_pipe
from prototype.irrigation.pressure_check import RunCheck, check_run
from prototype.irrigation.zones import Zone, bucket_test_flow_lpm, split_into_zones
from prototype.messages import LANGUAGES as MESSAGE_LANGUAGES
from prototype.messages import InputError, error_message
from prototype.quote.bom import BillOfMaterials, QuoteTotals, build_bom, quote_totals
from prototype.quote.pdf_quote import (
    format_fixed,
    format_money,
    format_percent,
    format_quantity,
    write_quote_pdf,
)
from prototype.quote.price_list import PriceList, read_price_list
from prototype.site import Site, read_site


@dataclass(frozen=True)
class ZoneResult:
    number: int  # 1, 2, ... across the whole site
    area_name: str
    zone: Zone
    pipe: ZonePipe
    rise_m: float  # highest head above the source; negative if all below
    check: RunCheck


@dataclass(frozen=True)
class SiteDesign:
    site: Site
    garden_area_m2: float
    garden_perimeter_m: float
    watered_area_m2: float
    plane: Plane | None  # None if fewer than 3 corners have heights
    supply_flow_lpm: float
    zones: tuple[ZoneResult, ...]
    pipe: PipeEstimate
    bom: BillOfMaterials
    totals: QuoteTotals

    @property
    def all_zones_ok(self) -> bool:
        return all(z.check.ok for z in self.zones)

    @property
    def head_count(self) -> int:
        return sum(len(z.zone.heads) for z in self.zones)


def design_site(site: Site, price_list: PriceList) -> SiteDesign:
    """Run every step for one site and collect the results."""
    corners = [(c.x_m, c.y_m) for c in site.boundary]
    plane = _ground_plane(site)
    source_xy = (site.source.x_m, site.source.y_m)
    source_z = _source_height_m(site, plane)
    supply_flow = bucket_test_flow_lpm(
        site.source.bucket_litres, site.source.bucket_seconds
    )

    area_zones: list[tuple[str, Zone]] = []
    for area in site.areas:
        if area.rectangle is not None:
            x, y, width, length = area.rectangle
            layout = layout_rectangle(width, length, site.head, origin_m=(x, y))
        else:
            layout = layout_polygon(area.corners_m, site.head)
        for zone in split_into_zones(layout.heads, supply_flow):
            area_zones.append((area.name, zone))
    zones = [zone for _, zone in area_zones]

    pipe = estimate_pipe(zones, source_xy)
    results = []
    for number, ((area_name, zone), zone_pipe) in enumerate(
        zip(area_zones, pipe.zones, strict=True), start=1
    ):
        rise = _rise_m(zone, plane, source_z)
        check = check_run(
            source_kpa=site.source.pressure_kpa,
            required_kpa=zone.required_kpa,
            elevation_gain_m=rise,
            # Whole zone flow over the whole zone's pipe: errs on the safe side,
            # as flow really drops after each head along the laterals.
            length_m=zone_pipe.total_m,
            flow_lpm=zone.flow_lpm,
            inner_diameter_mm=site.pipe.inner_diameter_mm,
            c=site.pipe.c,
        )
        results.append(ZoneResult(number, area_name, zone, zone_pipe, rise, check))

    watered = sum(polygon_area_m2(area.corners()) for area in site.areas)
    bom = build_bom(
        price_list,
        site.materials,
        zones=zones,
        pipe_length_m=pipe.total_m,
        area_m2=watered,
        pipe_waste_percent=site.pipe_waste_percent,
    )
    return SiteDesign(
        site=site,
        garden_area_m2=polygon_area_m2(corners),
        garden_perimeter_m=perimeter_m(corners),
        watered_area_m2=watered,
        plane=plane,
        supply_flow_lpm=supply_flow,
        zones=tuple(results),
        pipe=pipe,
        bom=bom,
        totals=quote_totals(bom, site.tax_percent),
    )


def write_outputs(
    design: SiteDesign, out_dir: str | Path, delimiter: str = ","
) -> list[Path]:
    """Write the quote PDF (with the plan on its last page), the plan as SVG and
    DXF, and the head and bill-of-materials CSVs to out_dir."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    site = design.site
    zones = [z.zone for z in design.zones]
    plan = plan_svg(
        site_name=site.name,
        boundary_m=[(c.x_m, c.y_m) for c in site.boundary],
        lawns=[(area.name, area.corners_m) for area in site.areas],
        zones=zones,
        zone_areas=[z.area_name for z in design.zones],
        pipe=design.pipe,
        source_m=(site.source.x_m, site.source.y_m),
        language=site.quote.language,
    )
    return [
        write_quote_pdf(
            out / "quote.pdf", site.quote, design.bom, design.totals, plan_svg=plan
        ),
        write_plan_svg(out / "plan.svg", plan),
        write_plan_dxf(
            out / "plan.dxf",
            boundary_m=[(c.x_m, c.y_m) for c in design.site.boundary],
            zones=zones,
            pipe=design.pipe,
        ),
        write_heads_csv(
            out / "heads.csv", zones, delimiter, design.site.quote.language
        ),
        write_bom_csv(
            out / "bom.csv",
            design.bom,
            design.totals,
            delimiter,
            design.site.quote.language,
        ),
    ]


@dataclass(frozen=True)
class SummaryText:
    """Every piece of fixed text in the printed summary, in one language."""

    site: str
    garden: str
    no_ground: str
    ground: str
    level: str
    falls_toward: str
    supply: str
    watered: str
    columns: tuple[
        str, ...
    ]  # zone, area, heads, L/min, pipe, rise, end kPa, m/s, check
    ok: str
    low_pressure: str
    too_fast: str
    pipe: str
    quote_total: str
    warning: str
    files_written: str


SUMMARY_TEXT = {
    "en": SummaryText(
        site="Site: {name}",
        garden="Garden: {area} m², perimeter {perimeter} m",
        no_ground="Ground: fewer than 3 corner heights; pressure check assumes level ground",
        ground="Ground: slope {slope} %, {falls}",
        level="level",
        falls_toward="falls toward {direction}°",
        supply="Water supply: {flow} L/min at {pressure} kPa",
        watered=(
            "Watered: {area} m² in {areas} lawn area(s), {heads} heads, {zones} zones"
        ),
        columns=(
            "Zone",
            "Area",
            "Heads",
            "L/min",
            "Pipe m",
            "Rise m",
            "End kPa",
            "m/s",
            "Check",
        ),
        ok="OK",
        low_pressure="LOW PRESSURE ({margin} kPa)",
        too_fast="TOO FAST",
        pipe=(
            "Pipe: {total} m ({lateral} m between heads, {supply} m supply); "
            "{ordered} m with waste"
        ),
        quote_total="Quote total: {total} (subtotal {subtotal} + tax {percent} {tax})",
        warning=(
            "WARNING: zone(s) {zones} fail the check. Fix the design "
            "(bigger pipe, fewer heads per zone) before sending this quote."
        ),
        files_written="Files written:",
    ),
    "es": SummaryText(
        site="Obra: {name}",
        garden="Jardín: {area} m², perímetro {perimeter} m",
        no_ground=(
            "Terreno: menos de 3 esquinas con altura; la verificación de presión "
            "supone terreno plano"
        ),
        ground="Terreno: pendiente {slope} %, {falls}",
        level="plano",
        falls_toward="baja hacia {direction}°",
        supply="Suministro de agua: {flow} L/min a {pressure} kPa",
        watered=(
            "Regado: {area} m² en {areas} área(s) de césped, {heads} aspersores, "
            "{zones} zonas"
        ),
        columns=(
            "Zona",
            "Área",
            "Asp.",
            "L/min",
            "Caño m",
            "Desn. m",
            "kPa fin.",
            "m/s",
            "Estado",
        ),
        ok="OK",
        low_pressure="PRESIÓN BAJA ({margin} kPa)",
        too_fast="VELOCIDAD ALTA",
        pipe=(
            "Caño: {total} m ({lateral} m entre aspersores, {supply} m de "
            "alimentación); {ordered} m con desperdicio"
        ),
        quote_total="Total del presupuesto: {total} (subtotal {subtotal} + IVA {percent} {tax})",
        warning=(
            "ATENCIÓN: la(s) zona(s) {zones} no pasan la verificación. Corregir el "
            "diseño (caño más grande, menos aspersores por zona) antes de enviar "
            "este presupuesto."
        ),
        files_written="Archivos generados:",
    ),
}


def summary_text(language: str = "en") -> SummaryText:
    """The summary's fixed text in language ("en" or "es")."""
    if language not in SUMMARY_TEXT:
        raise InputError(
            "summary_language", language=language, options=", ".join(SUMMARY_TEXT)
        )
    return SUMMARY_TEXT[language]


def build_summary(design: SiteDesign) -> str:
    """The design's key figures as printable text, in the quote's language."""
    site = design.site
    language = site.quote.language
    text = summary_text(language)

    def fixed(value: float, decimals: int) -> str:
        return format_fixed(value, decimals, language)

    def money(amount: Decimal) -> str:
        return format_money(amount, site.quote.currency, language)

    out = [
        text.site.format(name=site.name),
        text.garden.format(
            area=fixed(design.garden_area_m2, 2),
            perimeter=fixed(design.garden_perimeter_m, 2),
        ),
    ]
    if design.plane is None:
        out.append(text.no_ground)
    else:
        direction = design.plane.downhill_direction_deg
        falls = (
            text.level
            if direction is None
            else text.falls_toward.format(direction=round(direction) % 360)
        )
        out.append(
            text.ground.format(slope=fixed(design.plane.slope_percent, 2), falls=falls)
        )
    zone_h, area_h, heads_h, flow_h, pipe_h, rise_h, end_h, speed_h, check_h = (
        text.columns
    )
    out += [
        text.supply.format(
            flow=fixed(design.supply_flow_lpm, 1),
            pressure=fixed(site.source.pressure_kpa, 0),
        ),
        text.watered.format(
            area=fixed(design.watered_area_m2, 2),
            areas=len(site.areas),
            heads=design.head_count,
            zones=len(design.zones),
        ),
        "",
        (
            f"{zone_h:<6}{area_h:<16}{heads_h:>6}{flow_h:>8}{pipe_h:>8}{rise_h:>8}"
            f"{end_h:>9}{speed_h:>6}  {check_h}"
        ),
    ]
    for z in design.zones:
        out.append(
            f"{z.number:<6}{z.area_name[:15]:<16}{len(z.zone.heads):>6}"
            f"{fixed(z.zone.flow_lpm, 1):>8}{fixed(z.pipe.total_m, 1):>8}"
            f"{fixed(z.rise_m, 2):>8}{fixed(z.check.end_pressure_kpa, 0):>9}"
            f"{fixed(z.check.velocity_m_per_s, 2):>6}  {_check_text(z.check, text)}"
        )
    pipe_line = next(
        line for line in design.bom.lines if line.item.code == site.materials.pipe_code
    )
    out += [
        "",
        text.pipe.format(
            total=fixed(design.pipe.total_m, 1),
            lateral=fixed(design.pipe.lateral_m, 1),
            supply=fixed(design.pipe.supply_m, 1),
            ordered=format_quantity(pipe_line.quantity, language),
        ),
        text.quote_total.format(
            total=money(design.totals.total),
            subtotal=money(design.totals.subtotal),
            percent=format_percent(design.totals.tax_percent, language),
            tax=money(design.totals.tax),
        ),
    ]
    failing = [str(z.number) for z in design.zones if not z.check.ok]
    if failing:
        out += ["", text.warning.format(zones=", ".join(failing))]
    return "\n".join(out)


def build_parser(language: str = "en") -> argparse.ArgumentParser:
    """The command-line parser, with its --help text in language."""
    parser = make_parser("run_site", language)
    parser.add_argument("site_file", help=help_text("run_site.site_file", language))
    parser.add_argument(
        "--prices", required=True, help=help_text("run_site.prices", language)
    )
    parser.add_argument("--out", help=help_text("run_site.out", language))
    parser.add_argument(
        "--semicolons",
        action="store_true",
        help=help_text("run_site.semicolons", language),
    )
    return parser


def help_language(argv: Sequence[str] | None) -> str:
    """The language for --help and command-line errors: the named site file's,
    if one is given and its language can be read; otherwise English."""
    site_file = first_positional(argv, value_options=("--prices", "--out"))
    return error_language(site_file) if site_file else "en"


def main(argv: Sequence[str] | None = None) -> int:
    language = help_language(argv)
    args = parse_args(build_parser(language), argv, language)

    try:
        site = read_site(args.site_file)
        prices = read_price_list(args.prices)
        design = design_site(site, prices)
        out_dir = Path(args.out or Path("output") / Path(args.site_file).stem)
        files = write_outputs(design, out_dir, ";" if args.semicolons else ",")
    except (OSError, ValueError, KeyError) as error:
        language = error_language(args.site_file)
        print(f"Error: {error_message(error, language)}", file=sys.stderr)
        return 1

    print(build_summary(design))
    print("\n" + summary_text(site.quote.language).files_written)
    for path in files:
        print(f"  {path}")
    return 0 if design.all_zones_ok else 2


def error_language(site_file: str | Path) -> str:
    """The language for error messages: the site file's quote language if it can
    be read, even when the rest of the file is broken; otherwise English."""
    try:
        data = json.loads(Path(site_file).read_text(encoding="utf-8-sig"))
        language = str(data["quote"]["language"]).strip().lower()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "en"
    return language if language in MESSAGE_LANGUAGES else "en"


def _ground_plane(site: Site) -> Plane | None:
    measured = [(c.x_m, c.y_m, c.z_m) for c in site.boundary if c.z_m is not None]
    try:
        return fit_plane(measured)
    except ValueError:
        return None  # fewer than 3 heights, or all in a line


def _source_height_m(site: Site, plane: Plane | None) -> float:
    if site.source.z_m is not None:
        return site.source.z_m
    if plane is not None:
        return plane.height_at_m(site.source.x_m, site.source.y_m)
    return 0.0


def _rise_m(zone: Zone, plane: Plane | None, source_z_m: float) -> float:
    """Height of the zone's highest head above the source, from the ground plane."""
    if plane is None:
        return 0.0
    return max(plane.height_at_m(h.x_m, h.y_m) for h in zone.heads) - source_z_m


def _check_text(check: RunCheck, text: SummaryText) -> str:
    problems = []
    if not check.pressure_ok:
        problems.append(text.low_pressure.format(margin=f"{check.margin_kpa:.0f}"))
    if not check.velocity_ok:
        problems.append(text.too_fast)
    return ", ".join(problems) or text.ok


if __name__ == "__main__":
    sys.exit(main())
