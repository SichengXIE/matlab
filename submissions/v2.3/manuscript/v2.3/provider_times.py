"""Separate eventual infrastructure starts from receipt by a common 500 ms horizon."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'quantum_avionics/reproduce'))
from uav_tase_manuscript_20261028.analysis import handover_simulation as h

counts={k:np.zeros(2,dtype=int) for k in h.SCHEMES}
for rep in range(20):
    s=h.streams(rep)
    for k in h.SCHEMES:
        rng=np.random.default_rng([1729,rep,7])
        ok=h.honest_start(s,k,rng)
        t=s['submitted'] if k=='pki_pop_local' else s['release']
        if k=='atomic_center':
            t=t+s['center_request']
        start=h.start_path(s,k,t)['start_at'][0]
        counts[k]+=[ok.sum(),(ok&(start<=500)).sum()]
for k,(all_starts,early) in counts.items():
    assert early<=all_starts and (early==all_starts or k=='atomic_center')
    print(k,all_starts,early,early/2000)
