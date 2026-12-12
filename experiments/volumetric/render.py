"""Optional offscreen repeat of a supported traction trial."""

import subprocess
import sys
from pathlib import Path

import numpy as np
from solid import run

out = Path(sys.argv[1])
out.mkdir(exist_ok=False)
data = run(out, "supported", "traction", 0.35, mu=0.4, render=True)
subprocess.run(
    [
        "ffmpeg",
        "-loglevel",
        "error",
        "-framerate",
        "10",
        "-i",
        str(out / "supported-%03d.png"),
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "1",
        "-c:v",
        "libx264",
        str(out / "traction-half-speed.mp4"),
    ],
    check=True,
)
reference = out.parent / "trials/traction-0.4-0.35.npz"
np.testing.assert_array_equal(data, np.load(reference)["rows"])
print("Rendered and numerical histories identical")
