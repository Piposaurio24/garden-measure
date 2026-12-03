"""Pipe hydraulics: friction loss, velocity, and pressure conversions.

Units: lengths in metres, pipe diameters in millimetres (inside diameter),
flow in litres per minute, pressure in kPa, head in metres of water.
"""

from math import pi

WATER_KPA_PER_M = 9.80665  # pressure of 1 m of water: 1000 kg/m^3 * 9.80665 m/s^2

# Typical Hazen-Williams C values for irrigation pipe, for reference.
C_PE = 150
C_PVC = 150
C_GALVANISED_STEEL = 120


def friction_loss_m(
    length_m: float, flow_lpm: float, inner_diameter_mm: float, c: float
) -> float:
    """Head lost to friction along a pipe, in metres of water (Hazen-Williams, SI form).

    h_f = 10.67 * L * Q^1.852 / (C^1.852 * d^4.8704), with Q in m^3/s and d in m.
    Valid for water at normal temperatures in full pipes.
    """
    if length_m < 0:
        raise ValueError(f"Pipe length can't be negative, got {length_m} m.")
    if flow_lpm < 0:
        raise ValueError(f"Flow can't be negative, got {flow_lpm} L/min.")
    if inner_diameter_mm <= 0:
        raise ValueError(
            f"Inside diameter must be positive, got {inner_diameter_mm} mm."
        )
    if c <= 0:
        raise ValueError(f"Hazen-Williams C must be positive, got {c}.")

    flow_m3s = flow_lpm / 60_000
    diameter_m = inner_diameter_mm / 1000
    return 10.67 * length_m * flow_m3s**1.852 / (c**1.852 * diameter_m**4.8704)


def velocity_m_per_s(flow_lpm: float, inner_diameter_mm: float) -> float:
    """Mean water speed in a full pipe, in metres per second."""
    if inner_diameter_mm <= 0:
        raise ValueError(
            f"Inside diameter must be positive, got {inner_diameter_mm} mm."
        )
    radius_m = inner_diameter_mm / 2000
    return (flow_lpm / 60_000) / (pi * radius_m**2)


def head_m_to_kpa(head_m: float) -> float:
    """Convert metres of water to kPa."""
    return head_m * WATER_KPA_PER_M


def kpa_to_bar(pressure_kpa: float) -> float:
    """Convert kPa to bar (1 bar = 100 kPa)."""
    return pressure_kpa / 100


def pressure_at_end_kpa(
    source_kpa: float, friction_loss_m: float, elevation_gain_m: float
) -> float:
    """Pressure left at the end of a run, in kPa.

    elevation_gain_m is how much higher the end is than the source; use a
    negative value when the run goes downhill (which adds pressure).
    """
    return source_kpa - head_m_to_kpa(friction_loss_m + elevation_gain_m)
