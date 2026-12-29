"""Mission-relative times in ms. Local signing and bus costs are design inputs."""
from math import ceil
AAG=4
BUS=1
CLOCK=2
GATE=12000

def dispatch(start, lag, aag=AAG, bus=BUS):
    if lag is None or lag==float('inf'):
        return (float('inf'),)*3
    proof=start+lag
    issue=max(300,ceil(proof+aag))
    return proof,issue,issue+bus

def feasible(start,lag,trip):
    _,issue,receive=dispatch(start,lag)
    return issue+CLOCK<GATE and receive<trip
