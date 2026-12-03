"""Check whether a pipe run delivers enough pressure at a safe water speed."""

from dataclasses import dataclass

from prototype.irrigation.hydraulics import (
    friction_loss_m,
    pressure_at_end_kpa,
    velocity_m_per_s,
)

# Common design limit for irrigation pipe; faster water risks water hammer and wear.
MAX_VELOCITY_M_PER_S = 1.5


@dataclass(frozen=True)
class RunCheck:
    """Result of checking one pipe run. Pressures in kPa, loss in m, speed in m/s."""

    friction_loss_m: float
    velocity_m_per_s: float
    end_pressure_kpa: float
    required_kpa: float

    @property
    def margin_kpa(self) -> float:
        """Spare pressure at the end of the run; negative means a shortfall."""
        return self.end_pressure_kpa - self.required_kpa

    @property
    def pressure_ok(self) -> bool:
        return self.margin_kpa >= 0

    @property
    def velocity_ok(self) -> bool:
        return self.velocity_m_per_s <= MAX_VELOCITY_M_PER_S

    @property
    def ok(self) -> bool:
        return self.pressure_ok and self.velocity_ok


def check_run(
    *,
    source_kpa: float,
    required_kpa: float,
    elevation_gain_m: float,
    length_m: float,
    flow_lpm: float,
    inner_diameter_mm: float,
    c: float,
) -> RunCheck:
    """Check one run of pipe from the water source to the sprinkler heads.

    source_kpa: pressure available at the tap or pump.
    required_kpa: pressure the heads need to work properly (from the head's datasheet).
    elevation_gain_m: height of the heads above the source; negative if below.
    """
    loss_m = friction_loss_m(length_m, flow_lpm, inner_diameter_mm, c)
    return RunCheck(
        friction_loss_m=loss_m,
        velocity_m_per_s=velocity_m_per_s(flow_lpm, inner_diameter_mm),
        end_pressure_kpa=pressure_at_end_kpa(source_kpa, loss_m, elevation_gain_m),
        required_kpa=required_kpa,
    )
