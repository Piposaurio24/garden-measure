"""CUIT: Argentina's 11-digit tax identification number, checked before it goes
on a quote.

Written XX-XXXXXXXX-X: a 2-digit type, an 8-digit number and a check digit.
The check digit (AFIP's mod-11 rule) is worked from the first 10 digits:
    multiply them by the weights 5 4 3 2 7 6 5 4 3 2 and add the products;
    check digit = 11 - (sum mod 11), where 11 becomes 0; a result of 10 means
    no valid CUIT has those first 10 digits.
Only the check digit is verified, not whether AFIP has issued the number.
"""

from prototype.messages import InputError

WEIGHTS = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)


def cuit_check_digit(first_ten_digits: str) -> int:
    """The check digit for the first 10 digits of a CUIT. ValueError if none exists."""
    if len(first_ten_digits) != 10 or not first_ten_digits.isdigit():
        raise InputError("cuit_need_ten", digits=first_ten_digits)
    total = sum(int(d) * w for d, w in zip(first_ten_digits, WEIGHTS, strict=True))
    digit = 11 - total % 11
    if digit == 11:
        return 0
    if digit == 10:
        raise InputError(
            "cuit_no_valid", prefix=first_ten_digits[:2], rest=first_ten_digits[2:]
        )
    return digit


def normalise_cuit(text: str) -> str:
    """Check a CUIT and return it as XX-XXXXXXXX-X. Dashes, dots and spaces are optional."""
    digits = "".join(ch for ch in text if ch not in "-. ")
    if len(digits) != 11 or not digits.isdigit():
        raise InputError("cuit_length", text=text)
    expected = cuit_check_digit(digits[:10])
    if int(digits[10]) != expected:
        raise InputError(
            "cuit_check_digit", text=text, given=digits[10], expected=expected
        )
    return f"{digits[:2]}-{digits[2:10]}-{digits[10]}"
