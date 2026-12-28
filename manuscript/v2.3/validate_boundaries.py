"""Independently refine numerical integration and check manuscript guard values."""
import csv
from pathlib import Path
import numpy as np
import regimes as m

root=Path(__file__).resolve().parent
paper=(root/'Draf-v2.3.tex').read_text()
fine=m.laws(8)
worst=0.

def bracket(trips,p,delay,p95=152.88):
    global worst
    for d in (delay-1,delay):
        def gap(law):
            return ((m.H-.5)*m.integrated(trips,law[0],0,p,p95)
                    -.5*m.integrated(trips,law[1],d,p,p95))
        a=gap((m.FIRST,m.SECOND))
        b=gap(fine)
        assert (a>0)==(b>0)==(d==delay)
        worst=max(worst,abs(a-b))

for q in (152.88,135.88):
    for p in (0,.05,.1,.25,.5):
        d=m.compare(q,p)[2]
        bracket(m.TRIP,p,d,q)
        if p in (0,.1):
            assert f'{d:,}' in paper
def load(name):
    with (root/'flight'/name).open() as source:
        return list(csv.DictReader(source))

flight=load('grid.csv')+load('sensitivity.csv')
wind=(0,3,5,8,10)
for rule in ('envelope','compact','serial','serial_compact','scalar3'):
    for p in (0,.1):
        crossings=[]
        for w in wind:
            trips=np.array([int(r['trip_ms']) for r in flight if r['policy']==rule
                            and int(r['wind'])==w and float(r['dt'])==.002])
            assert len(trips)==24
            def prob(law,d):
                return m.integrated(trips,law,d,p)
            baseline=prob(m.FIRST,0)*(2*m.H-1)
            lo,hi=0,12000
            while hi>lo+1:
                mid=(lo+hi)//2
                if prob(m.SECOND,mid)<baseline:
                    hi=mid
                else:
                    lo=mid
            bracket(trips,p,hi)
            crossings.append(hi)
        if rule in ('envelope','compact'):
            assert ','.join(map(str,crossings)) in paper
        if not p and rule!='scalar3':
            assert f'&{hi/1000:.3f}' in paper
        if rule=='scalar3':
            assert len(set(crossings))==1 and f'{hi:,}' in paper
assert worst<1.e-10
print('PASS 60 crossover brackets at orders 4 and 8, max probability shift',worst)
