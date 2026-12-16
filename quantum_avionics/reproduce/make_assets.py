"""Generate the manuscript's five vector figures and two result tables."""
from pathlib import Path
import csv
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from matplotlib.patches import FancyBboxPatch
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ROOT / "reproduce" / "frozen"
FIG = ROOT / "figures"
DATA = ROOT / "data"
NAVY, TEAL, ORANGE, GREY = "#244B72", "#007B72", "#B84227", "#545D69"
GRID = "#E2E6EA"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.0, "axes.labelsize": 8,
    "axes.titlesize": 8.5, "xtick.labelsize": 7.3, "ytick.labelsize": 7.3,
    "legend.fontsize": 7.3, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": GREY, "axes.linewidth": .6, "pdf.fonttype": 42,
    "savefig.facecolor": "white",
})

SCHEMES = {
    "pki_pop_local": ("PKI/PoP", "Yes", "Yes", "Yes", "Local key proof, no common evidence cutoff"),
    "timed_copyable": ("Timed copyable", "Yes", "Yes", "Yes", "Common evidence cutoff"),
    "timed_qmt": (r"Timed \qmt{} (64 qubit)", "Yes", "Yes", "Yes", "Classically verified physical ticket"),
    "atomic_center": ("Atomic center", "Yes", "No", "Yes", "Online atomic spend service"),
    "trusted_holder_state": ("Trusted holder state", "Yes", "Yes", "No", "Holder-side non-rollback state"),
    "single_owner": ("Designated owner", "No", "Yes", "Yes", "Domain A is the only verifier"),
}
GATES = {"fixed12": "Fixed 12 s", "fixed525": "Fixed 5.25 s", "state": "State driven"}


def data(path):
    return json.loads(path.read_text())


def rows(filename):
    with (FROZEN / filename).open(newline="") as reader:
        return list(csv.DictReader(reader))


def save(fig, name):
    fig.savefig(FIG / (name + ".pdf"))
    plt.close(fig)


def label(ax, letter, caption):
    ax.set_title(f"({letter})  {caption}", loc="left", fontweight="bold", pad=6)


def paint_box(ax, x, y, w, h, title, lines, edge, face):
    rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12,rounding_size=0.18",
                          linewidth=.8, edgecolor=edge, facecolor=face)
    ax.add_patch(rect)
    ax.text(x + .22, y + h - .22, title, va="top", color=edge, fontweight="bold")
    ax.text(x + .22, y + h - .70, lines, va="top", fontsize=7.6, linespacing=1.35)


def arrow(ax, xy1, xy2, text, dy=.22):
    ax.annotate("", xy=xy2, xytext=xy1, arrowprops={"arrowstyle":"-|>", "lw":.85, "color":GREY})
    if text:
        ax.text((xy1[0]+xy2[0])/2, (xy1[1]+xy2[1])/2+dy, text,
                ha="center", va="bottom", fontsize=6.8, color=GREY)


def architecture():
    fig, ax = plt.subplots(figsize=(7.15, 2.88))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 17.1), ylim=(0, 6.15))
    ax.axis("off")
    ax.text(.26, 5.79, "PROVIDER DOMAINS", color=NAVY, fontweight="bold", fontsize=8.1)
    ax.text(7.08, 5.79, "AIRCRAFT", color=TEAL, fontweight="bold", fontsize=8.1)
    for x in (6.48, 11.76):
        ax.plot([x,x],[1.09,5.64], color="#B1BAC3", linewidth=.75, linestyle=(0,(3,3)))
    paint_box(ax,.25,3.45,4.22,1.94,"Domain A  |  selected",
              "BB84 response verification\nLocal log and accepting proof\nProvider session start",NAVY,"#EEF3F8")
    paint_box(ax,.25,1.37,4.22,1.55,"Domain B  |  alternate",
              "Own verifier, log, and start",NAVY,"#EEF3F8")
    ax.annotate("",xy=(.63,3.44),xytext=(.63,2.96),
                arrowprops={"arrowstyle":"<->","lw":.7,"color":GREY})
    ax.text(.86,3.20,"Asynchronous spending notices", fontsize=7.0, color=GREY, va="center")
    paint_box(ax,6.96,2.85,3.49,2.53,"Gateway (AAG)",
              "Verify signed A status\nBind mission and epoch\nIssue corridor permit\nLower-priority work",TEAL,"#EAF5F2")
    paint_box(ax,12.26,2.85,4.63,2.53,"Protected flight control",
              "Check stopping margin R\nOwn revoke / restore epoch\nCheck permit at effect\nBrake or enter corridor",TEAL,"#EAF5F2")
    arrow(ax,(4.57,4.22),(6.83,4.22),"Signed start\nstatus",.09)
    arrow(ax,(10.56,4.22),(12.13,4.22),"Async\npermit",.09)
    arrow(ax,(14.55,2.74),(14.55,2.02),"")
    ax.text(14.55,1.70,"Physical corridor boundary",ha="center",color=TEAL,fontweight="bold")
    ax.plot([.26,16.90],[1.03,1.03],color=GRID,lw=1)
    ax.text(.38,.68,"Provider timing",fontweight="bold",color=NAVY)
    ax.text(.38,.23,"2 ms clock bound  •  250 ms evidence window  •  1 s spend-delay comparison",fontsize=7.2)
    ax.text(10.06,.68,"Aircraft timing",fontweight="bold",color=TEAL)
    ax.text(10.06,.23,"50 ms checks  •  150 ms modeled brake response",fontsize=7.2)
    save(fig,"architecture")


def provider_data():
    report = data(FROZEN / "handover_simulation.json")
    positive = {r["scheme"]: r for r in report["rows"] if r["propagation_ms"] == 1000}
    honest = {r["scheme"]: r for r in report["honest_single_presentation"]["rows"]
              if r["scheme"] != "timed_qmt" or r["noise"]["erasure"] == .001}
    return positive, honest


def provider_chart(positive, honest):
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.15, 2.53), gridspec_kw={"width_ratios":[1.1,1]})
    fig.subplots_adjust(left=.084,right=.98,bottom=.20,top=.855,wspace=.30)
    label(ax,"a","Dual starts and honest service")
    styles = {
        "pki_pop_local": ("o",ORANGE,"PKI/PoP",(-7,0),"right"),
        "timed_copyable": ("s",ORANGE,"Timed copyable",(-7,0),"right"),
        "timed_qmt": ("*",TEAL,"Timed QMT",(5,3),"left"),
        "atomic_center": ("D",GREY,"Atomic center",(6,17),"left"),
        "trusted_holder_state": ("P",NAVY,"Trusted holder",(-5,11),"right"),
        "single_owner": ("^",GREY,"Owner",(0,6),"center"),
    }
    for k, (marker,color,description,offset,ha) in styles.items():
        x, y = 100*honest[k]["start_rate"], 100*positive[k]["dual_start_rate"]
        ax.scatter(x,y,s=75 if marker=="*" else 31,marker=marker,color=color,zorder=3)
        ax.annotate(description,(x,y),textcoords="offset points",xytext=offset,
                    fontsize=6.75,ha=ha,va="center",color=color)
    ax.set(xlim=(71.5,87.3),xlabel="Honest provider start (%)",ylabel="Dual starts per trial (%)")
    ax.set_yscale("symlog",linthresh=.14)
    ax.set_ylim(-.024,112)
    ax.set_yticks([0,.25,1,10,100], labels=["0","0.25","1","10","100"])
    ax.grid(axis="y",color=GRID,lw=.55)
    label(bx,"b","Honest presentation window")
    window=[r for r in rows("honest_window_scan.csv") if r["cutoff_ms"]=="250" and float(r["presentation_ms"])<=250]
    t=[float(r["presentation_ms"]) for r in window]
    bx.plot(t,[float(r["ideal_pct"]) for r in window],color=NAVY,ls="--",lw=1.3,label="Ideal retention")
    bx.plot(t,[float(r["retained_pct"]) for r in window],color=TEAL,lw=1.7,label=r"Erasure $\ell=0.001$")
    bx.set(xlim=(0,250),ylim=(0,94),xlabel="Presentation time (ms)",ylabel="Honest provider start (%)")
    bx.grid(axis="y",color=GRID,lw=.55)
    bx.legend(loc="upper right",frameon=False)
    save(fig,"provider_service")


def pareto_chart():
    grid={(int(r["boundary_reaches"]),int(r["admissions"])) for r in rows("fixed_threshold_scan.csv")}
    front=[(int(r["boundary_reaches"]),int(r["admissions"])) for r in rows("fixed_frontier.csv")]
    summary=data(FROZEN/"pareto_summary.json")
    fig,ax=plt.subplots(figsize=(3.45,2.42))
    fig.subplots_adjust(left=.165,right=.98,bottom=.18,top=.96)
    ax.scatter(*zip(*sorted(grid)),s=10,color="#BAC3CE",alpha=.8,label="Fixed outcome")
    ax.plot(*zip(*front),"o--",markersize=3.7,lw=.75,color=NAVY,label="Fixed frontier")
    state=summary["state"]
    base=summary["fixed_12_s"]
    ax.scatter(state["boundary_reaches"],state["admissions"],s=94,marker="*",color=TEAL,zorder=4)
    ax.scatter(base["boundary_reaches"],base["admissions"],s=37,marker="s",color=ORANGE,zorder=3)
    ax.annotate("State gate\n(0, 417)",(0,417),xytext=(10,7),textcoords="offset points",
                fontsize=7,color=TEAL,va="bottom",fontweight="bold")
    ax.annotate("12 s reference",(363,492),xytext=(3,-14),textcoords="offset points",
                fontsize=7,color=ORANGE,ha="center")
    ax.annotate("",xy=(28,417),xytext=(28,216),arrowprops={"arrowstyle":"<->","lw":.8,"color":TEAL})
    ax.text(42,343,"+201 entries",color=TEAL,fontsize=7,va="center")
    ax.set(xlim=(-17,465),ylim=(-4,719),xlabel="Unauthorized boundary reaches",ylabel="On-time entries")
    ax.set_xticks([0,100,200,300,400])
    ax.set_yticks([0,200,400,600])
    ax.grid(axis="y",color=GRID,lw=.55)
    ax.legend(loc="upper left",frameon=False,fontsize=6.9)
    save(fig,"pareto")


def phase_chart():
    fig=plt.figure(figsize=(7.15,3.12))
    gs=GridSpec(3,2,figure=fig,height_ratios=[.45,1,1],width_ratios=[1.02,1],
                left=.082,right=.986,top=.868,bottom=.18,hspace=.42,wspace=.30)
    ax=fig.add_subplot(gs[:,0])
    counts=rows("admissions_by_speed.csv")
    v=[float(r["closing_speed_m_s"]) for r in counts]
    ax.plot(v,[float(r["fixed_pct"]) for r in counts],"s--",color=ORANGE,lw=1.4,ms=4,label="Fixed 12 s")
    ax.plot(v,[float(r["state_pct"]) for r in counts],"o-",color=TEAL,lw=1.55,ms=4,label="State gate")
    ax.set(xlim=(5.87,11.12),ylim=(15,69),xlabel="Closing speed (m/s)",ylabel="On-time admission (%)")
    ax.grid(axis="y",color=GRID,lw=.55)
    label(ax,"a","Admission by closing speed")
    ax.legend(loc="lower left",frameon=False)
    ins=ax.inset_axes([.56,.65,.39,.31])
    close=[r for r in rows("speed_zoom.csv") if 7.28<=float(r["closing_speed_m_s"])<=7.38]
    ins.step([float(r["closing_speed_m_s"]) for r in close],[float(r["delta_pp"]) for r in close],
             where="post",color=TEAL,lw=1.2)
    ins.axvspan(7.31403739549,7.33708566692,color="#CCE8E2",alpha=.8)
    ins.axhline(0,lw=.6,color=GREY)
    ins.set(xlim=(7.28,7.38),xticks=(7.28,7.33,7.38),ylabel="Diff. (pp)")
    ins.tick_params(labelsize=6.0)
    ins.yaxis.label.set_size(6.2)
    ins.yaxis.set_ticks([-1.56,0,1.56],labels=["−1.56","0","+1.56"])
    bar=fig.add_subplot(gs[0,1])
    bar.barh(0,228,color=ORANGE,height=.71)
    bar.barh(0,135,left=228,color="#E19A84",height=.71)
    bar.text(114,0,"228 by trip",color="white",va="center",ha="center",fontsize=7.1)
    bar.text(295.5,0,"135 after",color="#361910",va="center",ha="center",fontsize=7.1)
    bar.set_xlim(0,363)
    bar.set_ylim(-.56,.52)
    bar.axis("off")
    label(bar,"b","Reach timing and trajectories")
    trajectories=data(FROZEN/"representative_traces.json")
    for i,(case,description) in enumerate((("slow_late","6 m/s"),("fast_late","9 m/s")),1):
        p=fig.add_subplot(gs[i,1])
        for policy,color,style in (("fixed_12_s",ORANGE,"--"),("state_based",TEAL,"-")):
            m=trajectories[case+"/"+policy]["mission"]
            t=[s["time_s"] for s in m["samples"]]
            x=[s["x_m"] for s in m["samples"]]
            p.plot(t,x,color=color,ls=style,lw=1.35)
        p.axhline(0,color=GREY,lw=.6)
        p.axvline(13,color="#A0A8B0",ls=":",lw=.8)
        p.text(.04,.70,description,transform=p.transAxes,fontweight="bold",fontsize=7.2)
        if i==1:
            p.text(13.35,-19,"Permit arrival",color=GREY,fontsize=6.9)
        p.set(xlim=(7,22),ylim=(-69,13),yticks=[-50,0],ylabel="Position (m)")
        if i==2:
            p.set_xlabel("Mission time (s)")
        else:
            p.tick_params(labelbottom=False)
    save(fig,"phase_and_speed")


def faults_chart():
    fig,(ax,bx,cx)=plt.subplots(1,3,figsize=(7.15,2.47),
                               gridspec_kw={"width_ratios":[.89,1,1.05]})
    fig.subplots_adjust(left=.077,right=.98,top=.82,bottom=.24,wspace=.49)
    label(ax,"a","Modeled FCC deadlines")
    scheduler=data(FROZEN/"scheduling_results.json")
    values=[s["fcc_deadline_misses"] for s in scheduler if s["scenario"]!="nominal"]
    ax.bar([0,1],values,color=[TEAL,ORANGE],width=.48)
    ax.scatter(0,0,color=TEAL,marker="_",s=96,zorder=3)
    for i,num in enumerate(values):
        ax.text(i,num+.16,str(num),ha="center",fontsize=8.4,fontweight="bold")
    ax.set(ylim=(0,4.85),xlim=(-.68,1.68),yticks=[0,1,2,3,4],
           ylabel="Missed deadlines / 200",
           xticks=[0,1],xticklabels=["Preemptible\nflood","40 ms\nblock"])
    ax.grid(axis="y",color=GRID,lw=.55)
    label(bx,"b","Measured host latency")
    probes=rows("software_probes.csv")
    metrics=["wall_commit_ms","wall_first_effect_rejection_ms"]
    values=[[float(p[k]) for p in probes] for k in metrics]
    props={"linewidth":.85,"color":NAVY}
    bx.boxplot(values,positions=[1,0],orientation="horizontal",widths=.28,showfliers=False,
               boxprops=props,whiskerprops=props,capprops=props,medianprops={"color":TEAL,"linewidth":1.4})
    rng=np.random.default_rng(1729)
    for j,series in enumerate(values):
        bx.scatter(series,1-j+rng.uniform(-.07,.07,len(series)),s=6,color=TEAL,alpha=.24)
        bx.text(max(series)+.035,1-j,f"{max(series):.3f}",va="center",fontsize=6.8)
    bx.set(xlim=(0,1.38),ylim=(-.36,1.36),yticks=[0,1],yticklabels=["First refusal","Commit"],xlabel="Latency (ms)")
    bx.grid(axis="x",color=GRID,lw=.55)
    label(cx,"c","Fault and replay")
    cx.set(xlim=(-.085,.235),ylim=(-.15,1.03))
    cx.axis("off")
    cx.plot([0,.18],[.66,.66],color=GREY,lw=.75)
    for t, desc, dx, yy, color in ((0,"Fault",-.012,.86,ORANGE),
                                   (.10,"Detected",-.014,.86,NAVY),
                                   (.15,"Trip and\nbrake",.043,.86,TEAL)):
        cx.plot(t,.66,"o",color=color,ms=4)
        cx.annotate(desc,xy=(t,.68),xytext=(t+dx,yy),ha="center",va="center",
                    fontsize=6.55,color=color,arrowprops={"arrowstyle":"-","lw":.5,"color":color})
    for t, code in ((0,"1.00"),(.10,"1.10"),(.15,"1.15 s")):
        cx.text(t,.57,code,fontsize=6.65,va="top",ha="center")
    cx.text(.075,.30,"Software log reopen and replay",ha="center",fontsize=7.5,fontweight="bold")
    cx.text(.075,.12,"0, 32, or 256 queued copies",ha="center",fontsize=7.2)
    cx.text(.075,-.035,"0 stale starts in 36 probes",ha="center",color=TEAL,fontsize=7.5)
    save(fig,"faults")


def emit_tables(positive, honest, result):
    providers=[]
    for scheme,(name,r1,r2,r3,trust) in SCHEMES.items():
        h,p=honest[scheme],positive[scheme]
        providers.append(f"{name} & {r1} & {r2} & {r3} & {trust} & "
                         f"{100*h['start_rate']:.2f} & {p['dual_start_count']:,}" + r" \\")
    (DATA/"provider_rows.tex").write_text(
        '\\begin{tabularx}{\\textwidth}{@{}lcccXrr@{}}\n\\toprule\nScheme & R1 & R2 & R3 & Decisive trust or timing condition & Honest starts (\\%) & Dual starts / 200,000\\\\\n\\midrule\n'
        + "\n".join(providers) + "\n" + '\\bottomrule\n\\end{tabularx}\n')
    combined=[]
    last_scheme=None
    for r in result["handoff"]["rows"]:
        scheme=r["scheme"]
        name=("" if last_scheme==scheme else ("Timed copyable" if scheme=="timed_copyable" else r"Timed \qmt{}"))
        if last_scheme and scheme != last_scheme:
            combined.append(r"\addlinespace[2pt]")
        def pct(key, precision=2):
            n=r[key]
            return f"{n:,} ({100*n/r['assigned']:.{precision}f}" + r"\%)"
        combined.append(f"{name} & {GATES[r['policy']]} & {pct('dual_starts',3)} & "
                        f"{pct('unauthorized_reaches')} & {pct('safe_entries')}" + r" \\")
        last_scheme=scheme
    (DATA/"handoff_rows.tex").write_text(
        '\\begin{tabularx}{\\textwidth}{@{}lXrrr@{}}\n\\toprule\nService profile & Aircraft wait gate & Dual session starts & Unauthorized reaches & Safe on-time entries\\\\\n\\midrule\n'
        + "\n".join(combined) + "\n" + '\\bottomrule\n\\end{tabularx}\n')



def emit_stress_table(result):
    labels = {
        "nominal": "Nominal",
        "brake_minus15_nominal_bound": r"Brake $-15\%$, nominal bound",
        "brake_plus15_nominal_bound": r"Brake $+15\%$, nominal bound",
        "bounded_combined_small_bias": r"Variable speed, derated brake, $\pm0.5$ m bias",
        "bounded_combined_full_bias": r"Variable speed, derated brake, $\pm2$ m bias",
    }
    rows = []
    for profile, label in labels.items():
        group = [r for r in result["kinematic_stress"] if r["profile"] == profile]
        numbers = [f"{r['safe_entries']}, {r['unauthorized_reaches']}" for r in group]
        rows.append(label + " & " + " & ".join(numbers) + r" \\")
    (DATA / "stress_rows.tex").write_text(
        '\\begin{tabular}{@{}lrrr@{}}\n\\toprule\nPlant and measurement profile & Fixed 12 s & Fixed 5.25 s & State gate\\\\\n\\midrule\n'
        + "\n".join(rows) + "\n" + '\\bottomrule\n\\end{tabular}\n')


def main():
    positive,honest=provider_data()
    result = data(DATA / "new_results.json")
    emit_tables(positive, honest, result)
    emit_stress_table(result)
    architecture()
    provider_chart(positive,honest)
    pareto_chart()
    phase_chart()
    faults_chart()


if __name__=="__main__":
    main()
