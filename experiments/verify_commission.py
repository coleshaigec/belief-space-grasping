"""Independent WB1.9b ledger replay. Read only, no package or simulator imports."""

import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.integrate import quad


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
            x = ln = ls = 0.0
            time = cfg["overhead"]
            for j, a in enumerate(history[:-1]):
                spec = cfg[a["kind"].lower()]
                f = a["force"]
                hold = spec["hold"]
                time += spec["approach"] + hold + spec["recovery"]
                tau = mech["tau"]
                x *= math.exp(-spec["approach"] / tau)
                eq = mech["gamma"] * f / k

                def delta(t, x=x, eq=eq, f=f, k=k, tau=tau):
                    return f / k + eq + (x - eq) * math.exp(-t / tau)

                power = mech["p"]
                scale = width * mech["epsilon_ref"]
                ln += quad(
                    lambda t, delta=delta, scale=scale, power=power: (
                        (delta(t) / scale) ** power
                    ),
                    0,
                    hold,
                )[0]
                ls += 2 * mu * f * spec["relative_slide"]
                x = (delta(hold) - f / k) * math.exp(-spec["recovery"] / tau)
                mean = [delta(hold)] + ([2 * mu * f] if a["kind"] == "TRACTION" else [])
                noise = np.random.default_rng(
                    np.random.SeedSequence(seed, spawn_key=(4, 2, i, 0, j))
                ).standard_normal(len(mean))
                y = mean + np.linalg.cholesky(spec["covariance"]) @ noise
                errors.append(float(max(abs(y - a["features"]))))
            a = history[-1]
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
            net = gross - (cfg["cost"] if z in ("FAILED", "DIVERT") else 0)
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


if __name__ == "__main__":
    root = Path(sys.argv[1])
    mac = {p.name: audit(p) for p in sorted((root / "mac").iterdir())}
    for p in sorted(root.glob("arm-*/production-experiment.json")):
        arm = audit(p.parent)
        ref = mac[p.parent.name[4:]]
        assert arm.keys() == ref.keys()
        for name, v in arm.items():
            assert v[2:] == ref[name][2:]
            assert np.allclose(v[:2], ref[name][:2], rtol=0, atol=1e-11)
        print("matched ARM64 decisions and rates", p.parent)
