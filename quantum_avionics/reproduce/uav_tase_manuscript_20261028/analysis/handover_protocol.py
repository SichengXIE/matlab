"""Two independent domain adapters around the existing timed ticket protocol.

The inner ticket, measurement rule and response-closure API are unchanged.
Domain envelopes bind their classical messages to a shared entitlement and a
particular domain; independent endpoint journals store the complete provenance.
"""

from dataclasses import dataclass

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from uav_joint_assurance_20261028 import protocol as p


@dataclass(frozen=True)
class HandoverContext:
    handover_id: str = "HANDOVER-001"
    aircraft_id: str = "REF-MR-01"
    mission_id: str = "MISSION-001"
    start_deadline_ms: int = 22000
    gate_deadline_ms: int = 12000
    version: int = 1

    def __post_init__(self):
        for name in ("handover_id", "aircraft_id", "mission_id"):
            value = getattr(self, name)
            if (not isinstance(value, str) or not 1 <= len(value) <= (54 if name == "handover_id" else 64)
                    or any(not (c.isascii() and (c.isalnum() or c in "._:-")) for c in value)):
                raise ValueError("INVALID_HANDOVER_IDENTIFIER")
        if (type(self.version) is not int or self.version != 1
                or any(type(t) is not int for t in (self.gate_deadline_ms, self.start_deadline_ms))
                or not 0 < self.gate_deadline_ms < self.start_deadline_ms):
            raise ValueError("INVALID_HANDOVER_POLICY")

    def body(self):
        return {"version": self.version, "handover_id": self.handover_id,
                "aircraft_id": self.aircraft_id, "mission_id": self.mission_id,
                "purpose": "EXCLUSIVE_DOMAIN_SESSION", "start_deadline_ms": self.start_deadline_ms,
                "gate_deadline_ms": self.gate_deadline_ms,
                "domain_bindings": [
                    {"domain_id": "DOMAIN-A", "verifier_id": "A", "endpoint_id": "SERVICE-A"},
                    {"domain_id": "DOMAIN-B", "verifier_id": "B", "endpoint_id": "SERVICE-B"}]}


@dataclass(frozen=True)
class DomainAction(p.Action):
    handover_id: str = "HANDOVER-001"
    domain_id: str = "DOMAIN-A"
    shared_context_digest: str = "0" * 64


def binding(record, domain):
    for item in record["action"]["domain_bindings"]:
        if item["domain_id"] == domain:
            return item
    raise p.Rejected("DOMAIN_NOT_PROVISIONED")


def local_action(record, domain):
    b = binding(record, domain)
    c = record["action"]
    return DomainAction(action_id=c["handover_id"] + ":" + domain,
                        aircraft_id=c["aircraft_id"], mission_id=c["mission_id"],
                        endpoint_id=b["endpoint_id"], action_type="ACTIVATE_DOMAIN_SESSION",
                        route_id="BOUNDARY-01", handover_id=c["handover_id"], domain_id=domain,
                        shared_context_digest=p.digest(c).hex(),
                        gate_deadline_ms=c["gate_deadline_ms"], start_deadline_ms=c["start_deadline_ms"])


def label(kind, domain):
    return "UAV-HANDOVER-" + kind + "-v1:" + domain


def header(record, domain):
    b = binding(record, domain)
    return {"version": 1, "handover_id": record["action"]["handover_id"],
            "domain_id": domain, "verifier_id": b["verifier_id"],
            "context_digest": p.digest(record["action"]), "token_id": record["token_id"]}


def check_header(body, record, domain):
    if any(body.get(k) != v for k, v in header(record, domain).items()):
        raise p.Rejected("DOMAIN_OR_HANDOVER_MISMATCH")


def require_bytes(body, *fields):
    if any(not isinstance(body.get(field), bytes) for field in fields):
        raise p.Rejected("MALFORMED_DOMAIN_PROOF")


def evidence_envelope(record, domain, challenge, core_receipt, holder_key):
    return p.sign(holder_key, label("EVIDENCE", domain),
                  {**header(record, domain), "core_challenge": challenge, "core_receipt": core_receipt})


class DomainVerifier:
    def __init__(self, core, domain):
        self.core, self.domain = core, domain
        if binding(core.record, domain)["verifier_id"] != core.name:
            raise p.Rejected("DOMAIN_VERIFIER_MISMATCH")

    def challenge(self, time_ms):
        return p.sign(self.core.key, label("CHALLENGE", self.domain),
                      {**header(self.core.record, self.domain), "core_challenge": self.core.challenge(time_ms)})

    def submit(self, receipt, time_ms):
        record = self.core.record
        holder = Ed25519PublicKey.from_public_bytes(record["message_public"])
        outer = p.authenticate(receipt, holder, label("EVIDENCE", self.domain))
        check_header(outer, record, self.domain)
        require_bytes(outer, "core_challenge", "core_receipt")
        saved = self.core.db.execute("SELECT challenge FROM round WHERE id=1").fetchone()[0]
        if outer.get("core_challenge") != saved:
            raise p.Rejected("CHALLENGE_MISMATCH")
        return self.core.submit(outer["core_receipt"], time_ms)

    def poll(self, time_ms):
        result = self.core.poll(time_ms)
        if result == "PENDING":
            return result
        return p.sign(self.core.key, label("VERDICT", self.domain),
                      {**header(self.core.record, self.domain), "core_verdict": result})


def matching_accept(record, domain, receipt, verdict, verifier_public, now_ms, skew_ms=2):
    holder = Ed25519PublicKey.from_public_bytes(record["message_public"])
    evidence = p.authenticate(receipt, holder, label("EVIDENCE", domain))
    response = p.authenticate(verdict, verifier_public, label("VERDICT", domain))
    check_header(evidence, record, domain)
    check_header(response, record, domain)
    require_bytes(evidence, "core_challenge", "core_receipt")
    require_bytes(response, "core_verdict")
    ch = p.authenticate(evidence["core_challenge"], verifier_public, "CHALLENGE-v1")
    r = p.authenticate(evidence["core_receipt"], holder, "EVIDENCE-v1")
    v = p.authenticate(response["core_verdict"], verifier_public, "VERDICT-v1")
    expected = header(record, domain)
    for body in (ch, r, v):
        if (body.get("token_id") != expected["token_id"]
                or body.get("context") != expected["context_digest"]
                or body.get("verifier_id") != expected["verifier_id"]):
            raise p.Rejected("OWN_VERIFIER_PROVENANCE_REQUIRED")
    if (r.get("challenge") != p.digest(ch) or v.get("receipt_id") != p.digest(evidence["core_receipt"])
            or v.get("decision") != "ACCEPT" or v.get("version") != 1
            or r.get("profile") != record["profile"] or ch.get("profile") != record["profile"]
            or now_ms - skew_ms < v["issued_ms"] or now_ms + skew_ms >= v["expires_ms"]):
        raise p.Rejected("MATCHING_ACCEPT_REQUIRED")
    return v


class DomainGateway(p.Journal):
    def __init__(self, path, record, domain, key, verifier_public, supervisor, *, create=False):
        self.record, self.domain = record, domain
        self.action = local_action(record, domain)
        super().__init__(path, {"role": "DOMAIN_GATEWAY", "record": record,
                               "domain": domain, "action": self.action.body()}, create=create)
        self.key, self.verifier_public, self.supervisor = key, verifier_public, supervisor

    def dispatch(self, receipt, verdict, current):
        p.check(self.action, current, gate=True)
        self.supervisor.require(self.supervisor.epoch)
        matching_accept(self.record, self.domain, receipt, verdict, self.verifier_public,
                        current.now_ms, current.clock_error_ms)
        body = {"version": 1, "action": self.action.body(), "receipt_id": p.digest(receipt),
                "token_id": self.record["token_id"], "gate_epoch": self.supervisor.epoch,
                "receipt": receipt, "verdict": verdict}
        inner = p.sign(self.key, "ACTION-PERMIT-v1", body)
        raw = p.sign(self.key, label("PERMIT", self.domain),
                     {**header(self.record, self.domain), "inner_permit": inner})
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.state == "DISPATCHED":
                if raw != self.data:
                    raise p.Rejected("ACTION_BINDING_CONFLICT")
                return self.data
            if self.state != "READY":
                raise p.Rejected("ACTION_CLOSED")
            self.set("DISPATCHED", raw)
        return raw

    def cancel(self):
        with self.db:
            self.set("CANCELLED")
        inner = p.sign(self.key, "ACTION-CANCEL-v1", self.action.body())
        return p.sign(self.key, label("CANCEL", self.domain),
                      {**header(self.record, self.domain), "inner_cancel": inner})


class DomainEndpoint(p.Endpoint):
    def __init__(self, path, record, domain, gateway_public, verifier_public,
                 supervisor, status_key, *, create=False, recover=False):
        self.record, self.domain, self.verifier_public = record, domain, verifier_public
        super().__init__(path, local_action(record, domain), gateway_public,
                         supervisor, status_key, create=create, recover=recover)

    def check_proof(self, inner, current):
        body = p.authenticate(inner, self.gateway_public, "ACTION-PERMIT-v1")
        require_bytes(body, "receipt", "verdict")
        if (body.get("action") != self.action.body() or body.get("token_id") != self.record["token_id"]
                or body.get("receipt_id") != p.digest(body.get("receipt"))):
            raise p.Rejected("PERMIT_BINDING_MISMATCH")
        matching_accept(self.record, self.domain, body["receipt"], body["verdict"],
                        self.verifier_public, current.now_ms, current.clock_error_ms)

    def receive(self, permit, current):
        outer = p.authenticate(permit, self.gateway_public, label("PERMIT", self.domain))
        check_header(outer, self.record, self.domain)
        require_bytes(outer, "inner_permit")
        inner = outer["inner_permit"]
        if self.state == "READY" or self.data != inner:
            self.check_proof(inner, current)
        return super().receive(inner, current)

    def start(self, conditions, actuator, **kwargs):
        if self.state == "RECEIVED":
            self.check_proof(self.data, conditions())
        return super().start(conditions, actuator, **kwargs)

    def cancel(self, raw):
        outer = p.authenticate(raw, self.gateway_public, label("CANCEL", self.domain))
        check_header(outer, self.record, self.domain)
        require_bytes(outer, "inner_cancel")
        return super().cancel(outer["inner_cancel"])
