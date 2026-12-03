"""Hand-verified cases for prototype.irrigation.pressure_check.

The pipe used in these tests has the same loss as the reference pipe in
test_hydraulics.py: 100 m, 25 mm inside diameter, C = 150, 60 L/min,
giving 17.568 m of friction loss and 2.037 m/s.
"""

import pytest

from prototype.irrigation.pressure_check import check_run

REF_PIPE = {"length_m": 100, "flow_lpm": 60, "inner_diameter_mm": 25, "c": 150}


def test_enough_pressure_but_too_fast():
    # Friction 17.568 m + climb 1 m = 18.568 m * 9.80665 = 182.09 kPa lost
    # End pressure 400 - 182.09 = 217.91 kPa; heads need 200 kPa: margin 17.91 kPa
    # Velocity 2.037 m/s is above the 1.5 m/s limit, so the run is not OK.
    result = check_run(source_kpa=400, elevation_gain_m=1, required_kpa=200, **REF_PIPE)
    assert result.end_pressure_kpa == pytest.approx(217.91, rel=1e-3)
    assert result.margin_kpa == pytest.approx(17.91, rel=1e-2)
    assert result.pressure_ok
    assert not result.velocity_ok
    assert not result.ok


def test_not_enough_pressure():
    # Same pipe, flat ground, source 300 kPa:
    # 17.568 m * 9.80665 = 172.28 kPa lost; end pressure 127.72 kPa < 200 kPa
    result = check_run(source_kpa=300, elevation_gain_m=0, required_kpa=200, **REF_PIPE)
    assert result.end_pressure_kpa == pytest.approx(127.72, rel=1e-3)
    assert not result.pressure_ok
    assert not result.ok


def test_good_run():
    # Half the flow (30 L/min): loss = 17.568 / 3.610 = 4.866 m -> 47.72 kPa
    # End pressure 300 - 47.72 = 252.28 kPa >= 200 kPa
    # Velocity halves to 1.019 m/s <= 1.5 m/s: run is OK.
    result = check_run(
        source_kpa=300,
        elevation_gain_m=0,
        required_kpa=200,
        length_m=100,
        flow_lpm=30,
        inner_diameter_mm=25,
        c=150,
    )
    assert result.end_pressure_kpa == pytest.approx(252.28, rel=1e-3)
    assert result.velocity_m_per_s == pytest.approx(1.019, rel=1e-3)
    assert result.ok
