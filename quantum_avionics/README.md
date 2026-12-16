# Quantum Avionics Corridor Admission — Simulation Code, Data & Figure Pipeline

本目录汇总了无人机走廊准入与跨域量子票据研究的**全部仿真源码、有限长容噪相干攻击界验证、单元测试、冻结实验数据、中文分析报告以及纯矢量 TikZ 绘图管线**（仅包含代码与公开数据，不含未投稿论文 `.tex`/`.pdf` 正文），与仓库根目录的 `run_geofence_1d.m` 并列存放。

## 一、核心代码与结果快速定位

| 研究模块 | 核心仿真 / 检查源码 | 冻结结果与数据入口 |
| --- | --- | --- |
| **1. 走廊准入、Pareto 与扩展压力** | `reproduce/uav_tase_manuscript_20261028/analysis/gate_comparison.py`<br>`reproduce/uav_tase_manuscript_20261028/analysis/gate_pareto.py`<br>`reproduce/uav_tase_manuscript_20261028/analysis/gate_pareto_figures.py`<br>`reproduce/evaluate_coupling.py`、`reproduce/evaluate_extended.py` | 原始轨迹与 Pareto 扫描：`reproduce/frozen/`<br>静态查表基线、前瞻入口包络检查与一阶制动爬坡压力：`data/extended_results.json`<br>中文报告与静态图：`evidence/gate_pareto_report_zh.md`、`evidence/fig1–fig3*.png` |
| **2. 跨域 BB84 服务与容噪阈值界** | `reproduce/uav_tase_manuscript_20261028/analysis/handover_simulation.py`<br>`reproduce/uav_tase_manuscript_20261028/analysis/handover_protocol.py`<br>`reproduce/uav_joint_assurance_20261028/experiments.py`<br>`reproduce/uav_joint_assurance_20261028/quantum.py`（含 `threshold_coherent_bound`、`accepts_threshold`） | 双启动对比与窗口扫描：`reproduce/frozen/handover_simulation.json`、`honest_window_scan.csv`<br>`(n, ℓ, QBER)` 耦合扫描与 1-qubit SDP 对偶核验：`data/extended_results.json`<br>全配置扫描：`supplementary/data/quantum_all_configurations.csv` |
| **3. 机载撤权原型与有界状态检查** | `reproduce/uav_joint_assurance_20261028/protocol.py`<br>`reproduce/uav_joint_assurance_20261028/state_model.py`<br>`reproduce/uav_tase_manuscript_20261028/analysis/session_corridor_bridge.py` | 36 次主机延迟与重启重放探针：`reproduce/frozen/software_probes.csv`<br>有界状态检查：`supplementary/data/model_results.json`<br>签名来源联调：`reproduce/frozen/execution_link_evidence.json` |
| **4. 调度隔离、故障与能量压力** | `reproduce/uav_joint_assurance_20261028/mission.py`<br>`reproduce/uav_joint_assurance_20261028/harness.py`、`run.py` | 调度超期：`reproduce/frozen/scheduling_results.json`<br>任务、断联与剩余能量：`supplementary/data/mission_results.json` |
| **5. 纯矢量 TikZ 制图管线** | `scripts/build_nature_figures.py`（零第三方依赖） | 绘图数据：`data/extracted_plot_data.json`、`data/extended_results.json`<br>7 张独立矢量图源码与预览入口：`figures/fig1–fig6`、`figS1`、`preview_all.tex` |

## 二、快速复现命令

```bash
cd quantum_avionics

# 1. 校验冻结归档 SHA-256 与全量一致性（仅需 Python 标准库）
make check

# 2. 复现 SDP 阈值对偶核验、(n, ℓ, QBER) 耦合前沿、静态查表基线、前瞻包络检查与制动爬坡压力（仅需 NumPy + SciPy）
make extended test-extended

# 3. 复现全部耦合评估、Matplotlib 资产与全量单元测试（需 reproduce/requirements.txt）
python3 -m pip install -r reproduce/requirements.txt
make replay figures check test

# 4. 重新生成 7 张纯矢量 TikZ 图并本地预览 PDF（需 pdflatex）
make nature-figures
cd figures && pdflatex preview_all.tex
```
