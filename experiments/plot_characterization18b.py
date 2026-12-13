"""Generate reproducible WB1.8b characterization figures."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def figure_a(artifact, output):
    counts = {tuple(r["cell"]): r for r in artifact["counts"]}
    stiffness = sorted({c[0] for c in counts})
    friction = sorted({c[1] for c in counts})
    forces = sorted({c[2] for c in counts})
    fig, axes = plt.subplots(1, 5, figsize=(12, 2.8), constrained_layout=True)
    for ax, k in zip(axes, stiffness, strict=True):
        z = np.array(
            [
                [counts[(k, mu, force)]["p_success"] for force in forces]
                for mu in friction
            ]
        )
        ax.imshow(z, vmin=0, vmax=1, cmap="viridis", aspect="auto")
        ax.set_title(f"k = {k:g} N/m")
        ax.set_xticks(range(len(forces)), [f"{x:g}" for x in forces])
        ax.set_yticks(range(len(friction)), [f"{x:g}" for x in friction])
        ax.set_xlabel("Grasp force (N)")
    axes[0].set_ylabel("Friction")
    fig.colorbar(
        axes[0].images[0],
        ax=axes,
        location="right",
        shrink=0.85,
        label="Success probability",
    )
    fig.savefig(output / "figure-a-success-heatmaps.pdf")
    fig.savefig(output / "figure-a-success-heatmaps.png", dpi=300)
    plt.close(fig)


def figure_b(artifact, output):
    relevant_forces = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
    stiffness = sorted({r["cell"][0] for r in artifact["counts"]})
    fig, axes = plt.subplots(2, 3, figsize=(10, 5.5), constrained_layout=True)
    for ax, k in zip(axes.flat, stiffness):
        mu = 0.4
        counts = {tuple(r["cell"]): r for r in artifact["counts"]}
        values = {
            name: [
                counts[(k, mu, force)][name] / counts[(k, mu, force)]["N"]
                for force in relevant_forces
            ]
            for name in ("SUCCESS", "FAILED", "DROP")
        }
        bottom = np.zeros(len(relevant_forces))
        for name, color in (
            ("SUCCESS", "#55a868"),
            ("FAILED", "#dd8452"),
            ("DROP", "#c44e52"),
        ):
            y = np.array(values[name])
            ax.bar(
                relevant_forces,
                y,
                bottom=bottom,
                width=0.12,
                label=name.title(),
                color=color,
            )
            bottom += y
        ax.set_title(f"k = {k:g} N/m")
        ax.set_ylim(0, 1)
        ax.set_xlabel("Grasp force (N)")
        ax.set_ylabel("Empirical fraction")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3)
    fig.savefig(output / "figure-b-outcome-composition.pdf")
    fig.savefig(output / "figure-b-outcome-composition.png", dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    artifact = json.loads(args.artifact.read_text())
    args.output.mkdir(parents=True, exist_ok=True)
    figure_a(artifact, args.output)
    figure_b(artifact, args.output)


if __name__ == "__main__":
    main()
