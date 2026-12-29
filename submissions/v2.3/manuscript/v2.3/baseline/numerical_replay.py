import numpy as np
from scipy.stats import binom
from scipy.optimize import brentq
from itertools import product
SPEEDS,NAV_AGES_MS,BRAKING=range(6,12),(0,50,96),(1,1.5,2,3)
DELIVERY_S=(.4,3.5,5.,7.,9.,10.5,11.95,12.,12.05,13.,15.,16.5,20.5,22.5)
def streams(i,n):
 rng=np.random.default_rng(np.random.SeedSequence([1729,i,154]))
 up,down=rng.uniform(10,60,(2,n)),rng.uniform(10,60,(2,n))
 sent=np.vstack((np.zeros(n),rng.uniform(0,300,n)))
 edge=rng.random((2,n))<.95
 links=rng.random((4,2,n))<.98
 clock=rng.uniform(-2,2,(2,n))
 prefix=edge & links[:3].all(axis=0)
 release=258-clock+rng.uniform(0,10,(2,n))
 permit_up=rng.random((2,n))<.98
 gateway_service=rng.uniform(1,5,(2,n))
 permit_delay=rng.uniform(20,80,(2,n))
 endpoint_service=rng.uniform(1,5,(2,n))
 return locals()
v,tau,a=np.array(list(product(SPEEDS,NAV_AGES_MS,BRAKING))).T
age=tau/1000
dt=np.array(DELIVERY_S)[None,:]
cases=[]
for eps in [0,.05]:
 w=2*np.pi/22
 vb=v*(1+eps);vl=v*(1-eps)
 amin=a*(.85 if eps else 1)
 bias=np.random.default_rng(np.random.SeedSequence([1729,205])).uniform(-2,2,len(v)) if eps else np.zeros(len(v))
 def x(t):return -120+v*(t+eps*(1-np.cos(w*t))/w)
 tlim=np.arange(0,22.05,.05)[:,None]
 R=-x(tlim-age)-bias-2-vb*(age+.004+.15)-vb**2/(2*amin)-15
 trip=np.argmax(R<=.05*vb,axis=0)/20
 te=np.array([brentq(lambda t:x(t)[i],0,22) for i in range(len(v))])
 meas=x(te-age)+bias
 reach=np.minimum(te,trip)
 on=dt<reach[:,None]-1e-9
 ok_old=np.abs(meas)+2+vb*(age+.004)<=5
 ok_new=(meas-2+vl*np.maximum(0,age-.004)>=-5)&(meas+2+vb*(age+.004)<=5)
 commit_old=4+2*vb*(age+.004)<=5
 commit_new=4+vb*.10-vl*.092+vb*.05<=5
 print('nominal/stress',eps,'pre',on.sum(),'old', (on&ok_old[:,None]).sum(),'veto',(on&~ok_old[:,None]).sum(),'prosp',(on&(commit_old&ok_old)[:,None]).sum(),'new',(on&(commit_new&ok_new)[:,None]).sum(),'veto',(on&(commit_new&~ok_new)[:,None]).sum())
 for i,j in zip(*np.where(on)):
  cases.append((int(tau[i]),vl[i],vb[i],meas[i],dt[0,j],te[i],bool(ok_old[i])))
 lut=np.maximum(0,np.ceil(20*(103/vb-vb/(2*amin)-.204))/20)
 pending=dt<np.minimum(te,lut)[:,None]-1e-9
 print('lookup: symmetric, precheck, directional',
       (pending&ok_old[:,None]).sum(),(pending&(commit_old&ok_old)[:,None]).sum(),
       (pending&(commit_new&ok_new)[:,None]).sum())
 assert np.all(commit_new&ok_new)
 assert on.sum()==(368 if eps else 417)
 assert pending.sum()==(351 if eps else 417)
 if eps==0:
  J=reach
  print('ties',np.isclose(dt,reach[:,None],atol=1e-9,rtol=0).sum())
  print("guaranteed",np.sum(dt+.12<reach[:,None]-1e-9),.95*.98**5*.999**64*414/1080)
  eligible=(dt<J[:,None]-1e-9).sum()
  print('eligible; classical ceiling',eligible,(eligible/(72*15)+.01)/2)

arr=[]
for i in range(20):
 s=streams(i,10000)
 rr=np.random.default_rng(np.random.SeedSequence([1729,i,204]))
 cell=rr.integers(len(v),size=10000)
 lag=np.array([*(np.array(DELIVERY_S)-.3),np.inf])[rr.integers(15,size=10000)]
 for d in [0,1]:
  post=sum(s[z][d] for z in ['down','gateway_service','permit_delay','endpoint_service'])
  t=s['release'][d]+post
  gate=s['prefix'][d]&s['links'][3,d]&s['permit_up'][d]
  time0=2*s['up'][d]+s['down'][d]+8+s['clock'][d]
  U=np.random.default_rng(np.random.SeedSequence([1729,i,7])).random(10000)
  arr.append(np.array([np.full_like(t,d),t,gate,time0,U,lag,cell,post]))
d,t,gate,time0,U,lag,cell,post=np.hstack(arr)
cell=cell.astype(int)
masks=[d==j for j in (0,1)]
def cnt(x):return np.array([np.sum(x[z]) for z in masks])
ok=(gate>0)&(time0+.02*64<250)
qmt=ok&(U<.999**64)
def arrival(t):
 issue=np.maximum(300,np.ceil(t))
 return np.where(issue+2<12000, (issue+np.rint(lag*1000))/1000,np.inf)
print('sessions .25 .50',cnt(qmt&(t<=250)),cnt(qmt&(t<=500)))
ds=[0,250,500,1000,2000,3000,5000,np.inf]
for D in [40,60,80,100,120]:
 theta=(D-17)/v-v/(2*a)-.154-.05
 allowed=theta+.05>=0
 T=np.minimum(D/v,np.maximum(0,np.ceil(theta*20)/20))
 useful=np.where(allowed&(D/v+.002<22),T,0.)[cell]
 early=arrival(t)<useful-1e-10
 Q=cnt(qmt&early)
 A=cnt(ok&early)
 ratios=[]
 for delay in ds:
  B=cnt(ok&(arrival(270+delay+post)<useful-1e-10))
  ratios.append(float((Q.min()-((A+B)/2).min())/2000))
  if delay==1000:print('at 1s',D,'Q',Q,'priority',A,'late',B,'random',(A+B)/2)
  if D==120 and delay in [1000,np.inf]:
   diff=np.array([((qmt&early).astype(float)-.5*(ok&early)-.5*(ok&(arrival(270+delay+post)<useful-1e-10)))[z].reshape(20,-1).mean(1) for z in masks])
   print('paired mean and SD across 20',diff.mean(1),diff.std(1,ddof=1))
 print(D,allowed.sum(),(T>0).sum(),ratios)
# Same 120 m missions and issue times, paired BB84 challenges / 同一批任务下的互补挑战。
assert D == 120
h33 = binom.cdf(1,33,.001)
c33 = ((1+2**-.5)/2)**31
p33 = (gate>0)&(time0+.02*33<250)&(U<h33)
assert c33 < ((3+2**-.5)/4)**64 < .01
assert np.array_equal(cnt(p33&early),[66436,66469])
print('paired33 H U starts entries',h33,c33,cnt(p33&(t<=500)),cnt(p33&early))
print('paired33 lower original paced',.95*.98**5*h33*np.array([414,864])/1080)
for delay in (0,1000,np.inf):
 sec=cnt(ok&(arrival(270+delay+post)<useful-1e-10))
 print('paired33 release ms gap pp',delay,(cnt(p33&early).min()-((A+sec)/2).min())/2000)
for n in [64,2048,3072,4096,8192]:
 print(n,cnt((gate>0)&(time0+.02*n<250)&(t<=500)))

for n,ell,q in [(2048,.1,.01),(3072,.15,.01)]:
 h=int(binom.ppf(.995,n,ell)); k=int(binom.ppf(.995,n,(1-ell)*q/2))
 j=np.arange(h+1)
 ph=binom.pmf(j,n,ell)@binom.cdf(k,n-j,q/2)
 loc=(gate>0)&(time0+.02*n<250)&(U<ph)
 print(n,cnt(loc&(t<=500)),cnt(loc&early))
from scipy.special import rel_entr
r=(1-2**-.5)/2
n,k=2048,48
p=r/2
u=2*k/n
B=np.exp(-n*(rel_entr(u,p)+rel_entr(1-u,1-p)))
U=binom.cdf(2*k,n,p)
a=np.arange(2*k+1)
L=binom.pmf(a,n,p)@(binom.cdf(k,a,.5)-binom.cdf(a-k-1,a,.5))
print('B U L',B,U,L,B/U,U/L,U/B)
r=(1-1/np.sqrt(2))/2
for n,ell,q in [(2048,.1,.01),(2048,.05,.03),(2048,.08,.03),(2048,.05,.02),(2048,.1,.02),(2048,.15,.01),(3072,.1,.02),(3072,.15,.01),(8192,.1,.03),(2048,.224,.0328),(2048,0.001,.03)]:
 h=int(binom.ppf(.995,n,ell)); k=int(binom.ppf(.995,n,(1-ell)*q/2))
 d=np.arange(n+1); m=np.maximum(d-2*h,0)
 w=binom.pmf(d,n,.5)
 U=w@binom.cdf(2*k,m,r)
 j=np.arange(h+1)
 H=binom.pmf(j,n,ell)@binom.cdf(k,n-j,q/2)
 print(n,ell,q,h,k,H,U)

hmin=int(binom.ppf(.99,2048,.224))
print(hmin,binom.cdf(2*hmin,2048,.5))

print('joint zero-error value',(1-r/2)**64)
print('single counter max loss',brentq(lambda z:binom.cdf(48,2048,z+(1-z)*.03/2)-.99,0,1))
