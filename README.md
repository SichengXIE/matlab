# Deadline-Constrained Exclusive Corridor Admission for UAVs: Quantum Authorization and Recoverability-Aware Avionics

**截止时间约束下的无人机排他性走廊准入：量子授权与可恢复性感知航电系统**

[Paper / 论文](manuscript/Draf.tex) · [Reproduction / 复现](quantum_avionics/reproduce/) · [Experiments / 实验](quantum_avionics/) · [MATLAB / 一维仿真](matlab/)

How long can an aircraft wait for two providers to agree before it must brake? This study connects ground-based quantum authorization to a classical flight controller. It distinguishes duplicate provider starts from physical corridor entry.

飞机在必须制动前，还能等两家服务商协调多久？本研究将地面量子授权与经典飞控连接起来，分别评估服务域重复启动和飞机实际进入走廊两类事件。

## Results and scope / 结果与适用范围

| Scenario / 场景 | Result / 结果 |
| --- | --- |
| Providers isolated through the last useful start, 1% duplicate budget / 在最后有效启动时刻前持续断联，双启动预算为 1% | Lower of two entry rates, classical ceiling 19.81%, quantum lower bound 30.88% / 两域准入率取较低值，经典上界 19.81%，量子下界 30.88% |
| Signed release after 1 s of propagation, 120 m approach / 签名释放传播 1 秒，初距 120 米 | Simulated quantum gain over randomized priority of 0.2645 percentage points / 量子方案相对随机优先方案的模拟增益为 0.2645 个百分点 |
| Nominal flight grid / 名义飞行网格 | State-driven gate 417 vs. best fixed gate 216 admissions with zero unauthorized reaches in 1,152 cases / 1,152 组工况下，两者均无未授权触界，状态门准入 417 次，最佳固定门 216 次 |

The bounds assume identical approaches, a fixed waiting policy and the paper’s transport model. Evidence includes mathematical proofs, simulation and signed software tests. Flight trials and physical quantum memories remain untested.

上述界限假设两条航线的进近条件相同，等待策略固定，并采用论文的传输模型。证据包括数学证明、仿真和签名软件测试，尚未开展实飞或物理量子存储验证。

## Quick start / 快速开始

From the repository root with Python 3.12 and a virtual environment activated, run the following commands.<br>
在仓库根目录激活 Python 3.12 虚拟环境后执行以下命令。

```sh
python -m pip install -r quantum_avionics/reproduce/requirements.txt
python quantum_avionics/reproduce/verify_replays.py
make -C quantum_avionics test PYTHON=python
```

For the manuscript, use [the build instructions](manuscript/). For the separate command governor experiment, run `run_geofence_1d` in MATLAB.<br>
论文编译方法见[正文目录](manuscript/)。独立指令调节器实验可在 MATLAB 中执行 `run_geofence_1d`。
