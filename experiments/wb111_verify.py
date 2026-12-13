"""Independent WB1.11 ledger replay. Read only, no package or simulator imports."""

import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.integrate import quad


def compression_at(t, x, eq, f, k, tau) -> float:
    return f / k + eq + (x - eq) * math.exp(-t / tau)


def audit(folder):
    report = json.loads((folder / "production-experiment.json").read_text())
    cfg = report["config"]
    data = json.loads(Path(cfg["transport_artifact"]).read_text())
    digest = hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert (
        digest
        == cfg["transport_digest"]
        == "11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4"
    )
    rows = {r["trial_id"]: r for r in data["records"]}
    cells = defaultdict(list)
    for entry in data["trial_ledger"]["accepted"]:
        cells[tuple(entry["cell"])].append(rows[entry["trial_id"]])
    assert len(rows) == 2987 and len(cells) == 150
    assert Counter(r["outcome"] for r in rows.values()) == {
        "SUCCESS": 1550,
        "FAILED": 1244,
        "DROP": 193,
    }
    result = {}
    errors = []
    prior = {}
    mech = cfg["mechanics"]
    tiers = cfg["tiers"]
    seed = cfg["evaluation"]["seed"]
    count = 0
    for policy, definition in zip(report["policies"], cfg["policies"], strict=True):
        records = policy["per_workpiece"]
        assert (
            len(records)
            == cfg["evaluation"]["count"]
            == len({r["scenario_id"] for r in records})
        )
        assert abs(policy["rho_residual"]) < 1e-10
        reward = duration = probes = 0
        for i, r in enumerate(records):
            count += 1
            truth = (r["scenario"], r["audit_truth"], r["incoming_damage"])
            assert prior.setdefault(i, truth) == truth
            k, mu = r["audit_truth"]
            width = 2 * r["scenario"]["geometry"]["b"]
            history = r["history"]
            assert len(history) == r["probe_count"] + 1 <= cfg["budget"] + 1
            probes += len(history) - 1
            if definition["family"] == "fixed":
                assert [
                    {"kind": a["kind"], "force": a["force"]} for a in history[:-1]
                ] == definition["fixed_probe_sequence"]
            if definition["family"] == "terminal":
                assert len(history) == 1
            # Independent Gaussian posterior reconstruction on first four histories.
            belief = np.array(cfg["prior"]["joint"]).ravel()
            gridk = np.repeat(cfg["grid"]["stiffness"], 5)
            gridmu = np.tile(cfg["grid"]["friction"], 5)
            memory = np.zeros(25)
            x: float = 0.0
            ln = ls = 0.0
            time = cfg["overhead"]
            for j, a in enumerate(history[:-1]):
                spec = cfg[a["kind"].lower()]
                f = a["force"]
                hold = spec["hold"]
                time += cfg["noncontact"] + spec["approach"] + hold + spec["recovery"]
                tau = mech["tau"]
                x *= math.exp(-spec["approach"] / tau)
                eq = mech["gamma"] * f / k

                args = (x, eq, f, k, tau)
                power = mech["p"]
                scale = width * mech["epsilon_ref"]
                ln += quad(
                    lambda t, args=args, scale=scale, power=power: (
                        (compression_at(t, *args) / scale) ** power
                    ),
                    0,
                    hold,
                )[0]
                ls += 2 * mu * f * spec["relative_slide"]
                compression: float = compression_at(hold, *args)
                x = (compression - f / k) * math.exp(-spec["recovery"] / tau)
                mean = [compression] + ([2 * mu * f] if a["kind"] == "TRACTION" else [])
                noise = np.random.default_rng(
                    np.random.SeedSequence(seed, spawn_key=(4, 2, i, 0, j))
                ).standard_normal(len(mean))
                y = mean + np.linalg.cholesky(spec["covariance"]) @ noise
                errors.append(float(max(abs(y - a["features"]))))
                if i < 4:
                    memory *= math.exp(-spec["approach"] / tau)
                    memory += (mech["gamma"] * f / gridk - memory) * (
                        1 - math.exp(-hold / tau)
                    )
                    predicted = [memory + f / gridk]
                    if len(mean) == 2:
                        predicted.append(2 * gridmu * f)
                    residual = np.array(predicted).T - y
                    exponent = -0.5 * np.sum(
                        (residual @ np.linalg.inv(spec["covariance"])) * residual,
                        axis=1,
                    )
                    belief *= np.exp(exponent - exponent.max())
                    belief /= belief.sum()
                    positive = belief[belief > 0]
                    errors.append(abs(a["bits"] + positive @ np.log2(positive)))
                    memory *= math.exp(-spec["recovery"] / tau)
            a = history[-1]
            assert a["kind"] == "GRASP" and cfg["grasp_required"]
            pre = 1 - (1 - r["incoming_damage"]) * math.exp(
                -mech["beta"] * ln - mech["eta"] * ls
            )
            errors.append(abs(pre - r["probe_damage"]))
            for key, v in [("incoming", r["incoming_damage"]), ("probe", pre)]:
                g = sum(v >= tiers[q] for q in ("d1", "d2", "d3"))
                assert (
                    r[key + "_value"] == [1, tiers["v2"], tiers["v3"], tiers["v4"]][g]
                )
            z = "DIVERT"
            if a["kind"] == "GRASP":
                group = cells[k, mu, a["force"]]
                rng = np.random.default_rng(
                    np.random.SeedSequence(seed, spawn_key=(4, 2, i, 1, 0))
                )
                row = group[rng.integers(len(group))]
                z = row["outcome"]
                ln += row["normal"]
                ls += row["work"]
                assert r["terminal_increments"] == [row["normal"], row["work"]]
            else:
                assert a["kind"] == "DIVERT"
            assert z == r["outcome"]
            time += {"DIVERT": 0.75, "SUCCESS": 4.0, "FAILED": 4.5, "DROP": 6.0}[z]
            damage = (
                1
                if z == "DROP"
                else 1
                - (1 - r["incoming_damage"])
                * math.exp(-mech["beta"] * ln - mech["eta"] * ls)
            )
            grade = sum(damage >= tiers[q] for q in ("d1", "d2", "d3"))
            assert r["grade"] == ("I", "II", "III", "IV")[grade]
            gross = tiers["w0"] * [1, tiers["v2"], tiers["v3"], tiers["v4"]][grade]
            net = gross - (
                cfg["cost"]
                if z in ("FAILED", "DIVERT")
                else cfg.get("drop_cost", 0.0)
                if z == "DROP"
                else 0
            )
            reward += net
            duration += time
            errors.extend(
                abs(r[key] - value)
                for key, value in [
                    ("duration", time),
                    ("reward", net),
                    ("final_damage", damage),
                    ("normal_exposure", ln),
                    ("abrasion_exposure", ls),
                ]
            )
        assert policy["probe_count_total"] == probes
        errors.append(abs(reward / duration - policy["reward_rate"]))
        result[policy["name"]] = (
            policy["rho"],
            policy["reward_rate"],
            [r["actions"] for r in records],
            [r["outcome"] for r in records],
        )
    assert max(errors) < 1e-11
    print(folder, count, "max absolute error", max(errors))
    return result


def independent(d, contrast):
    from itertools import product

    from scipy.special import ndtr, ndtri

    cfg = d["config"]
    inv = d["inventory"]
    policies = d["policies"]

    def seq(x):
        return tuple((a["kind"], a["force"]) for a in x["sequence"])

    commands = [
        ("NORMAL", 0.35),
        ("NORMAL", 0.7),
        ("TRACTION", 0.2),
        ("TRACTION", 0.35),
    ]
    assert [seq(x) for x in inv] == [
        s for n in range(3) for s in product(commands, repeat=n)
    ]
    assert max(abs(x["rho_residual"]) for x in inv) < 1e-10
    for n, p in enumerate(policies[:-1]):
        group = [x for x in inv if len(seq(x)) == n or n == 3]
        top = max(x["rho"] for x in group)
        ref = next(x for x in group if top - x["rho"] <= 1e-12)
        assert seq(p) == seq(ref) and p["rho"] == ref["rho"]
    assert policies[-1]["rho"] >= max(x["rho"] for x in inv) - 1e-10
    prior = cfg["prior"]
    j = np.array(prior["joint"])
    assert np.allclose(j, np.outer(j.sum(1), j.sum(0)), atol=1e-14, rtol=0)
    n = cfg["evaluation"]["count"]
    seed = cfg["evaluation"]["seed"]
    assert seed != cfg["calibration"]["seed"] and seed in (111032, 117032)
    u, v, z = [
        np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(3, 2, i))).random(
            n
        )
        for i in range(3)
    ]
    k = 500 + 250 * np.searchsorted(j.sum(1).cumsum(), u)
    mu = 0.2 + 0.1 * np.searchsorted(j.sum(0).cumsum(), v)
    r = prior["r"]
    dam = prior["damage"]
    damage = dam["low"] + (dam["high"] - dam["low"]) * ndtr(
        r * ndtri(u) + math.sqrt(1 - r * r) * ndtri(z)
    )
    truth = np.array(
        [
            x["audit_truth"] + [x["incoming_damage"]]
            for x in policies[0]["per_workpiece"]
        ]
    )
    np.testing.assert_allclose(
        truth, np.stack([k, mu, damage], axis=1), atol=1e-12, rtol=0
    )
    vals = np.array(
        [[[r["reward"], r["duration"]] for r in p["per_workpiece"]] for p in policies]
    )
    rng = np.random.default_rng(1112026)
    # Direct index bootstrap, separate from the analysis multiplicity products.
    series = []
    for _ in range(50):
        indices = rng.integers(n, size=(200, n))
        series.append(
            np.stack([a[:, 0][indices].sum(1) / a[:, 1][indices].sum(1) for a in vals])
        )
    rates = np.hstack(series)
    errors = []
    for idx in range(4):
        ref = contrast["P" + str(idx)]
        lo, hi = np.percentile(rates[4] - rates[idx], [2.5, 97.5])
        errors.extend(
            [
                abs(lo - float(ref["lo"])),
                abs(hi - float(ref["hi"])),
                abs(
                    policies[4]["reward_rate"]
                    - policies[idx]["reward_rate"]
                    - float(ref["delta"])
                ),
            ]
        )
    assert max(errors) < 1e-12
    return max(errors)


if __name__ == "__main__":
    import csv

    root = Path(sys.argv[1])
    contrasts = defaultdict(dict)
    with (root / "contrasts.csv").open() as f:
        for row in csv.DictReader(f):
            contrasts[row["id"]][row["against"]] = row
    errors = []
    for group in ("main", "resolution", "maps", "edges"):
        for path in sorted((root / group).glob("*/production-experiment.json")):
            mac = audit(path.parent)
            name = path.parent.name
            if name == "integration":
                continue
            d = json.loads(path.read_text())
            cfg = json.loads(Path("configs/wb111", name + ".json").read_text())
            assert dict(d["config"], policies=cfg["policies"]) == cfg
            errors.append(independent(d, contrasts[name]))
            if (root / ("arm-" + name)).exists():
                arm = audit(root / ("arm-" + name))
                for key in mac:
                    assert mac[key][2:] == arm[key][2:]
                    np.testing.assert_allclose(
                        mac[key][:2], arm[key][:2], atol=1e-11, rtol=0
                    )
                print("ARM64 match", name)
    assert len(errors) == len(contrasts)
    print("Verified", len(errors), "max contrast/interval error", max(errors))
