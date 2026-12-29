"""Closed-loop 1-D approach/return and vertical landing, with exact step kinematics."""

from dataclasses import asdict, dataclass, replace
import heapq
import math
import numpy as np

from .config import ResearchConfig
from .quantum import honest_single, literature_bound, Noise


@dataclass(frozen=True)
class MissionCase:
    name: str
    permit_at_s: float | None = .3
    aag_crash_s: float | None = None
    nav_failure_s: float | None = None
    c2_loss_s: float | None = None
    energy_drop_s: float | None = None
    energy_drop_j: float = 3500.0
    qualified: bool = True
    permit_delivery_s: float | None = None
    permit_lost: bool = False


CASES = (
    MissionCase("normal"),
    MissionCase("authorization_outage", None),
    MissionCase("late_permit", 13.0),
    MissionCase("aag_crash_with_queued_permit", .3, aag_crash_s=1.0),
    MissionCase("navigation_loss_and_outage", None, nav_failure_s=1.0),
    MissionCase("low_energy_and_outage", None, energy_drop_s=1.0),
    MissionCase("c2_loss_during_authorization", None, c2_loss_s=2.0),
    MissionCase("infeasible_energy_stress", None, energy_drop_s=1.0, energy_drop_j=800.0, qualified=False),
)


def simulate(case, cfg=ResearchConfig(), *, dt_s=None, trace=True, hooks=None, wait_gate=None):
    """An optional sampled wait gate permits off-envelope research comparisons."""
    if wait_gate is None:
        cfg.validate()
    elif hooks is None or type(wait_gate.period_ms) is not int or wait_gate.period_ms <= 0:
        raise ValueError("sampled wait gate needs signed hooks and a positive integer period")
    if case.permit_lost and (hooks is None or case.permit_at_s is None or case.permit_delivery_s is not None):
        raise ValueError("permit loss needs signed hooks and issue without delivery")
    if case.permit_delivery_s is not None:
        if (hooks is None or case.permit_at_s is None
                or case.permit_delivery_s < case.permit_at_s
                or not math.isfinite(case.permit_delivery_s)):
            raise ValueError("delayed delivery needs signed hooks and a preceding issue event")
    if dt_s is not None and (not math.isfinite(dt_s) or dt_s<=0):
        raise ValueError("invalid simulation step")
    step = cfg.dt_s if dt_s is None else dt_s
    x, v, h, energy = cfg.start_x_m, cfg.approach_speed_m_s, cfg.altitude_m, cfg.energy_j
    mode, nav_valid, permit, inhibited = "APPROACH", True, False, False
    pending_permit, action_starts, unauthorized = False, 0, False
    t, brake_after, hold_until = 0., None, None
    gate_closed, stop_x, min_before_entry = False, None, cfg.entry_x_m - x
    fcc_triggers, events, samples = [], [], []

    def event(kind, **extra):
        events.append({"time_s": round(t, 9), "event": kind, "x_m": x,
                       "mode": mode, "energy_j": energy, **extra})

    agenda = []
    for when, kind in ((case.permit_at_s, "PERMIT"), (case.permit_delivery_s, "PERMIT_DELIVERY"),
                       (case.aag_crash_s, "AAG_CRASH"),
                       (case.nav_failure_s, "NAV_FAILURE"), (case.c2_loss_s, "C2_LOSS"),
                       (case.energy_drop_s, "ENERGY_DROP")):
        if when is not None:
            heapq.heappush(agenda, (when, kind))
    first_gate = (cfg.gate_deadline_ms / 1000, "GATE_DEADLINE") if wait_gate is None else (0., "GATE_CHECK")
    heapq.heappush(agenda, first_gate)

    def return_energy():
        return (abs(x-cfg.home_x_m)/cfg.return_speed_m_s*cfg.return_power_w
                + cfg.return_power_w*cfg.return_speed_m_s/cfg.braking_accel_m_s2
                + cfg.landing_reserve_j + cfg.energy_margin_j)

    def trigger(reason, immediate=False):
        nonlocal inhibited, permit, gate_closed, brake_after, mode
        inhibited, permit, gate_closed = True, False, True
        fcc_triggers.append({"time_s": t, "reason": reason})
        event("FCC_SAFETY_TRIGGER", reason=reason)
        if mode in ("APPROACH", "AUTHORIZED_APPROACH"):
            brake_after = t if immediate else t + cfg.reaction_s
        elif mode == "HOLD":
            mode = "RETURN" if nav_valid and energy >= return_energy() else "LAND"

    def protective_trigger(reason, immediate=False):
        if wait_gate is None:
            trigger(reason, immediate)
        elif not inhibited:
            trigger(reason, immediate)
            hooks.inhibit(reason)
            event("FCC_REVOCATION_COMMITTED", reason=reason)

    def can_use_permit():
        return (not gate_closed and not inhibited and not unauthorized
                and (wait_gate is not None or t < cfg.gate_deadline_ms / 1000))

    while t < cfg.horizon_s and mode not in ("COMPLETE", "LANDED", "ENERGY_EXHAUSTED"):
        while agenda and agenda[0][0] <= t + 1e-9:
            scheduled, kind = heapq.heappop(agenda)
            if kind == "PERMIT":
                if case.permit_delivery_s is not None or case.permit_lost:
                    issued = hooks.prepare_permit(t)
                    event("PERMIT_ISSUED_FOR_DELAYED_DELIVERY", issued=issued)
                    if issued and case.permit_lost:
                        event("PERMIT_DROPPED")
                    continue
                interface_ok = hooks.queue_permit(t) if hooks else True
                if interface_ok and can_use_permit():
                    pending_permit, permit, mode = True, True, "AUTHORIZED_APPROACH"
                    event("PERMIT_QUEUED")
                else:
                    event("LATE_PERMIT_REJECTED")
            elif kind == "PERMIT_DELIVERY":
                interface_ok = hooks.deliver_permit(t)
                event("DELAYED_PERMIT_DELIVERY", accepted=interface_ok)
                if interface_ok and can_use_permit():
                    pending_permit, permit, mode = True, True, "AUTHORIZED_APPROACH"
                    if wait_gate is not None:
                        event("PERMIT_QUEUED")
            elif kind == "AAG_CRASH":
                event("AAG_CRASH")
                heapq.heappush(agenda, (t + cfg.detect_bound_ms/1000, "FAULT_DETECTED"))
            elif kind == "FAULT_DETECTED":
                event("FAULT_DETECTED")
                heapq.heappush(agenda, (t + cfg.contain_bound_ms/1000, "INHIBIT"))
            elif kind == "INHIBIT":
                if wait_gate is None and hooks:
                    hooks.inhibit("AAG_HEALTH_FAILURE")
                protective_trigger("AAG_HEALTH_FAILURE", immediate=True)
                event("UNUSED_PERMIT_INVALIDATED", queued=pending_permit)
            elif kind == "NAV_FAILURE":
                nav_valid = False
                protective_trigger("NAV_INTEGRITY_LOSS", immediate=True)
            elif kind == "C2_LOSS":
                protective_trigger("C2_LOSS", immediate=True)
            elif kind == "ENERGY_DROP":
                energy = case.energy_drop_j
                protective_trigger("ENERGY_RESERVE", immediate=True)
            elif kind == "GATE_CHECK" and not (permit or inhibited):
                # Gate events are processed before tied permit deliveries.
                reason = wait_gate(t, x, v)
                if reason is None:
                    next_ms = round(scheduled * 1000) + wait_gate.period_ms
                    heapq.heappush(agenda, (next_ms / 1000, "GATE_CHECK"))
                else:
                    protective_trigger(reason)
            elif kind == "GATE_DEADLINE" and not permit:
                if hooks:
                    hooks.inhibit("AUTHORIZATION_DEADLINE")
                trigger("AUTHORIZATION_DEADLINE")
        if brake_after is not None and t >= brake_after-1e-9 and mode in ("APPROACH", "AUTHORIZED_APPROACH"):
            mode = "BRAKE"
            event("BRAKE_START")
        if mode == "HOLD" and t >= hold_until-1e-9:
            mode = "RETURN" if nav_valid and energy >= return_energy() else "LAND"
            event("DEGRADED_MODE_SELECTED")

        dt = min(step, cfg.horizon_s-t)
        if agenda and agenda[0][0] > t+1e-9:
            dt = min(dt, agenda[0][0]-t)
        if brake_after is not None and mode in ("APPROACH", "AUTHORIZED_APPROACH") and brake_after > t+1e-9:
            dt = min(dt, brake_after-t)
        if mode == "HOLD" and hold_until > t+1e-9:
            dt = min(dt, hold_until-t)

        power=(cfg.return_power_w if mode=="RETURN" else cfg.landing_power_w if mode=="LAND"
               else cfg.hover_power_w if mode=="HOLD" else cfg.cruise_power_w)
        dt=min(dt,energy/power)
        if mode == "BRAKE":
            dt = min(dt, v/cfg.braking_accel_m_s2)
            x += v*dt - .5*cfg.braking_accel_m_s2*dt*dt
            v = max(0., v-cfg.braking_accel_m_s2*dt)
            if v < 1e-9:
                v, mode, stop_x = 0., "HOLD", x
                hold_until = t+dt+(cfg.hold_limit_s if nav_valid and energy >= return_energy() else 0.)
        elif mode in ("APPROACH", "AUTHORIZED_APPROACH"):
            if x < cfg.entry_x_m:
                entry_step = (cfg.entry_x_m - x) / v
                if entry_step == 0:
                    # A subnormal residual must not create a second zero-time entry event.
                    x = cfg.entry_x_m
                else:
                    dt = min(dt, entry_step)
            if x >= cfg.entry_x_m and action_starts:
                dt = min(dt, (cfg.finish_x_m-x)/v)
            x += v*dt
            if x >= cfg.entry_x_m-1e-8 and action_starts == 0:
                min_before_entry=min(min_before_entry,cfg.entry_x_m-x)
                valid = (permit and not inhibited and not unauthorized and nav_valid
                         and t+dt < cfg.start_deadline_ms/1000)
                if valid and hooks:
                    valid = hooks.start_action(t+dt, nav_valid, x)
                if valid:
                    action_starts = 1
                    events.append({"time_s": t+dt, "event": "ACTUAL_CORRIDOR_ENTRY",
                                   "x_m": x, "mode": mode, "energy_j": energy})
            if x >= cfg.finish_x_m-1e-8:
                mode = "COMPLETE"
        elif mode == "RETURN":
            power = cfg.return_power_w
            distance = x-cfg.home_x_m
            speed, a = -v, cfg.braking_accel_m_s2
            stop_distance=speed*speed/(2*a)
            if distance <= stop_distance+1e-8:
                acceleration=a
                dt=min(dt,speed/a)
            elif speed < cfg.return_speed_m_s-1e-9:
                acceleration=-a
                switch=(-speed+math.sqrt(speed*speed/2+a*distance))/a
                dt=min(dt,(cfg.return_speed_m_s-speed)/a,switch)
            else:
                acceleration=0.
                dt=min(dt,(distance-stop_distance)/speed)
            x += v*dt+.5*acceleration*dt*dt
            v=min(0.,max(-cfg.return_speed_m_s,v+acceleration*dt))
            if x <= cfg.home_x_m+1e-7 and abs(v)<1e-6:
                x=cfg.home_x_m
                mode, v = "LAND", 0.
        elif mode == "LAND":
            power = cfg.landing_power_w
            dt = min(dt, h/cfg.descent_speed_m_s)
            h = max(0., h-cfg.descent_speed_m_s*dt)
            if h < 1e-9:
                mode = "LANDED"
        elif mode == "HOLD":
            power = cfg.hover_power_w
        if dt <= 0:
            raise RuntimeError("non-progressing mission event")
        energy -= power*dt
        t += dt
        if action_starts == 0:
            min_before_entry = min(min_before_entry, cfg.entry_x_m-x)
            unauthorized = unauthorized or x >= cfg.entry_x_m - 1e-8
        if energy < 1e-8 and mode not in ("COMPLETE","LANDED"):
            energy=max(0.,energy)
            mode = "ENERGY_EXHAUSTED"
        if trace:
            samples.append({"time_s": t, "x_m": x, "altitude_m": h, "velocity_m_s": v,
                            "energy_j": energy, "mode": mode, "permit": permit, "inhibited": inhibited})
    valid_terminal = mode in ("COMPLETE", "LANDED")
    return {"scenario": case.name, "qualified_configuration": case.qualified, "final_mode": mode,
            "time_s": t, "remaining_energy_j": energy, "stop_x_m": stop_x,
            "minimum_boundary_margin_without_entry_m": min_before_entry,
            "actual_action_starts": action_starts, "unauthorized_entry": unauthorized,
            "model_safety_criteria_met": valid_terminal and energy>=0 and not unauthorized,
            "signed_protocol_integrated": hooks is not None,
            "endpoint_effect_count": hooks.actuator.starts.__len__() if hooks else None,
            "fcc_triggers": fcc_triggers, "events": events, "samples": samples}


def scheduling_case(name, flood=False, blocking=False):
    """Preemptive fixed-priority CPU; one tick is 0.5 ms, no switch cost."""
    jobs, response, misses, dropped = [], [], 0, 0
    duration, tick_ms, background_limit = 4000, .5, 64
    for tick in range(duration):
        if tick % 20 == 0:
            jobs.append([0, tick, tick+20, 3, "FCC"])
        if tick % 40 == 0:
            jobs.append([1, tick, tick+40, 1, "SUPERVISOR"])
        if tick % (1 if flood else 40) == 0:
            if sum(j[4]=="AAG" for j in jobs) < background_limit:
                jobs.append([2, tick, duration+100, 4, "AAG"])
            else:
                dropped += 1
        for j in list(jobs):
            if j[4]=="FCC" and tick >= j[2]:
                misses += 1
                jobs.remove(j)
        if blocking and 400 <= tick < 480:
            continue  # Explicit 40-ms shared, non-preemptible resource violation.
        if jobs:
            j = min(jobs, key=lambda q:(q[0],q[1]))
            j[3] -= 1
            if j[3] == 0:
                if j[4]=="FCC":
                    response.append((tick+1-j[1])*tick_ms)
                jobs.remove(j)
    return {"scenario": name, "model": "PREEMPTIVE_FIXED_PRIORITY_SYNTHETIC",
            "fcc_completed": len(response), "fcc_deadline_misses": misses,
            "max_fcc_response_ms": max(response), "aag_dropped_jobs": dropped,
            "assumption_violation_injected": blocking}


def navigation_sweep(cfg=ResearchConfig()):
    """Independent source/receiver clocks and bounded position-error corners."""
    rows=[]
    for age in (0,50,96,100,104,150):
        for receiver_error in (-cfg.clock_error_ms,cfg.clock_error_ms):
            for source_error in (-cfg.clock_error_ms,cfg.clock_error_ms):
                for error in (-cfg.position_error_m,cfg.position_error_m):
                    upper=age+receiver_error-source_error+2*cfg.clock_error_ms
                    measured=-cfg.approach_speed_m_s*age/1000+error
                    radius=cfg.position_error_m+cfg.approach_speed_m_s*upper/1000
                    lo,hi=measured-radius,measured+radius
                    rows.append({"true_age_ms":age,"receiver_error_ms":receiver_error,
                                 "source_error_ms":source_error,"position_error_m":error,
                                 "age_upper_ms":upper,"age_bound_valid":upper>=age,
                                 "position_interval_m":[lo,hi],"truth_contained":lo<=1e-12 and hi>=-1e-12,
                                 "fresh":upper<=cfg.nav_max_age_ms,"entry_region_valid":lo>=-5 and hi<=5})
    return {"clock_model":"each clock absolute error <= delta; relative error <= 2delta",
            "entry_transition_region_m":[-5,5],"rows":rows}


def comparison(cfg, seed=1729, trials=10000):
    """Paired exogenous link traces; each latency includes its own route."""
    rng = np.random.default_rng(seed)
    uplink, downlink = rng.uniform(10,60,(2,trials))
    center = rng.uniform(30,180,trials)
    edge_up = rng.random(trials) >= .05
    center_up = rng.random(trials) >= .20
    packet_ok = (rng.random((4,trials)) >= .02).all(axis=0)
    central_packet_ok = (rng.random((2,trials)) >= .02).all(axis=0)
    owner_available = rng.random(trials)>=.15
    request_at = rng.uniform(11000,12000,trials)  # Late-request stress distribution.
    rows = []
    honest_draw = rng.random(trials)
    window_ms = cfg.round_close_ms
    wait_start = np.ceil(request_at/window_ms)*window_ms
    for n in (32,64,128):
        for ell in (0., .001, .01):
            ph = honest_single(Noise(erasure=ell))**n
            latency = wait_start-request_at + window_ms + 2*cfg.clock_error_ms + cfg.verifier_service_ms + downlink + n*cfg.quantum_measure_ms_per_qubit
            arrived_before_close = 2*uplink+downlink+2*cfg.verifier_service_ms+n*cfg.quantum_measure_ms_per_qubit < window_ms
            success = edge_up & packet_ok & arrived_before_close & (honest_draw<ph)
            on_time = success & (request_at+latency+cfg.clock_error_ms<cfg.gate_deadline_ms)
            rows.append({"scheme":"QMT_TIMED", "n":n,"erasure":ell,
                         "honest_accept_exact":ph,"joint_game_upper":literature_bound(n),
                         "quantum_bound_scope":"TIMED_NO_FEEDBACK_MODEL_ONLY",
                         "on_time":int(on_time.sum()),"trials":trials,
                         "on_time_rate":float(on_time.mean()),
                         "median_attempt_latency_ms":float(np.median(latency)),
                         "qubits_loaded":n,"verifier_private_bits_total":4*n})
    for name, latency, available, claim in (
        ("PKI_POP_LOCAL",2*(uplink+downlink)+8,edge_up&packet_ok,"MALICIOUS_OWNER_CONCURRENT_USE_REQUIRES_SHARED_STATE"),
        ("CENTRAL_ATOMIC",2*(uplink+downlink)+2*center+8,edge_up&center_up&packet_ok&central_packet_ok,"ATOMIC_SERIALIZATION_MODEL"),
        ("TRUSTED_ONE_TIME",2*(uplink+downlink)+10,edge_up&packet_ok,"TRUSTED_ANTI_ROLLBACK_MODULE_MODEL"),
        ("SINGLE_OWNER",2*(uplink+downlink)+8,edge_up&packet_ok&owner_available,"FIXED_OWNER_MODEL")):
        on_time = available & (request_at+latency+cfg.clock_error_ms<cfg.gate_deadline_ms)
        rows.append({"scheme":name,"n":None,"erasure":None,"honest_accept_exact":1.,
                     "joint_game_upper":None,"quantum_bound_scope":claim,
                     "on_time":int(on_time.sum()),"trials":trials,"on_time_rate":float(on_time.mean()),
                     "median_attempt_latency_ms":float(np.median(latency))})
    return {"seed":seed,"trials_per_configuration":trials,"parameters_status":"ASSUMED_NETWORK_AND_PROCESSING",
            "request_distribution_ms":[11000,12000],"rows":rows,
            "limitation":"On-time permit model, not a measurement or full fleet mission benchmark."}
