"""Replay 120 m traces at the Ed25519/SQLite interface in two fresh processes."""
import csv
import os
import sys
import subprocess
import json
from pathlib import Path
import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]/'quantum_avionics/reproduce'))
# Narrow copy of the selected-route fixture in signed_integration.py, which runs
# an unrelated replay on import. Only the aircraft checks below are new.
import secrets
sys.path.insert(0,str(HERE.parent))
from timeline import dispatch
from contextlib import ExitStack,contextmanager
from tempfile import TemporaryDirectory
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

        nonce = secrets.token_bytes(16)
        request = p.sign(gk, "STATUS-QUERY-v1", {"action_id":endpoint.action.action_id,"nonce":nonce})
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
        proof=endpoint.query(request,gk.public_key())
        yield {"nonce":nonce, "proof":proof, "id": domain, "endpoint": endpoint, "gkey": gk, "skey": sk}, record, decision


class DirectionalBridge(MeasuredBridge):
    def __init__(self,provider,record,root=None):
        # One preselected route, one mission endpoint journal shared by all its options.
        self.provider=provider
        domain=provider["id"]
        if (domain not in ("DOMAIN-A","DOMAIN-B") or
            provider["endpoint"].action!=h.local_action(record,domain)):
            raise ValueError("WRONG_DOMAIN")
        self.earliest=float("inf")
        self.inside=False
        self.navigation=Navigation(96)
        self.precheck_lower_ms=92
        self.temp=TemporaryDirectory()
        self.root,self.cfg=root or Path(self.temp.name),BASE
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
    def prepare_push(self,lag=126):
        proof_ms,issue,self.earliest = dispatch(290,lag)
        if not np.isfinite(proof_ms):
            # A missing packet does not create a receive or signing event.
            return False
        self.interface_events.append(dict(time_s=proof_ms/1000,event='PROOF_PUSH'))
        seconds=issue/1000
        try:
            current = replace(self.conditions(seconds), region_valid=True)
            p.check(self.action, current, gate=True)
            self.supervisor.require(self.supervisor.epoch)
            action_id = self.provider["endpoint"].action.action_id
            nonce = self.provider['nonce']
            proof = self.provider['proof']
            status = p.authenticate(proof, self.provider["skey"].public_key(), "STATUS-RESPONSE-v1")
            if (status.get("action_id") != action_id or status.get("nonce") != nonce
                    or status.get("status") != "STARTED"):
                raise p.Rejected("SELECTED_SESSION_REQUIRED")
            with self.gateway.db:
                if self.gateway.state == "READY":
                    raw = p.sign(self.gkey, "ACTION-PERMIT-v1", {
                        "version": 1, "action": self.action.body(), "gate_epoch": self.supervisor.epoch,
                        "session_action_id": action_id, "session_status": proof})
                    self.gateway.set("DISPATCHED", raw)
                self.pending_delivery = self.gateway.data
            outcome = "ISSUED"
        except p.Rejected as exc:
            outcome = str(exc)
        self.interface_events.append({"time_s": seconds, "event": "PERMIT_ISSUE", "result": outcome})
        return outcome == "ISSUED"

    def deliver_permit(self,seconds):
        if round(seconds*1000)<self.earliest:
            return False
        return super().deliver_permit(seconds)

    def schedule(self, trip_ms, receipt_ms, speed, *, receipt_first=False):
        """Run the pending flight's trip and optional delivery in logical time.

        Insertion order is a test input. Earlier valid receipt commits the route
        and disarms the pending trip. At equality the brake event runs first.
        """
        events=[(trip_ms,'trip')]
        if receipt_ms is not None:
            events.append((receipt_ms,'receipt'))
        if receipt_first:
            events.reverse()
        if self.endpoint.state!='READY' or any(type(t) is not int for t,_ in events):
            raise ValueError('expected pending flight and integer millisecond ticks')
        for t,kind in sorted(events,key=lambda event:(event[0],event[1]!='trip')):
            if kind=='trip':
                if self.endpoint.state=='READY' and self.supervisor.state=='HEALTHY':
                    self.inhibit('BRAKE_AT_TRIP')
                    self.interface_events.append(dict(time_s=t/1000,event='BRAKE_AT_TRIP'))
            else:
                self.deliver_checked(t/1000,.95*speed,1.05*speed)
        return self.endpoint.state=='RECEIVED'

    def deliver_checked(self,now,lo,hi):
        # For cross-track and altitude the nominal crossing center may be offset.
        # Reserve +/-0.5 m laterally and +/-0.25 m vertically for tracking.
        lower=self.precheck_lower_ms/1000
        if not (0<=lo<=hi and 4+.15*hi-lower*lo<=5 and
                .5+2+.24<=5 and .25+1+.12<=2):
            self.inhibit('GEOMETRY')
            return False
        ok=self.deliver_permit(now)
        if not ok and self.interface_events[-1].get('result')=='NAVIGATION_INVALID':
            self.inhibit('STALE_AT_RECEIPT')
        return ok

    def conditions(self,seconds,*,nav_valid=True,x=0.):
        current=super().conditions(seconds, nav_valid=nav_valid,x=x)
        return replace(current,region_valid=self.inside)

def geometry(r,nav=Navigation(96)):
    # +/-1 m cross-track, +/-0.5 m altitude, relative to 20 m nominal.
    v=float(r['v'])
    lo,hi=.95*v,1.05*v
    assert nav.true_age_ms in (92,96)
    tag='sample92_' if nav.true_age_ms==92 else 'sample_'
    assert int(r[tag+'ms'])+nav.true_age_ms==int(r['effect_ms'])
    x,y,z=(float(r[tag+axis]) for axis in 'xyz')
    upper=nav.age_upper_ms(BASE)/1000
    lower=max(0.,upper-4*BASE.clock_error_ms/1000)
    if upper>BASE.nav_max_age_ms/1000:
        return False
    actual=[float(r[axis]) for axis in 'xyz']
    assert lo<=float(r['min_v'])<=float(r['max_v'])<=hi
    assert float(r['max_vy'])<=1.2 and float(r['max_vz'])<=.6
    assert abs(actual[1])<=.5 and abs(actual[2])<=.25
    box=[(x-2+lo*lower,x+2+hi*upper),
         (y-1-1.2*upper,y+1+1.2*upper),(z-.5-.6*upper,z+.5+.6*upper)]
    assert all(a-1e-9<=t<=b+1e-9 for (a,b),t in zip(box,actual))
    return all(-w<=a<=b<=w for (a,b),w in zip(box,(5,5,2)))

def prepare(root):
    metrics={k:dict(A=0,B=0) for k in ('timely_once','tie_blocked','late_blocked','lost_unissued')}
    policy=os.environ.get('UAV_REPLAY_POLICY','envelope')
    sources=('grid.csv','fine.csv') if policy=='envelope' else ('sensitivity.csv',)
    rows=[]
    for source in sources:
        with (HERE/source).open() as f:
            rows.extend(r for r in csv.DictReader(f) if r['policy']==policy)
    assert all(sum(float(r['dt'])==dt for r in rows)==120 for dt in (.001,.002))
    for domain in ('A','B'):
        with provider_session(domain) as (provider,record,_):
            for missing in (None,float('inf')):
                with DirectionalBridge(provider,record) as b:
                    assert not b.prepare_push(missing)
                    assert b.pending_delivery is None and b.gateway.state=='READY'
                    assert not b.interface_events and not b.deliver_permit(.421)
                    assert not b.schedule(int(rows[0]['trip_ms']),None,float(rows[0]['v']))
                    assert b.supervisor.epoch==1 and not b.actuator.starts
                    metrics['lost_unissued'][domain]+=1
            for lag,valid in ((11703,True),(11704,False)):
                with DirectionalBridge(provider,record) as b:
                    b.inside=False
                    assert b.prepare_push(lag)==valid
            with DirectionalBridge(provider,record) as b:
                b.inside=False
                assert b.prepare_push()
                assert not b.deliver_checked(.420,5.7,6.3)
                assert b.deliver_checked(.421,5.7,6.3)
            with DirectionalBridge(provider,record) as b:
                b.inside=False
                assert b.prepare_push()
                assert not b.deliver_checked(.500,0.,11.55)
                assert b.supervisor.epoch==1 and not b.actuator.starts
            for index,r in enumerate(rows):
                trip=int(r['trip_ms'])
                entry=int(r['effect_ms'])
                assert 420<trip<entry<21998
                x=float(r['x'])
                assert x<=0<=float(r['post_x']) and entry<=float(r['crossing_ms'])
                assert int(r['sample_ms'])==entry-96
                for offset in (-1,0,1):
                    for reverse in (False,True):
                        # Every ordering starts with an independent set of journals.
                        path=root/f'{domain}-{index}-{offset}-{int(reverse)}' if offset>=0 else None
                        if path:
                            path.mkdir()
                        with DirectionalBridge(provider,record,path) as b:
                            assert b.prepare_push()
                            accepted=b.schedule(trip,trip+offset,float(r['v']),receipt_first=reverse)
                            assert accepted==(offset<0)
                            assert b.supervisor.epoch==int(offset>=0)
                            if not accepted:
                                assert b.interface_events[-1]['result']=='SUPERVISOR_INHIBIT_OR_OLD_EPOCH'
                            b.inside=geometry(r)
                            assert b.start_action(entry/1000,True,x)==accepted
                            b.start_action(entry/1000,True,x)
                            assert len(b.actuator.starts)==int(accepted)
                            metrics[{-1:'timely_once',0:'tie_blocked',1:'late_blocked'}[offset]][domain]+=1
                            if path:
                                info=dict(action=b.action.body(),trip=trip,entry=entry,domain=domain,
                                          provider_id=provider['endpoint'].action.action_id,
                                          gateway=b.gkey.public_key().public_bytes_raw(),
                                          provider=provider['skey'].public_key().public_bytes_raw())
                                (path/'context').write_bytes(p.encode(info))

    (root/'metrics.json').write_text(json.dumps(metrics))

def recover(root):
    from uav_tase_manuscript_20261028.analysis.session_corridor_bridge import CorridorEndpoint
    counts={'A':0,'B':0}
    metrics=json.loads((root/'metrics.json').read_text())
    for path in sorted(q for q in root.iterdir() if q.is_dir()):
        info=p.decode((path/'context').read_bytes())
        action=p.Action(**info['action'])
        supervisor=p.Supervisor(path/'aircraft-supervisor.sqlite')
        gateway=p.Journal(path/'corridor-gateway.sqlite',{'role':'CORRIDOR_BRIDGE','action':action.body()})
        endpoint=CorridorEndpoint(path/'corridor-endpoint.sqlite',action,Ed25519PublicKey.from_public_bytes(info['gateway']),
                    supervisor,Ed25519PrivateKey.generate(),session_action_id=info['provider_id'],
                    session_public=Ed25519PublicKey.from_public_bytes(info['provider']),recover=True)
        assert supervisor.epoch==1 and endpoint.state=='READY'
        actuator=p.Actuator()
        for offset in (200,250):
            if offset==250:
                supervisor.restore(True)
                assert supervisor.epoch==2
            now=info['trip']+offset
            current=p.Conditions(now,now-96,2,action.authority_epoch,p.digest(action.body()))
            try:
                endpoint.receive(gateway.data,current)
            except p.Rejected as exc:
                assert str(exc)=='SUPERVISOR_INHIBIT_OR_OLD_EPOCH'
            else:
                raise AssertionError('stale delivery')
            assert endpoint.start(lambda:current,actuator)=='READY' and not actuator.starts
        counts[info['domain']]+=1
        for obj in (endpoint,supervisor,gateway):
            obj.close()
    assert counts=={'A':960,'B':960}
    print(json.dumps(dict(**metrics,reopened_blocked=counts,
                          restored_blocked=counts,stale_starts=0),indent=2))

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if len(sys.argv)==1:
        with TemporaryDirectory() as root:
            for stage in ('prepare','recover'):
                subprocess.run([sys.executable,'-B',__file__,stage,root],check=True)
    else:
        {'prepare':prepare,'recover':recover}[sys.argv[1]](Path(sys.argv[2]))
