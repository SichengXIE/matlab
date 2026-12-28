from dataclasses import replace
from fractions import Fraction as F
import unittest

from .gate_comparison import BASE, FIXED, ISSUE_S, Navigation, provider_session, trial
from .gate_pareto import Counts, Sample, continuous_regimes, outcome, pareto, state_wait
from uav_joint_assurance_20261028.mission import MissionCase


class GateParetoTests(unittest.TestCase):
    def test_fixed_deadline_tie_precedes_delivery(self):
        case = Sample("tie", F(6), 50, F(2), "delivery_5_s", F(5), "ACCEPT")
        self.assertEqual(outcome(case, F(5)), (False, False))
        self.assertEqual(outcome(case, F(5) + F(1, 1000)), (True, False))

    def test_reaching_boundary_is_counted_on_the_equality(self):
        case = Sample("weak_brake", F(11), 50, F(1), "lost", None, "ACCEPT")
        self.assertEqual(outcome(case, case.boundary_wait - F(1, 1000)), (False, False))
        self.assertEqual(outcome(case, case.boundary_wait), (False, True))

    def test_phase_deadline_stays_on_monitor_clock(self):
        self.assertEqual(state_wait(F(6), F(2)), F("15.50"))
        self.assertEqual(state_wait(F(9), F(2)), F(9))

    def test_dominance_is_strict_in_at_least_one_coordinate(self):
        points = [Counts(0, 100), Counts(0, 150), Counts(2, 150),
                  Counts(3, 200), Counts(3, 200), Counts(10, 160)]
        self.assertEqual(pareto(points), [Counts(0, 150), Counts(3, 200)])
        self.assertTrue(Counts(0, 160).dominates(Counts(0, 150)))
        self.assertFalse(Counts(0, 150).dominates(Counts(0, 150)))
        self.assertFalse(Counts(0, 160).dominates(Counts(3, 200)))

    def test_exact_threshold_partition_preserves_switch_ties(self):
        case = Sample("x", F(11), 50, F(1), "delivery_5_s", F(5), "ACCEPT")
        regimes = list(continuous_regimes([case]))
        self.assertIn((F(5), F(5), F(5)), regimes)
        self.assertIn((case.boundary_wait, case.boundary_wait, case.boundary_wait), regimes)

    def test_late_wait_override_preserves_signed_issue_and_accepts_before_wait(self):
        with provider_session("ACCEPT") as provider:
            case = MissionCase("same_signed_deadlines", ISSUE_S, permit_delivery_s=13.)
            kwargs = {"pair": "fixed_15_s", "stratum": "test", "assignment": case.name}
            late_wait = trial(provider, case, BASE, Navigation(50), FIXED, fixed_wait_ms=15000, **kwargs)
            fixed = trial(provider, replace(case, name="fixed_12_s"), BASE, Navigation(50), FIXED, **kwargs)
        self.assertEqual(late_wait["signed_issue_result"], "ISSUED")
        self.assertTrue(late_wait["timely_entry"])
        self.assertFalse(fixed["timely_entry"])

    def test_fractional_speed_advances_past_exact_entry_boundary(self):
        cfg = replace(BASE, approach_speed_m_s=7.31, braking_accel_m_s2=1.)
        case = MissionCase("fractional_entry", ISSUE_S, permit_delivery_s=.4)
        with provider_session("ACCEPT") as provider:
            row = trial(provider, case, cfg, Navigation(0), FIXED, pair=case.name,
                        stratum="test", assignment=case.name)
        self.assertTrue(row["timely_entry"])
        self.assertAlmostEqual(row["corridor_entry_s"], 120 / 7.31, places=7)
        self.assertEqual(row["terminal_mode"], "COMPLETE")


if __name__ == "__main__":
    unittest.main()
