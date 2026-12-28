"""Independent paired simulation and manuscript consistency checks."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import norm
import regimes as model

def sample(rep, n=10000):
    rng=np.random.default_rng([1729,rep,622])
    shape=(2,n)
    v=rng.integers(6,12,n)
    a=rng.choice([1.,1.5,2.,3.],n)
    # Direct sampled monitor, retaining the last period before braking.
    trip=np.zeros(n,dtype=int)
    while True:
        pending=103-v*(trip/1000+.204)-v**2/(2*a)>0
        if not pending.any():
            break
        trip[pending]+=50
    assert np.all(trip<120000/v)
    u=rng.uniform(10,60,shape)
    d=rng.uniform(10,60,shape)
    clock=rng.uniform(-2,2,shape)
    assert np.all(2*u+d+8+2048*.02+clock<250)
    ok=(rng.random(shape)<.95)&(rng.random((5,*shape))<.98).all(axis=0)
    post=d+rng.uniform(1,5,shape)+rng.uniform(20,80,shape)+rng.uniform(1,5,shape)
    first=258-clock+rng.uniform(0,10,shape)+post
    second=270+post
    passed=rng.random(n)<model.H
    z=rng.normal(size=n)
    b=rng.random(n)
    for p95 in (152.88,135.88):
        for p in (0,.1,.5):
            lag=p95*np.exp(.5*(z-norm.ppf(.95)))+3000*(b<p)
            issue=np.maximum(300,np.ceil(first+lag+4))
            immediate=ok&(issue+2<12000)&(issue+1<trip)
            token=immediate&passed
            for delta in (1000,3500,12000):
                issue=np.maximum(300,np.ceil(second+delta+lag+4))
                secondary=ok&(issue+2<12000)&(issue+1<trip)
                policy=(immediate.astype(float)+secondary)/2
                yield (p95,p,delta),np.array([token.mean(axis=1),policy.mean(axis=1)])

def main():
    results={}
    for rep in range(20):
        for key,rates in sample(rep):
            results.setdefault(key,[]).append(rates)
    for (p95,p,delay),runs in results.items():
        q,_,_,gaps=model.compare(p95,p)
        gap=gaps[{1000:1,3500:5,12000:7}[delay]]/100
        means=np.mean(runs,axis=0)
        se=np.std(runs,axis=0,ddof=1)/np.sqrt(len(runs))
        assert np.all(abs(means-np.array([[q],[q-gap]]))<5*se)
        print(p95,p,delay,'quantum A B, priority A B',*means.flatten())
    root=Path(__file__).parent
    tex=(root/'Draf-v2.3.tex').read_text()
    for p in (0,.05,.1,.25,.5):
        row=','.join(f'{g:.2f}' for g in model.compare(tail=p)[3])
        assert f'{round(p*100)}/{{{row}}}' in tex
    data=json.loads((root/'persistence.json').read_text())
    for f in (0,1):
        rows=[r for r in data['rows'] if r['fullfsync']==f]
        assert all(r['starts']==0 and r['blocked_after_restore'] for r in rows)
        assert all(sum(r['queued_old_copies']==k for r in rows)==12 for k in (0,32,256))
        for k,s in data['summaries'][f].items():
            assert np.allclose(np.percentile([r[k] for r in rows],[50,95,100]),
                               [s['p50'],s['p95'],s['max']],atol=1e-6,rtol=0)
    print('PASS paired simulation, 40 figure cells and 72 probe records')

if __name__=='__main__':
    main()
