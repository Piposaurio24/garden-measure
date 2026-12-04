"""CUIT: Argentina's 11-digit tax identification number, checked before it goes
on a quote.

Written XX-XXXXXXXX-X: a 2-digit type, an 8-digit number and a check digit.
The check digit (AFIP's mod-11 rule) is worked from the first 10 digits:
    multiply them by the weights 5 4 3 2 7 6 5 4 3 2 and add the products;
    check digit = 11 - (sum mod 11), where 11 becomes 0; a result of 10 means
    no valid CUIT has those first 10 digits.
Only the check digit is verified, not whether AFIP has issued the number.
"""

WEIGHTS = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)


def cuit_check_digit(first_ten_digits: str) -> int:
    """The check digit for the first 10 digits of a CUIT. ValueError if none exists."""
    if len(first_ten_digits) != 10 or not first_ten_digits.isdigit():
        raise ValueError(f"Expected 10 digits, got '{first_ten_digits}'.")
    total = sum(int(d) * w for d, w in zip(first_ten_digits, WEIGHTS, strict=True))
    digit = 11 - total % 11
    if digit == 11:
        return 0
    if digit == 10:
        raise ValueError(
            f"No valid CUIT starts {first_ten_digits[:2]}-{first_ten_digits[2:]}: "
            "check the number."
        )
    return digit


def normalise_cuit(text: str) -> str:
    """Check a CUIT and return it as XX-XXXXXXXX-X. Dashes, dots and spaces are optional."""
    digits = "".join(ch for ch in text if ch not in "-. ")
    if len(digits) != 11 or not digits.isdigit():
        raise ValueError(f"CUIT '{text}' must have 11 digits, like 20-12345678-6.")
    expected = cuit_check_digit(digits[:10])
    if int(digits[10]) != expected:
        raise ValueError(
            f"CUIT '{text}' has check digit {digits[10]}, but it should be "
            f"{expected}: check the number."
        )
    return f"{digits[:2]}-{digits[2:10]}-{digits[10]}"
