"""Hand-checked cases for prototype.quote.price_list.

Expected values are read straight off the CSV text written in each test.
"""

from decimal import Decimal
from pathlib import Path

import pytest

from prototype.quote.price_list import read_price_list

EXAMPLE = Path(__file__).parents[2] / "data" / "price-lists" / "example-prices.csv"


def write(tmp_path, text, name="prices.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_items(tmp_path):
    path = write(
        tmp_path,
        "code,description,unit,unit_price\n"
        "PIPE,PE pipe 25 mm,m,1.35\n"
        "HEAD,Spray head,each,8.50\n",
    )
    prices = read_price_list(path)
    assert len(prices) == 2
    assert prices["PIPE"].unit == "m"
    assert prices["PIPE"].unit_price == Decimal("1.35")
    assert prices["HEAD"].description == "Spray head"


def test_example_price_list_loads():
    # data/price-lists/example-prices.csv has 5 items; its pipe is 1.35 per m
    prices = read_price_list(EXAMPLE)
    assert len(prices) == 5
    assert prices["PIPE-PE-25"].unit_price == Decimal("1.35")


def test_semicolons_decimal_commas_and_thousands(tmp_path):
    # Spanish-locale Excel: "1.234,50" means one thousand two hundred and
    # thirty-four point five; "8,5" means 8.5
    path = write(
        tmp_path,
        "code;description;unit;unit_price\n"
        "CTRL;Controlador;each;1.234,50\n"
        "HEAD;Aspersor;each;8,5\n",
    )
    prices = read_price_list(path)
    assert prices["CTRL"].unit_price == Decimal("1234.50")
    assert prices["HEAD"].unit_price == Decimal("8.5")


def test_headers_and_units_ignore_case_and_blank_rows_are_skipped(tmp_path):
    path = write(
        tmp_path,
        "Code, Description ,UNIT,Unit_Price\n\nLAB,Labour,M2,2.75\n,,,\n",
    )
    prices = read_price_list(path)
    assert len(prices) == 1
    assert prices["LAB"].unit == "m2"


def test_unknown_code_names_the_code(tmp_path):
    path = write(tmp_path, "code,description,unit,unit_price\nA,x,each,1\n")
    with pytest.raises(KeyError, match="'B'"):
        read_price_list(path)["B"]


def test_duplicate_code_is_an_error(tmp_path):
    path = write(tmp_path, "code,description,unit,unit_price\nA,x,each,1\nA,y,each,2\n")
    with pytest.raises(ValueError, match="more than once"):
        read_price_list(path)


def test_unknown_unit_names_the_line(tmp_path):
    path = write(tmp_path, "code,description,unit,unit_price\nA,x,roll,1\n")
    with pytest.raises(ValueError, match="line 2.*roll"):
        read_price_list(path)


def test_bad_price_names_the_line(tmp_path):
    path = write(tmp_path, "code,description,unit,unit_price\nA,x,each,abc\n")
    with pytest.raises(ValueError, match="line 2.*abc"):
        read_price_list(path)


def test_negative_price_is_an_error(tmp_path):
    path = write(tmp_path, "code,description,unit,unit_price\nA,x,each,-1\n")
    with pytest.raises(ValueError, match="zero or more"):
        read_price_list(path)


def test_missing_column_is_an_error(tmp_path):
    path = write(tmp_path, "code,description,unit\nA,x,each\n")
    with pytest.raises(ValueError, match="unit_price"):
        read_price_list(path)


def test_empty_file_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        read_price_list(write(tmp_path, ""))
