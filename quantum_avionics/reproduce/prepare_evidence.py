"""Build paper inputs from archived inputs and a matched-wrapper reanalysis."""

import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "rerun"
SOURCE = ROOT / "supplementary/data"


def read(name):
    return json.loads((SOURCE / (name + ".json")).read_text())


def wilson(k, n):
    z = NormalDist().inv_cdf(0.975)
    p, d = k / n, 1 + z * z / n
    center = (p + z * z / (2 * n)) / d
    radius = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, center - radius), min(1.0, center + radius)]


def save_csv(name, header, rows):
    with (PAPER / "data" / name).open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    (PAPER / "data").mkdir(exist_ok=True, parents=True)
    concurrency, quantum = read("concurrency_results"), read("quantum_results")
    qrow = next(row for row in quantum["rows"] if row["noise_case"] == "ideal"
                and row["n"] == 64 and row["attack_strategy"] == "JOINT_INPUT_REFERENCE")
    q = np.asarray(qrow["physical_exact_q"])
    assert np.all(q >= 0) and abs(q.sum() - 1) < 1e-12
    all_rows, replications = [], []
    trials = concurrency["trials_per_replication"]
    total = trials * concurrency["replications"]
    for sync_ms in (0, 100, 500, 1000, 3000, 10000):
        counts = []
        for r in range(concurrency["replications"]):
            rng = np.random.default_rng(np.random.SeedSequence([concurrency["seed"], r, 54]))
            uplinks = rng.uniform(10, 60, (2, trials))
            downlinks = rng.uniform(10, 60, (2, trials))
            starts = np.vstack((np.zeros(trials), rng.uniform(0, 300, trials)))
            decisions = starts + 2 * (uplinks + downlinks) + 8
            arrived = ((rng.random((2, trials)) >= .05)
                       & (rng.random((4, 2, trials)) >= .02).all(axis=0))
            untimed = arrived.all(axis=0) & (abs(decisions[0] - decisions[1]) < sync_ms)
            outcomes = rng.choice(4, size=trials, p=q.ravel())
            evidence_arrival = starts + 2 * uplinks + downlinks + 8 + 64 * .02
            clock_errors = rng.uniform(-2, 2, (2, trials))
            submitted = arrived & (evidence_arrival + clock_errors < 250)
            release_times = 258 - clock_errors + rng.uniform(0, 10, (2, trials))
            unsynchronized = abs(release_times[0] - release_times[1]) < sync_ms
            # Change profile validity, retaining every network, timing and cost draw.
            timed_copyable = submitted.all(axis=0) & unsynchronized
            quantum_both = timed_copyable & (outcomes == 3)
            assert np.all(~quantum_both | timed_copyable)
            record = {"replication": r, "untimed_copyable": int(untimed.sum()),
                      "timed_copyable": int(timed_copyable.sum()),
                      "timed_quantum_reference": int(quantum_both.sum())}
            if sync_ms == 10000:
                frozen = concurrency["last_sync_replication_counts"][r]
                assert record["untimed_copyable"] == frozen["PKI_POP_LOCAL"]
                assert record["timed_quantum_reference"] == frozen["QMT_TIMED_REFERENCE"]
            counts.append(record)
        totals = {key: sum(row[key] for row in counts) for key in counts[0] if key != "replication"}
        for scheme, key in (("PKI_POP_LOCAL", "untimed_copyable"),
                            ("QMT_TIMED_REFERENCE", "timed_quantum_reference")):
            frozen = next(row for row in concurrency["rows"]
                          if row["scheme"] == scheme and row["sync_delay_ms"] == sync_ms)
            assert frozen["dual_count"] == totals[key]
        for key, k in totals.items():
            all_rows.append({"scheme": key, "sync_delay_ms": sync_ms, "dual_count": k,
                             "trials": total, "rate": k / total, "wilson_95": wilson(k, total)})
        if sync_ms == 1000:
            replications = counts
    matched = next(row for row in all_rows if row["scheme"] == "timed_copyable"
                   and row["sync_delay_ms"] == 1000)
    proposed = next(row for row in all_rows if row["scheme"] == "timed_quantum_reference"
                    and row["sync_delay_ms"] == 1000)
    untimed = next(row for row in all_rows if row["scheme"] == "untimed_copyable"
                  and row["sync_delay_ms"] == 1000)
    matrix = np.array([[r["timed_copyable"], r["timed_quantum_reference"]] for r in replications])
    bootstrap = np.random.default_rng(20261028)
    resampled = matrix[bootstrap.integers(0, len(matrix), (10000, len(matrix)))].sum(axis=1)
    ratios = resampled[:, 0] / resampled[:, 1]
    ratio = matched["dual_count"] / proposed["dual_count"]
    result = {
        "status": "DETERMINISTIC_MATCHED_WRAPPER_REANALYSIS",
        "source_run": "run_003", "original_counts_reproduced": True,
        "trials_per_configuration": total, "replications": replications,
        "rows": all_rows,
        "at_sync_1000_ms": {"matched_copyable": matched, "quantum_reference": proposed,
                            "untimed_copyable": untimed, "matched_ratio": ratio,
                            "paired_replication_bootstrap_ratio_95": np.quantile(ratios, [.025, .975]).tolist(),
                            "matched_relative_reduction": 1 - 1 / ratio,
                            "architecture_ratio": untimed["dual_count"] / proposed["dual_count"]},
        "interpretation": "Controlled profile substitution at equal timing and processing cost; not a comparison to every classical architecture. Quantum data are an explicit joint-input reference strategy, not an empirical optimum certificate.",
        "runtime": {"numpy": np.__version__, "bootstrap_seed": 20261028},
    }
    (PAPER / "data/matched_wrapper_ablation.json").write_text(json.dumps(result, indent=2) + "\n")
    save_csv("dual_authorization.csv", ["sync_s", "untimed_pct", "timed_pct", "quantum_pct"],
             [[sync / 1000] + [100 * next(row["rate"] for row in all_rows
                  if row["sync_delay_ms"] == sync and row["scheme"] == key)
                  for key in ("untimed_copyable", "timed_copyable", "timed_quantum_reference")]
              for sync in (0, 100, 500, 1000, 3000, 10000)])
    save_csv("dual_authorization_nonzero.csv", ["sync_s", "untimed_pct", "timed_pct", "quantum_pct"],
             [[sync / 1000] + [100 * next(row["rate"] for row in all_rows
                  if row["sync_delay_ms"] == sync and row["scheme"] == key)
                  for key in ("untimed_copyable", "timed_copyable", "timed_quantum_reference")]
              for sync in (100, 500, 1000, 3000, 10000)])
    ideal = [row for row in quantum["rows"] if row["noise_case"] == "ideal"
             and row["attack_strategy"] == "JOINT_INPUT_REFERENCE"]
    save_csv("quantum_scaling.csv", ["n", "bound", "empirical", "honest_erasure_001"],
             [[row["n"], row["epsilon_joint_upper_bound"], row["q11_empirical"],
               (1 - .001) ** row["n"]] for row in ideal])
    save_csv("quantum_all_configurations.csv",
             ["noise_case", "n", "attack_strategy", "q00", "q01", "q10", "q11",
              "count00", "count01", "count10", "count11", "trials", "honest_exact",
              "honest_observed", "literature_ideal_envelope"],
             [[r["noise_case"], r["n"], r["attack_strategy"]]
              + np.asarray(r["physical_exact_q"]).ravel().tolist()
              + r["counts_q00_q01_q10_q11"] + [r["trials"], r["honest_exact"],
                 r["honest_observed"], r["epsilon_joint_upper_bound"]] for r in quantum["rows"]])
    summary_names = ("concurrency_results", "comparison_results", "scheduling_results",
                     "test_results", "step_refinement")
    for name in summary_names:
        (PAPER / "data" / (name + ".json")).write_bytes((SOURCE / (name + ".json")).read_bytes())
    compact = {"model": {k: v for k, v in read("model_results").items() if k != "coverage"},
               "mutations": {k: {"status": v["status"], "violation": v["violation"],
                                  "trace_length": len(v["trace"])}
                             for k, v in read("mutation_results").items()},
               "missions": [{k: v for k, v in row.items() if k != "samples"}
                            for row in read("mission_results")]}
    (PAPER / "data/evidence_summary.json").write_text(json.dumps(compact, indent=2) + "\n")
    for mission in read("mission_results"):
        save_csv("mission_" + mission["scenario"] + ".csv", ["time", "position", "energy"],
                 [[sample["time_s"], sample["x_m"], sample["energy_j"]] for sample in mission["samples"]])
    macros = {
        "MatchedCopyPercent": f"{100 * matched['rate']:.3f}",
        "QuantumDualPercent": f"{100 * proposed['rate']:.4f}",
        "MatchedFactor": f"{ratio:.1f}",
        "ArchitectureFactor": f"{untimed['dual_count'] / proposed['dual_count']:.1f}",
        "UntimedPercent": f"{100 * untimed['rate']:.3f}",
        "MatchedCount": str(matched["dual_count"]),
        "QuantumCount": str(proposed["dual_count"]),
        "MatchedReductionPercent": f"{100 * (1 - 1 / ratio):.2f}",
    }
    (PAPER / "data/results_macros.tex").write_text("".join(
        "\\newcommand{\\" + key + "}{" + value + "}\n" for key, value in macros.items()))
    manifest = [{"path": str(path.relative_to(SOURCE.parent.parent)),
                 "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                for path in sorted(SOURCE.iterdir()) if path.is_file()]
    (PAPER / "data/source_provenance.json").write_text(json.dumps({
        "source_directory": "supplementary/data",
        "artifacts": manifest, "analysis_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_artifacts_modified": False}, indent=2) + "\n")
    print(json.dumps(result["at_sync_1000_ms"], indent=2))


if __name__ == "__main__":
    main()
