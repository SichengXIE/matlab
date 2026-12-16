"""Bind actual signed quantum receipts and durable endpoint to mission events."""

from dataclasses import replace
from pathlib import Path
import tempfile

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import protocol as p
from .config import ResearchConfig


class Harness:
    def __init__(self, cfg=ResearchConfig(), seed=1729, n=32):
        self.temp = tempfile.TemporaryDirectory()
        self.root, self.cfg = Path(self.temp.name), cfg
        self.rng = np.random.default_rng(seed)
        self.issuer, self.gkey, self.skey = [Ed25519PrivateKey.generate() for _ in range(3)]
        self.vkeys = {k: Ed25519PrivateKey.generate() for k in ("A", "B")}
        self.action = p.Action(gate_deadline_ms=cfg.gate_deadline_ms,
                               start_deadline_ms=cfg.start_deadline_ms, nav_max_age_ms=cfg.nav_max_age_ms)
        ent, memory, private, message_key = p.issue(self.action, self.issuer, n, self.rng,
            round_close_ms=cfg.round_close_ms,clock_error_ms=cfg.clock_error_ms,service_ms=cfg.verifier_service_ms)
        self.entitlement, self.private, self.message_key = ent, private, message_key
        self.supervisor = p.Supervisor(self.root/"supervisor.sqlite", create=True)
        self.module = p.TokenModule(self.root/"module.sqlite", ent, memory, message_key,
                                    self.issuer.public_key(), create=True)
        self.verifier = p.Verifier(self.root/"verifier.sqlite", "A", self.vkeys["A"], ent, private,
                                   self.issuer.public_key(), self.rng,
                                   close_ms=cfg.round_close_ms, skew_ms=cfg.clock_error_ms,
                                   service_ms=cfg.verifier_service_ms, create=True)
        challenge = self.verifier.challenge(10)
        self.receipt = self.module.consume(challenge, self.vkeys["A"].public_key(), 20, self.rng)
        if self.verifier.submit(self.receipt, 40) != "PENDING":
            raise RuntimeError("early verifier feedback")
        self.verdict = self.verifier.poll(self.verifier.logic.release_ms)
        self.gateway = p.Gateway(self.root/"gateway.sqlite", self.action, self.gkey,
                                 {k:v.public_key() for k,v in self.vkeys.items()}, self.supervisor, create=True)
        self.endpoint = self.open_endpoint(create=True)
        self.actuator = p.Actuator()
        self.interface_events = []
        self.pending_delivery = None

    def open_endpoint(self, *, create=False, recover=False):
        return p.Endpoint(self.root/"endpoint.sqlite", self.action, self.gkey.public_key(),
                          self.supervisor, self.skey, create=create, recover=recover)

    def conditions(self, seconds, *, nav_valid=True, x=0.):
        now = round(seconds*1000)
        sample_position=x-self.cfg.approach_speed_m_s*.05
        age_upper=(50+2*self.cfg.clock_error_ms)/1000
        radius=self.cfg.position_error_m+self.cfg.approach_speed_m_s*age_upper
        region_ok=(sample_position-radius>=self.action.entry_min_cm/100
                   and sample_position+radius<=self.action.entry_max_cm/100
                   and self.action.altitude_min_cm/100<=self.cfg.altitude_m<=self.action.altitude_max_cm/100)
        return p.Conditions(now, max(0,now-50), self.cfg.clock_error_ms, 1,
                            p.digest(self.action.body()), nav_valid, region_ok)

    def prepare_permit(self, seconds):
        """Issue a permit without assuming that its delivery has completed."""
        current = replace(self.conditions(seconds), region_valid=True)
        try:
            raw = self.gateway.dispatch(self.receipt, self.verdict, current)
            self.pending_delivery = raw
            outcome = "ISSUED"
        except p.Rejected as exc:
            outcome = str(exc)
        self.interface_events.append({"time_s": seconds, "event": "PERMIT_ISSUE", "result": outcome})
        return outcome == "ISSUED"

    def deliver_permit(self, seconds):
        current = replace(self.conditions(seconds), region_valid=True)
        try:
            if self.pending_delivery is None:
                raise p.Rejected("NO_ISSUED_PERMIT")
            self.endpoint.receive(self.pending_delivery, current)
            outcome = "RECEIVED"
        except p.Rejected as exc:
            outcome = str(exc)
        self.interface_events.append({"time_s":seconds,"event":"PERMIT_INTERFACE","result":outcome})
        return outcome == "RECEIVED"

    def queue_permit(self, seconds):
        return self.prepare_permit(seconds) and self.deliver_permit(seconds)

    def inhibit(self, reason):
        self.supervisor.trip(reason)

    def start_action(self, seconds, nav_valid, x):
        try:
            status = self.endpoint.start(lambda:self.conditions(seconds,nav_valid=nav_valid,x=x), self.actuator)
        except p.Rejected as exc:
            status = str(exc)
        self.interface_events.append({"time_s":seconds,"event":"ACTUAL_START_INTERFACE","result":status})
        return status == "STARTED"

    def close(self):
        for item in (self.endpoint,self.gateway,self.verifier,self.module,self.supervisor):
            item.close()
        self.temp.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
