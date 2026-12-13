"""Reconstruct archived stopping evidence and evaluate representative policy grids."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import entr, logsumexp, ndtr
from scipy.stats import rankdata

from adaptive_grasping.controller import Branch, scores
from adaptive_grasping.incoming import arrival
from adaptive_grasping.reduced import Reading
from experiments import production_experiment as pe

LEDGER = Path("outputs/wb111/main/B1F25/production-experiment.json")
ARCHIVED = Path("outputs/wb112-diagnostics/b1f25-workpiece-diagnostics.csv")
GROUPS = {"STOP": "Stop", "NORMAL": "Compression", "TRACTION": "Traction"}


def load(path):
    data = json.loads(path.read_text())
    cfg = data["config"]
    return data, pe.build_inputs(cfg, Path(cfg["transport_artifact"]))


def entropy(belief, axis=None):
    return entr(belief).sum(axis=axis) / np.log(2)


def predictive_cells(means, noise, cuts):
    """Independent Gaussian CDF calculation in the configured decorrelated axes."""
    factor = noise.factor
    m = means.reshape(-1, len(cuts)).copy()
    if len(cuts) == 2:
        m[:, 1] -= factor[1, 0] / factor[0, 0] * m[:, 0]
    probabilities = []
    for i, cut in enumerate(cuts):
        endpoints = np.array([-np.inf, *cut, np.inf])
        z = (endpoints[:, None] - m[:, i]) / factor[i, i]
        probabilities.append(
            np.where(z[:-1] > 0, -np.diff(ndtr(-z), axis=0), np.diff(ndtr(z), axis=0))
        )
    result = probabilities[0]
    if len(cuts) == 2:
        result = (result[:, None, :] * probabilities[1][None, :, :]).reshape(-1, len(m))
    np.testing.assert_allclose(result.sum(0), 1, atol=1e-13, rtol=0)
    return result


def terminal_arrays(inputs, prediction):
    """Reprice each underlying accepted terminal record before averaging."""
    terminal = inputs["terminal_model"]
    exposure = prediction.exposure(inputs["mechanics"]).ravel()
    gross = np.empty((len(terminal.actions), len(exposure)))
    failed, drop, seconds = (np.empty_like(gross) for _ in range(3))
    p = inputs["mechanics"]
    for a, action_rows in enumerate(terminal.rows):
        for j, records in enumerate(action_rows):
            k = j // len(inputs["grid"].friction)
            x, y = terminal.tables[k]
            codes = np.array([r.outcome.name for r in records])
            after = exposure[j] + np.array(
                [
                    p.beta * r.incremental_normal_exposure
                    + p.eta * r.incremental_abrasion_exposure
                    for r in records
                ]
            )
            value = np.interp(after, x, y)
            value[codes == "DROP"] = inputs["tiers"].value(1)
            gross[a, j] = value.mean()
            failed[a, j] = (codes == "FAILED").mean()
            drop[a, j] = (codes == "DROP").mean()
            seconds[a, j] = np.mean([r.terminal_duration for r in records])
    reward = gross - inputs["cost"] * failed - inputs["drop_cost"] * drop
    reference = terminal(prediction)
    np.testing.assert_allclose(reward, reference.reward, rtol=0, atol=1e-13)
    np.testing.assert_allclose(seconds, reference.seconds, rtol=0, atol=1e-13)
    return np.stack([gross, failed, drop, seconds, reward], axis=0)


def replay(out):
    data, inp = load(LEDGER)
    policy = next(p for p in data["policies"] if p["name"] == "P4")
    rho = policy["rho"]
    controller = pe.adaptive_policy(inp, rho)
    calibrated, objective = pe.solve_adaptive_rate(inp, pe.initial_states(inp))
    np.testing.assert_allclose(rho, calibrated, atol=1e-12, rtol=0)
    terminal = inp["terminal_model"]
    keys = ("gross", "failed", "drop", "duration", "reward")
    archived = pd.read_csv(ARCHIVED).set_index("scenario_id", verify_integrity=True)
    state_rows, candidate_rows, cell_rows, force_rows = [], [], [], []
    errors: defaultdict[str, float] = defaultdict(float)
    damage_by_k = np.array(
        [
            # Integrate the conditional survival of incoming damage using breakpoints.
            conditional_mean(inp["prior"], k)
            for k in inp["grid"].stiffness
        ]
    )
    forces = np.array([a.force for a in terminal.actions])
    for idx, r in enumerate(policy["per_workpiece"]):
        item = arrival(inp["prior"], inp["evaluation_bank"], idx)
        sid = r["scenario_id"]
        assert sid == item.scenario.scenario_id
        assert [item.stiffness, item.friction] == r["audit_truth"]
        np.testing.assert_allclose(
            item.initial.damage, r["incoming_damage"], atol=1e-14, rtol=0
        )
        for field in ("a", "b", "c", "mass"):
            assert (
                getattr(item.scenario.geometry, field)
                == r["scenario"]["geometry"][field]
            )
        old = archived.loc[sid]
        s0 = pe.Information.initial(item.observe(), inp["budget"])
        h = r["history"][0]
        first = next(
            a
            for a in inp["probes"]
            if (a.kind.name, a.force) == (h["kind"], h["force"])
        )
        assert (h["kind"], h["force"]) == ("TRACTION", 0.2)
        means, prediction = inp["model"].predict(s0, first)
        protocol = inp["model"].protocol(first)
        reading = Reading(tuple(h["features"]), protocol.seconds)
        s = inp["model"].update(s0, first, reading)
        assert s.remaining == 1
        for field in ("x", "normal", "abrasion"):
            np.testing.assert_array_equal(
                getattr(s.prediction, field), getattr(prediction, field)
            )
        residual = np.asarray(reading.features) - means
        precision = np.linalg.inv(protocol.noise.covariance)
        distances = np.einsum("...i,ij,...j->...", residual, precision, residual)
        logb = s0.belief.log_mass - distances / 2
        joint = np.exp(logb - logsumexp(logb))
        np.testing.assert_allclose(joint, s.belief.probabilities, rtol=0, atol=1e-13)
        b = joint.ravel()
        np.testing.assert_allclose(entropy(b), h["bits"], rtol=0, atol=1e-12)
        plant_after, _ = inp["model"].actual(
            item.initial,
            item.stiffness,
            item.friction,
            2 * item.scenario.geometry.b,
            first,
        )
        after_exposure = prediction.exposure(inp["mechanics"])
        k_index = np.array(inp["grid"].stiffness) == item.stiffness
        mu_index = np.array(inp["grid"].friction) == item.friction
        expected_true = (
            1
            - (1 - item.initial.damage)
            * np.exp(-after_exposure[np.ix_(k_index, mu_index)])
        ).item()
        np.testing.assert_allclose(
            plant_after.damage, expected_true, rtol=0, atol=1e-13
        )
        if r["probe_count"] == 2:
            h2 = r["history"][1]
            second = next(
                a
                for a in inp["probes"]
                if (a.kind.name, a.force) == (h2["kind"], h2["force"])
            )
            later_damage, _ = inp["model"].actual(
                plant_after,
                item.stiffness,
                item.friction,
                2 * item.scenario.geometry.b,
                second,
            )
            np.testing.assert_allclose(
                later_damage.damage,
                old.true_damage_after_initial_probe,
                rtol=0,
                atol=1e-13,
            )
        else:
            second = None
        kind = second.kind.name if second else "STOP"
        action, q = controller.decide(s)
        assert action == second if second else isinstance(action, pe.Grasp)
        t = terminal_arrays(inp, prediction)
        gross, failed, drop, seconds, reward = t @ b
        utility = reward - rho * seconds
        order = np.argsort(-utility, kind="stable")
        best, runner = order[:2]
        stop = (t @ b)[:, best]
        np.testing.assert_allclose(q[: len(forces)], utility, rtol=0, atol=1e-13)
        for j, f in enumerate(forces):
            suffix = f"_F{f:.2f}".replace(".", "p")
            record = dict(zip(keys, (t @ b)[:, j], strict=True))
            for key, value in {
                "terminal_gross_value": gross[j],
                "terminal_net_reward": reward[j],
                "terminal_duration_s": seconds[j],
                "terminal_failed_pickup_probability": failed[j],
                "terminal_drop_probability": drop[j],
                "terminal_transformed_value": utility[j],
            }.items():
                errors[key] = max(errors[key], abs(value - old[key + suffix]))
            force_rows.append(
                {"scenario_id": sid, "force_N": f, **record, "utility": utility[j]}
            )
        current = sum(
            joint[i] @ np.interp(after_exposure[i], *table)
            for i, table in enumerate(terminal.tables)
        )
        results = []
        for j, probe in enumerate(inp["probes"]):
            means2, after = inp["model"].predict_from(s.observed, prediction, probe)
            p = inp["model"].protocol(probe)
            likelihood = predictive_cells(means2, p.noise, inp["partitions"][probe])
            production = pe.expand_probe(inp, s.observed, prediction, probe)
            np.testing.assert_allclose(
                likelihood, production.likelihood, rtol=0, atol=1e-14
            )
            h_a = p.seconds + inp["noncontact"]
            joint_cells = likelihood * b
            masses = joint_cells.sum(1)
            nonzero = masses > 0
            post = joint_cells[nonzero] / masses[nonzero, None]
            post_t = terminal_arrays(inp, after)
            leaf_u = post_t[-1] - rho * post_t[3]
            cell_utilities = post @ leaf_u.T
            winners = cell_utilities.argmax(1)
            selected = (post_t @ post.T)[:, winners, np.arange(len(winners))]
            ev = selected @ masses[nonzero]
            informed = masses[nonzero] @ cell_utilities.max(1)
            blind = (leaf_u @ b).max()
            info_value = informed - blind
            intervention = blind - utility[best]
            delta = informed - utility[best] - rho * h_a
            assert info_value >= -1e-13
            signed_parts = [
                ev[0] - stop[0],
                inp["cost"] * (stop[1] - ev[1]),
                inp["drop_cost"] * (stop[2] - ev[2]),
                -rho * (h_a + ev[3] - stop[3]),
            ]
            np.testing.assert_allclose(
                [
                    sum(signed_parts),
                    info_value + intervention - rho * h_a,
                    q[len(forces) + j] - utility[best],
                ],
                delta,
                rtol=0,
                atol=1e-13,
            )
            change = masses[nonzero] @ (winners != best)
            name = f"{probe.kind.name}:{probe.force:.2f}"
            prefix = f"{probe.kind.name}p{probe.force:.2f}".replace(".", "p")
            errors["predictive_cells"] = max(
                errors["predictive_cells"],
                float(
                    np.max(
                        np.abs(
                            masses[nonzero]
                            - json.loads(old[prefix + "_predictive_cell_probabilities"])
                        )
                    )
                ),
            )
            for field, val in {
                "continuation_advantage": delta,
                "preferred_force_change_probability": change,
                "continuation_reward": ev[4],
                "continuation_duration": ev[3],
                "continuation_gross": ev[0],
                "continuation_failed_probability": ev[1],
                "continuation_drop_probability": ev[2],
                "gross_improvement": signed_parts[0],
                "failed_savings": signed_parts[1],
                "drop_savings": signed_parts[2],
                "time_expenditure": -signed_parts[3],
            }.items():
                errors[field] = max(errors[field], abs(val - old[f"{prefix}_{field}"]))
            result = {
                "scenario_id": sid,
                "group": GROUPS[kind],
                "candidate": name,
                "selected": probe == second,
                "net": delta,
                "commercial": signed_parts[0],
                "failed": signed_parts[1],
                "drop": signed_parts[2],
                "time": signed_parts[3],
                "force_change": change,
                "information_value": info_value,
                "blind_intervention": intervention,
                "direct_probe_time": -rho * h_a,
                "s_before": utility[best],
                "s_blind": blind,
                "s_informed": informed,
            }
            results.append(result)
            cell_rows.extend(
                {"scenario_id": sid, "candidate": name, "cell": i, "probability": m}
                for i, m in enumerate(masses)
            )
        comparison = max(results, key=lambda row: row["net"])
        assert second is None or comparison["selected"]
        candidate_rows.extend(results)
        pk, pm = joint.sum(1), joint.sum(0)
        row = dict(
            scenario_id=sid,
            group=GROUPS[kind],
            displacement_mm=1000 * h["features"][0],
            traction_N=h["features"][1],
            entropy=entropy(b),
            stiffness_entropy=entropy(pk),
            friction_entropy=entropy(pm),
            expected_stiffness=pk @ inp["grid"].stiffness,
            expected_friction=pm @ inp["grid"].friction,
            expected_current_value=current,
            expected_incoming_damage=pk @ damage_by_k,
            expected_current_damage=np.sum(
                joint * (1 - (1 - damage_by_k[:, None]) * np.exp(-after_exposure))
            ),
            margin=utility[best] - utility[runner],
            stop_force_N=forces[best],
            true_stiffness=item.stiffness,
            true_friction=item.friction,
            true_incoming_damage=item.initial.damage,
            true_post_first_damage=plant_after.damage,
            archived_probe_damage=old.true_damage_after_initial_probe,
            best_candidate=comparison["candidate"],
            **{
                k: comparison[k]
                for k in (
                    "net",
                    "commercial",
                    "failed",
                    "drop",
                    "time",
                    "force_change",
                    "information_value",
                    "blind_intervention",
                    "direct_probe_time",
                )
            },
        )
        for field, archived_field in {
            "entropy": "posterior_joint_entropy_bits",
            "stiffness_entropy": "posterior_stiffness_entropy_bits",
            "friction_entropy": "posterior_friction_entropy_bits",
            "expected_stiffness": "posterior_expected_stiffness",
            "expected_friction": "posterior_expected_friction",
            "expected_current_value": "posterior_expected_current_commercial_value",
            "margin": "terminal_action_margin_transformed",
            "net": "maximum_continuation_advantage",
        }.items():
            errors[field] = max(errors[field], abs(row[field] - old[archived_field]))
        assert old.actual_second_probe_kind == kind
        np.testing.assert_allclose(
            [row["displacement_mm"], row["traction_N"]],
            [
                old.measured_compression_displacement_m * 1000,
                old.measured_traction_force_N,
            ],
            atol=1e-12,
            rtol=0,
        )
        state_rows.append(row)
    states = pd.DataFrame(state_rows)
    candidates = pd.DataFrame(candidate_rows)
    counts = dict(Counter(states.group))
    assert counts == {"Stop": 442, "Compression": 46, "Traction": 24}
    assert len(archived) == len(states) == states.scenario_id.nunique() == 512
    assert max(errors.values()) < 1e-11, errors
    states.to_csv(out / "stopping-workpieces.csv", index=False)
    candidates.to_csv(out / "stopping-candidates.csv", index=False)
    pd.DataFrame(cell_rows).to_csv(out / "prospective-cells.csv", index=False)
    pd.DataFrame(force_rows).to_csv(out / "terminal-actions.csv", index=False)
    continuing = states.group != "Stop"

    def auc(values):
        n = continuing.sum()
        return (rankdata(values)[continuing].sum() - n * (n + 1) / 2) / (
            n * (len(states) - n)
        )

    report = {
        "counts": counts,
        "rho": rho,
        "recalibrated_rho": calibrated,
        "calibration_residual": objective(rho),
        "realized_rate": sum(r["reward"] for r in policy["per_workpiece"])
        / sum(r["duration"] for r in policy["per_workpiece"]),
        "max_archive_errors": dict(errors),
        "descriptive_auc": {
            "entropy": auc(states.entropy),
            "negative_margin": auc(-states.margin),
        },
        "mislabeled_damage_rows": int(
            np.sum(
                np.abs(states.true_post_first_damage - states.archived_probe_damage)
                > 1e-13
            )
        ),
        "negative_displacement_rows": int((states.displacement_mm < 0).sum()),
        "min_information_value": candidates.information_value.min(),
    }
    (out / "stopping-verification.json").write_text(json.dumps(report, indent=2))


def audit_calibration(out):
    """Independently back up reward and time for the archived calibration bank."""
    data, inp = load(LEDGER)
    rho = data["policies"][4]["rho"]
    terminal = inp["terminal_model"]

    def choose(beliefs, observed, prediction, depth):
        vectors = terminal(prediction)
        reward = beliefs @ vectors.reward.T
        time = beliefs @ vectors.seconds.T
        if depth:
            exclusive = []
            for probe in inp["probes"]:
                means, successor = inp["model"].predict_from(
                    observed, prediction, probe
                )
                protocol = inp["model"].protocol(probe)
                likelihood = predictive_cells(
                    means, protocol.noise, inp["partitions"][probe]
                )
                n, h = likelihood.shape
                path_mass = (beliefs[:, None, :] * likelihood).reshape(-1, h)
                r, t = choose(path_mass, observed, successor, depth - 1)
                exclusive.append(
                    (
                        r.reshape(-1, n).sum(1),
                        t.reshape(-1, n).sum(1)
                        + beliefs.sum(1) * (protocol.seconds + inp["noncontact"]),
                    )
                )
            reward = np.column_stack([reward, *(x[0] for x in exclusive)])
            time = np.column_stack([time, *(x[1] for x in exclusive)])
        i = np.arange(len(beliefs))
        winner = (reward - rho * time).argmax(1)
        return reward[i, winner], time[i, winner]

    values = [
        choose(
            s.belief.probabilities.reshape(1, -1), s.observed, s.prediction, s.remaining
        )
        for s in pe.initial_states(inp)
    ]
    mean_reward, terminal_and_probe_time = np.asarray(values).mean(0).ravel()
    mean_cycle = terminal_and_probe_time + inp["overhead"]
    ratio = mean_reward / mean_cycle
    np.testing.assert_allclose(ratio, rho, rtol=0, atol=1e-12)
    (out / "calibration-ratio-check.json").write_text(
        json.dumps(
            {
                "n": len(values),
                "expected_reward": mean_reward,
                "expected_cycle_seconds": mean_cycle,
                "independently_aggregated_rate": ratio,
                "archived_rate": rho,
                "transformed_residual": mean_reward - rho * mean_cycle,
            },
            indent=2,
        )
        + "\n"
    )


def conditional_mean(prior, k):
    from scipy.integrate import quad

    low, high = prior.damage.low, prior.damage.high
    result, error = quad(lambda z: 1 - prior.conditional(k, z), low, high, epsabs=1e-11)
    assert error < 1e-8
    return low + result


def grids(out):
    principal = json.loads(LEDGER.read_text())
    rs = principal["policies"][4]["per_workpiece"]
    index = min(
        range(len(rs)), key=lambda j: abs(rs[j]["scenario"]["geometry"]["a"] - 0.03)
    )
    features = np.array([r["history"][0]["features"] for r in rs])
    # Include the empirical range with a small buffer on every side.
    minimum, maximum = features.min(0), features.max(0)
    x, y = [
        np.linspace(a - 0.05 * d, b + 0.05 * d, 101)
        for a, b, d in zip(minimum, maximum, maximum - minimum, strict=True)
    ]
    points = np.stack(np.meshgrid(x, y), -1).reshape(-1, 2)
    records = []
    for path in [
        LEDGER,
        *(
            Path("outputs/wb112/runs") / f"B1F25-t{t}" / LEDGER.name
            for t in ("05", "15", "30")
        ),
    ]:
        data, inp = load(path)
        policy = data["policies"][4]
        rho = policy["rho"]
        r = policy["per_workpiece"][index]
        assert r["scenario_id"] == rs[index]["scenario_id"]
        item = arrival(inp["prior"], inp["evaluation_bank"], index)
        s0 = pe.Information.initial(item.observe(), inp["budget"])
        first = next(
            p for p in inp["probes"] if p.kind.name == "TRACTION" and p.force == 0.2
        )
        assert all(
            (r["history"][0]["kind"], r["history"][0]["force"]) == ("TRACTION", 0.2)
            for r in policy["per_workpiece"]
        )
        means, prediction = inp["model"].predict(s0, first)
        protocol = inp["model"].protocol(first)
        factor = protocol.noise.factor
        z = (points[:, None, :] - means.reshape(-1, 2)) @ np.linalg.inv(factor).T
        log_joint = (
            protocol.noise.offset - (z * z).sum(2) / 2 + s0.belief.log_mass.ravel()
        )
        log_density = np.asarray(logsumexp(log_joint, axis=1))
        belief = np.exp(log_joint - log_density[:, None])
        branches = {
            probe: pe.expand_probe(inp, s0.observed, prediction, probe)
            for probe in inp["probes"]
        }
        terminal = inp["terminal_model"]
        vectors = {
            id(p): terminal(p)
            for p in (prediction, *(b.successors[0] for b in branches.values()))
        }

        def expand(_prediction, probe, branches=branches) -> Branch:
            return branches[probe]

        all_scores = np.vstack(
            [
                scores(
                    block,
                    prediction,
                    1,
                    rho,
                    lambda p, vectors=vectors: vectors[id(p)],
                    inp["probes"],
                    expand,
                )
                for block in np.array_split(belief, 24)
            ]
        )
        n = len(terminal.actions)
        winner = (all_scores >= all_scores.max(1)[:, None] - 1e-12).argmax(1)
        delta = all_scores[:, n:].max(1) - all_scores[:, :n].max(1)
        for j in np.linspace(0, len(points) - 1, 17, dtype=int):
            s = inp["model"].update(
                s0, first, Reading(tuple(points[j]), protocol.seconds)
            )
            action, q = pe.adaptive_policy(inp, rho).decide(s)
            np.testing.assert_allclose(
                s.belief.probabilities.ravel(), belief[j], rtol=0, atol=1e-13
            )
            np.testing.assert_allclose(q, all_scores[j], rtol=0, atol=1e-13)
            assert action == (*terminal.actions, *inp["probes"])[winner[j]]
        geometry = item.scenario.geometry
        records.append(
            pd.DataFrame(
                {
                    "displacement_mm": points[:, 0] * 1000,
                    "traction_N": points[:, 1],
                    "group": [
                        GROUPS["STOP" if j < n else inp["probes"][j - n].kind.name]
                        for j in winner
                    ],
                    "net": delta,
                    "relative_density": np.exp(log_density - log_density.max()),
                    "extra_seconds": inp["noncontact"],
                    "rho": rho,
                    "scenario_id": r["scenario_id"],
                    "geometry_a_m": geometry.a,
                    "geometry_b_m": geometry.b,
                    "geometry_c_m": geometry.c,
                    "mass_kg": geometry.mass,
                }
            )
        )
    pd.concat(records, ignore_index=True).to_csv(out / "stopping-grid.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", choices=("replay", "grids", "calibration"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.only in (None, "replay"):
        replay(args.output)
    if args.only in (None, "grids"):
        grids(args.output)
    if args.only in (None, "calibration"):
        audit_calibration(args.output)


if __name__ == "__main__":
    main()
