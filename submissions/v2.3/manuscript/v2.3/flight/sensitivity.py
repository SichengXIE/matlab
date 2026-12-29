"""Paired envelope and reaction-time perturbations at both resolutions."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from simulate import GRID, trajectory

POLICIES = ('compact','serial','serial_compact')

if __name__ == '__main__':
    names = [p+s for p in POLICIES for s in ('','_pitch20')]
    with ProcessPoolExecutor(max_workers=5) as pool:
        jobs = [(cell,dt,*names) for dt in (.002,.001) for cell in GRID]
        for i,rows in enumerate(pool.map(trajectory,jobs)):
            if i==0:
                writer=csv.DictWriter(sys.stdout,fieldnames=rows[0],lineterminator='\n')
                writer.writeheader()
            writer.writerows(rows)
            sys.stdout.flush()
