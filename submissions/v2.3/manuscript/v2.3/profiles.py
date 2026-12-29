"""Matched noisy BB84 sizes, timing and paired replay. No empirical dual count inferred."""
from pathlib import Path
import contextlib
import io
import runpy
import numpy as np
from scipy.stats import binom
import regimes as m

def thresholds(n):
    return tuple(int(binom.ppf(.995,n,p)) for p in (.10,.0045))

def pair_bound(n,h,k):
    return binom.cdf(2*k,max(0,n-2*h),m.R)

def main():
    root=Path(__file__).parent
    with contextlib.redirect_stdout(io.StringIO()):
        replay=runpy.run_path(str(root/'baseline/numerical_replay.py'))
    # The archived replay later reuses U for a scalar. Recover the original
    # per-trial token uniforms from the recorded stream arrays instead.
    from baseline.extension_checks import binary_trip_ms,FLIGHTS
    from timeline import AAG,BUS,CLOCK,GATE
    _,t,gate,time0,uniforms,lag,cell,_=np.hstack(replay['arr'])
    trip=np.array([binary_trip_ms(v,a) for v,age,a in FLIGHTS])[cell.astype(int)]
    issue=np.maximum(300,np.ceil(t+np.rint(lag*1000)+AAG))
    early=(issue+CLOCK<GATE)&(issue+BUS<trip)
    n=np.arange(1,2049)
    h,k=[binom.ppf(.995,n,p).astype(int) for p in (.10,.0045)]
    paired=binom.cdf(2*k,np.maximum(n-2*h,0),m.R)
    iid=np.array([m.bound(i,a,b) for i,a,b in zip(n,h,k)])
    assert np.all(iid+1e-14>=paired)
    for target in (1e-7,iid[-1]):
        for name,values in [('independent',iid),('complementary',paired)]:
            feasible=np.where(values<=target)[0]
            j=next(i for i in feasible if m.honest(n[i],h[i],k[i],.1,.01)>=m.H)
            print('target',target,name,'first',n[feasible[0]],'first matching H',n[j],h[j],k[j],values[j])
    for size in (2048,384,1024,372):
        a,b=thresholds(size)
        H=m.honest(size,a,b,.1,.01)
        U=iid[size-1] if size==2048 else paired[size-1]
        mask=(replay['gate']>0)&(replay['time0']+.02*size<250)&(uniforms<H)
        if size==2048:
            assert replay['cnt'](mask).tolist()==[170302,170653]
        print('n h k H U start entry',size,a,b,H,U,replay['cnt'](mask&(replay['t']<=500)),replay['cnt'](mask&early))
        print('scalar first ms',m.compare(pass_rate=H)[2])
        print('P(a=100)',100*m.SERVICE*H*m.uniform_sum(214-.02*size-100,(100,50,4)))
if __name__=='__main__':
    main()
