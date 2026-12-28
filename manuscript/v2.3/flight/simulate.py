"""120 m matched trajectories. stdout is CSV. No mutation of prior artifacts."""
import csv
from crossing import advance
import sys
import math
import copy
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from multirotor_6dof import (MultirotorParams, Multirotor6DoFSim, trim_cruise_state,
                             aero_drag, rot_y, extract_pitch_roll, G_ACC)

WINDS = (0,3,5,8,10)
GRID = list(product(range(6,12),WINDS,(0,3)))
POLICIES = ('nominal','derated','scalar3','envelope','pitch20')

def response(w,c):
    # Design schedule, not an aerodynamic theorem. Test the resulting speed directly.
    f=w*(.06+.02*math.hypot(w,c+2))
    return 5+f, 5.5-f

def schedule(name,w,c):
    A,b=response(w,c)
    serial=name.startswith('serial')
    compact='compact' in name
    # Explicit sensitivity inputs. Hold the trigger law fixed across wind
    # settings for compact acceleration and vary only the net deceleration.
    if compact:
        A,b,t1,t2=4.6,b+.7,.19,.51
    else:
        t1,t2=.40,.70
    extra=.03 if serial else 0
    return A,b,t1+extra,t2+extra,.1+extra

def reserve(name,u,w,c,p):
    A,b=response(w,c)
    if name.startswith(('compact','serial')):
        A,b,t1,t2,_=schedule(name,w,c)
        peak=u+A*t1
        return .15*u+t1*u+.5*A*t1**2+(t2-t1)*peak+peak**2/(2*b)
    if name in ('envelope','pitch20'):
        peak=u+A*.4
        return .15*u+.4*u+.5*A*.4**2+.30*peak+peak**2/(2*b)
    if name=='scalar3_pitch20':
        return .30*u+u*u/6
    decel={'nominal':p.a_brk_max, 'derated':p.a_brk_max-(5.5-b),'scalar3':3}[name]
    return .3*u+u*u/(2*decel)

def brake(cruise,forced,u,w,c,name):
    s=copy.copy(cruise)
    for key in ('v','p','R','omega','cmd_queue'):
        setattr(s,key,getattr(s,key).copy())
    s.hist_t,s.hist_v,s.hist_p=[],[],[]
    p=s.params
    if forced:
        # Separate initial-value test at the trip surface, never splice into cruise.
        s.R=rot_y(p.theta_fwd_rad)
        s.omega=np.zeros(3)
        cmd=(p.mass*G_ACC/math.cos(p.theta_fwd_rad),s.R.copy())
        s.cmd_queue.clear()
        s.cmd_queue.extend([cmd]*round(p.tau_cmd/p.dt_phys))
    pitch=math.degrees(extract_pitch_roll(s.R)[0])
    if forced:
        assert abs(pitch-20)<1e-9
    A,b,t1,t2,hold=schedule(name,w,c)
    slack=u-s.v[0]
    min_clear=-s.p[0]
    for j in range(round(10/p.dt_phys)):
        # Keep issuing the last queued set point during processing.
        command=s.cmd_queue[-1] if j<round(hold/p.dt_phys) else s.emergency_brake_command()
        prev=s.v[0]
        s.step_with_cmd(*command)
        t=(j+1)*p.dt_phys
        bound=u+A*min(t,t1)-b*max(0,t-t2)
        slack=min(slack,bound-max(0,s.v[0]))
        min_clear=min(min_clear,-s.p[0])
        if s.v[0]<=0:
            return dict(pitch=pitch,stop_s=t,min_clearance=min_clear,slack=slack,
                        last_dx=prev*p.dt_phys)
    raise ValueError(('no arrest',w,c,u,s.v))

def trajectory(args):
    (v,w,c),dt,*selection=args
    policies=selection or POLICIES
    p=MultirotorParams(dt_phys=dt)
    def wind(t):
        return np.array([w,c*(.85+.15*math.sin(1.2*t)),0.])
    init=trim_cruise_state(-120.,v,wind(0),p)
    s=Multirotor6DoFSim(p,*init,wind)
    s.vx_err_int=-aero_drag(init[1],wind(0),p)[0]/(2*p.mass)
    lo,hi=.95*v,1.05*v
    trips={}
    gates={(name,bias):17+reserve(name,hi,w,c,p) for name in policies for bias in (0,-2)}
    for j in range(round(22/dt)):
        if j%round(.05/dt)==0:
            sample=s.sample_delayed_state(.096)[0][0]
            for key,threshold in gates.items():
                name,bias=key
                if key not in trips and -sample-bias<=threshold:
                    assert j>0
                    trips[key]=dict(trip_ms=round(s.t*1000),trip_x=s.p[0],trip_v=s.v[0],
                                    **brake(s,name.endswith('pitch20'),hi,w,c,name))
        event=advance(s,v,hi)
        if event is not None:
            break
    assert s.p[0]>=0 and len(trips)==len(gates)
    assert abs(np.linalg.det(s.R)-1)<1e-8
    speeds=np.array(s.hist_v)
    effect,pos,sample,cross=event
    out=[]
    for (name,bias),trip in trips.items():
        row=dict(v=v,wind=w,cross=c,bias=bias,policy=name,dt=dt,**trip,
                 effect_ms=effect,crossing_ms=cross,post_x=s.p[0],sample_ms=effect-96,sample_x=sample[0]+bias,sample_y=sample[1],
                 sample_z=sample[2],x=pos[0],y=pos[1],z=pos[2],
                 min_v=speeds[:,0].min(),max_v=speeds[:,0].max(),
                 max_vy=abs(speeds[:,1]).max(),max_vz=abs(speeds[:,2]).max())
        if not selection:
            # Additional effect-time history for the signed clock-corner probes.
            # Never substitute this sample into the nominal trip computation.
            h92=s.hist_p[round((effect-92)/(1000*dt))]
            row.update(sample92_ms=effect-92, sample92_x=h92[0]+bias,
                       sample92_y=h92[1], sample92_z=h92[2])
        out.append(row)
    return out

if __name__=='__main__':
    step=float(sys.argv[1]) if len(sys.argv)>1 else .002
    assert step in (.002,.001)
    with ProcessPoolExecutor(max_workers=5) as pool:
        for idx,rows in enumerate(pool.map(trajectory,[(cell,step) for cell in GRID])):
            if idx==0:
                writer=csv.DictWriter(sys.stdout,fieldnames=rows[0],lineterminator='\n')
                writer.writeheader()
            writer.writerows(rows)
            sys.stdout.flush()
