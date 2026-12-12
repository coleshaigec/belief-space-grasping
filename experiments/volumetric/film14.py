# pyright: reportAttributeAccessIssue=false
"""Read archived playback poses. No integration or feedback."""

import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import mujoco as mj
import numpy as np
from hardening import build

out = Path(sys.argv[1])
out.mkdir()
p = out.parent / "trials"
m, d, *_ = build(None, "P", jaw=0.6, weighted=True, dt=0.00025, external_bonds=True)
with (
    mj.Renderer(m, height=360, width=640) as renderer,
    subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-s",
            "640x360",
            "-pix_fmt",
            "rgb24",
            "-r",
            "25",
            "-i",
            "-",
            "-threads",
            "1",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            str(out / "transport.mp4"),
        ],
        stdin=subprocess.PIPE,
    ) as proc,
):
    assert proc.stdin
    for i, q in enumerate(np.load(p / "P.npz")["frames"]):
        d.qpos[:] = q
        mj.mj_forward(m, d)
        renderer.update_scene(d, camera="overview")
        rgb = renderer.render()
        proc.stdin.write(rgb.tobytes())
        if i in [30, 57, 130]:
            plt.imsave(out / f"{i}.png", rgb)
    proc.stdin.close()
    assert proc.wait() == 0
