"""Paired exclusive session activations using the physical ticket outcome law."""

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from uav_joint_assurance_20261028.quantum import Noise, honest_single, interval, literature_bound, ticket_attack


PAPER = Path(__file__).resolve().parents[1]
DELAYS_MS = (0, 10, 100, 1000, 10000)
SCHEMES = ("pki_pop_local", "timed_copyable", "timed_qmt",
           "atomic_center", "trusted_holder_state", "single_owner")
ATTACK_NOISE = Noise()
HONEST_NOISE = Noise(erasure=0.001)
LABELS = {"pki_pop_local": "PKI/PoP local", "timed_copyable": "Timed copyable",
          "timed_qmt": "Timed QMT", "atomic_center": "Atomic center",
          "trusted_holder_state": "Trusted holder state", "single_owner": "Single owner"}


def check_invariants(checks):
    """Evaluate guards even under python -O; never report an unchecked pass."""
    evaluated = {name: bool(np.all(value)) for name, value in checks.items()}
    failed = [name for name, passed in evaluated.items() if not passed]
    if failed:
        raise RuntimeError("SIMULATION_INVARIANT_FAILED: " + ", ".join(failed))
    return evaluated


def first_only(candidates, times):
    out = np.zeros_like(candidates)
    winner = np.argmin(np.where(candidates, times, np.inf), axis=0)
    idx = np.flatnonzero(candidates.any(axis=0))
    out[winner[idx], idx] = True
    return out


def propagate(candidates, times, delay_ms):
    """Known remote spend/start blocks the later event; propagation wins ties."""
    first = first_only(candidates, times)
    first_time = np.min(np.where(candidates, times, np.inf), axis=0)
    return first | (candidates & (times < first_time + delay_ms))


def streams(replication, n=10000, ticket_size=64):
    rng = np.random.default_rng(np.random.SeedSequence([1729, replication, 154]))
    up, down = rng.uniform(10, 60, (2, n)), rng.uniform(10, 60, (2, n))
    sent = np.vstack((np.zeros(n), rng.uniform(0, 300, n)))
    edge = rng.random((2, n)) < .95
    links = rng.random((4, 2, n)) < .98
    clock = rng.uniform(-2, 2, (2, n))
    submitted = sent + 2*up + down + 8 + ticket_size*.02
    prefix = edge & links[:3].all(axis=0)
    timed = prefix & (submitted + clock < 250)
    release = 258 - clock + rng.uniform(0, 10, (2, n))
    permit_up = rng.random((2, n)) < .98
    gateway_service = rng.uniform(1, 5, (2, n))
    permit_delay = rng.uniform(20, 80, (2, n))
    endpoint_service = rng.uniform(1, 5, (2, n))
    physical = rng.choice(4, n, p=ticket_attack("JOINT_INPUT_REFERENCE", ticket_size, ATTACK_NOISE).ravel())
    center_up = rng.random(n) < .90
    center_links = rng.random((2, 2, n)) < .98
    center_request, center_return = rng.uniform(30, 180, (2, 2, n))
    owner_up = rng.random(n) < .85
    return locals()


def start_path(s, scheme, timing, gate_deadline_ms=12000, start_deadline_ms=22000):
    """The shared reply/permit/effect path, including both deadline guards."""
    reply_up = s["links"][3].copy()
    received = timing + s["down"]
    if scheme == "atomic_center":
        reply_up &= s["center_links"][1]
        received += s["center_return"]
    permit_at = received + s["gateway_service"]
    start_at = permit_at + s["permit_delay"] + s["endpoint_service"]
    gate_ok = permit_at + 2 < gate_deadline_ms
    start_ok = start_at + 2 < start_deadline_ms
    return {"reply_up": reply_up, "permit_at": permit_at, "start_at": start_at,
            "gate_ok": gate_ok, "start_ok": start_ok,
            "ready": reply_up & s["permit_up"] & gate_ok & start_ok}


def honest_start(s, scheme, rng, ticket_size=64, noise=HONEST_NOISE, d=0,
                 *, gate_deadline_ms=12000, start_deadline_ms=22000):
    """One presentation at domain d, with no competing remote presentation."""
    if d not in (0, 1):
        raise ValueError("honest destination must be 0 or 1")
    timing = s["submitted"] if scheme == "pki_pop_local" else s["release"]
    if scheme == "pki_pop_local":
        candidates = s["prefix"][d]
    elif scheme in ("timed_copyable", "trusted_holder_state"):
        candidates = s["timed"][d]
    elif scheme == "timed_qmt":
        keep = honest_single(noise) ** ticket_size
        candidates = s["timed"][d] & (rng.random(len(s["timed"][d])) < keep)
    elif scheme == "atomic_center":
        candidates = s["timed"][d] & s["center_up"] & s["center_links"][0][d]
        timing = s["release"] + s["center_request"]
    elif scheme == "single_owner":
        # A is the designated owner; B cannot activate under this policy.
        candidates = s["timed"][d] & s["owner_up"] & (d == 0)
    else:
        raise ValueError("unknown honest session activation scheme: " + str(scheme))
    path = start_path(s, scheme, timing, gate_deadline_ms, start_deadline_ms)
    return candidates & path["ready"][d]


def pipeline(s, scheme, delay_ms):
    physical = np.vstack((s["physical"] >= 2, s["physical"] % 2 == 1))
    timing = s["release"]
    if scheme == "pki_pop_local":
        candidates, timing = s["prefix"], s["submitted"]
    elif scheme in ("timed_copyable", "timed_qmt"):
        candidates = s["timed"].copy()
        if scheme == "timed_qmt":
            candidates &= physical
    elif scheme == "trusted_holder_state":
        candidates = first_only(s["timed"], s["submitted"])
    elif scheme == "single_owner":
        candidates = s["timed"].copy()
        candidates[1] = False
        candidates[0] &= s["owner_up"]
    elif scheme == "atomic_center":
        can_reach = s["timed"] & s["center_up"] & s["center_links"][0]
        timing = s["release"] + s["center_request"]
        candidates = first_only(can_reach, timing)
    else:
        raise ValueError("unknown session activation scheme")
    accepts = propagate(candidates, timing, delay_ms)
    path = start_path(s, scheme, timing)
    replies = accepts & path["reply_up"]
    start_at = path["start_at"]
    start_candidates = accepts & path["ready"]
    starts = propagate(start_candidates, start_at, delay_ms)
    dual = starts.all(axis=0)
    invariants = check_invariants({
        "trialwise_start_implies_own_accept": ~starts | accepts,
        "trialwise_dual_start_implies_dual_accept": ~dual | accepts.all(axis=0)})
    return {"accepts": accepts, "replies": replies, "starts": starts,
            "start_at": start_at, "dual": dual, "any": starts.any(axis=0),
            "invariants": invariants}


def run(replications=20, trials=10000, ticket_size=64):
    if any(type(x) is not int or x <= 0 for x in (replications, trials, ticket_size)):
        raise ValueError("replications, trials, and ticket_size must be positive integers")
    counts = {(d, k): {"dual_start_count": 0, "any_start_count": 0,
                       "dual_accept_count": 0, "dual_reply_count": 0,
                       "both_start_paths_count": 0, "start_latency_sum_ms": 0.,
                       "total_starts": 0, "replications": []}
              for d in DELAYS_MS for k in SCHEMES}
    witnesses, invariants = [], {}
    honest_configs = [(scheme, ATTACK_NOISE) for scheme in SCHEMES]
    honest_configs.append(("timed_qmt", HONEST_NOISE))
    honest_rows = [{"scheme": scheme, "ticket_size": ticket_size if scheme == "timed_qmt" else None,
                    "noise": asdict(noise) if scheme == "timed_qmt" else None,
                    "honest_retention": honest_single(noise)**ticket_size if scheme == "timed_qmt" else None,
                    "start_count": 0, "gate_guard_failures": 0, "start_guard_failures": 0,
                    "replications": []} for scheme, noise in honest_configs]
    for rep in range(replications):
        s = streams(rep, trials, ticket_size)
        for row, (scheme, noise) in zip(honest_rows, honest_configs, strict=True):
            rng = np.random.default_rng(np.random.SeedSequence([1729, rep, 7]))
            started = honest_start(s, scheme, rng, ticket_size, noise)
            timing = (s["submitted"] if scheme == "pki_pop_local" else
                      s["release"] + s["center_request"] if scheme == "atomic_center" else s["release"])
            path = start_path(s, scheme, timing)
            record = {"replication": rep, "start_count": int(started.sum()),
                      "gate_guard_failures": int((~path["gate_ok"][0]).sum()),
                      "start_guard_failures": int((~path["start_ok"][0]).sum())}
            for key, value in record.items():
                if key != "replication":
                    row[key] += value
            row["replications"].append(record)
        for delay in DELAYS_MS:
            paired = {k: pipeline(s, k, delay) for k in SCHEMES}
            paired_checks = check_invariants({
                "trialwise_quantum_dual_subset_of_matched_copyable":
                ~paired["timed_qmt"]["dual"] | paired["timed_copyable"]["dual"]})
            for name, passed in paired_checks.items():
                invariants[name] = invariants.get(name, passed) and passed
            for scheme, r in paired.items():
                for name, passed in r["invariants"].items():
                    invariants[name] = invariants.get(name, passed) and passed
                c = counts[delay, scheme]
                record = {"replication": rep, "dual_start_count": int(r["dual"].sum()),
                          "any_start_count": int(r["any"].sum()),
                          "dual_accept_count": int(r["accepts"].all(axis=0).sum()),
                          "dual_reply_count": int(r["replies"].all(axis=0).sum()),
                          "total_starts": int(r["starts"].sum()),
                          "start_latency_sum_ms": float(r["start_at"][r["starts"]].sum()),
                          "both_start_paths_count": int(paired["timed_copyable"]["dual"].sum())}
                for key, value in record.items():
                    if key != "replication":
                        c[key] += value
                c["replications"].append(record)
            if not witnesses and delay == 1000:
                ix = np.flatnonzero(paired["timed_copyable"]["dual"])
                if len(ix):
                    i = int(ix[0])
                    witnesses.append({"replication": rep, "trial": i, "scheme": "timed_copyable",
                                      "decision_ms": s["release"][:, i].tolist(),
                                      "start_ms": paired["timed_copyable"]["start_at"][:, i].tolist(),
                                      "local_start_counts": paired["timed_copyable"]["starts"][:, i].astype(int).tolist(),
                                      "shared_journal": False})
    total, bound = replications*trials, literature_bound(ticket_size)
    for row in honest_rows:
        row.update({"trials": total, "start_rate": row["start_count"]/total,
                    "start_wilson95": interval(row["start_count"], total)})
    rows = []
    for (delay, scheme), c in counts.items():
        any_count, dual_count = c["any_start_count"], c["dual_start_count"]
        c.update({"propagation_ms": delay, "scheme": scheme, "trials": total,
                  "dual_start_rate": dual_count / total, "dual_start_wilson95": interval(dual_count, total),
                  "any_start_rate": any_count / total, "any_start_wilson95": interval(any_count, total),
                  "dual_given_any": dual_count / any_count if any_count else None,
                  "dual_given_any_wilson95": interval(dual_count, any_count),
                  "mean_start_ms": c["start_latency_sum_ms"] / c["total_starts"] if c["total_starts"] else None,
                  "predicted_dual_start_rate": (c["both_start_paths_count"] / total * bound
                                                 if scheme == "timed_qmt" else None)})
        row_checks = check_invariants({"rowwise_dual_counts_nested":
            c["dual_start_count"] <= c["dual_reply_count"] <= c["dual_accept_count"]})
        if delay == 0 or scheme in SCHEMES[3:]:
            row_checks.update(check_invariants({"serialized_or_instant_control_has_no_dual_start":
                                               dual_count == 0}))
        for name, passed in row_checks.items():
            invariants[name] = invariants.get(name, passed) and passed
        rows.append(c)
    return {"status": "PAIRED_TWO_DOMAIN_SIMULATION", "master_seed": 1729,
            "replications": replications, "trials_per_replication": trials,
            "ticket_size": ticket_size, "epsilon_joint_upper_bound": bound,
            "adversary_class": "JOINT_INPUT", "attack_strategy": "JOINT_INPUT_OPTIMAL",
            "physical_noise": asdict(ATTACK_NOISE),
            "honest_single_presentation": {
                "event": "One honest presentation at domain A at time 0 completes its endpoint start; no second presentation or retry.",
                "destination": "DOMAIN-A", "presentation_ms": 0,
                "network_seed_components": [1729, "replication", 154],
                "retention_seed_components": [1729, "replication", 7],
                "gate_deadline_ms": 12000, "start_deadline_ms": 22000,
                "deadline_scope": "Both guards are evaluated. They are inactive for this early-request population; rates measure pipeline completion and retention, not near-deadline service.",
                "guard_failure_denominator": "All hypothetical timing paths, before applying availability or physical retention.",
                "owner_scope": "Domain A is the fixed owner's domain; this row does not provide either-domain service (R1).",
                "rows": honest_rows},
            "randomness_scope": "Seeded NumPy streams reproduce the model; cryptographic unpredictability is an external protocol assumption.",
            "any_start_metric_scope": "At least one attacker-induced domain start, not honest availability.",
            "single_owner_scope": "Restricts activation to domain A and violates R1 (either provisioned domain can verify).",
            "conditional_metric_scope": "P(dual start | at least one start) under the joint-input attack, not an optimized conditional security bound.",
            "parameters": {"edge_availability": .95, "each_exchange_link_success": .98,
                           "request_offset_ms": [0, 300], "exchange_one_way_ms": [10, 60],
                           "clock_error_ms": 2, "cutoff_ms": 250, "release_ms": 258,
                           "permit_link_success": .98, "permit_one_way_ms": [20, 80],
                           "gateway_service_ms": [1, 5], "endpoint_service_ms": [1, 5],
                           "central_availability": .90, "central_one_way_ms": [30, 180],
                           "central_link_success": .98, "owner_availability": .85,
                           "gate_deadline_ms": 12000, "start_deadline_ms": 22000},
            "event_order": "Known remote spend is checked before acceptance; known remote start is checked before effect. Propagation wins exact ties.",
            "prediction": "For the matched pair, two physical passes reproduce the same complete start pipeline as copyable credentials. Physical outcomes are independent of network and pipeline streams, giving E[P(DS|network)] = P(both matched start paths)*B_n.",
            "trusted_state_policy": "An atomic holder gate allows only the earliest admissible challenge response. This benchmark grants its chosen branch knowledge of prefix completion, favoring the trusted-state control.",
            "invariant_check_mode": "Explicit runtime guards evaluated from sampled events and counts; active under python -O.",
            "invariants": check_invariants(invariants),
            "rows": rows, "witnesses": witnesses}



def display_scheme(scheme):
    if not isinstance(scheme, str) or not scheme:
        raise ValueError("scheme must be a nonempty string")
    escapes = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
               "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
               "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return LABELS.get(scheme, "".join(escapes.get(c, c) for c in scheme))


def selection_table(result):
    """Join requirements and observed attack/honest outcomes by scheme."""
    attack = {r["scheme"]: r for r in result["rows"] if r["propagation_ms"] == 1000}
    honest = {r["scheme"]: r for r in result["honest_single_presentation"]["rows"]
              if r["noise"] is None or r["noise"]["erasure"] == .001}
    lines = [r"\begin{tabularx}{\textwidth}{@{}Xcccrrr@{}}", r"\toprule",
             r"Scheme & R1 & R2 & R3 & Honest session start (\%) & Dual session starts & \(\rho_{\rm start}\) (\%)\\\midrule"]
    for scheme in SCHEMES:
        a, h = attack[scheme], honest[scheme]
        requirements = [scheme != "single_owner", scheme != "atomic_center",
                        scheme != "trusted_holder_state"]
        cells = " & ".join("Yes" if ok else "No" for ok in requirements)
        rho = "--" if a["dual_given_any"] is None else f"{100*a['dual_given_any']:.2f}"
        lines.append(display_scheme(scheme) + f" & {cells} & {100*h['start_rate']:.2f}"
                     + f" & {a['dual_start_count']:,} & {rho}" + r"\\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabularx}", ""])


def write(result, output_dir=None):
    """Render self-contained results; create a missing output directory.

    Unknown display labels use escaped identifiers. A malformed result fails
    with a schema error before any output is replaced.
    """
    if not isinstance(result, dict) or not isinstance(result.get("rows"), list):
        raise ValueError("simulation result must contain a rows list")
    honest = result.get("honest_single_presentation")
    if not isinstance(honest, dict) or not isinstance(honest.get("rows"), list):
        raise ValueError("simulation result must contain honest_single_presentation.rows; rerun the current simulator")
    required = {"scheme", "propagation_ms", "any_start_rate", "dual_start_count",
                "dual_given_any", "dual_start_rate", "predicted_dual_start_rate"}
    for row in result["rows"]:
        if not isinstance(row, dict) or not required <= row.keys():
            raise ValueError("attack row is missing required event/rate fields")
        display_scheme(row["scheme"])
    for row in honest["rows"]:
        if not isinstance(row, dict) or not {"scheme", "noise", "start_rate"} <= row.keys():
            raise ValueError("honest row is missing scheme, noise, or start_rate")
        display_scheme(row["scheme"])
    table = [r"\begin{tabularx}{\columnwidth}{@{}Xrrr@{}}", r"\toprule",
             r"Scheme & \shortstack{Any attack\\start (\%)} & Dual starts & \(\rho_{\rm start}\) (\%)\\\midrule"]
    for row in result["rows"]:
        if row["propagation_ms"] == 1000:
            rho = "--" if row["dual_given_any"] is None else f"{100*row['dual_given_any']:.2f}"
            table.append(display_scheme(row["scheme"]) +
                         rf" & {100*row['any_start_rate']:.2f} & {row['dual_start_count']:,} & {rho}\\")
    table.extend((r"\bottomrule", r"\end{tabularx}", ""))
    scan = ["propagation_ms,pki_pop_pct,copyable_pct,qmt_pct,qmt_prediction_pct"]
    for delay in sorted({row["propagation_ms"] for row in result["rows"]}):
        if delay == 0:  # Zero is recorded in JSON and annotated on the log-axis plot.
            continue
        matched = {r["scheme"]: r for r in result["rows"] if r["propagation_ms"] == delay}
        needed = {"pki_pop_local", "timed_copyable", "timed_qmt"}
        if not needed <= matched.keys():
            raise ValueError(f"delay {delay} is missing required scan schemes: {sorted(needed-matched.keys())}")
        pki, copyable, quantum = (matched[k] for k in ("pki_pop_local", "timed_copyable", "timed_qmt"))
        scan.append(f"{delay},{100*pki['dual_start_rate']:.12g},"
                    f"{100*copyable['dual_start_rate']:.12g},"
                    f"{100*quantum['dual_start_rate']:.12g},"
                    f"{100*quantum['predicted_dual_start_rate']:.12g}")
    service = [r"\begin{tabularx}{\columnwidth}{@{}Xrr@{}}", r"\toprule",
               r"Scheme & \(\ell\) & \shortstack{Honest start\\(\%)}\\\midrule"]
    for row in honest["rows"]:
        noise = row["noise"]
        if noise is not None and (not isinstance(noise, dict) or "erasure" not in noise):
            raise ValueError("honest noise must be null or include erasure")
        erasure = "--" if noise is None else f"{noise['erasure']:g}"
        service.append(display_scheme(row["scheme"]) +
                       rf" & {erasure} & {100*row['start_rate']:.2f}\\")
    service.extend((r"\bottomrule", r"\end{tabularx}", ""))
    outputs = {"handover_simulation.json": json.dumps(result, indent=2) + "\n",
               "handover_table.tex": "\n".join(table),
               "session_activation_delay_scan.csv": "\n".join(scan) + "\n",
               "honest_service_table.tex": "\n".join(service),
               "scheme_selection_table.tex": selection_table(result)}
    folder = Path(output_dir) if output_dir is not None else PAPER / "data"
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in outputs.items():
        (folder / name).write_text(content)


if __name__ == "__main__":
    result = run()
    write(result)
    for r in result["rows"]:
        if r["scheme"] in ("timed_copyable", "timed_qmt"):
            print(r["propagation_ms"], r["scheme"], r["dual_start_count"], r["any_start_count"],
                  r["dual_start_wilson95"], r["predicted_dual_start_rate"])
