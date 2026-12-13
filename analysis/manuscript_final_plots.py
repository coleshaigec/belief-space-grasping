"""Publication figures for the final EK505 manuscript evidence."""

import itertools

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator, PercentFormatter

from .manuscript_data import prepare_regime_grid
from .manuscript_style import COLORS, DOUBLE, MARKERS, POLICIES, POPULATIONS, SINGLE

DECISIONS = {
    "Stop": ("#637481", "o"),
    "Compression": ("#007869", "^"),
    "Traction": ("#ad4b17", "D"),
}
REGIMES = {"Nominal mixed": 4, "Sensitive pristine": 0, "Sensitive mixed": 1}
MEASURES = {
    "commercial": "Gross value",
    "failed": "Failed pickup",
    "drop": "Drop",
    "time": "Operating time",
    "net": "Net",
    "information_value": "Observation",
    "blind_intervention": "Blind intervention",
    "direct_probe_time": "Probe time",
}


def plot_preservation(data, *, figsize=SINGLE):
    fig, ax = plt.subplots(figsize=figsize, layout="constrained")
    data = data.set_index("policy").loc[["P0", "P4"]]
    offset = np.zeros(2)
    for key, name, color, hatch in [
        ("gross", "Final retained gross value", "#007869", None),
        ("terminal_loss", "Terminal handling loss", "#c9d5de", None),
        ("probe_loss", "Probing loss", "#e5ae68", "////"),
    ]:
        values = data[key].to_numpy()
        ax.bar(
            [0, 1],
            values,
            0.57,
            bottom=offset,
            color=color,
            edgecolor="#576978" if hatch else "none",
            linewidth=0.45,
            hatch=hatch,
            label=name,
        )
        offset += values
    ax.set_xticks([0, 1], ["Immediate\ncommitment", "Adaptive\nexperimentation"])
    for tick, policy in zip(ax.get_xticklabels(), data.index, strict=True):
        tick.set_color(COLORS[POLICIES[policy]])
    ax.set(ylabel="Commercial value per arrival", ylim=(0, offset.max() * 1.13))
    fig.legend(
        *ax.get_legend_handles_labels(), loc="outside lower center", ncol=2, fontsize=7
    )
    return fig, ax


def treatment_plot(ax, data, x, y, group, colors, interval=False):
    for label, d in data.groupby(group, sort=False):
        d = d.sort_values(x)
        index = colors[label]
        kwargs = {"color": COLORS[index], "marker": MARKERS[index], "label": label}
        if interval:
            ax.errorbar(
                d[x],
                d[y] * 1000,
                yerr=np.maximum(0, np.vstack([d[y] - d.lo_pair, d.hi_pair - d[y]]))
                * 1000,
                capsize=2,
                elinewidth=0.8,
                **kwargs,
            )
        else:
            ax.plot(d[x], d[y], **kwargs)
    if interval:
        ax.axhline(0, color="#7c8790", linewidth=0.7, zorder=0)
    ax.grid(axis="y", alpha=0.22, linewidth=0.5)


def plot_tolerance(data, *, figsize=DOUBLE):
    fig, axes = plt.subplots(1, 2, figsize=figsize, sharex=True, layout="constrained")
    for ax, metric, title in zip(
        axes,
        ("probe_count", "delta_pair"),
        ("(a) Probe expenditure", "(b) Economic advantage"),
        strict=True,
    ):
        treatment_plot(
            ax,
            data,
            "tolerance",
            metric,
            "population",
            POPULATIONS,
            interval=metric == "delta_pair",
        )
        ax.set(xlabel="Commercial tolerance multiplier", title=title)
        ax.set_xticks(data.tolerance.unique()[::2])
    axes[0].set_ylabel("Mean probes per arrival")
    axes[1].set_ylabel("Adaptive gain (10⁻³ value/s)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside upper center", ncol=3)
    return fig, axes


def plot_mechanical_value(data, *, figsize=SINGLE, expenditure=False):
    fig, ax = plt.subplots(figsize=figsize, layout="constrained")
    treatment_plot(
        ax,
        data,
        "initial_bits",
        "probe_seconds" if expenditure else "delta_pair",
        "regime",
        REGIMES,
        interval=not expenditure,
    )
    ax.set(
        xlabel="Initial joint mechanical entropy (bits)",
        ylabel="Mean probing time (s/arrival)"
        if expenditure
        else "Adaptive gain (10⁻³ value/s)",
    )
    ax.set_xticks(
        sorted(data.initial_bits.unique()),
        [f"{x:.2f}" for x in sorted(data.initial_bits.unique())],
    )
    ax.legend(loc="best", fontsize=7)
    return fig, ax


def decision_legend(fig, ncol=3, location="outside upper center"):
    handles = [
        Line2D([], [], color=color, marker=marker, linestyle="none", label=group)
        for group, (color, marker) in DECISIONS.items()
    ]
    fig.legend(handles=handles, ncol=ncol, loc=location)


def decisions_scatter(ax, data, x, y):
    for group, (color, marker) in DECISIONS.items():
        d = data[data.group == group]
        ax.scatter(
            d[x],
            d[y],
            s=13 if group == "Stop" else 22,
            c=color,
            marker=marker,
            alpha=0.44 if group == "Stop" else 0.84,
            linewidths=0.35 if group != "Stop" else 0,
            edgecolors="white",
        )


def policy_grid(ax, data, *, continuous=False):
    density = prepare_regime_grid(
        data, "displacement_mm", "traction_N", "relative_density"
    )
    x, y = density.columns.to_numpy(), density.index.to_numpy()
    support = density.to_numpy()
    if continuous:
        z = (
            prepare_regime_grid(data, "displacement_mm", "traction_N", "net").to_numpy()
            * 1000
        )
        limit = np.abs(z).max()
        artist = ax.pcolormesh(
            x,
            y,
            z,
            cmap="RdBu",
            vmin=-limit,
            vmax=limit,
            alpha=np.where(support >= 0.01, 1, 0.28),
            shading="nearest",
        )
        ax.contour(x, y, z, levels=[0], colors="#263743", linewidths=0.65)
    else:
        color = ListedColormap([color for color, _ in DECISIONS.values()])
        grid = data.assign(code=data.group.map({g: i for i, g in enumerate(DECISIONS)}))
        z = prepare_regime_grid(grid, "displacement_mm", "traction_N", "code")
        artist = ax.pcolormesh(
            x,
            y,
            z.to_numpy(),
            cmap=color,
            vmin=-0.5,
            vmax=2.5,
            alpha=np.where(support >= 0.01, 0.78, 0.21),
            shading="nearest",
        )
    ax.contour(
        x, y, support, levels=[0.01], colors="#263743", linestyles=":", linewidths=0.8
    )
    return artist


def observation_axes(ax):
    ax.set(xlabel="Measured displacement (mm)", ylabel="Measured traction force (N)")


def plot_stopping_map(data, *, figsize=(7.05, 3.05)):
    fig, axes = plt.subplots(
        1, 2, figsize=figsize, sharex=True, sharey=True, layout="constrained"
    )
    points = data[data.panel == "observed"]
    grid = data[data.panel == "grid"]
    decisions_scatter(axes[0], points, "displacement_mm", "traction_N")
    policy_grid(axes[1], grid)
    axes[0].set_title("(a) Observed workpieces")
    axes[1].set_title("(b) Representative geometry")
    observation_axes(axes[0])
    axes[1].set_xlabel("Measured displacement (mm)")
    decision_legend(fig)
    return fig, axes


def plot_signed_map(data, *, figsize=(4.05, 2.85)):
    fig, ax = plt.subplots(figsize=figsize, layout="constrained")
    artist = policy_grid(ax, data, continuous=True)
    observation_axes(ax)
    bar = fig.colorbar(artist, ax=ax, label="Best continuation gain\n(10⁻³ value)")
    if bar.solids is not None:
        bar.solids.set_rasterized(False)
    return fig, ax


def plot_state_relevance(data, *, figsize=(7.05, 4.8)):
    fig, axes = plt.subplots(2, 2, figsize=figsize, layout="constrained")
    split = data.assign(decision=np.where(data.group == "Stop", "Stop", "Continue"))
    for ax, name, title, label in zip(
        axes[0],
        ("entropy", "margin"),
        ("(a) Residual uncertainty", "(b) Separation of terminal actions"),
        ("Joint mechanical entropy (bits)", "Terminal action margin (value)"),
        strict=True,
    ):
        for decision, color in [
            ("Stop", DECISIONS["Stop"][0]),
            ("Continue", COLORS[3]),
        ]:
            y = np.sort(split.loc[split.decision == decision, name])
            ax.step(
                np.r_[y[0], y],
                np.r_[0, np.arange(1, len(y) + 1) / len(y)],
                where="post",
                color=color,
                label=decision,
            )
        ax.set(title=title, xlabel=label, ylabel="Cumulative fraction", ylim=(0, 1.03))
    axes[0, 0].legend(loc="lower right")
    decisions_scatter(axes[1, 0], data, "entropy", "margin")
    decisions_scatter(axes[1, 1], data, "entropy", "net")
    axes[1, 0].set(
        title="(c) Uncertainty and action margin",
        xlabel="Joint mechanical entropy (bits)",
        ylabel="Terminal action margin (value)",
    )
    axes[1, 1].set(
        title="(d) Uncertainty and continuation gain",
        xlabel="Joint mechanical entropy (bits)",
        ylabel="Best continuation gain (value)",
    )
    axes[1, 1].axhline(0, color="#263743", linewidth=0.75)
    decision_legend(fig, location="outside lower center")
    return fig, axes


def plot_waterfalls(data, *, figsize=DOUBLE, mechanism="commercial"):
    groups = (
        ["Compression", "Traction"] if mechanism == "commercial" else list(DECISIONS)
    )
    if mechanism == "commercial":
        keys = [
            "commercial",
            "failed",
            *(["drop"] if data["drop"].abs().max() > 1e-13 else []),
            "time",
        ]
    else:
        keys = ["information_value", "blind_intervention", "direct_probe_time"]
        data = (
            data.groupby("group")[keys + ["net"]]
            .mean()
            .join(data.groupby("group").size().rename("n"))
            .reset_index()
        )
    fig, axes = plt.subplots(
        1, len(groups), figsize=figsize, sharey=True, layout="constrained"
    )
    for ax, group in zip(axes, groups, strict=True):
        row = data.set_index("group").loc[group]
        value = row[keys].to_numpy(dtype=float)
        totals = np.r_[0, np.cumsum(value)]
        np.testing.assert_allclose(totals[-1], row.net, rtol=0, atol=1e-12)
        for j, (start, end) in enumerate(itertools.pairwise(totals)):
            ax.bar(
                j,
                end - start,
                bottom=start,
                width=0.65,
                color="#007869" if end >= start else "#c26936",
            )
            ax.plot([j + 0.325, j + 0.675], [end, end], color="#617483", linewidth=0.7)
        ax.bar(len(keys), row.net, width=0.65, color="#344553")
        labels = [MEASURES[k].replace(" ", "\n", 1) for k in keys + ["net"]]
        ax.set_xticks(range(len(labels)), labels, fontsize=8)
        ax.set_title(f"{group} (n={int(row.n)})", color=DECISIONS[group][0])
        ax.axhline(0, color="#263743", linewidth=0.75, zorder=0)
        ax.grid(axis="y", alpha=0.18, linewidth=0.5, zorder=0)
    axes[0].set_ylabel("Mean transformed value per arrival")
    fig.legend(
        handles=[
            Patch(color="#007869", label="Contribution increases value"),
            Patch(color="#c26936", label="Contribution decreases value"),
        ],
        ncol=2,
        loc="outside lower center",
    )
    return fig, axes


def plot_modality_scatter(data, *, figsize=(4.65, 3.0)):
    fig, ax = plt.subplots(figsize=figsize, layout="constrained")
    decisions_scatter(ax, data, "commercial", "failed")
    ax.axhline(0, color="#7c8790", linewidth=0.7, zorder=0)
    ax.axvline(0, color="#7c8790", linewidth=0.7, zorder=0)
    ax.set(
        xlabel="Expected change in gross value per arrival",
        ylabel="Expected failed-pickup\nsavings per arrival",
    )
    fig.legend(
        handles=[
            Line2D([], [], color=color, marker=marker, linestyle="none", label=group)
            for group, (color, marker) in DECISIONS.items()
            if group != "Stop"
        ],
        loc="outside upper center",
        ncol=2,
    )
    return fig, ax


def plot_opportunity(data, *, figsize=(7.05, 2.45)):
    fig, axes = plt.subplots(1, 2, figsize=figsize, sharex=True, layout="constrained")
    data = data.sort_values("extra")
    for ax, field, title, lim in zip(
        axes,
        ["p_first", "p_second"],
        ["(a) First measurement", "(b) Second measurement"],
        [(0, 1.055), (0, 0.155)],
        strict=True,
    ):
        ax.plot(data.extra, data[field], color=COLORS[POLICIES["P4"]], marker="o")
        ax.set(
            xlabel="Additional noncontact time (s/probe)",
            title=title,
            ylim=lim,
            ylabel="Fraction of arrivals",
        )
        ax.set_xticks(data.extra)
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        if field == "p_second":
            ax.yaxis.set_major_locator(MultipleLocator(0.05))
        ax.grid(axis="y", alpha=0.22, linewidth=0.5)
    return fig, axes


def plot_opportunity_regions(data, *, figsize=(7.05, 5.1)):
    fig, axes = plt.subplots(
        2, 2, figsize=figsize, sharex=True, sharey=True, layout="constrained"
    )
    for ax, (extra, d) in zip(axes.flat, data.groupby("extra_seconds"), strict=True):
        policy_grid(ax, d)
        ax.set_title(f"+{extra:g} s/probe")
    for ax in axes[-1]:
        ax.set_xlabel("Measured displacement (mm)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Measured traction force (N)")
    decision_legend(fig)
    return fig, axes
