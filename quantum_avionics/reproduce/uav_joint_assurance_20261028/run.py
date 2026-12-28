"""Generate a new, immutable-by-default evidence run."""

import argparse
from dataclasses import asdict
import csv
import copy
import hashlib
import io
import json
from pathlib import Path
import platform
import unittest

import numpy as np

from .config import ResearchConfig
from .experiments import quantum_scan, concurrent_window
from .harness import Harness
from .mission import CASES, comparison, scheduling_case, simulate, navigation_sweep
from .plotting import generate
from .quantum import interval
from .state_model import explore

ROOT=Path(__file__).resolve().parent


def write_json(path,obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n")


def hashes():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in ROOT.rglob("*") if p.is_file() and "results" not in p.parts
            and "__pycache__" not in p.parts}


def traceability(out):
    supported={1:"signed verdict to local permit",2:"one configured aircraft/action/context",
               3:"configured verifier key; no revocation infrastructure",4:"half-open time and modeled clock error",
               5:"age and integrity input; not a sensor qualification",6:"one 1-D corridor",
               11:"one durable action instance",12:"consume lock and uncertain recovery",
               13:"cached challenge/verdict; no network status transport",15:"local SQLite claim, two concurrent connections",
               16:"recheck at simulated effect",17:"distinct gate/start deadlines",
               19:"logical safety controller and scheduler",20:"supervisor inhibit and epoch",
               21:"no automatic action revival; full platform integrity outside scope",
               24:"missing journal fails closed; no corruption/rollback qualification",
               27:"deadline, energy, navigation and C2 cases",28:"fixed pair and timed response budget",
               29:"synthetic CPU scheduling; no hardware WCET",30:"signed permit/cancel/status; limited schema tests",
               32:"source manifest, raw data and requirement mapping"}
    with (out/"requirements_traceability.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["meeting2_requirement","status","scope_or_gap"])
        for n in range(1,33):
            w.writerow([f"R{n:02}","PARTIAL_MODEL_OR_REFERENCE_SUPPORT" if n in supported else "OPEN",supported.get(n,"not implemented in this research package")])


def build_report(out,data):
    cfg=data["config"]
    good=[x for x in data["missions"] if x["qualified_configuration"]]
    quantum=data["quantum"]["rows"]
    joint=[x for x in quantum if x["noise_case"]=="ideal" and x["attack_strategy"]=="JOINT_INPUT_REFERENCE"]
    lines=["# 航电与量子联合补足：实际运行报告", "", "日期：2026-10-28；配置：REF-MR-01-SYNTHETIC。",
           "", "## 1. 本轮得到什么", "",
           f"- 新独立参考实现的 {data['tests']['tests_run']} 项测试通过；未将历史 UAV 测试计入。",
           f"- 有界模型完整探索 {data['model']['states']:,} 个状态、{data['model']['transitions']:,} 个转移；声明范围内未发现违例。",
           f"- {len(data['mutations'])} 个故意错误的模型均产生反例；不是发现了原软件的同等漏洞。",
           f"- {len(good)} 个满足本研究前提的闭环场景满足所列模型安全标准；另保存一个能源不足的失败场景。",
           "- 真实 Ed25519/CBOR 消息、SQLite 消费/执行日志、监督闭锁及 BB84 测量结果接入确定性飞行轨迹。",
           "", "原 UAV 目录当前不可用，本包独立实现并自测；不是在原 74 项测试基础上的增量验证。平台参数由本研究声明，尚未获得合作者的平台校准或共同签署。",
           "", "## 2. 参考场景与时间预算", "",
           f"起点 x={cfg['start_x_m']} m，走廊入口 x=0，速度 {cfg['approach_speed_m_s']} m/s，制动加速度 {cfg['braking_accel_m_s2']} m/s²，导航误差 {cfg['position_error_m']} m。",
           f"保守取消距离为 {data['derived']['stopping_margin_m']:.3f} m，最晚取消时间为 {data['derived']['latest_safe_cancel_s']:.6f} s。",
           f"采用许可提交截止 {cfg['gate_deadline_ms']/1000:g} s、实际入口启动截止 {cfg['start_deadline_ms']/1000:g} s；正常实际进入发生在 20 s。许可提交后不能把排队等待当成动作已经发生。",
           "", "故障检测预算 100 ms，检测后闭锁预算 50 ms；模型在 150 ms 内使排队旧许可失效。CPU、总线、电源的真实隔离资格尚未取得。",
           "", "## 3. 闭环任务结果", "", "| 场景 | 终态 | 剩余能量 J | 实际启动数 | 模型标准 |", "|---|---|---:|---:|---|"]
    for r in data["missions"]:
        lines.append(f"| {r['scenario']} | {r['final_mode']} | {r['remaining_energy_j']:.3f} | {r['actual_action_starts']} | {'满足' if r['model_safety_criteria_met'] else '不满足，保留失败'} |")
    lines += ["", "导航失效场景假设 FCC 的短时惯性速度/高度仍可用于制动和下降，不假定能继续依赖失效 GNSS 返航。参考模型为一维水平运动和垂直下降，不验证姿态、障碍物或多机避碰。",
              "", "## 4. 事务、监督与恢复", "",
              "监督器维护独立持久化 inhibit/epoch；控制器在领取许可和实际效果前核对。恢复增加 epoch，不复活旧许可。开始意图后中断进入 UNKNOWN；认证查询只报告控制器日志，不声称物理完成。",
              "", "有界模型只含一个动作、一个执行域、有限时钟刻度、每角色一次中断及有限消息副本。模型检查与真实代码测试提供互补证据，没有建立全程序精化证明。真实执行器的检查/启动原子性、不可回滚存储与物理完成检测仍需实现资格。",
              "", "## 5. 量子实例及反馈窗口", "",
              "BB84 状态保存在模拟内存中直到挑战到达，随后测量；飞行期外部消息为经典。私有准备标签不进入公共 entitlement 或结果日志。",
              "", "本包新增 TIMED 包装：发行记录绑定统一 response cutoff C、时钟误差 δ 和处理预算 s。每节点一次挑战，第一份认证响应固定答案；在本地时间 C+2δ+s 前不评估私有验证谓词，所有查询均返回 PENDING。",
              "最晚接收时刻为 C+δ，最早私有结果可见时刻为 C+δ+s，因此在有界时钟和所建模输出通道条件下，两路回答先固定，再能观察 verdict。未满足时钟界、隐藏旁路、节点失陷和多 token 交互均不因此受界。",
              "", "此包装的等待成本已计入比较。量子联合输入参考策略用于对照，不声称是 Q2 local/coordinated 类中已经实现的最优分裂策略。",
              "", "文献给出理想两次验证界 B_n=(3/4+sqrt(2)/8)^n；本包直接枚举 Born 概率并进行采样，不用该界填充攻击概率。[Molina–Vidick–Watrous，Theorem 2 / §4](https://arxiv.org/html/1202.4010v1)",
              "", "| n | 文献界 | 参考策略成功数 | 总试验 | 零事件单侧95%上限 |", "|---:|---:|---:|---:|---:|"]
    for r in joint:
        bound="不适用" if r["zero_count_one_sided_95"] is None else f"{r['zero_count_one_sided_95']:.6g}"
        lines.append(f"| {r['n']} | {r['epsilon_joint_upper_bound']:.9g} | {r['counts_q00_q01_q10_q11'][3]} | {r['trials']} | {bound} |")
    lines += ["", "四分类计数、两个边缘及条件接受率、诚实独立实验和各 seed 结果见 quantum_results.json。区间采用近似 Wilson 95%；零事件另报精确二项单侧上限。零观察不构成 10^-9 的经验验证。",
              "", "## 6. 强经典对照与收益范围", "", "| 方案/配置 | 按时许可率 | 各 rep 时延中位数的中位 ms |", "|---|---:|---:|"]
    for r in data["comparison"]["rows"]:
        label=r["scheme"]+(f" n={r['n']}, ell={r['erasure']}" if r["n"] else "")
        lines.append(f"| {label} | {r['on_time_rate']:.6f} | {r['median_attempt_latency_ms']:.3f} |")
    lines += ["", "比较使用相同外生 UAV-edge 延迟、逐包丢失和 edge 可达性；central 多计中心链路及不可达，single-owner 多计选定节点不可达，trusted-one-time 明确保留防回滚信任。PoP 并发攻击以恶意合法持有者可使用本人密钥为前提。网络与处理时间均为假设，非目标平台测量。",
              "本结果不预设 QMT 优于可信一次性模块或单所有者。定时反馈限制消耗可用性；诚实量子损耗进一步降低按时许可率。复制凭证在同步窗口内的风险与强经典序列化/可信状态零双收模型分别保留。",
              "", "同步传播延迟 1 s 的单 token/pair 攻击试验结果：", "", "| 方案 | dual 次数 / 总数 | 比例 |", "|---|---:|---:|"]
    for r in data["concurrency"]["rows"]:
        if r["sync_delay_ms"]==1000:
            lines.append(f"| {r['scheme']} | {r['dual_count']} / {r['trials']} | {r['dual_rate']:.6f} |")
    lines += ["", "量子行为是明确的 joint-input 参考策略，经消息到达和 cutoff 事件过滤；不拿参考策略成功率当攻击类最优值。经典零计数对应所指定机制及可信前提，不泛化为架构风险为零。",
              "", f"导航独立检查覆盖 {len(data['navigation']['rows'])} 个源/接收时钟、采样年龄和位置误差角点；实际样本年龄均被上界覆盖，真实位置均落入包络。跨两个各有 ±δ 误差的时钟，年龄裕度为 2δ。",
              "", "## 7. 资源隔离与失败边界", "", "| 调度模型 | 已完成 FCC 任务最大响应 ms | FCC miss | AAG 丢弃任务 |", "|---|---:|---:|---:|"]
    for r in data["scheduling"]:
        lines.append(f"| {r['scenario']} | {r['max_fcc_response_ms']:.3f} | {r['fcc_deadline_misses']} | {r['aag_dropped_jobs']} |")
    lines += ["", "CPU 模型采用 0.5 ms tick、固定优先级抢占、FCC 周期/截止 10 ms、执行 1.5 ms，忽略切换开销。共享不可抢占阻塞反例被保留，不能从软件分区名称推出独立性。",
              "", "## 8. 证据文件与剩余工作", "",
              "- parameter_register.json：全部假设与派生量；requirements_traceability.csv：R01-R32 子项支持与 OPEN。",
              "- model_results.json / mutation_results.json：完整探索及最短反例。",
              "- mission_results.json / navigation_results.json：签名接口、运动、能源、启动计数和导航误差角点。",
              "- quantum_results.json / concurrency_results.json / comparison_results.json：完整分母、seed 与指标。",
              "- tests.log / test_results.json / source_manifest.json：测试、环境与来源追踪。",
              "", "本轮补齐研究配置、机制实现与可复现模型结果。机型实测、导航传感器资格、真实掉电、硬件在环、完整共同原因分析、多机执行域、密钥撤销和全程序精化证明仍 OPEN。模型结论不能写成适航、整机安全或每飞行小时危险概率。",
              "", "![架构](system_architecture.png)","", "![轨迹](mission_position.png)","", "![能源](mission_energy.png)","", "![安全与可用性](security_availability.png)","", "![双授权](dual_authorization.png)","", "![按时许可](on_time_comparison.png)"]
    (out/"joint_results_report_zh.md").write_text("\n".join(lines)+"\n")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--trials",type=int,default=10000)
    parser.add_argument("--replications",type=int,default=20)
    parser.add_argument("--seed",type=int,default=1729)
    args=parser.parse_args()
    if args.trials<1 or args.replications<1:
        parser.error("positive trial and replication counts required")
    args.output_dir.mkdir(parents=True,exist_ok=False)
    out=args.output_dir
    before=hashes()
    stream=io.StringIO()
    suite=unittest.defaultTestLoader.loadTestsFromName("uav_joint_assurance_20261028.test_joint")
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    (out/"tests.log").write_text(stream.getvalue())
    test={"tests_run":result.testsRun,"success":result.wasSuccessful(),"errors":len(result.errors),"failures":len(result.failures)}
    write_json(out/"test_results.json",test)
    if not result.wasSuccessful():
        raise RuntimeError("tests failed; see tests.log")
    cfg=ResearchConfig().validate()
    model=explore()
    mutations={m:explore(m) for m in ("M1_NO_ACCEPT_GUARD","M2_FORGET_EXECUTION","M3_NO_EXPIRY_GUARD","M4_NO_INHIBIT_GUARD")}
    missions=[];refinement=[]
    for case in CASES:
        with Harness(cfg,args.seed) as h:
            r=simulate(case,cfg,hooks=h)
            r["interface_events"]=h.interface_events
            missions.append(r)
        fine=simulate(case,cfg,dt_s=cfg.dt_s/2,trace=False)
        refinement.append({"scenario":case.name,"same_terminal":r["final_mode"]==fine["final_mode"],
                           "time_difference_s":abs(r["time_s"]-fine["time_s"]),
                           "energy_difference_j":abs(r["remaining_energy_j"]-fine["remaining_energy_j"])})
    q=quantum_scan(args.seed,args.replications,args.trials)
    concurrency=concurrent_window(args.seed,args.replications,args.trials)
    comparisons=[comparison(cfg,args.seed+r,args.trials) for r in range(args.replications)]
    comp=copy.deepcopy(comparisons[0])
    for i,row in enumerate(comp["rows"]):
        # Keep the first replication immutable while forming aggregate counts.
        count=sum(c["rows"][i]["on_time"] for c in comparisons)
        total=args.replications*args.trials
        row["on_time"],row["trials"],row["on_time_rate"]=count,total,count/total
        row["on_time_wilson_95"]=interval(count,total)
        row["median_attempt_latency_ms"]=float(np.median([c["rows"][i]["median_attempt_latency_ms"] for c in comparisons]))
    comp["replications"]=args.replications
    comp["latency_summary_method"]="median of replication medians, not pooled-sample median"
    scheduler=[scheduling_case("nominal"),scheduling_case("flood_preemptive",True),scheduling_case("shared_blocking_counterexample",True,True)]
    data={"tests":test,"config":asdict(cfg),"derived":{"stopping_margin_m":cfg.stopping_margin_m,"latest_safe_cancel_s":cfg.latest_safe_cancel_s},
          "model":model,"mutations":mutations,"missions":missions,"quantum":q,"concurrency":concurrency,"comparison":comp,"scheduling":scheduler,
          "navigation":navigation_sweep(cfg)}
    for filename,obj in (("model_results",model),("mutation_results",mutations),("mission_results",missions),
                         ("quantum_results",q),("concurrency_results",concurrency),("comparison_results",comp),
                         ("comparison_replications",comparisons),
                         ("scheduling_results",scheduler),("step_refinement",refinement),
                         ("navigation_results",data["navigation"]),
                         ("parameter_register",{"parameters":cfg.register(),"derived":data["derived"]})):
        write_json(out/(filename+".json"),obj)
    traceability(out)
    generate(out,data)
    build_report(out,data)
    if hashes()!=before:
        raise RuntimeError("source files changed during run")
    artifacts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
    write_json(out/"source_manifest.json",{"python":platform.python_version(),"numpy":np.__version__,"seed":args.seed,
               "source_hashes":before,"artifacts":artifacts,"historical_uav_source_reused":False,
               "hardware_parameters_calibrated":False})
    valid=(model["status"]=="COMPLETE" and all(m["status"]=="COUNTEREXAMPLE" for m in mutations.values())
           and all(r["model_safety_criteria_met"] for r in missions if r["qualified_configuration"])
           and missions[0]["final_mode"]=="COMPLETE" and missions[0]["actual_action_starts"]==1)
    if not valid:
        raise RuntimeError("model or qualified scenario failed; inspect recorded results")
    print(json.dumps({"output":str(out),"tests":test,"states":model["states"],"transitions":model["transitions"],
                      "mission_cases":len(missions),"quantum_configurations":len(q["rows"]),"status":"RESEARCH_MODEL_RUN_COMPLETE"},ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
