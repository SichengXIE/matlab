import unittest
from contextlib import ExitStack
from dataclasses import replace

from uav_joint_assurance_20261028.mission import MissionCase

from .gate_comparison import (BASE, FIXED, STATE, Navigation, provider_session, stale_effect_probe,
                              trial)


class GateComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.accepted = stack.enter_context(provider_session("ACCEPT"))
        cls.rejected = stack.enter_context(provider_session("REJECT"))

    def row(self, policy, delivery, *, provider=None, speed=6., nav=Navigation(50), lost=False):
        cfg = replace(BASE, approach_speed_m_s=speed)
        case = MissionCase("regression", .3, permit_delivery_s=delivery, permit_lost=lost)
        return trial(provider or self.accepted, case, cfg, nav, policy,
                     pair="regression", stratum="test", assignment="regression")

    def test_crossing_during_braking_is_counted_even_if_aircraft_lands(self):
        fixed = self.row(FIXED, 13., speed=9.)
        state = self.row(STATE, 13., speed=9.)
        self.assertEqual(fixed["terminal_mode"], "LANDED")
        self.assertTrue(fixed["unauthorized_boundary_reach"])
        self.assertLess(fixed["min_boundary_clearance_m"], 0)
        self.assertFalse(state["unauthorized_boundary_reach"])
        self.assertGreaterEqual(state["min_boundary_clearance_m"], BASE.boundary_margin_m)

    def test_delivery_before_timeout_can_be_too_late_for_physical_entry(self):
        row = self.row(FIXED, 11.95, speed=11.)
        self.assertEqual(row["signed_delivery_result"], "RECEIVED")
        self.assertIsNone(row["permit_queued_s"])
        self.assertFalse(row["timely_entry"])
        self.assertTrue(row["unauthorized_boundary_reach"])

    def test_adaptive_gate_can_use_valid_permit_received_after_issue_cutoff(self):
        self.assertFalse(self.row(FIXED, 13.)["timely_entry"])
        state = self.row(STATE, 13.)
        self.assertTrue(state["timely_entry"])
        self.assertEqual(state["permit_queued_s"], 13.)
        self.assertAlmostEqual(state["corridor_entry_s"], 20.)

    def test_trip_precedes_equal_time_delivery_for_both_policies(self):
        for policy in (FIXED, STATE):
            with self.subTest(policy=policy):
                cutoff = self.row(policy, None, lost=True)["trip_s"]
                self.assertTrue(self.row(policy, cutoff - .001)["timely_entry"])
                result = self.row(policy, cutoff)
                self.assertEqual(result["signed_delivery_result"], "SUPERVISOR_INHIBIT_OR_OLD_EPOCH")
                self.assertEqual(result["sim_trigger_to_commit_ms"], 0.)
                self.assertEqual(result["sim_commit_to_brake_ms"], 150.)
                self.assertFalse(self.row(policy, cutoff + .001)["timely_entry"])

    def test_lost_and_rejected_are_exercised_on_the_signed_path(self):
        lost = self.row(STATE, None, lost=True)
        rejected = self.row(STATE, .4, provider=self.rejected)
        self.assertEqual(lost["signed_issue_result"], "ISSUED")
        self.assertIsNone(lost["signed_delivery_result"])
        self.assertEqual(rejected["provider_decision"], "REJECT")
        self.assertEqual(rejected["signed_issue_result"], "PROVIDER_A_SESSION_REQUIRED")
        self.assertFalse(lost["timely_entry"] or rejected["timely_entry"])

    def test_stale_navigation_is_closed_under_both_policies(self):
        for policy in (FIXED, STATE):
            row = self.row(policy, .4, nav=Navigation(96, 2, -2))
            self.assertEqual(row["nav_age_upper_ms"], 104)
            self.assertEqual(row["trip_reason"], "STALE_NAVIGATION")
            self.assertEqual(row["trip_s"], 0.)
            self.assertFalse(row["timely_entry"])

    def test_backlog_cannot_reactivate_queued_permit_after_restart(self):
        result = stale_effect_probe(self.accepted, 32)
        self.assertTrue(result["blocked_before_restart"] and result["blocked_after_restore"])
        self.assertEqual(result["final_epoch"], 2)
        self.assertEqual(result["starts"], 0)


if __name__ == "__main__":
    unittest.main()
