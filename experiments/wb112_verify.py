"""Independent record and paired bootstrap replay, no plant or controller imports."""

import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from wb111_verify import audit, independent

root = Path("outputs/wb112")


def check():
    errors = []

    def compare(x, y):
        err = abs(x - y)
        assert err < 1e-11, (x, y)
        errors.append(err)

    m = pd.read_csv(root / "metrics.csv").set_index(["id", "policy"])
    diff = pd.read_csv(root / "contrasts.csv").set_index(["id", "policy", "against"])
    detail = pd.read_csv(root / "history.csv")
    for path in sorted(set(m.source)):
        p = Path(path)
        tag = p.parent.name
        d = json.loads(p.read_text())
        cfg = d["config"]
        audit(p.parent)
        if "wb112" in path:
            source = json.loads(Path("configs/wb112", tag + ".json").read_text())
            assert dict(cfg, policies=source["policies"]) == source
        ref = {q: diff.loc[(tag, "P4", q)].to_dict() for q in ["P0", "P1", "P2", "P3"]}
        errors.append(independent(d, ref))
        for policy in d["policies"]:
            records = policy["per_workpiece"]
            row = m.loc[(tag, policy["name"])]
            n = len(records)
            time = math.fsum(x["duration"] for x in records)
            actions = Counter(len(x["history"]) - 1 for x in records)
            outcomes = Counter(x["outcome"] for x in records)
            for z in ["SUCCESS", "FAILED", "DROP"]:
                compare(row[z], outcomes[z] / n)
            for j in range(3):
                compare(row[f"p{j}"], actions[j] / n)
            compare(row.probe_count, (2 * actions[2] + actions[1]) / n)
            compare(
                row.probe_seconds,
                math.fsum(
                    x["duration"] - cfg["overhead"] - x["history"][-1]["seconds"]
                    for x in records
                )
                / n,
            )
            compare(row.deliveries, outcomes["SUCCESS"] / time)
            compare(row.throughput, n / time)
            compare(row.failed_rate, outcomes["FAILED"] * cfg["cost"] / time)
            compare(row.drop_rate, outcomes["DROP"] * cfg.get("drop_cost", 0) / time)
            compare(row.gross_rate, math.fsum(x["gross"] for x in records) / time)
            compare(row.rate, math.fsum(x["reward"] for x in records) / time)
            compare(row.calibrated, policy["rho"])
            for a, b, k in [
                ("incoming_value", "probe_value", "probe_loss"),
                ("probe_value", "gross", "terminal_loss"),
            ]:
                compare(row[k], math.fsum(x[a] - x[b] for x in records) / n)
            for grade in ("I", "II", "III", "IV"):
                compare(
                    row["grade" + grade], sum(x["grade"] == grade for x in records) / n
                )
            for axis, center, field in [
                ("stiffness", 1000, "sd_k"),
                ("friction", 0.4, "sd_mu"),
            ]:
                marg = np.array(cfg["prior"]["joint"]).sum(
                    1 if axis == "stiffness" else 0
                )
                compare(
                    row[field],
                    math.sqrt(
                        sum(
                            a * (b - center) ** 2
                            for a, b in zip(marg, cfg["grid"][axis], strict=True)
                        )
                    ),
                )
            if tag in ("B1F25", "B1F25fine") and policy["name"] == "P4":
                tree = detail[detail.id == tag]
                assert list(tree.scenario_id) == [x["scenario_id"] for x in records]
                assert list(tree.second) == [
                    x["history"][1]["kind"] if len(x["history"]) == 3 else "STOP"
                    for x in records
                ]
                assert list(tree["first"]) == [x["history"][0]["kind"] for x in records]
                assert list(tree.force) == [x["history"][0]["force"] for x in records]
        for policy, against in [("P4", "P0"), ("P4", "P3"), ("P1", "P0")]:
            row = diff.loc[(tag, policy, against)]
            a, b = m.loc[(tag, policy)], m.loc[(tag, against)]
            compare(row.delta, a.rate - b.rate)
            compare(row.delta, row.failed_saved + row.gross_delta + row.drop_saved)
            compare(row.commercial, (a.gross - b.gross) * a.throughput)
            compare(row.time, b.reward * (a.throughput - b.throughput))
            compare(row.failed, (b.FAILED - a.FAILED) * cfg["cost"] * a.throughput)
            compare(
                row["drop"], (b.DROP - a.DROP) * cfg.get("drop_cost", 0) * a.throughput
            )
    print(len(errors), "ledger and calibration checks, max difference", max(errors))


def figures():
    folder = root / "sources"
    data = json.loads(Path("outputs/wb18b/characterization/transport.json").read_text())
    records = {r["trial_id"]: r["outcome"] for r in data["records"]}
    cells = defaultdict(Counter)
    for e in data["trial_ledger"]["accepted"]:
        cells[tuple(e["cell"])][records[e["trial_id"]]] += 1
    metrics = pd.read_csv(root / "metrics.csv").set_index(["id", "policy"])
    comparisons = pd.read_csv(root / "contrasts.csv").set_index(
        ["id", "policy", "against"]
    )
    coords = json.loads(Path("configs/wb111/coordinates.json").read_text())
    for name, meta in json.loads((folder / "sources.json").read_text()).items():
        path = folder / (name + ".csv")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == meta["sha256"]
        df = pd.read_csv(path)
        for row in df.to_dict("records"):
            if name in ("physical", "composition"):
                cell = cells[row["k"], row["mu"], row["force"]]
                assert cell.total() == row["n"]
                for z in ["SUCCESS", "FAILED", "DROP"]:
                    assert abs(cell[z] / cell.total() - row[z]) < 1e-13
            elif name == "map":
                _m, x, y, n = next(
                    a for a in coords if a[0] == "C" and a[3] == row["id"]
                )
                assert abs(x - row["x"]) + abs(y - row["y"]) < 1e-12
                run = json.loads(
                    Path(
                        "outputs/wb111/maps", n, "production-experiment.json"
                    ).read_text()
                )
                cfg = run["config"]
                assert abs(cfg["tiers"]["d1"] / 0.2 - x) < 1e-12
                assert abs(cfg["prior"]["damage"]["low"] + 0.1 - y) < 1e-12
                ps = run["policies"]
                probes = [len(r["history"]) - 1 for r in ps[4]["per_workpiece"]]
                np.testing.assert_allclose(
                    [row[k] for k in ("probe", "probe_count", "info", "adapt")],
                    [
                        np.mean(np.array(probes) > 0),
                        np.mean(probes),
                        ps[4]["rho"] - ps[0]["rho"],
                        ps[4]["rho"] - ps[3]["rho"],
                    ],
                    rtol=0,
                    atol=1e-12,
                )
            elif name == "diversion":
                d = json.loads(
                    Path(
                        "outputs/wb110/mac", row["id"], "production-experiment.json"
                    ).read_text()
                )
                rs = next(
                    q["per_workpiece"]
                    for q in d["policies"]
                    if q["name"] == row["policy"]
                )
                assert (
                    abs(
                        row["rate"]
                        - sum(x["reward"] for x in rs) / sum(x["duration"] for x in rs)
                    )
                    < 1e-12
                )
            else:
                a = metrics.loc[(row["id"], row.get("policy", "P4"))]
                b = comparisons.loc[
                    (
                        row["id"],
                        row.get("policy", "P4"),
                        row.get("against", "P3" if name.startswith("B1F25") else "P0"),
                    )
                ]
                for k, v in row.items():
                    if isinstance(v, (int, float)) and (k in b or k in a):
                        assert abs(v - (b[k] if k in b else a[k])) < 1e-11, (name, k, v)
        print("source checked", name, len(df))


if __name__ == "__main__":
    figures()
    check()
