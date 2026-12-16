"""Check the reported counts against the archived and staged evidence."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "reproduce" / "frozen"


def read_json(path):
    return json.loads(path.read_text())


def read_rows(name):
    with (FROZEN / name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    raw = read_rows("gate_trials.csv")
    assert len(raw) == 2304
    pairs = {}
    for r in raw:
        pairs.setdefault(r["pair"], {})[r["policy"]] = r["timely_entry"] == "True"
    paired = Counter((p["fixed_12_s"], p["state_based"]) for p in pairs.values())
    assert paired == {(True, True): 354, (True, False): 138, (False, True): 63, (False, False): 597}
    events = read_rows("fixed_12s_boundary_events.csv")
    assert Counter(e["phase"] for e in events) == {"at_or_before_fixed_trip": 228, "after_fixed_trip": 135}
    replay = read_rows("signed_replay.csv")
    assert Counter(r["stratum"] for r in replay) == {"fixed_threshold": 5376, "speed_zoom": 1536}
    assert all(r["actual_entry"] == r["predicted_entry"] and
               r["actual_boundary_reach"] == r["predicted_boundary_reach"] for r in replay)
    assert len(read_rows("software_probes.csv")) == 36
    assert sum(int(p["starts"]) for p in read_rows("software_probes.csv")) == 0
    staged = read_json(ROOT / "data" / "new_results.json")
    assert staged["primary_input_sha256"] == sha256((FROZEN / "gate_trials.csv").read_bytes()).hexdigest()
    rows = staged["handoff"]["rows"]
    assert all(r["assigned"] == 200000 and r["safe_entries"] <= r["delivered"] <= r["session_starts"] for r in rows)
    assert [r["safe_entries"] for r in rows] == [72748, 34409, 66466, 68243, 32249, 62308]
    assert [r["unauthorized_reaches"] for r in rows] == [69239, 0, 0, 71664, 0, 0]
    assert [r["dual_starts"] for r in rows] == [66446] * 3 + [498] * 3
    full_bias = next(r for r in staged["kinematic_stress"]
                     if r["profile"] == "bounded_combined_full_bias" and r["policy"] == "state")
    assert full_bias["unauthorized_reaches"] == full_bias["effect_veto_reaches"] == 7
    assert staged["signed_effect_veto"]["unauthorized_boundary_reach"]
    assert not staged["signed_effect_veto"]["timely_entry"]
    print("Checked signed grid, matched replays, shared epoch probes, staged counts, and veto evidence.")


if __name__ == "__main__":
    main()
