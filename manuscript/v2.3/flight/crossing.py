"""A model-based one-step timing pulse and separate offline crossing checks."""
from copy import copy
import numpy as np
from scipy.optimize import brentq

def predicts_contact(s, command, hi):
    # The simulated tracker has state feedback and the prescribed wind law.
    # Preview the queued command on a private copy, never an observed future sample.
    if s.p[0] < -2*hi*s.params.dt_phys:
        return False
    probe=copy(s)
    for name in ('v','p','R','omega','cmd_queue'):
        setattr(probe,name,getattr(s,name).copy())
    probe.hist_t,probe.hist_v,probe.hist_p=[],[],[]
    probe.step_with_cmd(*command)
    return probe.p[0]>=0

def crossing_ms(t,dt,x0,x1,v0,v1):
    """Root of the cubic Hermite dense interpolant in the contact bracket."""
    assert x0<=0<=x1 and v0>0 and v1>0
    def value(f):
        return ((1-f)**2*((1+2*f)*x0+f*dt*v0)
                + f**2*((3-2*f)*x1-(1-f)*dt*v1))
    return 1000*(t+dt*brentq(value,0,1))

def advance(s, speed, hi):
    command=s.cruise_command(speed)
    pulse=predicts_contact(s,command,hi)
    if pulse:
        effect=s.t
        pos=s.p.copy()
        vx=s.v[0]
        sample=s.sample_delayed_state(.096)[0]
        assert -hi*.05<=pos[0]<=0
        assert np.array_equal(sample,s.hist_p[round((effect-.096)/s.params.dt_phys)])
    s.step_with_cmd(*command)
    assert pulse == (s.p[0]>=0)
    if not pulse:
        return None
    cross=crossing_ms(effect,s.params.dt_phys,pos[0],s.p[0],vx,s.v[0])
    assert round(effect*1000)<=cross<=s.t*1000+1e-8
    return round(effect*1000),pos,sample,cross
