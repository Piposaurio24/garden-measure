"""Hand-worked cases for prototype.quote.cuit.

Weights 5 4 3 2 7 6 5 4 3 2 on the first 10 digits; check = 11 - (sum mod 11),
11 -> 0, 10 -> no valid CUIT.
"""

import pytest

from prototype.quote.cuit import cuit_check_digit, normalise_cuit


def test_check_digit_20_12345678():
    # 2x5 + 0x4 + 1x3 + 2x2 + 3x7 + 4x6 + 5x5 + 6x4 + 7x3 + 8x2
    #  = 10 + 0 + 3 + 4 + 21 + 24 + 25 + 24 + 21 + 16 = 148
    # 148 mod 11 = 5 (143 = 13 x 11); 11 - 5 = 6
    assert cuit_check_digit("2012345678") == 6


def test_check_digit_30_71234567():
    # 3x5 + 0x4 + 7x3 + 1x2 + 2x7 + 3x6 + 4x5 + 5x4 + 6x3 + 7x2
    #  = 15 + 0 + 21 + 2 + 14 + 18 + 20 + 20 + 18 + 14 = 142
    # 142 mod 11 = 10 (132 = 12 x 11); 11 - 10 = 1
    assert cuit_check_digit("3071234567") == 1


def test_check_digit_eleven_becomes_zero():
    # 2x5 + 6x2 = 22; 22 mod 11 = 0; 11 - 0 = 11 -> 0
    assert cuit_check_digit("2000000006") == 0


def test_check_digit_ten_means_no_valid_cuit():
    # 2x5 + 1x2 = 12; 12 mod 11 = 1; 11 - 1 = 10 -> no valid check digit
    with pytest.raises(ValueError, match="No valid CUIT starts 20-00000001"):
        cuit_check_digit("2000000001")


@pytest.mark.parametrize(
    "text", ["20-12345678-6", "20123456786", "20.12345678.6", " 20 12345678 6 "]
)
def test_normalise_accepts_common_spellings(text):
    assert normalise_cuit(text) == "20-12345678-6"


def test_wrong_check_digit_says_which_it_should_be():
    with pytest.raises(ValueError, match="check digit 7, but it should be 6"):
        normalise_cuit("20-12345678-7")


@pytest.mark.parametrize(
    "text", ["20-1234567-6", "20-12345678-66", "2O-12345678-6", ""]
)
def test_wrong_length_or_letters_is_an_error(text):
    with pytest.raises(ValueError, match="must have 11 digits"):
        normalise_cuit(text)
