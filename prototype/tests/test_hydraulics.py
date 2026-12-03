"""Hand-verified cases for prototype.irrigation.hydraulics.

Reference pipe used below: 100 m of pipe, 25 mm inside diameter, C = 150
(PE/PVC), carrying 60 L/min.

Working for its Hazen-Williams loss (SI form):
    h_f = 10.67 * L * Q^1.852 / (C^1.852 * d^4.8704)
    Q        = 60 L/min / 60000         = 0.001 m^3/s
    Q^1.852                             = 2.7797e-6
    C^1.852  = 150^1.852                = 10718.18
    d^4.8704 = 0.025^4.8704             = 1.57517e-8
    h_f = 10.67 * 100 * 2.7797e-6 / (10718.18 * 1.57517e-8)
        = 2.96594e-3 / 1.68829e-4       = 17.568 m
"""

import math

import pytest

from prototype.irrigation.hydraulics import (
    friction_loss_m,
    head_m_to_kpa,
    kpa_to_bar,
    pressure_at_end_kpa,
    velocity_m_per_s,
)


def test_friction_loss_reference_pipe():
    loss = friction_loss_m(length_m=100, flow_lpm=60, inner_diameter_mm=25, c=150)
    assert loss == pytest.approx(17.568, rel=1e-3)


def test_friction_loss_proportional_to_length():
    # h_f is linear in L: 50 m of the same pipe loses half, 17.568 / 2 = 8.784 m
    loss = friction_loss_m(length_m=50, flow_lpm=60, inner_diameter_mm=25, c=150)
    assert loss == pytest.approx(8.784, rel=1e-3)


def test_doubling_flow_multiplies_loss_by_2_to_the_1_852():
    # h_f ~ Q^1.852, so doubling Q multiplies loss by 2^1.852 = 3.610
    single = friction_loss_m(length_m=100, flow_lpm=30, inner_diameter_mm=25, c=150)
    double = friction_loss_m(length_m=100, flow_lpm=60, inner_diameter_mm=25, c=150)
    assert double / single == pytest.approx(3.610, rel=1e-3)


def test_no_flow_no_loss():
    assert friction_loss_m(length_m=100, flow_lpm=0, inner_diameter_mm=25, c=150) == 0.0


def test_velocity_reference_pipe():
    # Area = pi * 0.0125^2 = 4.9087e-4 m^2; v = 0.001 / 4.9087e-4 = 2.037 m/s
    assert velocity_m_per_s(flow_lpm=60, inner_diameter_mm=25) == pytest.approx(
        2.037, rel=1e-3
    )


def test_head_to_kpa():
    # 10 m of water: rho * g * h = 1000 * 9.80665 * 10 = 98066.5 Pa = 98.0665 kPa
    assert head_m_to_kpa(10) == pytest.approx(98.0665)


def test_kpa_to_bar():
    # 1 bar = 100 kPa by definition
    assert kpa_to_bar(250) == pytest.approx(2.5)


def test_pressure_at_end_uphill():
    # Source 300 kPa; lose 5 m to friction and climb 2 m: 7 m = 68.647 kPa
    # 300 - 68.647 = 231.353 kPa
    result = pressure_at_end_kpa(source_kpa=300, friction_loss_m=5, elevation_gain_m=2)
    assert result == pytest.approx(231.353, rel=1e-4)


def test_pressure_at_end_downhill_gains_pressure():
    # Going 3 m downhill with no friction: 200 + 3 * 9.80665 = 229.420 kPa
    result = pressure_at_end_kpa(source_kpa=200, friction_loss_m=0, elevation_gain_m=-3)
    assert result == pytest.approx(229.420, rel=1e-4)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"length_m": -1, "flow_lpm": 60, "inner_diameter_mm": 25, "c": 150},
        {"length_m": 100, "flow_lpm": -1, "inner_diameter_mm": 25, "c": 150},
        {"length_m": 100, "flow_lpm": 60, "inner_diameter_mm": 0, "c": 150},
        {"length_m": 100, "flow_lpm": 60, "inner_diameter_mm": 25, "c": 0},
    ],
)
def test_friction_loss_rejects_impossible_inputs(kwargs):
    with pytest.raises(ValueError):
        friction_loss_m(**kwargs)


def test_results_are_finite():
    assert math.isfinite(
        friction_loss_m(length_m=1, flow_lpm=1, inner_diameter_mm=16, c=140)
    )
