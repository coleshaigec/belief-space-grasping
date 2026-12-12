# pyright: reportAttributeAccessIssue=false
"""Replay archived generalized coordinates. No integration or feedback."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import mujoco as mj
import numpy as np

root = Path(sys.argv[1])
p = root / "run" / "pad_P"
model = mj.MjModel.from_xml_path(str(p.with_suffix(".xml")))
data = mj.MjData(model)
poses = np.load(p.with_suffix(".npz"))["frames"]
cam = mj.MjvCamera()
mj.mjv_defaultCamera(cam)
cam.azimuth = 157
cam.elevation = -14
cam.distance = 0.156
cam.lookat[:] = (0.008, 0, 0.044)
fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), layout="constrained")
with mj.Renderer(model, height=576, width=640) as renderer:
    for ax, i, title in zip(
        axes,
        [10, 30, 43],
        ["Supported", "Grasp established", "Extraction on parabola"],
        strict=True,
    ):
        data.qpos[:] = poses[i]
        mj.mj_forward(model, data)
        renderer.update_scene(data, camera=cam)
        ax.imshow(renderer.render())
        ax.set_title(f"{title}   {i * 0.02 + 0.00025:.3f} s", loc="left", fontsize=11)
        ax.axis("off")
fig.savefig(root / "evidence" / "extraction.png", dpi=160)
