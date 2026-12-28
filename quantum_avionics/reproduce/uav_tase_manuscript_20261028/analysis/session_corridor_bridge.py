"""A provider-A session precedes a separate, aircraft-local corridor permit.

The bridge introduces no shared spend state and issues no second quantum token.
Aircraft withdrawal revokes only the local corridor gate, not remote sessions.
"""

from dataclasses import replace
from pathlib import Path
import secrets
import tempfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from uav_joint_assurance_20261028 import protocol as p
from uav_joint_assurance_20261028.config import ResearchConfig
from uav_joint_assurance_20261028.harness import Harness


class CorridorEndpoint(p.Endpoint):
    def __init__(self, *args, session_action_id, session_public, **kwargs):
        self.session_action_id, self.session_public = session_action_id, session_public
        super().__init__(*args, **kwargs)

    def check_session(self, permit):
        body = p.authenticate(permit, self.gateway_public, "ACTION-PERMIT-v1")
        if not isinstance(body.get("session_status"), bytes):
            raise p.Rejected("PROVIDER_A_SESSION_REQUIRED")
        status = p.authenticate(body["session_status"], self.session_public, "STATUS-RESPONSE-v1")
        if (status.get("action_id") != self.session_action_id or status.get("status") != "STARTED"
                or body.get("session_action_id") != self.session_action_id):
            raise p.Rejected("PROVIDER_A_SESSION_REQUIRED")

    def receive(self, permit, current):
        self.check_session(permit)
        return super().receive(permit, current)

    def start(self, conditions, actuator, **kwargs):
        if self.state == "RECEIVED":
            self.check_session(self.data)
        return super().start(conditions, actuator, **kwargs)


class SessionCorridorBridge(Harness):
    def __init__(self, provider_a, record, cfg=ResearchConfig()):
        if provider_a["id"] != "DOMAIN-A":
            raise ValueError("CORRIDOR_STUDY_SELECTS_DOMAIN_A")
        if (p.digest(provider_a["endpoint"].record) != p.digest(record)
                or record["action"]["gate_deadline_ms"] != cfg.gate_deadline_ms
                or record["action"]["start_deadline_ms"] != cfg.start_deadline_ms):
            raise ValueError("CORRIDOR_BRIDGE_CONTEXT_MISMATCH")
        self.provider = provider_a
        self.temp = tempfile.TemporaryDirectory()
        self.root, self.cfg = Path(self.temp.name), cfg
        self.gkey, self.skey = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
        context = record["action"]
        self.action = p.Action(action_id="CORRIDOR-" + context["handover_id"],
                               aircraft_id=context["aircraft_id"], mission_id=context["mission_id"],
                               gate_deadline_ms=cfg.gate_deadline_ms,
                               start_deadline_ms=cfg.start_deadline_ms, nav_max_age_ms=cfg.nav_max_age_ms)
        self.supervisor = p.Supervisor(self.root / "aircraft-supervisor.sqlite", create=True)
        self.gateway = p.Journal(self.root / "corridor-gateway.sqlite",
                                 {"role": "CORRIDOR_BRIDGE", "action": self.action.body()}, create=True)
        self.endpoint = self.open_endpoint(create=True)
        self.actuator, self.interface_events, self.pending_delivery = p.Actuator(), [], None

    def open_endpoint(self, *, create=False, recover=False):
        return CorridorEndpoint(self.root / "corridor-endpoint.sqlite", self.action, self.gkey.public_key(),
                                self.supervisor, self.skey,
                                session_action_id=self.provider["endpoint"].action.action_id,
                                session_public=self.provider["skey"].public_key(), create=create, recover=recover)

    def prepare_permit(self, seconds):
        try:
            current = replace(self.conditions(seconds), region_valid=True)
            p.check(self.action, current, gate=True)
            self.supervisor.require(self.supervisor.epoch)
            action_id = self.provider["endpoint"].action.action_id
            nonce = secrets.token_bytes(16)
            request = p.sign(self.provider["gkey"], "STATUS-QUERY-v1",
                             {"action_id": action_id, "nonce": nonce})
            proof = self.provider["endpoint"].query(request, self.provider["gkey"].public_key())
            status = p.authenticate(proof, self.provider["skey"].public_key(), "STATUS-RESPONSE-v1")
            if (status.get("action_id") != action_id or status.get("nonce") != nonce
                    or status.get("status") != "STARTED"):
                raise p.Rejected("PROVIDER_A_SESSION_REQUIRED")
            with self.gateway.db:
                if self.gateway.state == "READY":
                    raw = p.sign(self.gkey, "ACTION-PERMIT-v1", {
                        "version": 1, "action": self.action.body(), "gate_epoch": self.supervisor.epoch,
                        "session_action_id": action_id, "session_status": proof})
                    self.gateway.set("DISPATCHED", raw)
                self.pending_delivery = self.gateway.data
            outcome = "ISSUED"
        except p.Rejected as exc:
            outcome = str(exc)
        self.interface_events.append({"time_s": seconds, "event": "PERMIT_ISSUE", "result": outcome})
        return outcome == "ISSUED"

    def close(self):
        for obj in (self.endpoint, self.gateway, self.supervisor):
            obj.close()
        self.temp.cleanup()
