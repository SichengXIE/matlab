# 状态驱动撤权门与固定阈值的 Pareto 对照

2026-11-23

**在同一批 1,152 组工况里，状态驱动门以零次无许可到达边界实现 36.20% 按时准入。最佳零越界固定门为 18.75%，相差 17.45 个百分点。** 固定门若要达到或超过状态门的准入数，最少出现 300 次无许可到达边界。

## 1. 固定阈值前沿

沿用 120 m 初始间距、150 ms 反应预算、50 ms 飞控检查周期和同一签名授权链。每个门限使用原始 1,152 个请求，保留丢失、上游拒绝和迟到。只改变机载等待多久才撤权。许可签发截止仍为 12 s，动作开始截止仍为 22 s。有效许可在门限或物理到达边界之前送达才可按时准入。12 s 之后可以使用此前签发且符合动作期限的许可。

| 策略 | 本地撤权时刻 | 无许可到达边界 | 按时准入 |
| --- | ---: | ---: | ---: |
| 最佳零越界固定门 | 5.25 s 是最晚的 50 ms 对齐门限 | 0 | 216/1,152（18.75%） |
| 状态驱动撤权 | 根据当前距离、速度和制动下界决定 | 0 | 417/1,152（36.20%） |
| 达到状态门准入数的最低越界固定门 | 10.55 s 是第一个 50 ms 对齐门限 | 300 | 432/1,152（37.50%） |
| 原固定门 | 12.00 s | 363 | 492/1,152（42.71%） |

扫描从 0 s 到 22 s 的 441 个固定门限，共产生 36 个不同的（越界数、准入数）组合。按送达事件和制动边界将连续时间划分为 73 个点或开区间，逐一重算后得到同样的 8 个固定前沿点。状态门严格支配其中 3 个，并成为合并比较中的一个非支配点。其余 5 个固定前沿点提供更高的准入率，也都有越界事件。

若没有成功准入，固定门在时刻 \(T\) 撤权后的停止位置由原匀速进近与恒减速模型给出。按无许可到达或越过边界计数，该工况首次出现越界风险的等待时刻为

\[
T_{\mathrm{reach}}(v,a)=\frac{D_0}{v}-\tau_f-\frac{v}{2a}.
\]

连续时间下，最先约束固定门的是 11 m/s、1 m/s² 工况，\(T_{\mathrm{reach}}=1157/220\approx 5.25909\) s。该时刻已到达边界，因此零越界固定门须严格早于它。5.25 s 和 10.55 s 各用全部 1,152 案例复跑签名闭环。其余前沿点、5.30 s 边界复核和原 12 s 门用全部 50 ms 导航年龄案例复跑。5,376 条固定门复跑记录与解析判定逐条一致。

[图 1　固定阈值 Pareto 前沿](fig1_fixed_threshold_pareto.png)

## 2. 配对准入与闭合速度

| 固定 12 s 门 | 状态门按时准入 | 状态门未按时准入 |
| --- | ---: | ---: |
| 按时准入 | 354 | 138 |
| 未按时准入 | 63 | 597 |

状态门新增 63 次准入，同时失去固定 12 s 门准入的 138 次，净少 75 次（−6.51 pp）。这项净差来自闭合速度分层的双向变化。与同为零越界的固定门相比，状态门则多准入 201 次。

| 闭合速度 | 固定 12 s 门 | 状态门 | 状态门减固定门 |
| ---: | ---: | ---: | ---: |
| 6 m/s | 43.75% | 65.63% | +21.88 pp |
| 7 m/s | 43.75% | 53.13% | +9.38 pp |
| 8 m/s | 43.75% | 32.81% | −10.94 pp |
| 9 m/s | 43.75% | 25.00% | −18.75 pp |
| 10 m/s | 43.75% | 21.88% | −21.88 pp |
| 11 m/s | 37.50% | 18.75% | −18.75 pp |

每档速度有 192 个请求。7–8 m/s 区间按 0.01 m/s 细扫显示两个离散换号断点。原标量模型在 **约 7.314–7.337 m/s** 出现等准入区间，两个边界分别由 2 m/s² 制动工况中的 12.05 s 和 12.00 s 送达触发。签名闭环复跑覆盖 7.31、7.32、7.33、7.34 m/s 的各 192 对，差值依次为 **+1.56、0、0、−1.56 pp**。

[图 2　准入率随闭合速度变化](fig2_admission_by_speed.png) · [配对数据 CSV](paired_admissions.csv)

## 3. 决策相位与 363 次边界事件

按保证制动减速度分成 4 个面板，并在真实发生边界事件的 39 个实验坐标上保留重数。1 m/s² 面板有 111 次，其余三个面板分别有 84 次，合计 363 次。228 次在固定门触发时或更早已到达边界，135 次发生在触发之后。所有 363 次都落在状态门会提前撤权的相位。图中的虚线给出无成功准入时固定门达到边界的速度阈值。

在名义时钟和匀速进近下，导航位置是 \(x_0+v(t-\tau)\)，年龄上界为 \(\tau^+=\tau+4\,\mathrm{ms}\)。用年龄上界外推位置时，\(\tau\) 项抵消，仍保留 4 ms 时钟裕量。因而在有效年龄区间内，决定提前撤权的主要变量是闭合速度和保证制动能力，相位边界竖直。真实年龄超过 96 ms 时，年龄上界超过 100 ms，两种门都触发时效保护。加速段或额外时钟残差可改变这个相位边界。本图使用原试验的名义匀速与时钟条件。

[图 3　闭合速度与导航年龄决策相位图](fig3_decision_phases.png) · [363 条边界事件](../reproduce/frozen/fixed_12s_boundary_events.csv)

## 可放入正文的结果表述

> Across 1,152 matched cases, the state-dependent gate achieved 417 timely admissions with zero unauthorized boundary reaches. The best fixed threshold with zero reaches admitted 216 cases. A fixed threshold that attained at least 417 admissions incurred at least 300 reaches. Relative to the 12 s reference, the state-dependent gate gained 63 admissions and ceded 138. The admission difference changed sign with closing speed. The phase analysis locates all 363 reaches of the 12 s reference in operating conditions where the state-dependent gate revokes earlier.

这里的 Pareto 比较以同一确定性一维仿真、同一工况权重和单个全局固定等待时长为范围。相位图展示保持共同签名规则后的物理后果，兼顾到达边界和越界。工况计数适合作为模型对照结果。

## 复现

在 quantum_avionics/reproduce 目录使用 Python 3.12 和 requirements.txt 的依赖版本运行以下命令。

    python -m pip install -r requirements.txt
    python -B -m uav_tase_manuscript_20261028.analysis.gate_pareto --input frozen/gate_trials.csv --output rerun
    python -B -m uav_tase_manuscript_20261028.analysis.gate_pareto_figures --output rerun
    python -B -m unittest uav_tase_manuscript_20261028.analysis.test_gate_pareto

输入 gate_trials.csv 的 SHA-256 为 76a3576c1f40ea60dff969cfe23943fc8a5313f533dd1dfee6b6cf5f4039f70a。signed_replay.csv 保留新增的 6,912 条签名闭环记录。fixed_continuous_regimes.csv 保存连续门限的精确有理数端点。小数速度复跑修正了到达入口后浮点残差造成的零步长，原 2,304 条主记录按相同逻辑重现，140 项回归测试通过。
