"""End to end: design and quote a garden from its site file.

Usage:
    python -m prototype.run_site data/sample-sites/example-garden.json \\
        --prices data/price-lists/example-prices.csv

Steps: measure the boundary, fit the ground plane, lay heads out on each lawn
area, split each area's heads into zones within the bucket-test flow, estimate
the pipe, check each zone's pressure and water speed, then price the design.

Writes quote.pdf, plan.dxf, heads.csv and bom.csv to output/<site file name>/
(or --out) and prints a summary. Exit code 0 if every zone passes its check,
2 if any zone fails (the files are still written, marked by a warning), and
1 if the site or price list cannot be read.

Every calculation is done by the geometry, irrigation and quote modules; this
file only passes results from one to the next.
"""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from prototype.export.csv_export import write_bom_csv, write_heads_csv
from prototype.export.dxf_export import write_plan_dxf
from prototype.geometry.measure import perimeter_m, polygon_area_m2
from prototype.geometry.plane import Plane, fit_plane
from prototype.irrigation.heads import layout_rectangle
from prototype.irrigation.pipe import PipeEstimate, ZonePipe, estimate_pipe
from prototype.irrigation.pressure_check import RunCheck, check_run
from prototype.irrigation.zones import Zone, bucket_test_flow_lpm, split_into_zones
from prototype.quote.bom import BillOfMaterials, QuoteTotals, build_bom, quote_totals
from prototype.quote.pdf_quote import format_money, format_percent, write_quote_pdf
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
        layout = layout_rectangle(
            area.width_m, area.length_m, site.head, origin_m=(area.x_m, area.y_m)
        )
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
    """Write the quote PDF, plan DXF, head and bill-of-materials CSVs to out_dir."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    zones = [z.zone for z in design.zones]
    return [
        write_quote_pdf(
            out / "quote.pdf", design.site.quote, design.bom, design.totals
        ),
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


def build_summary(design: SiteDesign) -> str:
    """The design's key figures as printable text."""
    site = design.site
    out = [
        f"Site: {site.name}",
        f"Garden: {design.garden_area_m2:.2f} m², perimeter {design.garden_perimeter_m:.2f} m",
    ]
    if design.plane is None:
        out.append(
            "Ground: fewer than 3 corner heights; pressure check assumes level ground"
        )
    else:
        direction = design.plane.downhill_direction_deg
        falls = (
            "level" if direction is None else f"falls toward {round(direction) % 360}°"
        )
        out.append(f"Ground: slope {design.plane.slope_percent:.2f} %, {falls}")
    out += [
        (
            f"Water supply: {design.supply_flow_lpm:.1f} L/min at "
            f"{site.source.pressure_kpa:.0f} kPa"
        ),
        (
            f"Watered: {design.watered_area_m2:.2f} m² in {len(site.areas)} lawn area(s), "
            f"{design.head_count} heads, {len(design.zones)} zones"
        ),
        "",
        (
            f"{'Zone':<6}{'Area':<16}{'Heads':>6}{'L/min':>8}{'Pipe m':>8}{'Rise m':>8}"
            f"{'End kPa':>9}{'m/s':>6}  Check"
        ),
    ]
    for z in design.zones:
        out.append(
            f"{z.number:<6}{z.area_name[:15]:<16}{len(z.zone.heads):>6}"
            f"{z.zone.flow_lpm:>8.1f}{z.pipe.total_m:>8.1f}{z.rise_m:>8.2f}"
            f"{z.check.end_pressure_kpa:>9.0f}{z.check.velocity_m_per_s:>6.2f}"
            f"  {_check_text(z.check)}"
        )
    currency = site.quote.currency
    pipe_line = next(
        line for line in design.bom.lines if line.item.code == site.materials.pipe_code
    )
    out += [
        "",
        (
            f"Pipe: {design.pipe.total_m:.1f} m ({design.pipe.lateral_m:.1f} m between "
            f"heads, {design.pipe.supply_m:.1f} m supply); {pipe_line.quantity} m with waste"
        ),
        (
            f"Quote total: {format_money(design.totals.total, currency)} "
            f"(subtotal {format_money(design.totals.subtotal, currency)} + tax "
            f"{format_percent(design.totals.tax_percent)} "
            f"{format_money(design.totals.tax, currency)})"
        ),
    ]
    failing = [str(z.number) for z in design.zones if not z.check.ok]
    if failing:
        out += [
            "",
            (
                f"WARNING: zone(s) {', '.join(failing)} fail the check. Fix the design "
                "(bigger pipe, fewer heads per zone) before sending this quote."
            ),
        ]
    return "\n".join(out)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Design the irrigation for a garden and write its quote."
    )
    parser.add_argument(
        "site_file", help="site JSON, e.g. data/sample-sites/example-garden.json"
    )
    parser.add_argument("--prices", required=True, help="price-list CSV")
    parser.add_argument(
        "--out", help="folder for the output files (default: output/<site file name>)"
    )
    parser.add_argument(
        "--semicolons",
        action="store_true",
        help="write CSVs with ; and decimal commas (for Excel in Spanish and similar)",
    )
    args = parser.parse_args(argv)

    try:
        site = read_site(args.site_file)
        prices = read_price_list(args.prices)
        design = design_site(site, prices)
        out_dir = Path(args.out or Path("output") / Path(args.site_file).stem)
        files = write_outputs(design, out_dir, ";" if args.semicolons else ",")
    except (OSError, ValueError, KeyError) as error:
        message = error.args[0] if isinstance(error, KeyError) else error
        print(f"Error: {message}", file=sys.stderr)
        return 1

    print(build_summary(design))
    print("\nFiles written:")
    for path in files:
        print(f"  {path}")
    return 0 if design.all_zones_ok else 2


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


def _check_text(check: RunCheck) -> str:
    problems = []
    if not check.pressure_ok:
        problems.append(f"LOW PRESSURE ({check.margin_kpa:.0f} kPa)")
    if not check.velocity_ok:
        problems.append("TOO FAST")
    return ", ".join(problems) or "OK"


if __name__ == "__main__":
    sys.exit(main())
