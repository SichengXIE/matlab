"""Finite-speed waiting under the S12 scalar model / S12 标量模型中的正速等待.
Requires NumPy. Cross-checks extension_checks.py when present. No hardware I/O.
需要 NumPy。若存在原脚本则交叉核对输入。仅核算运动和准入率，不连接硬件。
"""
from fractions import Fraction as F
from math import ceil, floor, sqrt
from itertools import product
import numpy as np
from pathlib import Path

STEP = F(1, 20)
H, W = 17, 3
LIMIT = F(21998, 1000)
LAGS = (100, 3200, 4700, 6700, 8700, 10200, 11650, 11700, 11750,
        12700, 14700, 16200, 20200, 22200, None)
FLIGHTS = list(product(range(6,12), (0,50,96), (1,1.5,2,3)))
if not __debug__:
    raise RuntimeError("Run with assertions enabled")
assert len(FLIGHTS) * len(LAGS) == 1080

def binary_trip_ms(v,a):
    return 50*ceil(20*(F(103,v)-F(v,2)/F(a)-F(204,1000)))


if Path(__file__).with_name("extension_checks.py").exists():
    import extension_checks as base
    assert base.FLIGHTS == FLIGHTS and base.LAGS == LAGS
    assert all(base.binary_trip_ms(v,a)==binary_trip_ms(v,a) for v,_,a in FLIGHTS)
    assert abs(base.SERVICE-.95*.98**5*.999**64)<1e-14


def switch(v, target=25):
    # Planned slowing at 1 m/s^2. Round toward earlier slowing.
    # 计划减速率为每秒 1 m/s，切换时刻向前取整。
    z = F(120-target-W*H, v-W) - F(v-W, 2)
    return floor(z / STEP) * STEP


def state(v, b, t):
    # Closed form, extended to t<0 by the incoming cruise.
    # 负时间延拓入场前的匀速段。
    r = min(max(t-b, 0), v-W)
    return 120-v*t+F(r*r, 2)+(v-W)*max(0, t-b-(v-W)), v-r


def crossing(d, u, cap):
    ve = min(cap, sqrt(u*u+4*d))
    return (ve-u)/2 + max(0., d-(ve*ve-u*u)/4)/ve


def advance_check(d, u, cap, duration):
    # Alternative deadline test via maximum distance / 用可达路程独立校验。
    acc = min(duration, F(cap-u, 2))
    return u*acc+acc**2+cap*(duration-acc) > d


def check_plan(target):
    margins, at_h, rows = [], [], []
    for v in range(6, 12):
        b = switch(v, target)
        assert 0 < b and b+v-W <= H-F(1, 10)
        d, u = state(v, b, H)
        assert target <= d < target+STEP*(v-W) and u == W
        # M >= d(t-.1)-19-.4*v(t-.1)-v(t-.1)^2/2, all valid ages.
        # 含定位误差的全龄余量下界，最小值在减速起点或末段取得。
        m1 = 120-v*b-19-F(2, 5)*v-F(v*v, 2)
        m2 = d-19-F(3, 10)*W-F(W*W, 2)
        assert min(m1, m2) > 0
        assert advance_check(d, u, v, LIMIT-H)
        assert d-W*F(7,2) < 15+W*F(15,100)+F(W*W,6)
        margins.extend([m1,m2])
        at_h.append(d)
        rows.append((v,float(b),float(b+v-W),float(d),float(m1),float(m2)))
    return min(margins),max(at_h),rows


def audit():
    m, dmax, plans = check_plan(25)
    # Target range and sensitivity / 参考距离扫描与灵敏度。
    for k in range(490,531):
        margin, largest, _ = check_plan(F(k,20))
        assert margin >= F(1,10)
        assert H+F(3,2)+(largest-F(27,4))/6 < LIMIT
    print("41 targets in [24.50,26.50] m passed")
    for row in plans:
        print("v, switch, coast, d17, margins", *row)
    # Independent recurrence at 50 ms. Compare with formulas exactly.
    # 用独立的离散积分逐点比较。
    for v in range(6,12):
        b = switch(v)
        d,u = F(120), F(v)
        for j in range(441):
            t = j*STEP
            assert (d,u) == state(v,b,t)
            k = -1 if t >= b and u > W else 0
            d,u = d-u*STEP-k*STEP**2/2, u+k*STEP
    trips, clearance, latest = [], [], []
    for v, age, brake in FLIGHTS:
        b, age, brake = switch(v), F(age,1000), F(brake)
        # Original guard, treating a positive position error as closer.
        # 原监控器，正定位偏差表示测得位置更靠近边界。
        first = {}
        for j in range(441):
            t = j*STEP
            d,u = state(v,b,t)
            ds,_ = state(v,b,t-age)
            _,vu = state(v,b,t-F(1,10))
            margin = ds-17-vu*(age+F(204,1000))-vu**2/(2*brake)
            if t<=H:
                assert margin-2 >= m
                assert d-u*F(1,5)-u*u/(2*brake) >= 15
            for bias in (-2,0,2):
                if bias not in first and margin-bias<=0:
                    first[bias] = t
                    stop = d-u*F(15,100)-u*u/(2*brake)
                    assert stop >= 15
                    clearance.append(stop)
            if len(first)==3:
                break
        assert len(first)==3 and H<min(first.values())<=max(first.values())<F(41,2)
        trips.extend(first.values())
        # Earlier permits may be used at the next tick. An extra 150 ms
        # of planned motion is checked separately as a timing sensitivity.
        # 延后一个采样周期受理，另核对继续原轨迹 150 ms 的敏感性。
        for tick in range(8,341):
            t = tick*STEP
            d,u = state(v,b,t)
            assert advance_check(d,u,v,LIMIT-t)
            assert float(t)+crossing(d,u,v) < float(LIMIT)
            ve = min(v,sqrt(u*u+4*d))
            assert 6 <= ve <= 11 and 4+.15*ve-.092*(ve-.2)<5
        for lag in LAGS[:-3]:
            t = ceil(F(420+lag,50))*STEP
            assert t+F(15,100)<=H
            d,u = state(v,b,t)
            latest.append(float(t)+crossing(d,u,v))
    # Integer-ms issue exhaustive, eligibility by independently checked ticks.
    # 穷举 121 个签发时刻，每个时刻 1080 个工况。
    for issued in range(300,421):
        assert issued+2 < 12000
        ticks=[ceil(F(issued+l,50))*STEP if l is not None else None for l in LAGS]
        assert all(F(2,5)<=t<=H for t in ticks[:12])
        assert all(t is None or t>max(trips) for t in ticks[12:])
        assert sum(t is not None and t<=H for t in ticks)*len(FLIGHTS)==864
    print('min margin bound, max d17',float(m),float(dmax))
    print('trip range, min terminal clearance',float(min(trips)),float(max(trips)),float(min(clearance)))
    print('latest entry at 420 ms issue, next tick',max(latest))
    print('eligible per issue time 300..420 ms: 864/1080')
    p = F(95,100)*F(98,100)**5*F(999,1000)**64
    for name,n0,n1 in [('binary',417,414),('slow2',687,684),('paced3',864,864)]:
        lower,upper = p*n1/1080,(F(n0,1080)+F(1,100))/2
        print(name,'lower %, ceiling %, gap pp',*(f'{float(x*100):.9f}' for x in (lower,upper,lower-upper)))
    g=F(4,5)
    print('conditional gap pp (exogenous delivery)',float(100*g*(p-F(101,200))))
    # Necessary timing condition for every recoverable path in the stated class.
    # 在文中的运动学边界下，最迟三个结果无法完成准入。
    assert F(5,2)*F(155,100)**2 < 15
    print('matched no-release expected %, policy gap pp',
          100*.95*.98**5*.4,100*(float(p)*.8-.95*.98**5*.4))
    return plans

def paired_replay():
    # Preserve the original draws for honest service and flight trials.
    # 复用论文诚实服务与飞行抽样，两个服务商按配对任务分别统计。
    totals = np.zeros((2,5),dtype=int)
    for r in range(20):
        n=10000
        def rng(stream):
            return np.random.default_rng(np.random.SeedSequence([1729,r,stream]))
        rs=rng(154)
        up,down=rs.uniform(10,60,(2,n)),rs.uniform(10,60,(2,n))
        rs.uniform(0,300,n)  # stream alignment / 保持随机流对齐
        edge=rs.random((2,n))<.95
        links=rs.random((4,2,n))<.98
        clock=rs.uniform(-2,2,(2,n))
        release=258-clock+rs.uniform(0,10,(2,n))
        dispatch=rs.random((2,n))<.98
        post=down+rs.uniform(1,5,(2,n))+rs.uniform(20,80,(2,n))+rs.uniform(1,5,(2,n))
        rf=rng(204)
        cell=rf.integers(72,size=n)
        lag=np.array([*LAGS[:-1],100000])[rf.integers(15,size=n)]
        issue=np.maximum(300,np.ceil(release+post))
        assert np.max(issue)<=420 and np.all(2*up+down+8+clock+.02*64<250)
        common=edge & links.all(axis=0) & dispatch
        token=common & (rng(7).random(n)<.999**64)
        binary=np.array([binary_trip_ms(v,a) for v,_,a in FLIGHTS])[cell]
        timely=issue+lag<binary
        paced=np.ceil((issue+lag)/50)*50<=17000
        assert np.all(paced==(lag<=16200))
        assert not np.any(timely & ~paced)
        for j,z in enumerate([token,token&timely,token&paced,common&timely,common&paced]):
            totals[:,j]+=z.sum(axis=1)
    assert totals[:,:2].tolist()==[[160908,62308],[161254,62335]]
    assert totals[:,3].tolist()==[66466,66502]
    for i,row in enumerate(totals):
        print("AB"[i],"starts, binary, paced, immediate classical binary, immediate classical paced",*row)
    print("min sampled %, random priority no-release %",min(totals[:,2])/2000,min(totals[:,4])/4000)


if __name__ == "__main__":
    audit()
    paired_replay()
