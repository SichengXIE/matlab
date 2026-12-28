#!/usr/bin/env python3
"""
Generate pure-vector TikZ figures for the quantum-avionics corridor admission
study from verified quantitative datasets.

Outputs clean, publication-ready TikZ blocks (zero third-party dependencies):
  - fig1_architecture.tex      (System architecture and ground-side token boundary)
  - fig2_provider_service.tex  (Provider dual starts and honest presentation window)
  - fig3_tradeoff.tex          (Exclusivity-admission-safety frontier across n, ell, QBER)
  - fig4_pareto.tex            (Fixed-wait Pareto frontier over the 1,152-case grid)
  - fig5_phase_and_speed.tex   (Closing-speed crossover and approach trajectories)
  - fig6_faults.tex            (FCC deadlines, ARM64 host latency, and fault replay)
  - figS1_timing_window.tex    (Supplement response-closure separation diagram)
  - preview_all.tex            (Standalone compilable preview wrapper)
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PLOT_DATA = ROOT_DIR / "data" / "extracted_plot_data.json"
DEFAULT_EXTENDED_DATA = ROOT_DIR / "data" / "extended_results.json"
DEFAULT_FIGURES_DIR = ROOT_DIR / "figures"

PALETTE_DEFS = r"""
\definecolor{pltInk}{RGB}{26,26,26}
\definecolor{pltSub}{RGB}{72,78,86}
\definecolor{pltMute}{RGB}{138,146,156}
\definecolor{pltRule}{RGB}{204,210,218}
\definecolor{pltBlue}{RGB}{60,84,136}
\definecolor{pltBlueTint}{RGB}{244,247,251}
\definecolor{pltTeal}{RGB}{0,139,116}
\definecolor{pltTealTint}{RGB}{242,249,247}
\definecolor{pltRed}{RGB}{207,74,54}
\definecolor{pltRedMid}{RGB}{224,116,86}
\definecolor{pltRedDark}{RGB}{152,32,28}
\definecolor{pltCoral}{RGB}{232,163,150}
\definecolor{pltGray}{RGB}{184,191,200}
\definecolor{pltSlate}{RGB}{98,108,120}
"""

# ---------------------------------------------------------------------------
# FIG 1: System architecture (with ground-side quantum presentation note)
# ---------------------------------------------------------------------------
FIG1_BODY = (
    r"""\resizebox{\textwidth}{!}{%
\begin{tikzpicture}[x=1cm, y=1cm, font=\sffamily, >=Stealth, every node/.style={inner sep=0pt, outer sep=0pt}]
"""
    + PALETTE_DEFS
    + r"""
\useasboundingbox (0,0) rectangle (18.2,7.15);

\fill[pltBlueTint] (0.05,1.35) rectangle (5.50,6.68);
\draw[pltBlue, line width=1.0pt] (0.05,6.68) -- (5.50,6.68);
\node[anchor=west, font=\sffamily\fontsize{8.0}{9.4}\bfseries\selectfont, text=pltBlue] at (0.10,6.92) {Provider domains (ground-side)};

\fill[pltTealTint] (7.40,1.35) rectangle (18.15,6.68);
\draw[pltTeal, line width=1.0pt] (7.40,6.68) -- (18.15,6.68);
\node[anchor=west, font=\sffamily\fontsize{8.0}{9.4}\bfseries\selectfont, text=pltTeal] at (7.46,6.92) {Aircraft avionics};

\draw[pltMute, line width=0.55pt, dash pattern=on 2.5pt off 2.2pt] (6.45,1.35) -- (6.45,6.68);
\node[anchor=south, font=\sffamily\fontsize{6.3}{7.4}\selectfont, text=pltSub] at (6.45,6.78) {Air--ground link};

\draw[pltMute, line width=0.55pt, dash pattern=on 2.5pt off 2.2pt] (12.36,1.35) -- (12.36,6.68);
\node[anchor=south, font=\sffamily\fontsize{6.3}{7.4}\selectfont, text=pltSub] at (12.36,6.78) {IMA partition};

\fill[white] (0.28,3.88) rectangle (5.28,6.36);
\draw[pltBlue, line width=0.72pt] (0.28,3.88) rectangle (5.28,6.36);
\node[anchor=west, font=\sffamily\fontsize{7.9}{9.2}\bfseries\selectfont, text=pltInk] at (0.48,6.07) {Domain A};
\node[anchor=east, font=\sffamily\fontsize{7.0}{8.2}\itshape\selectfont, text=pltBlue] at (5.08,6.07) {selected};
\draw[pltBlue!28, line width=0.45pt] (0.46,5.84) -- (5.10,5.84);
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (0.48,5.42) {BB84 response verification};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (0.48,4.88) {Local log and accepting proof};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (0.48,4.34) {Provider session start};

\draw[pltSub, line width=0.68pt, <->] (0.92,3.10) -- (0.92,3.85);
\node[anchor=west, font=\sffamily\fontsize{6.8}{8.0}\selectfont, text=pltSub] at (1.13,3.47) {Asynchronous spending notices};

\fill[white] (0.28,1.62) rectangle (5.28,3.06);
\draw[pltBlue!70, line width=0.65pt] (0.28,1.62) rectangle (5.28,3.06);
\node[anchor=west, font=\sffamily\fontsize{7.8}{9.2}\bfseries\selectfont, text=pltInk] at (0.48,2.78) {Domain B};
\node[anchor=east, font=\sffamily\fontsize{7.0}{8.2}\itshape\selectfont, text=pltSub] at (5.08,2.78) {alternate};
\draw[pltBlue!22, line width=0.45pt] (0.46,2.56) -- (5.10,2.56);
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltSub] at (0.48,2.10) {Own verifier, log, and start};

\fill[white] (7.62,3.34) rectangle (11.68,6.36);
\draw[pltTeal, line width=0.72pt] (7.62,3.34) rectangle (11.68,6.36);
\node[anchor=west, font=\sffamily\fontsize{7.9}{9.2}\bfseries\selectfont, text=pltInk] at (7.84,6.07) {Gateway (AAG)};
\draw[pltTeal!28, line width=0.45pt] (7.82,5.84) -- (11.48,5.84);
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (7.84,5.42) {Verify signed A status};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (7.84,4.88) {Bind mission and epoch};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (7.84,4.34) {Issue corridor permit};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltSub] at (7.84,3.80) {Lower-priority work};

\fill[white] (13.05,3.34) rectangle (17.90,6.36);
\draw[pltTeal, line width=1.1pt] (13.05,3.34) rectangle (17.90,6.36);
\node[anchor=west, font=\sffamily\fontsize{7.9}{9.2}\bfseries\selectfont, text=pltTeal] at (13.27,6.07) {Protected flight control (FCC)};
\draw[pltTeal!45, line width=0.55pt] (13.25,5.84) -- (17.70,5.84);
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (13.27,5.42) {Check stopping margin $R$};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (13.27,4.88) {Own revoke / restore epoch};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (13.27,4.34) {Check entry envelope \& permit};
\node[anchor=west, font=\sffamily\fontsize{7.4}{8.8}\selectfont, text=pltInk] at (13.27,3.80) {Brake or enter corridor};

\draw[pltInk, line width=0.82pt, ->] (5.30,4.96) -- (7.60,4.96);
\node[fill=white, inner xsep=2.5pt, inner ysep=1.2pt, align=center,
      font=\sffamily\fontsize{6.8}{8.0}\selectfont, text=pltInk] at (6.45,5.42) {Classical\\[-0.5pt]signed status};

\draw[pltInk, line width=0.82pt, ->] (11.70,4.96) -- (13.03,4.96);
\node[fill=pltTealTint, inner xsep=2.5pt, inner ysep=1.2pt, align=center,
      font=\sffamily\fontsize{6.8}{8.0}\selectfont, text=pltInk] at (12.36,5.42) {Async\\[-0.5pt]permit};

\draw[pltInk, line width=0.82pt, ->] (15.475,3.32) -- (15.475,2.30);
\node[anchor=west, font=\sffamily\fontsize{6.8}{8.0}\selectfont, text=pltSub] at (15.65,2.82) {Brake or entry};

\draw[pltRed, line width=1.15pt, dash pattern=on 4pt off 2.2pt] (13.10,2.22) -- (17.85,2.22);
\foreach \xx in {13.25,13.60,13.95,14.30,14.65,15.00,15.35,15.70,16.05,16.40,16.75,17.10,17.45,17.75}{
  \draw[pltRed!45, line width=0.45pt] (\xx,2.22) -- (\xx-0.14,2.04);
}
\node[anchor=north, font=\sffamily\fontsize{7.5}{8.8}\bfseries\selectfont, text=pltRed] at (15.475,1.86) {Physical corridor boundary};

\draw[pltRule, line width=0.55pt] (0.05,1.08) -- (18.15,1.08);
\node[anchor=west, font=\sffamily\fontsize{7.5}{8.8}\bfseries\selectfont, text=pltBlue] at (0.10,0.74) {Provider timing};
\node[anchor=west, font=\sffamily\fontsize{7.1}{8.4}\selectfont, text=pltSub] at (0.10,0.34) {2 ms clock bound  \textbullet{}  250 ms evidence window  \textbullet{}  1 s spend-delay comparison};

\node[anchor=west, font=\sffamily\fontsize{7.5}{8.8}\bfseries\selectfont, text=pltTeal] at (10.75,0.74) {Aircraft timing};
\node[anchor=west, font=\sffamily\fontsize{7.1}{8.4}\selectfont, text=pltSub] at (10.75,0.34) {50 ms checks  \textbullet{}  150 ms modeled brake response};

\end{tikzpicture}%
}%"""
)


# ---------------------------------------------------------------------------
# FIG 2: Provider outcomes
# ---------------------------------------------------------------------------
def build_fig2(pdata: dict[str, Any]) -> str:
    x0a, wa = 1.55, 7.30
    y0a, ha = 1.25, 4.30

    def xa(pct: float) -> float:
        return x0a + (pct - 71.5) / (87.0 - 71.5) * wa

    def ya(yn: float) -> float:
        return y0a + yn * ha

    yt_norm = pdata["fig2a_yticks_norm"]
    yt_lbls = ["0", "0.25", "1", "10", "100"]
    m = pdata["fig2a_markers"]

    x0b, wb = 11.15, 6.70
    y0b, hb = 1.25, 4.30

    def xb(ms: float) -> float:
        return x0b + (ms / 250.0) * wb

    def yb(pct: float) -> float:
        return y0b + (pct / 94.0) * hb

    ideal_path = " -- ".join(f"({xb(t):.4f},{yb(v):.4f})" for t, v in pdata["fig2b_ideal"])
    eras_path = " -- ".join(f"({xb(t):.4f},{yb(v):.4f})" for t, v in pdata["fig2b_erasure"])
    eras_rev = " -- ".join(f"({xb(t):.4f},{yb(v):.4f})" for t, v in reversed(pdata["fig2b_erasure"]))

    lines = [
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tikzpicture}[x=1cm, y=1cm, font=\sffamily, every node/.style={inner sep=0pt, outer sep=0pt}]",
        PALETTE_DEFS,
        r"\useasboundingbox (0,0) rectangle (18.2,6.35);",
        rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0a:.3f},5.92) {{\textbf{{(a)}}\hspace{{4pt}}Dual starts and honest service}};",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0a:.3f}) -- ({x0a+wa:.3f},{y0a:.3f});",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0a:.3f}) -- ({x0a:.3f},{y0a+ha:.3f});",
        rf"\draw[pltRule, line width=0.4pt, dash pattern=on 2pt off 2pt] ({x0a:.3f},{ya(yt_norm[0]):.4f}) -- ({x0a+wa:.3f},{ya(yt_norm[0]):.4f});",
    ]
    for xv in range(72, 87, 2):
        xp = xa(xv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xp:.4f},{y0a:.3f}) -- ({xp:.4f},{y0a-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({xp:.4f},{y0a-0.18:.3f}) {{{xv}}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at ({x0a+wa/2:.3f},0.55) {{Honest provider start (\%)}};")

    for yn, lbl in zip(yt_norm, yt_lbls):
        yp = ya(yn)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0a:.3f},{yp:.4f}) -- ({x0a-0.11:.3f},{yp:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0a-0.18:.3f},{yp:.4f}) {{{lbl}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at (0.58,{y0a+ha/2:.3f}) {{Dual starts per trial (\%)}};")

    px, py = xa(m[0][0]), ya(m[0][1])
    lines.append(rf"\filldraw[fill=pltRed, draw=white, line width=0.55pt] ({px:.4f},{py:.4f}) circle (0.105cm);")
    lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{6.9}}{{8.0}}\selectfont, text=pltRed] at ({px-0.20:.4f},{py:.4f}) {{PKI/PoP}};")

    px, py = xa(m[1][0]), ya(m[1][1])
    lines.append(rf"\filldraw[fill=pltRed, draw=white, line width=0.55pt] ({px-0.095:.4f},{py-0.095:.4f}) rectangle ({px+0.095:.4f},{py+0.095:.4f});")
    lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{6.9}}{{8.0}}\selectfont, text=pltRed] at ({px-0.20:.4f},{py:.4f}) {{Timed copyable}};")

    px, py = xa(m[2][0]), ya(m[2][1])
    lines.append(rf"\node[star, star points=5, star point ratio=2.25, fill=pltTeal, draw=white, line width=0.5pt, minimum size=0.28cm, inner sep=0pt] at ({px:.4f},{py:.4f}) {{}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.1}}{{8.2}}\bfseries\selectfont, text=pltTeal] at ({px+0.20:.4f},{py+0.03:.4f}) {{Timed QMT}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.6}}\selectfont, text=pltSub] at ({px+0.20:.4f},{py-0.23:.4f}) {{0.249\% dual}};")

    px, py = xa(m[3][0]), ya(m[3][1])
    lines.append(rf"\filldraw[fill=pltSlate, draw=white, line width=0.55pt] ({px:.4f},{py-0.125:.4f}) -- ({px+0.125:.4f},{py:.4f}) -- ({px:.4f},{py+0.125:.4f}) -- ({px-0.125:.4f},{py:.4f}) -- cycle;")
    lines.append(rf"\draw[pltMute, line width=0.42pt] ({px+0.06:.4f},{py+0.13:.4f}) -- ({px+0.24:.4f},{py+0.52:.4f});")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.8}}{{7.9}}\selectfont, text=pltSub] at ({px+0.26:.4f},{py+0.60:.4f}) {{Atomic center}};")

    px, py = xa(m[4][0]), ya(m[4][1])
    lines.append(rf"\draw[pltBlue, line width=1.8pt] ({px-0.11:.4f},{py:.4f}) -- ({px+0.11:.4f},{py:.4f}) ({px:.4f},{py-0.11:.4f}) -- ({px:.4f},{py+0.11:.4f});")
    lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{6.8}}{{7.9}}\selectfont, text=pltBlue] at ({px-0.16:.4f},{py+0.34:.4f}) {{Trusted holder}};")

    px, py = xa(m[5][0]), ya(m[5][1])
    lines.append(rf"\filldraw[fill=pltSlate, draw=white, line width=0.55pt] ({px:.4f},{py+0.115:.4f}) -- ({px-0.11:.4f},{py-0.095:.4f}) -- ({px+0.11:.4f},{py-0.095:.4f}) -- cycle;")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.8}}{{7.9}}\selectfont, text=pltSub] at ({px:.4f},{py+0.20:.4f}) {{Owner}};")

    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0b:.3f},5.92) {{\textbf{{(b)}}\hspace{{4pt}}Honest presentation window}};")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y0b:.3f}) -- ({x0b+wb:.3f},{y0b:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y0b:.3f}) -- ({x0b:.3f},{y0b+hb:.3f});")
    for xv in range(0, 251, 50):
        xp = xb(xv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xp:.4f},{y0b:.3f}) -- ({xp:.4f},{y0b-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({xp:.4f},{y0b-0.18:.3f}) {{{xv}}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at ({x0b+wb/2:.3f},0.55) {{Presentation time (ms)}};")
    for yv in range(0, 81, 20):
        yp = yb(yv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0b:.3f},{yp:.4f}) -- ({x0b-0.11:.3f},{yp:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0b-0.18:.3f},{yp:.4f}) {{{yv}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at (10.22,{y0b+hb/2:.3f}) {{Honest provider start (\%)}};")

    lines.append(rf"\fill[pltBlue, opacity=0.11] {ideal_path} -- {eras_rev} -- cycle;")
    lines.append(rf"\draw[pltBlue, line width=1.15pt, dash pattern=on 3.8pt off 2.0pt] {ideal_path};")
    lines.append(rf"\draw[pltTeal, line width=1.45pt, line join=round] {eras_path};")

    lx = 14.55
    lines.append(rf"\draw[pltBlue, line width=1.15pt, dash pattern=on 3.8pt off 2.0pt] ({lx:.3f},5.22) -- ({lx+0.68:.3f},5.22);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({lx+0.82:.3f},5.22) {{Ideal retention}};")
    lines.append(rf"\draw[pltTeal, line width=1.45pt] ({lx:.3f},4.80) -- ({lx+0.68:.3f},4.80);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({lx+0.82:.3f},4.80) {{Erasure $\ell=0.001$}};")

    lines.extend([r"\end{tikzpicture}%", r"}%"])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# FIG 3 (NEW HERO): Exclusivity-admission-safety frontier across (n, ell, QBER)
# ---------------------------------------------------------------------------
def _reach_color_rgb(reach_pct: float) -> str:
    """Map unauthorized reach rate (%) to an editorial vermilion-crimson color."""
    if reach_pct <= 0.01:
        return "{rgb,255:red,0;green,139;blue,116}"
    # Linear ramp from 34% (warm orange-red) to 50% (deep crimson)
    t = max(0.0, min(1.0, (reach_pct - 34.0) / 16.0))
    r = int(round(224 + (138 - 224) * t))
    g = int(round(112 + (24 - 112) * t))
    b = int(round(78 + (28 - 78) * t))
    return f"{{rgb,255:red,{r};green,{g};blue,{b}}}"


def build_fig3_tradeoff(edata: dict[str, Any]) -> str:
    er_rows = edata["sweeps"]["erasure_sweep"]
    qb_rows = edata["sweeps"]["qber_threshold_sweep"]

    # Panel (a): log10(B_n) in [-9.2, -0.3] -> [1.45, 8.65] cm; y in [0, 46]% -> [1.28, 5.50] cm
    x0a, wa = 1.45, 7.20
    y0a, ha = 1.28, 4.22

    def xa(b_val: float) -> float:
        lv = math.log10(b_val)
        return x0a + (lv - (-9.2)) / ((-0.3) - (-9.2)) * wa

    def ya(pct: float) -> float:
        return y0a + (pct / 46.0) * ha

    # Panel (b): log10(B_{n,k}) in [-6.0, -0.6] -> [10.85, 17.95] cm; y in [0, 46]% -> [1.28, 5.50] cm
    x0b, wb = 10.85, 7.10
    y0b, hb = 1.28, 4.22

    def xb(b_val: float) -> float:
        lv = math.log10(b_val)
        return x0b + (lv - (-6.0)) / ((-0.6) - (-6.0)) * wb

    def yb(pct: float) -> float:
        return y0b + (pct / 46.0) * hb

    e001 = sorted([r for r in er_rows if r["erasure_ell"] == 0.001], key=lambda r: r["coherent_bound"])
    e005 = sorted([r for r in er_rows if r["erasure_ell"] == 0.005], key=lambda r: r["coherent_bound"])

    lines = [
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tikzpicture}[x=1cm, y=1cm, font=\sffamily, >=Stealth, every node/.style={inner sep=0pt, outer sep=0pt}]",
        PALETTE_DEFS,
        r"\useasboundingbox (0,0) rectangle (18.2,6.55);",
        # --- Panel (a) ---
        rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0a:.3f},6.15) {{\textbf{{(a)}}\hspace{{4pt}}Exclusivity--admission--safety frontier across $(n,\ell)$}};",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0a:.3f}) -- ({x0a+wa:.3f},{y0a:.3f});",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0a:.3f}) -- ({x0a:.3f},{y0a+ha:.3f});",
    ]

    # Top column markers for n = 256, 128, 64, 32
    for r in e001:
        xx = xa(r["coherent_bound"])
        lines.append(rf"\draw[pltRule, line width=0.4pt, dash pattern=on 1.5pt off 2.0pt] ({xx:.4f},{y0a:.3f}) -- ({xx:.4f},{y0a+ha+0.04:.3f});")
        nlbl = rf"$n={r['n']}$" if r["n"] == 256 else rf"${r['n']}$"
        lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.4}}{{7.5}}\selectfont, text=pltSub] at ({xx:.4f},{y0a+ha+0.12:.3f}) {{{nlbl}}};")

    # X ticks (log B_n)
    for exp_v in (-9, -6, -3, -1):
        xx = xa(10.0 ** exp_v)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xx:.4f},{y0a:.3f}) -- ({xx:.4f},{y0a-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({xx:.4f},{y0a-0.17:.3f}) {{$10^{{{exp_v}}}$}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.4}}{{8.6}}\selectfont, text=pltInk] at ({x0a+wa/2:.3f},0.52) {{Two-verifier coherent bound $B_n$ (tighter $\leftarrow$)}};")

    # Y ticks
    for yv in range(0, 41, 10):
        yy = ya(yv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0a:.3f},{yy:.4f}) -- ({x0a-0.11:.3f},{yy:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0a-0.18:.3f},{yy:.4f}) {{{yv}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.5}}{{8.8}}\selectfont, text=pltInk] at (0.58,{y0a+ha/2:.3f}) {{Safe on-time admission (\%)}};")

    # Subtle shaded zero-reach gain band at ell = 0.001 between Fixed 5.25 s and State gate
    band_top = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['state']['safe_pct']):.4f})" for r in e001)
    band_bot = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['fixed525']['safe_pct']):.4f})" for r in reversed(e001))
    lines.append(rf"\fill[pltTeal, opacity=0.075] {band_top} -- {band_bot} -- cycle;")

    # Companion ell = 0.005 curves (thin dotted)
    p_st005 = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['state']['safe_pct']):.4f})" for r in e005)
    p_f5005 = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['fixed525']['safe_pct']):.4f})" for r in e005)
    p_f12005 = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['fixed12']['safe_pct']):.4f})" for r in e005)
    lines.append(rf"\draw[pltRed!55, line width=0.75pt, dash pattern=on 1.5pt off 1.5pt] {p_f12005};")
    lines.append(rf"\draw[pltTeal!65, line width=0.85pt, dash pattern=on 1.5pt off 1.5pt] {p_st005};")
    lines.append(rf"\draw[pltBlue!65, line width=0.75pt, dash pattern=on 1.5pt off 1.5pt] {p_f5005};")
    for r in e005:
        xx = xa(r["coherent_bound"])
        rc = _reach_color_rgb(r["fixed12"]["reach_pct"])
        lines.append(rf"\filldraw[fill={rc}, draw=white, line width=0.35pt] ({xx-0.066:.4f},{ya(r['fixed12']['safe_pct'])-0.066:.4f}) rectangle ({xx+0.066:.4f},{ya(r['fixed12']['safe_pct'])+0.066:.4f});")
        lines.append(rf"\filldraw[fill=pltTeal!75, draw=white, line width=0.35pt] ({xx:.4f},{ya(r['state']['safe_pct']):.4f}) circle (0.058cm);")
        lines.append(rf"\filldraw[fill=pltBlue!75, draw=white, line width=0.35pt] ({xx:.4f},{ya(r['fixed525']['safe_pct'])-0.068:.4f}) -- ({xx+0.068:.4f},{ya(r['fixed525']['safe_pct']):.4f}) -- ({xx:.4f},{ya(r['fixed525']['safe_pct'])+0.068:.4f}) -- ({xx-0.068:.4f},{ya(r['fixed525']['safe_pct']):.4f}) -- cycle;")

    # Primary ell = 0.001 curves
    p_f12 = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['fixed12']['safe_pct']):.4f})" for r in e001)
    p_st = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['state']['safe_pct']):.4f})" for r in e001)
    p_f5 = " -- ".join(f"({xa(r['coherent_bound']):.4f},{ya(r['fixed525']['safe_pct']):.4f})" for r in e001)
    lines.append(rf"\draw[pltRed, line width=1.05pt, dash pattern=on 3.5pt off 1.8pt] {p_f12};")
    lines.append(rf"\draw[pltTeal, line width=1.45pt] {p_st};")
    lines.append(rf"\draw[pltBlue, line width=1.10pt, dash pattern=on 2.5pt off 1.6pt] {p_f5};")

    for r in e001:
        xx = xa(r["coherent_bound"])
        rc = _reach_color_rgb(r["fixed12"]["reach_pct"])
        y12 = ya(r["fixed12"]["safe_pct"])
        yst = ya(r["state"]["safe_pct"])
        yf5 = ya(r["fixed525"]["safe_pct"])
        lines.append(rf"\filldraw[fill={rc}, draw=white, line width=0.45pt] ({xx-0.086:.4f},{y12-0.086:.4f}) rectangle ({xx+0.086:.4f},{y12+0.086:.4f});")
        lines.append(rf"\filldraw[fill=pltTeal, draw=white, line width=0.45pt] ({xx:.4f},{yst:.4f}) circle (0.080cm);")
        lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.45pt] ({xx:.4f},{yf5-0.090:.4f}) -- ({xx+0.090:.4f},{yf5:.4f}) -- ({xx:.4f},{yf5+0.090:.4f}) -- ({xx-0.090:.4f},{yf5:.4f}) -- cycle;")

    # Direct reach-rate callouts on Fixed 12 s
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltRedDark] at ({xa(e001[0]['coherent_bound'])+0.12:.4f},{ya(e001[0]['fixed12']['safe_pct'])+0.14:.4f}) {{39.1\% reach}};")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltRed] at ({xa(e001[1]['coherent_bound']):.4f},{ya(e001[1]['fixed12']['safe_pct'])+0.14:.4f}) {{37.0\%}};")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltRed] at ({xa(e001[3]['coherent_bound'])-0.10:.4f},{ya(e001[3]['fixed12']['safe_pct'])+0.14:.4f}) {{35.2\%}};")

    # Clean hairline callout for ell=0.005 n=256 (48.7% reach) down into open bottom white space
    x256 = xa(e005[0]["coherent_bound"])
    y256_f12 = ya(e005[0]["fixed12"]["safe_pct"])
    lines.append(rf"\draw[pltRedDark!70, line width=0.45pt] ({x256+0.07:.4f},{y256_f12-0.07:.4f}) -- ({x256+1.15:.4f},{ya(3.0):.4f});")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.1}}{{7.1}}\selectfont, text=pltRedDark] at ({x256+1.22:.4f},{ya(3.0):.4f}) {{48.7\% reach ($\ell=0.005, n=256$)}};")

    # Zero-reach gain label centered in open teal band
    lines.append(rf"\node[anchor=center, font=\sffamily\fontsize{{6.4}}{{7.5}}\bfseries\selectfont, text=pltTeal] at ({x0a+2.35:.3f},{ya(21.8):.4f}) {{0\% reach ($\sim$1.93$\times$ gain)}};")

    # Clean unboxed legend in completely empty upper-left white space (y = 35..44%)
    lx, ly = 1.68, ya(43.8)
    lines.append(rf"\draw[pltRed, line width=1.0pt, dash pattern=on 3.2pt off 1.5pt] ({lx:.3f},{ly:.3f}) -- ({lx+0.48:.3f},{ly:.3f});")
    lines.append(rf"\filldraw[fill=pltRed, draw=white, line width=0.4pt] ({lx+0.24-0.065:.3f},{ly-0.065:.3f}) rectangle ({lx+0.24+0.065:.3f},{ly+0.065:.3f});")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.4}}\selectfont, text=pltInk] at ({lx+0.58:.3f},{ly:.3f}) {{Fixed 12 s (35--49\% reach)}};")

    ly2 = ly - 0.30
    lines.append(rf"\draw[pltTeal, line width=1.35pt] ({lx:.3f},{ly2:.3f}) -- ({lx+0.48:.3f},{ly2:.3f});")
    lines.append(rf"\filldraw[fill=pltTeal, draw=white, line width=0.4pt] ({lx+0.24:.3f},{ly2:.3f}) circle (0.065cm);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.4}}\selectfont, text=pltInk] at ({lx+0.58:.3f},{ly2:.3f}) {{State gate (0\% reach)}};")

    ly3 = ly2 - 0.30
    lines.append(rf"\draw[pltBlue, line width=1.05pt, dash pattern=on 2.3pt off 1.4pt] ({lx:.3f},{ly3:.3f}) -- ({lx+0.48:.3f},{ly3:.3f});")
    lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.4pt] ({lx+0.24:.3f},{ly3-0.072:.3f}) -- ({lx+0.312:.3f},{ly3:.3f}) -- ({lx+0.24:.3f},{ly3+0.072:.3f}) -- ({lx+0.168:.3f},{ly3:.3f}) -- cycle;")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.4}}\selectfont, text=pltInk] at ({lx+0.58:.3f},{ly3:.3f}) {{Fixed 5.25 s (0\% reach)}};")

    lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{6.0}}{{7.0}}\selectfont, text=pltSub] at ({x0a+wa-0.06:.3f},{ya(40.8):.3f}) {{Solid: $\ell=0.001$; dotted: $\ell=0.005$}};")

    # --- Panel (b): Noise-tolerant threshold recovery under QBER 1-3% (ell=0.001) ---
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0b:.3f},6.15) {{\textbf{{(b)}}\hspace{{4pt}}Noise-tolerant threshold recovery ($\ell=0.001$)}};")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y0b:.3f}) -- ({x0b+wb:.3f},{y0b:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y0b:.3f}) -- ({x0b:.3f},{y0b+hb:.3f});")

    for exp_v in (-6, -4, -2, -1):
        xx = xb(10.0 ** exp_v)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xx:.4f},{y0b:.3f}) -- ({xx:.4f},{y0b-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({xx:.4f},{y0b-0.17:.3f}) {{$10^{{{exp_v}}}$}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.4}}{{8.6}}\selectfont, text=pltInk] at ({x0b+wb/2:.3f},0.52) {{Threshold coherent bound $B_{{n,k}}$ (tighter $\leftarrow$)}};")

    for yv in range(0, 41, 10):
        yy = yb(yv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0b:.3f},{yy:.4f}) -- ({x0b-0.11:.3f},{yy:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0b-0.18:.3f},{yy:.4f}) {{{yv}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.5}}{{8.8}}\selectfont, text=pltInk] at (9.95,{y0b+hb/2:.3f}) {{Safe on-time admission (\%)}};")

    zt = [r for r in qb_rows if r["group"] == "zero_tol_ref"]
    q1 = sorted([r for r in qb_rows if r["group"] == "threshold_qber1"], key=lambda r: r["coherent_bound"])
    q2 = sorted([r for r in qb_rows if r["group"] == "threshold_qber2"], key=lambda r: r["coherent_bound"])
    q3 = sorted([r for r in qb_rows if r["group"] == "threshold_qber3"], key=lambda r: r["coherent_bound"])
    base_n64 = [r for r in e001 if r["n"] == 64][0]

    # Zero-tolerance vertical collapse at n=64, k=0 (QBER 0 -> 1 -> 2 -> 3%)
    x64 = xb(base_n64["coherent_bound"])
    lines.append(rf"\draw[pltMute, line width=0.75pt, ->] ({x64:.4f},{yb(base_n64['state']['safe_pct'])-0.12:.4f}) -- ({x64:.4f},{yb(zt[2]['state']['safe_pct'])+0.12:.4f});")
    for r_zt in zt:
        yy = yb(r_zt["state"]["safe_pct"])
        lines.append(rf"\filldraw[fill=white, draw=pltSlate, line width=0.75pt] ({x64:.4f},{yy:.4f}) circle (0.066cm);")
    lines.append(rf"\node[anchor=west, align=left, font=\sffamily\fontsize{{6.1}}{{7.1}}\selectfont, text=pltSub] at ({x64+0.15:.4f},{yb(21.5):.4f}) {{Zero-tol. $n=64$\\[-0.5pt](QBER 1--3\%)}};")

    # Fixed 5.25 s baseline across threshold points (~13.7-17.1%)
    f5_pts = sorted([q1[0], q3[0], q2[0], q3[1], q2[1], q3[3]], key=lambda r: r["coherent_bound"])
    f5_path = " -- ".join(f"({xb(r['coherent_bound']):.4f},{yb(r['fixed525']['safe_pct']):.4f})" for r in f5_pts)
    lines.append(rf"\draw[pltBlue, line width=1.0pt, dash pattern=on 2.5pt off 1.5pt] {f5_path};")
    for r in f5_pts:
        xx, yy = xb(r["coherent_bound"]), yb(r["fixed525"]["safe_pct"])
        lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.4pt] ({xx:.4f},{yy-0.072:.4f}) -- ({xx+0.072:.4f},{yy:.4f}) -- ({xx:.4f},{yy+0.072:.4f}) -- ({xx-0.072:.4f},{yy:.4f}) -- cycle;")
    lines.append(rf"\node[anchor=south west, font=\sffamily\fontsize{{6.4}}{{7.5}}\selectfont, text=pltBlue] at ({xb(2.0e-6):.4f},{yb(18.5):.4f}) {{Fixed 5.25 s (0\% reach)}};")

    # Threshold recovery curves for State gate (0% reach!)
    p_q1 = " -- ".join(f"({xb(r['coherent_bound']):.4f},{yb(r['state']['safe_pct']):.4f})" for r in q1)
    lines.append(rf"\draw[pltTeal, line width=1.4pt] {p_q1};")
    for r in q1:
        lines.append(rf"\filldraw[fill=pltTeal, draw=white, line width=0.45pt] ({xb(r['coherent_bound']):.4f},{yb(r['state']['safe_pct']):.4f}) circle (0.080cm);")

    p_q2 = " -- ".join(f"({xb(r['coherent_bound']):.4f},{yb(r['state']['safe_pct']):.4f})" for r in q2)
    lines.append(rf"\draw[pltBlue, line width=1.2pt] {p_q2};")
    for r in q2:
        xx, yy = xb(r["coherent_bound"]), yb(r["state"]["safe_pct"])
        lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.45pt] ({xx-0.074:.4f},{yy-0.074:.4f}) rectangle ({xx+0.074:.4f},{yy+0.074:.4f});")

    p_q3 = " -- ".join(f"({xb(r['coherent_bound']):.4f},{yb(r['state']['safe_pct']):.4f})" for r in q3)
    lines.append(rf"\draw[pltSlate, line width=1.15pt] {p_q3};")
    for r in q3:
        xx, yy = xb(r["coherent_bound"]), yb(r["state"]["safe_pct"])
        lines.append(rf"\filldraw[fill=pltSlate, draw=white, line width=0.45pt] ({xx:.4f},{yy+0.092:.4f}) -- ({xx-0.085:.4f},{yy-0.070:.4f}) -- ({xx+0.085:.4f},{yy-0.070:.4f}) -- cycle;")

    # Clean, non-overlapping operating-point labels (n, k)
    # 1% QBER (Teal): q1[0]=(512,6), q1[1]=(256,3)
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltTeal] at ({xb(q1[0]['coherent_bound']):.4f},{yb(q1[0]['state']['safe_pct'])-0.18:.4f}) {{(512, 6)}};")
    lines.append(rf"\draw[pltTeal!70, line width=0.4pt] ({xb(q1[1]['coherent_bound'])-0.04:.4f},{yb(q1[1]['state']['safe_pct'])-0.08:.4f}) -- ({xb(q1[1]['coherent_bound'])-0.14:.4f},{yb(26.8):.4f});")
    lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltTeal] at ({xb(q1[1]['coherent_bound'])-0.18:.4f},{yb(26.6):.4f}) {{(256, 3)}};")

    # 2% QBER (Blue): q2[0]=(512,8), q2[1]=(512,10)
    lines.append(rf"\node[anchor=north east, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltBlue] at ({xb(q2[0]['coherent_bound'])-0.06:.4f},{yb(q2[0]['state']['safe_pct'])-0.16:.4f}) {{(512, 8)}};")
    lines.append(rf"\draw[pltBlue!70, line width=0.4pt] ({xb(q2[1]['coherent_bound'])+0.04:.4f},{yb(q2[1]['state']['safe_pct'])+0.10:.4f}) -- ({xb(q2[1]['coherent_bound'])+0.34:.4f},{yb(38.4):.4f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltBlue] at ({xb(q2[1]['coherent_bound'])+0.36:.4f},{yb(38.8):.4f}) {{(512, 10)}};")

    # 3% QBER (Slate): q3[0]=(2048,48), q3[1]=(1024,24), q3[2]=(512,10), q3[3]=(512,12)
    lines.append(rf"\draw[pltSlate!70, line width=0.4pt] ({xb(q3[0]['coherent_bound'])+0.03:.4f},{yb(q3[0]['state']['safe_pct'])+0.11:.4f}) -- ({xb(q3[0]['coherent_bound'])+0.35:.4f},{yb(38.8):.4f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltSlate] at ({xb(q3[0]['coherent_bound'])+0.42:.4f},{yb(39.2):.4f}) {{(2048, 48)}};")

    lines.append(rf"\draw[pltSlate!70, line width=0.4pt] ({xb(q3[1]['coherent_bound'])-0.04:.4f},{yb(q3[1]['state']['safe_pct'])+0.11:.4f}) -- ({xb(q3[1]['coherent_bound'])-0.48:.4f},{yb(38.6):.4f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltSlate] at ({xb(q3[1]['coherent_bound'])-0.54:.4f},{yb(39.0):.4f}) {{(1024, 24)}};")

    lines.append(rf"\draw[pltSlate!70, line width=0.4pt] ({xb(q3[2]['coherent_bound'])-0.05:.4f},{yb(q3[2]['state']['safe_pct'])-0.09:.4f}) -- ({xb(q3[2]['coherent_bound'])-0.16:.4f},{yb(21.8):.4f});")
    lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{6.1}}{{7.1}}\selectfont, text=pltSlate] at ({xb(q3[2]['coherent_bound'])-0.20:.4f},{yb(21.6):.4f}) {{(512, 10)}};")

    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltSlate] at ({xb(q3[3]['coherent_bound'])-0.04:.4f},{yb(q3[3]['state']['safe_pct'])+0.18:.4f}) {{(512, 12)}};")

    # Clean unboxed legend in completely empty bottom-left space (y = 2..12%, strictly below Fixed 5.25 s!)
    lbx, lby = 11.12, yb(10.0)
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.4}}\bfseries\selectfont, text=pltInk] at ({lbx:.3f},{lby+0.30:.3f}) {{State gate (0\% reach), $(n,k)$:}};")
    lines.append(rf"\draw[pltTeal, line width=1.35pt] ({lbx:.3f},{lby:.3f}) -- ({lbx+0.44:.3f},{lby:.3f});")
    lines.append(rf"\filldraw[fill=pltTeal, draw=white, line width=0.4pt] ({lbx+0.22:.3f},{lby:.3f}) circle (0.064cm);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.4}}\selectfont, text=pltInk] at ({lbx+0.54:.3f},{lby:.3f}) {{1\% QBER}};")

    lby2 = lby - 0.30
    lines.append(rf"\draw[pltBlue, line width=1.15pt] ({lbx:.3f},{lby2:.3f}) -- ({lbx+0.44:.3f},{lby2:.3f});")
    lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.4pt] ({lbx+0.22-0.060:.3f},{lby2-0.060:.3f}) rectangle ({lbx+0.22+0.060:.3f},{lby2+0.060:.3f});")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.4}}\selectfont, text=pltInk] at ({lbx+0.54:.3f},{lby2:.3f}) {{2\% QBER}};")

    lby3 = lby2 - 0.30
    lines.append(rf"\draw[pltSlate, line width=1.1pt] ({lbx:.3f},{lby3:.3f}) -- ({lbx+0.44:.3f},{lby3:.3f});")
    lines.append(rf"\filldraw[fill=pltSlate, draw=white, line width=0.4pt] ({lbx+0.22:.3f},{lby3+0.072:.3f}) -- ({lbx+0.22-0.068:.3f},{lby3-0.054:.3f}) -- ({lbx+0.22+0.068:.3f},{lby3-0.054:.3f}) -- cycle;")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.4}}{{7.4}}\selectfont, text=pltInk] at ({lbx+0.54:.3f},{lby3:.3f}) {{3\% QBER}};")

    lines.extend([r"\end{tikzpicture}%", r"}%"])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# FIG 4: Fixed-wait Pareto frontier (single-column)
# ---------------------------------------------------------------------------
def build_fig4_pareto(pdata: dict[str, Any]) -> str:
    x0, w = 1.45, 7.15
    y0, h = 1.12, 4.78

    def xp(v: float) -> float:
        return x0 + (v + 16.0) / (465.0 + 16.0) * w

    def yp(v: float) -> float:
        return y0 + (v + 10.0) / (715.0 + 10.0) * h

    frontier = pdata["fig3_frontier"]
    fset = set(map(tuple, frontier))
    grey = [p for p in pdata["fig3_grey"] if tuple(p) not in fset and tuple(p) != (363, 492)]
    fpath = " -- ".join(f"({xp(x):.4f},{yp(y):.4f})" for x, y in frontier)

    lines = [
        r"\resizebox{\columnwidth}{!}{%",
        r"\begin{tikzpicture}[x=1cm, y=1cm, font=\sffamily, >=Stealth, every node/.style={inner sep=0pt, outer sep=0pt}]",
        PALETTE_DEFS,
        r"\useasboundingbox (0,0) rectangle (8.80,6.10);",
        rf"\draw[pltInk, line width=0.6pt] ({x0:.3f},{y0:.3f}) -- ({x0+w:.3f},{y0:.3f});",
        rf"\draw[pltInk, line width=0.6pt] ({x0:.3f},{y0:.3f}) -- ({x0:.3f},{y0+h:.3f});",
    ]
    for xv in range(0, 401, 100):
        xx = xp(xv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xx:.4f},{y0:.3f}) -- ({xx:.4f},{y0-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({xx:.4f},{y0-0.18:.3f}) {{{xv}}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at ({x0+w/2:.3f},0.46) {{Unauthorized boundary reaches}};")

    for yv in range(0, 601, 200):
        yy = yp(yv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0:.3f},{yy:.4f}) -- ({x0-0.11:.3f},{yy:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0-0.18:.3f},{yy:.4f}) {{{yv}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at (0.48,{y0+h/2:.3f}) {{On-time entries}};")

    lines.append(rf"\draw[pltTeal, line width=0.55pt, dash pattern=on 2.2pt off 1.8pt] ({xp(14):.4f},{yp(417):.4f}) -- ({xp(300):.4f},{yp(417):.4f});")
    lines.append(rf"\draw[pltTeal, line width=0.55pt] ({xp(300):.4f},{yp(417):.4f}) -- ({xp(300):.4f},{yp(432):.4f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.4}}{{7.6}}\selectfont, text=pltTeal] at ({xp(186):.4f},{yp(432):.4f}) {{Fixed $\ge$417 $\Rightarrow$ $\ge$300 reaches}};")

    lines.append(rf"\draw[pltTeal, line width=0.72pt, <->] ({xp(26):.4f},{yp(226):.4f}) -- ({xp(26):.4f},{yp(407):.4f});")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.9}}{{8.0}}\bfseries\selectfont, text=pltTeal] at ({xp(40):.4f},{yp(335):.4f}) {{+201 entries}};")

    for gx, gy in grey:
        lines.append(rf"\fill[pltGray, opacity=0.75] ({xp(gx):.4f},{yp(gy):.4f}) circle (0.056cm);")

    lines.append(rf"\draw[pltBlue, line width=0.95pt, dash pattern=on 2.8pt off 1.5pt] {fpath};")
    for fx, fy in frontier:
        lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.45pt] ({xp(fx):.4f},{yp(fy):.4f}) circle (0.072cm);")

    lines.append(rf"\filldraw[fill=pltRed, draw=white, line width=0.55pt] ({xp(363)-0.095:.4f},{yp(492)-0.095:.4f}) rectangle ({xp(363)+0.095:.4f},{yp(492)+0.095:.4f});")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltRed] at ({xp(368):.4f},{yp(458):.4f}) {{12 s fixed gate}};")

    lines.append(rf"\node[anchor=north west, font=\sffamily\fontsize{{6.5}}{{7.7}}\selectfont, text=pltBlue] at ({xp(20):.4f},{yp(198):.4f}) {{Best zero-reach fixed (5.25 s: 0, 216)}};")

    lines.append(rf"\node[star, star points=5, star point ratio=2.25, fill=pltTeal, draw=white, line width=0.5pt, minimum size=0.31cm, inner sep=0pt] at ({xp(0):.4f},{yp(417):.4f}) {{}};")
    lines.append(rf"\node[anchor=west, align=left, font=\sffamily\fontsize{{7.0}}{{8.1}}\bfseries\selectfont, text=pltTeal] at ({xp(14):.4f},{yp(530):.4f}) {{State gate\\(0, 417)}};")

    lx, ly = xp(18), yp(670)
    lines.append(rf"\fill[pltGray, opacity=0.85] ({lx+0.18:.4f},{ly:.4f}) circle (0.058cm);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({lx+0.44:.4f},{ly:.4f}) {{Fixed outcome}};")
    ly2 = ly - 0.36
    lines.append(rf"\draw[pltBlue, line width=0.95pt, dash pattern=on 2.6pt off 1.4pt] ({lx:.4f},{ly2:.4f}) -- ({lx+0.36:.4f},{ly2:.4f});")
    lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.4pt] ({lx+0.18:.4f},{ly2:.4f}) circle (0.068cm);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({lx+0.44:.4f},{ly2:.4f}) {{Fixed frontier}};")

    lines.extend([r"\end{tikzpicture}%", r"}%"])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# FIG 5: Speed crossover + reach timing and trajectories
# ---------------------------------------------------------------------------
def build_fig5_phase(pdata: dict[str, Any]) -> str:
    x0a, wa = 1.48, 7.22
    y0a, ha = 1.35, 5.50

    def xa(v: float) -> float:
        return x0a + (v - 5.85) / (11.15 - 5.85) * wa

    def ya(p: float) -> float:
        return y0a + (p - 15.0) / (69.0 - 15.0) * ha

    fixed12 = [(6, 43.75), (7, 43.75), (8, 43.75), (9, 43.75), (10, 43.75), (11, 37.50)]
    state_g = [(6, 65.625), (7, 53.125), (8, 32.8125), (9, 25.0), (10, 21.875), (11, 18.75)]
    v_cross = 7.0 + (53.125 - 43.75) / (53.125 - 32.8125)

    f12_path = " -- ".join(f"({xa(v):.4f},{ya(p):.4f})" for v, p in fixed12)
    sg_path = " -- ".join(f"({xa(v):.4f},{ya(p):.4f})" for v, p in state_g)

    lines = [
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tikzpicture}[x=1cm, y=1cm, font=\sffamily, every node/.style={inner sep=0pt, outer sep=0pt}]",
        PALETTE_DEFS,
        r"\useasboundingbox (0,0) rectangle (18.2,7.75);",
        rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0a:.3f},7.26) {{\textbf{{(a)}}\hspace{{4pt}}Admission by closing speed}};",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0a:.3f}) -- ({x0a+wa:.3f},{y0a:.3f});",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0a:.3f}) -- ({x0a:.3f},{y0a+ha:.3f});",
    ]
    for xv in range(6, 12):
        xx = xa(xv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xx:.4f},{y0a:.3f}) -- ({xx:.4f},{y0a-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({xx:.4f},{y0a-0.18:.3f}) {{{xv}}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at ({x0a+wa/2:.3f},0.62) {{Closing speed (m/s)}};")
    for yv in range(20, 61, 10):
        yy = ya(yv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0a:.3f},{yy:.4f}) -- ({x0a-0.11:.3f},{yy:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0a-0.18:.3f},{yy:.4f}) {{{yv}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at (0.62,{y0a+ha/2:.3f}) {{On-time admission (\%)}};")

    lines.append(rf"\fill[pltTeal, opacity=0.075] ({xa(6):.4f},{ya(43.75):.4f}) -- ({xa(6):.4f},{ya(65.625):.4f}) -- ({xa(7):.4f},{ya(53.125):.4f}) -- ({xa(v_cross):.4f},{ya(43.75):.4f}) -- cycle;")
    lines.append(rf"\fill[pltRed, opacity=0.06] ({xa(v_cross):.4f},{ya(43.75):.4f}) -- ({xa(8):.4f},{ya(43.75):.4f}) -- ({xa(9):.4f},{ya(43.75):.4f}) -- ({xa(10):.4f},{ya(43.75):.4f}) -- ({xa(11):.4f},{ya(37.50):.4f}) -- ({xa(11):.4f},{ya(18.75):.4f}) -- ({xa(10):.4f},{ya(21.875):.4f}) -- ({xa(9):.4f},{ya(25.0):.4f}) -- ({xa(8):.4f},{ya(32.8125):.4f}) -- cycle;")
    lines.append(rf"\draw[pltRed, line width=1.25pt, dash pattern=on 4.2pt off 2.0pt] {f12_path};")
    for v, p in fixed12:
        lines.append(rf"\filldraw[fill=pltRed, draw=white, line width=0.5pt] ({xa(v)-0.082:.4f},{ya(p)-0.082:.4f}) rectangle ({xa(v)+0.082:.4f},{ya(p)+0.082:.4f});")
    lines.append(rf"\draw[pltTeal, line width=1.45pt] {sg_path};")
    for v, p in state_g:
        lines.append(rf"\filldraw[fill=pltTeal, draw=white, line width=0.5pt] ({xa(v):.4f},{ya(p):.4f}) circle (0.085cm);")

    lx, ly = 1.75, 2.25
    lines.append(rf"\draw[pltRed, line width=1.25pt, dash pattern=on 4.0pt off 1.8pt] ({lx:.3f},{ly:.3f}) -- ({lx+0.55:.3f},{ly:.3f});")
    lines.append(rf"\filldraw[fill=pltRed, draw=white, line width=0.45pt] ({lx+0.275-0.07:.3f},{ly-0.07:.3f}) rectangle ({lx+0.275+0.07:.3f},{ly+0.07:.3f});")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({lx+0.68:.3f},{ly:.3f}) {{Fixed 12 s}};")
    ly2 = ly - 0.40
    lines.append(rf"\draw[pltTeal, line width=1.45pt] ({lx:.3f},{ly2:.3f}) -- ({lx+0.55:.3f},{ly2:.3f});")
    lines.append(rf"\filldraw[fill=pltTeal, draw=white, line width=0.45pt] ({lx+0.275:.3f},{ly2:.3f}) circle (0.075cm);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({lx+0.68:.3f},{ly2:.3f}) {{State gate}};")

    ix0, iw = 5.48, 2.95
    iy0, ih = 4.92, 1.82

    def xi(v: float) -> float:
        return ix0 + (v - 7.28) / 0.10 * iw

    def yi(d: float) -> float:
        return iy0 + (d + 3.35) / (1.85 + 3.35) * ih

    b_lo, b_hi = pdata["fig4a_band"]
    lines.append(rf"\fill[pltTeal, opacity=0.11] ({xi(b_lo):.4f},{iy0:.3f}) rectangle ({xi(b_hi):.4f},{iy0+ih:.3f});")
    lines.append(rf"\draw[pltMute, line width=0.45pt] ({ix0:.3f},{yi(0):.4f}) -- ({ix0+iw:.3f},{yi(0):.4f});")
    inset_path = " -- ".join(f"({xi(v):.4f},{yi(d):.4f})" for v, d in pdata["fig4a_inset"])
    lines.append(rf"\draw[pltTeal, line width=1.15pt] {inset_path};")
    lines.append(rf"\draw[pltInk, line width=0.55pt] ({ix0:.3f},{iy0:.3f}) -- ({ix0+iw:.3f},{iy0:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.55pt] ({ix0:.3f},{iy0:.3f}) -- ({ix0:.3f},{iy0+ih:.3f});")
    for xv in [7.28, 7.33, 7.38]:
        xx = xi(xv)
        lines.append(rf"\draw[pltInk, line width=0.5pt] ({xx:.4f},{iy0:.3f}) -- ({xx:.4f},{iy0-0.08:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.0}}{{7.0}}\selectfont, text=pltInk] at ({xx:.4f},{iy0-0.13:.3f}) {{{xv:.2f}}};")
    for yv, ytxt in [(-1.56, r"\ensuremath{-}1.56"), (0, "0"), (1.56, "+1.56")]:
        yy = yi(yv)
        lines.append(rf"\draw[pltInk, line width=0.5pt] ({ix0:.3f},{yy:.4f}) -- ({ix0-0.08:.3f},{yy:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{6.0}}{{7.0}}\selectfont, text=pltInk] at ({ix0-0.13:.3f},{yy:.4f}) {{{ytxt}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{6.2}}{{7.2}}\selectfont, text=pltSub] at ({ix0-0.84:.3f},{iy0+ih/2:.3f}) {{Diff. (pp)}};")

    x0b, wb = 10.85, 7.05
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0b:.3f},7.26) {{\textbf{{(b)}}\hspace{{4pt}}Reach timing and trajectories}};")

    split_x = x0b + (228.0 / 363.0) * wb
    lines.append(rf"\fill[pltRed] ({x0b:.3f},6.34) rectangle ({split_x-0.03:.4f},6.86);")
    lines.append(rf"\fill[pltCoral] ({split_x+0.03:.4f},6.34) rectangle ({x0b+wb:.3f},6.86);")
    lines.append(rf"\node[font=\sffamily\fontsize{{7.0}}{{8.2}}\bfseries\selectfont, text=white] at ({(x0b+split_x)/2:.4f},6.60) {{228 by trip}};")
    lines.append(rf"\node[font=\sffamily\fontsize{{7.0}}{{8.2}}\bfseries\selectfont, text=pltInk] at ({(split_x+x0b+wb)/2:.4f},6.60) {{135 after}};")

    def xt(t: float) -> float:
        return x0b + (t - 7.0) / 15.0 * wb

    y6_0, h6 = 3.86, 1.84

    def y6(pos: float) -> float:
        return y6_0 + (pos + 70.0) / 84.0 * h6

    lines.append(rf"\begin{{scope}}\clip ({x0b:.3f},{y6_0:.3f}) rectangle ({x0b+wb:.3f},{y6_0+h6:.3f});")
    lines.append(rf"\fill[pltRed, opacity=0.075] ({x0b:.3f},{y6(0):.4f}) rectangle ({x0b+wb:.3f},{y6_0+h6:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0b:.3f},{y6(0):.4f}) -- ({x0b+wb:.3f},{y6(0):.4f});")
    lines.append(rf"\draw[pltMute, line width=0.6pt, dash pattern=on 1.2pt off 1.5pt] ({xt(13):.4f},{y6_0:.3f}) -- ({xt(13):.4f},{y6_0+h6:.3f});")
    p6f = " -- ".join(f"({xt(t):.4f},{y6(p):.4f})" for t, p in pdata["fig4b_6_fixed"])
    p6s = " -- ".join(f"({xt(t):.4f},{y6(p):.4f})" for t, p in pdata["fig4b_6_state"])
    lines.append(rf"\draw[pltRed, line width=1.25pt, dash pattern=on 4.0pt off 1.8pt] {p6f};")
    lines.append(rf"\draw[pltTeal, line width=1.35pt] {p6s};")
    lines.append(r"\end{scope}")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y6_0:.3f}) -- ({x0b+wb:.3f},{y6_0:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y6_0:.3f}) -- ({x0b:.3f},{y6_0+h6:.3f});")
    for tv in range(8, 23, 2):
        lines.append(rf"\draw[pltInk, line width=0.5pt] ({xt(tv):.4f},{y6_0:.3f}) -- ({xt(tv):.4f},{y6_0-0.09:.3f});")
    for pv, pl in [(-50, r"\ensuremath{-}50"), (0, "0")]:
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0b:.3f},{y6(pv):.4f}) -- ({x0b-0.11:.3f},{y6(pv):.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0b-0.18:.3f},{y6(pv):.4f}) {{{pl}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.4}}{{8.6}}\selectfont, text=pltInk] at (10.02,{y6_0+h6/2:.3f}) {{Position (m)}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.2}}{{8.4}}\bfseries\selectfont, text=pltInk] at ({x0b+0.25:.3f},{y6(-14):.4f}) {{6 m/s}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.6}}{{7.8}}\selectfont, text=pltSub] at ({xt(13.25):.4f},{y6(-16):.4f}) {{Permit arrival}};")

    y9_0, h9 = 1.35, 1.84

    def y9(pos: float) -> float:
        return y9_0 + (pos + 70.0) / 84.0 * h9

    lines.append(rf"\begin{{scope}}\clip ({x0b:.3f},{y9_0:.3f}) rectangle ({x0b+wb:.3f},{y9_0+h9:.3f});")
    lines.append(rf"\fill[pltRed, opacity=0.085] ({x0b:.3f},{y9(0):.4f}) rectangle ({x0b+wb:.3f},{y9_0+h9:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0b:.3f},{y9(0):.4f}) -- ({x0b+wb:.3f},{y9(0):.4f});")
    lines.append(rf"\draw[pltMute, line width=0.6pt, dash pattern=on 1.2pt off 1.5pt] ({xt(13):.4f},{y9_0:.3f}) -- ({xt(13):.4f},{y9_0+h9:.3f});")
    p9f = " -- ".join(f"({xt(t):.4f},{y9(p):.4f})" for t, p in pdata["fig4b_9_fixed"])
    p9s = " -- ".join(f"({xt(t):.4f},{y9(p):.4f})" for t, p in pdata["fig4b_9_state"])
    lines.append(rf"\draw[pltRed, line width=1.25pt, dash pattern=on 4.0pt off 1.8pt] {p9f};")
    lines.append(rf"\draw[pltTeal, line width=1.35pt] {p9s};")
    lines.append(r"\end{scope}")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y9_0:.3f}) -- ({x0b+wb:.3f},{y9_0:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y9_0:.3f}) -- ({x0b:.3f},{y9_0+h9:.3f});")
    for tv in range(8, 23, 2):
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xt(tv):.4f},{y9_0:.3f}) -- ({xt(tv):.4f},{y9_0-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({xt(tv):.4f},{y9_0-0.18:.3f}) {{{tv}}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at ({x0b+wb/2:.3f},0.62) {{Mission time (s)}};")
    for pv, pl in [(-50, r"\ensuremath{-}50"), (0, "0")]:
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0b:.3f},{y9(pv):.4f}) -- ({x0b-0.11:.3f},{y9(pv):.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0b-0.18:.3f},{y9(pv):.4f}) {{{pl}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.4}}{{8.6}}\selectfont, text=pltInk] at (10.02,{y9_0+h9/2:.3f}) {{Position (m)}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.2}}{{8.4}}\bfseries\selectfont, text=pltInk] at ({x0b+0.25:.3f},{y9(-14):.4f}) {{9 m/s}};")

    lines.extend([r"\end{tikzpicture}%", r"}%"])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# FIG 6: Execution evidence
# ---------------------------------------------------------------------------
def build_fig6_faults(pdata: dict[str, Any]) -> str:
    y0, h = 1.45, 3.65
    x0a, wa = 1.35, 3.80

    def ya(v: float) -> float:
        return y0 + (v / 4.75) * h

    x0b, wb = 7.25, 4.50

    def xb(ms: float) -> float:
        return x0b + (ms / 1.42) * wb

    y_com = y0 + 0.78 * h
    y_ref = y0 + 0.24 * h
    x0c, wc = 13.25, 4.75

    lines = [
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tikzpicture}[x=1cm, y=1cm, font=\sffamily, every node/.style={inner sep=0pt, outer sep=0pt}]",
        PALETTE_DEFS,
        r"\useasboundingbox (0,0) rectangle (18.2,5.85);",
        rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0a:.3f},5.40) {{\textbf{{(a)}}\hspace{{4pt}}Modeled FCC deadlines}};",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0:.3f}) -- ({x0a+wa:.3f},{y0:.3f});",
        rf"\draw[pltInk, line width=0.6pt] ({x0a:.3f},{y0:.3f}) -- ({x0a:.3f},{y0+h:.3f});",
    ]
    for yv in range(0, 5):
        yy = ya(yv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0a:.3f},{yy:.4f}) -- ({x0a-0.11:.3f},{yy:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0a-0.18:.3f},{yy:.4f}) {{{yv}}};")
    lines.append(rf"\node[rotate=90, anchor=south, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at (0.62,{y0+h/2:.3f}) {{Missed deadlines / 200}};")

    bx1, bx2, bw = x0a + 1.08, x0a + 2.72, 0.84
    lines.append(rf"\draw[pltTeal, line width=1.6pt] ({bx1-bw/2:.3f},{y0+0.025:.3f}) -- ({bx1+bw/2:.3f},{y0+0.025:.3f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{8.0}}{{9.2}}\bfseries\selectfont, text=pltTeal] at ({bx1:.3f},{y0+0.15:.3f}) {{0}};")
    lines.append(rf"\fill[pltRed] ({bx2-bw/2:.3f},{y0:.3f}) rectangle ({bx2+bw/2:.3f},{ya(4):.4f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{8.0}}{{9.2}}\bfseries\selectfont, text=pltRed] at ({bx2:.3f},{ya(4)+0.12:.4f}) {{4}};")
    for bxx, blbl in [(bx1, r"Preemptible\\[-1pt]flood"), (bx2, r"40 ms\\[-1pt]block")]:
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({bxx:.3f},{y0:.3f}) -- ({bxx:.3f},{y0-0.11:.3f});")
        lines.append(rf"\node[anchor=north, align=center, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({bxx:.3f},{y0-0.18:.3f}) {{{blbl}}};")

    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0b:.3f},5.40) {{\textbf{{(b)}}\hspace{{4pt}}Measured host latency}};")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y0:.3f}) -- ({x0b+wb:.3f},{y0:.3f});")
    lines.append(rf"\draw[pltInk, line width=0.6pt] ({x0b:.3f},{y0:.3f}) -- ({x0b:.3f},{y0+h:.3f});")
    for xv in [0.0, 0.5, 1.0]:
        xx = xb(xv)
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({xx:.4f},{y0:.3f}) -- ({xx:.4f},{y0-0.11:.3f});")
        lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({xx:.4f},{y0-0.18:.3f}) {{{xv:.1f}}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{7.6}}{{8.8}}\selectfont, text=pltInk] at ({x0b+wb/2:.3f},0.65) {{Latency (ms)}};")
    for yy, lbl in [(y_com, "Commit"), (y_ref, "First refusal")]:
        lines.append(rf"\draw[pltInk, line width=0.55pt] ({x0b:.3f},{yy:.4f}) -- ({x0b-0.11:.3f},{yy:.4f});")
        lines.append(rf"\node[anchor=east, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltInk] at ({x0b-0.18:.3f},{yy:.4f}) {{{lbl}}};")

    for ms, jn in pdata["fig5b_commit_pts"]:
        lines.append(rf"\fill[pltTeal, opacity=0.28] ({xb(ms):.4f},{y_com + jn*0.28:.4f}) circle (0.042cm);")
    for ms, jn in pdata["fig5b_refusal_pts"]:
        lines.append(rf"\fill[pltTeal, opacity=0.28] ({xb(ms):.4f},{y_ref + jn*0.28:.4f}) circle (0.042cm);")

    bh = 0.27
    for yy, box, max_txt, max_ms in [
        (y_com, pdata["fig5b_commit_box"], "0.321", 0.321),
        (y_ref, pdata["fig5b_refusal_box"], "1.136", 1.136),
    ]:
        lines.append(rf"\draw[pltInk, line width=0.65pt] ({xb(box['min']):.4f},{yy:.4f}) -- ({xb(box['q1']):.4f},{yy:.4f});")
        lines.append(rf"\draw[pltInk, line width=0.65pt] ({xb(box['q3']):.4f},{yy:.4f}) -- ({xb(box['max']):.4f},{yy:.4f});")
        lines.append(rf"\draw[pltInk, line width=0.65pt] ({xb(box['min']):.4f},{yy-bh*0.5:.4f}) -- ({xb(box['min']):.4f},{yy+bh*0.5:.4f});")
        lines.append(rf"\draw[pltInk, line width=0.65pt] ({xb(box['max']):.4f},{yy-bh*0.5:.4f}) -- ({xb(box['max']):.4f},{yy+bh*0.5:.4f});")
        lines.append(rf"\filldraw[fill=pltBlueTint, draw=pltInk, line width=0.68pt] ({xb(box['q1']):.4f},{yy-bh:.4f}) rectangle ({xb(box['q3']):.4f},{yy+bh:.4f});")
        lines.append(rf"\draw[pltTeal, line width=1.45pt] ({xb(box['med']):.4f},{yy-bh:.4f}) -- ({xb(box['med']):.4f},{yy+bh:.4f});")
        lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({xb(max_ms)+0.16:.4f},{yy:.4f}) {{{max_txt}}};")

    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{8.2}}{{9.6}}\selectfont, text=pltInk] at ({x0c:.3f},5.40) {{\textbf{{(c)}}\hspace{{4pt}}Fault and replay}};")
    ty = 3.92
    t_f, t_d, t_b = x0c + 0.60, x0c + 2.35, x0c + 3.22
    lines.append(rf"\draw[pltInk, line width=0.75pt] ({t_f:.3f},{ty:.3f}) -- ({x0c+wc-0.30:.3f},{ty:.3f});")
    lines.append(rf"\draw[pltRed, line width=0.5pt] ({t_f:.3f},{ty+0.11:.3f}) -- ({t_f:.3f},{ty+0.44:.3f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltRed] at ({t_f:.3f},{ty+0.50:.3f}) {{Fault}};")
    lines.append(rf"\draw[pltBlue, line width=0.5pt] ({t_d:.3f},{ty+0.11:.3f}) -- ({t_d:.3f},{ty+0.44:.3f});")
    lines.append(rf"\node[anchor=south, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltBlue] at ({t_d:.3f},{ty+0.50:.3f}) {{Detected}};")
    lines.append(rf"\draw[pltTeal, line width=0.5pt] ({t_b:.3f},{ty+0.11:.3f}) -- ({t_b+0.25:.3f},{ty+0.38:.3f});")
    lines.append(rf"\node[anchor=south west, align=left, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltTeal] at ({t_b+0.28:.3f},{ty+0.34:.3f}) {{Trip and\\[-0.5pt]brake}};")
    lines.append(rf"\filldraw[fill=pltRed, draw=white, line width=0.55pt] ({t_f:.3f},{ty:.3f}) circle (0.088cm);")
    lines.append(rf"\filldraw[fill=pltBlue, draw=white, line width=0.55pt] ({t_d:.3f},{ty:.3f}) circle (0.088cm);")
    lines.append(rf"\filldraw[fill=pltTeal, draw=white, line width=0.55pt] ({t_b:.3f},{ty:.3f}) circle (0.088cm);")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({t_f:.3f},{ty-0.20:.3f}) {{1.00}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({t_d:.3f},{ty-0.20:.3f}) {{1.10}};")
    lines.append(rf"\node[anchor=north, font=\sffamily\fontsize{{6.8}}{{8.0}}\selectfont, text=pltInk] at ({t_b+0.12:.3f},{ty-0.20:.3f}) {{1.15 s}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{6.5}}{{7.6}}\selectfont, text=pltSub] at ({x0c:.3f},4.96) {{Gateway outage (model time)}};")

    lines.append(rf"\draw[pltRule, line width=0.5pt] ({x0c:.3f},3.10) -- ({x0c+wc:.3f},3.10);")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.4}}{{8.6}}\bfseries\selectfont, text=pltInk] at ({x0c:.3f},2.64) {{Software log reopen and replay}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.0}}{{8.2}}\selectfont, text=pltSub] at ({x0c:.3f},2.16) {{0, 32, or 256 queued copies}};")
    lines.append(rf"\node[anchor=west, font=\sffamily\fontsize{{7.5}}{{8.8}}\bfseries\selectfont, text=pltTeal] at ({x0c:.3f},1.64) {{0 stale starts in 36 probes}};")

    lines.extend([r"\end{tikzpicture}%", r"}%"])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# FIG S1: Supplement clock-window separation
# ---------------------------------------------------------------------------
FIG_S1_BODY = r"""\begin{tikzpicture}[>=Stealth,font=\sffamily\small]
\definecolor{pltInk}{RGB}{26,26,26}
\definecolor{pltSub}{RGB}{72,78,86}
\definecolor{pltBlue}{RGB}{60,84,136}
\definecolor{pltTeal}{RGB}{0,139,116}

\draw[->, line width=0.75pt, pltInk] (0,0) -- (13.8,0) node[right, font=\sffamily\small, text=pltInk]{Real time};
\draw[fill=pltBlue!14, draw=pltBlue, line width=0.7pt] (5.2,-0.19) rectangle (7.2,0.19);
\draw[fill=pltTeal!14, draw=pltTeal, line width=0.7pt] (9.2,-0.19) rectangle (12.4,0.19);

\draw[pltInk, line width=0.65pt] (5.2,0.28) -- (5.2,-0.28) node[below=2.5mm, text=pltInk]{\(C-\delta\)};
\draw[pltInk, line width=0.65pt] (7.2,0.28) -- (7.2,-0.28) node[below=2.5mm, text=pltInk]{\(C+\delta\)};
\draw[pltInk, line width=0.65pt] (9.2,0.28) -- (9.2,-0.28) node[below=2.5mm, text=pltInk]{\(C+\delta+s\)};

\node[align=center, text=pltSub, font=\sffamily\footnotesize] at (2.4,0.88){First answer fixed\\One challenge per verifier};
\node[align=center, text=pltBlue, font=\sffamily\footnotesize\bfseries] at (6.2,0.92){Clock-dependent\\window closure};
\node[align=center, text=pltTeal, font=\sffamily\footnotesize\bfseries] at (10.8,0.92){Private output\\can begin};

\draw[<->, pltInk, line width=0.65pt] (7.25,-1.08) -- (9.15,-1.08)
  node[midway, below=1.5pt, font=\sffamily\footnotesize, text=pltInk]{Separation \(s\)};
\end{tikzpicture}"""

PREVIEW_WRAPPER = r"""\RequirePackage{fix-cm}
\documentclass[11pt,a4paper]{article}
\usepackage[margin=1.6cm]{geometry}
\usepackage[T1]{fontenc}
\usepackage{helvet}
\usepackage{xcolor}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning,calc,shapes.geometric}

\pagestyle{empty}
\begin{document}
\section*{Fig. 1 -- System Architecture}
\noindent\input{fig1_architecture.tex}

\vspace{1.0cm}
\section*{Fig. 2 -- Provider Service Outcomes}
\noindent\input{fig2_provider_service.tex}

\clearpage
\section*{Fig. 3 -- Exclusivity, Admission, and Safety Frontier}
\noindent\input{fig3_tradeoff.tex}

\vspace{1.0cm}
\section*{Fig. 4 -- Fixed-Wait Pareto Frontier}
\begin{minipage}{0.48\textwidth}
\input{fig4_pareto.tex}
\end{minipage}

\clearpage
\section*{Fig. 5 -- Speed Crossover and Approach Trajectories}
\noindent\input{fig5_phase_and_speed.tex}

\vspace{1.0cm}
\section*{Fig. 6 -- Execution, Host Latency, and Fault Replay}
\noindent\input{fig6_faults.tex}

\clearpage
\section*{Fig. S1 -- Timing Window Separation}
\begin{center}
\input{figS1_timing_window.tex}
\end{center}
\end{document}
"""


def export_standalone_figures(pdata: dict[str, Any], edata: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove old legacy filenames if re-numbered cleanly
    for stale in ("fig3_pareto.tex", "fig4_phase_and_speed.tex", "fig5_faults.tex"):
        p = out_dir / stale
        if p.exists():
            p.unlink()
    outputs = {
        "fig1_architecture.tex": FIG1_BODY + "\n",
        "fig2_provider_service.tex": build_fig2(pdata) + "\n",
        "fig3_tradeoff.tex": build_fig3_tradeoff(edata) + "\n",
        "fig4_pareto.tex": build_fig4_pareto(pdata) + "\n",
        "fig5_phase_and_speed.tex": build_fig5_phase(pdata) + "\n",
        "fig6_faults.tex": build_fig6_faults(pdata) + "\n",
        "figS1_timing_window.tex": FIG_S1_BODY + "\n",
        "preview_all.tex": PREVIEW_WRAPPER,
    }
    for name, content in outputs.items():
        (out_dir / name).write_text(content, encoding="utf-8")
    print(f"Exported {len(outputs)} standalone TikZ files to {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate vector TikZ figures from verified plot datasets.")
    parser.add_argument("--plot-data", type=Path, default=DEFAULT_PLOT_DATA)
    parser.add_argument("--extended-data", type=Path, default=DEFAULT_EXTENDED_DATA)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    args = parser.parse_args()

    pdata = json.loads(args.plot_data.read_text(encoding="utf-8"))
    edata = json.loads(args.extended_data.read_text(encoding="utf-8"))
    export_standalone_figures(pdata, edata, args.figures_dir)


if __name__ == "__main__":
    main()
