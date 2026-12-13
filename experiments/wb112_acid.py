"""Independent reconstruction from unmodified principal ledgers."""

import csv
import json
from pathlib import Path


def reconstruct(path):
    d = json.loads(path.read_text())
    for p in d["policies"]:
        rs = p["per_workpiece"]
        n = len(rs)

        def total(k, rs=rs):
            return sum(r[k] for r in rs)

        t = total("duration")
        ok, fail, drop = [
            sum(r["outcome"] == k for r in rs) for k in ("SUCCESS", "FAILED", "DROP")
        ]
        assert (
            n == 512 == ok + fail + drop
            and abs(total("gross") - 0.5 * fail - total("reward")) < 1e-9
        )
        yield {
            "id": path.parent.name,
            "policy": p["name"],
            "gross": total("gross") / n,
            "gross_rate": total("gross") / t,
            "failed_rate": 0.5 * fail / t,
            "drop_rate": 0,
            "success": ok / n,
            "failed": fail / n,
            "drop": drop / n,
            "deliveries": ok / t,
            "throughput": n / t,
            "net": total("reward") / t,
            "probes": total("probe_count") / n,
            "probe_seconds": sum(a["seconds"] for r in rs for a in r["history"][:-1])
            / n,
            "probe_loss": (total("incoming_value") - total("probe_value")) / n,
            "terminal_loss": (total("probe_value") - total("gross")) / n,
        }


if __name__ == "__main__":
    rows = []
    for path in sorted(Path("outputs/wb111/main").glob("*/production-experiment.json")):
        if path.parent.name == "integration":
            continue
        q = list(reconstruct(path))
        rows += q
        if q[-1]["net"] > q[0]["net"]:
            print(
                q[0]["id"],
                *[
                    round(q[-1][k] - q[0][k], 7)
                    for k in ["gross_rate", "failed_rate", "net"]
                ],
            )
    with open("outputs/wb112/acid.csv", "w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
