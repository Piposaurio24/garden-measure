"""Hand-verified cases for prototype.field_test (the CSV field-test script).

Reference garden: a 10 m x 5 m rectangle, corners A-B-C-D, with heights.
    A (0, 0, 1.0)   B (10, 0, 0.8)   C (10, 5, 0.8)   D (0, 5, 1.0)
    A->B: 10 m, falls 0.2 m over 10 m = 2 %
    B->C:  5 m, flat (0 %)
    C->D: 10 m, rises 0.2 m over 10 m = 2 %
    D->A:  5 m, flat
    Perimeter 10 + 5 + 10 + 5 = 30 m; area 10 * 5 = 50 m^2
    Height range 1.0 - 0.8 = 0.2 m
"""

import pytest

from prototype.field_test import build_report, main, read_points

RECTANGLE_CSV = """point,x_m,y_m,z_m
A,0,0,1.0
B,10,0,0.8
C,10,5,0.8
D,0,5,1.0
"""


def write(tmp_path, text, name="garden.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_points_in_order(tmp_path):
    points = read_points(write(tmp_path, RECTANGLE_CSV))
    assert [p.label for p in points] == ["A", "B", "C", "D"]
    assert (points[1].x_m, points[1].y_m, points[1].z_m) == (10.0, 0.0, 0.8)


def test_report_for_reference_rectangle(tmp_path):
    report = build_report(read_points(write(tmp_path, RECTANGLE_CSV)))
    assert "A -> B" in report and "10.00" in report
    assert "2.00 down" in report
    assert "2.00 up" in report
    assert "0.00 flat" in report
    assert "Perimeter: 30.00 m" in report
    assert "Area: 50.00 m²" in report
    assert "Height range: 0.20 m" in report


def test_semicolons_and_decimal_commas(tmp_path):
    # Spanish-locale Excel export of a 4.2 m x 3.5 m room, no heights:
    # area 4.2 * 3.5 = 14.7 m^2; perimeter 2 * (4.2 + 3.5) = 15.4 m
    text = "point;x_m;y_m\nA;0;0\nB;4,2;0\nC;4,2;3,5\nD;0;3,5\n"
    report = build_report(read_points(write(tmp_path, text)))
    assert "Area: 14.70 m²" in report
    assert "Perimeter: 15.40 m" in report
    assert "Height range" not in report


def test_labels_are_optional(tmp_path):
    text = "x_m,y_m\n0,0\n6,0\n2,4\n"
    points = read_points(write(tmp_path, text))
    assert [p.label for p in points] == ["1", "2", "3"]
    # Triangle base 6, height 4: 12 m^2
    assert "Area: 12.00 m²" in build_report(points)


def test_blank_rows_are_skipped(tmp_path):
    text = "x_m,y_m\n0,0\n\n6,0\n,\n2,4\n"
    assert len(read_points(write(tmp_path, text))) == 3


def test_bad_number_names_the_line(tmp_path):
    text = "x_m,y_m\n0,0\n6,abc\n2,4\n"
    with pytest.raises(ValueError, match=r"line 3.*y_m.*abc"):
        read_points(write(tmp_path, text))


def test_missing_column_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="y_m"):
        read_points(write(tmp_path, "x_m,z_m\n0,0\n"))


def test_main_prints_report(tmp_path, capsys):
    assert main([str(write(tmp_path, RECTANGLE_CSV))]) == 0
    assert "Area: 50.00 m²" in capsys.readouterr().out


def test_main_reports_errors_without_crashing(tmp_path, capsys):
    assert main([str(write(tmp_path, "x_m,y_m\n0,0\n1,1\n"))]) == 1
    assert "at least 3 points" in capsys.readouterr().err


def test_report_ground_plane_for_reference_rectangle(tmp_path):
    # Heights fit z = 1.0 - 0.02 x exactly: 2 % falling toward +x (0 deg),
    # every point on the plane (0.00 m off)
    report = build_report(read_points(write(tmp_path, RECTANGLE_CSV)))
    assert "Ground plane: slope 2.00 %, falls toward 0°" in report
    assert "typical 0.00 m, largest 0.00 m" in report


def test_report_ground_plane_with_one_corner_raised(tmp_path):
    # 1 m square, C raised 1 m. From test_plane.py: plane z = 0.5x + 0.5y - 0.25,
    # slope 70.71 %, falling toward (-0.5, -0.5) = 225 deg; every point 0.25 m off
    text = "point,x_m,y_m,z_m\nA,0,0,0\nB,1,0,0\nC,1,1,1\nD,0,1,0\n"
    report = build_report(read_points(write(tmp_path, text)))
    assert "Ground plane: slope 70.71 %, falls toward 225°" in report
    assert "typical 0.25 m, largest 0.25 m" in report


def test_report_ground_plane_needs_three_heights(tmp_path):
    text = "point,x_m,y_m,z_m\nA,0,0,1.0\nB,10,0,0.8\nC,10,5,\nD,0,5,\n"
    report = build_report(read_points(write(tmp_path, text)))
    assert "Ground plane: needs heights at 3 or more points" in report
