"""Control for terminal gap command and one finer matched reference."""

import sys
from pathlib import Path

from matched import compare
from memory import test
from qualify import run

out = Path(sys.argv[1])
out.mkdir()
run(out.parent / "trials", "wide", initial_gap_command=0.060)
test(out, False, n=5, timestep=0.0000625)
compare(out / "hold-1000-5.csv", 1000.0)
