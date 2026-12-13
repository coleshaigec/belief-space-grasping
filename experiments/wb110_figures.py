"""Two-column WB1.10 figures from recorded estimates. No interpolation of treatments."""

import json
import sys
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter
from wb110_analysis import ORDER

INK = "#182d43"
COLORS = ["#334b65", "#157da2", "#028065", "#8754a0", "#cf4b15"]
LABELS = ["Terminal", "Fixed N", "Fixed T", "Fixed N → T", "Adaptive"]
MARKERS = ["s", "^", "D", "v", "o"]
GROUPS = ["cost15", "nominal", "cost80", "overhead05", "overhead12", "independent"]
GROUP_LABELS = [
    "Cost 0.15",
    "Nominal",
    "Cost 0.80",
    "Overhead 0.5 s",
    "Overhead 12 s",
    "Independent",
]
mpl.rcParams.update(
    {
        "font.size": 8.5,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": "#adbac6",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "axes.titlesize": 9.5,
        "axes.titlepad": 9,
        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "xtick.major.size": 2,
        "ytick.major.size": 2,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "axes.axisbelow": True,
        "grid.color": "#dee5ea",
        "grid.linewidth": 0.65,
        "axes.linewidth": 0.65,
    }
)
root = Path(sys.argv[1])
dest = root / "figures"
dest.mkdir(exist_ok=True)


def finish(fig, name):
    for suffix in ("pdf", "png"):
        fig.savefig(
            dest / f"{name}.{suffix}",
            dpi=400,
            facecolor="white",
            bbox_inches="tight",
            pad_inches=0.065,
        )
    plt.close(fig)


def key(fig):
    handles = [
        Line2D([], [], marker=m, color=c, ls="none", ms=5, label=l)
        for c, m, l in zip(COLORS, MARKERS, LABELS, strict=True)
    ]
    fig.legend(
        handles=handles,
        ncol=5,
        loc="upper center",
        bbox_to_anchor=(0.52, 1.02),
        handlelength=0.9,
        columnspacing=1.5,
        fontsize=8,
    )


def physical():
    a = json.loads(Path("outputs/wb18b/characterization/transport.json").read_text())
    data = pd.DataFrame(
        [
            {**r, "k": r["cell"][0], "mu": r["cell"][1], "f": r["cell"][2]}
            for r in a["counts"]
        ]
    )
    fig, axs = plt.subplots(3, 5, figsize=(7.12, 5.3), sharex=True, sharey=True)
    fig.subplots_adjust(
        left=0.092, right=0.995, bottom=0.185, top=0.935, wspace=0.1, hspace=0.12
    )
    for i, (out, label) in enumerate(
        zip(
            ["p_success", "p_failed", "p_drop"],
            ["Delivery", "Failed pickup", "Drop"],
            strict=True,
        )
    ):
        for j, (k, group) in enumerate(data.groupby("k")):
            ax = axs[i, j]
            z = group.pivot(index="mu", columns="f", values=out)
            ax.pcolormesh(
                np.arange(7) - 0.5,
                np.arange(6) - 0.5,
                z.to_numpy(),
                cmap="viridis",
                vmin=0,
                vmax=1,
                shading="flat",
            )
            if not i:
                ax.set_title(f"{k:g} N/m")
            if not j:
                ax.set_ylabel(label, labelpad=3, fontweight="bold")
            ax.set_xticks(
                range(6), [".50", ".75", "1", "1.25", "1.5", "2"], rotation=60
            )
            ax.set_yticks(range(5), [f"{x:g}" for x in z.index])
            ax.tick_params(labelsize=7)
            for (y, x), p in np.ndenumerate(z.to_numpy()):
                if p > 0:
                    ax.text(
                        x,
                        y,
                        f"{100 * p:.0f}",
                        color="white" if p < 0.52 else "#102532",
                        ha="center",
                        va="center",
                        fontsize=5.9,
                    )
    fig.text(0.54, 0.081, "Grasp force per jaw (N)", ha="center")
    fig.text(
        -0.02,
        0.56,
        "Jaw friction coefficient, μ",
        rotation=90,
        va="center",
        ha="center",
    )
    bar = fig.colorbar(
        axs[0, 0].collections[0],
        cax=fig.add_axes((0.28, 0.033, 0.54, 0.022)),
        orientation="horizontal",
        format=PercentFormatter(1),
    )
    if bar.solids is not None:
        bar.solids.set_rasterized(False)
    bar.ax.tick_params(labelsize=7)
    fig.text(0.25, 0.043, "Cell probability", ha="right", va="center", fontsize=8)
    finish(fig, "01-transport")


def economics(groups, labels, xlabel, stem):
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.2))
    fig.subplots_adjust(left=0.093, right=0.99, wspace=0.33, bottom=0.18, top=0.76)
    key(fig)
    for n, ax in enumerate(axes):
        ax.set_title(
            ["A   Realized reward rate", "B   Adaptive minus comparator"][n], loc="left"
        )
        ax.grid(axis="y")
        ax.set_xticks(range(3), labels)
        ax.set_xlim(-0.48, 2.48)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Normalized value / s" if not n else "Difference in value / s")
        if n:
            ax.axhline(0, color=INK, lw=0.8, ls="--")
        for i, g in enumerate(groups):
            for j, p in enumerate(ORDER[: 4 if n else 5]):
                r = (contrast if n else summary).loc[g, p]
                mid = r["difference" if n else "rate"]
                ax.errorbar(
                    i + (j - (1.5 if n else 2)) * 0.14,
                    mid,
                    yerr=[[mid - r.lower], [r.upper - mid]],
                    color=COLORS[j],
                    fmt=MARKERS[j],
                    ms=4.15,
                    capsize=2,
                    elinewidth=1,
                )
        if not n:
            ax.set_ylim(bottom=0)
    finish(fig, stem)


def decomposition():
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.52), sharey=True)
    fig.subplots_adjust(left=0.155, right=0.99, wspace=0.15, bottom=0.15, top=0.78)
    key(fig)
    for ax, field, label, title in zip(
        axes,
        ["mean_reward", "throughput"],
        ["Normalized value / workpiece", "Workpieces / s"],
        ["A   Mean net reward", "B   Physical throughput"],
        strict=True,
    ):
        ax.grid(axis="x")
        ax.set_title(title, loc="left")
        ax.set_xlabel(label)
        ax.set_yticks(range(6), GROUP_LABELS)
        ax.set_ylim(5.52, -0.52)
        for i, g in enumerate(GROUPS):
            if i % 2 == 0:
                ax.axhspan(i - 0.5, i + 0.5, color="#f2f5f7", zorder=-3)
            for j, p in enumerate(ORDER):
                ax.plot(
                    summary.loc[g, p][field],
                    i + (j - 2) * 0.154,
                    marker=MARKERS[j],
                    ms=4.3,
                    color=COLORS[j],
                )
        ax.set_xlim(left=0)
    finish(fig, "04-decomposition")


def probing():
    fig, axes = plt.subplots(1, 2, figsize=(7.12, 3.12), sharey=True)
    fig.subplots_adjust(left=0.16, right=0.99, wspace=0.16, bottom=0.16, top=0.8)
    for ax, names, labels, colors, title in zip(
        axes,
        [
            ["probe_count_0", "probe_count_1", "probe_count_2"],
            ["modality_NORMAL", "modality_TRACTION"],
        ],
        [["Stop now", "One", "Two"], ["Normal", "Traction"]],
        [[COLORS[0], "#e99141", "#98360c"], [COLORS[1], COLORS[2]]],
        ["A   Probes before stopping", "B   Probe actions per 512 arrivals"],
        strict=True,
    ):
        left = np.zeros(6)
        ax.set_title(title, loc="left")
        for n, label, c in zip(names, labels, colors, strict=True):
            val = np.array([summary.loc[g, "adaptive"][n] for g in GROUPS])
            ax.barh(range(6), val, left=left, color=c, label=label, height=0.63)
            left += val
        ax.set_ylim(5.6, -0.6)
        ax.set_yticks(range(6), GROUP_LABELS)
        ax.set_xlim(0, max(535, left.max() + 14))
        ax.set_xticks([0, 128, 256, 384, 512])
        ax.set_xlabel("Workpieces" if len(names) == 3 else "Actions")
        ax.legend(
            loc="lower left",
            bbox_to_anchor=(-0.03, 1.16),
            ncol=len(names),
            fontsize=7.8,
            handlelength=1.1,
            columnspacing=1.0,
        )
        ax.grid(axis="x")
        for i, g in enumerate(GROUPS):
            r = summary.loc[g, "adaptive"]
            text = " / ".join(str(int(r[n])) for n in names)
            ax.text(
                120,
                i,
                text,
                ha="left",
                va="center",
                color=INK,
                fontsize=7.6,
                bbox={
                    "boxstyle": "round,pad=.17",
                    "facecolor": "white",
                    "alpha": 0.95,
                    "edgecolor": "none",
                },
            )
    finish(fig, "05-stopping")


def distributions():
    fig, axes = plt.subplots(1, 2, figsize=(7.12, 7.7), sharey=True)
    fig.subplots_adjust(left=0.25, right=0.995, wspace=0.1, bottom=0.07, top=0.91)
    for ax, names, labels, colors, title in zip(
        axes,
        [
            ["grade_I", "grade_II", "grade_III", "grade_IV"],
            ["outcome_SUCCESS", "outcome_FAILED", "outcome_DROP", "outcome_DIVERT"],
        ],
        [["I", "II", "III", "IV"], ["Delivery", "Failed", "Drop", "Divert"]],
        [
            ["#105677", "#409cac", "#e6be64", "#964b2c"],
            ["#127769", "#edb337", "#b6442c", "#aebecd"],
        ],
        ["A   Commercial grade", "B   Terminal outcome"],
        strict=True,
    ):
        ax.set_title(title, loc="left")
        for i, g in enumerate(GROUPS):
            for j, p in enumerate(ORDER):
                left = 0
                y = i * 6 + j
                for n, c in zip(names, colors, strict=True):
                    v = summary.loc[g, p][n] / 512
                    ax.barh(y, v, left=left, color=c, height=0.81)
                    left += v
                if ax == axes[0]:
                    ax.text(
                        -0.03,
                        y,
                        LABELS[j],
                        ha="right",
                        va="center",
                        fontsize=7.6,
                        color=COLORS[j],
                        fontweight="bold",
                    )
            if ax == axes[0]:
                ax.text(
                    -0.465,
                    i * 6 + 2,
                    GROUP_LABELS[i].replace(" ", "\n"),
                    ha="center",
                    va="center",
                    fontsize=7.7,
                )
        ax.set_yticks([])
        ax.set_xlim(0, 1)
        ax.set_ylim(34.65, -0.65)
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xlabel("Share of arrivals")
        ax.legend(
            handles=[
                Patch(color=c, label=l) for c, l in zip(colors, labels, strict=True)
            ],
            loc="lower center",
            bbox_to_anchor=(0.5, 1.045),
            ncol=4,
            handlelength=0.75,
            columnspacing=0.75,
            fontsize=7.4,
            handletextpad=0.3,
        )
    finish(fig, "06-distributions")


def diagnostic():
    fig, axes = plt.subplots(1, 3, figsize=(7.12, 3.25), sharey=True)
    fig.subplots_adjust(left=0.177, right=0.99, wspace=0.26, bottom=0.19, top=0.8)
    groups = [
        "nominal",
        "nominal-fine",
        "cost80",
        "cost80-fine",
        *[f"cost80-128-{s}" for s in (19131, 110031, 110032)],
    ]
    labels = [
        "Nominal",
        "Nominal, fine",
        "High cost",
        "High cost, fine",
        "High cost, 128 A",
        "High cost, 128 B",
        "High cost, 128 C",
    ]
    for ax in axes:
        ax.set_yticks(range(len(groups)), labels)
        ax.tick_params(axis="y", length=0)
        ax.set_ylim(len(groups) - 0.5, -0.5)
        ax.grid(axis="x")
        ax.axhspan(-0.5, 1.5, color="#f0f4f6", zorder=-3)
        ax.axhline(3.5, color="#bbc5ce", lw=0.65)
    for j, (metric, l, m) in enumerate(
        [("rho", "Calibrated", "s"), ("rate", "Realized", "o")]
    ):
        axes[0].plot(
            [summary.loc[g, "adaptive"][metric] for g in groups],
            np.arange(7) + (j - 0.5) * 0.34,
            ls="none",
            marker=m,
            ms=4.6,
            color=COLORS[4 * j],
            label=l,
        )
    axes[0].set_title("A   Adaptive rate", loc="left")
    axes[0].set_xlabel("Normalized value / s")
    axes[0].legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.155),
        ncol=2,
        handlelength=0.7,
        columnspacing=1.0,
        fontsize=7.6,
    )
    axes[1].set_title("B   Gain over fixed T", loc="left")
    axes[1].set_xlabel("Difference / s")
    axes[1].axvline(0, ls="--", color=INK, lw=0.8)
    for i, g in enumerate(groups):
        r = contrast.loc[g, "fixed-traction"]
        axes[1].plot([r.lower, r.upper], [i, i], lw=1.15, color=COLORS[2])
        axes[1].plot(r.difference, i, "D", color=COLORS[2], ms=4)
    axes[2].set_title("C   Adaptive runtime", loc="left")
    axes[2].set_xlabel("Evaluation ms / item")
    axes[2].barh(
        range(7),
        [summary.loc[g, "adaptive"]["eval_ms"] for g in groups],
        color=COLORS[4],
        height=0.48,
    )
    finish(fig, "07-numerics")


if __name__ == "__main__":
    physical()
    summary = pd.read_csv(root / "summary.csv").set_index(["treatment", "policy"])
    contrast = pd.read_csv(root / "contrasts.csv").set_index(
        ["treatment", "comparator"]
    )
    economics(
        ["cost15", "nominal", "cost80"],
        ["0.15", "0.50", "0.80"],
        "Diversion cost / full value",
        "02-cost",
    )
    economics(
        ["overhead05", "nominal", "overhead12"],
        ["0.5", "4", "12"],
        "Common overhead (s)",
        "03-overhead",
    )
    decomposition()
    probing()
    distributions()
    diagnostic()
