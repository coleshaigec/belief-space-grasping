"""Bounded probe-only approach contrast, no change in grasp preclosure."""

import sys
from pathlib import Path

from cradle16 import CFG, Audit
from qualify import run
from seat17 import candidates

if __name__ == "__main__":
    root = Path(sys.argv[1])
    ordered = candidates()
    for name, index, k, mu, n, t in [
        ("near_low", 0, 500, 0.2, 0.35, 0.2),
        ("near_mid", 64, 1000, 0.4, 0.7, 0.35),
        ("near_high", -1, 1500, 0.6, 0.7, 0.35),
    ]:
        if (root / f"{name}.xml").exists():
            raise FileExistsError(name)
        s = ordered[index]
        a = Audit(root / name, s.geometry.a / 0.03, True)
        a.options["scenario"] = s
        run(
            root,
            name,
            "NT",
            k=k,
            mu=mu,
            probe=n,
            traction=t,
            dt=CFG["dt"],
            diagnostic=a,
            probe_opening=0.054,
        )
