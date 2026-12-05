"""Cases for prototype.cli and the --help text of both commands.

Expected texts are copied from the HELP_TEXT table.
"""

import argparse
import inspect
import json
from pathlib import Path

import pytest

from prototype import field_test, run_site
from prototype.cli import (
    ARGPARSE_TEXT,
    HELP_TEXT,
    LANGUAGES,
    first_positional,
    help_text,
    make_parser,
    option_value,
    parse_args,
)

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


# --- argparse's own error messages ---


def parse_error(main, argv, capsys) -> str:
    with pytest.raises(SystemExit) as stopped:
        main(argv)
    assert stopped.value.code == 2  # argparse's exit code for a bad command line
    return capsys.readouterr().err


def test_every_argparse_message_still_exists_in_this_python():
    # Keys must match argparse's English text exactly; if a Python update
    # rewords one, its Spanish would silently stop being used.
    source = inspect.getsource(argparse)
    for message in ARGPARSE_TEXT["es"]:
        # argparse writes some messages as two adjacent string literals, and
        # its source has the two characters \n where the message has a newline
        first_part = message.split("? ")[0].replace("\n", "\\n")
        assert first_part in source, message


def test_missing_required_option_in_spanish(tmp_path, capsys):
    err = parse_error(run_site.main, [str(spanish_site(tmp_path))], capsys)
    assert err.startswith("uso: ")
    assert err.rstrip().endswith(
        "error: faltan estos argumentos obligatorios: --prices"
    )


def test_option_without_its_value_in_spanish(tmp_path, capsys):
    # The language scan must not stop on this mistake itself
    err = parse_error(run_site.main, [str(spanish_site(tmp_path)), "--prices"], capsys)
    assert err.startswith("uso: python")
    assert "[-h] --prices PRICES" in err  # the real command's usage line
    assert err.rstrip().endswith("error: argumento --prices: se esperaba un valor")


def test_unrecognised_argument_in_spanish(tmp_path, capsys):
    argv = ["garden.csv", "--language", "es", "--bogus"]
    err = parse_error(field_test.main, argv, capsys)
    assert err.rstrip().endswith("error: argumentos no reconocidos: --bogus")


@pytest.mark.parametrize("language_args", [["--language=es"], ["--lang", "es"]])
def test_language_option_spellings(language_args, capsys):
    err = parse_error(field_test.main, ["garden.csv", *language_args, "--x"], capsys)
    assert "argumentos no reconocidos: --x" in err


def test_english_errors_are_unchanged(capsys):
    err = parse_error(run_site.main, [], capsys)
    assert err.startswith("usage: ")
    assert err.rstrip().endswith(
        "error: the following arguments are required: site_file, --prices"
    )


def test_unknown_language_value_is_refused_in_english(capsys):
    # "esp" is not a language the tool has, so there is nothing to switch to
    err = parse_error(field_test.main, ["g.csv", "--language", "esp"], capsys)
    assert "argument --language: invalid choice: 'esp'" in err


def test_argparse_is_left_as_it_was(tmp_path, capsys):
    saved = argparse._, argparse.ngettext
    parse_error(run_site.main, [str(spanish_site(tmp_path))], capsys)
    assert (argparse._, argparse.ngettext) == saved
    # and a plain parser afterwards is English again
    with pytest.raises(SystemExit):
        argparse.ArgumentParser().parse_args(["--nope"])
    assert "unrecognized arguments: --nope" in capsys.readouterr().err


def test_plural_message_in_spanish(capsys):
    # argparse picks "expected %s arguments" (plural) for 2
    parser = make_parser("field_test", "es")
    parser.add_argument("--point", nargs=2)
    with pytest.raises(SystemExit):
        parse_args(parser, ["--point", "1"], "es")
    assert "argumento --point: se esperaban 2 valores" in capsys.readouterr().err


# --- scanning for the language without parsing ---


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--language", "es"], "es"),
        (["--language=es"], "es"),
        (["--lang", "es"], "es"),
        (["--language", "en", "--language", "es"], "es"),  # last wins, as argparse
        (["--language"], None),  # no value: nothing to read, and no failure
        (["es"], None),
        (["-l", "es"], None),  # not an abbreviation of --language
    ],
)
def test_option_value(argv, expected):
    assert option_value(argv, "--language") == expected


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["site.json", "--prices", "p.csv"], "site.json"),
        (["--prices", "p.csv", "site.json"], "site.json"),
        (["--prices=p.csv", "site.json"], "site.json"),
        (["--pr", "p.csv", "site.json"], "site.json"),  # abbreviated option
        (["--semicolons", "site.json"], "site.json"),  # option without a value
        (["--prices"], None),
        ([], None),
    ],
)
def test_first_positional(argv, expected):
    assert first_positional(argv, value_options=("--prices", "--out")) == expected
