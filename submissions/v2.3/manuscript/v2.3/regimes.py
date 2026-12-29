"""Population calculations for the 120 m workload. All delay arguments are ms."""
from itertools import product
from math import factorial, prod, ceil
import numpy as np
from scipy.special import ndtr, ndtri
from scipy.stats import binom, irwinhall
from timeline import AAG, BUS, CLOCK, GATE

R = (1 - 2**-.5)/2
SERVICE = .95*.98**5
TRIP = np.array([50*ceil(20*(103/v-v/(2*a)-.204))
                 for v, a in product(range(6,12), (1,1.5,2,3))])
assert TRIP.min() == 3700
assert all(t < 120000/v for t, (v,a) in zip(TRIP, product(range(6,12),(1,1.5,2,3))))

def honest(n, h, k, loss, q):
    j = np.arange(h+1)
    return binom.pmf(j,n,loss) @ binom.cdf(k,n-j,q/2)

def bound(n, h, k):
    d = np.arange(n+1)
    return binom.pmf(d,n,.5) @ binom.cdf(2*k,np.maximum(d-2*h,0),R)

def uniform_sum(x, widths):
    # Inclusion-exclusion over the box intersected with the simplex.
    x = np.clip(np.asarray(x,dtype=float),0,sum(widths))
    return sum((-1)**sum(bits)*np.maximum(0,x-np.dot(bits,widths))**len(widths)
               for bits in product((0,1),repeat=len(widths)))/(factorial(len(widths))*prod(widths))

def ground_law(start,widths,order=4):
    # Each uniform is a discrete integer part plus an independent unit uniform.
    q=np.array([1.])
    for width in widths:
        q=np.convolve(q,np.ones(width)/width)
    k=len(widths)
    x,w=np.polynomial.legendre.leggauss(order)
    x=(1+x)/2
    mass=np.column_stack([np.convolve(q,irwinhall(k).pdf(np.arange(k)+u))*weight/2
                          for u,weight in zip(x,w)])
    time=start+np.arange(len(mass))[:,None]+x
    assert mass.min()>=0 and abs(mass.sum()-1)<1e-12
    return time.ravel(),mass.ravel()

def laws(order):
    return (ground_law(288,(4,10,50,4,60,4),order),
            ground_law(302,(50,4,60,4),order))

FIRST,SECOND=laws(4)
H=honest(2048,241,18,.10,.01)

def integrated(trips,law,delay,tail,p95=152.88,extra=3000,sigma=.5,aag=AAG,bus=BUS):
    # For integer T, ceil(proof + aag) <= min(T-bus-1, GATE-CLOCK-1).
    start,weight=law
    cap=np.minimum(np.asarray(trips)-bus-1,GATE-CLOCK-1)
    slack=cap[:,None]-aag-delay-start
    def cdf(x):
        return ndtr(np.log(np.maximum(x,1e-100)/p95)/sigma+ndtri(.95))
    prob=(1-tail)*cdf(slack)
    if tail:
        prob+=tail*cdf(slack-extra)
    return SERVICE*np.mean(np.where(cap>=300,prob@weight,0.))

def compare(p95=152.88,tail=0.,extra=3000,sigma=.5,pass_rate=H,aag=AAG,bus=BUS):
    def rate(law,delay):
        return integrated(TRIP,law,delay,tail,p95,extra,sigma,aag,bus)
    primary = rate(FIRST,0)
    quantum = pass_rate*primary
    def classical(delay):
        return .5*(primary+rate(SECOND,delay))
    def crossing(target):
        lo,hi = -1,12000
        assert target > classical(hi)
        while hi-lo>1:
            mid=(lo+hi)//2
            if classical(mid)<target:
                hi=mid
            else:
                lo=mid
        return hi
    delays = (0,1000,2000,3000,3200,3500,5000,12000)
    gaps = np.array([100*(quantum-classical(d)) for d in delays])
    assert np.all(np.diff(gaps)>=-1e-12)
    return quantum, classical(1000), crossing(quantum), gaps

def main():
    print('H U P1',H,bound(2048,241,18))
    print('normal lower using p95 only',.95*SERVICE*H)
    for p95 in (152.88,135.88):
        for tail in (0,.05,.10,.25,.50,1.):
            q,c,d,gaps=compare(p95,tail)
            print('p95 tail Q C1 first_ms gaps_pp',p95,tail,q,c,d,' '.join(f'{x:.6f}' for x in gaps))
    for n,pass_rate in ((33,honest(33,1,0,.001,0)),(64,.999**64)):
        for tail in (0.,.1):
            print('reference n tail Q C1 first_ms',n,tail,*compare(tail=tail,pass_rate=pass_rate)[:3])
    for sigma in (.25,.5,1.):
        for extra in (1000,3000,6000,12000):
            print('sigma extra first_ms (10% tail)',sigma,extra,compare(tail=.1,extra=extra,sigma=sigma)[2])
    for aag,bus in [(1,1),(4,1),(10,1),(4,10),(4,50)]:
        print("aag bus first ms",aag,bus,compare(aag=aag,bus=bus)[2])
    for n in (2048,384,3072):
        print('n, strict cost threshold',n,60/n)
        for cost in (.005,.01,.02,.03,.05,.10):
            # 2U + D + clock has support [28,182]. This is prefix timing only.
            print(cost,ceil(60/cost)-1,uniform_sum(250-8-n*cost-28,(100,50,4)))
    j=np.arange(2317,3073)
    w=binom.pmf(j,3072,.776)
    u=np.array([bound(n,66,51) for n in j])
    h=np.array([honest(n,66,51,.02,.03) for n in j])
    assert np.all(np.diff(u)<=0) and np.all(np.diff(h)<=0)
    print('ready, honest, worst, conditional, per attempt',w.sum(),w@h,u[0],w@u/w.sum(),w@u)
    for v in (6,8,10,11):
        print('speed, symmetric half-band, full width',v,(1-.058*v)/.242,2*(1-.058*v)/.242)

if __name__=='__main__':
    main()
