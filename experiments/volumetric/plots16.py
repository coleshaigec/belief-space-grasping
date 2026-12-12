"""Audit the recorded envelope and export bounded numerical evidence."""

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from cradle16 import clearance
from scipy.spatial.transform import Rotation

base = Path(sys.argv[1])
dst = base / "evidence"
data = json.loads((dst / "physical.json").read_text())
fig, axes = plt.subplots(2, 2, figsize=(10, 6.2), layout="constrained")
colors = ["#995729", "#00695f"]
ax, roll, work, traction = axes.ravel()
for row, (prefix, label, color) in enumerate(
    zip(("flat", "pad"), ("Flat", "Cradle"), colors, strict=True)
):
    terms = [data[prefix + "_" + a]["actions"][-1] for a in ("P", "NP", "TP", "NNP")]
    for panel, series in (
        (ax, [np.linalg.norm(t["displacement"][:2]) * 1000 for t in terms]),
        (roll, [t["rotation_deg"] for t in terms]),
        (work, [t["work"] * 1000 for t in terms]),
    ):
        panel.bar(
            np.arange(4) + (row - 0.5) * 0.36,
            series,
            width=0.35,
            color=color,
            label=label,
        )
        panel.set_xticks(range(4), ["None", "N", "T", "NN"])
for panel, title in zip(
    [ax, roll, work],
    [
        "Lateral displacement (mm)",
        "Rotation from arrival (degrees)",
        "Terminal jaw dissipation (mJ)",
    ],
    strict=True,
):
    panel.set_title(title, loc="left")
    panel.set_xlabel("Preceding probes")
ax.legend(frameon=False)
for name, record in data.items():
    raw = base / "run" / name
    batch = np.load(raw.with_suffix(".npz"))
    r = batch["rows"]
    d = np.load(raw.with_suffix(".audit.npz"))
    assert min(clearance(z, q) for z, q in r[:, [8, 4]]) >= record["clearance"] - 1e-12
    for j, step in enumerate(record["actions"]):
        if step["action"] == "P":
            assert (
                record["ready"] and step["screen"] and step["airborne_max_support"] == 0
            )
        else:
            assert not any(step["end_jaws"])
        print(
            name,
            j,
            step["action"],
            "support active min",
            step["active_support_min"],
            "jaw end",
            step["end_jaws"],
            "minimum plane gap",
            record["clearance"],
        )
    if name in ("low_T", "high_T"):
        color = colors[int(name == "high_T")]
        mask = (r[:, 2] >= 0.65) & (r[:, 2] < 0.95)
        traction.plot(
            r[mask, 2],
            r[mask, 14],
            label="μ = " + (".2" if name == "low_T" else ".4"),
            color=color,
            lw=1,
        )
    if name in (
        "low_T",
        "high_T",
        "small_NTP",
        "large_NTP",
        "pad_TP",
        "pad_NP",
        "flat_NP",
        "flat_TP",
        "open_P",
        "pad_NNP",
        "match_NP",
        "weak_NP",
    ):
        # All traction samples retained for work reconstruction, otherwise 2 ms.
        selected = np.arange(len(r)) % 8 == 0
        for j, step in enumerate(record["actions"]):
            if step["action"] == "T":
                selected |= r[:, 1] == j
        np.savez_compressed(
            dst / (name + "-history.npz"),
            rows=r[selected],
            stats=d["stats"][selected],
            snap=d["snap"],
        )
traction.legend(frameon=False)
traction.set_title("Supported upstroke • vertical jaw force (N)", loc="left")
traction.set_xlabel("Probe time (s)")
for panel in axes.ravel():
    panel.spines[["top", "right"]].set_visible(False)
    panel.grid(axis="y", alpha=0.18)
fig.savefig(dst / "comparison.png", dpi=155)
a, b = [data[n]["actions"][-1] for n in ("weak_NP", "match_NP")]
for k in (
    "displacement",
    "velocity",
    "omega",
    "q",
    "dq",
    "memory",
    "x_scalar",
    "normal",
    "work",
    "com",
):
    print("matched difference norm", k, np.linalg.norm(np.subtract(a[k], b[k])))
print(
    "matched angle degrees",
    np.degrees(
        (
            Rotation.from_rotvec(a["rotation_vector"])
            * Rotation.from_rotvec(b["rotation_vector"]).inv()
        ).magnitude()
    ),
)
