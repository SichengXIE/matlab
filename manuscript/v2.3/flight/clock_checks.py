"""Signed interface probes on fixed 120 m cruise traces, not a new trip law."""
from itertools import product
from collections import Counter
import csv
from signed import DirectionalBridge, Navigation, provider_session, geometry, p, HERE

def trial(b, r, stage, nav):
    assert b.prepare_push()
    # Bound both 92 and 96 ms histories over all fresh corners. Precommit
    # must not use advance knowledge of which corner will occur at effect.
    b.precheck_lower_ms=84
    if stage=='receipt':
        b.navigation=nav
    ok=b.schedule(int(r['trip_ms']),421,float(r['v']))
    t=int(r['effect_ms'])/1000
    x=float(r['x'])
    if not ok:
        assert stage=='receipt' and b.interface_events[-1]['result']=='NAVIGATION_INVALID'
        assert b.supervisor.epoch==1 and b.endpoint.state=='READY'
        # A fresh retry cannot revive the queued permit.
        b.navigation=Navigation(96)
        assert not b.deliver_permit(.422) and not b.start_action(t,True,x)
        assert not b.actuator.starts
        return 'inhibit'
    b.navigation=Navigation(96)
    b.inside=geometry(r)
    def change_reading():
        if stage=='effect':
            b.navigation=nav
            b.inside=geometry(r,nav)
    try:
        status=b.endpoint.start(lambda:b.conditions(t,x=x),b.actuator,before_effect=change_reading)
    except p.Rejected as exc:
        assert stage=='effect' and str(exc)=='NAVIGATION_INVALID'
        assert b.endpoint.state=='INHIBITED_BEFORE_EFFECT'
        b.navigation=Navigation(96)
        b.inside=True
        assert not b.start_action(t,True,x) and not b.actuator.starts
        # Retaining the recorded cruise branch gives an unauthorized reach.
        assert float(r['x'])<=0<=float(r['post_x'])
        assert int(r['effect_ms'])<=float(r['crossing_ms'])
        return 'veto'
    assert status=='STARTED' and len(b.actuator.starts)==1 and b.inside
    return 'once'

def main():
    rows=[]
    for name in ('grid.csv','fine.csv'):
        with (HERE/name).open() as f:
            rows.extend(r for r in csv.DictReader(f) if r['policy']=='envelope')
    assert len(rows)==240
    counts=Counter()
    for domain in 'AB':
        with provider_session(domain) as (provider,record,_):
            for age,rx,src,stage in product((92,96),(-2,2),(-2,2),('receipt','effect')):
                nav=Navigation(age,rx,src)
                expected='once' if age+rx-src<=96 else ('inhibit' if stage=='receipt' else 'veto')
                for r in rows:
                    with DirectionalBridge(provider,record) as b:
                        outcome=trial(b,r,stage,nav)
                        assert outcome==expected,(r,nav,stage,outcome)
                        counts[age,rx,src,stage,outcome]+=1
    print('age_ms,rx_ms,src_ms,upper_ms,stage,result,count')
    assert len(counts)==16 and set(counts.values())=={480}
    for (age,rx,src,stage,outcome),n in sorted(counts.items()):
        print(age,rx,src,age+rx-src+4,stage,outcome,n,sep=',')

if __name__=='__main__':
    main()
