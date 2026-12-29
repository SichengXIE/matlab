"""Unit and consistency tests for the noise-tolerant threshold bound and extended stress suite."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import unittest

REPRO_DIR = Path(__file__).resolve().parent
ROOT_DIR = REPRO_DIR.parent
if str(REPRO_DIR) not in sys.path:
    sys.path.insert(0, str(REPRO_DIR))

from uav_joint_assurance_20261028.quantum import (
    accepts_threshold,
    literature_bound,
    threshold_coherent_bound,
)


class ExtendedEvaluationTests(unittest.TestCase):
    def test_zero_error_reduces_to_mvw_bound(self):
        for n in (1, 32, 64, 128, 256):
            self.assertAlmostEqual(threshold_coherent_bound(n, 0), literature_bound(n), places=14)

    def test_threshold_bound_monotone_in_k_and_trivial_past_cutoff(self):
        p_star = 0.75 + math.sqrt(2) / 8
        prev = 0.0
        for k in range(0, 12):
            val = threshold_coherent_bound(256, k)
            self.assertGreaterEqual(val, prev)
            prev = val
        # Past (1 - p*)/2 * n, bound saturates at 1.0
        k_crit = int(math.ceil(((1.0 - p_star) / 2.0) * 256))
        self.assertEqual(threshold_coherent_bound(256, k_crit), 1.0)

    def test_accepts_threshold_counts_mismatches_and_erasures(self):
        bases = [0, 0, 1, 1]
        bits = [1, 0, 1, 0]
        chal = [0, 0, 1, 0]  # matches on indices 0, 1, 2; non-matching on index 3
        self.assertTrue(accepts_threshold(bases, bits, chal, [1, 0, 1, 1], max_errors=0))
        # One mismatch on matching index 0
        self.assertFalse(accepts_threshold(bases, bits, chal, [0, 0, 1, 1], max_errors=0))
        self.assertTrue(accepts_threshold(bases, bits, chal, [0, 0, 1, 1], max_errors=1))
        # One heralded erasure (value 2) counts toward error budget
        self.assertFalse(accepts_threshold(bases, bits, chal, [1, 0, 1, 2], max_errors=0))
        self.assertTrue(accepts_threshold(bases, bits, chal, [1, 0, 1, 2], max_errors=1))

    def test_frozen_extended_results_invariants(self):
        payload = json.loads((ROOT_DIR / "data" / "extended_results.json").read_text(encoding="utf-8"))
        self.assertLess(payload["threshold_sdp_verification"]["max_relative_error_vs_sdp"], 1e-6)

        erasure_rows = payload["sweeps"]["erasure_sweep"]
        self.assertEqual(len(erasure_rows), 16)
        for row in erasure_rows:
            self.assertEqual(row["state"]["unauthorized_reaches"], 0)
            self.assertEqual(row["fixed525"]["unauthorized_reaches"], 0)
            self.assertGreater(row["state"]["safe_entries"], row["fixed525"]["safe_entries"])

        stress = {(r["profile"], r["policy"]): r for r in payload["extended_stress"]["rows"]}
        self.assertEqual(stress["bounded_combined_full_bias", "lookup_derated"]["waiting_reaches"], 0)
        self.assertEqual(stress["bounded_combined_full_bias", "lookup_derated"]["effect_veto_reaches"], 6)
        self.assertEqual(stress["bounded_combined_full_bias", "lookup_derated_prospective_5m"]["safe_entries"], 200)
        self.assertEqual(stress["bounded_combined_full_bias", "lookup_derated_prospective_5m"]["unauthorized_reaches"], 0)
        self.assertEqual(stress["bounded_combined_full_bias", "state_prospective_5m"]["safe_entries"], 208)
        self.assertEqual(stress["bounded_combined_full_bias", "state_prospective_5m"]["unauthorized_reaches"], 0)
        self.assertEqual(stress["bounded_combined_full_bias", "state_matched_6p5m"]["unauthorized_reaches"], 0)
        self.assertEqual(stress["bounded_combined_full_bias", "state_matched_6p5m"]["safe_entries"], 368)
        self.assertEqual(stress["actuator_ramp_in_budget", "state_matched_6p5m"]["unauthorized_reaches"], 0)
        self.assertEqual(stress["actuator_unmodeled_ramp", "state_matched_6p5m"]["unauthorized_reaches"], 0)
        # Verify 3% QBER extended points (1024, 24) and (2048, 48)
        q3 = {(r["n"], r["k"]): r for r in payload["sweeps"]["qber_threshold_sweep"] if r["group"] == "threshold_qber3"}
        self.assertLess(q3[1024, 24]["coherent_bound"], 3.0e-3)
        self.assertLess(q3[2048, 48]["coherent_bound"], 1.0e-5)
        self.assertGreater(q3[2048, 48]["state"]["safe_pct"], 33.0)


if __name__ == "__main__":
    unittest.main()
