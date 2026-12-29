"""BB84 classical tickets: Born probabilities and a timed no-feedback model."""

from dataclasses import dataclass
import math
from statistics import NormalDist
import numpy as np

PROFILE = "BB84-TIMED-CLASSICAL-RESEARCH-v1"
I = np.eye(2)
Z = np.diag([1.0, -1.0])
H = np.array([[1., 1.], [1., -1.]]) / np.sqrt(2)
STATES = {(b, s): np.linalg.matrix_power(H, b)[:, s] for b in range(2) for s in range(2)}


@dataclass(frozen=True)
class Noise:
    depolarizing: float = 0.0
    phase_flip: float = 0.0
    erasure: float = 0.0

    def __post_init__(self):
        if any(not np.isfinite(x) or not 0 <= x <= 1 for x in self.__dict__.values()):
            raise ValueError("noise probabilities must lie in [0,1]")


def density(basis, bit, noise=Noise()):
    v = STATES[basis, bit]
    rho = (1 - noise.depolarizing) * np.outer(v, v) + noise.depolarizing * I / 2
    return (1 - noise.phase_flip) * rho + noise.phase_flip * Z @ rho @ Z


def honest_single(noise=Noise()):
    success = 0.0
    for b in range(2):
        for s in range(2):
            rho = density(b, s, noise)
            for c in range(2):
                for outcome in range(2):
                    prob = float(STATES[c, outcome] @ rho @ STATES[c, outcome])
                    success += prob * (c != b or outcome == s) / 8
    return (1 - noise.erasure) * success


def literature_bound(n):
    if type(n) is not int or n < 1:
        raise ValueError("n must be a positive integer")
    return float((.75 + np.sqrt(2) / 8) ** n)


def threshold_coherent_bound(n, k):
    """Finite-size coherent-attack upper bound for k-error-tolerant BB84 tokens.

    For two independent verifiers each accepting responses with at most k failed
    positions out of n, lifting the 1-qubit Chernoff-weighted SDP dual witness
    across tensor powers yields B_{n,k} = exp(-n * D_KL(1 - 2k/n || p*)), where
    p* = 3/4 + sqrt(2)/8, whenever 1 - 2k/n > p*.
    """
    if type(n) is not int or n < 1 or type(k) is not int or k < 0 or k > n:
        raise ValueError("invalid (n, k)")
    p_star = 0.75 + math.sqrt(2) / 8
    if k == 0:
        return float(p_star ** n)
    q = 1.0 - 2.0 * k / n
    if q <= p_star:
        return 1.0
    d_kl = q * math.log(q / p_star) + (1.0 - q) * math.log((1.0 - q) / (1.0 - p_star))
    return float(math.exp(-n * d_kl))


def accepts_threshold(bases, bits, challenge, answers, max_errors=0):
    """Noise-tolerant classical-verification predicate allowing <= max_errors failures.

    Heralded erasures (values outside {0, 1}) are counted as failed positions.
    """
    if any(not isinstance(v, (list, tuple)) for v in (bases, bits, challenge, answers)):
        return False
    if len({len(bases), len(bits), len(challenge), len(answers)}) != 1 or not bases:
        return False
    if any(type(x) is not int or x not in (0, 1) for v in (bases, bits, challenge) for x in v):
        return False
    if type(max_errors) is not int or max_errors < 0:
        return False
    errors = sum(
        1 for b, s, c, a in zip(bases, bits, challenge, answers)
        if type(a) is not int or a not in (0, 1) or (c == b and a != s)
    )
    return errors <= max_errors


def single_attack(strategy, noise=Noise()):
    """q[i,j] from explicit measurements; not filled from a security bound."""
    q = np.zeros((2, 2))
    breidbart = np.array([[np.cos(np.pi/8), -np.sin(np.pi/8)],
                         [np.sin(np.pi/8), np.cos(np.pi/8)]])
    for b in range(2):
        for s in range(2):
            rho = density(b, s, noise)
            for ca in range(2):
                for cb in range(2):
                    if strategy == "JOINT_INPUT_REFERENCE":
                        basis = np.linalg.matrix_power(H, ca) if ca == cb else breidbart
                        outcomes = [(r, r, float(basis[:, r] @ rho @ basis[:, r])) for r in range(2)]
                    elif strategy == "FORWARD_REPLACE":
                        outcomes = [(a, z, float(STATES[ca, a] @ rho @ STATES[ca, a]) / 2)
                                    for a in range(2) for z in range(2)]
                    elif strategy in ("Z_MEASURE_PREPARE", "BREIDBART_MEASURE_PREPARE"):
                        basis = I if strategy == "Z_MEASURE_PREPARE" else breidbart
                        outcomes = []
                        for r in range(2):
                            v = basis[:, r]
                            pr = float(v @ rho @ v)
                            for a in range(2):
                                for z in range(2):
                                    outcomes.append((a, z, pr * float(STATES[ca, a] @ v)**2
                                                     * float(STATES[cb, z] @ v)**2))
                    else:
                        raise ValueError("unknown attack")
                    for a, z, prob in outcomes:
                        ok_a, ok_b = int(ca != b or a == s), int(cb != b or z == s)
                        q[ok_a, ok_b] += prob / 16
    q *= 1 - noise.erasure
    q[0, 0] += noise.erasure  # Explicit strategy aborts both branches on erased input.
    return q


def ticket_attack(strategy, n, noise=Noise()):
    if type(n) is not int or n < 1:
        raise ValueError("invalid ticket length")
    q = single_attack(strategy, noise)
    pa, pb, joint = q[1, :].sum()**n, q[:, 1].sum()**n, q[1, 1]**n
    out = np.array([[1-pa-pb+joint, pb-joint], [pa-joint, joint]])
    if out.min() < -1e-12 or abs(out.sum()-1) > 1e-12:
        raise ValueError("invalid joint law")
    return np.maximum(out, 0)


def interval(successes, total):
    if total == 0:
        return None
    if not 0 <= successes <= total:
        raise ValueError("invalid binomial counts")
    z, p = NormalDist().inv_cdf(.975), successes/total
    denominator = 1+z*z/total
    center = (p+z*z/(2*total))/denominator
    radius = z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/denominator
    return [max(0.,center-radius),min(1.,center+radius)]


def zero_upper(total):
    return -math.expm1(math.log(.05)/total)


def new_material(rng, n):
    """Sample reproducible model labels; rng is not a cryptographic source."""
    return rng.integers(0, 2, n).tolist(), rng.integers(0, 2, n).tolist()


def honest_measure(bases, bits, challenge, rng, noise=Noise()):
    answers = []
    for b, s, c in zip(bases, bits, challenge, strict=True):
        if rng.random() < noise.erasure:
            answers.append(2)
            continue
        p0 = float(STATES[c, 0] @ density(b, s, noise) @ STATES[c, 0])
        answers.append(int(rng.random() >= p0))
    return answers


def accepts(bases, bits, challenge, answers):
    if any(not isinstance(v,(list,tuple)) for v in (bases,bits,challenge,answers)):
        return False
    if len({len(bases), len(bits), len(challenge), len(answers)}) != 1 or not bases:
        return False
    if any(type(x) is not int or x not in (0, 1) for v in (bases, bits, challenge) for x in v):
        return False
    if any(type(x) is not int or x not in (0, 1) for x in answers):
        return False
    return all(c != b or a == s for b, s, c, a in zip(bases, bits, challenge, answers))


class TimedVerifier:
    """Private predicate is not evaluated until all response windows have closed.

    The local clock has error in [-skew_ms,skew_ms]. All observable responses
    before release are PENDING. This is a model-level timing contract.
    Every local_now must be sampled from this verifier's own trusted local
    clock, not supplied by the holder. An adapter may inject a clock object.
    The injected NumPy rng is a simulation fixture; the security contract
    assumes independent uniform preparation labels and fresh challenges,
    unpredictable to the holder before their prescribed disclosure.
    """

    def __init__(self, bases, bits, rng, close_ms=250, skew_ms=2, service_ms=4):
        if (any(type(x) is not int for x in (close_ms,skew_ms,service_ms))
                or close_ms<=0 or skew_ms<0 or service_ms<0):
            raise ValueError("invalid timing policy")
        self.bases, self.bits, self.rng = list(bases), list(bits), rng
        self.close_ms, self.skew_ms, self.service_ms = close_ms, skew_ms, service_ms
        self.challenge = None
        self.answers = None
        self.attempted = False
        self.result = None
        self.predicate_calls = 0

    @property
    def release_ms(self):
        return self.close_ms + 2*self.skew_ms + self.service_ms

    def get_challenge(self, local_now):
        if local_now >= self.close_ms:
            raise ValueError("CHALLENGE_WINDOW_CLOSED")
        if self.challenge is None:
            self.challenge = self.rng.integers(0, 2, len(self.bases)).tolist()
        return list(self.challenge)

    def submit(self, answers, local_now):
        if local_now >= self.close_ms:
            return "WINDOW_CLOSED"
        if self.challenge is None:
            return "NO_CHALLENGE"
        if not self.attempted:
            self.attempted = True
            self.answers = list(answers) if isinstance(answers,(list,tuple)) else answers
        return "PENDING"

    def poll(self, local_now):
        if local_now < self.release_ms:
            return "PENDING"
        if self.result is None:
            self.predicate_calls += 1
            self.result = bool(self.attempted and accepts(self.bases, self.bits, self.challenge, self.answers))
        return "ACCEPT" if self.result else "REJECT"
