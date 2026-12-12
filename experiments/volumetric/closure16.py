"""Bounded C4/C5 and O7 sequences. No production labels."""

import sys
from pathlib import Path

from cradle16 import CFG, Audit
from qualify import run

if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, k, f in [
        ("ready_P", 1000, 0.35),
        ("ready_NNP", 1000, 0.35),
        ("ready_TP", 1000, 0.35),
        ("soft_N", 750, 0.25),
        ("firm_N", 1250, 0.45),
    ]:
        if (root / f"{name}.xml").exists():
            raise FileExistsError(name)
        run(
            root,
            name,
            name.split("_")[1],
            k=k,
            probe=f,
            dt=CFG["dt"],
            diagnostic=Audit(root / name, 1.0, True),
        )
