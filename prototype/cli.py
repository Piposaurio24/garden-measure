"""Command-line help in English and Spanish.

make_parser builds an ArgumentParser whose --help text is in one language:
Python's own words ("usage:", "options", "show this help message and exit")
and each command's descriptions, looked up in HELP_TEXT by key.

parse_args parses a command line with argparse's own error messages in that
language too ("faltan estos argumentos obligatorios: --prices"). It does so by
pointing argparse's translation hook (gettext) at ARGPARSE_TEXT while parsing,
and restoring it afterwards.
"""

import argparse
import sys
import textwrap
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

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


# argparse's own messages, keyed by its English text exactly as in argparse.py
# (Python 3.15). A message missing here stays in English.
ARGPARSE_TEXT: dict[str, dict[str, str]] = {
    "es": {
        "%(prog)s: error: %(message)s\n": "%(prog)s: error: %(message)s\n",
        "%(prog)s: warning: %(message)s\n": "%(prog)s: aviso: %(message)s\n",
        "argument %(argument_name)s: %(message)s": (
            "argumento %(argument_name)s: %(message)s"
        ),
        "the following arguments are required: %s": (
            "faltan estos argumentos obligatorios: %s"
        ),
        "unrecognized arguments: %s": "argumentos no reconocidos: %s",
        "expected one argument": "se esperaba un valor",
        "expected at most one argument": "se esperaba como máximo un valor",
        "expected at least one argument": "se esperaba al menos un valor",
        "expected %s argument": "se esperaba %s valor",
        "expected %s arguments": "se esperaban %s valores",
        "invalid choice: %(value)r (choose from %(choices)s)": (
            "opción no válida: %(value)r (elegir entre %(choices)s)"
        ),
        "invalid choice: %(value)r, maybe you meant %(closest)r? "
        "(choose from %(choices)s)": (
            "opción no válida: %(value)r, ¿quiso decir %(closest)r? "
            "(elegir entre %(choices)s)"
        ),
        "invalid %(type)s value: %(value)r": "valor %(type)s no válido: %(value)r",
        "ambiguous option: %(option)s could match %(matches)s": (
            "opción ambigua: %(option)s puede ser %(matches)s"
        ),
        "ignored explicit argument %r": "se ignoró el valor explícito %r",
        "not allowed with argument %s": "no se permite junto con el argumento %s",
        "one of the arguments %s is required": "se requiere uno de los argumentos %s",
        "unexpected option string: %s": "opción inesperada: %s",
        "can't open '%(filename)s': %(error)s": (
            "no se puede abrir '%(filename)s': %(error)s"
        ),
        "usage: ": "uso: ",
        "positional arguments": "argumentos posicionales",
        "options": "opciones",
        "show this help message and exit": "mostrar esta ayuda y salir",
        " (default: %(default)s)": " (por defecto: %(default)s)",
    },
}


def option_value(argv: Sequence[str] | None, option: str) -> str | None:
    """The value given for option ("--language es", "--language=es", or an
    abbreviation like "--lang es", as argparse allows), without parsing the rest
    of the command line, so it never fails. The last one given wins."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    value = None
    for i, token in enumerate(tokens):
        name, equals, rest = token.partition("=")
        if _abbreviates(name, option):
            value = rest if equals else (tokens[i + 1] if i + 1 < len(tokens) else None)
    return value


def first_positional(
    argv: Sequence[str] | None, value_options: Sequence[str]
) -> str | None:
    """The first argument that is not an option or an option's value, without
    parsing the rest of the command line, so it never fails.

    value_options: the options that take a value, e.g. ("--prices", "--out").
    """
    tokens = list(sys.argv[1:] if argv is None else argv)
    skip_next = False
    for token in tokens:
        if skip_next:
            skip_next = False
            continue
        if token.startswith("-"):
            name, equals, _ = token.partition("=")
            if not equals and any(_abbreviates(name, o) for o in value_options):
                skip_next = True
            continue
        return token
    return None


def _abbreviates(name: str, option: str) -> bool:
    """True if name is option or a shortened form of it ("--lang" for "--language")."""
    return name.startswith("--") and len(name) > 2 and option.startswith(name)


def parse_args(
    parser: argparse.ArgumentParser, argv: Sequence[str] | None, language: str = "en"
) -> argparse.Namespace:
    """parser.parse_args(argv), with argparse's own messages in language."""
    with _argparse_language(language):
        return parser.parse_args(argv)


@contextmanager
def _argparse_language(language: str) -> Iterator[None]:
    """Point argparse's gettext hooks at ARGPARSE_TEXT[language] for a while.

    argparse looks its messages up through module-level _ and ngettext when it
    builds them, so swapping those two names translates every message, then
    putting them back leaves argparse as it was, even when parsing exits.
    """
    table = ARGPARSE_TEXT.get(language)
    if table is None:  # English, or a language without a table
        yield
        return
    saved = argparse._, argparse.ngettext

    def gettext(message: str) -> str:
        return table.get(message, message)

    def ngettext(singular: str, plural: str, count: int) -> str:
        return gettext(singular if count == 1 else plural)

    argparse._, argparse.ngettext = gettext, ngettext
    try:
        yield
    finally:
        argparse._, argparse.ngettext = saved
