"""Recorded replications for physical probabilities and distributed timing."""

import math
import numpy as np

from .quantum import Noise, honest_single, interval, literature_bound, ticket_attack, zero_upper


def quantum_scan(seed=1729, replications=20, trials=10000):
    rows=[]
    noise_cases=[("ideal",Noise())]
    for parameter in ("depolarizing","phase_flip","erasure"):
        noise_cases.extend((f"{parameter}_{p}",Noise(**{parameter:p})) for p in (.001,.01,.05))
    for case_id,(name,noise) in enumerate(noise_cases):
        for n in (1,8,32,64,128,256):
            ph=honest_single(noise)**n
            honest=[]
            for r in range(replications):
                rng=np.random.default_rng(np.random.SeedSequence([seed,case_id,n,r,0]))
                honest.append(int(rng.binomial(trials,ph)))
            for strategy_id,strategy in enumerate(("FORWARD_REPLACE","Z_MEASURE_PREPARE",
                                                    "BREIDBART_MEASURE_PREPARE","JOINT_INPUT_REFERENCE")):
                q=ticket_attack(strategy,n,noise)
                by_seed=[]
                for r in range(replications):
                    rng=np.random.default_rng(np.random.SeedSequence([seed,case_id,n,r,strategy_id+1]))
                    by_seed.append(rng.multinomial(trials,q.ravel()).tolist())
                counts=np.sum(by_seed,axis=0).astype(int).tolist()
                total=replications*trials
                pa=(counts[2]+counts[3])/total
                pb=(counts[1]+counts[3])/total
                rows.append({"noise_case":name,"noise":noise.__dict__,"n":n,"attack_strategy":strategy,
                             "attack_class":"JOINT_INPUT_RELAXATION" if strategy_id==3 else "LOCAL_RESPONSE_PRODUCT_STRATEGY",
                             "physical_exact_q":q.tolist(),"counts_q00_q01_q10_q11":counts,
                             "replication_counts":by_seed,"trials":total,"q11_empirical":counts[3]/total,
                             "q11_wilson_95":interval(counts[3],total),
                             "zero_count_one_sided_95":zero_upper(total) if counts[3]==0 else None,
                             "marginal_a":pa,"marginal_b":pb,
                             "p_b_given_a":counts[3]/(counts[2]+counts[3]) if pa else None,
                             "p_a_given_b":counts[3]/(counts[1]+counts[3]) if pb else None,
                             "honest_exact":ph,"honest_replication_counts":honest,
                             "honest_observed":sum(honest)/total,"epsilon_joint_upper_bound":literature_bound(n),
                             "bound_evidence":"LITERATURE_THEOREM_UNDER_MATCHED_TIMED_WRAPPER_ASSUMPTIONS"})
    return {"seed":seed,"replications":replications,"trials_per_replication":trials,
            "sampling":"exact product-state Born distribution, multinomial sampling",
            "interval_method":"WILSON_SCORE_APPROXIMATE_95; zero-event one-sided exact binomial upper separately",
            "hardware_measured":False,"rows":rows}


def concurrent_window(seed=1729, replications=20, trials=10000):
    rows=[]
    n=64
    q=ticket_attack("JOINT_INPUT_REFERENCE",n)
    for sync_ms in (0,100,500,1000,3000,10000):
        totals={name:0 for name in ("PKI_POP_LOCAL","CENTRAL_ATOMIC","TRUSTED_ONE_TIME","SINGLE_OWNER","QMT_TIMED_REFERENCE")}
        eligibility=0
        seed_counts=[]
        for r in range(replications):
            rng=np.random.default_rng(np.random.SeedSequence([seed,r,54]))
            # Same trajectories for every synchronization configuration.
            uplinks=rng.uniform(10,60,(2,trials))
            downlinks=rng.uniform(10,60,(2,trials))
            starts=np.vstack((np.zeros(trials),rng.uniform(0,300,trials)))
            decisions=starts+2*(uplinks+downlinks)+8
            arrived=(rng.random((2,trials))>=.05)&(rng.random((4,2,trials))>=.02).all(axis=0)
            gap=np.abs(decisions[0]-decisions[1])
            classical_both=arrived.all(axis=0)&(gap<sync_ms)
            counts={"PKI_POP_LOCAL":int(classical_both.sum()),
                    "CENTRAL_ATOMIC":0,"TRUSTED_ONE_TIME":0,"SINGLE_OWNER":0}
            # The central check-and-spend, non-copyable trusted state and unique
            # owner mechanisms admit at most one branch, not a fitted risk value.
            for name in ("CENTRAL_ATOMIC","TRUSTED_ONE_TIME","SINGLE_OWNER"):
                spent=np.zeros(trials,dtype=bool)
                owner=0
                accepted=np.zeros((2,trials),dtype=bool)
                for branch in (0,1):
                    eligible=arrived[branch] & (~spent)
                    if name=="SINGLE_OWNER":
                        eligible &= branch==owner
                    accepted[branch]=eligible
                    spent |= eligible
                counts[name]=int(accepted.all(axis=0).sum())
            outcomes=rng.choice(4,size=trials,p=q.ravel())
            evidence_arrival=starts+2*uplinks+downlinks+8+n*.02
            clock_errors=rng.uniform(-2,2,(2,trials))
            submitted=arrived & (evidence_arrival+clock_errors<250)
            both=submitted.all(axis=0)
            eligibility+=int(both.sum())
            release_times=258-clock_errors+rng.uniform(0,10,(2,trials))
            sync_not_arrived=np.abs(release_times[0]-release_times[1])<sync_ms
            counts["QMT_TIMED_REFERENCE"]=int(((outcomes==3)&both&sync_not_arrived).sum())
            seed_counts.append(counts)
            for k,v in counts.items():
                totals[k]+=v
        total=replications*trials
        for name,count in totals.items():
            rows.append({"scheme":name,"sync_delay_ms":sync_ms,"dual_count":count,"trials":total,
                         "dual_rate":count/total,"wilson_95":interval(count,total),
                         "zero_count_one_sided_95":zero_upper(total) if count==0 else None,
                         "reference_joint_upper":literature_bound(n) if name=="QMT_TIMED_REFERENCE" else None})
    return {"seed":seed,"replications":replications,"trials_per_replication":trials,
            "n":n,"rows":rows,"last_sync_replication_counts":seed_counts,
            "last_sync_eligible":eligibility,
            "scope":"One preassigned token and two honest verifiers; malicious holder for PoP; quantum joint-input relaxation as reference.",
            "classical_zero_scope":"Configured atomic/trusted-state/unique-owner models, not arbitrary implementations."}
