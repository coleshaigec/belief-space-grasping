"""Pure ledger transformations and checked input for manuscript plots."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


def require_fields(frame, *cols):
    missing = set(cols) - set(frame.columns)
    if missing or frame.empty:
        raise ValueError(f"Missing evidence or columns {sorted(missing)}")
    for k in cols:
        a = frame[k]
        if a.isna().any() or (
            pd.api.types.is_numeric_dtype(a) and not np.isfinite(np.asarray(a)).all()
        ):
            raise ValueError(f"Incomplete field {k}")


def load_source(root, name):
    folder = Path(root) / "sources"
    meta = json.loads((folder / "sources.json").read_text())[name]
    path = folder / (name + ".csv")
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError(f"Corrupted source {name}")
    frame = pd.read_csv(path)
    if len(frame) != meta["rows"] or frame.empty:
        raise ValueError(f"Incomplete source {name}")
    return frame, meta


def calculate_probe_count_distribution(records):
    n = np.array([r["probe_count"] for r in records])
    if not n.size or not np.isin(n, [0, 1, 2]).all():
        raise ValueError("Invalid probe counts")
    return {f"p{j}": float(np.mean(n == j)) for j in range(3)} | {
        "probe_count": float(n.mean())
    }


def calculate_commercial_value_loss(records):
    return {
        key: np.mean([r[x] - r[y] for r in records])
        for key, x, y in [
            ("probe_loss", "incoming_value", "probe_value"),
            ("terminal_loss", "probe_value", "gross"),
        ]
    }


def calculate_outcome_frequencies(records):
    z = np.array([r["outcome"] for r in records])
    keys = ["SUCCESS", "FAILED", "DROP"]
    if not z.size or not np.isin(z, keys).all():
        raise ValueError("Expected grasp-required outcomes")
    return {k: float(np.mean(z == k)) for k in keys}


def aggregate_policy_metrics(records, failed_cost, drop_cost=0):
    freq = calculate_outcome_frequencies(records)

    def mean(k):
        return float(np.mean([r[k] for r in records]))

    t = mean("duration")
    if min(r["duration"] for r in records) <= 0:
        raise ValueError("Nonpositive cycle")
    row = {
        **freq,
        **calculate_probe_count_distribution(records),
        **calculate_commercial_value_loss(records),
    }
    row.update(
        gross=mean("gross"),
        gross_rate=mean("gross") / t,
        failed_rate=failed_cost * freq["FAILED"] / t,
        drop_rate=drop_cost * freq["DROP"] / t,
        deliveries=freq["SUCCESS"] / t,
        throughput=1 / t,
        rate=mean("reward") / t,
        probe_seconds=sum(a["seconds"] for r in records for a in r["history"][:-1])
        / len(records),
    )
    if (
        abs(row["gross_rate"] - row["failed_rate"] - row["drop_rate"] - row["rate"])
        > 1e-12
    ):
        raise ValueError("Unbalanced economics")
    return row


def calculate_paired_reward_rate_difference(left, right, weights):
    ids = [r["scenario_id"] for r in left]
    if ids != [r["scenario_id"] for r in right] or len(set(ids)) != len(ids):
        raise ValueError("Unmatched scenarios")

    def rates(rs):
        a = np.array([[r["reward"], r["duration"]] for r in rs])
        if np.any(a[:, 1] <= 0):
            raise ValueError("Invalid time")
        sums = weights @ a
        return a[:, 0].sum() / a[:, 1].sum(), sums[:, 0] / sums[:, 1]

    x, a = rates(left)
    y, b = rates(right)
    low, high = np.quantile(a - b, [0.025, 0.975])
    return {"delta": x - y, "lo": low, "hi": high}


def calculate_economic_decomposition(a, b):
    # Changes in values at a's time denominator, plus the exact time residual.
    parts = {
        "commercial": (a["gross"] - b["gross"]) / a["duration"],
        "failed": (b["FAILED"] - a["FAILED"]) * a["cost"] / a["duration"],
        "drop": (b["DROP"] - a["DROP"]) * a["drop_cost"] / a["duration"],
        "time": b["reward"] * (1 / a["duration"] - 1 / b["duration"]),
    }
    if abs(sum(parts.values()) - a["rate"] + b["rate"]) > 1e-12:
        raise ValueError("Decomposition does not close")
    return parts


def prepare_regime_grid(frame, x="x", y="y", value="probe_count"):
    require_fields(frame, x, y, value)
    grid = frame.pivot(index=y, columns=x, values=value).sort_index().sort_index(axis=1)
    if grid.isna().any().any():
        raise ValueError("Incomplete Cartesian grid")
    return grid
