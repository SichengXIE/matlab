"""Paired signed authorization and one-dimensional flight trials."""

import argparse
from contextlib import ExitStack, contextmanager
import csv
from dataclasses import dataclass, replace
from itertools import product
import json
from pathlib import Path
from statistics import quantiles
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import numpy as np

from uav_joint_assurance_20261028 import protocol as p
from uav_joint_assurance_20261028.config import ResearchConfig
from uav_joint_assurance_20261028.mission import MissionCase, simulate
from uav_joint_assurance_20261028.quantum import Noise

from . import handover_protocol as h
from .session_corridor_bridge import SessionCorridorBridge


FIXED = "fixed_12_s"
STATE = "state_based"
POLICIES = (FIXED, STATE)
SPEEDS = (6., 7., 8., 9., 10., 11.)
NAV_AGES_MS = (0, 50, 96)
BRAKING = (1., 1.5, 2., 3.)
DELIVERY_S = (.4, 3.5, 5., 7., 9., 10.5, 11.95, 12., 12.05, 13., 15., 16.5, 20.5, 22.5)
MONITOR_PERIOD_MS = 50
ISSUE_S = .3
BASE = ResearchConfig(horizon_s=120.)
OUTPUT = Path(__file__).resolve().parents[1] / "output" / "approach_gate_comparison_20261123"


@dataclass(frozen=True)
class Navigation:
    true_age_ms: int
    receiver_error_ms: int = 0
    source_error_ms: int = 0
    position_bias_m: float = 0.

    def age_upper_ms(self, cfg):
        return self.true_age_ms + self.receiver_error_ms - self.source_error_ms + 2 * cfg.clock_error_ms

    def sampled_position(self, x, actual_speed):
        return x - actual_speed * self.true_age_ms / 1000 + self.position_bias_m


@dataclass(frozen=True)
class WaitGate:
    policy: str
    cfg: ResearchConfig
    navigation: Navigation
    period_ms: int = MONITOR_PERIOD_MS
    fixed_wait_ms: int | None = None

    def __call__(self, seconds, x, actual_speed):
        age_upper = self.navigation.age_upper_ms(self.cfg)
        if not 0 <= age_upper <= self.cfg.nav_max_age_ms:
            return "STALE_NAVIGATION"
        if self.policy == FIXED:
            cutoff_ms = self.cfg.gate_deadline_ms if self.fixed_wait_ms is None else self.fixed_wait_ms
            return "AUTHORIZATION_DEADLINE" if round(seconds * 1000) >= cutoff_ms else None
        speed_bound = self.cfg.approach_speed_m_s
        sampled_distance = self.cfg.entry_x_m - self.navigation.sampled_position(x, actual_speed)
        required_distance = (
            self.cfg.boundary_margin_m + self.cfg.position_error_m
            + speed_bound * (age_upper / 1000 + self.cfg.reaction_s + self.period_ms / 1000)
            + speed_bound**2 / (2 * self.cfg.braking_accel_m_s2)
        )
        if sampled_distance <= required_distance + 1e-9:
            return "AUTHORIZATION_RECOVERY_LIMIT"
        return None


class MeasuredBridge(SessionCorridorBridge):
    def __init__(self, provider, record, cfg, navigation):
        self.navigation = navigation
        self.trip_started_ns = None
        self.commit_wall_ms = None
        super().__init__(provider, record, cfg)

    def conditions(self, seconds, *, nav_valid=True, x=0.):
        nav = self.navigation
        now = round(seconds * 1000)
        sample = nav.sampled_position(x, self.cfg.approach_speed_m_s)
        radius = self.cfg.position_error_m + self.cfg.approach_speed_m_s * nav.age_upper_ms(self.cfg) / 1000
        region_ok = (
            sample - radius >= self.action.entry_min_cm / 100
            and sample + radius <= self.action.entry_max_cm / 100
            and self.action.altitude_min_cm / 100 <= self.cfg.altitude_m <= self.action.altitude_max_cm / 100
        )
        return p.Conditions(now + nav.receiver_error_ms, now - nav.true_age_ms + nav.source_error_ms,
                            self.cfg.clock_error_ms, self.action.authority_epoch,
                            p.digest(self.action.body()), nav_valid, region_ok)

    def inhibit(self, reason):
        self.trip_started_ns = perf_counter_ns()
        super().inhibit(reason)
        self.commit_wall_ms = (perf_counter_ns() - self.trip_started_ns) / 1e6


@contextmanager
def provider_session(expected):
    """Make a real signed A-domain verdict and, for ACCEPT, start its endpoint."""
    with ExitStack() as stack:
        root = Path(stack.enter_context(TemporaryDirectory()))
        issuer, vk, gk, sk = (Ed25519PrivateKey.generate() for _ in range(4))
        rng = np.random.default_rng(1729)
        ent, memory, record_private, holder = p.issue(h.HandoverContext(), issuer, 8, rng)
        record = p.authenticate(ent, issuer.public_key(), "ISSUE-v1")
        core = p.Verifier(root / "verifier.db", "A", vk, ent, record_private,
                          issuer.public_key(), np.random.default_rng(1730), create=True)
        stack.callback(core.close)
        module = p.TokenModule(root / "holder.db", ent, memory, holder, issuer.public_key(), create=True)
        stack.callback(module.close)
        supervisor = p.Supervisor(root / "supervisor.db", create=True)
        stack.callback(supervisor.close)
        domain = "DOMAIN-A"
        verifier = h.DomainVerifier(core, domain)
        gateway = h.DomainGateway(root / "gateway.db", record, domain, gk, vk.public_key(), supervisor, create=True)
        stack.callback(gateway.close)
        endpoint = h.DomainEndpoint(root / "endpoint.db", record, domain, gk.public_key(),
                                    vk.public_key(), supervisor, sk, create=True)
        stack.callback(endpoint.close)

        challenge = verifier.challenge(10)
        inner = p.authenticate(challenge, vk.public_key(), h.label("CHALLENGE", domain))["core_challenge"]
        noise = Noise(erasure=1.) if expected == "REJECT" else Noise()
        evidence = module.consume(inner, vk.public_key(), 20, rng, noise)
        receipt = h.evidence_envelope(record, domain, inner, evidence, holder)
        if verifier.submit(receipt, 40) != "PENDING":
            raise RuntimeError("unexpected verifier submission result")
        verdict = verifier.poll(core.logic.release_ms)
        inner_verdict = p.authenticate(verdict, vk.public_key(), h.label("VERDICT", domain))["core_verdict"]
        decision = p.authenticate(inner_verdict, vk.public_key(), "VERDICT-v1")["decision"]
        if decision != expected:
            raise RuntimeError("provider fixture did not produce the requested terminal verdict")
        action = endpoint.action
        current = p.Conditions(290, 290, 2, action.authority_epoch, p.digest(action.body()))
        if decision == "ACCEPT":
            permit = gateway.dispatch(receipt, verdict, current)
            endpoint.receive(permit, current)
            if endpoint.start(lambda: current, p.Actuator()) != "STARTED":
                raise RuntimeError("accepted provider session did not start")
        yield {"id": domain, "endpoint": endpoint, "gkey": gk, "skey": sk}, record, decision


def at(events, kind):
    return next((event["time_s"] for event in events if event["event"] == kind), None)


def elapsed_ms(first, second):
    if first is not None and second is not None:
        return round((second - first) * 1000, 6)
    return None


def trial(provider, case, cfg, nav, policy, *, pair, stratum, assignment, keep_trace=False, dt_s=None,
          fixed_wait_ms=None):
    gate = WaitGate(policy, cfg, nav, fixed_wait_ms=fixed_wait_ms)
    with MeasuredBridge(*provider[:2], cfg, nav) as bridge:
        result = simulate(case, cfg, trace=keep_trace, hooks=bridge, wait_gate=gate, dt_s=dt_s)
        events = result["events"]
        start, trip, commit, brake = (at(events, k) for k in
                                     ("ACTUAL_CORRIDOR_ENTRY", "FCC_SAFETY_TRIGGER",
                                      "FCC_REVOCATION_COMMITTED", "BRAKE_START"))
        issue_result, delivery_result = (
            next((e["result"] for e in bridge.interface_events if e["event"] == kind), None)
            for kind in ("PERMIT_ISSUE", "PERMIT_INTERFACE")
        )
        if result["endpoint_effect_count"] != int(start is not None):
            raise RuntimeError(f"flight and signed endpoint effects disagree for {pair} / {policy}")
        row = {
            "pair": pair, "stratum": stratum, "assignment": assignment, "policy": policy,
            "closing_speed_m_s": cfg.approach_speed_m_s, "braking_m_s2": cfg.braking_accel_m_s2,
            "nav_true_age_ms": nav.true_age_ms, "nav_age_upper_ms": nav.age_upper_ms(cfg),
            "nav_position_bias_m": nav.position_bias_m, "nav_receiver_error_ms": nav.receiver_error_ms,
            "nav_source_error_ms": nav.source_error_ms,
            "provider_decision": provider[2], "delivery_s": case.permit_delivery_s,
            "signed_issue_result": issue_result, "signed_delivery_result": delivery_result,
            "permit_queued_s": at(events, "PERMIT_QUEUED"), "corridor_entry_s": start,
            "timely_entry": start is not None and not result["unauthorized_entry"],
            "unauthorized_boundary_reach": result["unauthorized_entry"],
            "min_boundary_clearance_m": round(result["minimum_boundary_margin_without_entry_m"], 6),
            "terminal_mode": result["final_mode"], "energy_remaining_j": round(result["remaining_energy_j"], 6),
            "stop_position_m": None if result["stop_x_m"] is None else round(result["stop_x_m"], 6),
            "trip_reason": result["fcc_triggers"][0]["reason"] if result["fcc_triggers"] else None,
            "trip_s": trip, "epoch_commit_s": commit, "brake_start_s": brake,
            "sim_trigger_to_commit_ms": elapsed_ms(trip, commit),
            "sim_commit_to_brake_ms": elapsed_ms(commit, brake),
            "wall_supervisor_commit_ms": bridge.commit_wall_ms,
            "end_epoch": bridge.supervisor.epoch,
        }
        if keep_trace:
            return row, {"mission": result, "interfaces": bridge.interface_events}
        return row


def stale_effect_probe(provider, queued_copies):
    """Time the real host journal and probe the effect path through journal reopen."""
    with MeasuredBridge(*provider[:2], BASE, Navigation(50)) as bridge:
        if not bridge.queue_permit(.4):
            raise RuntimeError("fault probe did not queue the signed permit")
        old_permit = bridge.pending_delivery
        bridge.inhibit("AAG_HEALTH_FAILURE")
        before_restart_blocked = not bridge.start_action(1.15, True, BASE.entry_x_m)
        first_probe_ms = (perf_counter_ns() - bridge.trip_started_ns) / 1e6
        first_result = bridge.interface_events[-1]["result"]

        bridge.gateway.close()
        bridge.gateway = p.Journal(bridge.root / "corridor-gateway.sqlite",
                                   {"role": "CORRIDOR_BRIDGE", "action": bridge.action.body()})
        persisted = bridge.gateway.data == old_permit
        bridge.endpoint.close()
        bridge.supervisor.close()
        bridge.supervisor = p.Supervisor(bridge.root / "aircraft-supervisor.sqlite")
        bridge.endpoint = bridge.open_endpoint(recover=True)
        after_restart_blocked = not bridge.start_action(1.15, True, BASE.entry_x_m)
        bridge.supervisor.restore(True)
        backlog_started = perf_counter_ns()
        for _ in range(queued_copies):
            bridge.deliver_permit(1.15)
        backlog_ms = (perf_counter_ns() - backlog_started) / 1e6
        after_restore_blocked = not bridge.start_action(1.15, True, BASE.entry_x_m)
        block_reason = "SUPERVISOR_INHIBIT_OR_OLD_EPOCH"
        if (not all((persisted, before_restart_blocked, after_restart_blocked, after_restore_blocked))
                or first_result != block_reason or bridge.interface_events[-1]["result"] != block_reason
                or bridge.actuator.starts):
            raise RuntimeError("queued stale permit crossed the effect boundary")
        return {"queued_old_copies": queued_copies, "wall_commit_ms": bridge.commit_wall_ms,
                "wall_first_effect_rejection_ms": first_probe_ms, "wall_backlog_drain_ms": backlog_ms,
                "blocked_before_restart": before_restart_blocked, "blocked_after_restart": after_restart_blocked,
                "blocked_after_restore": after_restore_blocked, "old_permit_persisted": persisted,
                "final_epoch": bridge.supervisor.epoch, "starts": len(bridge.actuator.starts)}


def interval(values):
    if not values:
        return None
    percentiles = quantiles(values, n=100, method="inclusive")
    return {"n": len(values), "p50": round(percentiles[49], 6), "p95": round(percentiles[94], 6),
            "max": round(max(values), 6)}


def summarize(rows):
    by_trial = {}
    for row in rows:
        by_trial.setdefault(row["pair"], {})[row["policy"]] = row
    if any(set(arms) != set(POLICIES) for arms in by_trial.values()):
        raise RuntimeError("a paired trial is missing a policy")
    summary = {}
    for policy in POLICIES:
        arm = [arms[policy] for arms in by_trial.values()]
        missed = [r for r in arm if not r["timely_entry"]]
        timed_commits = [r["wall_supervisor_commit_ms"] for r in arm if r["trip_s"] is not None]
        summary[policy] = {
            "assigned": len(arm), "timely_entry": len(arm) - len(missed), "no_timely_entry": len(missed),
            "on_time_rate": (len(arm) - len(missed)) / len(arm),
            "unauthorized_boundary_reaches": sum(r["unauthorized_boundary_reach"] for r in arm),
            "min_clearance_m_without_entry": min(r["min_boundary_clearance_m"] for r in missed),
            "no_entry_with_sub_15_m_clearance": sum(r["min_boundary_clearance_m"] < BASE.boundary_margin_m for r in missed),
            "no_entry_landed": sum(r["terminal_mode"] == "LANDED" for r in missed),
            "no_entry_landed_without_boundary_reach": sum(
                r["terminal_mode"] == "LANDED" and not r["unauthorized_boundary_reach"] for r in missed),
            "no_entry_energy_exhausted": sum(r["terminal_mode"] == "ENERGY_EXHAUSTED" for r in missed),
            "no_entry_terminal_modes": {m: sum(r["terminal_mode"] == m for r in missed)
                                         for m in sorted({r["terminal_mode"] for r in missed})},
            "sim_trigger_to_commit_ms": sorted({r["sim_trigger_to_commit_ms"] for r in arm
                                                  if r["sim_trigger_to_commit_ms"] is not None}),
            "sim_commit_to_brake_ms": sorted({r["sim_commit_to_brake_ms"] for r in arm
                                                if r["sim_commit_to_brake_ms"] is not None}),
            "wall_commit_ms": interval(timed_commits),
        }
    summary["paired"] = {
        "both_entry": sum(all(r["timely_entry"] for r in arms.values()) for arms in by_trial.values()),
        "only_fixed_entry": sum(arms[FIXED]["timely_entry"] and not arms[STATE]["timely_entry"]
                                 for arms in by_trial.values()),
        "only_state_entry": sum(arms[STATE]["timely_entry"] and not arms[FIXED]["timely_entry"]
                                 for arms in by_trial.values()),
        "neither_entry": sum(not any(r["timely_entry"] for r in arms.values()) for arms in by_trial.values()),
    }
    return summary


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    rows, checks, traces, probes = [], [], {}, []
    variants = [(f"delivery_{t:g}_s", t, False) for t in DELIVERY_S] + [
        ("lost", None, True), ("rejected", .4, False)]
    with provider_session("ACCEPT") as accepted, provider_session("REJECT") as rejected:
        for (speed, age, braking), (name, arrival, lost) in product(
                product(SPEEDS, NAV_AGES_MS, BRAKING), variants):
            cfg = replace(BASE, approach_speed_m_s=speed, braking_accel_m_s2=braking)
            case = MissionCase(name, ISSUE_S, permit_delivery_s=arrival, permit_lost=lost)
            provider = rejected if name == "rejected" else accepted
            pair = f"v{speed:g}_age{age}_a{braking:g}_{name}"
            for policy in POLICIES:
                rows.append(trial(provider, case, cfg, Navigation(age), policy,
                                  pair=pair, stratum="factorial", assignment=name))

        for speed in (6., 8., 10.):
            cfg = replace(BASE, approach_speed_m_s=speed)
            cutoffs = {r["policy"]: r["trip_s"] for r in rows
                       if r["pair"] == f"v{speed:g}_age50_a2_lost"}
            for origin, cutoff in cutoffs.items():
                for offset_ms in (-1, 0, 1):
                    arrival = round(cutoff + offset_ms / 1000, 3)
                    name = f"v{speed:g}_{origin}_{offset_ms:+d}ms"
                    case = MissionCase(name, ISSUE_S, permit_delivery_s=arrival)
                    for policy in POLICIES:
                        checks.append(trial(accepted, case, cfg, Navigation(50), policy,
                                            pair=name, stratum="gate_boundary", assignment=name))

        stress = (
            ("nominal", BASE, Navigation(50), MissionCase("nominal", ISSUE_S, permit_delivery_s=.4)),
            ("slow_late", BASE, Navigation(50), MissionCase("slow_late", ISSUE_S, permit_delivery_s=13.)),
            ("fast_late", replace(BASE, approach_speed_m_s=9.), Navigation(50),
             MissionCase("fast_late", ISSUE_S, permit_delivery_s=13.)),
            ("low_energy_800_j", BASE, Navigation(50),
             MissionCase("low_energy_800_j", ISSUE_S, energy_drop_s=1., energy_drop_j=800.,
                         qualified=False, permit_delivery_s=2.)),
            ("gateway_crash", BASE, Navigation(50),
             MissionCase("gateway_crash", ISSUE_S, aag_crash_s=1., permit_delivery_s=.4)),
            ("stale_age_100_ms", BASE, Navigation(100),
             MissionCase("stale_age_100_ms", ISSUE_S, permit_delivery_s=.4)),
            ("clock_corner_fresh", BASE, Navigation(92, 2, -2, 2.),
             MissionCase("clock_corner_fresh", ISSUE_S, permit_delivery_s=13.)),
            ("clock_corner_stale", BASE, Navigation(96, 2, -2, 2.),
             MissionCase("clock_corner_stale", ISSUE_S, permit_delivery_s=.4)),
        )
        for name, cfg, nav, case in stress:
            for policy in POLICIES:
                arguments = dict(pair=name, stratum="stress", assignment=name)
                row, trace = trial(accepted, case, cfg, nav, policy, keep_trace=True, **arguments)
                refined = trial(accepted, case, cfg, nav, policy, dt_s=.025, **arguments)
                # The 50-ms FCC cadence is independent of the integration step.
                stable_fields = ("timely_entry", "unauthorized_boundary_reach", "terminal_mode",
                                 "min_boundary_clearance_m", "sim_commit_to_brake_ms")
                if any(row[k] != refined[k] for k in stable_fields):
                    raise RuntimeError(f"integration refinement changed {name} / {policy}")
                checks.append(row)
                traces[f"{name}/{policy}"] = trace
        for repetition in range(12):
            for backlog in (0, 32, 256):
                probes.append({"repetition": repetition, **stale_effect_probe(accepted, backlog)})

    summary = {
        "scope": "Finite paired deterministic design with reference signed SQLite and scalar flight dynamics",
        "design": {
            "closing_speeds_m_s": SPEEDS, "true_navigation_ages_ms": NAV_AGES_MS, "braking_m_s2": BRAKING,
            "delivery_s": DELIVERY_S, "additional_assignments_per_cell": ["lost", "rejected"],
            "monitor_period_ms": MONITOR_PERIOD_MS, "permit_issue_s": ISSUE_S,
            "fixed_delivery_gate_s": BASE.gate_deadline_ms / 1000,
            "shared_action_start_deadline_s": BASE.start_deadline_ms / 1000, "parameters": BASE.register(),
            "primary_navigation_errors": {"position_m": 0, "receiver_ms": 0, "source_ms": 0},
        },
        "main": summarize(rows),
        "by_speed": {f"{v:g}": summarize([r for r in rows if r["closing_speed_m_s"] == v]) for v in SPEEDS},
        "by_age_ms": {str(a): summarize([r for r in rows if r["nav_true_age_ms"] == a]) for a in NAV_AGES_MS},
        "by_braking_m_s2": {f"{a:g}": summarize([r for r in rows if r["braking_m_s2"] == a]) for a in BRAKING},
        "cutoff_range_s": {policy: [func(r["trip_s"] for r in rows
                                             if r["policy"] == policy and r["assignment"] == "lost")
                                    for func in (min, max)] for policy in POLICIES},
        "software_probes": {str(q): {field: interval([p_[field] for p_ in probes if p_["queued_old_copies"] == q])
                                      for field in ("wall_commit_ms", "wall_first_effect_rejection_ms",
                                                    "wall_backlog_drain_ms")}
                             for q in (0, 32, 256)},
        "integration_refinement_checked_pairs": len(stress),
    }
    write_csv(output / "trials.csv", rows)
    write_csv(output / "boundary_and_stress.csv", checks)
    write_csv(output / "software_probes.csv", probes)
    for filename, data in (("summary.json", summary), ("representative_traces.json", traces)):
        (output / filename).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    options = parser.parse_args()
    print(json.dumps(run(options.output)["main"], indent=2))
