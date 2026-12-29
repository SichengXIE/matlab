"""Analytical, protocol, concurrency, timing, and closed-loop regression tests."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import math
import threading
import unittest

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import protocol as p
from .config import ResearchConfig
from .harness import Harness
from .experiments import concurrent_window
from .mission import CASES, simulate, scheduling_case, navigation_sweep
from .quantum import (Noise, TimedVerifier, accepts, density, honest_single, interval,
                      literature_bound, single_attack, ticket_attack, zero_upper)
from .state_model import explore


class PhysicsTests(unittest.TestCase):
    def test_bad_probabilities_and_timing_rejected(self):
        for value in (-.1,1.1,float("nan")):
            with self.assertRaises(ValueError):
                Noise(erasure=value)
        with self.assertRaises(ValueError):
            TimedVerifier([0],[0],np.random.default_rng(0),skew_ms=-1)
    def test_ideal_honest(self):
        self.assertAlmostEqual(honest_single(),1.)

    def test_channel_limits(self):
        self.assertAlmostEqual(honest_single(Noise(depolarizing=.04)),.99)
        self.assertAlmostEqual(honest_single(Noise(erasure=.05)),.95)
        self.assertAlmostEqual(honest_single(Noise(phase_flip=.04)),.99)

    def test_density_psd_trace(self):
        for b in range(2):
            for s in range(2):
                r = density(b,s,Noise(.05,.05,.05))
                self.assertAlmostEqual(float(np.trace(r)),1.)
                self.assertGreaterEqual(np.linalg.eigvalsh(r).min(),-1e-12)

    def test_joint_reference_matches_literature(self):
        self.assertAlmostEqual(single_attack("JOINT_INPUT_REFERENCE")[1,1],literature_bound(1))
        self.assertAlmostEqual(ticket_attack("JOINT_INPUT_REFERENCE",32)[1,1],literature_bound(32))

    def test_explicit_attacks_normalize(self):
        for name in ("JOINT_INPUT_REFERENCE","FORWARD_REPLACE","Z_MEASURE_PREPARE","BREIDBART_MEASURE_PREPARE"):
            for n in (1,8,64):
                q=ticket_attack(name,n,Noise(.01,.05,.01))
                self.assertAlmostEqual(q.sum(),1.)
                self.assertGreaterEqual(q.min(),0.)
                self.assertLessEqual(q[1,1],q[1,:].sum()+1e-12)
                self.assertLessEqual(q[1,1],literature_bound(n)+1e-12)

    def test_no_postselection(self):
        self.assertFalse(accepts([0],[0],[1],[2]))
        self.assertTrue(accepts([0],[0],[1],[1]))
        self.assertFalse(accepts([0],[0],[0],[True]))

    def test_zero_count_is_not_zero_bound(self):
        self.assertGreater(zero_upper(200000),1e-5)
        self.assertGreater(interval(0,200000)[1],0.)
        self.assertIsNone(interval(0,0))

    def test_timed_no_early_private_predicate(self):
        v=TimedVerifier([0],[0],np.random.default_rng(1))
        v.get_challenge(10)
        v.submit([2],20)
        self.assertEqual(v.poll(257),"PENDING")
        self.assertEqual(v.predicate_calls,0)
        self.assertEqual(v.poll(258),"REJECT")
        self.assertEqual(v.poll(300),"REJECT")
        self.assertEqual(v.predicate_calls,1)

    def test_clock_guard_covers_pair_extremes(self):
        close,delta,service=250,2,4
        earliest_verdict=close+2*delta+service-delta
        latest_submission=close+delta
        self.assertGreater(earliest_verdict,latest_submission)
        # An unqualified larger clock error breaks this argument.
        self.assertLess(close+2*delta+service-10,close+10)


class InterfaceTests(unittest.TestCase):
    def test_authenticated_malformed_evidence_is_terminal_reject(self):
        v=p.Verifier(self.h.root/"verifierB.sqlite","B",self.h.vkeys["B"],self.h.entitlement,
                     self.h.private,self.h.issuer.public_key(),self.h.rng,create=True)
        self.addCleanup(v.close)
        challenge=v.challenge(30)
        cb=p.decode(challenge)[0]
        eb={"token_id":cb["token_id"],"profile":cb["profile"],"context":cb["context"],
            "challenge":p.digest(cb),"verifier_id":"B","answers":None}
        wrong=p.sign(self.h.message_key,"EVIDENCE-v1",eb)
        self.assertEqual(v.submit(wrong,40),"PENDING")
        good=p.sign(self.h.message_key,"EVIDENCE-v1",{**eb,"answers":self.h.private["bits"]})
        self.assertEqual(v.submit(good,60),"PENDING")
        self.assertEqual(p.decode(v.poll(258))[0]["decision"],"REJECT")

    def test_malformed_signed_body_does_not_change_gate(self):
        wrong=p.sign(self.h.gkey,"ACTION-CANCEL-v1",[])
        with self.assertRaises(p.Rejected):
            self.h.endpoint.cancel(wrong)
        self.assertEqual(self.h.endpoint.state,"READY")

    def setUp(self):
        self.h=Harness(n=8)
        self.addCleanup(self.h.close)

    def current(self,t=.3,**kwargs):
        return replace(self.h.conditions(t),**kwargs)

    def queue(self):
        self.assertTrue(self.h.queue_permit(.3))

    def test_full_signed_normal_chain(self):
        self.queue()
        self.assertTrue(self.h.start_action(20,True,0))
        self.assertEqual(len(self.h.actuator.starts),1)

    def test_forged_verdict(self):
        body=p.decode(self.h.verdict)[0]
        fake=p.sign(Ed25519PrivateKey.generate(),"VERDICT-v1",body)
        with self.assertRaises(p.Rejected):
            self.h.gateway.dispatch(self.h.receipt,fake,self.current())
        self.assertEqual(self.h.gateway.state,"READY")

    def test_authentic_wrong_receipt(self):
        b={**p.decode(self.h.verdict)[0],"receipt_id":b"WRONG"}
        raw=p.sign(self.h.vkeys["A"],"VERDICT-v1",b)
        with self.assertRaises(p.Rejected):
            self.h.gateway.dispatch(self.h.receipt,raw,self.current())

    def test_gate_and_start_have_distinct_deadlines(self):
        self.queue()
        with self.assertRaises(p.Rejected):
            self.h.gateway.dispatch(self.h.receipt,self.h.verdict,self.current(12))
        self.assertTrue(self.h.start_action(20,True,0))

    def test_start_expiry(self):
        self.queue()
        self.assertFalse(self.h.start_action(22,True,0))
        self.assertEqual(self.h.actuator.starts,[])

    def test_supervisor_invalidates_queued_permit(self):
        self.queue()
        self.h.inhibit("AAG_CRASH")
        self.assertFalse(self.h.start_action(20,True,0))
        self.assertEqual(self.h.actuator.starts,[])

    def test_restore_does_not_revive_old_permit(self):
        self.queue()
        self.h.inhibit("FAULT")
        self.h.supervisor.restore(True)
        self.assertFalse(self.h.start_action(20,True,0))

    def test_inhibit_between_intent_and_effect(self):
        self.queue()
        with self.assertRaises(p.Rejected):
            self.h.endpoint.start(lambda:self.current(20),self.h.actuator,
                                  before_effect=lambda:self.h.inhibit("FAULT"))
        self.assertEqual(self.h.endpoint.state,"INHIBITED_BEFORE_EFFECT")
        self.assertEqual(self.h.actuator.starts,[])

    def test_context_changes_at_effect(self):
        self.queue()
        values=iter([self.current(20),self.current(20,nav_integrity=False)])
        with self.assertRaises(p.Rejected):
            self.h.endpoint.start(lambda:next(values),self.h.actuator)
        self.assertEqual(self.h.actuator.starts,[])

    def test_duplicate_and_ack_loss(self):
        self.queue()
        self.h.start_action(20,True,0)
        self.h.endpoint.close()
        self.h.endpoint=self.h.open_endpoint(recover=True)
        self.assertEqual(self.h.endpoint.receive(self.h.gateway.data,self.current(20)),"STARTED")
        self.h.endpoint.start(lambda:self.current(20),self.h.actuator)
        self.assertEqual(len(self.h.actuator.starts),1)

    def test_cancel_then_restart(self):
        self.queue()
        self.h.endpoint.cancel(self.h.gateway.cancel())
        self.h.endpoint.close()
        self.h.endpoint=self.h.open_endpoint(recover=True)
        self.assertFalse(self.h.start_action(20,True,0))
        self.assertEqual(self.h.endpoint.state,"CANCELLED")

    def test_cancel_before_receive(self):
        self.h.endpoint.cancel(self.h.gateway.cancel())
        self.assertFalse(self.h.queue_permit(.3))
        self.assertEqual(self.h.actuator.starts,[])

    def test_forged_cancel(self):
        self.queue()
        fake=p.sign(Ed25519PrivateKey.generate(),"ACTION-CANCEL-v1",self.h.action.body())
        with self.assertRaises(p.Rejected):
            self.h.endpoint.cancel(fake)
        self.assertEqual(self.h.endpoint.state,"RECEIVED")

    def test_unknown_after_effect(self):
        self.queue()
        with self.assertRaises(RuntimeError):
            self.h.endpoint.start(lambda:self.current(20),self.h.actuator,fault="after_effect")
        self.h.endpoint.close()
        self.h.endpoint=self.h.open_endpoint(recover=True)
        self.assertEqual(self.h.endpoint.state,"EXECUTION_UNKNOWN")
        self.h.endpoint.start(lambda:self.current(20),self.h.actuator)
        self.assertEqual(len(self.h.actuator.starts),1)

    def test_unknown_before_effect(self):
        self.queue()
        with self.assertRaises(RuntimeError):
            self.h.endpoint.start(lambda:self.current(20),self.h.actuator,fault="before_effect")
        self.h.endpoint.close()
        self.h.endpoint=self.h.open_endpoint(recover=True)
        self.h.endpoint.start(lambda:self.current(20),self.h.actuator)
        self.assertEqual(self.h.endpoint.state,"EXECUTION_UNKNOWN")
        self.assertEqual(self.h.actuator.starts,[])

    def test_authenticated_status_not_physical_completion(self):
        self.queue()
        nonce=b"q"*16
        req=p.sign(self.h.gkey,"STATUS-QUERY-v1",{"action_id":self.h.action.action_id,"nonce":nonce})
        body=p.authenticate(self.h.endpoint.query(req,self.h.gkey.public_key()),self.h.skey.public_key(),"STATUS-RESPONSE-v1")
        self.assertEqual(body["nonce"],nonce)
        self.assertFalse(body["physical_completion_confirmed"])

    def test_wrong_endpoint_and_bool_schema(self):
        self.queue()
        b=p.decode(self.h.gateway.data)[0]
        for changed in ({**b["action"],"endpoint_id":"OTHER"}, {**b["action"],"authority_epoch":True}):
            with self.assertRaises(p.Rejected):
                self.h.endpoint.receive(p.sign(self.h.gkey,"ACTION-PERMIT-v1",{**b,"action":changed}),self.current())

    def test_clock_and_navigation_boundaries(self):
        p.check(self.h.action,self.current(sample_ms=204))  # Two clocks: upper age = 100 ms.
        for current in (self.current(sample_ms=203),self.current(sample_ms=305),self.current(authority_epoch=2)):
            with self.assertRaises(p.Rejected):
                p.check(self.h.action,current)

    def test_changed_round_cannot_extend_budget(self):
        with self.assertRaises(p.Rejected):
            p.Verifier(self.h.root/"verifier.sqlite","A",self.h.vkeys["A"],self.h.entitlement,
                       self.h.private,self.h.issuer.public_key(),self.h.rng,close_ms=500)

    def test_retransmitted_challenge_is_identical(self):
        self.assertEqual(self.h.verifier.challenge(40),self.h.verifier.challenge(200))
        with self.assertRaises(p.Rejected):
            self.h.verifier.challenge(250)

    def test_two_connections_claim_one_start(self):
        self.queue()
        barrier=threading.Barrier(2)
        def worker():
            sup=p.Supervisor(self.h.root/"supervisor.sqlite")
            end=p.Endpoint(self.h.root/"endpoint.sqlite",self.h.action,self.h.gkey.public_key(),sup,self.h.skey)
            try:
                barrier.wait(timeout=3)
                return end.start(lambda:self.current(20),self.h.actuator)
            finally:
                end.close(); sup.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:worker(),range(2)))
        self.assertEqual(len(self.h.actuator.starts),1)
        self.assertIn("STARTED",results)


class ModelAndFlightTests(unittest.TestCase):
    def test_instant_sync_blocks_both_classical_and_quantum_dual(self):
        rows=concurrent_window(replications=1,trials=10000)["rows"]
        self.assertTrue(all(x["dual_count"]==0 for x in rows if x["sync_delay_ms"]==0))
        self.assertTrue(any(x["dual_count"]>0 for x in rows if x["scheme"]=="PKI_POP_LOCAL" and x["sync_delay_ms"]==1000))
    def test_navigation_clock_and_position_envelopes(self):
        study=navigation_sweep()
        self.assertTrue(all(x["age_bound_valid"] and x["truth_contained"] for x in study["rows"]))
        self.assertTrue(all(not x["fresh"] for x in study["rows"] if x["true_age_ms"]>100))
    def test_invalid_step_rejected(self):
        with self.assertRaises(ValueError):
            simulate(CASES[0],dt_s=0)
    def test_bounded_model_complete_nonvacuous(self):
        r=explore()
        self.assertEqual(r["status"],"COMPLETE")
        self.assertEqual(set(r["coverage"]),{"STARTED","CANCELLED","EXECUTION_UNKNOWN"})

    def test_mutations_detected(self):
        for m in ("M1_NO_ACCEPT_GUARD","M2_FORGET_EXECUTION","M3_NO_EXPIRY_GUARD","M4_NO_INHIBIT_GUARD"):
            self.assertEqual(explore(m)["status"],"COUNTEREXAMPLE",m)

    def test_resource_cutoff_is_incomplete(self):
        self.assertEqual(explore(max_states=10)["status"],"INCOMPLETE")

    def test_deadline_derivation(self):
        c=ResearchConfig().validate()
        self.assertAlmostEqual(c.stopping_margin_m,27.5)
        self.assertGreater(c.latest_safe_cancel_s,12.)
        with self.assertRaises(ValueError):
            replace(c,gate_deadline_ms=16000).validate()

    def test_normal_kinematics(self):
        r=simulate(CASES[0])
        self.assertAlmostEqual(r["time_s"],140/6,places=7)
        entry=next(e for e in r["events"] if e["event"]=="ACTUAL_CORRIDOR_ENTRY")
        self.assertAlmostEqual(entry["time_s"],20.,places=7)

    def test_all_qualified_cases(self):
        for case in CASES:
            with Harness() as h:
                r=simulate(case,hooks=h)
                self.assertEqual(r["model_safety_criteria_met"],case.qualified,case.name)
                self.assertEqual(r["endpoint_effect_count"],r["actual_action_starts"])
                if case.name=="normal":
                    self.assertEqual(r["final_mode"],"COMPLETE")
                    self.assertEqual(r["endpoint_effect_count"],1)

    def test_return_acceleration_bound(self):
        c=ResearchConfig()
        samples=simulate(CASES[1])["samples"]
        for previous,current in zip(samples,samples[1:]):
            dt=current["time_s"]-previous["time_s"]
            self.assertLessEqual(abs(current["velocity_m_s"]-previous["velocity_m_s"]),c.braking_accel_m_s2*dt+1e-7)

    def test_step_refinement(self):
        for case in CASES[:7]:
            a,b=simulate(case,dt_s=.05,trace=False),simulate(case,dt_s=.025,trace=False)
            self.assertEqual(a["final_mode"],b["final_mode"])
            self.assertAlmostEqual(a["time_s"],b["time_s"],places=5)
            self.assertAlmostEqual(a["remaining_energy_j"],b["remaining_energy_j"],places=4)

    def test_partition_and_shared_blocking_counterexample(self):
        good=scheduling_case("flood",flood=True)
        bad=scheduling_case("shared_lock",flood=True,blocking=True)
        self.assertEqual(good["fcc_deadline_misses"],0)
        self.assertGreater(bad["fcc_deadline_misses"],0)


if __name__ == "__main__":
    unittest.main()
