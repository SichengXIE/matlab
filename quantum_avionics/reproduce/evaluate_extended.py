"""Extended evaluation for the quantum-avionics corridor admission study.

Computes and verifies:
1. Finite-size coherent-attack threshold bound B_{n,k} vs numerical 1-qubit SDP dual.
2. Full (n, erasure ell) and noise-tolerant (n, k, QBER) staged handoff sweeps
   across 200,000 paired trials for Fixed 12 s, Fixed 5.25 s, and State gate.
3. Extended kinematic, navigation, lookup-table baseline, prospective entry-envelope
   guard (fixed G=[-5, 5] m and matched G=[-6.5, 6.5] m), and first-order actuator
   braking-ramp + 2D lateral-drift dynamics stress tests across all 1,152 matched cases.

Runs with Python 3 standard library + NumPy + SciPy (no cbor2/cryptography required).
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import csv
import hashlib
import json
import math
import sys

import numpy as np
from scipy.optimize import brentq, minimize_scalar
from scipy.stats import binom

REPRO_DIR = Path(__file__).resolve().parent
ROOT_DIR = REPRO_DIR.parent
if str(REPRO_DIR) not in sys.path:
    sys.path.insert(0, str(REPRO_DIR))

from uav_joint_assurance_20261028.quantum import STATES, threshold_coherent_bound
from uav_tase_manuscript_20261028.analysis import handover_simulation as handover

FROZEN_DIR = REPRO_DIR / "frozen"
PRIMARY_CSV = FROZEN_DIR / "gate_trials.csv"
OUT_JSON = ROOT_DIR / "data" / "extended_results.json"

# Model constants matching gate_comparison.py / gate_pareto.py / evaluate_coupling.py
N_REP, N_PER_REP, SEED = 20, 10_000, 1729
SPEEDS = (6, 7, 8, 9, 10, 11)
NAV_AGES_MS = (0, 50, 96)
BRAKING = (1, 1.5, 2, 3)
DELIVERY_S = (0.4, 3.5, 5.0, 7.0, 9.0, 10.5, 11.95, 12.0, 12.05, 13.0, 15.0, 16.5, 20.5, 22.5)
ISSUE_S = 0.3
ISSUE_FLOOR_MS = 300
H_FRAC = F("0.05")
H = 0.05
TAU_FRAC = F("0.15")
TAU = 0.15
DISTANCE_FRAC = F(120)
DISTANCE = 120.0
X_ERROR_FRAC = F(2)
X_ERROR = 2.0
RESERVE_FRAC = F(15)
RESERVE = 15.0
CLOCK_AGE_FRAC = F("0.004")
CLOCK_AGE = 0.004
CLOCK_ERR_MS = 2
GATE_DEADLINE_MS = 12000
START_DEADLINE_MS = 22000
P_STAR = 0.75 + math.sqrt(2) / 8


def exact_state_wait(vf: F, af: F) -> F:
    """Exact rational state-gate wait time matching gate_pareto.state_wait."""
    # R(t) = D - v*t - e_x - v*(tau_clk + tau_f) - v^2/(2a) - m <= v*h
    # Triggers at the first 50 ms tick t = tick*h where R(t) <= v*h.
    guard = X_ERROR_FRAC + RESERVE_FRAC + vf * (CLOCK_AGE_FRAC + TAU_FRAC + H_FRAC) + vf * vf / (2 * af)
    threshold_t = (DISTANCE_FRAC - guard) / vf
    # First tick k such that k*H >= threshold_t
    q_ticks = threshold_t / H_FRAC
    tick = math.ceil(q_ticks)
    return tick * H_FRAC


def load_primary_samples():
    """Load the 1,152 matched pairs from frozen/gate_trials.csv."""
    with PRIMARY_CSV.open(newline="", encoding="utf-8") as f:
        raw = list(csv.DictReader(f))
    assert len(raw) == 2304, f"Expected 2304 rows, got {len(raw)}"
    by_pair = {}
    for row in raw:
        by_pair.setdefault(row["pair"], {})[row["policy"]] = row
    samples = []
    for pair, pair_dict in sorted(by_pair.items()):
        r = pair_dict["fixed_12_s"]
        v_num = float(r["closing_speed_m_s"])
        vf = F(str(int(v_num))) if v_num.is_integer() else F(r["closing_speed_m_s"])
        age_ms = int(r["nav_true_age_ms"])
        af = F(r["braking_m_s2"])
        arr = None if r["delivery_s"] in ("", "None") else F(r["delivery_s"])
        valid_arr = arr if r["provider_decision"] == "ACCEPT" else None
        samples.append((pair, vf, age_ms, af, valid_arr))
    return samples


def verify_threshold_sdp_dual() -> dict:
    """Independently verify B_{n,k} against the exact 1-qubit SDP dual matrix eigenvalues."""
    def w_sum_exp(c_a: int, c_b: int, a: int, z: int, lam: float) -> np.ndarray:
        mat = np.zeros((2, 2))
        for b in (0, 1):
            for s in (0, 1):
                ok_a = int(c_a != b or a == s)
                ok_b = int(c_b != b or z == s)
                vec = STATES[b, s]
                mat += 0.25 * math.exp(lam * (ok_a + ok_b)) * np.outer(vec, vec)
        return mat

    def numeric_sdp_bound(n: int, k: int) -> float:
        def log_obj(lam: float) -> float:
            total_tr = 0.0
            for c_a in (0, 1):
                for c_b in (0, 1):
                    me = max(
                        np.linalg.eigvalsh(w_sum_exp(c_a, c_b, a, z, lam)).max()
                        for a in (0, 1) for z in (0, 1)
                    )
                    total_tr += 2.0 * me
            mu = total_tr / 4.0
            return n * math.log(mu) - lam * 2 * (n - k)

        res = minimize_scalar(log_obj, bounds=(1e-7, 25.0), method="bounded")
        return float(math.exp(min(0.0, res.fun)))

    checks = []
    max_rel_err = 0.0
    for n, k in ((32, 0), (64, 0), (64, 1), (128, 0), (128, 1), (128, 2),
                 (256, 0), (256, 3), (256, 4), (512, 6), (512, 8), (512, 10),
                 (512, 12), (1024, 24), (2048, 48)):
        b_cf = threshold_coherent_bound(n, k)
        b_num = numeric_sdp_bound(n, k)
        rel = abs(b_num - b_cf) / max(b_cf, 1e-30)
        max_rel_err = max(max_rel_err, rel)
        assert rel < 1e-6, f"SDP mismatch at ({n},{k}): {b_cf} vs {b_num}"
        checks.append({"n": n, "k": k, "eta": k / n, "bound_closed_form": b_cf, "bound_sdp": b_num, "rel_err": rel})
    return {
        "p_star": P_STAR,
        "max_tolerable_eta": (1.0 - P_STAR) / 2.0,
        "max_tolerable_matched_qber": 1.0 - P_STAR,
        "max_relative_error_vs_sdp": max_rel_err,
        "verified_points": checks,
    }


def build_staged_streams():
    """Precompute the exact 200,000 paired provider/flight streams from evaluate_coupling.py."""
    population = list(product(SPEEDS, NAV_AGES_MS, BRAKING))
    speed_arr, _, brake_arr = np.array(population).T
    state_wait_arr = np.array([float(exact_state_wait(F(str(v)), F(str(a)))) for v, _, a in population])
    lag_s = np.array([*(np.array(DELIVERY_S) - ISSUE_S), np.inf])

    pre = []
    for i in range(N_REP):
        s = handover.streams(i, N_PER_REP)
        common_path = handover.start_path(s, "timed_copyable", s["release"])
        domain_time = common_path["start_at"][0]
        issue_time = np.maximum(ISSUE_FLOOR_MS, np.ceil(domain_time))
        mission_rng = np.random.default_rng(np.random.SeedSequence([SEED, i, 204]))
        cell = mission_rng.integers(len(population), size=N_PER_REP)
        lag = lag_s[mission_rng.integers(len(lag_s), size=N_PER_REP)]
        arrival = issue_time / 1000.0 + lag
        entry = DISTANCE / speed_arr[cell]
        reach_wait = entry - TAU - speed_arr[cell] / (2.0 * brake_arr[cell])
        copy_started = handover.honest_start(s, "timed_copyable", np.random.default_rng(np.random.SeedSequence([SEED, i, 7])))
        u_ret = np.random.default_rng(np.random.SeedSequence([SEED, i, 7])).random(N_PER_REP)
        pre.append((copy_started, issue_time, arrival, entry, reach_wait, state_wait_arr[cell], u_ret))
    return pre


def eval_staged_point(pre, pass_prob: float) -> dict:
    """Evaluate all three gates across the 200,000 paired streams at a given ticket pass probability."""
    totals = {p: Counter() for p in ("fixed12", "fixed525", "state")}
    session_starts = 0
    for copy_started, issue_time, arrival, entry, reach_wait, sw, u_ret in pre:
        started = copy_started & (u_ret < pass_prob)
        session_starts += int(started.sum())
        issued = started & (issue_time + CLOCK_ERR_MS < GATE_DEADLINE_MS)
        eff = np.where(issued, arrival, np.inf)
        for pname, wait in (("fixed12", 12.0), ("fixed525", 5.25), ("state", sw)):
            timely = (eff < np.minimum(wait, entry)) & (entry * 1000.0 + CLOCK_ERR_MS < START_DEADLINE_MS)
            reached = ~timely & (wait >= reach_wait)
            totals[pname]["safe_entries"] += int(timely.sum())
            totals[pname]["unauthorized_reaches"] += int(reached.sum())
    n_tot = N_REP * N_PER_REP
    out = {"assigned": n_tot, "session_starts": session_starts, "session_start_pct": 100.0 * session_starts / n_tot}
    for pname in ("fixed12", "fixed525", "state"):
        se = totals[pname]["safe_entries"]
        ur = totals[pname]["unauthorized_reaches"]
        out[pname] = {
            "safe_entries": se,
            "safe_pct": 100.0 * se / n_tot,
            "unauthorized_reaches": ur,
            "reach_pct": 100.0 * ur / n_tot,
        }
    return out


def run_nl_and_qber_sweeps(pre) -> dict:
    """Run (n, ell) erasure sweep and noise-tolerant (n, k, QBER) sweep."""
    # Exact reproduction check against evaluate_coupling.py baseline (n=64, ell=0.001, k=0)
    base_chk = eval_staged_point(pre, (1.0 - 0.001) ** 64)
    assert base_chk["session_starts"] == 160908, f"Expected 160908 starts, got {base_chk['session_starts']}"
    assert base_chk["state"]["safe_entries"] == 62308, f"Expected 62308 state safe entries, got {base_chk['state']['safe_entries']}"
    assert base_chk["state"]["unauthorized_reaches"] == 0
    assert base_chk["fixed525"]["safe_entries"] == 32249
    assert base_chk["fixed525"]["unauthorized_reaches"] == 0
    assert base_chk["fixed12"]["safe_entries"] == 68243
    assert base_chk["fixed12"]["unauthorized_reaches"] == 71664

    erasure_rows = []
    for ell in (0.0, 0.001, 0.005, 0.01):
        for n in (32, 64, 128, 256):
            pass_prob = (1.0 - ell) ** n
            ev = eval_staged_point(pre, pass_prob)
            erasure_rows.append({
                "n": n,
                "k": 0,
                "erasure_ell": ell,
                "qber": 0.0,
                "coherent_bound": threshold_coherent_bound(n, 0),
                "ticket_pass_prob": pass_prob,
                **ev,
            })

    # Noise-tolerant QBER sweep at baseline erasure ell = 0.001 and zero erasure ell = 0.0
    # Operating points: zero-tolerance contrast + best threshold k achieving B_{n,k} <= target
    qber_configs = [
        # Zero-tolerance degradation reference at n=64, ell=0.001
        (64, 0, 0.001, 0.01, "zero_tol_ref"),
        (64, 0, 0.001, 0.02, "zero_tol_ref"),
        (64, 0, 0.001, 0.03, "zero_tol_ref"),
        # Noise-tolerant threshold operating points at ell=0.001 (QBER 1%, 2%, 3%)
        (128, 1, 0.001, 0.01, "threshold_qber1"),
        (256, 3, 0.001, 0.01, "threshold_qber1"),
        (512, 6, 0.001, 0.01, "threshold_qber1"),
        (256, 4, 0.001, 0.02, "threshold_qber2"),
        (512, 8, 0.001, 0.02, "threshold_qber2"),
        (512, 10, 0.001, 0.02, "threshold_qber2"),
        (512, 10, 0.001, 0.03, "threshold_qber3"),
        (512, 12, 0.001, 0.03, "threshold_qber3"),
        (1024, 24, 0.001, 0.03, "threshold_qber3"),
        (2048, 48, 0.001, 0.03, "threshold_qber3"),
        # Also ell=0.0 pure QBER comparison for QBER=1%, 2%, 3%
        (256, 3, 0.0, 0.01, "pure_qber1"),
        (512, 8, 0.0, 0.02, "pure_qber2"),
        (1024, 24, 0.0, 0.03, "pure_qber3"),
        (2048, 48, 0.0, 0.03, "pure_qber3"),
    ]
    qber_rows = []
    for n, k, ell, qber, group in qber_configs:
        p_err = ell + (1.0 - ell) * (qber / 2.0)
        pass_prob = float(binom.cdf(k, n, p_err))
        ev = eval_staged_point(pre, pass_prob)
        qber_rows.append({
            "group": group,
            "n": n,
            "k": k,
            "eta": k / n,
            "erasure_ell": ell,
            "qber": qber,
            "per_qubit_fail_prob": p_err,
            "coherent_bound": threshold_coherent_bound(n, k),
            "ticket_pass_prob": pass_prob,
            **ev,
        })

    # Exact separability constants on the 200,000 paired streams
    ev_copy = eval_staged_point(pre, 1.0)
    ev_zero = eval_staged_point(pre, 0.0)
    separability = {
        "zero_reach_admission_ratio": ev_copy["state"]["safe_entries"] / ev_copy["fixed525"]["safe_entries"],
        "gates": {
            pname: {
                "a_copy_pct": ev_copy[pname]["safe_pct"],
                "r_copy_pct": ev_copy[pname]["reach_pct"],
                "r_no_permit_pct": ev_zero[pname]["reach_pct"],
                "delta_r_pp": ev_zero[pname]["reach_pct"] - ev_copy[pname]["reach_pct"],
            }
            for pname in ("fixed12", "fixed525", "state")
        },
    }

    return {
        "separability": separability,
        "erasure_sweep": erasure_rows,
        "qber_threshold_sweep": qber_rows,
    }


@dataclass(frozen=True)
class StressProfile:
    name: str
    actual_brake_factor: float = 1.0
    declared_brake_factor: float = 1.0
    speed_amplitude: float = 0.0
    bias_m: float = 0.0
    actuator_mode: str = "step_150ms"  # "step_150ms", "ramp_in_budget", "unmodeled_ramp"
    lateral_drift_m_s: float = 0.0


STRESS_PROFILES = (
    StressProfile("nominal"),
    StressProfile("brake_minus15_nominal_bound", actual_brake_factor=0.85),
    StressProfile("brake_plus15_nominal_bound", actual_brake_factor=1.15),
    StressProfile("bounded_combined_small_bias", 0.85, 0.85, 0.05, 0.5),
    StressProfile("bounded_combined_full_bias", 0.85, 0.85, 0.05, 2.0),
    StressProfile("actuator_ramp_in_budget", 0.85, 0.85, 0.05, 2.0, "ramp_in_budget", 0.4),
    StressProfile("actuator_unmodeled_ramp", 0.85, 0.85, 0.05, 2.0, "unmodeled_ramp", 0.4),
)


def integrate_braking_ramp(x0: float, v0: float, a_cmd: float, delay_s: float, ramp_tau_s: float) -> float:
    """Integrate longitudinal stopping clearance under command delay + 1st-order braking lag."""
    dt = 0.001
    x, v, a, t = x0, v0, 0.0, 0.0
    while v > 0.0 and t < 35.0:
        if t >= delay_s:
            a += (a_cmd - a) * (dt / ramp_tau_s)
        v_next = max(0.0, v - a * dt)
        x += 0.5 * (v + v_next) * dt
        v = v_next
        t += dt
    return -x


def run_extended_stress(samples) -> dict:
    """Evaluate all baselines, online state gate, prospective entry guards, and actuator dynamics."""
    cells = sorted({(s[1], s[2], s[3]) for s in samples})
    rng_b = np.random.default_rng(np.random.SeedSequence([SEED, 205]))
    unit_bias = dict(zip(cells, rng_b.uniform(-1, 1, len(cells)), strict=True))
    omega = 2.0 * math.pi / (START_DEADLINE_MS / 1000.0)

    def plant_pos(v: float, eps: float, t: float) -> float:
        return -DISTANCE + v * (t + eps * (1.0 - math.cos(omega * t)) / omega)

    def plant_vel(v: float, eps: float, t: float) -> float:
        return v * (1.0 + eps * math.sin(omega * t))

    policies = (
        "fixed12",
        "fixed525",
        "lookup_nominal",
        "lookup_derated",
        "lookup_derated_prospective_5m",
        "state_5m",
        "state_prospective_5m",
        "state_matched_6p5m",
    )

    out_rows = []
    for prof in STRESS_PROFILES:
        cell_cache = {}
        for vf, age_ms, af in cells:
            v, a, age_s = float(vf), float(af), age_ms / 1000.0
            bias = float(prof.bias_m * unit_bias[(vf, age_ms, af)])
            crossing = brentq(lambda t: plant_pos(v, prof.speed_amplitude, t), 0.0, 25.0)
            v_plus = v * (1.0 + prof.speed_amplitude)
            age_up = age_s + CLOCK_AGE
            dec_a = a * prof.declared_brake_factor
            guard = X_ERROR + RESERVE + v_plus * (age_up + TAU + H) + v_plus * v_plus / (2.0 * dec_a)
            trip_state = None
            for tick in range(START_DEADLINE_MS // 50 + 1):
                sampled = plant_pos(v, prof.speed_amplitude, tick * H - age_s) + bias
                if -sampled <= guard + 1e-9:
                    trip_state = tick * H
                    break
            assert trip_state is not None

            trip_lkp_nom = float(exact_state_wait(vf, af))
            # Open-loop derated lookup table (no live position sample x_hat)
            guard_der = X_ERROR + RESERVE + v_plus * (CLOCK_AGE + TAU + H) + v_plus * v_plus / (2.0 * dec_a)
            t_raw_der = (DISTANCE - guard_der) / v_plus
            trip_lkp_der = math.ceil((t_raw_der - 1e-12) / H) * H

            samp_c = plant_pos(v, prof.speed_amplitude, crossing - age_s) + bias
            rad = X_ERROR + v_plus * age_up
            time_ok = round(crossing * 1000) + CLOCK_ERR_MS < START_DEADLINE_MS
            ok_5m = (samp_c - rad >= -5.0) and (samp_c + rad <= 5.0) and time_ok
            ok_6p5m = (samp_c - rad >= -6.5) and (samp_c + rad <= 6.5) and time_ok
            # Causal worst-case prospective inclusion condition Eq. (5):
            # 2*e_x + 2*v^+*tau_n^+ <= W_G
            decl_5m = (2.0 * X_ERROR + 2.0 * v_plus * age_up <= 5.0 + 1e-12) and time_ok
            decl_6p5m = (2.0 * X_ERROR + 2.0 * v_plus * age_up <= 6.5 + 1e-12) and time_ok

            def clearance_fn(tr: float, v=v, a=a, eps=prof.speed_amplitude, act_bf=prof.actual_brake_factor, mode=prof.actuator_mode) -> float:
                if mode == "step_150ms":
                    st = tr + TAU
                    vst = plant_vel(v, eps, st)
                    return -plant_pos(v, eps, st) - vst * vst / (2.0 * a * act_bf)
                if mode == "ramp_in_budget":
                    return integrate_braking_ramp(plant_pos(v, eps, tr), plant_vel(v, eps, tr), a * act_bf, 0.10, 0.05)
                if mode == "unmodeled_ramp":
                    return integrate_braking_ramp(plant_pos(v, eps, tr), plant_vel(v, eps, tr), a * act_bf, 0.15, 0.05)
                raise ValueError(mode)

            cell_cache[(vf, age_ms, af)] = {
                "crossing": crossing,
                "trip_state": trip_state,
                "trip_lkp_nom": trip_lkp_nom,
                "trip_lkp_der": trip_lkp_der,
                "ok_5m": ok_5m,
                "ok_6p5m": ok_6p5m,
                "decl_5m": decl_5m,
                "decl_6p5m": decl_6p5m,
                "clr": clearance_fn,
            }

        for pol in policies:
            safe = wait_reaches = veto_reaches = 0
            clearances = []
            for _, vf, age_ms, af, valid_arr in samples:
                cc = cell_cache[(vf, age_ms, af)]
                crossing = cc["crossing"]
                tr = {
                    "fixed12": 12.0,
                    "fixed525": 5.25,
                    "lookup_nominal": cc["trip_lkp_nom"],
                    "lookup_derated": cc["trip_lkp_der"],
                    "lookup_derated_prospective_5m": cc["trip_lkp_der"],
                    "state_5m": cc["trip_state"],
                    "state_prospective_5m": cc["trip_state"],
                    "state_matched_6p5m": cc["trip_state"],
                }[pol]
                early = valid_arr is not None and float(valid_arr) < min(tr, crossing) - 1e-9

                if pol in ("lookup_derated_prospective_5m", "state_prospective_5m"):
                    admit_try = early and cc["decl_5m"]
                    entry_ok = cc["ok_5m"]
                elif pol == "state_matched_6p5m":
                    admit_try = early and cc["decl_6p5m"]
                    entry_ok = cc["ok_6p5m"]
                else:
                    admit_try = early
                    entry_ok = cc["ok_5m"]

                if admit_try:
                    if entry_ok:
                        safe += 1
                    else:
                        veto_reaches += 1
                else:
                    clr = cc["clr"](tr)
                    clearances.append(clr)
                    if clr <= 1e-9:
                        wait_reaches += 1

            pos_clrs = [c for c in clearances if c > 1e-9]
            out_rows.append({
                "profile": prof.name,
                "policy": pol,
                "assigned": len(samples),
                "safe_entries": safe,
                "waiting_reaches": wait_reaches,
                "effect_veto_reaches": veto_reaches,
                "unauthorized_reaches": wait_reaches + veto_reaches,
                "min_braking_clearance_m": min(clearances),
                "smallest_positive_clearance_m": min(pos_clrs) if pos_clrs else None,
            })

    # Verify exact match with frozen nominal & combined stress rows from evaluate_coupling.py
    lookup = {(r["profile"], r["policy"]): r for r in out_rows}
    assert (lookup["nominal", "state_5m"]["safe_entries"], lookup["nominal", "state_5m"]["unauthorized_reaches"]) == (417, 0)
    assert (lookup["bounded_combined_full_bias", "state_5m"]["safe_entries"],
            lookup["bounded_combined_full_bias", "state_5m"]["unauthorized_reaches"]) == (361, 7)
    assert lookup["bounded_combined_full_bias", "lookup_derated"]["waiting_reaches"] == 0
    assert lookup["bounded_combined_full_bias", "lookup_derated"]["effect_veto_reaches"] == 6
    assert (lookup["bounded_combined_full_bias", "lookup_derated_prospective_5m"]["safe_entries"],
            lookup["bounded_combined_full_bias", "lookup_derated_prospective_5m"]["unauthorized_reaches"]) == (200, 0)
    assert (lookup["bounded_combined_full_bias", "state_prospective_5m"]["safe_entries"],
            lookup["bounded_combined_full_bias", "state_prospective_5m"]["unauthorized_reaches"]) == (208, 0)
    assert (lookup["bounded_combined_full_bias", "state_matched_6p5m"]["safe_entries"],
            lookup["bounded_combined_full_bias", "state_matched_6p5m"]["unauthorized_reaches"]) == (368, 0)
    assert lookup["actuator_ramp_in_budget", "state_matched_6p5m"]["unauthorized_reaches"] == 0
    assert lookup["actuator_unmodeled_ramp", "state_matched_6p5m"]["unauthorized_reaches"] == 0

    return {"rows": out_rows}


def main():
    samples = load_primary_samples()
    sdp_check = verify_threshold_sdp_dual()
    pre = build_staged_streams()
    sweeps = run_nl_and_qber_sweeps(pre)
    stress = run_extended_stress(samples)

    payload = {
        "primary_input_sha256": hashlib.sha256(PRIMARY_CSV.read_bytes()).hexdigest(),
        "threshold_sdp_verification": sdp_check,
        "sweeps": sweeps,
        "extended_stress": stress,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote verified extended results -> {OUT_JSON}")
    print(f"SDP dual max relative error: {sdp_check['max_relative_error_vs_sdp']:.2e}")
    print("\n--- Erasure sweep summary (ell=0.001, 0.005) ---")
    for r in sweeps["erasure_sweep"]:
        if r["erasure_ell"] in (0.001, 0.005):
            print(
                f"ell={r['erasure_ell']:.3f} n={r['n']:3d} B={r['coherent_bound']:.2e} | "
                f"f12={r['fixed12']['safe_pct']:5.2f}%/{r['fixed12']['reach_pct']:5.2f}% "
                f"f525={r['fixed525']['safe_pct']:5.2f}%/0.00% "
                f"state={r['state']['safe_pct']:5.2f}%/0.00%"
            )
    print("\n--- QBER threshold summary (ell=0.001) ---")
    for r in sweeps["qber_threshold_sweep"]:
        if r["erasure_ell"] == 0.001:
            print(
                f"{r['group']:15s} n={r['n']:3d} k={r['k']:2d} q={100*r['qber']:.0f}% "
                f"B={r['coherent_bound']:.2e} pass={100*r['ticket_pass_prob']:5.2f}% | "
                f"f12={r['fixed12']['safe_pct']:5.2f}%/{r['fixed12']['reach_pct']:5.2f}% "
                f"f525={r['fixed525']['safe_pct']:5.2f}%/0.00% "
                f"state={r['state']['safe_pct']:5.2f}%/0.00%"
            )
    print("\n--- Extended Table III Stress Summary ---")
    by_prof = {}
    for r in stress["rows"]:
        by_prof.setdefault(r["profile"], {})[r["policy"]] = r
    for prof, d in by_prof.items():
        print(
            f"{prof:29s} | "
            f"f12={d['fixed12']['safe_entries']},{d['fixed12']['unauthorized_reaches']} | "
            f"f525={d['fixed525']['safe_entries']},{d['fixed525']['unauthorized_reaches']} | "
            f"lkp_n={d['lookup_nominal']['safe_entries']},{d['lookup_nominal']['unauthorized_reaches']} | "
            f"lkp_d={d['lookup_derated']['safe_entries']},{d['lookup_derated']['waiting_reaches']}+{d['lookup_derated']['effect_veto_reaches']} | "
            f"lkp_pr5={d['lookup_derated_prospective_5m']['safe_entries']},{d['lookup_derated_prospective_5m']['unauthorized_reaches']} | "
            f"st5={d['state_5m']['safe_entries']},{d['state_5m']['waiting_reaches']}+{d['state_5m']['effect_veto_reaches']} | "
            f"pr5={d['state_prospective_5m']['safe_entries']},{d['state_prospective_5m']['unauthorized_reaches']} | "
            f"m6.5={d['state_matched_6p5m']['safe_entries']},{d['state_matched_6p5m']['unauthorized_reaches']} "
            f"(minClr={d['state_matched_6p5m']['min_braking_clearance_m']:.2f}m)"
        )


if __name__ == "__main__":
    main()
