import json
import sys
from pathlib import Path

import numpy as np
from qualify import run

out = Path(sys.argv[1])
out.mkdir()
reference = None
for i in range(3):
    for detail in [True, False] if i % 2 == 0 else [False, True]:
        name = f"{detail}-{i}"
        x = run(out, name, detail=detail)
        s = json.loads((out / (name + ".json")).read_text())
        if reference is None:
            reference = x, s["steps"]
        np.testing.assert_array_equal(x, reference[0])
        assert reference[1] == s["steps"]
        print(name, "terminal q,v,b,Ln,Ls and steps exact")
