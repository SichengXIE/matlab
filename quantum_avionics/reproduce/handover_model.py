"""Compositional two-domain state exploration; not a product of local checkers."""

from collections import deque
from dataclasses import dataclass, replace
import json
from pathlib import Path


@dataclass(frozen=True)
class State:
    decided: tuple = (False, False)
    accept: tuple = (False, False)
    phase: tuple = ("IDLE", "IDLE")
    source: tuple = (-1, -1)
    effects: tuple = (0, 0)
    inhibited: tuple = (False, False)


def changed(values, i, value):
    return tuple(value if j == i else old for j, old in enumerate(values))


def successors(s, at_most_one_accept=False, mutation="NONE"):
    for i in range(2):
        if not s.decided[i]:
            for accepted in (False, True):
                if accepted and at_most_one_accept and any(s.accept):
                    continue
                yield f"V{i}:{'ACCEPT' if accepted else 'REJECT'}", replace(
                    s, decided=changed(s.decided, i, True), accept=changed(s.accept, i, accepted))
        if not s.inhibited[i]:
            yield f"S{i}:TRIP", replace(s, inhibited=changed(s.inhibited, i, True))
        if s.phase[i] == "IDLE" and not s.inhibited[i]:
            for j in range(2):
                if not s.decided[j]:
                    continue
                # Domain routing and own-verifier authentication are distinct
                # redundant checks. A single deleted routing check stays safe.
                domain_ok = i == j or mutation in ("NO_DOMAIN_CHECK", "FOREIGN_PROVENANCE")
                source_ok = i == j or mutation == "FOREIGN_PROVENANCE"
                accepted = s.accept[j] or mutation == "NO_ACCEPT_GUARD"
                if domain_ok and source_ok and accepted:
                    yield f"E{i}:RECEIVE_FROM_V{j}", replace(
                        s, phase=changed(s.phase, i, "RECEIVED"), source=changed(s.source, i, j))
        if s.phase[i] == "RECEIVED" and not s.inhibited[i]:
            yield f"E{i}:COMMIT_INTENT", replace(s, phase=changed(s.phase, i, "INTENT"))
        if s.phase[i] == "INTENT":
            yield f"E{i}:RECOVER_UNKNOWN", replace(s, phase=changed(s.phase, i, "UNKNOWN"))
            if not s.inhibited[i]:
                yield f"E{i}:START", replace(s, phase=changed(s.phase, i, "STARTED"),
                                             effects=changed(s.effects, i, s.effects[i] + 1))


def explore(*, at_most_one_accept=False, mutation="NONE"):
    initial = State()
    paths = {initial: []}
    queue = deque([initial])
    transitions = 0
    violation, dual_trace = None, None
    while queue:
        state = queue.popleft()
        if all(state.effects) and dual_trace is None:
            dual_trace = paths[state]
        bad = any(state.effects[i] and (not state.accept[i] or state.source[i] != i)
                  for i in range(2)) or any(n > 1 for n in state.effects)
        if bad and violation is None:
            violation = paths[state]
        for event, new in successors(state, at_most_one_accept, mutation):
            transitions += 1
            if new not in paths:
                paths[new] = paths[state] + [event]
                queue.append(new)
    return {"states": len(paths), "transitions": transitions, "mutation": mutation,
            "at_most_one_accept": at_most_one_accept,
            "provenance_violation": violation, "dual_start_trace": dual_trace,
            "max_local_starts": max(max(s.effects) for s in paths)}


def run():
    return {"scope": "Two domain abstractions; the detailed local crash/epoch proof is reused compositionally.",
            "soundness_obligation": "Every concrete start projects to INTENT->START with its own authenticated ACCEPT; recovery never projects to a new start.",
            "normal": explore(), "one_accept": explore(at_most_one_accept=True),
            "mutations": [explore(at_most_one_accept=True, mutation=m) for m in
                          ("NO_DOMAIN_CHECK", "FOREIGN_PROVENANCE", "NO_ACCEPT_GUARD")]}


if __name__ == "__main__":
    result = run()
    path = Path(__file__).resolve().parents[1] / "rerun/data/handover_model.json"
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
