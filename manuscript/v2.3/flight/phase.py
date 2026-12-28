"""Compose 120 m crossing and timeout traces with the Profile 1 service law."""
from pathlib import Path
import sys
import csv
from collections import defaultdict
import numpy as np
from scipy.special import ndtri,ndtr

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import regimes as m

def load(file):
    with (HERE/file).open() as f:
        return [{k:(v if k=='policy' else float(v)) for k,v in r.items()} for r in csv.DictReader(f)]

def key(r):
    return (r['policy'],r['v'],r['wind'],r['cross'],r['bias'])

def gap(trips,tail):
    # Every cruise branch passed the entry and deadline checks before integration.
    def service(pmf,delay):
        return m.integrated(trips,pmf,delay,tail)
    priority=service(m.FIRST,0)
    token=m.H*priority
    def difference(d):
        return 100*(token-.5*(priority+service(m.SECOND,d)))
    l,h=-1,12000
    while h-l>1:
        mid=(l+h)//2
        if difference(mid)>0:
            h=mid
        else:
            l=mid
    assert difference(h-1)<=0<difference(h)
    return token,h,difference

def main():
    extra=load('scalar_pitch.csv')
    coarse=load('grid.csv')+[r for r in extra if r['dt']==.002]
    fine=load('fine.csv')+[r for r in extra if r['dt']==.001]
    ref={key(r):r for r in fine}
    assert len(ref)==len(coarse)==len(set(map(key,coarse)))==720
    assert all(r['effect_ms']+2<22000 and 0<r['trip_ms']<r['effect_ms'] for r in coarse+fine)
    assert all(r['min_clearance']>0 for r in coarse+fine)
    assert all(abs(r['pitch']-20)<1e-9 for r in coarse+fine if 'pitch20' in r['policy'])
    assert all(r['slack']>=0 and r['min_clearance']>=15 for r in coarse+fine
               if r['policy'] in ('envelope','pitch20'))
    groups=defaultdict(list)
    for r in coarse:
        groups[r['policy']].append(r)
    print('policy, n, below15, min_m, mean_trip_ms, min_slack, fine_below15, changed_ticks, max_change_m')
    for policy,rows in groups.items():
        pairs=[(r,ref[key(r)]) for r in rows]
        print(policy,len(rows),sum(r['min_clearance']<15 for r in rows),
              min(r['min_clearance'] for r in rows),np.mean([r['trip_ms'] for r in rows]),
              min(r['slack'] for r in rows),sum(f['min_clearance']<15 for r,f in pairs),
              sum(r['trip_ms']!=f['trip_ms'] for r,f in pairs),
              max(abs(r['min_clearance']-f['min_clearance']) for r,f in pairs))
    with open('phase.csv','w') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['policy','wind','p','delay_ms','token','priority','gap_pp','cross_ms'])
        for pol in ('envelope','scalar3','nominal','derated'):
            for w in (0,3,5,8,10):
                trips=np.array([r['trip_ms'] for r in groups[pol] if r['wind']==w])
                assert len(trips)==24
                for p in (0,.1):
                    q,c,fn=gap(trips,p)
                    print(pol,w,p,c,'gap6',fn(6000),'gap7',fn(7000))
                    delays=sorted(set(range(0,12001,100))|{c-1,c})
                    values=[fn(d) for d in delays]
                    assert min(np.diff(values))>=-1e-10
                    for d,g in zip(delays,values):
                        writer.writerow([pol,w,p,d,q,q-g/100,g,c])
if __name__=='__main__':
    main()
