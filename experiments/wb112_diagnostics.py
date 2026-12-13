"""Workpiece-level replay and Figure S1 diagnostics for the archived B1F25 campaign.

This module uses existing controller and replay machinery.  It does not run
MuJoCo trials or submit SCC work.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.integrate import quad
from scipy.special import entr

import production_experiment as pe
from adaptive_grasping.controller import posteriors
from adaptive_grasping.reduced import Reading


ROOT = Path("outputs/wb112-diagnostics")
PRINCIPAL = Path("outputs/wb111/main/B1F25/production-experiment.json")


def entropy(probability: np.ndarray) -> float:
    positive = probability[probability > 0]
    return float(entr(positive).sum() / math.log(2))


def marginal_stats(belief: np.ndarray, cfg: dict):
    joint = belief.reshape(len(cfg["grid"]["stiffness"]), len(cfg["grid"]["friction"]))
    ks = np.asarray(cfg["grid"]["stiffness"], dtype=float)
    mus = np.asarray(cfg["grid"]["friction"], dtype=float)
    pk = joint.sum(axis=1)
    pm = joint.sum(axis=0)
    ek = float(pk @ ks)
    em = float(pm @ mus)
    return {
        "posterior_joint_entropy_bits": entropy(belief),
        "posterior_stiffness_entropy_bits": entropy(pk),
        "posterior_friction_entropy_bits": entropy(pm),
        "posterior_expected_stiffness": ek,
        "posterior_expected_friction": em,
        "posterior_stiffness_sd": math.sqrt(max(0.0, pk @ (ks - ek) ** 2)),
        "posterior_friction_sd": math.sqrt(max(0.0, pm @ (mus - em) ** 2)),
    }


def conditional_damage(prior, stiffness, posterior, exposure):
    """Integrate D0 and D_current without evaluating commercial value at mean damage."""
    probability = {}
    incoming_mean = 0.0
    current_mean = 0.0
    for k_index, k in enumerate(stiffness):
        k_mass = float(posterior[k_index, :].sum())
        if k_mass == 0:
            continue

        def cdf(z):
            return prior.conditional(k, z)

        incoming_mean += k_mass * quad(lambda z: 1 - cdf(z), 0.0, 1.0,
                                        epsabs=1e-10, epsrel=1e-10, limit=200)[0]

        for j, a in enumerate(exposure[k_index]):
            mass = float(posterior[k_index, j])
            if mass == 0:
                continue
            # D_current = 1 - (1-D0)*exp(-A)
            current_mean += mass * quad(
                lambda z, aa=a: 1 - (1 - z) * math.exp(-aa),
                0.0, 1.0, epsabs=1e-10, epsrel=1e-10, limit=200
            )[0] if False else mass * 0.0

    # Conditional incoming mean is stiffness-dependent; current mean requires
    # the conditional CDF, not a quadrature over the beta marginal.
    current_mean = 0.0
    grade_probability = [0.0, 0.0, 0.0, 0.0]
    tiers = conditional_damage.tiers
    for k_index, k in enumerate(stiffness):
        k_mass = float(posterior[k_index, :].sum())
        if k_mass == 0:
            continue
        for j, a in enumerate(exposure[k_index]):
            mass = float(posterior[k_index, j])
            if mass == 0:
                continue
            # Exact CDF for incoming is known; integrate expected current damage.
            def incoming_cdf(z):
                return prior.conditional(k, z)
            def current_cdf(z):
                if z <= 0:
                    return 0.0
                d0 = 1 - (1 - z) * math.exp(-a)
                return incoming_cdf(d0)
            current_mean += mass * quad(
                lambda z: 1 - conditional_damage.current_cdf(k, z, a),
                0.0, 1.0, epsabs=1e-10, epsrel=1e-10, limit=200
            )[0]
            thresholds = (tiers.d1, tiers.d2, tiers.d3)
            crossing = [
                prior.conditional(k, 1 - (1 - d) * math.exp(a))
                for d in thresholds
            ]
            grade_probability[0] += mass * crossing[0]
            grade_probability[1] += mass * (crossing[1] - crossing[0])
            grade_probability[2] += mass * (crossing[2] - crossing[1])
            grade_probability[3] += mass * (1 - crossing[2])
    return incoming_mean, current_mean, grade_probability


def damage_diagnostics(prior, tiers, posterior, prediction, mechanics):
    stiffness = np.asarray(prior.grid.stiffness, dtype=float)
    exposure = prediction.exposure(mechanics)
    cache = {}

    def conditional(k, z):
        key = (float(k), round(float(z), 12))
        if key not in cache:
            cache[key] = prior.conditional(k, key[1])
        return cache[key]

    # Gauss-Legendre quadrature over the conditional incoming marginal.
    nodes, weights = np.polynomial.legendre.leggauss(32)
    nodes = (nodes + 1) / 2
    weights = weights / 2
    incoming_by_k = {}
    for i, k in enumerate(stiffness):
        k_mass = float(posterior[i, :].sum())
        if k_mass == 0:
            continue
        incoming_by_k[k] = float(
            sum(w * (1 - conditional(k, z)) for z, w in zip(nodes, weights, strict=True))
        )

    incoming = 0.0
    current = 0.0
    grades = [0.0, 0.0, 0.0, 0.0]
    for i, k in enumerate(stiffness):
        k_mass = float(posterior[i, :].sum())
        if k_mass == 0:
            continue
        incoming += k_mass * incoming_by_k[k]
        for j, a in enumerate(exposure[i]):
            mass = float(posterior[i, j])
            if mass == 0:
                continue
            incoming_k = incoming_by_k[k]
            current += mass * (
                1 - (1 - incoming_k) * math.exp(-a)
            )
            c0 = conditional(k, 1 - (1 - tiers.d1) * math.exp(a))
            c1 = conditional(k, 1 - (1 - tiers.d2) * math.exp(a))
            c2 = conditional(k, 1 - (1 - tiers.d3) * math.exp(a))
            grades[0] += mass * c0
            grades[1] += mass * (c1 - c0)
            grades[2] += mass * (c2 - c1)
            grades[3] += mass * (1 - c2)
    return incoming, current, grades


def terminal_diagnostics(terminal, prediction, belief, rho):
    vectors = terminal(prediction)
    flat_belief = np.asarray(belief).ravel()
    reward = flat_belief @ vectors.reward.T
    seconds = flat_belief @ vectors.seconds.T
    utility = reward - rho * seconds
    ranking = np.argsort(-utility, kind="stable")
    b = belief.ravel()
    exposure = prediction.exposure(terminal.pricing.parameters)
    gross = np.zeros(len(terminal.actions))
    failed = np.zeros(len(terminal.actions))
    drop = np.zeros(len(terminal.actions))
    for gi, action in enumerate(terminal.actions):
        for hi, rows in enumerate(terminal.rows[gi]):
            mass = b[hi]
            if mass == 0:
                continue
            k_index = hi // len(terminal.prior.grid.friction)
            k = terminal.prior.grid.stiffness[k_index]
            table = terminal.tables[k_index]
            g = 0.0
            for record in rows:
                inc = (
                    terminal.pricing.parameters.beta * record.incremental_normal_exposure
                    + terminal.pricing.parameters.eta * record.incremental_abrasion_exposure
                )
                damage_exposure = float(exposure.ravel()[hi]) + inc
                value = np.interp(damage_exposure, table[0], table[1])
                if record.outcome.name == "DROP":
                    value = terminal.pricing.tiers.value(1.0)
                g += value / len(rows)
            gross[gi] += mass * g
            total = len(rows)
            failed[gi] += mass * sum(r.outcome.name == "FAILED" for r in rows) / total
            drop[gi] += mass * sum(r.outcome.name == "DROP" for r in rows) / total
    return {
        "reward": reward,
        "duration": seconds,
        "utility": utility,
        "gross": gross,
        "failed": failed,
        "drop": drop,
        "ranking": ranking,
        "actions": [float(a.force) for a in terminal.actions],
    }


def public_value(terminal, prediction, belief):
    exposure = prediction.exposure(terminal.pricing.parameters)
    value = 0.0
    flat = belief.ravel()
    for hi, mass in enumerate(flat):
        k_index = hi // len(terminal.prior.grid.friction)
        table = terminal.tables[k_index]
        value += mass * float(np.interp(exposure.ravel()[hi], table[0], table[1]))
    return value


def probe_row(inputs, state, probe, rho):
    terminal = inputs["terminal_model"]
    node = pe.expand_probe(inputs, state.observed, state.prediction, probe)
    belief = state.belief.probabilities.ravel()
    indexes, masses, posts = posteriors(belief, node.likelihood)

    expected_entropy = 0.0
    continuation_reward = 0.0
    continuation_duration = 0.0
    continuation_gross = 0.0
    continuation_failed = 0.0
    continuation_drop = 0.0
    change_probability = 0.0
    current_terminal = terminal_diagnostics(
        terminal, state.prediction, state.belief.probabilities, rho
    )
    stop_action = int(current_terminal["ranking"][0])
    successor_value = 0.0
    for cell_index, mass, posterior in zip(indexes, masses, posts, strict=True):
        posterior_belief = posterior.reshape(
            len(terminal.prior.grid.stiffness),
            len(terminal.prior.grid.friction),
        )
        expected_entropy += mass * entropy(posterior)
        child = terminal_diagnostics(
            terminal, node.successors[0], posterior_belief, rho
        )
        preferred = int(child["ranking"][0])
        continuation_reward += mass * child["reward"][preferred]
        continuation_duration += mass * child["duration"][preferred]
        continuation_gross += mass * child["gross"][preferred]
        continuation_failed += mass * child["failed"][preferred]
        continuation_drop += mass * child["drop"][preferred]
        change_probability += mass * (preferred != stop_action)
        successor_value += mass * public_value(
            terminal, node.successors[0], posterior_belief
        )

    joint_entropy = entropy(belief)
    stop_reward = float(current_terminal["reward"][stop_action])
    stop_gross = float(current_terminal["gross"][stop_action])
    stop_duration = float(current_terminal["duration"][stop_action])
    stop_failed = float(current_terminal["failed"][stop_action])
    stop_drop = float(current_terminal["drop"][stop_action])
    stop_utility = stop_reward - rho * stop_duration
    continuation_utility = continuation_reward - rho * (
        node.seconds + continuation_duration
    )
    gross_improvement = continuation_gross - stop_gross
    failed_savings = (
        stop_failed - continuation_failed
    ) * inputs["cost"]
    drop_savings = (
        stop_drop - continuation_drop
    ) * inputs.get("drop_cost", 0.0)
    time_expenditure = rho * (
        node.seconds + continuation_duration - stop_duration
    )
    delta = (
        continuation_reward - stop_reward
    ) - rho * (
        node.seconds + continuation_duration - stop_duration
    )
    return {
        "probe_kind": probe.kind.name,
        "probe_force": float(probe.force),
        "predictive_cell_probabilities": [float(x) for x in masses],
        "expected_posterior_entropy_bits": expected_entropy,
        "mechanical_information_gain_bits": joint_entropy - expected_entropy,
        "incremental_exposure": float(
            np.sum(
                state.belief.probabilities
                * (
                    node.successors[0].exposure(inputs["mechanics"])
                    - state.prediction.exposure(inputs["mechanics"])
                )
            )
        ),
        "expected_commercial_loss": (
            public_value(terminal, state.prediction, state.belief.probabilities)
            - successor_value
        ),
        "continuation_reward": continuation_reward,
        "continuation_duration": continuation_duration,
        "continuation_gross": continuation_gross,
        "continuation_failed_probability": continuation_failed,
        "continuation_drop_probability": continuation_drop,
        "probe_duration": float(node.seconds),
        "transformed_continuation_value": continuation_utility,
        "continuation_advantage": continuation_utility - stop_utility,
        "preferred_force_change_probability": change_probability,
        "gross_improvement": gross_improvement,
        "failed_savings": failed_savings,
        "drop_savings": drop_savings,
        "time_expenditure": time_expenditure,
        "decomposition_delta": (
            gross_improvement + failed_savings + drop_savings - time_expenditure
        ),
    }


def replay(cfg_path=Path("configs/nominal.json"), ledger_path=PRINCIPAL):
    data = json.loads(ledger_path.read_text())
    cfg = data["config"]
    cfg_path = Path(cfg_path)
    if cfg_path.exists():
        archived_cfg = json.loads(cfg_path.read_text())
        if archived_cfg.get("label") == cfg.get("label"):
            cfg = archived_cfg
    inputs = pe.build_inputs(cfg, Path(cfg["transport_artifact"]))
    policy = data["policies"][4]
    rho = float(policy["rho"])
    terminal = inputs["terminal_model"]
    rows = []

    for record in policy["per_workpiece"]:
        env = pe.Station(
            inputs["prior"],
            inputs["evaluation_bank"],
            len(rows),
            inputs["model"],
            inputs["tiers"],
            inputs["cost"],
            inputs["overhead"],
            inputs["budget"],
            transport=inputs["transport"],
            noncontact=inputs["noncontact"],
            drop_cost=inputs.get("drop_cost", 0.0),
        )
        state = pe.Information.initial(env.observe(), env.budget)
        initial_history = record["history"][0]
        kind = pe.ProbeKind[initial_history["kind"]]
        probe = next(p for p in inputs["probes"] if p.kind is kind and p.force == initial_history["force"])
        reading = Reading(
            tuple(initial_history["features"]),
            inputs["model"].protocol(probe).seconds,
        )
        state = inputs["model"].update(state, probe, reading)

        belief = state.belief.probabilities
        stats = marginal_stats(belief, cfg)
        incoming_damage, current_damage, grades = damage_diagnostics(
            inputs["prior"], inputs["tiers"], belief, state.prediction, inputs["mechanics"]
        )
        terminal_values = terminal_diagnostics(
            terminal, state.prediction, belief, rho
        )
        stop_action = int(terminal_values["ranking"][0])
        second_action = int(terminal_values["ranking"][1])
        stop_value = float(terminal_values["utility"][stop_action])

        candidates = [
            probe_row(inputs, state, candidate, rho)
            for candidate in inputs["probes"]
        ]
        best = max(candidates, key=lambda x: x["continuation_advantage"])

        actual_history = record["history"]
        second_kind = "STOP"
        second_force = ""
        if record["probe_count"] > 1:
            second = actual_history[1]
            second_kind = second["kind"]
            second_force = second["force"]

        force_names = [("NORMAL", 0.35), ("NORMAL", 0.70),
                       ("TRACTION", 0.20), ("TRACTION", 0.35)]
        compression = float(initial_history["features"][0])
        traction = (
            float(initial_history["features"][1])
            if initial_history["kind"] == "TRACTION"
            else ""
        )
        scenario = record["scenario"]
        geometry = scenario["geometry"]
        row = {
            "scenario_id": record["scenario_id"],
            "true_stiffness": record["audit_truth"][0],
            "true_friction": record["audit_truth"][1],
            "true_incoming_damage": record["incoming_damage"],
            "true_damage_after_initial_probe": record["probe_damage"],
            "geometry_a_m": geometry["a"],
            "geometry_b_m": geometry["b"],
            "geometry_c_m": geometry["c"],
            "mass_kg": geometry["mass"],
            "measured_compression_displacement_m": compression,
            "measured_traction_force_N": traction,
            "posterior_expected_incoming_damage": incoming_damage,
            "posterior_expected_current_damage": current_damage,
            "posterior_expected_current_commercial_value": public_value(
                terminal, state.prediction, belief
            ),
            "posterior_grade_I_probability": grades[0],
            "posterior_grade_II_probability": grades[1],
            "posterior_grade_III_probability": grades[2],
            "posterior_grade_IV_probability": grades[3],
            "actual_decision": "CONTINUE" if record["probe_count"] > 1 else "STOP",
            "actual_second_probe_kind": second_kind,
            "actual_second_probe_force": second_force,
            "best_immediate_terminal_action_N_per_jaw": terminal_values["actions"][stop_action],
            "second_best_terminal_action_N_per_jaw": terminal_values["actions"][second_action],
            "terminal_action_margin_transformed": (
                terminal_values["utility"][stop_action]
                - terminal_values["utility"][second_action]
            ),
            "best_immediate_terminal_value": stop_value,
            "best_second_probe_candidate": (
                f"{best['probe_kind']}:{best['probe_force']:.2f}"
            ),
            "maximum_continuation_advantage": best["continuation_advantage"],
            **stats,
        }
        for gi, force in enumerate(terminal_values["actions"]):
            suffix = f"_F{force:.2f}".replace(".", "p")
            row[f"terminal_gross_value{suffix}"] = terminal_values["gross"][gi]
            row[f"terminal_net_reward{suffix}"] = terminal_values["reward"][gi]
            row[f"terminal_duration_s{suffix}"] = terminal_values["duration"][gi]
            row[f"terminal_success_probability{suffix}"] = (
                1 - terminal_values["failed"][gi] - terminal_values["drop"][gi]
            )
            row[f"terminal_failed_pickup_probability{suffix}"] = terminal_values["failed"][gi]
            row[f"terminal_drop_probability{suffix}"] = terminal_values["drop"][gi]
            row[f"terminal_transformed_value{suffix}"] = terminal_values["utility"][gi]
        for candidate in candidates:
            key = f"{candidate['probe_kind']}p{candidate['probe_force']:.2f}".replace(".", "p")
            for name in (
                "predictive_cell_probabilities",
                "expected_posterior_entropy_bits",
                "mechanical_information_gain_bits",
                "incremental_exposure",
                "expected_commercial_loss",
                "continuation_reward",
                "continuation_duration",
                "continuation_gross",
                "continuation_failed_probability",
                "continuation_drop_probability",
                "probe_duration",
                "transformed_continuation_value",
                "continuation_advantage",
                "preferred_force_change_probability",
                "gross_improvement",
                "failed_savings",
                "drop_savings",
                "time_expenditure",
                "decomposition_delta",
            ):
                value = candidate[name]
                if isinstance(value, list):
                    value = json.dumps(value)
                row[f"{key}_{name}"] = value
        rows.append(row)

    frame = pd.DataFrame(rows)
    assert len(frame) == 512
    assert frame.scenario_id.nunique() == 512
    assert Counter(frame.actual_decision) == {"STOP": 442, "CONTINUE": 70}
    assert Counter(frame.actual_second_probe_kind) == {"STOP": 442, "NORMAL": 46, "TRACTION": 24}

    ROOT.mkdir(parents=True, exist_ok=True)
    csv_path = ROOT / "b1f25-workpiece-diagnostics.csv"
    frame.to_csv(csv_path, index=False)
    summary = frame.groupby("actual_decision").agg(
        workpieces=("scenario_id", "count"),
        joint_entropy_mean=("posterior_joint_entropy_bits", "mean"),
        stiffness_entropy_mean=("posterior_stiffness_entropy_bits", "mean"),
        friction_entropy_mean=("posterior_friction_entropy_bits", "mean"),
        terminal_margin_mean=("terminal_action_margin_transformed", "mean"),
        max_continuation_advantage_mean=("maximum_continuation_advantage", "mean"),
    ).reset_index()
    summary.to_csv(ROOT / "stop-versus-continue-summary.csv", index=False)
    continuation = frame[frame.actual_decision == "CONTINUE"]
    modality = continuation.groupby("actual_second_probe_kind").agg(
        workpieces=("scenario_id", "count"),
        joint_entropy_mean=("posterior_joint_entropy_bits", "mean"),
        stiffness_entropy_mean=("posterior_stiffness_entropy_bits", "mean"),
        friction_entropy_mean=("posterior_friction_entropy_bits", "mean"),
        terminal_margin_mean=("terminal_action_margin_transformed", "mean"),
        maximum_continuation_advantage_mean=("maximum_continuation_advantage", "mean"),
    ).reset_index()
    modality.to_csv(ROOT / "compression-versus-traction-summary.csv", index=False)

    decomposition = {
        "workpieces": 512,
        "stop_workpieces": int((frame.actual_decision == "STOP").sum()),
        "continue_workpieces": int((frame.actual_decision == "CONTINUE").sum()),
        "normal_continuations": int((frame.actual_second_probe_kind == "NORMAL").sum()),
        "traction_continuations": int((frame.actual_second_probe_kind == "TRACTION").sum()),
        "mean_joint_entropy_stopped": float(frame.loc[
            frame.actual_decision == "STOP", "posterior_joint_entropy_bits"
        ].mean()),
        "mean_joint_entropy_continued": float(frame.loc[
            frame.actual_decision == "CONTINUE", "posterior_joint_entropy_bits"
        ].mean()),
        "mean_terminal_margin_stopped": float(frame.loc[
            frame.actual_decision == "STOP", "terminal_action_margin_transformed"
        ].mean()),
        "mean_terminal_margin_continued": float(frame.loc[
            frame.actual_decision == "CONTINUE", "terminal_action_margin_transformed"
        ].mean()),
        "maximum_continuation_advantage_mean": float(
            frame.maximum_continuation_advantage.mean()
        ),
    }
    (ROOT / "verification-summary.json").write_text(
        json.dumps(decomposition, indent=2)
    )

    figures = ROOT / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.2, 5.2), layout="constrained")
    ax.scatter(
        frame.loc[frame.actual_decision == "STOP", "measured_compression_displacement_m"] * 1000,
        frame.loc[frame.actual_decision == "STOP", "measured_traction_force_N"],
        s=18, color="#7f8c8d", alpha=0.7, label="Immediate grasp", edgecolors="none",
    )
    normal = frame.actual_second_probe_kind == "NORMAL"
    traction = frame.actual_second_probe_kind == "TRACTION"
    ax.scatter(
        frame.loc[normal, "measured_compression_displacement_m"] * 1000,
        frame.loc[normal, "measured_traction_force_N"],
        s=24, color="#1f77b4", marker="o", label="Second normal probe",
    )
    ax.scatter(
        frame.loc[traction, "measured_compression_displacement_m"] * 1000,
        frame.loc[traction, "measured_traction_force_N"],
        s=24, color="#d62728", marker="^", label="Second traction probe",
    )
    ax.set_xlabel("Measured compression displacement after initial traction probe (mm)")
    ax.set_ylabel("Measured traction force (N)")
    ax.legend()
    ax.grid(alpha=0.18)
    source = ROOT / "figure-S1-observed-stopping-decisions.csv"
    frame[[
        "scenario_id",
        "measured_compression_displacement_m",
        "measured_traction_force_N",
        "actual_decision",
        "actual_second_probe_kind",
        "actual_second_probe_force",
    ]].to_csv(source, index=False)
    for suffix in ("pdf", "png"):
        fig.savefig(figures / f"figure-S1-observed-stopping-decisions.{suffix}", dpi=300)
    plt.close(fig)

    return {
        "csv": str(csv_path.resolve()),
        "summary": str((ROOT / "stop-versus-continue-summary.csv").resolve()),
        "source": str(source.resolve()),
        "figures": str(figures.resolve()),
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
