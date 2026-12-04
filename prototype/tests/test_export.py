"""Hand-checked cases for prototype.export (DXF and CSV).

Design used throughout: the 10 m x 10 m lawn from test_zones.py and
test_pipe.py, water source at (0, 0), 3 zones:
    zone 1: (0,0) 90°  2.5 L/min   (5,0) 180° 5   (10,0) 90° 2.5   (0,5) 180° 5
    zone 2: (5,5) 360° 10          (10,5) 180° 5  (0,10) 90° 2.5
    zone 3: (5,10) 180° 5          (10,10) 90° 2.5
Pipe (test_pipe.py): laterals 15 + 12.071 + 5 m in 3 + 2 + 1 runs; supply
0 (source is on a zone 1 head, so no line) + 7.071 + 11.180 m; total 50.322 m.
Quote (test_bom.py): subtotal 641.75, tax 21 % 134.77, total 776.52.
"""

import csv
from math import sqrt

import ezdxf
import pytest

from prototype.export.csv_export import (
    bom_rows,
    format_number,
    head_rows,
    write_bom_csv,
    write_heads_csv,
)
from prototype.export.dxf_export import write_plan_dxf, zone_colour
from prototype.geometry.measure import distance_m
from prototype.irrigation.pipe import estimate_pipe, spanning_tree_runs
from prototype.quote.bom import quote_totals
from prototype.tests.test_bom import ZONES
from prototype.tests.test_pdf_quote import BOM, TOTALS

PIPE = estimate_pipe(ZONES, source_xy_m=(0, 0))
BOUNDARY = [(0, 0), (10, 0), (10, 10), (0, 10)]


# --- pipe runs (needed by the DXF) ---


def test_spanning_tree_runs_of_zone_1():
    # (0,0) joins (5,0) and (0,5); (5,0) joins (10,0). As unordered pairs:
    runs = spanning_tree_runs([(0, 0), (5, 0), (10, 0), (0, 5)])
    assert {frozenset(run) for run in runs} == {
        frozenset({(0, 0), (5, 0)}),
        frozenset({(5, 0), (10, 0)}),
        frozenset({(0, 0), (0, 5)}),
    }


def test_supply_runs_go_from_source_to_nearest_head():
    assert [z.supply_run for z in PIPE.zones] == [
        ((0, 0), (0, 0)),
        ((0, 0), (5, 5)),
        ((0, 0), (5, 10)),
    ]


# --- DXF ---


@pytest.fixture
def dxf(tmp_path):
    path = write_plan_dxf(
        tmp_path / "plan.dxf", boundary_m=BOUNDARY, zones=ZONES, pipe=PIPE
    )
    return ezdxf.readfile(path)


def test_dxf_is_in_metres(dxf):
    assert dxf.header["$INSUNITS"] == 6  # 6 = metres in the DXF standard


def test_dxf_boundary(dxf):
    (boundary,) = dxf.modelspace().query('LWPOLYLINE[layer=="BOUNDARY"]')
    assert boundary.closed
    assert [tuple(p) for p in boundary.get_points("xy")] == BOUNDARY


def test_dxf_heads_and_labels(dxf):
    msp = dxf.modelspace()
    heads = msp.query('CIRCLE[layer=="HEADS"]')
    # 9 heads; colour per zone: 4 in zone 1, 3 in zone 2, 2 in zone 3
    assert len(heads) == 9
    assert [h.dxf.color for h in heads] == [zone_colour(0)] * 4 + [
        zone_colour(1)
    ] * 3 + [zone_colour(2)] * 2
    assert {(h.dxf.center.x, h.dxf.center.y) for h in heads} == {
        (x, y) for x in (0, 5, 10) for y in (0, 5, 10)
    }
    labels = [t.dxf.text for t in msp.query('TEXT[layer=="ZONE-LABELS"]')]
    assert labels == ["Z1"] * 4 + ["Z2"] * 3 + ["Z3"] * 2


def test_dxf_pipe_matches_the_estimate(dxf):
    msp = dxf.modelspace()

    def total_length(layer):
        lines = msp.query(f'LINE[layer=="{layer}"]')
        return len(lines), sum(
            distance_m(line.dxf.start, line.dxf.end) for line in lines
        )

    # Laterals: 3 + 2 + 1 = 6 runs, 25 + sqrt(50) = 32.071 m
    assert total_length("PIPE-LATERAL") == (6, pytest.approx(25 + sqrt(50)))
    # Supply: zone 1's is 0 m and not drawn; 2 lines, sqrt(50) + sqrt(125) = 18.251 m
    assert total_length("PIPE-SUPPLY") == (2, pytest.approx(sqrt(50) + sqrt(125)))


def test_dxf_source(dxf):
    (source,) = dxf.modelspace().query('CIRCLE[layer=="SOURCE"]')
    assert (source.dxf.center.x, source.dxf.center.y) == (0, 0)


def test_dxf_rejects_pipe_for_other_zones(tmp_path):
    with pytest.raises(ValueError, match="estimate the pipe for these zones"):
        write_plan_dxf(
            tmp_path / "plan.dxf", boundary_m=BOUNDARY, zones=ZONES[:2], pipe=PIPE
        )


def test_dxf_rejects_short_boundary(tmp_path):
    with pytest.raises(ValueError, match="at least 3"):
        write_plan_dxf(
            tmp_path / "plan.dxf", boundary_m=[(0, 0), (1, 0)], zones=ZONES, pipe=PIPE
        )


# --- CSV ---


def test_format_number():
    assert format_number(1234.5, 2, ",") == "1234.50"
    assert format_number(1234.5, 2, ";") == "1234,50"
    assert format_number(-0.001, 2, ",") == "0.00"  # no "-0.00"
    assert format_number(90.0, 0, ",") == "90"


def test_head_rows():
    rows = head_rows(ZONES)
    assert len(rows) == 9
    assert rows[0] == ["1", "1", "0.00", "0.00", "90", "2.50", "200.0"]
    assert rows[4] == ["2", "1", "5.00", "5.00", "360", "10.00", "200.0"]
    assert rows[-1] == ["3", "2", "10.00", "10.00", "90", "2.50", "200.0"]


def test_head_rows_with_decimal_commas():
    assert head_rows(ZONES, ";")[0] == ["1", "1", "0,00", "0,00", "90", "2,50", "200,0"]


def test_bom_rows():
    assert bom_rows(BOM, TOTALS) == [
        ["HEAD", "Spray head", "9", "each", "8.50", "76.50"],
        ["VALVE", "Valve", "3", "each", "32.00", "96.00"],
        ["CTRL", "Controller", "1", "each", "120.00", "120.00"],
        ["PIPE", "PE pipe", "55", "m", "1.35", "74.25"],
        ["LABOUR", "Labour", "100", "m²", "2.75", "275.00"],  # as on the quote
        ["", "Subtotal", "", "", "", "641.75"],
        ["", "Tax (21 %)", "", "", "", "134.77"],
        ["", "Total", "", "", "", "776.52"],
    ]


def test_bom_rows_in_spanish():
    # Units as on the Spanish quote ("each" -> "unid.", "m2" -> "m²"), totals
    # rows with the quote's Spanish labels. Codes and descriptions unchanged.
    # Numbers follow the delimiter: "," keeps decimal points.
    assert bom_rows(BOM, TOTALS, language="es") == [
        ["HEAD", "Spray head", "9", "unid.", "8.50", "76.50"],
        ["VALVE", "Valve", "3", "unid.", "32.00", "96.00"],
        ["CTRL", "Controller", "1", "unid.", "120.00", "120.00"],
        ["PIPE", "PE pipe", "55", "m", "1.35", "74.25"],
        ["LABOUR", "Labour", "100", "m²", "2.75", "275.00"],
        ["", "Subtotal", "", "", "", "641.75"],
        ["", "IVA (21 %)", "", "", "", "134.77"],
        ["", "Total", "", "", "", "776.52"],
    ]


def test_bom_totals_rows_in_spanish_with_semicolons():
    assert bom_rows(BOM, TOTALS, ";", "es")[5:] == [
        ["", "Subtotal", "", "", "", "641,75"],
        ["", "IVA (21 %)", "", "", "", "134,77"],
        ["", "Total", "", "", "", "776,52"],
    ]


def test_spanish_tax_label_uses_a_decimal_comma():
    # 10.5 % tax on 641.75 = 67.38375 -> 67.38; label "IVA (10,5 %)"
    totals = quote_totals(BOM, tax_percent=10.5)
    tax_row = bom_rows(BOM, totals, ";", "es")[6]
    assert tax_row == ["", "IVA (10,5 %)", "", "", "", "67,38"]


def test_heads_csv_file(tmp_path):
    path = write_heads_csv(tmp_path / "heads.csv", ZONES)
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # UTF-8 byte-order mark, for Excel
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))
    assert rows[0] == [
        "zone",
        "head",
        "x_m",
        "y_m",
        "arc_deg",
        "flow_lpm",
        "required_kpa",
    ]
    assert rows[1:] == head_rows(ZONES)


def test_bom_csv_file_with_semicolons(tmp_path):
    path = write_bom_csv(tmp_path / "bom.csv", BOM, TOTALS, delimiter=";")
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file, delimiter=";"))
    assert rows[0] == ["code", "description", "quantity", "unit", "unit_price", "total"]
    assert rows[-1] == ["", "Total", "", "", "", "776,52"]


def test_bad_delimiter_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="Delimiter"):
        write_heads_csv(tmp_path / "heads.csv", ZONES, delimiter="\t")


def read_csv(path, delimiter):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.reader(file, delimiter=delimiter))


def test_heads_csv_in_spanish(tmp_path):
    # Spanish column names; the rows themselves are numbers, same as English
    path = write_heads_csv(tmp_path / "heads.csv", ZONES, ";", "es")
    rows = read_csv(path, ";")
    assert rows[0] == [
        "zona",
        "aspersor",
        "x_m",
        "y_m",
        "arco_grados",
        "caudal_lpm",
        "presión_requerida_kpa",
    ]
    assert rows[1:] == head_rows(ZONES, ";")


def test_bom_csv_in_spanish(tmp_path):
    path = write_bom_csv(tmp_path / "bom.csv", BOM, TOTALS, ";", "es")
    rows = read_csv(path, ";")
    assert rows[0] == [
        "código",
        "descripción",
        "cantidad",
        "unidad",
        "precio_unitario",
        "total",
    ]
    assert rows[1] == ["HEAD", "Spray head", "9", "unid.", "8,50", "76,50"]
    assert rows[-1] == ["", "Total", "", "", "", "776,52"]


def test_csv_unknown_language_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="'fr' is not available; use one of en, es"):
        write_heads_csv(tmp_path / "heads.csv", ZONES, language="fr")
