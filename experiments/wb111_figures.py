"""Discrete numerical evidence only. No interpolated contours."""

import shutil
import sys
from pathlib import Path

import matplotlib as mpl
import numpy as np
import pandas as pd

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

root = Path(sys.argv[1])
dest = root / "figures"
dest.mkdir(exist_ok=True)
for f in Path("outputs/wb110/figures").glob("*.*"):
    if f.name[:2] in ("01", "02", "07"):
        shutil.copyfile(
            f, dest / (("" if f.name.startswith("01") else "S110-") + f.name)
        )
s = pd.read_csv(root / "summary.csv").set_index(["policy", "id"])
c = pd.read_csv(root / "contrasts.csv").set_index(["against", "id"])
g = pd.read_csv(root / "regimes.csv")
mpl.rcParams.update(
    {
        "font.size": 8,
        "axes.titlesize": 9,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "pdf.fonttype": 42,
        "axes.labelcolor": "#1d3344",
        "text.color": "#1d3344",
        "axes.edgecolor": "#758591",
        "axes.linewidth": 0.6,
        "legend.frameon": False,
    }
)
colors = ["#345270", "#cb7c13", "#87569e", "#00877d", "#ce4031"]


def save(fig, name):
    for ext in ["pdf", "png"]:
        fig.savefig(
            dest / (name + "." + ext), dpi=400, bbox_inches="tight", pad_inches=0.06
        )
    plt.close(fig)


def maps():
    labels = {
        "A": ("Prior mixture α", "Added time (s/probe)", (1, 0)),
        "B": ("Prior mixture α", "Grade tolerance λ", (1, 1)),
        "C": ("Grade tolerance λ", "Mean damage at arrival", None),
        "D": ("Damage susceptibility ×", "Grade tolerance λ", (1, 1)),
        "E": ("Observation SD ×", "Added time (s/probe)", (1, 0)),
    }
    g["first"] = np.where(
        g.probe == 0, 0, np.where(g.firstT20 + g.firstT35 > g.probe / 2, 2, 1)
    )
    ranges = {
        "probe": (0, 1, "viridis", "Probability of probing"),
        "probe_count": (0, 2, "viridis", "Mean probes per arrival"),
        "probe_loss": (0, g.probe_loss.max(), "magma", "Probing loss (value/arrival)"),
        "first": (
            -0.5,
            2.5,
            ListedColormap(["#dae2e5", "#cb7c13", "#00877d"]),
            "First decision, modal family",
        ),
    }
    for k, title in [("info", "Information"), ("adapt", "Adaptivity")]:
        g[k] = g[k].where(g[k].abs() > 1e-10, 0) * 1000
        m = g[k].abs().max()
        ranges[k] = (-m, m, "RdBu", title + " gain (10⁻³ value/s)")
    for key, (xl, yl, nom) in labels.items():
        fig, axes = plt.subplots(2, 2, figsize=(7.15, 5.15), layout="constrained")
        sub = g[g["map"] == key]
        base = sub[sub.stage == "coordinates"]
        extra = sub[sub.stage == "midpoints"]
        cols = [
            "probe",
            "probe_count",
            "info",
            "adapt" if key in "AE" else "probe_loss",
        ]
        if key == "D":
            cols = ["probe", "first", "probe_count", "info"]
        for ax, letter, col in zip(axes.flat, "ABCD", cols, strict=True):
            low, high, cm, title = ranges[col]

            def dots(df, marker, size, edge, ax=ax, low=low, high=high, cm=cm, col=col):
                return ax.scatter(
                    df.x,
                    df.y,
                    c=df[col],
                    cmap=cm,
                    vmin=low,
                    vmax=high,
                    s=size,
                    marker=marker,
                    edgecolors=edge,
                    linewidths=0.45,
                )

            artist = dots(base, "s", 83, "#9da9b3")
            if len(extra):
                dots(extra, "o", 19, "black")
            anchors = {
                "A": [(x, y) for x in (0, 1) for y in (0, 1.5, 3)] + [(1, 0.5)],
                "B": [(0, 1), (1, 1), (1, 0.25), (1, 0.5), (1, 1.5)],
                "C": [(0.25, 0.1), (0.5, 0.1), (1, 0.1), (1.5, 0.1)],
                "D": [(0.5, 1), (1, 1), (2, 1), (1, 0.25), (1, 0.5), (1, 1.5)],
                "E": [(0.5, 0), (1, 0), (2, 0), (1, 0.5), (1, 1.5), (1, 3)],
            }
            xx, yy = zip(*anchors[key], strict=True)
            ax.scatter(
                xx,
                yy,
                marker="s",
                s=98,
                facecolors="none",
                edgecolors="#101d29",
                linewidth=0.95,
            )
            if nom:
                ax.scatter(
                    *nom,
                    marker="*",
                    s=60,
                    color="white",
                    edgecolor="black",
                    linewidth=0.65,
                )
            ax.set(xlabel=xl, ylabel=yl)
            ax.set_title(f"{letter}   {title}")
            for axis, k in [(ax.xaxis, "x"), (ax.yaxis, "y")]:
                ticks = np.unique(np.asarray(base[k], float))
                axis.set_ticks(
                    ticks,
                    labels=[f"{v:.2f}".rstrip("0").rstrip(".") for v in ticks],
                    fontsize=6.5,
                )
            ax.margins(0.09)
            bar = fig.colorbar(artist, ax=ax, fraction=0.055, pad=0.025)
            if bar.solids is not None:
                bar.solids.set_rasterized(False)
            if col == "first":
                bar.set_ticks([0, 1, 2], labels=["Grasp", "Normal", "Traction"])
            if key in ("A", "E"):
                ax.text(
                    0.5,
                    0.57,
                    "All 49 points = 0",
                    transform=ax.transAxes,
                    ha="center",
                    bbox={"facecolor": "white", "edgecolor": "#aaa", "alpha": 0.94},
                )
        fig.supxlabel(
            "7 × 7 grid    Dark border   principal settings    "
            + ("Circles   added points    " if len(extra) else "")
            + ("★   reference" if nom else "Width 0.20, no reference"),
            fontsize=8,
        )
        save(fig, "regime-" + key)


def panel(name, ids, ticks, measures, policies=(0, 1, 2, 4)):
    fig, axs = plt.subplots(
        1, len(measures), figsize=(7.15, 2.8), layout="constrained", squeeze=False
    )
    for ax, (k, title), letter in zip(axs.flat, measures, "ABCD", strict=False):
        for idx, j in enumerate(policies):
            rows = s.loc["P" + str(j)].loc[ids]
            x = np.arange(len(ids)) + (idx - (len(policies) - 1) / 2) * 0.125
            ax.scatter(
                x,
                rows[k],
                s=21,
                marker="os^DX"[j],
                color=colors[j],
                label=["Immediate", "Fixed 1", "Fixed 2", "Best fixed", "Adaptive"][j],
                zorder=3,
            )
            if k == "rate":
                ax.vlines(x, rows.lo, rows.hi, lw=0.8, color=colors[j])
        ax.set_xticks(range(len(ids)), ticks, fontsize=7, rotation=30, ha="right")
        ax.set_title(letter + "   " + title)
        ax.grid(axis="y", lw=0.4, alpha=0.4)
    fig.legend(
        *axs[0, 0].get_legend_handles_labels(),
        ncol=5,
        loc="outside lower center",
        columnspacing=0.8,
        handletextpad=0.25,
    )
    save(fig, name)


def compare(name, ids, ticks):
    fig, axs = plt.subplots(
        1, 3, figsize=(7.15, 3.15), layout="constrained", sharey=True
    )
    x = np.arange(len(ids))
    ax = axs[0]
    a = s.loc["P4"].loc[ids]
    best = s.loc["P3"].loc[ids]
    left = np.zeros(len(ids))
    for j in range(3):
        ax.barh(
            x, a[f"p{j}"], left=left, height=0.66, color=colors[j], label=f"{j} probes"
        )
        left += a[f"p{j}"].values
    ax.set_yticks(
        x, [f"{t}  ·  {b}" for t, b in zip(ticks, best.sequence, strict=True)]
    )
    ax.invert_yaxis()
    ax.set_title("A   Adaptive stopping")
    ax.set_xlabel("Share of arrivals")
    for ax, j, title in zip(
        axs[1:], [0, 3], ["B   vs immediate", "C   vs best fixed"], strict=True
    ):
        r = c.loc["P" + str(j)].loc[ids]
        ax.axvline(0, color="#8d9aa5", lw=0.8)
        ax.hlines(x, r.lo * 1000, r.hi * 1000, color=colors[j], lw=1.4)
        ax.scatter(r.delta * 1000, x, color=colors[4], s=15)
        ax.set_title(title)
        ax.set_xlabel("Gain (10⁻³ value/s)")
    fig.legend(*axs[0].get_legend_handles_labels(), ncol=3, loc="outside lower center")
    save(fig, name)


maps()
rate = ("rate", "Value / s")
count = ("probe_count", "Probes / arrival")
loss = ("terminal_loss", "Handling value loss")
reward = ("reward", "Mean net value")
through = ("throughput", "Arrivals / s")
aa = ["A1", "A2", "A3", "A4", "A5", "A1zero", "A3zero"]
at = [
    "Low / low",
    "Mid / mid",
    "High / high",
    "Low / high",
    "High / low",
    "Low / low, r=0",
    "High / high, r=0",
]
panel(
    "02-uncertainty",
    aa,
    at,
    [rate, ("realized_gain", "Information (bits)")],
    (0, 1, 3, 4),
)
compare("02b-paired", aa, at)
panel(
    "03-quality",
    ["B1", "A3", "B3"],
    ["Pristine", "Mixed", "Damaged"],
    [count, ("downgrade", "Downgrade share"), rate],
)
panel(
    "04-susceptibility",
    ["C1", "A3", "C3", "C4", "C5"],
    ["½ / ½", "1 / 1", "2 / 2", "2 / ½", "½ / 2"],
    [count, loss, rate],
)
for name, ids, ticks in [
    ("05a-common", ["D05", "A3", "D12"], ["0.5 s", "4 s", "12 s"]),
    ("05b-added", ["A3", "T05", "T15", "T30"], ["0 s", "0.5 s", "1.5 s", "3 s"]),
]:
    panel(name, ids, ticks, [reward, through, rate])
active = ["A3", "B3", "B1F25", "A3F25", "A3F50", "B3F50", "B3C1", "B3C3"]
compare("06-adaptivity", active, active)
panel(
    "07-beliefs",
    active,
    active,
    [
        ("prior_bits", "Prior (bits)"),
        ("final_bits", "Final belief (bits)"),
        ("realized_gain", "Reduction (bits)"),
    ],
    (1, 2, 4),
)
a = s.loc["P4"].loc[active]
fig, axes = plt.subplots(1, 2, figsize=(7.15, 2.75), layout="constrained")
for ax, keys, title in zip(
    axes,
    [["N35", "N70", "T20", "T35"], ["G50", "G75", "G100", "G125", "G150", "G200"]],
    ["A   Probe commands per arrival", "B   Grasp share"],
    strict=True,
):
    bottom = np.zeros(len(a))
    for k, color in zip(keys, colors + ["#96876a"], strict=False):
        ax.bar(active, a[k], bottom=bottom, color=color, label=k)
        bottom += a[k].values
    ax.tick_params(axis="x", labelrotation=45)
    ax.set_title(title)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.13), fontsize=7)
save(fig, "07b-commands")
panel(
    "08-interaction",
    ["A1", "A1T15", "A1T30", "A3", "T15", "T30"],
    ["Low 0", "Low 1.5", "Low 3", "High 0", "High 1.5", "High 3"],
    [count, rate],
)
for q in ["B1", "A3", "B3"]:
    panel(
        "09-" + q,
        [q + "F25", q + "F50", q, q + "F150"],
        ["0.25", "0.50", "1.00", "1.50"],
        [count, ("probe_loss", "Probe value loss"), rate],
        (0, 1, 4),
    )
panel(
    "10-severity",
    ["mild", "A3", "severe"],
    ["Mild", "Nominal", "Severe"],
    [count, rate],
)
panel(
    "S-noise",
    ["E05", "A3", "E20"],
    ["0.5×", "1×", "2×"],
    [("realized_gain", "Reduction (bits)"), count, rate],
)
ref = ["B1F25", "B1F25fine", "B3", "B3fine", "edge", "edgefine", "edgeseed"]
panel(
    "S-refinement", ref, ref, [("calibrated", "Root (value/s)"), rate, count], (0, 3, 4)
)
