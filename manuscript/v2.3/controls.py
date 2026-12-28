"""Matched gate controls, age corners and strict timeline boundaries."""
import sys
from pathlib import Path
from itertools import product
import numpy as np
from timeline import dispatch,feasible
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'quantum_avionics/reproduce'))
from uav_joint_assurance_20261028 import protocol
# Fixed time comparison if a 15 m reserve is imposed on nominal true trajectories.
lags=np.array([.4,3.5,5,7,9,10.5,11.95,12,12.05,13,15,16.5,20.5,22.5])
for t in [5.25,3.90,3.85]:
    print('fixed t, min clearance m, entries',t,min(120-v*(t+.15)-v*v/(2*a)
          for v,a in product(range(6,12),[1,1.5,2,3])),72*sum(lags<t))
# Isolate the sign constraint and speed floor in a precheck with the same
# b, age budget, and error radius. Sufficient-test counts only.
v,age,a=np.array(list(product(range(6,12),[0,.05,.096],[1,1.5,2,3]))).T
noise=np.random.default_rng([1729,205]).uniform(-2,2,len(v))
omega=2*np.pi/22
for eps in [0,.05]:
    u=v*(1+eps)
    bias=noise if eps else 0
    brake=a*(.85 if eps else 1)
    t=np.arange(441)[:,None]/20
    s=t-age
    dist=120-v*(s+eps*(1-np.cos(omega*s))/omega)-bias
    trip=np.argmax(dist<=17+u*(age+.204)+u*u/(2*brake)+1e-10,axis=0)/20
    lut=np.ceil(20*(103/u-.204-u/(2*brake)))/20
    for name,times in [('live',trip),('lookup',lut)]:
        hits=(times[:,None]>lags).sum(1)
        print('eps, trigger, admissions, fixed-age sym precheck, common worst-age with b=0 [sym,0,band], b=.05u [sym,0,band]',eps,name,sum(hits),sum(hits*(4+2*u*(age+.004)<=5)),
              *[[int(sum(hits*(4+b+.1*u-np.where(lo<0,.1,.092)*lo<=5+1.e-10))) for lo in (-u,0*u,(1-eps)*v)] for b in [0,.05*u]])
        if name=='live': live=hits
        else: print('live-only lookup-only',sum(np.maximum(live-hits,0)),sum(np.maximum(hits-live,0)))
def allowed(measured):
    action=protocol.Action()
    current=protocol.Conditions(1000,1000-measured,2,action.authority_epoch,protocol.digest(action.body()))
    try:
        protocol.check(action,current)
        return True
    except protocol.Rejected:
        return False

n=0
for age,src,dst,bias in product((0,50,96,100,104,150),(-2,2),(-2,2),(-2,2)):
    diff=age+dst-src
    lower,upper=max(0,diff-4),diff+4
    assert lower<=age<=upper and allowed(diff)==(0<=upper<=100)
    assert bias-2+10.45*lower/1000<=11*age/1000<=bias+2+11.55*upper/1000
    n+=int(allowed(diff))
print('48 age corners, fresh',n)
assert [allowed(i) for i in (-5,-4,-1,0,96,97)]==[False,True,True,True,True,False]
assert dispatch(0,100)==(100,300,301)
assert feasible(290,11703,13000) and not feasible(290,11703.001,13000)
assert not feasible(290,126,421) and feasible(290,126,422)
assert not feasible(290,None,20000)
print('PASS boundary probes')
