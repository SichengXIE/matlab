"""Signed reference interfaces and durable local execution transactions.

This is a new research implementation. It does not impersonate the unavailable
September UAV package or implement hardware-protected quantum memory.
"""

from dataclasses import asdict, dataclass
import hashlib
import io
from pathlib import Path
import secrets
import sqlite3

import cbor2
import numpy as np
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from .quantum import Noise, PROFILE, TimedVerifier, density, new_material


class Rejected(ValueError):
    pass


def encode(obj):
    return cbor2.dumps(obj, canonical=True)


def decode(raw):
    try:
        stream = io.BytesIO(raw)
        obj = cbor2.CBORDecoder(stream).decode()
        if stream.read() or encode(obj) != raw:
            raise Rejected("NON_CANONICAL_ENCODING")
        return obj
    except Rejected:
        raise
    except (TypeError, ValueError, cbor2.CBORDecodeError) as exc:
        raise Rejected("MALFORMED_ENCODING") from exc


def digest(obj):
    return hashlib.sha256(b"UAV-JOINT-CONTEXT-v1\x00" + encode(obj)).digest()


def sign(key, label, body):
    return encode({0: body, 1: key.sign(label.encode("ascii") + b"\x00" + encode(body))})


def authenticate(raw, key, label):
    env = decode(raw)
    if (not isinstance(env, dict) or set(env) != {0, 1}
            or any(type(k) is not int for k in env) or not isinstance(env[0],dict)):
        raise Rejected("INVALID_ENVELOPE")
    try:
        key.verify(env[1], label.encode("ascii") + b"\x00" + encode(env[0]))
    except (InvalidSignature, TypeError, ValueError) as exc:
        raise Rejected("AUTHENTICATION_FAILED") from exc
    return env[0]


@dataclass(frozen=True)
class Action:
    action_id: str = "ENTRY-001"
    aircraft_id: str = "REF-MR-01"
    mission_id: str = "MISSION-001"
    endpoint_id: str = "ROUTE-ENDPOINT-01"
    action_type: str = "CORRIDOR_ENTRY"
    route_id: str = "CORRIDOR-01"
    authority_epoch: int = 1
    gate_deadline_ms: int = 12000
    start_deadline_ms: int = 22000
    nav_max_age_ms: int = 100
    entry_min_cm: int = -500
    entry_max_cm: int = 500
    altitude_min_cm: int = 1800
    altitude_max_cm: int = 2200
    version: int = 1

    def __post_init__(self):
        for name, value in asdict(self).items():
            if name.endswith("_cm"):
                if type(value) is not int:
                    raise ValueError("INVALID_SPATIAL_INTEGER")
            elif name.endswith("_ms") or name in ("version", "authority_epoch"):
                if type(value) is not int or value <= 0:
                    raise ValueError("INVALID_INTEGER_FIELD")
            elif not isinstance(value, str) or not value or len(value) > 64:
                raise ValueError("INVALID_IDENTIFIER")
        if self.gate_deadline_ms >= self.start_deadline_ms:
            raise ValueError("INVALID_DEADLINE_ORDER")
        if not (self.entry_min_cm<self.entry_max_cm and self.altitude_min_cm<self.altitude_max_cm):
            raise ValueError("INVALID_SPATIAL_BOUNDS")

    def body(self):
        return asdict(self)


@dataclass(frozen=True)
class Conditions:
    now_ms: int
    sample_ms: int
    clock_error_ms: int
    authority_epoch: int
    context_digest: bytes
    nav_integrity: bool = True
    region_valid: bool = True


def check(action, current, *, gate=False):
    if any(type(x) is not int for x in (current.now_ms, current.sample_ms,
                                       current.clock_error_ms, current.authority_epoch)):
        raise Rejected("INVALID_CLOCK_SCHEMA")
    if current.clock_error_ms < 0 or current.sample_ms > current.now_ms + 2*current.clock_error_ms:
        raise Rejected("CLOCK_UNTRUSTED")
    expiry = action.gate_deadline_ms if gate else action.start_deadline_ms
    if current.now_ms - current.clock_error_ms < 0 or current.now_ms + current.clock_error_ms >= expiry:
        raise Rejected("DEADLINE_EXPIRED")
    age_upper = current.now_ms - current.sample_ms + 2*current.clock_error_ms
    if not 0 <= age_upper <= action.nav_max_age_ms or current.nav_integrity is not True:
        raise Rejected("NAVIGATION_INVALID")
    if (current.context_digest != digest(action.body()) or current.region_valid is not True
            or current.authority_epoch != action.authority_epoch):
        raise Rejected("CONTEXT_OR_AUTHORITY_CHANGED")


class Journal:
    def __init__(self, path, spec, *, create=False):
        path = Path(path)
        if create:
            with path.open("xb"):
                pass
        elif not path.is_file():
            raise Rejected("JOURNAL_MISSING")
        self.db = sqlite3.connect(path, timeout=2)
        self.db.execute("PRAGMA synchronous=FULL")
        try:
            if create:
                with self.db:
                    self.db.execute("CREATE TABLE state (id INTEGER PRIMARY KEY CHECK(id=1), spec BLOB, status TEXT, data BLOB)")
                    self.db.execute("INSERT INTO state VALUES(1,?,'READY',NULL)", (encode(spec),))
            row = self.db.execute("SELECT spec FROM state WHERE id=1").fetchone()
            if row is None or row[0] != encode(spec):
                raise Rejected("JOURNAL_CONFIGURATION_MISMATCH")
        except Exception:
            self.db.close()
            raise

    @property
    def state(self):
        return self.db.execute("SELECT status FROM state WHERE id=1").fetchone()[0]

    @property
    def data(self):
        return self.db.execute("SELECT data FROM state WHERE id=1").fetchone()[0]

    def set(self, status, data=None):
        self.db.execute("UPDATE state SET status=?, data=COALESCE(?,data) WHERE id=1", (status, data))

    def close(self):
        self.db.close()


class Supervisor(Journal):
    """Independent logical gate authority; endpoint reads it at effect time."""

    def __init__(self, path, *, create=False):
        super().__init__(path, {"role": "SUPERVISOR"}, create=create)
        if create:
            with self.db:
                self.set("HEALTHY", encode({"epoch": 0, "reason": "INITIAL"}))

    @property
    def epoch(self):
        return decode(self.data)["epoch"]

    def trip(self, reason):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            epoch = self.epoch + 1
            self.set("INHIBITED", encode({"epoch": epoch, "reason": reason}))

    def restore(self, checks_passed):
        if checks_passed is not True:
            raise Rejected("RECOVERY_CHECK_FAILED")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.set("HEALTHY", encode({"epoch": self.epoch + 1, "reason": "REVIEWED_RESTORE"}))

    def require(self, epoch):
        if self.state != "HEALTHY" or self.epoch != epoch:
            raise Rejected("SUPERVISOR_INHIBIT_OR_OLD_EPOCH")


def issue(action, issuer_key, n, rng, *, round_close_ms=250, clock_error_ms=2, service_ms=4):
    """Issue model material using rng; cryptographic randomness is assumed.

    Seeded NumPy labels support reproducibility, not secure deployment.
    """
    if type(n) is not int or not 1 <= n <= 4096:
        raise ValueError("INVALID_TICKET_SIZE")
    if (any(type(x) is not int for x in (round_close_ms,clock_error_ms,service_ms))
            or round_close_ms<=0 or clock_error_ms<0 or service_ms<0):
        raise ValueError("INVALID_TIMING_POLICY")
    bases, bits = new_material(rng, n)
    key = Ed25519PrivateKey.generate()
    body = {"version": 1, "token_id": secrets.token_hex(16), "profile": PROFILE,
            "action": action.body(), "n": n, "pair": ["A", "B"],
            "timing": {"close_ms":round_close_ms,"skew_ms":clock_error_ms,"service_ms":service_ms},
            "message_public": key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)}
    entitlement = sign(issuer_key, "ISSUE-v1", body)
    memory = [density(b, s) for b, s in zip(bases, bits)]
    return entitlement, memory, {"bases": bases, "bits": bits}, key


class TokenModule(Journal):
    def __init__(self, path, entitlement, memory, message_key, issuer_public, *, create=False):
        self.record = authenticate(entitlement, issuer_public, "ISSUE-v1")
        super().__init__(path, {"role": "MODULE", "entitlement": entitlement}, create=create)
        self.memory, self.message_key = memory, message_key
        if self.state == "LOCKED":
            with self.db:
                self.set("QUARANTINED")

    def consume(self, challenge, verifier_public, now_ms, rng, noise=Noise(), *, fault=None):
        b = authenticate(challenge, verifier_public, "CHALLENGE-v1")
        if (b["token_id"] != self.record["token_id"] or b["context"] != digest(self.record["action"])
                or b["verifier_id"] not in self.record["pair"] or len(b["bases"]) != self.record["n"]
                or b["close_ms"] != self.record["timing"]["close_ms"]):
            raise Rejected("LOCAL_CONTEXT_MISMATCH")
        if not b["issued_ms"] <= now_ms < b["close_ms"]:
            raise Rejected("CHALLENGE_EXPIRED")
        for c in b["bases"]:
            if type(c) is not int or c not in (0, 1):
                raise Rejected("INVALID_BASIS")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.state != "READY":
                raise Rejected("TOKEN_ALREADY_CONSUMED")
            self.set("LOCKED")
        if fault == "after_lock":
            raise RuntimeError("INJECTED_AFTER_LOCK")
        answers = []
        from .quantum import I, Z, STATES
        for rho, c in zip(self.memory, b["bases"], strict=True):
            if rng.random() < noise.erasure:
                answers.append(2)
                continue
            r = (1-noise.depolarizing)*rho + noise.depolarizing*I/2
            r = (1-noise.phase_flip)*r + noise.phase_flip*Z@r@Z
            p0 = float(STATES[c, 0] @ r @ STATES[c, 0])
            answers.append(int(rng.random() >= p0))
        body = {"token_id": self.record["token_id"], "profile": PROFILE,
                "context": b["context"], "challenge": digest(b),
                "verifier_id": b["verifier_id"], "answers": answers}
        raw = sign(self.message_key, "EVIDENCE-v1", body)
        with self.db:
            self.set("CONSUMED_UNCONFIRMED", raw)
        return raw


class Verifier(Journal):
    """Signed timing model with verifier-owned local timestamps.

    Each now_ms argument must be a reading of this verifier's trusted local
    clock. Holder-provided times do not instantiate the response-closure
    contract. A deployment adapter can read an injected local clock object.
    """

    def __init__(self, path, name, key, entitlement, private, issuer_public, rng,
                 *, close_ms=None, skew_ms=None, service_ms=None, create=False):
        self.record = authenticate(entitlement, issuer_public, "ISSUE-v1")
        policy=self.record["timing"]
        close_ms=policy["close_ms"] if close_ms is None else close_ms
        skew_ms=policy["skew_ms"] if skew_ms is None else skew_ms
        service_ms=policy["service_ms"] if service_ms is None else service_ms
        if {"close_ms":close_ms,"skew_ms":skew_ms,"service_ms":service_ms} != policy:
            raise Rejected("TIMING_POLICY_MISMATCH")
        if name not in self.record["pair"]:
            raise Rejected("VERIFIER_NOT_PROVISIONED")
        super().__init__(path, {"role": name, "entitlement": entitlement,
                               "close_ms": close_ms, "skew_ms": skew_ms,
                               "service_ms": service_ms}, create=create)
        self.name, self.key = name, key
        self.logic = TimedVerifier(private["bases"], private["bits"], rng, close_ms, skew_ms, service_ms)
        if create:
            with self.db:
                self.db.execute("CREATE TABLE round (id INTEGER PRIMARY KEY, challenge BLOB, receipt BLOB, valid INTEGER, verdict BLOB)")
                self.db.execute("INSERT INTO round VALUES(1,NULL,NULL,0,NULL)")

    def challenge(self, now_ms):
        if now_ms >= self.logic.close_ms:
            raise Rejected("CHALLENGE_WINDOW_CLOSED")
        old = self.db.execute("SELECT challenge FROM round WHERE id=1").fetchone()[0]
        if old is not None:
            return old
        body = {"token_id": self.record["token_id"], "context": digest(self.record["action"]),
                "profile": PROFILE, "verifier_id": self.name, "issued_ms": now_ms,
                "close_ms": self.logic.close_ms, "challenge_id": secrets.token_hex(16),
                "bases": self.logic.get_challenge(now_ms)}
        raw = sign(self.key, "CHALLENGE-v1", body)
        with self.db:
            self.db.execute("UPDATE round SET challenge=? WHERE id=1", (raw,))
        return raw

    def submit(self, receipt, now_ms):
        if now_ms >= self.logic.close_ms:
            return "WINDOW_CLOSED"
        row = self.db.execute("SELECT challenge,receipt FROM round WHERE id=1").fetchone()
        if row[0] is None:
            raise Rejected("CHALLENGE_UNKNOWN")
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        b = authenticate(receipt, Ed25519PublicKey.from_public_bytes(self.record["message_public"]), "EVIDENCE-v1")
        ch = authenticate(row[0], self.key.public_key(), "CHALLENGE-v1")
        valid = (b.get("challenge") == digest(ch) and b.get("token_id") == self.record["token_id"]
                 and b.get("context") == digest(self.record["action"])
                 and b.get("verifier_id") == self.name and b.get("profile") == PROFILE)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.db.execute("SELECT receipt FROM round WHERE id=1").fetchone()[0]
            if old is None:
                self.db.execute("UPDATE round SET receipt=?,valid=? WHERE id=1", (receipt, int(valid)))
        return "PENDING"  # No preparation-secret-dependent output before release.

    def poll(self, now_ms):
        if now_ms < self.logic.release_ms:
            return "PENDING"
        row = self.db.execute("SELECT challenge,receipt,valid,verdict FROM round WHERE id=1").fetchone()
        if row[3] is not None:
            return row[3]
        if row[0] is not None and row[1] is not None and row[2]:
            ch = authenticate(row[0], self.key.public_key(), "CHALLENGE-v1")
            body = decode(row[1])[0]
            self.logic.challenge, self.logic.answers, self.logic.attempted = ch["bases"], body.get("answers", []), True
        verdict = self.logic.poll(now_ms)
        body = {"version": 1, "decision": verdict, "verifier_id": self.name,
                "receipt_id": digest(row[1]) if row[1] is not None else b"",
                "token_id": self.record["token_id"], "context": digest(self.record["action"]),
                "issued_ms": now_ms, "expires_ms": self.record["action"]["start_deadline_ms"]}
        raw = sign(self.key, "VERDICT-v1", body)
        with self.db:
            self.db.execute("UPDATE round SET verdict=? WHERE id=1", (raw,))
        return raw


class Gateway(Journal):
    def __init__(self, path, action, key, verifier_keys, supervisor, *, create=False):
        super().__init__(path, {"role": "GATEWAY", "action": action.body()}, create=create)
        self.action, self.key, self.verifier_keys, self.supervisor = action, key, verifier_keys, supervisor

    def dispatch(self, receipt, verdict, current):
        if self.state in ("CANCELLED", "EXPIRED"):
            raise Rejected("ACTION_CLOSED")
        check(self.action, current, gate=True)
        # Check HEALTHY now; the endpoint binds the permit's recorded gate_epoch.
        self.supervisor.require(self.supervisor.epoch)
        evidence = decode(receipt)[0]
        name = evidence["verifier_id"]
        if name not in self.verifier_keys:
            raise Rejected("VERIFIER_UNAUTHORIZED")
        v = authenticate(verdict, self.verifier_keys[name], "VERDICT-v1")
        if (type(v.get("version")) is not int or v["version"] != 1 or v.get("decision") != "ACCEPT"
                or v.get("receipt_id") != digest(receipt) or v.get("verifier_id") != name
                or v.get("context") != digest(self.action.body()) or evidence.get("context") != v["context"]
                or v.get("token_id") != evidence.get("token_id")
                or current.now_ms-current.clock_error_ms < v["issued_ms"]
                or current.now_ms+current.clock_error_ms >= v["expires_ms"]):
            raise Rejected("MATCHING_ACCEPT_REQUIRED")
        body = {"version": 1, "action": self.action.body(), "receipt_id": digest(receipt),
                "token_id": v["token_id"], "gate_epoch": self.supervisor.epoch}
        raw = sign(self.key, "ACTION-PERMIT-v1", body)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.state == "DISPATCHED":
                if raw != self.data:
                    raise Rejected("ACTION_BINDING_CONFLICT")
                return self.data
            if self.state != "READY":
                raise Rejected("ACTION_CLOSED")
            self.set("DISPATCHED", raw)
        return raw

    def cancel(self):
        with self.db:
            self.set("CANCELLED")
        return sign(self.key, "ACTION-CANCEL-v1", self.action.body())


class Endpoint(Journal):
    def __init__(self, path, action, gateway_public, supervisor, status_key, *, create=False, recover=False):
        super().__init__(path, {"role": "ENDPOINT", "action": action.body()}, create=create)
        self.action, self.gateway_public, self.supervisor, self.status_key = action, gateway_public, supervisor, status_key
        if recover and self.state == "STARTING":
            with self.db:
                self.set("EXECUTION_UNKNOWN")

    def receive(self, permit, current):
        b = authenticate(permit, self.gateway_public, "ACTION-PERMIT-v1")
        if (type(b.get("version")) is not int or b["version"] != 1
                or encode(b.get("action")) != encode(self.action.body())):
            raise Rejected("PERMIT_BINDING_MISMATCH")
        if self.data is not None and self.data != permit:
            raise Rejected("ACTION_BINDING_CONFLICT")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.state != "READY":
                return self.state
            check(self.action, current)
            self.supervisor.require(b["gate_epoch"])
            self.set("RECEIVED", permit)
        return self.state

    def start(self, conditions, actuator, *, fault=None, before_effect=None):
        """conditions is a fresh-reading callback, including at effect time."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.state != "RECEIVED":
                return self.state
            check(self.action, conditions())
            b = authenticate(self.data, self.gateway_public, "ACTION-PERMIT-v1")
            self.supervisor.require(b["gate_epoch"])
            self.set("STARTING")
        if fault == "before_effect":
            raise RuntimeError("INJECTED_BEFORE_EFFECT")
        if before_effect:
            before_effect()
        try:
            # Linearize inhibit versus the simulated start command. This is a
            # short critical section, not a transaction with the later effect log.
            with self.supervisor.db:
                self.supervisor.db.execute("BEGIN IMMEDIATE")
                check(self.action, conditions())
                self.supervisor.require(b["gate_epoch"])
                actuator.start(self.action.action_id)
        except Rejected:
            with self.db:
                self.set("INHIBITED_BEFORE_EFFECT")
            raise
        if fault == "after_effect":
            raise RuntimeError("INJECTED_AFTER_EFFECT")
        with self.db:
            self.set("STARTED")
        return self.state

    def cancel(self, raw):
        if encode(authenticate(raw, self.gateway_public, "ACTION-CANCEL-v1")) != encode(self.action.body()):
            raise Rejected("CANCEL_BINDING_MISMATCH")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.state in ("STARTING", "STARTED"):
                return "TOO_LATE"
            if self.state == "EXECUTION_UNKNOWN":
                return "EXECUTION_UNKNOWN"
            self.set("CANCELLED")
        return self.state

    def query(self, request, gateway_public):
        q = authenticate(request, gateway_public, "STATUS-QUERY-v1")
        if q.get("action_id") != self.action.action_id or not isinstance(q.get("nonce"), bytes) or len(q["nonce"]) != 16:
            raise Rejected("QUERY_BINDING_MISMATCH")
        return sign(self.status_key, "STATUS-RESPONSE-v1",
                    {"action_id": self.action.action_id, "nonce": q["nonce"], "status": self.state,
                     "source": "DURABLE_CONTROLLER_JOURNAL", "physical_completion_confirmed": False})


class Actuator:
    """Independent simulated physical-effect observer, never a recovery oracle."""

    def __init__(self):
        self.starts = []

    def start(self, action_id):
        self.starts.append(action_id)
