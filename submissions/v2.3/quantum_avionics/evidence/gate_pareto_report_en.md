# State-driven revocation and fixed timeouts / 状态驱动撤权与固定门限

2026-11-23 · [中文全文](gate_pareto_report_zh.md)

All 1,152 requests start 120 m from the boundary. The reaction budget is 150 ms and checks run every 50 ms. Permit issuance closes at 12 s and action start at 22 s. A previously issued permit can arrive after 12 s if it still precedes both revocation and contact. The grid includes drops, rejections and late deliveries.

## Fixed thresholds / 固定门限

| Policy | Unauthorized reaches | Timely entries |
| --- | ---: | ---: |
| 5.25 s | 0 | 216 |
| State-driven | 0 | 417 |
| 10.55 s | 300 | 432 |
| 12 s | 363 | 492 |

The state rule gains 201 entries or 17.45 percentage points over the best fixed timeout with no reaches. Matching its entry count requires at least 300 reaches with a single fixed timeout. The 441 sampled thresholds yield 36 distinct outcomes. Checking 73 exact regimes confirms eight frontier points. The state rule dominates three of them.

At constant speed, the first unsafe wait is D/v − τ − v/(2a). At 11 m/s and 1 m/s² this is 1157/220 s. Equality counts as contact. Full-grid checks at 5.25 and 10.55 s and selected checks at 50 ms navigation age gave 5,376 signed replays consistent with the analytical result.

[Frontier](fig1_fixed_threshold_pareto.png) · [Paired counts](paired_admissions.csv)

## Speed and timing / 速度与时序

Both policies admitted 354 requests. Only the 12 s rule admitted 138, only the state rule admitted 63, and neither admitted 597. The net change was −6.51 percentage points.

| Speed (m/s) | Fixed 12 s (%) | State (%) | Difference (pp) |
| --- | ---: | ---: | ---: |
| 6 | 43.75 | 65.63 | +21.88 |
| 7 | 43.75 | 53.13 | +9.38 |
| 8 | 43.75 | 32.81 | −10.94 |
| 9 | 43.75 | 25.00 | −18.75 |
| 10 | 43.75 | 21.88 | −21.88 |
| 11 | 37.50 | 18.75 | −18.75 |

At 2 m/s² the 12.05 and 12.00 s arrivals delimit an equal-admission band near 7.314–7.337 m/s. The 192 pairs at each speed from 7.31 to 7.34 in steps of 0.01 give +1.56, 0, 0 and −1.56 percentage points.

[Admission by speed](fig2_admission_by_speed.png) · [Decision phases](fig3_decision_phases.png) · [Events](../reproduce/frozen/fixed_12s_boundary_events.csv)

## Boundary events / 边界事件

The 363 contacts span 39 coordinates. Braking at 1 m/s² accounts for 111 and each other class for 84. Of these, 228 occur by the trip and 135 during braking. The state rule revokes earlier in every affected cell. At constant speed the actual sample age cancels when extrapolating position, leaving a 4 ms clock allowance. Ages above 96 ms violate the 100 ms upper bound. Acceleration or clock residuals can move the phase boundary. These counts apply to the equally weighted scalar grid.

## Reproduction / 复现

Use Python 3.12 in the [reproduction directory](../reproduce/) with its pinned dependencies.

    python -B -m uav_tase_manuscript_20261028.analysis.gate_pareto --input frozen/gate_trials.csv --output rerun
    python -B -m uav_tase_manuscript_20261028.analysis.gate_pareto_figures --output rerun
    python -B -m unittest uav_tase_manuscript_20261028.analysis.test_gate_pareto

The input SHA-256 is 76a3576c1f40ea60dff969cfe23943fc8a5313f533dd1dfee6b6cf5f4039f70a. The frozen archive includes 6,912 signed replays and exact rational threshold endpoints. A zero-step rounding correction for fractional speeds preserved all 2,304 original records. The original campaign reported 140 regression checks.
