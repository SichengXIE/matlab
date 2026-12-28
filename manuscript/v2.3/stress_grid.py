"""Boundary grid, ground-start brackets and independent dynamics check."""
from baseline import extension_checks as e
from scipy.integrate import solve_ivp
from timeline import dispatch,feasible,BUS
from regimes import SERVICE,H,honest
from functools import lru_cache

@lru_cache(None)
def trajectory(v,a):
    hit=(103-.005*a-.204*v-v*v/(2*a))/v
    y=solve_ivp(lambda _,s:(-s[1],-s[1]/(.204+s[1]/a)),(hit,22),(120-hit*v,v),
                dense_output=True,method="DOP853",rtol=1e-12,atol=1e-13)
    assert y.success
    return hit,y.sol

def observed(v,a,floor,ms):
    hit,sol=trajectory(v,a)
    t=ms/1000
    d,u=(120-v*t,v) if t<=hit else sol(t)
    left=21.998-t
    ramp=min(left,(v-u)/2)
    return (not floor or u>floor) and u*ramp+ramp*ramp+v*(left-ramp)>d

def cell(start,lag,v,age,a,floor):
    if not feasible(start,lag,22000):
        return False
    _,issued,arrival=dispatch(start,lag)
    if floor is None:
        return e.binary(v,age,a,issued,BUS)
    if floor=='coast':
        return e.ceil(arrival/50)*50<=17000
    ok=e.governor(v,age,a,issued,BUS,floor)
    assert ok==observed(v,a,floor,arrival)
    return ok

if __name__=='__main__':
    for floor in (None,5,2,0,'coast'):
        counts=[sum(cell(start,lag,*f,floor) for lag in e.LAGS for f in e.FLIGHTS)
                for start in (0,288,360,420)]
        assert counts==sorted(counts,reverse=True)
        ceiling=50*(counts[0]/1080+1e-7)
        print(floor,counts,ceiling)
        for rate in (H,honest(384,54,6,.1,.01)):
            low,high=[100*SERVICE*rate*n/1080 for n in (counts[-1],counts[1])]
            print(low,high,low-ceiling)
