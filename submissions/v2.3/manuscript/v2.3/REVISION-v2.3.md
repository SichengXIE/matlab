# Quantum UAV v2.3 revision record

The source is the v2.2 release archive with SHA-256 8f68d166c73e58642a9b7638f749d98b03ff527e45d642b1cfa6bc94565cae6c. The earlier manuscript, evidence and archive remain separate.

| Review item | Change and evidence |
|---|---|
| A1 Event priority | III and S14-C. flight/signed.py orders receipt and trip, tests both input orders and rejects ties. Each of four schedules has 960 checks at each offset. Each refused permit is replayed after reopening and again after restoration. None and positive infinity issue no permit. |
| A2 Logical effect | Abstract, III, VI-F, Fig. 5 and Table S19. A pulse has zero modeled actuation latency. With unchanged pulse times an extra 1 ms would be late in 50/120 or 98/120 cases at the 2 or 1 ms step. Each grid has 12 near ties. See flight/timing.txt. |
| A3 Clock corners | S14 and Table S20. At each of two stages the 92 ms probes passed all 1,920 cases. At 96 ms, 480 stale receipts inhibited commitment and 480 separate final checks vetoed the action. These last 480 retained crossing traces count as unauthorized reaches. They are outside the nominal population map. See flight/clock.csv. |
| E1 Prose | S8 and S11 separate the refusal outcome and the two actuator response cases. |
| N1 Reserve | S12 maintains the planned distance boundary. The sampled reserve can exceed its lower bound, including by 0.014976 m at age zero for A=3. The v2.2 display S77 is now S49. |
| N2 Schedule | Abstract, IV and S11 distinguish the reference release time from transport delay. Moving hypothetical availability from 270 to 254 ms shifts the scalar crossing from 3.246 to 3.262 s. |
| N3 Comparison | VII and S12 identify the difference between a token lower bound and the isolation ceiling for each waiting rule. |
| N4 Cross-references | Unreferenced supplemental displays no longer carry numbers. The reserve calculation now has a direct citation. |
| N5 Figures | Figure 4 and Figure S4 enlarge the fixed-gate statistics and crossover inset. Figure 5 states the conditions used to assign entry. |

The control replay uses a model-based preview and the interpolated crossing as an offline check. Primary probabilities and crossing times are conditional on the original flight and communication assumptions. Neither the clock probes nor the added-delay calculations estimate a field distribution. The package contains archived persistence measurements. It does not retest the host or certify flight hardware.
