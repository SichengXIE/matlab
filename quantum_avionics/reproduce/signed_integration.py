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

from contextlib import ExitStack,contextmanager
from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import replace
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from uav_joint_assurance_20261028 import protocol as p
from uav_joint_assurance_20261028.quantum import Noise
from uav_tase_manuscript_20261028.analysis import handover_protocol as h
from uav_tase_manuscript_20261028.analysis.gate_comparison import MeasuredBridge,BASE,Navigation
@contextmanager
def provider_session(which):
    """Make a signed selected-domain verdict and, for ACCEPT, start its endpoint."""
    with ExitStack() as stack:
        root = Path(stack.enter_context(TemporaryDirectory()))
        issuer, vk, gk, sk = (Ed25519PrivateKey.generate() for _ in range(4))
        rng = np.random.default_rng(1729)
        ent, memory, record_private, holder = p.issue(h.HandoverContext(), issuer, 8, rng)
        record = p.authenticate(ent, issuer.public_key(), "ISSUE-v1")
        core = p.Verifier(root / "verifier.db", which, vk, ent, record_private,
                          issuer.public_key(), np.random.default_rng(1730), create=True)
        stack.callback(core.close)
        module = p.TokenModule(root / "holder.db", ent, memory, holder, issuer.public_key(), create=True)
        stack.callback(module.close)
        supervisor = p.Supervisor(root / "supervisor.db", create=True)
        stack.callback(supervisor.close)
        domain = "DOMAIN-"+which
        verifier = h.DomainVerifier(core, domain)
        gateway = h.DomainGateway(root / "gateway.db", record, domain, gk, vk.public_key(), supervisor, create=True)
        stack.callback(gateway.close)
        endpoint = h.DomainEndpoint(root / "endpoint.db", record, domain, gk.public_key(),
                                    vk.public_key(), supervisor, sk, create=True)
        stack.callback(endpoint.close)

        challenge = verifier.challenge(10)
        inner = p.authenticate(challenge, vk.public_key(), h.label("CHALLENGE", domain))["core_challenge"]
        expected = "ACCEPT"
        noise = Noise()
        evidence = module.consume(inner, vk.public_key(), 20, rng, noise)
        receipt = h.evidence_envelope(record, domain, inner, evidence, holder)
        if verifier.submit(receipt, 40) != "PENDING":
            raise RuntimeError("unexpected verifier submission result")
        verdict = verifier.poll(core.logic.release_ms)
        inner_verdict = p.authenticate(verdict, vk.public_key(), h.label("VERDICT", domain))["core_verdict"]
        decision = p.authenticate(inner_verdict, vk.public_key(), "VERDICT-v1")["decision"]
        if decision != expected:
            raise RuntimeError("provider fixture did not produce the requested terminal verdict")
        action = endpoint.action
        current = p.Conditions(290, 290, 2, action.authority_epoch, p.digest(action.body()))
        if decision == "ACCEPT":
            permit = gateway.dispatch(receipt, verdict, current)
            endpoint.receive(permit, current)
            if endpoint.start(lambda: current, p.Actuator()) != "STARTED":
                raise RuntimeError("accepted provider session did not start")
        yield {"id": domain, "endpoint": endpoint, "gkey": gk, "skey": sk}, record, decision


class DirectionalBridge(MeasuredBridge):
    def __init__(self,provider,record,c,policy="directional"):
        age,lo,hi,sample,delivery,entry,old=c
        self.lo,self.hi,self.sample,self.policy=lo,hi,sample,policy
        # One preselected route, one mission endpoint journal shared by all its options.
        self.provider=provider
        domain=provider["id"]
        if (domain not in ("DOMAIN-A","DOMAIN-B") or
            provider["endpoint"].action!=h.local_action(record,domain)):
            raise ValueError("WRONG_DOMAIN")
        self.navigation=Navigation(age)
        self.temp=TemporaryDirectory()
        self.root,self.cfg=Path(self.temp.name),BASE
        self.gkey,self.skey=Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()
        ctx=record["action"]
        self.action=p.Action(action_id="CORRIDOR-"+ctx["handover_id"],route_id="ENTRY-"+domain,
                   aircraft_id=ctx["aircraft_id"],mission_id=ctx["mission_id"],
                   gate_deadline_ms=BASE.gate_deadline_ms,start_deadline_ms=BASE.start_deadline_ms,
                   nav_max_age_ms=BASE.nav_max_age_ms)
        self.supervisor=p.Supervisor(self.root/"aircraft-supervisor.sqlite",create=True)
        self.gateway=p.Journal(self.root/"corridor-gateway.sqlite",
                      {"role":"CORRIDOR_BRIDGE","action":self.action.body()},create=True)
        self.endpoint=self.open_endpoint(create=True)
        self.actuator,self.interface_events,self.pending_delivery=p.Actuator(),[],None
    def deliver_permit(self,seconds):
        # Precommit uses the full admissible age range, not the future sample.
        if self.policy=="directional" and 4+self.hi*.15-self.lo*.092>5:
            self.inhibit("GEOMETRY")
            return False
        return super().deliver_permit(seconds)
    def conditions(self,seconds,*,nav_valid=True,x=0.):
        current=super().conditions(seconds,nav_valid=nav_valid,x=x)
        age=(current.now_ms-current.sample_ms)/1000
        lo=self.lo*max(0,age-.004) if self.policy=="directional" else -self.hi*(age+.004)
        inside=(self.sample-2+lo>=self.action.entry_min_cm/100
                and self.sample+2+self.hi*(age+.004)<=self.action.entry_max_cm/100
                and self.action.altitude_min_cm/100<=BASE.altitude_m<=self.action.altitude_max_cm/100)
        return replace(current,region_valid=bool(inside))
def require(x):
    if not x: raise RuntimeError("test failed")
for which in ["A","B"]:
    with provider_session(which) as (provider,record,_):
        for policy in ["directional","symmetric"]:
            nstart=0
            for case in cases:
                if policy=="symmetric" and case[-1]: continue
                with DirectionalBridge(provider,record,case,policy) as b:
                    require(b.prepare_permit(.3) and b.deliver_permit(case[4]))
                    yes=b.start_action(case[5],True,0.)
                    require(yes==(policy=="directional"))
                    nstart+=int(yes)
                    if yes:
                        b.start_action(case[5],True,0.)
                        require(len(b.actuator.starts)==1)
            print(which,policy,nstart,flush=True)
        bad=list(cases[0])
        bad[1],bad[2]=0.,11.55
        with DirectionalBridge(provider,record,bad) as b:
            require(b.prepare_permit(.3) and not b.deliver_permit(.4))
            require(b.supervisor.epoch==1 and not b.actuator.starts)
            print(which,"unsafe precommit rejected",flush=True)
        for copies in [0,32,256]:
            for ablate in [False,True]:
                with DirectionalBridge(provider,record,cases[0]) as b:
                    require(b.prepare_permit(.3) and b.deliver_permit(.4))
                    b.inhibit("LINK_DOWN")
                    b.endpoint.close()
                    b.supervisor.close()
                    b.gateway.close()
                    b.gateway=p.Journal(b.root/"corridor-gateway.sqlite",
                         {"role":"CORRIDOR_BRIDGE","action":b.action.body()})
                    b.supervisor=p.Supervisor(b.root/"aircraft-supervisor.sqlite")
                    b.endpoint=b.open_endpoint(recover=True)
                    if ablate:
                        full=b.supervisor.require
                        b.supervisor.require=lambda old:full(b.supervisor.epoch)
                    require(not b.start_action(1.15,True,0.))
                    b.supervisor.restore(True)
                    require(b.supervisor.epoch==2)
                    for i in range(copies): b.deliver_permit(1.2)
                    require(not b.start_action(1.25,False,0.))
                    ok=b.start_action(1.30,True,0.)
                    require(ok==ablate and len(b.actuator.starts)==int(ablate))
                    print(which,copies,ablate,ok,flush=True)
