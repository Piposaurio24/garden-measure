"""End-to-end check of prototype.run_site on data/sample-sites/example-garden.json,
worked by hand step by step.

Ground: corner heights lie exactly on z = 1.0 - 0.01 x + 0.02 y, e.g.
    C (10, 4): 1.0 - 0.10 + 0.08 = 0.98.  Slope sqrt(0.01² + 0.02²) = 2.236 %.
Garden (L shape A-F): 10 x 4 + 4 x 6 = 64 m²; perimeter 10+4+6+6+4+10 = 40 m.
Supply: 10 L in 30 s = 20 L/min, at 300 kPa from (0, 0); source height 1.00 m.

Front lawn 10 x 4 at (0, 0), radius-5 m heads (10 L/min full circle):
    columns ceil(10/5)+1 = 3 at 5 m; rows ceil(4/5)+1 = 2 at 4 m
    6 heads: 4 corners x 2.5 + 2 edges x 5 = 20 L/min -> fits one zone
Side lawn 4 x 5 at (0, 5):
    columns ceil(4/5)+1 = 2 at 4 m; rows ceil(5/5)+1 = 2 at 5 m
    4 corner heads x 2.5 = 10 L/min -> one zone
10 heads, 2 zones; watered area 40 + 20 = 60 m².

Pipe (spanning tree + supply from (0, 0)):
    zone 1: 3 uprights of 4 m + 2 links of 5 m = 22 m; supply 0 (tap on a head)
    zone 2: 2 sides of 4 m + 1 of 5 m = 13 m; supply to (0, 5) = 5 m -> 18 m
    total 40 m (35 between heads + 5 supply); + 10 % = 44 m
Rise to each zone's highest head (height from the plane, minus 1.00 m):
    zone 1: (0, 4) at 1.08 -> 0.08 m;   zone 2: (0, 10) at 1.20 -> 0.20 m
Pressure check, 20 mm bore, C = 140, Hazen-Williams
    h_f = 10.67 L Q^1.852 / (C^1.852 d^4.8704):
    zone 1: Q = 20/60000 = 3.333e-4 m³/s, Q^1.852 = 3.634e-7,
            C^1.852 = 9432.6, d^4.8704 = 0.02^4.8704 = 5.313e-9
            h_f = 10.67 x 22 x 3.634e-7 / (9432.6 x 5.313e-9) = 1.702 m
            end = 300 - (1.702 + 0.08) x 9.80665 = 282.52 kPa (needs 200: OK)
            speed = 3.333e-4 / (pi x 0.01²) = 1.061 m/s (limit 1.5: OK)
    zone 2: half the flow over 18 m instead of 22:
            h_f = 1.702 x 18/22 x 0.5^1.852 (= 0.2770) = 0.3858 m
            end = 300 - (0.3858 + 0.20) x 9.80665 = 294.26 kPa; speed 0.531 m/s
Quote with the example price list:
    heads 10 x 8.50 = 85.00; valves 2 x 32.00 = 64.00; controller 120.00;
    pipe 44 x 1.35 = 59.40; labour 60 x 2.75 = 165.00
    subtotal 493.40; tax 21 % = 103.614 -> 103.61; total 597.01
"""

import json
from decimal import Decimal
from pathlib import Path

import ezdxf
import pytest

from prototype.quote.pdf_quote import write_quote_pdf
from prototype.quote.price_list import read_price_list
from prototype.run_site import build_summary, design_site, main
from prototype.site import read_site

ROOT = Path(__file__).parents[2]
SITE_FILE = ROOT / "data" / "sample-sites" / "example-garden.json"
PRICES_FILE = ROOT / "data" / "price-lists" / "example-prices.csv"


@pytest.fixture(scope="module")
def design():
    return design_site(read_site(SITE_FILE), read_price_list(PRICES_FILE))


def test_garden_and_ground(design):
    assert design.garden_area_m2 == pytest.approx(64)
    assert design.garden_perimeter_m == pytest.approx(40)
    assert design.plane.slope_percent == pytest.approx(2.236, abs=0.001)
    assert design.plane.max_residual_m == pytest.approx(0, abs=1e-9)


def test_heads_and_zones(design):
    assert design.supply_flow_lpm == pytest.approx(20)
    assert design.watered_area_m2 == pytest.approx(60)
    assert design.head_count == 10
    assert [z.area_name for z in design.zones] == ["Front lawn", "Side lawn"]
    assert [len(z.zone.heads) for z in design.zones] == [6, 4]
    assert [z.zone.flow_lpm for z in design.zones] == pytest.approx([20, 10])


def test_pipe(design):
    assert [z.pipe.lateral_m for z in design.zones] == pytest.approx([22, 13])
    assert [z.pipe.supply_m for z in design.zones] == pytest.approx([0, 5])
    assert design.pipe.total_m == pytest.approx(40)


def test_pressure_check(design):
    assert [z.rise_m for z in design.zones] == pytest.approx([0.08, 0.20])
    zone1, zone2 = (z.check for z in design.zones)
    assert zone1.friction_loss_m == pytest.approx(1.702, abs=0.001)
    assert zone1.end_pressure_kpa == pytest.approx(282.52, abs=0.01)
    assert zone1.velocity_m_per_s == pytest.approx(1.061, abs=0.001)
    assert zone2.friction_loss_m == pytest.approx(0.3858, abs=0.0001)
    assert zone2.end_pressure_kpa == pytest.approx(294.26, abs=0.01)
    assert design.all_zones_ok


def test_quote(design):
    quantities = {line.item.code: line.quantity for line in design.bom.lines}
    assert quantities == {
        "HEAD-SPRAY-5": 10,
        "VALVE-25": 2,
        "CTRL-6": 1,
        "PIPE-PE-25": 44,
        "LABOUR-INSTALL": 60,
    }
    assert design.totals.subtotal == Decimal("493.40")
    assert design.totals.tax == Decimal("103.61")
    assert design.totals.total == Decimal("597.01")


def test_summary(design):
    summary = build_summary(design)
    assert "Garden: 64.00 m², perimeter 40.00 m" in summary
    assert "Ground: slope 2.24 %" in summary
    assert "10 heads, 2 zones" in summary
    assert "40.0 m (35.0 m between heads, 5.0 m supply); 44 m with waste" in summary
    assert "Quote total: $ 597.01" in summary
    assert "WARNING" not in summary


def test_main_writes_every_file(tmp_path, capsys):
    out = tmp_path / "out"
    code = main([str(SITE_FILE), "--prices", str(PRICES_FILE), "--out", str(out)])
    assert code == 0
    for name in ("quote.pdf", "plan.svg", "plan.dxf", "heads.csv", "bom.csv"):
        assert (out / name).stat().st_size > 0, name
    assert (out / "quote.pdf").read_bytes().startswith(b"%PDF-")
    heads = (
        ezdxf.readfile(out / "plan.dxf").modelspace().query('CIRCLE[layer=="HEADS"]')
    )
    assert len(heads) == 10
    assert (out / "plan.svg").read_text(encoding="utf-8").count(
        "stroke='#ffffff'"
    ) == 10
    assert "Quote total: $ 597.01" in capsys.readouterr().out


def test_main_semicolons(tmp_path):
    out = tmp_path / "out"
    main(
        [
            str(SITE_FILE),
            "--prices",
            str(PRICES_FILE),
            "--out",
            str(out),
            "--semicolons",
        ]
    )
    bom = (out / "bom.csv").read_text(encoding="utf-8-sig")
    assert ";Total;;;;597,01" in bom


def test_failing_zone_warns_and_exits_2(tmp_path, capsys):
    # Same site with a 10 mm bore: zone 1 speed 1.061 x (20/10)² = 4.24 m/s > 1.5
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    data["pipe"]["inner_diameter_mm"] = 10
    site_file = tmp_path / "narrow.json"
    site_file.write_text(json.dumps(data), encoding="utf-8")
    code = main(
        [str(site_file), "--prices", str(PRICES_FILE), "--out", str(tmp_path / "o")]
    )
    output = capsys.readouterr().out
    assert code == 2
    assert "TOO FAST" in output
    assert "WARNING: zone(s) 1" in output
    assert (tmp_path / "o" / "quote.pdf").exists()  # still written, but flagged


def test_unknown_price_code_is_a_clean_error(tmp_path, capsys):
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    data["materials"]["valve_code"] = "NO-SUCH-VALVE"
    site_file = tmp_path / "bad.json"
    site_file.write_text(json.dumps(data), encoding="utf-8")
    code = main(
        [str(site_file), "--prices", str(PRICES_FILE), "--out", str(tmp_path / "o")]
    )
    assert code == 1
    assert "NO-SUCH-VALVE" in capsys.readouterr().err


def test_without_heights_assumes_level_ground(tmp_path, capsys):
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    for corner in data["boundary"]:
        del corner["z_m"]
    site_file = tmp_path / "flat.json"
    site_file.write_text(json.dumps(data), encoding="utf-8")
    design = design_site(read_site(site_file), read_price_list(PRICES_FILE))
    assert design.plane is None
    assert [z.rise_m for z in design.zones] == [0, 0]
    assert "assumes level ground" in build_summary(design)


def test_spanish_quote_end_to_end(tmp_path):
    # Same site with "language": "es": the PDF total 597.01 reads "$ 597,01"
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    data["quote"]["language"] = "es"
    site_file = tmp_path / "es.json"
    site_file.write_text(json.dumps(data), encoding="utf-8")
    design = design_site(read_site(site_file), read_price_list(PRICES_FILE))
    path = write_quote_pdf(
        tmp_path / "q.pdf", design.site.quote, design.bom, design.totals, compress=False
    )
    text = path.read_bytes()
    assert b"(PRESUPUESTO)" in text
    assert b"($ 597,01)" in text


def test_spanish_site_writes_spanish_csv_totals(tmp_path):
    # Sample site totals (worked above): tax 103.61, total 597.01
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    data["quote"]["language"] = "es"
    site_file = tmp_path / "es.json"
    site_file.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "out"
    main(
        [
            str(site_file),
            "--prices",
            str(PRICES_FILE),
            "--out",
            str(out),
            "--semicolons",
        ]
    )
    bom = (out / "bom.csv").read_text(encoding="utf-8-sig")
    assert ";IVA (21 %);;;;103,61" in bom
    assert "HEAD-SPRAY-5;Pop-up spray head 5 m radius;10;unid.;8,50;85,00" in bom
    assert "LABOUR-INSTALL;Installation labour;60;m²;2,75;165,00" in bom
    assert ";Total;;;;597,01" in bom
    assert "Tax" not in bom
    assert bom.startswith("código;descripción;cantidad;unidad;precio_unitario;total")
    heads = (out / "heads.csv").read_text(encoding="utf-8-sig")
    assert heads.startswith(
        "zona;aspersor;x_m;y_m;arco_grados;caudal_lpm;presión_requerida_kpa"
    )


def spanish_site_file(tmp_path, **pipe):
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    data["quote"]["language"] = "es"
    data["pipe"].update(pipe)
    site_file = tmp_path / "es.json"
    site_file.write_text(json.dumps(data), encoding="utf-8")
    return site_file


def test_summary_in_spanish(tmp_path):
    # Same figures as worked above, written with decimal commas
    site_file = spanish_site_file(tmp_path)
    summary = build_summary(
        design_site(read_site(site_file), read_price_list(PRICES_FILE))
    )
    for line in [
        "Obra: Example garden",
        "Jardín: 64,00 m², perímetro 40,00 m",
        "Terreno: pendiente 2,24 %, baja hacia 297°",
        "Suministro de agua: 20,0 L/min a 300 kPa",
        "Regado: 60,00 m² en 2 área(s) de césped, 10 aspersores, 2 zonas",
        (
            "Caño: 40,0 m (35,0 m entre aspersores, 5,0 m de alimentación); "
            "44 m con desperdicio"
        ),
        "Total del presupuesto: $ 597,01 (subtotal $ 493,40 + IVA 21 % $ 103,61)",
    ]:
        assert line in summary, line
    # Zone 1: 20,0 L/min, 22,0 m, rise 0,08 m, 283 kPa, 1,06 m/s
    zone1 = next(row for row in summary.splitlines() if row.startswith("1 "))
    assert zone1.split()[-6:] == ["20,0", "22,0", "0,08", "283", "1,06", "OK"]
    assert "Quote total" not in summary


def test_spanish_warning_and_file_list(tmp_path, capsys):
    # 10 mm bore: zone 1 at 4,24 m/s (see test_failing_zone_warns_and_exits_2)
    site_file = spanish_site_file(tmp_path, inner_diameter_mm=10)
    code = main(
        [str(site_file), "--prices", str(PRICES_FILE), "--out", str(tmp_path / "o")]
    )
    output = capsys.readouterr().out
    assert code == 2
    assert "VELOCIDAD ALTA" in output
    assert "ATENCIÓN: la(s) zona(s) 1" in output
    assert "Archivos generados:" in output
    assert "Files written" not in output


# --- error messages ---


def run_with_site_text(tmp_path, capsys, text, prices=PRICES_FILE):
    site_file = tmp_path / "site.json"
    site_file.write_text(text, encoding="utf-8")
    code = main([str(site_file), "--prices", str(prices), "--out", str(tmp_path / "o")])
    return code, capsys.readouterr().err


def site_text(**changes) -> str:
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    for path, value in changes.items():
        section, key = path.split("__")
        data[section][key] = value
    return json.dumps(data)


def test_spanish_site_gives_spanish_field_errors(tmp_path, capsys):
    text = site_text(quote__language="es", head__radius_m=0)
    code, err = run_with_site_text(tmp_path, capsys, text)
    assert code == 1
    assert err.strip() == "Error: head.radius_m: debe ser mayor que 0; es 0."


def test_spanish_site_gives_spanish_price_list_errors(tmp_path, capsys):
    text = site_text(quote__language="es", materials__valve_code="NO-EXISTE")
    code, err = run_with_site_text(tmp_path, capsys, text)
    assert code == 1
    assert "No hay ningún ítem con código 'NO-EXISTE' en la lista de precios." in err


def test_spanish_missing_price_file(tmp_path, capsys):
    missing = tmp_path / "no-prices.csv"
    code, err = run_with_site_text(
        tmp_path, capsys, site_text(quote__language="es"), prices=missing
    )
    assert code == 1
    assert err.strip() == f"Error: No se encontró el archivo: {missing}"


def test_english_site_gives_english_errors(tmp_path, capsys):
    _code, err = run_with_site_text(tmp_path, capsys, site_text(head__radius_m=0))
    assert err.strip() == "Error: head.radius_m: must be more than 0, got 0."


def test_broken_json_falls_back_to_english(tmp_path, capsys):
    # The language cannot be read from a file that is not JSON
    code, err = run_with_site_text(tmp_path, capsys, '{"quote": {"language": "es"},}')
    assert code == 1
    assert err.startswith("Error: Not valid JSON:")


def test_missing_site_file_is_english(tmp_path, capsys):
    missing = tmp_path / "nope.json"
    code = main([str(missing), "--prices", str(PRICES_FILE)])
    assert code == 1
    assert capsys.readouterr().err.strip() == f"Error: File not found: {missing}"


@pytest.mark.parametrize(
    "text",
    [
        '{"quote": {"language": "es"}}',  # language readable, everything else missing
        '{"quote": {"language": "ES"}, "name": 5}',
    ],
)
def test_language_is_read_even_from_an_incomplete_site(tmp_path, capsys, text):
    code, err = run_with_site_text(tmp_path, capsys, text)
    assert code == 1
    assert ": falta." in err or "se esperaba" in err


def test_unknown_site_language_error_is_english(tmp_path, capsys):
    # "pt" is not available, so the message about it is in English
    _code, err = run_with_site_text(tmp_path, capsys, site_text(quote__language="pt"))
    assert "quote.language: 'pt' is not available; use one of en, es." in err


# --- data/sample-sites/l-shaped-garden.json: the same L as one lawn by corners ---
# Heads, row by row, as worked in test_heads.test_layout_l_shaped_lawn:
#   (0,0) 2.5, (5,0) 5, (10,0) 2.5, (4,4) 7.5, (7,4) 5, (10,4) 2.5, (0,5) 5,
#   (4,7) 5, (0,10) 2.5, (4,10) 2.5 L/min: 10 heads, 40 L/min.
# Zones within the 20 L/min supply, taking heads in that order:
#   zone 1: 2.5 + 5 + 2.5 + 7.5 = 17.5 (adding 5 would make 22.5)
#   zone 2: 5 + 2.5 + 5 + 5 + 2.5 = 20
#   zone 3: the last head, 2.5
# Watered area: the whole L, 64 m².

L_SITE_FILE = ROOT / "data" / "sample-sites" / "l-shaped-garden.json"


def test_l_shaped_lawn_by_corners():
    design = design_site(read_site(L_SITE_FILE), read_price_list(PRICES_FILE))
    assert design.watered_area_m2 == pytest.approx(64)
    assert design.head_count == 10
    assert [len(z.zone.heads) for z in design.zones] == [4, 5, 1]
    assert [z.zone.flow_lpm for z in design.zones] == pytest.approx([17.5, 20, 2.5])
    assert [z.area_name for z in design.zones] == ["L lawn"] * 3
    assert design.all_zones_ok


def test_l_shaped_site_writes_its_plan(tmp_path, capsys):
    out = tmp_path / "out"
    code = main([str(L_SITE_FILE), "--prices", str(PRICES_FILE), "--out", str(out)])
    assert code == 0
    plan = (out / "plan.svg").read_text(encoding="utf-8")
    assert "Irrigation plan: L-shaped garden" in plan
    assert "Zone 3: L lawn, 1 head, 2.5 L/min" in plan
