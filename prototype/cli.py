"""Command-line help in English and Spanish.

make_parser builds an ArgumentParser whose --help text is in one language:
Python's own words ("usage:", "options", "show this help message and exit")
and each command's descriptions, looked up in HELP_TEXT by key.

Error messages that argparse writes itself (for example "the following
arguments are required") stay in English.
"""

import argparse
import textwrap

LANGUAGES = ("en", "es")

HELP_TEXT: dict[str, dict[str, str]] = {
    # argparse's own words
    "usage": {"en": "usage: ", "es": "uso: "},
    "positionals": {"en": "positional arguments", "es": "argumentos posicionales"},
    "options": {"en": "options", "es": "opciones"},
    "help": {
        "en": "show this help message and exit",
        "es": "mostrar esta ayuda y salir",
    },
    # python -m prototype.run_site
    "run_site": {
        "en": "Design the irrigation for a garden and write its quote.",
        "es": "Diseña el riego de un jardín y genera su presupuesto.",
    },
    "run_site.site_file": {
        "en": "site JSON, e.g. data/sample-sites/example-garden.json",
        "es": "archivo JSON de la obra, p. ej. data/sample-sites/example-garden.json",
    },
    "run_site.prices": {
        "en": "price-list CSV",
        "es": "lista de precios en CSV",
    },
    "run_site.out": {
        "en": "folder for the output files (default: output/<site file name>)",
        "es": (
            "carpeta para los archivos generados (por defecto: output/<nombre del "
            "archivo de la obra>)"
        ),
    },
    "run_site.semicolons": {
        "en": "write CSVs with ; and decimal commas (for Excel in Spanish and similar)",
        "es": "escribir los CSV con ; y coma decimal (para Excel en español y similares)",
    },
    # python -m prototype.field_test
    "field_test": {
        "en": "Print measurements for a garden from a CSV of corner points.",
        "es": "Muestra las medidas de un jardín a partir de un CSV con sus esquinas.",
    },
    "field_test.csv_file": {
        "en": "path to the field-test CSV",
        "es": "ruta del CSV de la prueba de campo",
    },
    "field_test.language": {
        "en": "language for the report, errors and this help (default: en)",
        "es": "idioma del informe, de los errores y de esta ayuda (por defecto: en)",
    },
}


def help_text(key: str, language: str = "en") -> str:
    """The help text for key in language; English if that language is not available."""
    texts = HELP_TEXT[key]
    return texts.get(language, texts["en"])


def make_parser(description_key: str, language: str = "en") -> argparse.ArgumentParser:
    """An ArgumentParser with its description and argparse's own words in language.

    Add arguments with help=help_text(key, language).
    """
    usage_prefix = help_text("usage", language)

    class Formatter(argparse.HelpFormatter):
        def add_usage(self, usage, actions, groups, prefix=None):
            super().add_usage(usage, actions, groups, prefix or usage_prefix)

        def _split_lines(self, text, width):
            # Wrap only at spaces, so a path like example-garden.json is never
            # split at its hyphen
            return textwrap.wrap(" ".join(text.split()), width, break_on_hyphens=False)

    parser = argparse.ArgumentParser(
        description=help_text(description_key, language),
        formatter_class=Formatter,
        add_help=False,  # added below, with its help text in language
    )
    # argparse keeps these group titles in attributes it creates itself
    parser._positionals.title = help_text("positionals", language)
    parser._optionals.title = help_text("options", language)
    parser.add_argument("-h", "--help", action="help", help=help_text("help", language))
    return parser
