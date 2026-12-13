"""Configuration-driven production economic experiment runner.

No physical MuJoCo characterization or synthetic production defaults are used.
This runner requires an externally supplied, explicitly named nominal config.
"""

import argparse
import json
import math
import time
from dataclasses import asdict
from functools import cache
from pathlib import Path

from adaptive_grasping.characterization import Grid
from adaptive_grasping.controller import (
    Branch,
    Controller,
    TerminalModel,
    cells,
    population_fractional_rate,
    scores,
)
from adaptive_grasping.decision import Grasp, Pricing
from adaptive_grasping.incoming import DamageMarginal, Prior, Tiers, arrival
from adaptive_grasping.information import Information, Probe, ProbeKind
from adaptive_grasping.mechanics import ConstitutiveParameters
from adaptive_grasping.reduced import Gaussian, Model, Protocol, Station
from adaptive_grasping.scenarios import BankSpec, Population, identity
from adaptive_grasping.transport import Transport

REQUIRED = (
    "transport_artifact",
    "transport_digest",
    "population",
    "grid",
    "prior",
    "mechanics",
    "normal",
    "traction",
    "tiers",
    "cost",
    "overhead",
    "budget",
    "depth",
    "intervals",
    "observation_partitions",
    "probe_forces",
    "grasp_forces",
    "diversion_duration",
    "calibration",
    "evaluation",
    "policies",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def require_keys(obj, keys, label):
    require(isinstance(obj, dict), f"{label} must be an object")
    missing = [key for key in keys if key not in obj]
    require(not missing, f"{label} missing required keys: {missing}")
    for key in keys:
        require(obj[key] is not None, f"{label}.{key} is required")


def finite_positive(value, label):
    require(
        isinstance(value, (int, float))
        and math.isfinite(float(value))
        and float(value) > 0,
        f"{label} must be finite and positive",
    )
    return float(value)


def finite_nonnegative(value, label):
    require(
        isinstance(value, (int, float))
        and math.isfinite(float(value))
        and float(value) >= 0,
        f"{label} must be finite and nonnegative",
    )
    return float(value)


def protocol(spec, label):
    require_keys(
        spec,
        ("hold", "recovery", "relative_slide", "covariance", "approach"),
        label,
    )
    return Protocol(
        float(spec["hold"]),
        float(spec["recovery"]),
        float(spec["relative_slide"]),
        Gaussian(tuple(tuple(row) for row in spec["covariance"])),
        float(spec.get("approach", 0)),
    )


def load_config(path):
    cfg = json.loads(path.read_text())
    require_keys(cfg, REQUIRED, "production experiment")
    require(cfg["transport_artifact"], "transport_artifact is required")
    require(cfg["transport_digest"], "transport_digest is required")
    require(cfg["policies"], "policies is required")
    for label in ("calibration", "evaluation"):
        require_keys(
            cfg[label],
            ("seed", "count", "synthetic"),
            f"{label} scenario collection",
        )
        require(
            type(cfg[label]["count"]) is int
            and cfg[label]["count"] > 0
            and type(cfg[label]["seed"]) is int,
            "Invalid bank count or seed",
        )
        require(
            cfg[label]["synthetic"] is False,
            f"{label} scenario collection must be non-synthetic",
        )
    require(
        cfg["calibration"]["seed"] != cfg["evaluation"]["seed"],
        "Calibration and evaluation seeds must be distinct",
    )
    return cfg


def build_inputs(cfg, artifact_path):
    nonnegative_time = float(cfg.get("noncontact", 0))
    require(0 <= nonnegative_time < math.inf, "Invalid noncontact")
    grid = Grid(**cfg["grid"])
    population = Population.parse(cfg["population"])

    prior_cfg = cfg["prior"]
    require_keys(prior_cfg, ("joint", "damage", "r"), "prior")
    prior = Prior(
        grid,
        tuple(tuple(row) for row in prior_cfg["joint"]),
        DamageMarginal(**prior_cfg["damage"]),
        float(prior_cfg["r"]),
    )
    mechanics = ConstitutiveParameters(**cfg["mechanics"])
    tiers = Tiers(**cfg["tiers"])

    art = json.loads(artifact_path.read_text())
    require(
        art["schema"] == "population-joint-v1-r1",
        "Production runner requires population-joint-v1-r1",
    )
    require(
        art["source"] == "production" and art["synthetic"] is False,
        "Transport artifact must be production and non-synthetic",
    )
    external_digest = cfg["transport_digest"]
    require(
        external_digest
        == "11a66aca50ba8612449a4f4df86a4a4bb6d34102a7628b2fd6af98166fbaafa4",
        "WB1.9 requires approved WB1.8b transport",
    )
    require(
        identity(art) == external_digest,
        "Transport artifact does not match the externally pinned digest",
    )

    transport = Transport(
        art,
        grid,
        population,
        source="production",
        expected_digest=external_digest,
    )
    require(
        transport.source == "production", "Loaded transport evidence is not production"
    )

    cost = finite_nonnegative(cfg["cost"], "cost")
    overhead = finite_positive(cfg["overhead"], "overhead")
    diversion_duration = finite_positive(
        cfg["diversion_duration"], "diversion_duration"
    )
    budget = cfg["budget"]
    depth = cfg["depth"]
    intervals = cfg["intervals"]
    require(type(budget) is int and budget >= 0, "budget must be nonnegative integer")
    require(
        type(depth) is int and 0 <= depth <= budget,
        "depth must be within the probe budget",
    )
    require(
        type(intervals) is int and intervals > 0, "intervals must be positive integer"
    )

    model = Model(
        mechanics,
        protocol(cfg["normal"], "normal protocol"),
        protocol(cfg["traction"], "traction protocol"),
    )
    choices = []
    for kind, allowed in [
        (ProbeKind.NORMAL, (0.35, 0.70)),
        (ProbeKind.TRACTION, (0.20, 0.35)),
    ]:
        forces = cfg["probe_forces"][kind.name.lower()]
        for force in forces if isinstance(forces, list) else [forces]:
            require(force in allowed, "Probe force outside approved set")
            choices.append(Probe(kind, float(force)))
    probes = tuple(choices)
    require(
        len(set(probes)) == len(probes) and len({p.kind for p in probes}) == 2,
        "Invalid probe set",
    )
    require(
        diversion_duration == art["routes"]["reset"] + art["routes"]["diversion"],
        "Inconsistent diversion time",
    )
    grasp_forces = tuple(
        finite_positive(force, "grasp force") for force in cfg["grasp_forces"]
    )
    require(
        len(grasp_forces) == len(grid.force),
        "grasp_forces must cover the configured transport force axis",
    )
    require(
        tuple(grasp_forces) == tuple(grid.force),
        "grasp_forces must exactly match the transport force axis",
    )

    partition_cfg = cfg["observation_partitions"]
    require_keys(partition_cfg, ("normal", "traction"), "observation_partitions")
    partitions = {
        p: tuple(tuple(cut) for cut in partition_cfg[p.kind.name.lower()])
        for p in probes
    }

    calibration_cfg = cfg["calibration"]
    evaluation_cfg = cfg["evaluation"]
    calibration_bank = BankSpec(
        population,
        "calibration",
        int(calibration_cfg["seed"]),
        int(calibration_cfg["count"]),
        False,
    )
    evaluation_bank = BankSpec(
        population,
        "evaluation",
        int(evaluation_cfg["seed"]),
        int(evaluation_cfg["count"]),
        False,
    )
    require(
        calibration_bank.namespace != evaluation_bank.namespace,
        "Calibration and evaluation namespaces must differ",
    )
    for index in range(evaluation_bank.count):
        require(
            transport.accepts(evaluation_bank.sample(index).geometry),
            f"Evaluation scenario {index} outside production population support",
        )

    terminal = TerminalModel(
        prior,
        Pricing(mechanics, tiers, cost, drop_cost=cfg.get("drop_cost", 0.0)),
        transport,
        diversion_duration,
        intervals,
        cfg.get("grasp_required", False),
    )

    return {
        "grid": grid,
        "population": population,
        "prior": prior,
        "mechanics": mechanics,
        "tiers": tiers,
        "cost": cost,
        "overhead": overhead,
        "diversion_duration": diversion_duration,
        "budget": budget,
        "depth": depth,
        "intervals": intervals,
        "model": model,
        "probes": probes,
        "grasp_forces": grasp_forces,
        "partitions": partitions,
        "transport": transport,
        "calibration_bank": calibration_bank,
        "evaluation_bank": evaluation_bank,
        "drop_cost": cfg.get("drop_cost", 0.0),
        "noncontact": nonnegative_time,
        "terminal_model": terminal,
    }


def terminal_only_policy(inputs, rho):
    terminal = inputs["terminal_model"]
    return Controller(
        inputs["model"],
        terminal,
        (),
        {},
        0,
        rho,
    )


def adaptive_policy(inputs, rho):
    return Controller(
        inputs["model"],
        inputs["terminal_model"],
        inputs["probes"],
        inputs["partitions"],
        inputs["depth"],
        rho,
        inputs.get("noncontact", 0),
    )


def initial_states(inputs):
    states = []
    bank = inputs["calibration_bank"]
    for index in range(bank.count):
        observation = arrival(inputs["prior"], bank, index).observe()
        states.append(Information.initial(observation, inputs["budget"]))
    return states


def expand_probe(inputs, observed, prediction, probe):
    model = inputs["model"]
    means, nxt = model.predict_from(observed, prediction, probe)
    protocol = model.protocol(probe)
    return Branch(
        cells(means, protocol.noise, inputs["partitions"][probe]),
        protocol.seconds + inputs.get("noncontact", 0),
        (nxt,),
    )


def adaptive_value(inputs, state):
    # Cache only this geometry's action prefixes, independent of rho and reading.
    @cache
    def prediction(path):
        if not path:
            return state.prediction
        return step(path[:-1], path[-1]).successors[0]

    @cache
    def step(path, probe):
        return expand_probe(inputs, state.observed, prediction(path), probe)

    @cache
    def leaf(path):
        return inputs["terminal_model"](prediction(path))

    def branch(path, probe):
        node = step(path, probe)
        return Branch(node.likelihood, node.seconds, (path + (probe,),))

    def value(rho):
        return float(
            scores(
                state.belief.probabilities.reshape(1, -1),
                (),
                min(inputs["depth"], state.remaining),
                rho,
                leaf,
                inputs["probes"],
                branch,
            ).max()
        )

    return value


def solve_adaptive_rate(inputs, states):
    return population_fractional_rate(
        [(1 / len(states), adaptive_value(inputs, s)) for s in states],
        inputs["overhead"],
    )


def solve_terminal_rate(inputs, states):
    return solve_fixed_rate(inputs, states, ())


def solve_fixed_rate(inputs, states, sequence):
    return population_fractional_rate(
        [(1 / len(states), apply_fixed_sequence(inputs, s, sequence)) for s in states],
        inputs["overhead"],
    )


def apply_fixed_sequence(inputs, state, sequence):
    """Compile unnormalized posterior rows for every mandatory observation path."""
    require(len(sequence) <= state.remaining, "Sequence exceeds budget")
    prediction = state.prediction
    weights = state.belief.probabilities.reshape(1, -1)
    durations = []
    for probe in sequence:
        require(probe in inputs["probes"], "Unconfigured mandatory probe")
        step = expand_probe(inputs, state.observed, prediction, probe)
        prediction = step.successors[0]
        weights = (weights[:, None, :] * step.likelihood).reshape(-1, weights.shape[1])
        weights = weights[weights.sum(1) > 0]
        durations.append(step.seconds)
    require(abs(weights.sum() - 1) <= 1e-12, "Lost observation mass")
    vectors = inputs["terminal_model"](prediction)
    rewards = weights @ vectors.reward.T
    seconds = weights @ vectors.seconds.T
    spent = math.fsum(durations)

    def value(rho):
        return float((rewards - rho * seconds).max(axis=1).sum()) - rho * spent

    return value


def execute_policy(env, policy, family, fixed_actions=()):
    state = Information.initial(env.observe(), env.budget)
    actions = []
    if family == "terminal":
        action = policy.decide(state)[0]
    elif family == "fixed":
        for action in fixed_actions:
            if state.remaining == 0:
                raise ValueError("Exhausted mandatory sequence")
            state = policy.model.update(state, action, env.probe(action))
            actions.append(action)
        action = policy.decide(state)[0]
    else:
        from adaptive_grasping.controller import execute

        cycle, actions, _ = execute(env, policy)
        return cycle, actions

    if isinstance(action, Probe):
        raise TypeError("Terminal and fixed policies must select a terminal action")
    if isinstance(action, Grasp):
        actions.append(action)
        cycle = env.grasp(action)
    else:
        actions.append(action)
        cycle = env.divert(float(policy.terminal.seconds[0, 0]))
    return cycle, actions


def run(cfg_path, output):
    started = time.perf_counter()
    cfg = load_config(cfg_path)
    artifact_path = Path(cfg["transport_artifact"])
    require(artifact_path.exists(), "Transport artifact path does not exist")
    inputs = build_inputs(cfg, artifact_path)
    states = initial_states(inputs)
    calibration_states = states

    t0 = time.perf_counter()
    rho_terminal, terminal_residual = solve_terminal_rate(inputs, states)
    t1 = time.perf_counter()
    rho_adaptive, adaptive_residual = solve_adaptive_rate(inputs, states)

    t2 = time.perf_counter()
    records = []
    require(
        inputs["depth"] == inputs["budget"],
        "Full-horizon adaptive calibration requires depth=budget",
    )
    policy_definitions = cfg["policies"]
    require(isinstance(policy_definitions, list), "policies must be a list")
    require(
        len({p["name"] for p in policy_definitions}) == len(policy_definitions),
        "Duplicate policy name",
    )
    for definition in policy_definitions:
        require_keys(definition, ("name", "family"), "policy")
        name = definition["name"]
        family = definition["family"]
        require(
            family in ("terminal", "fixed", "adaptive"),
            f"Unsupported policy family: {family}",
        )
        if family == "reliability":
            raise ValueError("Reliability baseline requires an approved objective")
        fixed_count = definition.get("fixed_probe_count", 0)
        sequence = ()
        if family == "fixed":
            require(
                type(fixed_count) is int
                and 0 < fixed_count <= inputs["budget"]
                and fixed_count == len(definition.get("fixed_probe_sequence", [])),
                "Fixed policy requires a valid explicit probe sequence",
            )
            sequence = tuple(
                Probe(ProbeKind[item["kind"]], float(item["force"]))
                for item in definition["fixed_probe_sequence"]
            )
            start = time.perf_counter()
            rho_fixed, fixed_residual = solve_fixed_rate(
                inputs, calibration_states, sequence
            )
            calibration = time.perf_counter() - start
            residual = fixed_residual(rho_fixed)
            policy_rho = rho_fixed
        elif family == "terminal":
            calibration = t1 - t0
            residual = terminal_residual(rho_terminal)
            policy_rho = rho_terminal
        else:
            calibration = t2 - t1
            residual = adaptive_residual(rho_adaptive)
            policy_rho = rho_adaptive

        require(abs(residual) <= 1e-10, "Unconverged rate")
        policy_records = []
        policy_start = time.perf_counter()
        for index in range(inputs["evaluation_bank"].count):
            env = Station(
                inputs["prior"],
                inputs["evaluation_bank"],
                index,
                inputs["model"],
                inputs["tiers"],
                inputs["cost"],
                inputs["overhead"],
                inputs["budget"],
                transport=inputs["transport"],
                noncontact=inputs["noncontact"],
                drop_cost=inputs["drop_cost"],
            )
            policy = (
                adaptive_policy(inputs, policy_rho)
                if family == "adaptive"
                else terminal_only_policy(inputs, policy_rho)
            )
            cycle, actions = execute_policy(env, policy, family, sequence)
            policy_records.append(
                {
                    "scenario": asdict(env.item.scenario),
                    "audit_truth": [env.item.stiffness, env.item.friction],
                    "history": [
                        {
                            "kind": a.kind.name,
                            "force": a.force,
                            "seconds": cycle.probes[j],
                            "features": env.readings[j].features,
                        }
                        if isinstance(a, Probe)
                        else {
                            "kind": "GRASP" if isinstance(a, Grasp) else "DIVERT",
                            "force": a.force if isinstance(a, Grasp) else None,
                            "seconds": cycle.terminal.terminal_duration,
                        }
                        for j, a in enumerate(actions)
                    ],
                    "terminal_increments": [
                        cycle.terminal.incremental_normal_exposure,
                        cycle.terminal.incremental_abrasion_exposure,
                    ],
                    "gross": cycle.gross,
                    "scenario_id": env.item.scenario.scenario_id,
                    "outcome": cycle.terminal.outcome.name,
                    "reward": cycle.reward,
                    "duration": cycle.duration,
                    "incoming_damage": env.item.initial.damage,
                    "final_damage": cycle.final.damage if cycle.final else None,
                    "normal_exposure": (
                        cycle.final.normal_exposure if cycle.final else None
                    ),
                    "abrasion_exposure": (
                        cycle.final.abrasion_exposure if cycle.final else None
                    ),
                    "actions": [
                        action.kind.name
                        if isinstance(action, Probe)
                        else (
                            action.force if isinstance(action, Grasp) else action.name
                        )
                        for action in actions
                    ],
                    "probe_count": sum(isinstance(a, Probe) for a in actions),
                }
            )
        runtime = time.perf_counter() - policy_start
        total_reward = math.fsum(r["reward"] for r in policy_records)
        total_duration = math.fsum(r["duration"] for r in policy_records)
        outcome_counts = {
            name: sum(r["outcome"] == name for r in policy_records)
            for name in ("SUCCESS", "FAILED", "DROP", "DIVERT")
        }
        probe_modalities = {
            modality: sum(
                isinstance(
                    action,
                    str,
                )
                and action == modality
                for r in policy_records
                for action in r["actions"]
            )
            for modality in ("NORMAL", "TRACTION")
        }
        grasp_counts = {
            str(force): sum(
                action == force for r in policy_records for action in r["actions"]
            )
            for force in inputs["grasp_forces"]
        }
        grade_counts = {"I": 0, "II": 0, "III": 0, "IV": 0}
        tiers = inputs["tiers"]
        for record in policy_records:
            damage = record["final_damage"]
            if damage is None:
                continue
            if damage < tiers.d1:
                grade = "I"
            elif damage < tiers.d2:
                grade = "II"
            elif damage < tiers.d3:
                grade = "III"
            else:
                grade = "IV"
            record["grade"] = grade
            grade_counts[grade] += 1
        records.append(
            {
                "name": name,
                "family": family,
                "rho": policy_rho,
                "rho_residual": residual,
                "calibration_seconds": calibration,
                "evaluation_seconds_per_item": runtime / len(policy_records),
                "total_probe_seconds": math.fsum(
                    a["seconds"] for r in policy_records for a in r["history"][:-1]
                ),
                "runtime_seconds": runtime,
                "workpieces": len(policy_records),
                "total_reward": total_reward,
                "total_duration": total_duration,
                "reward_rate": total_reward / total_duration,
                "mean_reward": total_reward / len(policy_records),
                "mean_duration": total_duration / len(policy_records),
                "outcomes": outcome_counts,
                "physical_throughput": len(policy_records) / total_duration,
                "probe_modalities": probe_modalities,
                "grasp_force_counts": grasp_counts,
                "probe_count_total": sum(r["probe_count"] for r in policy_records),
                "commercial_grade_counts": grade_counts,
                "initial_damage_summary": {
                    "mean": math.fsum(r["incoming_damage"] for r in policy_records)
                    / len(policy_records),
                    "minimum": min(r["incoming_damage"] for r in policy_records),
                    "maximum": max(r["incoming_damage"] for r in policy_records),
                },
                "final_damage_summary": {
                    "mean": math.fsum(
                        r["final_damage"]
                        for r in policy_records
                        if r["final_damage"] is not None
                    )
                    / len([r for r in policy_records if r["final_damage"] is not None]),
                    "minimum": min(
                        r["final_damage"]
                        for r in policy_records
                        if r["final_damage"] is not None
                    ),
                    "maximum": max(
                        r["final_damage"]
                        for r in policy_records
                        if r["final_damage"] is not None
                    ),
                },
                "per_workpiece": policy_records,
            }
        )

    output.mkdir(parents=True, exist_ok=True)
    report = {
        "config": cfg,
        "config_digest": identity(cfg),
        "setup_seconds": t0 - started,
        "elapsed_seconds": time.perf_counter() - started,
        "transport_digest": cfg["transport_digest"],
        "transport_artifact_schema": json.loads(artifact_path.read_text())["schema"],
        "terminal_only_rho": rho_terminal,
        "terminal_only_residual": terminal_residual(rho_terminal),
        "adaptive_rho": rho_adaptive,
        "adaptive_residual": adaptive_residual(rho_adaptive),
        "policies": records,
    }
    with (output / "production-experiment.json").open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
    print(json.dumps(report, indent=2, sort_keys=True))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.config, args.output)


if __name__ == "__main__":
    main()
