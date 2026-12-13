"""Local feasibility only, separate from candidate characterization seeds."""

import json
from pathlib import Path

from transport17 import physical

from adaptive_grasping.scenarios import BankSpec, Population

if __name__ == "__main__":
    pop = Population.parse(
        json.loads(Path("configs/transport17.json").read_text())["population"]
    )
    for name, seed, i, cell, h in [
        ("strong", 1707, 0, (1500, 0.6, 1.5), ""),
        ("contrast", 1707, 0, (1500, 0.6, 1.5), "T"),
        ("weak", 1708, 1, (500, 0.2, 0.5), ""),
    ]:
        root = Path("outputs/wb17b/local")
        if (root / f"{name}.xml").exists():
            raise FileExistsError(name)
        scenario = BankSpec(pop, "characterization", seed, 2, True).sample(i)
        assert scenario.position[0] > 0
        physical(root, name, scenario, cell, h)
