"""Plot measured histories and experimental comparisons."""

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def figures(root):
    stats = json.loads((root / "metrics.json").read_text())

    def rows(name):
        return np.load(root / "trials" / f"{name}.npz")["rows"]

    def save(fig, axes, key, title):
        for ax in axes.flat:
            ax.grid(alpha=0.22)
            ax.legend(fontsize=8)
            ax.set_xlabel("Simulation time (s)")
        fig.suptitle(title)
        fig.savefig(root / f"{key}.png", dpi=160)
        plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    for E in (20000, 40000, 80000):
        a = rows(f"hold-{E}-2.0")
        axes[0, 0].plot(a[:, 0], a[:, 35], label=f"{E / 1000:g} kPa")
        axes[0, 1].plot(a[:, 0], a[:, 27] * 1000, label=f"{E / 1000:g} kPa")
    axes[0, 0].set_ylabel("Mean bilateral force (N)")
    axes[0, 1].set_ylabel("Vertex span Y (mm)")
    for j, target in enumerate((0.35, 0.65)):
        a = rows(f"force-{target}")
        for col, label in [
            (33, "−Y jaw"),
            (34, "+Y jaw"),
            (35, "Mean"),
            (32, "Target"),
        ]:
            axes[1, j].plot(a[:, 0], a[:, col], label=label, lw=1)
        axes[1, j].set_ylabel("Force (N)")
    save(
        fig, axes, "loading", "Prescribed 2 mm closure and experimental force feedback"
    )
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    for name, label in [
        ("traction-0.4-0.35", "Baseline"),
        ("fine", "99 vertices"),
        ("half", "Half step"),
        ("stiff", "80 kPa"),
    ]:
        a = rows(name)
        for ax, col, scale, title in zip(
            axes.flat,
            (35, 37, 27, 40),
            (1, 1, 1000, 1000),
            (
                "Bilateral force (N)",
                "Support (N)",
                "Vertex span Y (mm)",
                "Jaw dissipation (mJ)",
            ),
            strict=True,
        ):
            ax.plot(a[:, 0], a[:, col] * scale, label=label, lw=0.8)
            ax.set_ylabel(title)
            ax.axvspan(0.65, 0.95, alpha=0.07)
    save(fig, axes, "sensitivity", "Traction sensitivity • shaded upward stroke")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    for name in stats:
        if name.startswith("traction"):
            a = rows(name)
            for ax, col, scale, title in zip(
                axes.flat,
                (38, 19, 29, 40),
                (1, 1000, 180 / np.pi, 1000),
                (
                    "Jaw vertical force (N)",
                    "COM height (mm)",
                    "Best-fit angle (deg)",
                    "Jaw work (mJ)",
                ),
                strict=True,
            ):
                ax.plot(
                    a[:, 0],
                    a[:, col] * scale,
                    label="μ, target N = " + name[9:].replace("-", ", "),
                    lw=0.8,
                )
                ax.set_ylabel(title)
    save(fig, axes, "traction", "Supported traction • upward stroke 0.65 to 0.95 s")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    for mu in (0.6, 0.1):
        a = rows(f"transport-{mu}")
        for ax, col, title in zip(
            axes.flat,
            (17, 19, 35, 37),
            ("COM x (m)", "COM z (m)", "Bilateral force (N)", "Support (N)"),
            strict=True,
        ):
            ax.plot(a[:, 0], a[:, col], label=f"μ={mu}", lw=0.85)
            ax.set_ylabel(title)
            if col in (17, 19) and mu == 0.6:
                ax.plot(a[:, 0], a[:, 5 if col == 17 else 6], "--", label="Gripper")
    save(fig, axes, "transport", "Deformable transport • diagnostic traces only")


if __name__ == "__main__":
    figures(Path(sys.argv[1]))
