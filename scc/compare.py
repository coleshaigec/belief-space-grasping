"""Compare WB1.4 P replay with archived evidence, from repository root."""

import io
import json
import zipfile
from pathlib import Path

import numpy as np

root = Path("outputs/wb15a/qualify/output")
with zipfile.ZipFile("outputs/ek505-wb1.4-review.zip") as archive:
    prefix = "ek505-wb1.4-review/evidence/trials/P."
    ref = np.load(io.BytesIO(archive.read(prefix + "npz")))
    a = json.loads(archive.read(prefix + "json"))
new = np.load(root / "P.npz")
b = json.loads((root / "P.json").read_bytes())
np.testing.assert_array_equal(ref["rows"][:, :3], new["rows"][:, :3])
for label, x, y in [
    (
        "left right support vertical jaw max abs N",
        ref["rows"][:, 11:15],
        new["rows"][:, 11:15],
    ),
    ("final q v memory Ln Ls max abs mixed SI", ref["final"], new["final"]),
    ("COM max abs m", a["steps"][0]["com"], b["steps"][0]["com"]),
]:
    print(label, np.max(np.abs(np.subtract(x, y)), axis=0 if "N" in label else None))
for key in ("ln", "ls"):
    print(key, a[key], b[key], b[key] - a[key])
for item in (a, b):
    print(item["steps"])
