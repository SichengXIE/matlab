"""Explicit research assumptions, not measured aircraft specifications."""

from dataclasses import asdict, dataclass
import math


@dataclass(frozen=True)
class ResearchConfig:
    aircraft: str = "REF-MR-01-SYNTHETIC"
    start_x_m: float = -120.0
    home_x_m: float = -150.0
    entry_x_m: float = 0.0
    finish_x_m: float = 20.0
    altitude_m: float = 20.0
    approach_speed_m_s: float = 6.0
    return_speed_m_s: float = 4.0
    braking_accel_m_s2: float = 2.0
    boundary_margin_m: float = 15.0
    position_error_m: float = 2.0
    nav_max_age_ms: int = 100
    clock_error_ms: int = 2
    detect_bound_ms: int = 100
    contain_bound_ms: int = 50
    gate_deadline_ms: int = 12000
    start_deadline_ms: int = 22000
    round_close_ms: int = 250
    quantum_measure_ms_per_qubit: float = 0.02
    verifier_service_ms: int = 4
    energy_j: float = 20000.0
    cruise_power_w: float = 200.0
    return_power_w: float = 180.0
    hover_power_w: float = 170.0
    landing_power_w: float = 150.0
    descent_speed_m_s: float = 2.0
    landing_reserve_j: float = 2000.0
    energy_margin_j: float = 600.0
    hold_limit_s: float = 2.0
    horizon_s: float = 90.0
    dt_s: float = 0.05

    def __post_init__(self):
        values = asdict(self)
        for name, value in values.items():
            if name == "aircraft":
                continue
            if not isinstance(value, (float, int)) or isinstance(value, bool) or not math.isfinite(value):
                raise ValueError(f"invalid numeric parameter: {name}")
            if not name.endswith("_x_m") and value <= 0:
                raise ValueError(f"invalid positive parameter: {name}")
        if not self.home_x_m < self.start_x_m < self.entry_x_m < self.finish_x_m:
            raise ValueError("invalid geometry")

    @property
    def reaction_s(self):
        return (self.detect_bound_ms + self.contain_bound_ms) / 1000.0

    @property
    def stopping_margin_m(self):
        v = self.approach_speed_m_s
        return (self.boundary_margin_m + self.position_error_m
                + v * (self.nav_max_age_ms / 1000 + self.reaction_s)
                + v * v / (2 * self.braking_accel_m_s2))

    @property
    def latest_safe_cancel_s(self):
        return ((self.entry_x_m - self.start_x_m - self.stopping_margin_m)
                / self.approach_speed_m_s)

    def validate(self):
        if self.gate_deadline_ms / 1000 > self.latest_safe_cancel_s:
            raise ValueError("gate deadline exceeds conservative cancellation budget")
        if (self.entry_x_m - self.start_x_m) / self.approach_speed_m_s >= self.start_deadline_ms / 1000:
            raise ValueError("nominal entry misses start deadline")
        return self

    def register(self):
        return [{"name": k, "value": v, "source": "DECLARED_RESEARCH_ASSUMPTION",
                 "hardware_calibrated": False} for k, v in asdict(self).items()]
