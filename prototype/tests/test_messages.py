"""Cases for prototype.messages (error messages in English and Spanish).

Expected texts are copied from the MESSAGES table with the values filled in by
hand.
"""

import string

import pytest

from prototype.irrigation.heads import HeadType
from prototype.irrigation.zones import split_into_zones
from prototype.messages import LANGUAGES, MESSAGES, InputError, InputKeyError
from prototype.quote.cuit import normalise_cuit
from prototype.tests.test_zones import GRID_10X10


def placeholders(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


@pytest.mark.parametrize("code", sorted(MESSAGES))
def test_every_message_has_every_language_with_the_same_values(code):
    # A typo in one language's {placeholder} would only show when that error
    # happens; this catches it now.
    assert set(MESSAGES[code]) == set(LANGUAGES)
    assert placeholders(MESSAGES[code]["es"]) == placeholders(MESSAGES[code]["en"])


def test_english_is_the_plain_text():
    error = InputError("no_areas")
    assert str(error) == "areas: needs at least one lawn area."
    assert isinstance(error, ValueError)


def test_spanish_text():
    assert InputError("no_areas").message("es") == (
        "areas: necesita al menos un área de césped."
    )


def test_spanish_numbers_use_a_decimal_comma():
    # A 10 L/min head on an 8 L/min supply (test_zones.py): {:.1f} gives
    # 10.0 and 8.0, written 10,0 and 8,0 in Spanish
    with pytest.raises(InputError) as caught:
        split_into_zones(GRID_10X10, max_flow_lpm=8)
    assert str(caught.value) == (
        "A head needs 10.0 L/min but the supply gives only 8.0 L/min."
    )
    assert caught.value.message("es") == (
        "Un aspersor necesita 10,0 L/min pero el suministro da solo 8,0 L/min."
    )


def test_values_typed_by_the_user_are_shown_as_typed():
    # {value!r} quotes the value as given; no decimal comma is put in it
    error = InputError("expected_number", where="head.radius_m", value="2.5")
    assert error.message("es") == "head.radius_m: se esperaba un número; es '2.5'."


def test_whole_numbers_are_unchanged():
    assert InputError("boundary_too_few", count=2).message("es") == (
        "Un contorno necesita al menos 3 puntos; tiene 2."
    )


def test_nested_message_follows_the_outer_language():
    # The site reader wraps a CUIT error with its field name
    with pytest.raises(InputError) as caught:
        normalise_cuit("20-12345678-7")
    wrapped = InputError("field_error", where="quote.cuit", detail=caught.value)
    assert wrapped.message("es") == (
        "quote.cuit: El CUIT '20-12345678-7' tiene dígito verificador 7, pero "
        "debería ser 6: revisar el número."
    )
    assert str(wrapped).startswith("quote.cuit: CUIT '20-12345678-7' has check digit 7")


def test_unknown_language_falls_back_to_english():
    assert (
        InputError("no_areas").message("fr") == "areas: needs at least one lawn area."
    )


def test_key_error_variant_reads_without_extra_quotes():
    # A plain KeyError would show "'No item ...'" with quotes around it
    error = InputKeyError("unknown_code", code="B")
    assert isinstance(error, KeyError) and isinstance(error, ValueError)
    assert str(error) == "No item with code 'B' in the price list."


def test_message_code_and_a_code_value_do_not_clash():
    error = InputError("duplicate_code", code="A")
    assert error.code == "duplicate_code"
    assert error.params == {"code": "A"}


def test_unknown_message_code_is_a_programming_error():
    with pytest.raises(KeyError, match="no_such_message"):
        InputError("no_such_message")


def test_head_type_error_in_spanish():
    with pytest.raises(InputError) as caught:
        HeadType(name="x", radius_m=0.0, full_circle_flow_lpm=10, required_kpa=200)
    assert (
        caught.value.message("es") == "El radio de alcance debe ser positivo; es 0,0 m."
    )
