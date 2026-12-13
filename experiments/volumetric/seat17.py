"""Synthetic, bounded discovery fixtures. No terminal classifier."""

import json
import sys
from pathlib import Path

from cradle16 import CFG, Audit
from qualify import run

from adaptive_grasping.scenarios import BankSpec, Population


def candidates():
    config = json.loads(Path("configs/population17-synthetic.json").read_text())
    bank = BankSpec(Population.parse(config.pop("population")), **config)
    return sorted(
        (bank.sample(i) for i in range(bank.count)), key=lambda s: s.geometry.a
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    ordered = candidates()
    for name, index, k, mu, n, t, g in [
        ("low", 0, 500, 0.2, 0.35, 0.2, 0.5),
        ("mid", 64, 1000, 0.4, 0.70, 0.35, 1.25),
        ("high", -1, 1500, 0.6, 0.70, 0.35, 2),
        ("small", 1, 1250, 0.4, 0.70, 0.35, 1.5),
        ("large", -2, 750, 0.3, 0.35, 0.2, 1),
    ]:
        if (root / f"{name}.xml").exists():
            raise FileExistsError(name)
        s = ordered[index]
        a = Audit(root / name, s.geometry.a / 0.03, True)
        a.options["scenario"] = s
        run(
            root,
            name,
            "NTP",
            k=k,
            mu=mu,
            probe=n,
            traction=t,
            terminal_force=g,
            dt=CFG["dt"],
            diagnostic=a,
        )
