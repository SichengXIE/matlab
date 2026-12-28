"""Evaluate fixed wait thresholds and the state gate on the paired corridor trials."""

import argparse
from collections import Counter
import csv
from dataclasses import dataclass, replace
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, sqrt
from pathlib import Path

from uav_joint_assurance_20261028.mission import MissionCase
from uav_joint_assurance_20261028.protocol import Action

from .gate_comparison import (BASE, BRAKING, FIXED, ISSUE_S, MONITOR_PERIOD_MS, NAV_AGES_MS, OUTPUT,
                              POLICIES, SPEEDS, STATE, Navigation, provider_session, trial, write_csv)


F = Fraction
BASELINE = OUTPUT / "trials.csv"
DESTINATION = OUTPUT.with_name("gate_pareto_20261123")
TICK = F(MONITOR_PERIOD_MS, 1000)
DISTANCE = F(str(BASE.entry_x_m - BASE.start_x_m))
GUARD_DISTANCE = DISTANCE - F(str(BASE.boundary_margin_m)) - F(str(BASE.position_error_m))
REACTION = F(BASE.detect_bound_ms + BASE.contain_bound_ms, 1000)
CLOCK_AGE = F(2 * BASE.clock_error_ms, 1000)
FIXED_WAIT = F(BASE.gate_deadline_ms, 1000)
START_DEADLINE = F(BASE.start_deadline_ms, 1000)
ZOOM_TESTS = tuple(F(v, 100) for v in (731, 732, 733, 734))


@dataclass(frozen=True)
class Sample:
    pair: str
    speed: Fraction
    age_ms: int
    braking: Fraction
    assignment: str
    arrival: Fraction | None
    decision: str

    @property
    def entry_time(self):
        return DISTANCE / self.speed

    @property
    def boundary_wait(self):
        return self.entry_time - REACTION - self.speed / (2 * self.braking)

    @property
    def valid_arrival(self):
        return self.arrival if self.decision == "ACCEPT" else None


@dataclass(frozen=True, order=True)
class Counts:
    boundary_reaches: int
    admissions: int

    def dominates(self, other):
        return (self.boundary_reaches <= other.boundary_reaches and self.admissions >= other.admissions
                and self != other)

    def record(self, n):
        return {"boundary_reaches": self.boundary_reaches, "admissions": self.admissions,
                "assigned": n, "admission_pct": round(100 * self.admissions / n, 8)}


def observed(row):
    return row["timely_entry"] == "True", row["unauthorized_boundary_reach"] == "True"


def read_pairs(path):
    pairs = {}
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            arms = pairs.setdefault(row["pair"], {})
            if row["policy"] in arms:
                raise ValueError(f"Duplicate trial for {row['pair']}")
            arms[row["policy"]] = row
    samples = []
    action = Action()
    shared_fields = ("closing_speed_m_s", "nav_true_age_ms", "braking_m_s2", "assignment", "delivery_s",
                     "provider_decision", "nav_position_bias_m", "nav_receiver_error_ms", "nav_source_error_ms")
    for name, arms in pairs.items():
        if set(arms) != set(POLICIES):
            raise ValueError(f"Unpaired trial {name}")
        fixed, state = (arms[p] for p in POLICIES)
        if any(fixed[k] != state[k] for k in shared_fields):
            raise ValueError(f"Inputs changed across policies in {name}")
        if any(F(fixed[k]) != 0 for k in shared_fields[-3:]):
            raise ValueError(f"Non-nominal navigation conditions in {name}")
        arrival = F(fixed["delivery_s"]) if fixed["delivery_s"] else None
        sample = Sample(name, F(fixed["closing_speed_m_s"]), int(fixed["nav_true_age_ms"]),
                        F(fixed["braking_m_s2"]), fixed["assignment"], arrival, fixed["provider_decision"])
        if not (F(0) <= F(sample.age_ms, 1000) + CLOCK_AGE <= F(BASE.nav_max_age_ms, 1000)):
            raise ValueError(f"Stale sample in primary design {name}")
        if round(sample.entry_time * 1000) + BASE.clock_error_ms >= BASE.start_deadline_ms:
            raise ValueError(f"Nominal position arrival misses signed deadline in {name}")
        age = F(sample.age_ms, 1000)
        relative_position = -sample.speed * age
        radius = F(str(BASE.position_error_m)) + sample.speed * (age + CLOCK_AGE)
        if (relative_position - radius < F(action.entry_min_cm, 100)
                or relative_position + radius > F(action.entry_max_cm, 100)):
            raise ValueError(f"Nominal entry outside the signed navigation region in {name}")
        if arrival is not None and arrival < F(str(ISSUE_S)):
            raise ValueError(f"Delivery precedes the common issue time in {name}")
        samples.append(sample)
    if not samples:
        raise ValueError("Empty primary design")
    return samples, pairs


def state_wait(speed, braking):
    """First 50 ms monitor tick at or below the position-dependent guard."""
    threshold = GUARD_DISTANCE / speed - speed / (2 * braking) - REACTION - CLOCK_AGE - TICK
    return max(F(0), ceil(threshold / TICK) * TICK)


def outcome(sample, wait):
    delivery = sample.valid_arrival
    admitted = delivery is not None and delivery < min(wait, sample.entry_time)
    return admitted, not admitted and wait >= sample.boundary_wait


def score(samples, wait_for):
    n_admit = n_reach = 0
    for sample in samples:
        admitted, reached = outcome(sample, wait_for(sample))
        n_admit += admitted
        n_reach += reached
    return Counts(n_reach, n_admit)


def wait_for_state(sample):
    return state_wait(sample.speed, sample.braking)


def pareto(points):
    front = []
    best = -1
    for point in sorted(set(points), key=lambda p: (p.boundary_reaches, -p.admissions)):
        if point.admissions > best:
            front.append(point)
            best = point.admissions
    return front


def continuous_regimes(samples):
    # Equality is evaluated separately because a fixed trip wins delivery ties,
    # while hitting the geometric boundary counts as an unauthorized reach.
    switches = {F(0), START_DEADLINE}
    switches.update(s.boundary_wait for s in samples if 0 < s.boundary_wait < START_DEADLINE)
    switches.update(s.valid_arrival for s in samples
                    if s.valid_arrival is not None and s.valid_arrival < min(s.entry_time, START_DEADLINE))
    endpoints = sorted(switches)
    for left, right in zip(endpoints, endpoints[1:]):
        yield left, left, left
        yield left, right, (left + right) / 2
    yield endpoints[-1], endpoints[-1], endpoints[-1]


def closing_speed_limit(distance, braking, duration):
    """Positive root of distance = speed*duration + speed**2/(2*braking)."""
    return 2 * float(distance) / (float(duration) + sqrt(float(duration**2 + 2 * distance / braking)))


def speed_transition(samples, scans):
    def sign(row):
        return (row["delta_admissions"] > 0) - (row["delta_admissions"] < 0)

    cases = [replace(sample, speed=F(7)) for sample in samples if sample.speed == 7]
    changes = []
    for before, after in zip(scans, scans[1:]):
        if sign(before) == sign(after):
            continue
        v0, v1 = (F(str(point["closing_speed_m_s"])) for point in (before, after))
        signatures = set()
        for template in cases:
            lo, hi = replace(template, speed=v0), replace(template, speed=v1)
            if outcome(lo, wait_for_state(lo))[0] == outcome(hi, wait_for_state(hi))[0]:
                continue
            delivery = template.valid_arrival
            duration = (delivery // TICK) * TICK + REACTION + CLOCK_AGE + TICK
            root = min(closing_speed_limit(GUARD_DISTANCE, template.braking, duration),
                       float(DISTANCE / delivery))
            signatures.add((root, float(template.braking), float(delivery)))
        if len(signatures) != 1:
            raise RuntimeError(f"Expected a unique decision breakpoint in {v0} to {v1}")
        root, braking, delivery = signatures.pop()
        if not float(v0) < root <= float(v1):
            raise RuntimeError("Transition root escaped the measured bracket")
        changes.append({"from_sign": sign(before), "to_sign": sign(after), "model_speed_m_s": root,
                        "braking_m_s2": braking, "delivery_s": delivery,
                        "bracket_speed_m_s": [float(v0), float(v1)]})
    return changes


def speed_rows(samples, pairs):
    coarse = []
    for speed in SPEEDS:
        group = [s for s in samples if s.speed == speed]
        n_f, n_s = (sum(observed(pairs[s.pair][policy])[0] for s in group) for policy in POLICIES)
        coarse.append(rate_row(F(str(speed)), n_f, n_s, len(group)))
    templates = [s for s in samples if s.speed == 7]
    fine = []
    for hundredth in range(700, 801):
        speed = F(hundredth, 100)
        group = [replace(s, speed=speed) for s in templates]
        n_f = score(group, lambda s: FIXED_WAIT).admissions
        n_s = score(group, wait_for_state).admissions
        fine.append(rate_row(speed, n_f, n_s, len(group)))
    if fine[0] != coarse[1] or fine[-1] != coarse[2]:
        raise RuntimeError("Analytical zoom does not match the primary sweep")
    return coarse, fine


def rate_row(speed, fixed, state, n):
    return {"closing_speed_m_s": float(speed), "assigned": n, "fixed_admissions": fixed,
            "state_admissions": state, "fixed_pct": round(100 * fixed / n, 8),
            "state_pct": round(100 * state / n, 8), "delta_admissions": state - fixed,
            "delta_pp": round(100 * (state - fixed) / n, 8)}


def replay_case(sample, policy, wait, providers, stratum, case_id):
    cfg = replace(BASE, approach_speed_m_s=float(sample.speed), braking_accel_m_s2=float(sample.braking))
    case = MissionCase(sample.assignment, ISSUE_S,
                       permit_delivery_s=None if sample.arrival is None else float(sample.arrival),
                       permit_lost=sample.assignment == "lost")
    observed_row = trial(providers[sample.decision], case, cfg, Navigation(sample.age_ms), policy,
                         pair=case_id, stratum=stratum, assignment=sample.assignment,
                         fixed_wait_ms=int(wait * 1000) if policy == FIXED else None)
    expected = outcome(sample, wait)
    actual = observed_row["timely_entry"], observed_row["unauthorized_boundary_reach"]
    if expected != actual:
        raise RuntimeError(f"Signed replay mismatch for {case_id} at {float(wait)} s: {expected} vs {actual}")
    return {"stratum": stratum, "pair": case_id, "policy": policy, "actual_entry": actual[0],
            "actual_boundary_reach": actual[1], "predicted_entry": expected[0], "predicted_boundary_reach": expected[1],
            "wait_s": float(wait), "closing_speed_m_s": float(sample.speed),
            "braking_m_s2": float(sample.braking), "nav_true_age_ms": sample.age_ms,
            "assignment": sample.assignment, "signed_delivery_result": observed_row["signed_delivery_result"]}


def replay(samples, front, grid_points, strict_waits):
    fixed_waits = {min(grid_points[count]) for count in front[1:]} | {FIXED_WAIT, *strict_waits}
    fixed_waits.add(min(strict_waits) + TICK)
    rows = []
    with provider_session("ACCEPT") as accepted, provider_session("REJECT") as rejected:
        providers = {"ACCEPT": accepted, "REJECT": rejected}
        for wait in sorted(fixed_waits):
            group = samples if wait in strict_waits else [s for s in samples if s.age_ms == 50]
            rows.extend(replay_case(s, FIXED, wait, providers, "fixed_threshold", s.pair) for s in group)
            print(f"Fixed wait {float(wait):.2f} s replayed on {len(group):,} cases.", flush=True)
        for speed in ZOOM_TESTS:
            for template in (s for s in samples if s.speed == 7):
                case = replace(template, speed=speed)
                key = f"v{float(speed):.2f}/{template.pair}"
                for policy, wait in ((FIXED, FIXED_WAIT), (STATE, wait_for_state(case))):
                    rows.append(replay_case(case, policy, wait, providers, "speed_zoom", key))
            print(f"Closing speed {float(speed):.2f} m/s replayed on 192 pairs.", flush=True)
    return rows


def run(input_path, output):
    samples, pairs = read_pairs(input_path)
    n = len(samples)
    for sample in samples:
        for policy, wait in ((FIXED, FIXED_WAIT), (STATE, wait_for_state(sample))):
            if outcome(sample, wait) != observed(pairs[sample.pair][policy]):
                raise RuntimeError(f"Analytical reconstruction disagrees with original {policy}: {sample.pair}")

    state = score(samples, wait_for_state)
    baseline = score(samples, lambda s: FIXED_WAIT)
    grid_points = {}
    fixed_scan = []
    for i in range(int(START_DEADLINE / TICK) + 1):
        wait = i * TICK
        point = score(samples, lambda s: wait)
        grid_points.setdefault(point, []).append(wait)
        fixed_scan.append({"wait_s": float(wait), **point.record(n)})
    grid_front = pareto(grid_points)
    exact = []
    for low, high, wait in continuous_regimes(samples):
        point = score(samples, lambda s: wait)
        exact.append((low, high, wait, point))
    exact_front = pareto(point for _, _, _, point in exact)
    if exact_front != grid_front:
        raise RuntimeError("Continuous and sampled fixed fronts differ")
    safe_best = next(p for p in grid_front if p.boundary_reaches == 0)
    iso_best = next(p for p in grid_front if p.admissions >= state.admissions)
    strict_waits = {max(grid_points[safe_best]), min(grid_points[iso_best])}

    fixed_front = [{"min_grid_wait_s": float(min(grid_points[p])), "max_grid_wait_s": float(max(grid_points[p])),
                    "matching_grid_settings": len(grid_points[p]), "dominated_by_state": state.dominates(p),
                    **p.record(n)} for p in grid_front]
    paired = Counter((observed(pairs[s.pair][FIXED])[0], observed(pairs[s.pair][STATE])[0]) for s in samples)
    contingency = [
        {"fixed_12_s": "admitted", "state_admitted": paired[True, True], "state_not_admitted": paired[True, False]},
        {"fixed_12_s": "not_admitted", "state_admitted": paired[False, True], "state_not_admitted": paired[False, False]},
    ]
    coarse, fine = speed_rows(samples, pairs)
    flips = speed_transition(samples, fine)
    crossings = [
        {"pair": s.pair, "closing_speed_m_s": float(s.speed), "nav_true_age_ms": s.age_ms,
         "braking_m_s2": float(s.braking), "assignment": s.assignment,
         "delivery_s": None if s.arrival is None else float(s.arrival),
         "min_boundary_clearance_m": float(pairs[s.pair][FIXED]["min_boundary_clearance_m"]),
         "phase": "at_or_before_fixed_trip" if s.entry_time <= FIXED_WAIT else "after_fixed_trip"}
        for s in samples if observed(pairs[s.pair][FIXED])[1]
    ]
    if len(crossings) != baseline.boundary_reaches:
        raise RuntimeError("The phase map missed observed reaches")

    checks = replay(samples, grid_front, grid_points, strict_waits)
    summary = {
        "input_sha256": sha256(input_path.read_bytes()).hexdigest(),
        "assigned": n, "initial_distance_m": float(DISTANCE), "sample_period_ms": MONITOR_PERIOD_MS,
        "fixed_settings": len(fixed_scan), "distinct_fixed_outcomes": len(grid_points),
        "exact_fixed_regimes": len(exact), "fixed_frontier_points": len(grid_front),
        "same_continuous_and_sampled_frontier": exact_front == grid_front,
        "state_dominates_fixed_frontier_points": sum(state.dominates(p) for p in grid_front),
        "fixed_12_s": baseline.record(n), "state": state.record(n),
        "best_zero_reach_fixed": {**safe_best.record(n),
                                  "last_safe_grid_wait_s": float(max(grid_points[safe_best])),
                                  "continuum_safety_upper_exclusive_s": float(min(s.boundary_wait for s in samples))},
        "fixed_with_at_least_state_admissions": {**iso_best.record(n),
                                                  "first_grid_wait_s": float(min(grid_points[iso_best]))},
        "fixed_frontier": fixed_front, "paired_table": contingency, "coarse_speed": coarse, "speed_breakpoints": flips,
        "fixed_crossing_phase_counts": dict(Counter(r["phase"] for r in crossings)),
        "signed_replay_records": dict(Counter(r["stratum"] for r in checks)),
    }
    output.mkdir(parents=True, exist_ok=True)
    for filename, rows in (
        ("fixed_threshold_scan.csv", fixed_scan),
        ("fixed_frontier.csv", fixed_front),
        ("fixed_continuous_regimes.csv", [
            {"region": "point" if lo == hi else "open_interval", "lower_exact_s": str(lo), "upper_exact_s": str(hi),
             "evaluation_exact_s": str(wait), **point.record(n)} for lo, hi, wait, point in exact]),
        ("paired_admissions.csv", contingency),
        ("admissions_by_speed.csv", coarse),
        ("speed_zoom.csv", fine),
        ("fixed_12s_boundary_events.csv", crossings),
        ("signed_replay.csv", checks),
    ):
        write_csv(output / filename, rows)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=BASELINE)
    parser.add_argument("--output", type=Path, default=DESTINATION)
    opts = parser.parse_args()
    result = run(opts.input, opts.output)
    print(json.dumps({k: v for k, v in result.items() if k != "fixed_frontier"}, indent=2))
