"""Render the three historical plates using their original plotting conventions.

The constructors reproduce the selected panels in experiments/wb110_figures.py
and experiments/wb111_figures.py from the compact submission tables.
"""

import hashlib
import json
import shutil

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

WB110_INK = "#182d43"
WB110_STYLE: dict = {
    "font.size": 8.5,
    "text.color": WB110_INK,
    "axes.labelcolor": WB110_INK,
    "axes.edgecolor": "#adbac6",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.titlesize": 9.5,
    "axes.titlepad": 9,
    "xtick.color": WB110_INK,
    "ytick.color": WB110_INK,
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
WB111_STYLE: dict = {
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


def unrestricted(data):
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.2))
    fig.subplots_adjust(left=0.093, right=0.99, wspace=0.33, bottom=0.18, top=0.76)
    colors = ("#334b65", "#157da2", "#028065", "#8754a0", "#cf4b15")
    markers = ("s", "^", "D", "v", "o")
    labels = ("Terminal", "Fixed N", "Fixed T", "Fixed N → T", "Adaptive")
    order = ("terminal", "fixed-normal", "fixed-traction", "fixed-both", "adaptive")
    handles = [
        Line2D([], [], marker=m, color=c, ls="none", ms=5, label=label)
        for m, c, label in zip(markers, colors, labels, strict=True)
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
    rows = data.set_index(["statistic", "treatment", "policy"])
    for n, ax in enumerate(axes):
        ax.set_title(
            ["A   Realized reward rate", "B   Adaptive minus comparator"][n], loc="left"
        )
        ax.grid(axis="y")
        ax.set_xticks(range(3), ["0.15", "0.50", "0.80"])
        ax.set_xlim(-0.48, 2.48)
        ax.set_xlabel("Diversion cost / full value")
        ax.set_ylabel("Difference in value / s" if n else "Normalized value / s")
        if n:
            ax.axhline(0, color=WB110_INK, lw=0.8, ls="--")
        stat = "adaptive contrast" if n else "realized rate"
        for i, group in enumerate(("cost15", "nominal", "cost80")):
            for j, policy in enumerate(order[: 4 if n else 5]):
                r = rows.loc[stat, group, policy]
                ax.errorbar(
                    i + (j - (1.5 if n else 2)) * 0.14,
                    r.rate,
                    yerr=[[r.rate - r.lower], [r.upper - r.rate]],
                    color=colors[j],
                    fmt=markers[j],
                    ms=4.15,
                    capsize=2,
                    elinewidth=1,
                )
        if not n:
            ax.set_ylim(bottom=0)
    return fig


def damage_panel(data, ids, ticks, measures):
    rows = data.set_index(["policy", "id"])
    fig, axes = plt.subplots(
        1, len(measures), figsize=(7.15, 2.8), layout="constrained", squeeze=False
    )
    colors = ("#345270", "#cb7c13", "#87569e", "#00877d", "#ce4031")
    labels = ("Immediate", "Fixed 1", "Fixed 2", "Best fixed", "Adaptive")
    for ax, (key, title), letter in zip(axes.flat, measures, "ABC", strict=False):
        for idx, j in enumerate((0, 1, 2, 4)):
            policy = rows.loc[f"P{j}"].loc[ids]
            x = np.arange(len(ids)) + (idx - 1.5) * 0.125
            ax.scatter(
                x,
                policy[key],
                s=21,
                marker="os^DX"[j],
                color=colors[j],
                label=labels[j],
                zorder=3,
            )
            if key == "rate":
                ax.vlines(x, policy.lo, policy.hi, lw=0.8, color=colors[j])
        ax.set_xticks(range(len(ids)), ticks, fontsize=7, rotation=30, ha="right")
        ax.set_title(letter + "   " + title)
        ax.grid(axis="y", lw=0.4, alpha=0.4)
    fig.legend(
        *axes[0, 0].get_legend_handles_labels(),
        ncol=5,
        loc="outside lower center",
        columnspacing=0.8,
        handletextpad=0.25,
    )
    return fig


def export_legacy_plates(results, output):
    plates = results / "plates"
    entries = json.loads((plates / "manifest.json").read_text())
    count = ("probe_count", "Probes / arrival")
    rate = ("rate", "Value / s")
    for name, entry in entries.items():
        base = output / "supplement" / name
        source = plates / f"{name}.csv"
        if hashlib.sha256(source.read_bytes()).hexdigest() != entry["hashes"]["csv"]:
            raise ValueError(f"Corrupted source table {source.name}")
        data = pd.read_csv(source)
        with mpl.rc_context(
            WB110_STYLE if name == "S110-unrestricted" else WB111_STYLE
        ):
            if name == "S110-unrestricted":
                fig = unrestricted(data)
            elif name == "S111-susceptibility":
                losses = pd.read_csv(plates / "susceptibility-handling-loss.csv")
                data = data.merge(
                    losses, on=["id", "policy"], how="left", validate="one_to_one"
                )
                if data.terminal_loss.isna().any():
                    raise ValueError("Missing WB1.11 handling-loss values")
                fig = damage_panel(
                    data,
                    ["C1", "A3", "C3", "C4", "C5"],
                    ["½ / ½", "1 / 1", "2 / 2", "2 / ½", "½ / 2"],
                    [count, ("terminal_loss", "Handling value loss"), rate],
                )
            elif name == "S111-grade-multipliers":
                fig = damage_panel(
                    data,
                    ["mild", "A3", "severe"],
                    ["Mild", "Nominal", "Severe"],
                    [count, rate],
                )
            else:
                raise ValueError(f"Unsupported historical plate {name}")
            try:
                pad = 0.065 if name == "S110-unrestricted" else 0.06
                for ext in ("pdf", "png"):
                    fig.savefig(
                        base.with_suffix("." + ext),
                        dpi=400,
                        facecolor="white",
                        bbox_inches="tight",
                        pad_inches=pad,
                    )
            finally:
                plt.close(fig)
        shutil.copyfile(source, base.with_suffix(".csv"))
    return {
        name: {
            **{key: value for key, value in entry.items() if key != "hashes"},
            "reference_hashes": entry["hashes"],
            "file": f"supplement/{name}",
            "formats": ["pdf", "png"],
            "rendered_from_csv": True,
            **(
                {"additional_input": "plates/susceptibility-handling-loss.csv"}
                if name == "S111-susceptibility"
                else {}
            ),
        }
        for name, entry in entries.items()
    }
