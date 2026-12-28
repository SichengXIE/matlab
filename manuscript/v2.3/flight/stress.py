"""Additional 120 m tests, isolated from the four main policy comparisons."""
import csv
import sys
import math
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import simulate as sim

def pitched(job):
    cell,dt=job
    return sim.trajectory((cell,dt,'scalar3_pitch20'))

def portal(dt):
    p=sim.MultirotorParams(dt_phys=dt)
    def wind(t):
        return np.array([0.,4*math.sin(1.4*t),1.5*math.cos(1.8*t)])
    init=sim.trim_cruise_state(-120.,11.,wind(0),p)
    s=sim.Multirotor6DoFSim(p,*init,wind)
    s.vx_err_int=-sim.aero_drag(init[1],wind(0),p)[0]/(2*p.mass)
    while s.p[0]<0 and s.t<22:
        event=sim.advance(s,11.,11.55)
    assert 0<=s.p[0]<=11.55*dt
    lo=np.array([10.45,-1.2,-.6])
    hi=np.array([11.55,1.2,.6])
    assert np.all((s.hist_v>=lo)&(s.hist_v<=hi))
    e=np.array([2,1,.5])
    widths=np.array([5,5,2])
    effect,pos,sample,cross=event
    counts=[0,0]
    for signs in product((-1,1),repeat=3):
        x=sample+e*signs
        for index,lower in enumerate((-hi*.100,np.minimum(lo*.092,lo*.100))):
            left,right=x-e+lower,x+e+hi*.100
            assert np.all((left<=pos)&(pos<=right))
            counts[index]+=int(np.all((left>=-widths)&(right<=widths)))
    print('portal',dt,effect,cross,pos.tolist(),counts,np.min(s.hist_v,axis=0).tolist(),np.max(s.hist_v,axis=0).tolist(),file=sys.stderr)

if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=5) as pool:
        for dt in (.002,.001):
            portal(dt)
            for idx,rows in enumerate(pool.map(pitched,[(cell,dt) for cell in sim.GRID])):
                if idx==0 and dt==.002:
                    writer=csv.DictWriter(sys.stdout,fieldnames=rows[0],lineterminator='\n')
                    writer.writeheader()
                for row in rows:
                    writer.writerow(row)
