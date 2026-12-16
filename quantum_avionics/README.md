# Experiments and evidence / 实验与证据

| Location / 位置 | Purpose / 用途 |
| --- | --- |
| [reproduce](reproduce/) | Current paper scripts, dependencies and reference output / 当前论文脚本、依赖与参考输出 |
| [reproduce/frozen](reproduce/frozen/) | Original signed trajectories, timing probes and model results / 原始签名轨迹、时序探针与模型结果 |
| [supplementary/data](supplementary/data/) | Archived quantum, network and flight results / 量子、网络与飞行实验归档 |
| [data](data/) | Coupling and sensitivity calculations / 耦合与敏感性计算 |
| [evidence](evidence/) | [English report](evidence/gate_pareto_report_en.md) · [中文报告](evidence/gate_pareto_report_zh.md) |
| [figures](figures/) | [Current Fig. 2](figures/fig2_delay_map.tex) and earlier figure sets / 当前图 2 与早期图组 |
| [scripts](scripts/) | TikZ figure generator / TikZ 制图程序 |

## Commands / 运行命令

Run from this directory after installing [the dependencies](reproduce/requirements.txt). The generation commands may replace derived files. Use a clean checkout.<br>
安装[依赖](reproduce/requirements.txt)后在此目录执行。生成命令可能覆盖派生文件，建议使用干净的工作副本。

| Command / 命令 | Scope / 范围 |
| --- | --- |
| `make verify` | Paper replay and reference checks / 论文复现与参考结果核对 |
| `make check` | Archived counts and consistency / 归档计数与一致性 |
| `make test` | Regression tests / 回归测试 |
| `make extended test-extended` | Thresholds, lookup policies and actuator lag / 阈值、查表策略与执行器滞后 |
| `make replay figures` | Original coupling study and plots / 原始耦合研究与图表 |
| `make nature-figures` | Regenerate the earlier TikZ set / 重新生成早期 TikZ 图组 |

The [paper](../manuscript/Draf.tex) embeds its own figures. Use its captions for current numbering.<br>
[论文](../manuscript/Draf.tex)直接内嵌图形，最新编号以论文图注为准。
