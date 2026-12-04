"""Cases for prototype.cli and the --help text of both commands.

Expected texts are copied from the HELP_TEXT table.
"""

import json
from pathlib import Path

import pytest

from prototype import field_test, run_site
from prototype.cli import HELP_TEXT, LANGUAGES, help_text, make_parser

ROOT = Path(__file__).parents[2]
SITE_FILE = ROOT / "data" / "sample-sites" / "example-garden.json"


def help_output(main, argv, capsys) -> str:
    with pytest.raises(SystemExit) as stopped:
        main(argv)
    assert stopped.value.code == 0
    return capsys.readouterr().out


def spanish_site(tmp_path) -> Path:
    data = json.loads(SITE_FILE.read_text(encoding="utf-8"))
    data["quote"]["language"] = "es"
    path = tmp_path / "obra.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("key", sorted(HELP_TEXT))
def test_every_help_text_has_every_language(key):
    assert set(HELP_TEXT[key]) == set(LANGUAGES)


def test_help_text_falls_back_to_english():
    assert help_text("options", "fr") == "options"


def test_parser_words_in_spanish():
    parser = make_parser("field_test", "es")
    parser.add_argument("csv_file", help="x")
    text = parser.format_help()
    assert text.startswith("uso: ")
    assert "argumentos posicionales:" in text
    assert "opciones:" in text
    assert "mostrar esta ayuda y salir" in text


def test_paths_are_not_split_at_hyphens(tmp_path, capsys):
    text = help_output(run_site.main, [str(spanish_site(tmp_path)), "--help"], capsys)
    assert "data/sample-sites/example-garden.json" in text


# --- run_site ---


def test_run_site_help_in_english_without_a_site(capsys):
    text = help_output(run_site.main, ["--help"], capsys)
    assert text.startswith("usage: ")
    assert "Design the irrigation for a garden and write its quote." in text
    assert "show this help message and exit" in text


def test_run_site_help_follows_a_spanish_site(tmp_path, capsys):
    site = str(spanish_site(tmp_path))
    text = help_output(run_site.main, [site, "--help"], capsys)
    assert text.startswith("uso: ")
    for words in [
        "Diseña el riego de un jardín y genera su presupuesto.",
        "lista de precios en CSV",
        "carpeta para los archivos generados",
        "escribir los CSV con ; y coma decimal",
    ]:
        assert words in text, words


def test_run_site_help_finds_the_site_among_options(tmp_path, capsys):
    # --prices takes a value; the scan must not mistake it for the site file
    site = str(spanish_site(tmp_path))
    argv = ["--prices", "prices.csv", site, "--help"]
    assert help_output(run_site.main, argv, capsys).startswith("uso: ")


def test_run_site_help_with_english_site_is_english(capsys):
    text = help_output(run_site.main, [str(SITE_FILE), "-h"], capsys)
    assert text.startswith("usage: ")


# --- field_test ---


def test_field_test_help_in_english_by_default(capsys):
    text = help_output(field_test.main, ["--help"], capsys)
    assert text.startswith("usage: ")
    assert "Print measurements for a garden from a CSV of corner points." in text


@pytest.mark.parametrize(
    "argv", [["--language", "es", "--help"], ["--help", "--language", "es"]]
)
def test_field_test_help_in_spanish_either_order(argv, capsys):
    text = help_output(field_test.main, argv, capsys)
    assert text.startswith("uso: ")
    assert (
        "Muestra las medidas de un jardín a partir de un CSV con sus esquinas." in text
    )
    assert "ruta del CSV de la prueba de campo" in text
