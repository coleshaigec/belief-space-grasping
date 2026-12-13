"""Reusable constructors. The caller owns each returned figure."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap

from .manuscript_data import prepare_regime_grid, require_fields
from .manuscript_style import (
    COLORS,
    DOUBLE,
    LINES,
    MARKERS,
    POLICIES,
    POPULATIONS,
)


def canvas(ax, size):
    if ax is None:
        return plt.subplots(figsize=size, layout="constrained")
    return ax.figure, ax


def sweep(
    data,
    *,
    x_column,
    y_column,
    group_column,
    xlabel,
    ylabel,
    ax=None,
    figsize=DOUBLE,
    legend=True,
    interval=False,
    zero=False,
    connect=True,
    marker_size=5,
):
    require_fields(data, x_column, y_column, group_column)
    d = data.copy()
    d[x_column] = pd.to_numeric(d[x_column], errors="raise")
    require_fields(d, x_column)
    if d.duplicated([group_column, x_column]).any():
        raise ValueError("Duplicate treatment")
    if interval:
        require_fields(d, "lo", "hi")
        if (d["lo"] > d["hi"]).any():
            raise ValueError("Reversed limits")
    fig, ax = canvas(ax, figsize)
    if zero:
        ax.axhline(0, color="#64707c", lw=0.8)
    xs = np.unique(np.asarray(d[x_column]))
    for j, (name, series) in enumerate(d.groupby(group_column, sort=False)):
        r = series.sort_values(x_column)
        if len(r) != len(xs):
            raise ValueError(f"Incomplete treatments for {name}")
        i = POPULATIONS.get(str(name), POLICIES.get(str(name), j % 5))
        x = r[x_column].to_numpy()
        y = r[y_column].to_numpy()
        if interval:
            ax.vlines(x, r.lo, r.hi, color=COLORS[i], lw=1, alpha=0.8)
            ax.plot(x, r.lo, "_", color=COLORS[i], ms=4)
            ax.plot(x, r.hi, "_", color=COLORS[i], ms=4)
        ax.plot(
            x,
            y,
            color=COLORS[i],
            marker=MARKERS[i],
            ms=marker_size,
            ls=LINES[i] if connect else "none",
            label=name,
            mec="white",
            mew=0.45,
        )
    ax.set_xticks(xs, labels=[f"{x:.4g}" for x in xs])
    ax.set(xlabel=xlabel, ylabel=ylabel)
    ax.grid(axis="y", alpha=0.25, lw=0.5)
    ax.margins(x=0.05, y=0.12)
    if legend:
        ax.legend(
            loc="lower center",
            bbox_to_anchor=(0.5, 1),
            ncol=min(5, d[group_column].nunique()),
        )
    return fig, ax


def plot_probe_count_sweep(
    data, *, x_column, group_column, xlabel, ylabel="Mean probes per arrival", **kwargs
):
    fig, ax = sweep(
        data,
        x_column=x_column,
        y_column="probe_count",
        group_column=group_column,
        xlabel=xlabel,
        ylabel=ylabel,
        **kwargs,
    )
    ax.set_ylim(bottom=-0.04, top=max(1.15, ax.get_ylim()[1]))
    return fig, ax


def plot_commercial_tolerance_probe_count(data, **kwargs):
    return plot_probe_count_sweep(
        data,
        x_column="tolerance",
        group_column="population",
        xlabel="Commercial damage tolerance multiplier λ",
        **kwargs,
    )


def plot_commercial_tolerance_probe_loss(data, **kwargs):
    return sweep(
        data,
        x_column="tolerance",
        y_column="probe_loss",
        group_column="population",
        xlabel="Commercial damage tolerance multiplier λ",
        ylabel="Probe loss (value / arrival)",
        **kwargs,
    )


def plot_policy_advantage_sweep(
    data,
    *,
    x_column="tolerance",
    group_column="population",
    xlabel="Commercial damage tolerance multiplier λ",
    against="P0",
    **kwargs,
):
    require_fields(data, "against", "policy")
    names = {
        "P0": "immediate grasp",
        "P1": "fixed one",
        "P2": "fixed two",
        "P3": "best fixed",
    }
    d = data[(data.against == against) & (data.policy == "P4")]
    return sweep(
        d,
        x_column=x_column,
        y_column="delta",
        group_column=group_column,
        xlabel=xlabel,
        ylabel="Adaptive − " + names[against] + " (value/s)",
        interval="lo" in d or "hi" in d,
        zero=True,
        **kwargs,
    )


def plot_failure_penalty_sensitivity(data, **kwargs):
    return plot_policy_advantage_sweep(
        data,
        x_column="cost",
        group_column="case",
        xlabel="Failed pickup cost (value / failure)",
        **kwargs,
    )


def plot_drop_penalty_sensitivity(data, **kwargs):
    return plot_policy_advantage_sweep(
        data,
        x_column="drop_cost",
        group_column="case",
        xlabel="Direct drop cost (value / drop)",
        **kwargs,
    )


def plot_probe_count_vs_noncontact_time(data, **kwargs):
    return plot_probe_count_sweep(
        data,
        x_column="extra",
        group_column="case",
        xlabel="Additional time per probe (s)",
        **kwargs,
    )


def plot_probe_value_vs_noncontact_time(data, **kwargs):
    return plot_policy_advantage_sweep(
        data,
        x_column="extra",
        group_column="case",
        xlabel="Additional time per probe (s)",
        **kwargs,
    )


def plot_probe_count_vs_common_overhead(data, **kwargs):
    return plot_probe_count_sweep(
        data,
        x_column="overhead",
        group_column="case",
        xlabel="Fixed workstation time per cycle (s)",
        **kwargs,
    )


def plot_probe_count_vs_prior_uncertainty(data, **kwargs):
    return plot_probe_count_sweep(
        data,
        x_column="sd_k",
        group_column="case",
        xlabel="Stiffness SD (N/m), friction SD varies jointly",
        **kwargs,
    )


def plot_information_value_vs_prior_uncertainty(data, **kwargs):
    return plot_policy_advantage_sweep(
        data,
        x_column="sd_k",
        group_column="case",
        xlabel="Stiffness SD (N/m), friction SD varies jointly",
        **kwargs,
    )


def plot_information_gain_vs_economic_gain(data, *, figsize=DOUBLE, ax=None):
    require_fields(data, "entropy", "delta", "case", "policy")
    fig, ax = canvas(ax, figsize)
    ax.axhline(0, color="#546475", lw=0.8)
    for i, r in enumerate(data.itertuples()):
        ax.scatter(r.entropy, r.delta, s=34, color=COLORS[i % 5])
        ax.annotate(
            str(r.case), (r.entropy, r.delta), xytext=(6, 3), textcoords="offset points"
        )
    ax.margins(x=0.22, y=0.2)
    ax.set(
        xlabel="Realized entropy reduction (bits / arrival)",
        ylabel="One probe − immediate (value/s)",
    )
    return fig, ax


def plot_economic_gain_decomposition(data, *, ax=None, figsize=DOUBLE):
    require_fields(data, "case", "commercial", "failed", "time", "drop", "delta")
    fig, ax = canvas(ax, figsize)
    x = np.arange(len(data))
    for j, (key, label) in enumerate(
        zip(
            ["commercial", "failed", "drop", "time"],
            ["Gross value", "Failure savings", "Drop savings", "Time"],
            strict=True,
        )
    ):
        ax.bar(x + 0.17 * (j - 1.5), data[key], 0.16, label=label, color=COLORS[j])
    ax.axhline(0, color="#607080", lw=0.6)
    ax.scatter(
        x, data.delta, marker="D", color="#172333", s=24, label="Net gain", zorder=4
    )
    ax.set_xticks(x, data["case"].tolist())
    ax.set_ylabel("Adaptive − immediate (value/s)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncol=5)
    return fig, ax


def plot_probing_regime_map(
    data,
    *,
    x="x",
    y="y",
    value="probe_count",
    xlabel="Commercial damage tolerance multiplier λ",
    ylabel="Mean incoming damage",
    label=None,
    nominal=None,
    disclosure="",
    figsize=DOUBLE,
    ax=None,
):
    grid = prepare_regime_grid(data, x, y, value)
    fig, ax = canvas(ax, figsize)
    vals = grid.to_numpy()
    cats = []
    if not np.issubdtype(vals.dtype, np.number):
        cats = sorted(set(vals.ravel()))
        vals = np.searchsorted(cats, vals)
        opts = {
            "cmap": ListedColormap(COLORS[: len(cats)]),
            "vmin": -0.5,
            "vmax": len(cats) - 0.5,
        }
    elif value in ("info", "adapt", "delta") or vals.min() < 0:
        bound = max(np.abs(vals).max(), 1e-12)
        opts = {"vmin": -bound, "vmax": bound, "cmap": "RdBu"}
    else:
        opts = {
            "vmin": 0,
            "vmax": max(1 if value in ("probe", "probe_count") else 1e-12, vals.max()),
            "cmap": "viridis",
        }
    xx, yy = np.meshgrid(grid.columns, grid.index)
    artist = ax.scatter(
        xx.ravel(), yy.ravel(), c=vals.ravel(), marker="s", s=130, **opts
    )
    if nominal is not None:
        ax.scatter(*nominal, marker="*", s=60, color="white", edgecolors="black")
    ax.set_xticks(grid.columns, [f"{z:g}" for z in grid.columns])
    ax.set_yticks(grid.index, [f"{z:.3f}" for z in grid.index])
    ax.margins(0.10)
    ax.set(xlabel=xlabel, ylabel=ylabel, title=disclosure)
    bar = fig.colorbar(artist, ax=ax, label=label or value.replace("_", " "))
    if bar.solids is not None:
        bar.solids.set_rasterized(False)
    if cats:
        bar.set_ticks(range(len(cats)), labels=cats)
    return fig, ax


def plot_retention_probability_surface(data, *, figsize=(7.1, 2.55)):
    require_fields(data, "k", "mu", "force", "SUCCESS")
    ks = sorted(data.k.unique())
    fig, axes = plt.subplots(
        1, len(ks), sharey=True, figsize=figsize, layout="constrained", squeeze=False
    )
    for ax, k in zip(axes[0], ks, strict=True):
        p = prepare_regime_grid(data[data.k == k], "force", "mu", "SUCCESS")
        ax.pcolormesh(
            np.arange(len(p.columns) + 1) - 0.5,
            np.arange(len(p.index) + 1) - 0.5,
            p.to_numpy(),
            vmin=0,
            vmax=1,
            cmap="viridis",
        )
        ax.set_title(f"{k:g} N/m")
        ax.set_xticks(
            range(len(p.columns)),
            [f"{x:g}" for x in p.columns],
            fontsize=6.8,
            rotation=45,
        )
        ax.set_yticks(range(len(p.index)), [f"{y:g}" for y in p.index])
    axes[0, 0].set_ylabel("Jaw friction μ")
    fig.supxlabel("Grasp force per jaw (N)", fontsize=9)
    bar = fig.colorbar(
        axes[0, 0].collections[0],
        ax=axes.ravel().tolist(),
        label="Delivery probability",
    )
    if bar.solids is not None:
        bar.solids.set_rasterized(False)
    return fig, axes[0]


def plot_composition(data, *, keys, labels, category="case", ax=None, figsize=DOUBLE):
    require_fields(data, category, *keys)
    fig, ax = canvas(ax, figsize)
    bottom = np.zeros(len(data))
    for j, (k, label) in enumerate(zip(keys, labels, strict=True)):
        ax.bar(
            data[category],
            data[k],
            bottom=bottom,
            color=COLORS[j],
            label=label,
            width=0.68,
        )
        bottom += data[k].to_numpy()
    if not np.allclose(bottom, 1, atol=1e-10, rtol=0):
        raise ValueError("Composition must sum to one")
    ax.set(ylabel="Fraction of arrivals", ylim=(0, 1))
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncol=len(keys))
    return fig, ax


def plot_terminal_outcome_composition(data, **kwargs):
    return plot_composition(
        data,
        keys=["SUCCESS", "FAILED", "DROP"],
        labels=["Delivery", "Failed pickup", "Drop"],
        **kwargs,
    )


def plot_commercial_grade_composition(data, **kwargs):
    return plot_composition(
        data,
        keys=["gradeI", "gradeII", "gradeIII", "gradeIV"],
        labels=["Grade I", "Grade II", "Grade III", "Grade IV"],
        **kwargs,
    )


def plot_adaptive_continuation_tree(data, *, figsize=(7.05, 2.7), ax=None):
    require_fields(data, "scenario_id", "first", "force", "second", "delta")
    if (
        data.scenario_id.duplicated().any()
        or len(data[["first", "force", "delta"]].drop_duplicates()) != 1
        or not data.second.isin(["STOP", "NORMAL", "TRACTION"]).all()
    ):
        raise ValueError("Expected a common first action and unique histories")
    fig, ax = canvas(ax, figsize)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    n = len(data)
    r = data.iloc[0]

    def node(x, y, s, i):
        ax.text(
            x,
            y,
            s,
            ha="center",
            va="center",
            fontsize=9,
            color=COLORS[i],
            bbox={
                "boxstyle": "round,pad=.5",
                "edgecolor": COLORS[i],
                "facecolor": "white",
            },
        )

    for x, y, u, v in [
        (0.14, 0.56, 0.48, 0.79),
        (0.14, 0.56, 0.48, 0.34),
        (0.48, 0.34, 0.83, 0.52),
        (0.48, 0.34, 0.83, 0.2),
    ]:
        ax.plot([x, u], [y, v], color="#8b9ba8", lw=1.25)
    node(0.14, 0.56, f"{r['first'].title()} {r.force:.2f} N\n{n} arrivals", 0)
    stop = (data.second == "STOP").sum()
    node(0.48, 0.79, f"Grasp after one\n{stop} ({stop / n:.1%})", 2)
    node(0.48, 0.34, f"Probe again\n{n - stop} ({1 - stop / n:.1%})", 1)
    for k, y in [("NORMAL", 0.52), ("TRACTION", 0.2)]:
        node(0.83, y, f"{k.title()}   {(data.second == k).sum()}", 1)
    ax.text(0.5, 0.02, f"Adaptive − best fixed   {r.delta:+.6f} value/s", ha="center")
    return fig, ax


def plot_numerical_sensitivity(data, *, metric="calibrated", ax=None, figsize=DOUBLE):
    require_fields(data, "case", "setting", metric)
    fig, ax = canvas(ax, figsize)
    for i, (name, d) in enumerate(data.groupby("setting", sort=False)):
        ax.scatter(
            d["case"],
            d[metric],
            label=name,
            s=64 if i == 0 else 18,
            edgecolors=COLORS[i],
            facecolors="none" if i == 0 else COLORS[i],
            marker=MARKERS[i],
        )
    ax.set_ylabel(("Calibrated" if metric == "calibrated" else "Realized") + " value/s")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncol=3)
    return fig, ax


def plot_calibration_sensitivity(data, **kwargs):
    return plot_numerical_sensitivity(data, **kwargs)


def plot_paired_uncertainty(data, **kwargs):
    return plot_policy_advantage_sweep(data, **kwargs)


def plot_diversion_supplement(data, **kwargs):
    return sweep(
        data,
        x_column="cost",
        group_column="policy",
        y_column="rate",
        xlabel="Diversion cost (value / event)",
        ylabel="Net value/s",
        **kwargs,
    )
