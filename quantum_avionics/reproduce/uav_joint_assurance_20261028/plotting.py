"""Standalone publication-oriented PNGs from saved numerical results."""

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

COLORS=("#087e55","#2866b1","#d46c24","#9450a0","#bd3440","#5a6974")


def font(size):
    for path in ("/System/Library/Fonts/Supplemental/Arial.ttf","DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path,size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def chart(path,title,series,xlabel,ylabel,*,log_y=False,xlim=None,ylim=None,footer="Declared research model; not platform measurements"):
    im=Image.new("RGB",(1300,850),"white")
    d=ImageDraw.Draw(im)
    left,right,top,bottom=130,1220,100,590
    xs=[p[0] for _,pts in series for p in pts]
    ys=[p[1] for _,pts in series for p in pts if not log_y or p[1]>0]
    xmin,xmax=xlim or (min(xs),max(xs))
    ymin,ymax=ylim or ((10**math.floor(math.log10(min(ys))),1.) if log_y else (min(0,min(ys)),max(ys)*1.06))
    if xmin==xmax:xmax=xmin+1
    if ymin==ymax:ymax=ymin+1
    def tx(x):return left+(x-xmin)/(xmax-xmin)*(right-left)
    def ty(y):
        u=(math.log10(max(y,ymin))-math.log10(ymin))/(math.log10(ymax)-math.log10(ymin)) if log_y else (y-ymin)/(ymax-ymin)
        return bottom-u*(bottom-top)
    d.text((left,30),title,font=font(29),fill="#202020")
    for i in range(6):
        x=xmin+(xmax-xmin)*i/5
        d.line((tx(x),top,tx(x),bottom),fill="#e2e5e8",width=1)
        d.text((tx(x)-20,bottom+14),f"{x:g}",font=font(19),fill="#333333")
        y=10**(math.log10(ymin)+(math.log10(ymax)-math.log10(ymin))*i/5) if log_y else ymin+(ymax-ymin)*i/5
        d.line((left,ty(y),right,ty(y)),fill="#e2e5e8",width=1)
        d.text((10,ty(y)-10),f"{y:.1e}" if log_y else f"{y:.1f}",font=font(19),fill="#333333")
    d.line((left,top,left,bottom,right,bottom),fill="#333333",width=2)
    d.text((left,top-32),ylabel,font=font(20),fill="#333333")
    d.text((580,bottom+48),xlabel,font=font(21),fill="#333333")
    for i,(label,pts) in enumerate(series):
        color=COLORS[i%len(COLORS)]
        coords=[(tx(x),ty(y)) for x,y in pts if not log_y or y>0]
        if len(coords)>1:d.line(coords,fill=color,width=4)
        for x,y in coords:
            d.ellipse((x-4,y-4,x+4,y+4),fill=color)
        lx,ly=left+(i%2)*555,690+(i//2)*34
        d.line((lx,ly+10,lx+32,ly+10),fill=color,width=4)
        d.text((lx+42,ly),label,font=font(19),fill="#222222")
    d.text((left,815),footer,font=font(17),fill="#555555")
    im.save(path)


def generate(out,data):
    out=Path(out)
    selected=("normal","authorization_outage","aag_crash_with_queued_permit","low_energy_and_outage","infeasible_energy_stress")
    chosen=[x for name in selected for x in data["missions"] if x["scenario"]==name]
    chart(out/"mission_position.png","Closed-loop position and actual entry",[(x["scenario"],[(s["time_s"],s["x_m"]) for s in x["samples"]]) for x in chosen],"Time (s)","Position x (m)",xlim=(0,60),ylim=(-160,40))
    chart(out/"mission_energy.png","Energy reserve and an infeasible stress case",[(x["scenario"],[(s["time_s"],s["energy_j"]) for s in x["samples"]]) for x in chosen],"Time (s)","Energy (J)")
    rows=data["quantum"]["rows"]
    series=[("Two-verifier literature upper",[(x["n"],x["epsilon_joint_upper_bound"]) for x in rows if x["noise_case"]=="ideal" and x["attack_strategy"]=="JOINT_INPUT_REFERENCE"])]
    for name in ("ideal","erasure_0.001","erasure_0.01","erasure_0.05"):
        series.append(("Honest: "+name,[(x["n"],x["honest_exact"]) for x in rows if x["noise_case"]==name and x["attack_strategy"]=="JOINT_INPUT_REFERENCE"]))
    chart(out/"security_availability.png","Token size: security and honest availability",series,"Logical qubits n","Probability",log_y=True,
          footer="Upper bound and exact honest model; applies only under declared profile/wrapper assumptions")
    dual=data["concurrency"]["rows"]
    names=("PKI_POP_LOCAL","QMT_TIMED_REFERENCE","CENTRAL_ATOMIC","TRUSTED_ONE_TIME","SINGLE_OWNER")
    chart(out/"dual_authorization.png","Concurrent verifier acceptance (all attack trials)",[(name,[(x["sync_delay_ms"],x["dual_rate"]) for x in dual if x["scheme"]==name]) for name in names],"Sync propagation delay (ms)","Dual acceptance rate",ylim=(0,1))
    comp=data["comparison"]["rows"]
    labels=[]; rates=[]
    for row in comp:
        if row["scheme"]!="QMT_TIMED" or row["erasure"] in (0.,.001):
            labels.append(row["scheme"]+(f" n={row['n']}, loss={row['erasure']}" if row["n"] else ""))
            rates.append(row["on_time_rate"])
    im=Image.new("RGB",(1300,850),"white");d=ImageDraw.Draw(im)
    d.text((45,25),"On-time authorization under paired late-request traces",font=font(28),fill="#222222")
    for i,(label,rate) in enumerate(zip(labels,rates)):
        y=95+i*63
        d.text((30,y),label,font=font(19),fill="#222222")
        d.rectangle((505,y,505+640*rate,y+29),fill=COLORS[i%len(COLORS)])
        d.text((1160,y),f"{rate:.3f}",font=font(19),fill="#222222")
    d.text((45,800),"Synthetic network and processing costs; quantum timing guard is charged",font=font(19),fill="#555555")
    im.save(out/"on_time_comparison.png")
    im=Image.new("RGB",(1500,650),"white");d=ImageDraw.Draw(im)
    labels=["Quantum token issuer","On-board token module","Timed edge verifier","AAG / signed permit","Controller execution gate","Actuator model"]
    for i,label in enumerate(labels):
        x=15+i*247
        d.rectangle((x,120,x+220,220),outline="#354f66",width=3)
        words=label.split();line="";lines=[]
        for word in words:
            if len(line+word)>21:lines.append(line.strip());line=""
            line+=word+" "
        lines.append(line.strip())
        d.multiline_text((x+10,140),"\n".join(lines),font=font(19),fill="#222222",spacing=6)
        if i<5:
            d.line((x+220,170,x+246,170),fill="#333333",width=3)
            d.polygon(((x+246,170),(x+237,165),(x+237,175)),fill="#333333")
    d.rectangle((990,335,1450,420),outline="#087e55",width=4)
    d.text((1010,350),"Independent supervisor: inhibit + epoch",font=font(20),fill="#087e55")
    d.line((1120,335,1120,222),fill="#087e55",width=4)
    d.rectangle((30,480,1460,570),outline="#087e55",width=4)
    d.text((55,500),"FCC safety path: navigation failure / C2 loss / energy reserve -> brake, return or land",font=font(24),fill="#087e55")
    d.text((30,35),"Joint reference architecture and enforceable local gate",font=font(29),fill="#222222")
    d.line((125,120,125,92,619,92,619,120),fill="#d46c24",width=3)
    d.polygon(((619,120),(613,109),(625,109)),fill="#d46c24")
    d.text((170,68),"Private validation record: issuer -> verifier",font=font(18),fill="#a34e17")
    d.text((30,605),"Logical isolation and bounded critical sections are modeled assumptions; no hardware qualification",font=font(20),fill="#555555")
    im.save(out/"system_architecture.png")
