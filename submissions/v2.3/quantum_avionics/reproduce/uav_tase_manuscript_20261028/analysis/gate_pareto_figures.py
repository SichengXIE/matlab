"""Render the Pareto frontier, paired rates, and decision phases as vector figures."""

import argparse
from collections import Counter
import csv
from fractions import Fraction as F
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle

from .gate_pareto import (BASE, BRAKING, CLOCK_AGE, DESTINATION, DISTANCE, FIXED_WAIT,
                          GUARD_DISTANCE, REACTION, SPEEDS, TICK, ZOOM_TESTS, closing_speed_limit)


INK = "#1c2839"
SECONDARY = "#455570"
FIXED_COLOR = "#244b79"
STATE_COLOR = "#087d6a"
REACH_COLOR = "#b64230"


def read_csv(output, name):
    with (output / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def style_axis(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#a7b1bf")
    ax.tick_params(color="#adb7c5")
    ax.set_axisbelow(True)


def heading(fig, text, detail, left, y=.95):
    fig.text(left, y, text, fontsize=18, weight="bold", color=INK)
    fig.text(left, y - .055, detail, fontsize=10.2, color=SECONDARY)


def export(fig, output, name):
    fig.savefig(output / (name + ".pdf"))
    fig.savefig(output / (name + ".png"), dpi=165)
    plt.close(fig)


def frontier(output, result):
    fig, ax = plt.subplots(figsize=(10.1, 5.7))
    fig.subplots_adjust(left=.105, right=.964, top=.815, bottom=.14)
    heading(fig, "Timely admission versus unauthorized boundary reach",
            "1,152 assigned cases at each setting  ·  fixed waits from 0 to 22 s in 50 ms steps", .105)
    style_axis(ax)
    ax.grid(axis="y", color="#e0e5eb")
    fixed = read_csv(output, "fixed_threshold_scan.csv")
    all_points = sorted({(int(r["boundary_reaches"]), float(r["admission_pct"])) for r in fixed})
    ax.scatter(*zip(*all_points), color="#b3c0cd", s=23, zorder=2, label="Fixed settings")
    front = result["fixed_frontier"]
    x = [r["boundary_reaches"] for r in front]
    y = [r["admission_pct"] for r in front]
    ax.step(x, y, where="post", color=FIXED_COLOR, linewidth=1.6, alpha=.75, label="Fixed frontier")
    ax.plot(x, y, "o", color=FIXED_COLOR, markersize=5.5, zorder=3)
    upper = result["state"]["admission_pct"]
    ax.fill_between([0, 1.06 * max(p[0] for p in all_points)], 0, upper,
                    facecolor=STATE_COLOR, alpha=.055, zorder=0)
    ax.scatter([0], [upper], s=260, marker="*", color=STATE_COLOR, edgecolor="white",
               linewidth=1.0, clip_on=False, zorder=6, label="State-based gate")
    fixed_base = result["fixed_12_s"]
    ax.scatter([fixed_base["boundary_reaches"]], [fixed_base["admission_pct"]], s=58,
               marker="D", facecolor="white", edgecolor=REACH_COLOR, linewidth=1.6, zorder=5)
    state_count, n = result["state"]["admissions"], result["assigned"]
    fixed_safe_count = result["best_zero_reach_fixed"]["admissions"]
    ax.annotate(f"State-based\n{state_count:,}/{n:,} · {upper:.2f}%", (0, upper), (29, 39.2), color=STATE_COLOR,
                arrowprops={"arrowstyle": "-", "color": STATE_COLOR, "shrinkA": 3, "shrinkB": 8},
                fontsize=9.3, weight="bold")
    ax.annotate(f"Best fixed at zero reach\n{fixed_safe_count:,}/{n:,} · {y[0]:.2f}%",
                (0, y[0]), (30, 12.4), color=FIXED_COLOR,
                arrowprops={"arrowstyle": "-", "color": FIXED_COLOR, "shrinkA": 3, "shrinkB": 5}, fontsize=9.2)
    ax.annotate("Fixed 12 s", (fixed_base["boundary_reaches"], fixed_base["admission_pct"]),
                (fixed_base["boundary_reaches"] + 34, fixed_base["admission_pct"] - 4.8),
                color=REACH_COLOR, arrowprops={"arrowstyle": "-", "color": REACH_COLOR}, fontsize=9.2)
    iso = result["fixed_with_at_least_state_admissions"]
    ax.annotate("First fixed setting to match\nor exceed state-based admission",
                (iso["boundary_reaches"], iso["admission_pct"]), (168, 43.4),
                arrowprops={"arrowstyle": "-", "color": FIXED_COLOR, "shrinkB": 6},
                fontsize=9.0, color=FIXED_COLOR)
    ax.set(xlim=(-13, max(p[0] for p in all_points) + 33), ylim=(-1.5, 64),
           xlabel="Unauthorized boundary reaches (fewer is better)",
           ylabel="Timely admission (%)")
    ax.legend(loc="lower right", fontsize=9, frameon=False)
    export(fig, output, "fig1_fixed_threshold_pareto")


def speed_rates(output, result):
    fig, (full, detail) = plt.subplots(2, 1, figsize=(10.1, 6.8), gridspec_kw={"height_ratios": [1.18, 1.]})
    fig.subplots_adjust(left=.11, right=.975, top=.835, bottom=.119, hspace=.64)
    heading(fig, "The admission trade-off changes with closing speed",
            "192 assigned cases per speed  ·  same delivery, loss, refusal, and braking mix", .11)
    for ax in (full, detail):
        style_axis(ax)
        ax.grid(axis="y", color="#e0e5eb")

    coarse = result["coarse_speed"]
    x = [r["closing_speed_m_s"] for r in coarse]
    y = [r["state_pct"] for r in coarse]
    fine = read_csv(output, "speed_zoom.csv")
    v = [float(r["closing_speed_m_s"]) for r in fine]
    full.plot(x, [r["fixed_pct"] for r in coarse], "o--", linewidth=1.5, color=FIXED_COLOR,
              label="Fixed 12 s")
    full.plot(x[:2], y[:2], "o-", linewidth=2, color=STATE_COLOR, label="State-based")
    full.plot(x[2:], y[2:], "o-", linewidth=2, color=STATE_COLOR)
    full.step(v, [float(r["state_pct"]) for r in fine], where="post", color=STATE_COLOR, linewidth=1.5)
    full.axvspan(7, 8, color="#e7edf8", alpha=.65, zorder=0)
    full.set(xlim=(5.87, 11.15), xticks=x, ylim=(13, 72), ylabel="Timely admission (%)")
    full.legend(loc="upper right", frameon=False, ncols=2, fontsize=9.3)
    full.text(7.09, 16.5, "Sign reversal bracket", color=SECONDARY, fontsize=9.1)
    full.text(10.99, 15.5, "Markers are primary test speeds", color=SECONDARY, fontsize=8.3, ha="right")

    delta = [float(r["delta_pp"]) for r in fine]
    detail.step(v, delta, where="post", color=STATE_COLOR, linewidth=1.9, label="Scalar model, 0.01 m/s grid")
    audited = [i for i, value in enumerate(v) if F(str(value)) in ZOOM_TESTS]
    detail.plot([v[i] for i in audited], [delta[i] for i in audited], "o", markerfacecolor="white",
                markeredgecolor=INK, linestyle="None", label="Signed closed-loop replay")
    lower, upper = (r["model_speed_m_s"] for r in result["speed_breakpoints"])
    detail.axhline(0, color="#6c7c91", linewidth=1, linestyle=":")
    detail.axvspan(lower, upper, color="#ecdba6", alpha=.72, zorder=0)
    detail.annotate("Equal-admission interval", ((lower + upper) / 2, .4), (7.44, 4.6),
                    arrowprops={"arrowstyle": "-", "color": SECONDARY}, fontsize=9.1, color=SECONDARY)
    detail.set(xlim=(7, 8), ylim=(-13, 10.5), xlabel="Closing speed (m/s)",
               ylabel="State-based − fixed (pp)")
    detail.legend(loc="upper right", frameon=False, fontsize=8.9)
    export(fig, output, "fig2_admission_by_speed")


def phases(output):
    points = read_csv(output, "fixed_12s_boundary_events.csv")
    counts = Counter((float(r["braking_m_s2"]), float(r["closing_speed_m_s"]), int(r["nav_true_age_ms"]))
                     for r in points)
    fig, axes = plt.subplots(2, 2, figsize=(10.1, 7.3), sharex=True, sharey=True)
    fig.subplots_adjust(left=.10, right=.978, top=.80, bottom=.167, wspace=.16, hspace=.34)
    heading(fig, "Where the state gate changes the wait decision",
            f'{len(points)} fixed-12 s boundary reaches overlaid  ·  labels give counts at each tested coordinate', .10)
    reach_color = REACH_COLOR
    longer, earlier, equal, stale = "#d8eae3", "#dae5f4", "#ebdfc3", "#ebedf0"
    min_x, max_x = 5.64, 11.37
    age_limit = BASE.nav_max_age_ms - 2 * BASE.clock_error_ms
    guard_delay = REACTION + CLOCK_AGE + TICK
    for ax, decel in zip(axes.flat, BRAKING, strict=True):
        braking = F(str(decel))
        extend_until = closing_speed_limit(GUARD_DISTANCE, braking, FIXED_WAIT + guard_delay)
        early_from = closing_speed_limit(GUARD_DISTANCE, braking, FIXED_WAIT - TICK + guard_delay)
        boundary_from = closing_speed_limit(DISTANCE, braking, FIXED_WAIT + REACTION)
        for lo, hi, color in ((min_x, extend_until, longer), (extend_until, early_from, equal),
                              (early_from, max_x, earlier)):
            ax.add_patch(Rectangle((lo, 0), hi - lo, age_limit, facecolor=color, edgecolor="none", zorder=0))
        ax.add_patch(Rectangle((min_x, age_limit), max_x - min_x, 110 - age_limit,
                               facecolor=stale, edgecolor="none", zorder=0))
        ax.axhline(age_limit, color="#8995a5", linewidth=.65, zorder=1)
        ax.vlines(boundary_from, 0, age_limit, color=INK, linestyles="--", linewidth=1.05, zorder=2)
        cells = [(speed, age, value) for (brake, speed, age), value in counts.items() if brake == decel]
        for speed, age, value in cells:
            ax.scatter(speed, age, s=17.5 * value, color=reach_color, edgecolor="white", linewidth=.85, zorder=4)
            ax.text(speed, age, str(value), fontsize=7.8, color="white", ha="center", va="center", zorder=5)
        n = sum(value for _, _, value in cells)
        ax.set_title(f"Braking {decel:g} m/s²  ·  {n} reaches", loc="left", fontsize=11.0, weight="bold")
        ax.set(xlim=(min_x, max_x), ylim=(-8, 110), xticks=SPEEDS, yticks=(0, 50, age_limit))
        ax.yaxis.grid(color="#ffffff", linewidth=.7)
        style_axis(ax)
    fig.supxlabel("Closing speed (m/s)", y=.107, fontsize=10.5)
    fig.supylabel("True navigation sample age (ms)", x=.026, fontsize=10.5)
    handles = [
        Patch(facecolor=longer, label="State gate waits past 12 s"),
        Patch(facecolor=equal, label="Same 12 s wait"),
        Patch(facecolor=earlier, label="State gate revokes before 12 s"),
        Patch(facecolor=stale, label="Stale navigation, both revoke"),
        Line2D([], [], color=INK, ls="--", label="Fixed 12 s reach threshold without a permit"),
        Line2D([], [], marker="o", color=reach_color, ls="None", label="Observed fixed-policy boundary reaches"),
    ]
    fig.legend(handles=handles, ncols=3, loc="lower center", bbox_to_anchor=(.53, .019),
               fontsize=8.6, frameon=False, columnspacing=1.35)
    export(fig, output, "fig3_decision_phases")


def render(output):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "pdf.fonttype": 42,
                         "axes.labelcolor": INK, "xtick.labelcolor": INK, "ytick.labelcolor": INK})
    result = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    frontier(output, result)
    speed_rates(output, result)
    phases(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DESTINATION)
    opts = parser.parse_args()
    render(opts.output)
