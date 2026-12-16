# Deadline-constrained corridor admission / 截止时间约束下的走廊准入

Use the full SichengXIE/matlab checkout. From quantum_avionics/reproduce, with Python 3.12 in a fresh virtual environment, run

    python -m pip install -r requirements.txt
    python verify_replays.py

The verifier uses the local packages in this directory and the adjacent supplementary/data archive. It writes regenerated historical evidence under quantum_avionics/rerun/data. The signed tests use temporary SQLite journals and ephemeral Ed25519 keys. No quantum backend or flight hardware is required.

| Program | Evidence |
| --- | --- |
| numerical_replay.py | Sections VI-A to VI-D and S11. Flight counts, eligibility bounds, paired service paths, delay map and finite quantum bounds |
| signed_integration.py | Sections VI-D, VI-E and S7. Each provider runs 785 positive cases, seven symmetric refusals, a negative precommit and restart tests with 0, 32 and 256 copies |
| prepare_evidence.py | Regenerates the matched-wrapper comparison from archived service data |
| handover_model.py | Enumerates the two-domain state model and mutations |
| check_draft.py | Checks the historical frozen grid and staged results |

The two text files in expected_results record stdout. Numeric tolerances are 1e-9 relative and 1e-15 absolute. A symmetric count of zero means none of the seven previously vetoed candidates started. Restart rows give domain, backlog, whether epoch comparison was removed, and whether the stale start succeeded.

The delay_map_pp.csv values are quantum minus randomized-priority minimum entry rates in percentage points. The delay columns refer to signed release, with no_release representing isolation. The current heatmap is ../figures/fig2_delay_map.tex. Earlier figure numbers refer to the original comparisons. Run the separate MATLAB study from the repository root with run_geofence_1d.m.

## 中文复现指南 / Chinese instructions

请使用完整仓库，在本目录的 Python 3.12 虚拟环境中执行上方两条命令。脚本使用同目录的 Python 模块和上级目录的 supplementary/data 归档，将历史复算结果写入 quantum_avionics/rerun/data。签名测试使用临时 SQLite 日志及临时 Ed25519 密钥，无需量子后端或飞行硬件。

| 脚本 / Script | 核查内容 / Coverage |
| --- | --- |
| numerical_replay.py | VI-A 至 VI-D 及 S11 的飞行计数、准入界限、双域配对、延迟相图与量子阈值 |
| signed_integration.py | VI-D、VI-E 及 S7。每域 785 个正例、7 个对称区间拒绝、1 个预检查反例及积压 0、32、256 份的重启测试 |
| prepare_evidence.py | 根据服务归档复算匹配条件下的对照结果 |
| handover_model.py | 枚举双域状态模型和变异模型 |
| check_draft.py | 核查历史冻结网格与串联结果 |

expected_results 内的文本文件保存参考输出。相对容差为 1e-9，绝对容差为 1e-15。对称检查计数为零表示七个原先被否决的请求均未启动。重启行依次给出服务域、积压量、是否移除 Epoch 比较和旧许可是否启动。

delay_map_pp.csv 记录两域较低准入率之差，按量子方案减去随机优先方案计算，单位为百分点。各列为签名释放延迟，no_release 表示断联。当前热力图见 ../figures/fig2_delay_map.tex。旧图号沿用原实验编号。独立 MATLAB 实验可从仓库根目录运行 run_geofence_1d.m。
