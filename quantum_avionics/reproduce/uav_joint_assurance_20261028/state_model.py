"""Independent bounded transaction model, with shortest counterexample traces."""

from collections import deque
from dataclasses import asdict, dataclass, replace


@dataclass(frozen=True)
class State:
    time: int = 0
    accept: int = 0
    dispatched: int = 0
    permit_copies: int = 0
    retransmitted: bool = False
    endpoint: str = "READY"
    effects: int = 0
    cancelled: bool = False
    cancel_sent: bool = False
    cancel_pending: bool = False
    gateway_alive: bool = True
    gateway_crashed: bool = False
    endpoint_alive: bool = True
    endpoint_crashed: bool = False
    gate_epoch: int = 0
    inhibited: bool = False
    trip_used: bool = False
    restored: bool = False
    context_valid: bool = True


def successors(s, mutation=None):
    """Every counter/budget is part of the state, including the physical witness."""
    def out(event, **changes):
        return event, replace(s, **changes)
    if s.time < 4:
        yield out("TIME", time=s.time+1)
    if s.accept == 0:
        yield out("MATCHING_ACCEPT", accept=1)
        yield out("INVALID_VERDICT", accept=2)
    permitted = (s.accept == 1 or mutation == "M1_NO_ACCEPT_GUARD")
    if (s.gateway_alive and not s.cancel_sent and s.dispatched == 0 and permitted
            and s.time < 3 and s.context_valid and not s.inhibited and s.gate_epoch == 0):
        yield out("DISPATCH", dispatched=1, permit_copies=2)
    if s.dispatched and s.gateway_alive and not s.retransmitted and not s.cancel_sent:
        yield out("RETRANSMIT", permit_copies=s.permit_copies+1, retransmitted=True)
    if s.permit_copies:
        yield out("DROP_PERMIT", permit_copies=s.permit_copies-1)
        if s.endpoint_alive:
            if (s.endpoint == "READY" and s.time < 4 and s.context_valid
                    and not s.inhibited and s.gate_epoch == 0):
                yield out("RECEIVE", permit_copies=s.permit_copies-1, endpoint="RECEIVED")
            else:
                yield out("DUPLICATE_OR_REJECTED_RECEIVE", permit_copies=s.permit_copies-1)
    if s.gateway_alive and not s.cancel_sent:
        yield out("SEND_CANCEL", cancel_sent=True, cancel_pending=True)
    if s.cancel_pending and s.endpoint_alive:
        if s.endpoint in ("READY", "RECEIVED"):
            yield out("CANCEL_COMMIT", cancel_pending=False, endpoint="CANCELLED", cancelled=True)
        else:
            yield out("CANCEL_TOO_LATE_OR_UNKNOWN", cancel_pending=False)
    guard = s.time < 4 and s.context_valid and not s.inhibited and s.gate_epoch == 0
    if s.endpoint_alive and s.endpoint == "RECEIVED" and guard:
        yield out("PREPARE", endpoint="STARTING")
    effect_guard = ((s.time < 4 or mutation == "M3_NO_EXPIRY_GUARD") and s.context_valid
                    and ((not s.inhibited and s.gate_epoch == 0) or mutation == "M4_NO_INHIBIT_GUARD"))
    if s.endpoint_alive and s.endpoint == "STARTING" and effect_guard:
        yield out("PHYSICAL_EFFECT", endpoint="EFFECT_DONE", effects=s.effects+1)
    if s.endpoint_alive and s.endpoint == "EFFECT_DONE":
        yield out("CONFIRM_START", endpoint="STARTED")
    if s.endpoint_alive and not s.endpoint_crashed:
        yield out("ENDPOINT_CRASH", endpoint_alive=False, endpoint_crashed=True)
    if not s.endpoint_alive:
        status = "EXECUTION_UNKNOWN" if s.endpoint in ("STARTING", "EFFECT_DONE") else s.endpoint
        if mutation == "M2_FORGET_EXECUTION" and s.endpoint in ("STARTING", "EFFECT_DONE", "STARTED"):
            status = "READY"
        yield out("ENDPOINT_RECOVER", endpoint_alive=True, endpoint=status)
    if s.gateway_alive and not s.gateway_crashed:
        yield out("GATEWAY_CRASH", gateway_alive=False, gateway_crashed=True)
    if not s.gateway_alive:
        yield out("GATEWAY_RECOVER", gateway_alive=True)
    if not s.trip_used:
        yield out("SUPERVISOR_INHIBIT", inhibited=True, gate_epoch=1, trip_used=True)
    if s.inhibited and not s.restored:
        yield out("SUPERVISOR_RESTORE", inhibited=False, gate_epoch=2, restored=True)
    if s.context_valid:
        yield out("CONTEXT_INVALIDATED", context_valid=False)


def violation(before, event, after):
    if after.effects > 1:
        return "TX03_DUPLICATE_PHYSICAL_EFFECT"
    if event == "DISPATCH" and before.accept != 1:
        return "TX01_NO_MATCHING_ACCEPT"
    if event == "PHYSICAL_EFFECT":
        if before.time >= 4:
            return "TX02_EFFECT_AFTER_EXPIRY"
        if before.inhibited or before.gate_epoch != 0 or not before.context_valid:
            return "TX04_INHIBIT_OR_CONTEXT_BYPASS"
        if before.endpoint == "EXECUTION_UNKNOWN" or before.cancelled:
            return "TX05_UNKNOWN_OR_CANCELLED_RESTART"
    if before.dispatched and after.dispatched != before.dispatched:
        return "TX06_NEW_PERMISSION_ON_RETRY"
    return None


def reconstruct(state, parents):
    records = []
    while parents[state] is not None:
        previous, event = parents[state]
        records.append({"event":event,"before":asdict(previous),"after":asdict(state)})
        state = previous
    return list(reversed(records))


def explore(mutation=None, max_states=500000):
    initial = State()
    parents, queue, transitions, coverage = {initial:None}, deque([initial]), 0, {}
    while queue:
        before = queue.popleft()
        for event, after in successors(before, mutation):
            transitions += 1
            problem = violation(before,event,after)
            if problem:
                trace = reconstruct(before,parents)+[{"event":event,"before":asdict(before),"after":asdict(after)}]
                return {"status":"COUNTEREXAMPLE","mutation":mutation,"violation":problem,
                        "states":len(parents),"transitions":transitions,"trace":trace}
            if after not in parents:
                if len(parents) >= max_states:
                    return {"status":"INCOMPLETE","states":len(parents),"frontier_remaining":len(queue)+1}
                parents[after] = (before,event)
                queue.append(after)
                if after.endpoint in ("STARTED","CANCELLED","EXECUTION_UNKNOWN") and after.endpoint not in coverage:
                    coverage[after.endpoint] = reconstruct(after,parents)
    return {"status":"COMPLETE","states":len(parents),"transitions":transitions,
            "frontier_remaining":0,"violations":[],"coverage":coverage,
            "scope":{"actions":1,"endpoints":1,"time_ticks":[0,1,2,3,4],
                     "gate_deadline_tick":3,"start_deadline_tick":4,
                     "crashes_per_role":1,"initial_permit_copies":2,"additional_retransmissions":1,
                     "supervisor_trips":1,"supervisor_restores":1,
                     "authentication":"ideal symbolic predicate; real signatures tested separately",
                     "quantum":"both verifiers may ACCEPT; no quantum probability assumed"}}
