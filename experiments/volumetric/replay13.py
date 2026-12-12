# pyright: reportAttributeAccessIssue=false
"""Render archived commands and check robot and flex history alignment."""

import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import mujoco as mj
import numpy as np
from solid import reset

out = Path(sys.argv[1])
out.mkdir()
p = out.parent / "plant/coarse-transport"
m = mj.MjModel.from_xml_path(str(p.with_suffix(".xml")))
d = mj.MjData(m)
reset(m, d)
archive = np.load(p.with_suffix(".npz"))
err = 0.0
with mj.Renderer(m, height=360, width=640) as renderer:
    for i, r in enumerate(archive["rows"]):
        d.ctrl[:] = r[1:5]
        err = max(err, abs(d.qpos[:4] - r[5:9]).max())
        mj.mj_step(m, d)
        if i % 40 == 0:
            err = max(err, abs(d.flexvert_xpos - archive["geometry"][i // 40]).max())
        if i % 100 == 0:
            renderer.update_scene(d, camera="overview")
            plt.imsave(out / f"{i // 100:03d}.png", renderer.render())
print("maximum pose error", err)
assert err < 1e-10
subprocess.run(
    [
        "ffmpeg",
        "-loglevel",
        "error",
        "-framerate",
        "10",
        "-i",
        str(out / "%03d.png"),
        "-threads",
        "1",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        str(out / "placement-half-speed.mp4"),
    ],
    check=True,
)
for path in out.glob("*.png"):
    if path.stem not in ("012", "023", "052"):
        path.unlink()
