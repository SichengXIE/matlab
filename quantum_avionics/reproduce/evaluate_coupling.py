"""Replay the domain-to-corridor handoff and stress the scalar flight model."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path
import hashlib
import json
import math

import numpy as np
from scipy.optimize import brentq

from uav_joint_assurance_20261028.mission import MissionCase
from uav_joint_assurance_20261028.protocol import Action
from uav_tase_manuscript_20261028.analysis import gate_comparison as gate
from uav_tase_manuscript_20261028.analysis import gate_pareto as pareto
from uav_tase_manuscript_20261028.analysis import handover_simulation as handover

ROOT = Path(__file__).resolve().parent
N_REP, N_PER_REP, SEED = 20, 10_000, 1729
POLICIES = ("fixed12", "fixed525", "state")
SCHEMES = ("timed_copyable", "timed_qmt")
PRIMARY_CSV = ROOT / "frozen" / "gate_trials.csv"
ISSUE_FLOOR_MS = round(gate.ISSUE_S * 1000)
H = gate.MONITOR_PERIOD_MS / 1000
TAU = float(pareto.REACTION)
DISTANCE = float(pareto.DISTANCE)
X_ERROR = gate.BASE.position_error_m
RESERVE = gate.BASE.boundary_margin_m
REGION = Action()


def verify_primary(samples, pairs):
    for sample in samples:
        for name, wait in (
            (gate.FIXED, pareto.FIXED_WAIT),
            (gate.STATE, pareto.wait_for_state(sample)),
        ):
            if pareto.outcome(sample, wait) != pareto.observed(pairs[sample.pair][name]):
                raise RuntimeError(f"Scalar reduction differs from signed trajectory: {sample.pair}, {name}")
    reference = pareto.score(samples, lambda s: pareto.F("5.25"))
    if reference != pareto.Counts(0, 216):
        raise RuntimeError("The zero-reach fixed comparator changed")


def paired_handoff():
    """Every presentation is followed by its own issue, channel and plant events."""
    population = list(product(gate.SPEEDS, gate.NAV_AGES_MS, gate.BRAKING))
    speed, age, braking = np.array(population).T
    state_wait = np.array([float(pareto.state_wait(pareto.F(str(v)), pareto.F(str(a))))
                           for v, _, a in population])
    lag_s = np.array([*(np.array(gate.DELIVERY_S) - gate.ISSUE_S), np.inf])
    results = {(scheme, policy): Counter() for scheme in SCHEMES for policy in POLICIES}
    starts_by_scheme = Counter()
    dual_by_scheme = Counter()
    replication_counts = []
    for i in range(N_REP):
        s = handover.streams(i, N_PER_REP)
        common_path = handover.start_path(s, "timed_copyable", s["release"])
        domain_time = common_path["start_at"][0]
        issue_time = np.maximum(ISSUE_FLOOR_MS, np.ceil(domain_time))
        mission_rng = np.random.default_rng(np.random.SeedSequence([SEED, i, 204]))
        cell = mission_rng.integers(len(population), size=N_PER_REP)
        lag = lag_s[mission_rng.integers(len(lag_s), size=N_PER_REP)]
        arrival = issue_time / 1000 + lag
        entry = DISTANCE / speed[cell]
        reach_wait = entry - TAU - speed[cell] / (2 * braking[cell])
        waits = {"fixed12": 12.0, "fixed525": 5.25, "state": state_wait[cell]}
        session_starts = {}
        trial_counts = {"replication": i}
        for scheme in SCHEMES:
            honest_rng = np.random.default_rng(np.random.SeedSequence([SEED, i, 7]))
            started = handover.honest_start(s, scheme, honest_rng)
            session_starts[scheme] = started
            issued = started & (issue_time + gate.BASE.clock_error_ms < gate.BASE.gate_deadline_ms)
            effective_delivery = np.where(issued, arrival, np.inf)
            dual = handover.pipeline(s, scheme, 1000)["dual"]
            starts_by_scheme[scheme] += int(started.sum())
            dual_by_scheme[scheme] += int(dual.sum())
            for policy, wait in waits.items():
                timely = (effective_delivery < np.minimum(wait, entry)) & (
                    entry * 1000 + gate.BASE.clock_error_ms < gate.BASE.start_deadline_ms)
                reached = ~timely & (wait >= reach_wait)
                if np.any(timely & (~issued | reached)):
                    raise RuntimeError("The staged event contract was violated")
                counts = Counter({
                    "safe_entries": int(timely.sum()),
                    "unauthorized_reaches": int(reached.sum()),
                    "issues": int(issued.sum()),
                    "delivered": int((issued & np.isfinite(effective_delivery)).sum()),
                })
                results[scheme, policy].update(counts)
                trial_counts[scheme + "_" + policy] = dict(counts)
        if np.any(session_starts["timed_qmt"] & ~session_starts["timed_copyable"]):
            raise RuntimeError("Retention created an upstream completion")
        replication_counts.append(trial_counts)
    if starts_by_scheme != {"timed_copyable": 171520, "timed_qmt": 160908}:
        raise RuntimeError(f"Honest populations changed: {starts_by_scheme}")
    if dual_by_scheme != {"timed_copyable": 66446, "timed_qmt": 498}:
        raise RuntimeError(f"Modeled dual-start counts changed: {dual_by_scheme}")
    rows = [dict(scheme=scheme, policy=policy, assigned=N_REP * N_PER_REP,
                 dual_starts=int(dual_by_scheme[scheme]), session_starts=int(starts_by_scheme[scheme]),
                 **results[scheme, policy])
            for scheme in SCHEMES for policy in POLICIES]
    return {"rows": rows, "per_replication": replication_counts,
            "seeds": {"domain_streams": [SEED, "rep", 154], "retention": [SEED, "rep", 7],
                      "mission_cell_and_delay": [SEED, "rep", 204]},
            "downstream_loss_probability": 1 / len(lag_s),
            "issue_floor_ms": ISSUE_FLOOR_MS}


def quantile_reweighting(samples):
    """Bound a grid replay using published radio-delay quantiles and an open tail."""
    # Damigos et al., IEEE Access 2023, Table 2, downlink. Values are in ms.
    source = {"remote_5g": "152.88", "public_lte": "135.88"}
    waits = {"fixed12": lambda s: pareto.FIXED_WAIT,
             "fixed525": lambda s: pareto.F("5.25"), "state": pareto.wait_for_state}
    rows = []
    for network, percentile_ms in source.items():
        jitter = pareto.F(percentile_ms) / 1000
        at_quantile = [replace(s, arrival=s.arrival + jitter) if s.valid_arrival is not None else s
                       for s in samples]
        tail_misses = [replace(s, arrival=None) if s.valid_arrival is not None else s for s in samples]
        for policy, wait in waits.items():
            base = pareto.score(samples, wait)
            quantile = pareto.score(at_quantile, wait)
            unbounded = pareto.score(tail_misses, wait)
            n = len(samples)
            rows.append({
                "network": network, "downlink_p95_ms": float(percentile_ms),
                "policy": policy, "grid_cases": n,
                "admissions_at_zero_jitter": base.admissions,
                "admissions_at_p95": quantile.admissions,
                "admissions_lower_pct": 100 * (.95 * quantile.admissions + .05 * unbounded.admissions) / n,
                "admissions_upper_pct": 100 * base.admissions / n,
                "reaches_lower_pct": 100 * base.boundary_reaches / n,
                "reaches_upper_pct": 100 * (.95 * quantile.boundary_reaches + .05 * unbounded.boundary_reaches) / n
            })
    return {"source_doi": "10.1109/ACCESS.2023.3235067", "table": 2,
            "time_origin": "An additional nonnegative downlink lag on the 14 finite permit times. Lost/rejected mass stays fixed.",
            "weight_rule": "95% at worst at the measured quantile; remaining 5% may arrive arbitrarily late. Compare with the zero-additional-lag limit.",
            "rows": rows}


@dataclass(frozen=True)
class Perturbation:
    name: str
    actual_brake_factor: float = 1.0
    declared_brake_factor: float = 1.0
    speed_amplitude: float = 0.0
    bias_m: float = 0.0


PERTURBATIONS = (
    Perturbation("nominal"),
    Perturbation("brake_minus15_nominal_bound", actual_brake_factor=.85),
    Perturbation("brake_plus15_nominal_bound", actual_brake_factor=1.15),
    Perturbation("bounded_combined_small_bias", .85, .85, .05, .5),
    Perturbation("bounded_combined_full_bias", .85, .85, .05, 2.0),
)


@dataclass(frozen=True)
class Plant:
    speed: float
    braking: float
    age_s: float
    bias: float
    perturbation: Perturbation

    @property
    def omega(self):
        return 2 * math.pi / (gate.BASE.start_deadline_ms / 1000)

    @property
    def speed_bound(self):
        return self.speed * (1 + self.perturbation.speed_amplitude)

    @property
    def age_upper(self):
        return self.age_s + float(pareto.CLOCK_AGE)

    def position(self, t):
        eps = self.perturbation.speed_amplitude
        return -DISTANCE + self.speed * (t + eps * (1 - math.cos(self.omega * t)) / self.omega)

    def entry_time(self):
        return brentq(self.position, 0, 25)

    def state_trip(self):
        declared_brake = self.braking * self.perturbation.declared_brake_factor
        v = self.speed_bound
        guard = X_ERROR + RESERVE + v * (self.age_upper + TAU + H) + v*v/(2*declared_brake)
        for tick in range(gate.BASE.start_deadline_ms // gate.MONITOR_PERIOD_MS + 1):
            sampled = self.position(tick * H - self.age_s) + self.bias
            if -sampled <= guard + 1e-9:
                return tick * H
        raise RuntimeError("No state check triggered within the wait horizon")

    def entry_guard(self, t):
        sampled = self.position(t - self.age_s) + self.bias
        radius = X_ERROR + self.speed_bound * self.age_upper
        return (sampled - radius >= REGION.entry_min_cm / 100
                and sampled + radius <= REGION.entry_max_cm / 100
                and round(t * 1000) + gate.BASE.clock_error_ms < gate.BASE.start_deadline_ms)

    def clearance_if_braking(self, trip):
        start = trip + TAU
        v = self.speed * (1 + self.perturbation.speed_amplitude * math.sin(self.omega * start))
        a = self.braking * self.perturbation.actual_brake_factor
        return -self.position(start) - v*v/(2*a)


def perturbed_models(samples):
    """Common per-trajectory bias and an analytic approach/braking replay."""
    cells = sorted({(s.speed, s.age_ms, s.braking) for s in samples})
    rng = np.random.default_rng(np.random.SeedSequence([SEED, 205]))
    unit_bias = dict(zip(cells, rng.uniform(-1, 1, len(cells)), strict=True))
    rows = []
    for perturb in PERTURBATIONS:
        plants = {cell: Plant(float(cell[0]), float(cell[2]), cell[1]/1000,
                              float(perturb.bias_m * unit_bias[cell]), perturb)
                  for cell in cells}
        entry = {cell: plant.entry_time() for cell, plant in plants.items()}
        dynamic_trips = {cell: plant.state_trip() for cell, plant in plants.items()}
        for policy in POLICIES:
            safe = reached = vetoes = 0
            brake_clearances = []
            for s in samples:
                cell = (s.speed, s.age_ms, s.braking)
                plant, crossing = plants[cell], entry[cell]
                trip = {"fixed12": 12., "fixed525": 5.25, "state": dynamic_trips[cell]}[policy]
                early = s.valid_arrival is not None and float(s.valid_arrival) < min(trip, crossing) - 1e-9
                if early:
                    entry_valid = plant.entry_guard(crossing)
                    safe += entry_valid
                    # The signed reference plant continues an admitted approach after an effect veto.
                    vetoes += not entry_valid
                    reached += not entry_valid
                else:
                    clearance = plant.clearance_if_braking(trip)
                    brake_clearances.append(clearance)
                    reached += clearance <= 1e-9
            rows.append({"profile": perturb.name, "policy": policy, "assigned": len(samples),
                         "safe_entries": safe, "unauthorized_reaches": reached,
                         "effect_veto_reaches": vetoes,
                         "min_braking_clearance_m": min(brake_clearances)})
    return rows


def signed_bias_check():
    """Check the effect-veto path with the nominal signed interfaces."""
    configuration = replace(gate.BASE, approach_speed_m_s=11., braking_accel_m_s2=1.)
    case = MissionCase("effect_guard_bias", permit_at_s=.3, permit_delivery_s=.4)
    with gate.provider_session("ACCEPT") as provider:
        row = gate.trial(provider, case, configuration, gate.Navigation(96, position_bias_m=-2.),
                         gate.STATE, pair="effect_guard_bias", stratum="sensitivity_fixture",
                         assignment="early_delivery")
    if row["timely_entry"] or not row["unauthorized_boundary_reach"]:
        raise RuntimeError(f"Unexpected signed effect-veto outcome: {row}")
    return row


def main():
    samples, pairs = pareto.read_pairs(PRIMARY_CSV)
    verify_primary(samples, pairs)
    perturbed = perturbed_models(samples)
    nominal = [(r["unauthorized_reaches"], r["safe_entries"]) for r in perturbed
               if r["profile"] == "nominal"]
    if nominal != [(363, 492), (0, 216), (0, 417)]:
        raise RuntimeError(f"Perturbation replay fails its nominal control: {nominal}")
    result = {"primary_input_sha256": hashlib.sha256(PRIMARY_CSV.read_bytes()).hexdigest(),
              "handoff": paired_handoff(), "radio_reweight": quantile_reweighting(samples),
              "kinematic_stress": perturbed, "signed_effect_veto": signed_bias_check()}
    destination = ROOT.parent / "data" / "new_results.json"
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for family in (result["handoff"]["rows"], result["radio_reweight"]["rows"], result["kinematic_stress"]):
        for row in family:
            print(row)


if __name__ == "__main__":
    main()
