"""Cases for prototype.site (reading site files).

Expected values are read straight off data/sample-sites/example-garden.json or
the JSON written in each test.
"""

import json
from datetime import date
from pathlib import Path

import pytest

from prototype.site import read_site

EXAMPLE = Path(__file__).parents[2] / "data" / "sample-sites" / "example-garden.json"


def example_data() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def write(tmp_path, data) -> Path:
    path = tmp_path / "site.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_reads_example_site():
    site = read_site(EXAMPLE)
    assert site.name == "Example garden"
    assert [c.label for c in site.boundary] == ["A", "B", "C", "D", "E", "F"]
    assert site.boundary[2].z_m == pytest.approx(0.98)
    assert site.source.pressure_kpa == 300
    assert site.source.z_m is None
    assert site.head.radius_m == 5
    assert [a.name for a in site.areas] == ["Front lawn", "Side lawn"]
    assert site.pipe.inner_diameter_mm == 20
    assert site.materials.labour_code == "LABOUR-INSTALL"
    assert site.quote.issue_date == date(2026, 12, 4)
    assert site.tax_percent == 21


def test_optional_fields_get_defaults():
    site = read_site(EXAMPLE)
    assert site.quote.valid_days == 30
    assert site.quote.currency == "$"
    assert site.pipe_waste_percent == 10


def test_missing_field_is_named(tmp_path):
    data = example_data()
    del data["head"]["radius_m"]
    with pytest.raises(ValueError, match=r"head\.radius_m: missing"):
        read_site(write(tmp_path, data))


def test_bad_number_is_named_with_its_list_position(tmp_path):
    data = example_data()
    data["areas"][1]["width_m"] = "four"
    with pytest.raises(ValueError, match=r"areas\[1\]\.width_m: expected a number"):
        read_site(write(tmp_path, data))


def test_zero_size_is_an_error(tmp_path):
    data = example_data()
    data["areas"][0]["length_m"] = 0
    with pytest.raises(ValueError, match=r"areas\[0\]\.length_m: must be more than 0"):
        read_site(write(tmp_path, data))


def test_true_is_not_a_number(tmp_path):
    data = example_data()
    data["water_source"]["pressure_kpa"] = True
    with pytest.raises(ValueError, match="expected a number"):
        read_site(write(tmp_path, data))


def test_touching_areas_are_an_error(tmp_path):
    # Side lawn moved down to y = 4: it shares the front lawn's top edge
    data = example_data()
    data["areas"][1]["y_m"] = 4
    with pytest.raises(
        ValueError, match="'Front lawn' and 'Side lawn' touch or overlap"
    ):
        read_site(write(tmp_path, data))


def test_overlapping_areas_are_an_error(tmp_path):
    data = example_data()
    data["areas"][1]["y_m"] = 2
    with pytest.raises(ValueError, match="touch or overlap"):
        read_site(write(tmp_path, data))


def test_bad_date_is_an_error(tmp_path):
    data = example_data()
    data["quote"]["issue_date"] = "4/12/2026"
    with pytest.raises(ValueError, match="quote.issue_date"):
        read_site(write(tmp_path, data))


def test_too_few_corners_is_an_error(tmp_path):
    data = example_data()
    data["boundary"] = data["boundary"][:2]
    with pytest.raises(ValueError, match="at least 3 corners"):
        read_site(write(tmp_path, data))


def test_invalid_json_names_the_line(tmp_path):
    path = tmp_path / "site.json"
    # The stray comma ends line 2, which is where the parser reports it
    path.write_text('{\n  "name": "x",\n}', encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        read_site(path)


def test_language_defaults_to_english():
    assert read_site(EXAMPLE).quote.language == "en"


def test_language_spanish(tmp_path):
    data = example_data()
    data["quote"]["language"] = "ES"  # case does not matter
    assert read_site(write(tmp_path, data)).quote.language == "es"


def test_unknown_language_is_named(tmp_path):
    data = example_data()
    data["quote"]["language"] = "pt"
    with pytest.raises(ValueError, match="quote.language: 'pt' is not available"):
        read_site(write(tmp_path, data))


def test_cuit_and_logo(tmp_path):
    # The logo path is relative to the site file's folder
    (tmp_path / "brand").mkdir()
    (tmp_path / "brand" / "logo.png").write_bytes(
        b""
    )  # existence is all that is read here
    data = example_data()
    data["quote"]["cuit"] = "20123456786"
    data["quote"]["logo"] = "brand/logo.png"
    quote = read_site(write(tmp_path, data)).quote
    assert quote.cuit == "20-12345678-6"
    assert quote.logo_path == tmp_path / "brand" / "logo.png"


def test_cuit_and_logo_are_optional():
    quote = read_site(EXAMPLE).quote
    assert quote.cuit is None
    assert quote.logo_path is None


def test_bad_cuit_is_named(tmp_path):
    data = example_data()
    data["quote"]["cuit"] = "20-12345678-7"
    with pytest.raises(ValueError, match="quote.cuit: .*should be 6"):
        read_site(write(tmp_path, data))


def test_missing_logo_is_named(tmp_path):
    data = example_data()
    data["quote"]["logo"] = "logo.png"
    with pytest.raises(ValueError, match="quote.logo: file not found"):
        read_site(write(tmp_path, data))


# --- lawns given by their corners ---

L_SHAPED = EXAMPLE.parent / "l-shaped-garden.json"
L_CORNERS = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]


def corners_json(points):
    return [{"x_m": x, "y_m": y} for x, y in points]


def test_rectangle_area_becomes_corners():
    # Front lawn 10 x 4 at (0, 0): corners anticlockwise from (0, 0)
    front = read_site(EXAMPLE).areas[0]
    assert front.corners() == [(0, 0), (10, 0), (10, 4), (0, 4)]
    assert front.rectangle == (0, 0, 10, 4)


def test_reads_lawn_corners():
    # data/sample-sites/l-shaped-garden.json: one lawn, the L A-F
    (lawn,) = read_site(L_SHAPED).areas
    assert lawn.name == "L lawn"
    assert lawn.corners() == L_CORNERS
    assert lawn.rectangle is None


def test_corners_and_rectangle_together_is_an_error(tmp_path):
    data = example_data()
    data["areas"][0]["corners"] = corners_json(L_CORNERS)
    with pytest.raises(ValueError, match=r"areas\[0\]: give either corners or x_m"):
        read_site(write(tmp_path, data))


def test_crossed_lawn_is_named(tmp_path):
    # Side 1 (0,0)-(4,4) crosses side 3 (4,0)-(0,2)
    data = example_data()
    data["areas"] = [
        {"name": "Bad", "corners": corners_json([(0, 0), (4, 4), (4, 0), (0, 2)])}
    ]
    with pytest.raises(ValueError, match=r"areas\[0\]\.corners: Sides 1 and 3 cross"):
        read_site(write(tmp_path, data))


def test_bad_corner_value_is_named(tmp_path):
    data = example_data()
    corners = corners_json(L_CORNERS)
    corners[2]["y_m"] = "four"
    data["areas"] = [{"name": "L", "corners": corners}]
    with pytest.raises(
        ValueError, match=r"areas\[0\]\.corners\[2\]\.y_m: expected a number"
    ):
        read_site(write(tmp_path, data))


def test_lawn_by_corners_touching_a_rectangle_is_an_error(tmp_path):
    # A triangle with a corner on the front lawn's top side (y = 4)
    data = example_data()
    data["areas"][1] = {
        "name": "Bed corner",
        "corners": corners_json([(6, 6), (8, 6), (7, 4)]),
    }
    with pytest.raises(ValueError, match="'Front lawn' and 'Bed corner' touch"):
        read_site(write(tmp_path, data))
