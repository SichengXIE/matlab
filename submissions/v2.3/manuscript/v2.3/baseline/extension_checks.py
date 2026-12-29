"""Independent model checks for loading, nominal motion and provider counts.
光学装载、名义运动与服务域数量的独立模型核算。
"""
from fractions import Fraction
from itertools import product
from math import ceil, exp, inf, log, sqrt

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from scipy.stats import binom

# Downstream lags in ms. None represents a dropped delivery.
LAGS = (100, 3200, 4700, 6700, 8700, 10200, 11650, 11700, 11750,
        12700, 14700, 16200, 20200, 22200, None)
FLIGHTS = list(product(range(6, 12), (0, 50, 96), (1, 1.5, 2, 3)))
TOTAL = len(FLIGHTS) * len(LAGS)
SERVICE = .95 * .98**5 * .999**64


def loading():
    """Average over all accepted loads. Cross-check by conditioning on errors."""
    n, minimum, survival, loss, error = 3072, 2317, .776, .02, .015
    m = np.arange(minimum, n + 1)
    weights = binom.pmf(m, n, survival)
    j = np.arange(67)[:, None]
    passed = (binom.pmf(j, m, loss) * binom.cdf(51, m-j, error)).sum(axis=0)
    i = np.arange(52)[:, None]
    p = (1-loss)*error
    reverse = (binom.pmf(i, m, p) * binom.cdf(66, m-i, loss/(1-p))).sum(axis=0)
    np.testing.assert_allclose(passed, reverse, rtol=0, atol=1e-12)
    assert np.all(np.diff(passed) <= 1e-12)
    ready = binom.sf(minimum-1, n, survival)
    assert abs(weights.sum()-ready) < 1e-12
    total = weights @ passed
    print("ready, at minimum, conditional, overall, endpoint product",
          *(f"{x:.10f}" for x in (ready, passed[0], total/ready, total, ready*passed[0])))


def binary_trip_ms(v, a):
    # Exact rational trip. No navigation age remains under nominal motion.
    theta = Fraction(103, v) - Fraction(v, 2)/Fraction(a) - Fraction(204, 1000)
    return 50 * max(0, ceil(20*theta))


def binary(v, age, a, issued, lag):
    trip = binary_trip_ms(v, a)
    if lag is None or issued+2 >= 12000:
        return False
    return issued+lag < trip and 120/v+.002 < 22


def governor(v, age, a, issued, lag, floor):
    """Continuous, ideal tracking. A zero floor denotes the limiting policy."""
    if lag is None or issued+2 >= 12000:
        return False
    arrival = (issued+lag)/1000
    c, tau = 17+.005*a, .204
    hit = (120-c)/v - tau - v/(2*a)
    if arrival <= hit:
        return 120/v+.002 < 22
    budget = tau*log(v/floor)+(v-floor)/a if floor else inf
    if arrival-hit >= budget:
        return False
    # Solve for log(v/speed), which remains well conditioned near hover.
    elapsed = arrival-hit
    z = brentq(lambda x: tau*x+v*(1-exp(-x))/a-elapsed, 0, elapsed/tau)
    speed = v*exp(-z)
    d = c+tau*speed+speed**2/(2*a)
    # Even the delayed, unbiased sample gives a nonnegative conservative reserve.
    t0 = max(0., elapsed-age/1000)
    q = brentq(lambda x: tau*x+v*(1-exp(-x))/a-t0, 0, t0/tau) if t0 else 0.
    u = v*exp(-q)
    delayed = c+tau*u+u*u/(2*a)+v*max(0., age/1000-elapsed)
    assert delayed >= d+speed*age/1000-1e-9
    assert delayed <= d+speed*age/1000+.5*a*(age/1000)**2+1e-9
    # Accelerate at 2 m/s^2 and then cruise.
    final = min(v, sqrt(speed*speed+4*d))
    accel_time = (final-speed)/2
    transit = accel_time+max(0., d-(final**2-speed**2)/4)/final
    assert transit > .1 and 4+.15*final-.092*(final-.2) <= 5
    return arrival+transit+.002 < 22


def independent(v, a, floor, issued):
    """Integrate clearance and speed separately and test distance by the deadline."""
    c = 17+.005*a
    hit = (120-c-.204*v-v*v/(2*a))/v
    start = 120-v*hit
    t = solve_ivp(lambda _, y: [-y[1], -y[1]/(.204+y[1]/a)],
                  (hit, 23), (start, v), dense_output=True, method="DOP853",
                  rtol=1e-12, atol=1e-13)
    assert t.success
    for lag in LAGS:
        if lag is None:
            yield False
            continue
        td = (issued+lag)/1000
        if td <= hit:
            d, u = 120-v*td, v
        else:
            d, u = t.sol(td)
            assert abs(d-c-.204*u-u*u/(2*a)) < 1e-8
        left = 21.998-td
        acc = min(max(left, 0), (v-u)/2)
        covered = u*acc+acc**2+v*(left-acc)
        yield bool((floor == 0 or u > floor) and covered > d)


def main():
    loading()
    for floor in (None, 5, 2, 0):
        cases = []
        for issued in (300, 360, 420):
            outcomes = []
            for v, age, a in FLIGHTS:
                if floor is None:
                    row = [binary(v, age, a, issued, lag) for lag in LAGS]
                else:
                    row = [governor(v, age, a, issued, lag, floor) for lag in LAGS]
                    if age == 0:
                        assert row == list(independent(v, a, floor, issued))
                outcomes.extend(row)
            cases.append(np.array(outcomes))
        first, middle, last = cases
        assert not np.any(last & ~middle) and not np.any(middle & ~first)
        # The common physical eligibility event changes with the waiting rule.
        eligible = first.mean()
        classical = (eligible + min(eligible, .01))/2
        lower = SERVICE * last.mean()
        if floor is None:
            assert (first.sum(), last.sum()) == (417, 414)
            reference = first
        print("policy", floor, "earliest/latest", first.sum(), last.sum(),
              "gain/loss", (first & ~reference).sum(), (reference & ~first).sum(),
              "entry bracket (%)", *(f"{100*SERVICE*x.sum()/TOTAL:.6f}" for x in (last, first)))
        print("matched isolation ceiling (%) and separation (pp)",
              f"{100*classical:.6f}", f"{100*(lower-classical):.6f}")
    for m in (2, 3, 4, 5, 8):
        extra = (m-1)*.01
        print("providers", m, "service/entry ceilings (%)",
              f"{100*(1+extra)/m:.6f}", f"{100*(417/TOTAL+extra)/m:.6f}")


if __name__ == "__main__":
    main()
