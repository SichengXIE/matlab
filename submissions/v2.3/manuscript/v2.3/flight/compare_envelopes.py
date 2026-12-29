"""Summarize reaction delay and response assumptions without fitting to admissions."""
import numpy as np
from phase import load, key, gap

data=load('sensitivity.csv')
ref=load('grid.csv')+load('fine.csv')
rows=[r for r in ref if r['policy'] in ('envelope','pitch20')]+data
assert len(rows)==1920
fine={key(r):r for r in rows if r['dt']==.001}
assert len(fine)==960
for name in ('envelope','compact','serial','serial_compact'):
    for p in (name,'pitch20' if name=='envelope' else name+'_pitch20'):
        block=[r for r in rows if r['policy']==p and r['dt']==.002]
        assert len(block)==120
        finer=[fine[key(r)] for r in block]
        assert all(r['slack']>=0 and r['min_clearance']>=15 for r in block+finer)
        assert all(r['effect_ms']+2<22000 and r['effect_ms']>r['trip_ms']>0 for r in block+finer)
        assert all(r['trip_ms']==f['trip_ms'] for r,f in zip(block,finer))
        if 'pitch20' in p:
            assert all(abs(r['pitch']-20)<1e-8 for r in block+finer)
        print(p,'mean trip ms',np.mean([r['trip_ms'] for r in block]),'minimum clearance coarse/fine',
              *[min(r['min_clearance'] for r in b) for b in (block,finer)],
              'min slack',min(r['slack'] for r in block+finer))
    for tail in (0,.1):
        crossings=[]
        for w in (0,3,5,8,10):
            times=np.array([r['trip_ms'] for r in rows if r['policy']==name and r['wind']==w and r['dt']==.002])
            assert len(times)==24
            crossings.append(gap(times,tail)[1])
        print(name,tail,'first positive ms',*crossings)
for policy in ('envelope','compact'):
    trips=np.array([r['trip_ms'] for r in rows if r['policy']==policy and r['wind']==10 and r['dt']==.002])
    print(policy,'10 m/s, 6 s gap (pp)',gap(trips,0)[2](6000))
