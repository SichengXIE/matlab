"""Independent sampling of paired paths and cross-checks on stored replay files."""
from phase import load, key, HERE, m, gap
from collections import defaultdict
import numpy as np
from scipy.stats import norm
import json

def check():
    base,fine=load('grid.csv'),load('fine.csv')
    phase=load('phase.csv')
    cases={(r['policy'],r['wind'],r['p'],r['delay_ms']):r for r in phase}
    assert len(cases)==len(phase)
    assert {key(r):r['trip_ms'] for r in base}=={key(r):r['trip_ms'] for r in fine}
    for r in base+fine+load("scalar_pitch.csv")+load("sensitivity.csv"):
        assert r["sample_ms"]==r["effect_ms"]-96
        assert r["trip_ms"]<r["effect_ms"]<=r["crossing_ms"]<=r["effect_ms"]+1000*r["dt"]+1e-8
        assert r["crossing_ms"]+2<22000 and r["x"]<=0<=r["post_x"]
        assert -r["x"]<=1.05*r["v"]*r["dt"]+1e-8
        v=r['v']
        assert .95*v<=r['min_v']<=r['max_v']<=1.05*v
        assert r['max_vy']<=1.2 and r['max_vz']<=.6
        assert 4+.15*1.05*v-.092*.95*v<=5
        for x,l,u in [(r['x'],r['sample_x']-2+.092*.95*v,r['sample_x']+2+.1*1.05*v),
                      (r['y'],r['sample_y']-1.12,r['sample_y']+1.12),
                      (r['z'],r['sample_z']-.56,r['sample_z']+.56)]:
            assert l-1e-9<=x<=u+1e-9
        assert abs(r['sample_y'])+1.12<=5 and abs(r['sample_z'])+.56<=2
        assert r['sample_x']-2+.092*.95*v>=-5 and r['sample_x']+2+.1*1.05*v<=5
    stats=json.loads((HERE/'signed.json').read_text())
    for name,n in [('timely_once',480),('tie_blocked',480),('late_blocked',480),
                   ('lost_unissued',2),('reopened_blocked',960),('restored_blocked',960)]:
        assert stats.pop(name)==dict(A=n,B=n)
    assert stats=={'stale_starts':0}
    for r in phase:
        k=(r['policy'],r['wind'],r['p'])
        assert cases[k+(r['cross_ms']-1,)]['gap_pp']<=0<cases[k+(r['cross_ms'],)]['gap_pp']
    # Check both domains at selected delays with common flights and independent
    # provider draws. Use the original per-packet probabilities, not a fitted rate.
    trips={}
    extra=[r for r in load('sensitivity.csv') if r['dt']==.002]
    integrated={}
    for w in (0,3,5,8,10):
        for pol in ('scalar3','envelope','compact','serial','serial_compact'):
            trips[pol,w]=np.array([r['trip_ms'] for r in sorted(base+extra,key=key)
                                   if r['wind']==w and r['policy']==pol])
            assert len(trips[pol,w])==24
            for p in (0,.1):
                integrated[pol,w,p]=gap(trips[pol,w],p)[2]
    estimates=defaultdict(list)
    for rep in range(20):
        rng=np.random.default_rng([1729,rep,623])
        n=10000
        idx=rng.integers(24,size=n)
        lag=152.88*np.exp(.5*(rng.normal(size=n)-norm.ppf(.95)))
        tail=rng.random(n)
        shape=(2,n)
        served=(rng.random(shape)<.95)&(rng.random((5,*shape))<.98).all(axis=0)
        down=rng.uniform(10,60,shape)
        up=rng.uniform(10,60,shape)
        clock=rng.uniform(-2,2,shape)
        assert np.all(2*up+down+8+.02*2048+clock<250)
        post=down+rng.uniform(1,5,shape)+rng.uniform(20,80,shape)+rng.uniform(1,5,shape)
        first=258-clock+rng.uniform(0,10,shape)+post
        second=270+post
        passes=rng.random(n)<m.H
        for (pol,w),times in trips.items():
            for p in (0,.1):
                L=lag+3000*(tail<p)
                issue=np.maximum(300,np.ceil(first+L+4))
                primary=served&(issue+2<12000)&(issue+1<times[idx])
                token=primary&passes
                for d in (1000,4000,6000,8000,12000):
                    issue=np.maximum(300,np.ceil(second+d+L+4))
                    backup=served&(issue+2<12000)&(issue+1<times[idx])
                    priority=(primary.astype(float)+backup)/2
                    estimates[pol,w,p,d].append((token-priority).mean(axis=1)*100)
    err=[]
    for k,values in estimates.items():
        expected=integrated[k[:3]](k[3])
        if k in cases:
            assert abs(expected-cases[k]['gap_pp'])<1e-10
        diff=np.abs(np.mean(values,axis=0)-expected)
        se=np.std(values,axis=0,ddof=1)/np.sqrt(len(values))
        assert np.all(diff<5*se)
        err.extend(diff)
    print('checked',len(phase),'map records,',len(err),'paired domain gaps, maximum discrepancy (pp)',max(err))

if __name__=='__main__':
    check()
