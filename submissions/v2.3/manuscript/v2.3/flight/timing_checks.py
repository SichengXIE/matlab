"""Fixed-pulse latency sensitivity, signed clock summary and release-time control."""
import csv
from collections import Counter
from crossing import crossing_ms, advance
from phase import HERE, load, m
import numpy as np

class Linear:
    """Constant-velocity step fixture in SI units for the same preview code."""
    def __init__(self,dt,x):
        from types import SimpleNamespace
        self.params=SimpleNamespace(dt_phys=dt)
        self.t=1.
        self.p=np.array([x,0.,0.])
        self.v=np.array([8.,0.,0.])
        self.R,self.omega,self.cmd_queue=np.eye(3),np.zeros(3),[]
        self.hist_p=[self.p-self.v*((round(1/dt)-i)*dt) for i in range(round(1/dt)+1)]
    def cruise_command(self,speed):
        return ()
    def step_with_cmd(self):
        self.p+=self.params.dt_phys*self.v
        self.t+=self.params.dt_phys
    def sample_delayed_state(self,seconds):
        return self.hist_p[round((self.t-seconds)/self.params.dt_phys)],None

def check_contact():
    for dt in (.001,.002):
        for fraction in (1.,.375):
            flight=Linear(dt,-8*dt*fraction)
            tick,x,sample,root=advance(flight,8.,8.4)
            assert tick==1000 and x[0]<0<=flight.p[0]
            assert abs(root-(1000+fraction*dt*1000))<1.e-8
            assert abs(x[0]-sample[0]-.768)<1.e-10
        assert advance(Linear(dt,-8*dt*1.5),8.,8.4) is None
        assert crossing_ms(1.,dt,0.,8*dt,8.,8.)==1000

def main():
    check_contact()
    print('PASS on-grid, interior, previous-step and left-end contact checks')
    table=[]
    for name in ('grid.csv','fine.csv'):
        rows=[r for r in load(name) if r['policy']=='envelope']
        gap=np.array([r['crossing_ms']-r['effect_ms'] for r in rows])
        assert len(rows)==120 and min(gap)>=0
        step=round(rows[0]['dt']*1000)
        eps=1.e-6
        values=[step,int(sum(gap<=eps))]+[int(sum(gap<delay-eps)) for delay in (0,.1,.5,1)]
        print('dt, near, late for 0/0.1/0.5/1 ms',*values,'slack range ms',min(gap),max(gap))
        table.append(' & '.join(map(str,values))+r' \\')
    (HERE/'delay_rows.tex').write_text('\n'.join(table)+'\n\\bottomrule\n')
    with (HERE/'clock.csv').open() as f:
        records=list(csv.DictReader(f))
    assert len(records)==16
    table=[]
    for age in (92,96):
        for stage in ('receipt','effect'):
            rows=[r for r in records if int(r['age_ms'])==age and r['stage']==stage]
            assert {(int(r['rx_ms']),int(r['src_ms'])) for r in rows}=={(-2,-2),(-2,2),(2,-2),(2,2)}
            counts=Counter()
            for r in rows:
                assert int(r['upper_ms'])==age+int(r['rx_ms'])-int(r['src_ms'])+4
                counts[r['result']]+=int(r['count'])
            assert sum(counts.values())==1920
            table.append(f"{age} & {stage.capitalize()} & {counts['once']} & {counts['inhibit']} & {counts['veto']}"+r' \\')
    (HERE/'clock_rows.tex').write_text('\n'.join(table)+'\n\\bottomrule\n')
    # Shift only the availability time of the secondary release. Near the
    # crossing both releases arrive strictly after local private evaluation.
    primary=m.integrated(m.TRIP,m.FIRST,0,0)
    for start in (270,254):
        second=m.ground_law(start+32,(50,4,60,4))
        def diff(delay):
            return 100*((m.H-.5)*primary-.5*m.integrated(m.TRIP,second,delay,0))
        first=m.compare()[2]+270-start
        assert diff(first-1)<=0<diff(first)
        print('availability ms, crossover ms, gap at 3250 ms in pp',start,first,diff(3250))
    # S12: equality with the planned boundary need not exhaust the reserve.
    extra=1.5*(.100**2-.004**2)
    assert abs(extra-.014976)<1.e-12
    print('S12 reserve beyond the bound at zero age and A=3 (m)',extra)

if __name__=='__main__':
    main()
