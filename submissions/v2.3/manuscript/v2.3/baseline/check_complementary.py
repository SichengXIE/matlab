"""BB84 resource certificates and honest admission / BB84 资源证书与诚实准入。
Python 3.12 + NumPy. Run check_paced_approach.py first to audit the flight grid.
先运行同目录的 check_paced_approach.py 核对飞行网格。无硬件操作。
"""
from decimal import Decimal as D, getcontext
from math import comb
import numpy as np

getcontext().prec = 70
if not __debug__:
    raise RuntimeError("Enable assertions / 请启用断言")
C = (1 + 1 / D(2).sqrt()) / 2
B = (1 + C) / 2
EPS = D("0.01")
LOSS = D("0.001")
S = D("0.95") * D("0.98")**5
G = D(864) / D(1080)
CEILING = (G + EPS) / 2
LAGS = (100, 3200, 4700, 6700, 8700, 10200, 11650, 11700, 11750,
        12700, 14700, 16200, 20200, 22200, 100000)
PROFILES = [("iid",64,0), ("iid",61,0), ("iid",65,1), ("iid",69,1),
            ("pair",30,0), ("pair",31,0),
            ("pair",32,0), ("pair",32,1), ("pair",33,1), ("pair",34,2), ("pair",35,2)]


def certificate(kind,n,h):
    # Condition on the challenge distance. No independence of reported masks.
    # 先固定挑战距离。报告的擦除集合无需独立。
    if kind == "pair":
        return C**max(n-2*h,0)
    assert kind == "iid"
    result = sum(D(comb(n,d))*C**max(d-2*h,0) for d in range(n+1))/D(2)**n
    if h == 0:
        assert abs(result - B**n) < D("1e-60")
    return result


def honest(n,h):
    # Matched-bit errors are zero. Count every erasure.
    # 匹配基误码为零，所有擦除均计数。
    return sum(D(comb(n,j))*LOSS**j*(1-LOSS)**(n-j) for j in range(h+1))


def rounding(x):
    return f"{100*x:.8f}"


def check_single_site():
    # Verify the positive operators for the nine possible report pairs.
    # 核对单位置的九种报告对及其正算子界。
    identity = np.eye(2)
    bases = (identity, np.array([[1.,1.],[1.,-1.]])/np.sqrt(2))
    for b in (0,1):
        for x in (0,1,None):
            for y in (0,1,None):
                w = np.zeros((2,2))
                for basis,answer in ((b,x),(1-b,y)):
                    w += identity/4 if answer is None else np.outer(
                        bases[basis][answer],bases[basis][answer])/4
                limit = .5 if None in (x,y) else float(C)/2
                assert np.linalg.eigvalsh(w)[-1] <= limit+1e-14
                assert np.linalg.eigvalsh(w)[0] > -1e-14


def report():
    check_single_site()
    print("epsilon=1%; loss=0.1%; zero bit error; all rates in %, gaps in pp")
    print("rule n h dual_upper honest_pass binary_lower paced_lower paced_gap")
    for kind,n,h in PROFILES:
        bound = certificate(kind,n,h)
        assert bound <= EPS and 3*60+8+.02*n+2<250
        p = honest(n,h)
        if h == 1:
            assert abs(p-((1-LOSS)**n+n*LOSS*(1-LOSS)**(n-1)))<D("1e-60")
        print(kind,n,h,*(rounding(x) for x in (bound,p,S*p*414/1080,S*p*G,S*p*G-CEILING)))
    for h in (0,1,2):
        for budget in (EPS,B**64):
            sizes = [next(n for n in range(1,100) if certificate(k,n,h)<=budget)
                     for k in ("iid","pair")]
            print("h",h,"target",rounding(budget),"first certified iid/pair",*sizes)
    print("H=1 paced cap, max formula gap",rounding(S*G),rounding(S*G-CEILING))
    print("paired33 h=1 readiness needed to match iid64",
          rounding( honest(64,0)/honest(33,1) ))


def replay():
    # Same honest random streams as numerical_replay.py. Pair profiles by
    # one shared inverse-CDF uniform. The assumed product-model pass
    # probability is an input. This is not an experimental security test.
    # 同一分位数配对各配置，诚实通过率来自模型。只检验诚实服务链。
    totals = np.zeros((len(PROFILES),2,2), dtype=int)
    probabilities = [float(honest(n,h)) for _,n,h in PROFILES]
    for r in range(20):
        def rng(tag):
            return np.random.default_rng(np.random.SeedSequence([1729,r,tag]))
        ntrial = 10000
        rs = rng(154)
        dims = (2,ntrial)
        up,down = rs.uniform(10,60,(2,*dims))
        rs.uniform(0,300,ntrial)  # stream alignment / 保持随机流次序
        edge = rs.random(dims)<.95
        links = rs.random((4,*dims))<.98
        clock = rs.uniform(-2,2,dims)
        release = 258-clock+rs.uniform(0,10,dims)
        dispatch = rs.random(dims)<.98
        post = down+rs.uniform(1,5,dims)+rs.uniform(20,80,dims)+rs.uniform(1,5,dims)
        issue = np.maximum(300,np.ceil(release+post))
        assert issue.max()<=420 and (2*up+down+8+clock+.02*max(p[1] for p in PROFILES)).max()<250
        rf = rng(204)
        rf.integers(72,size=ntrial)  # eligibility is identical for all 72 flight cells
        lag = np.array(LAGS)[rf.integers(15,size=ntrial)]
        timely = np.ceil((issue+lag)/50)*50 <= 17000
        assert np.all(timely==(lag<=16200))
        u = rng(7).random(ntrial)
        for idx,p in enumerate(probabilities):
            live = edge & links.all(axis=0) & dispatch & (u < p)
            totals[idx,0] += live.sum(axis=1)
            totals[idx,1] += (live & timely).sum(axis=1)
    assert totals[0].tolist()==[[160908,161254],[128730,129049]]
    print("200000 missions per domain / 每域 20 万次，rule n h starts_A starts_B entries_A entries_B lower_sample_%")
    for profile,(starts,entries) in zip(PROFILES,totals):
        print(*profile,*starts,*entries,f"{entries.min()/2000:.4f}")


if __name__ == "__main__":
    report()
    replay()
