"""Bounded AdEPT demonstration driven by the existing WB1.6b synthetic fixture."""

from collections import Counter
from dataclasses import replace
from math import fsum

from adaptive_grasping.controller import TerminalModel, execute
from adaptive_grasping.information import Probe
from adaptive_grasping.scenarios import write_json
from experiments import policy16
from experiments import production_experiment as production
from experiments.research_runs import execution


def run(out, calibration_seed, evaluation_seed, calibration_count, evaluation_count):
    if calibration_seed == evaluation_seed:
        raise ValueError("Calibration and evaluation seeds must be distinct")
    template, _ = policy16.fixture()
    evaluation = replace(policy16.bank, seed=evaluation_seed, count=evaluation_count)
    calibration = replace(
        evaluation,
        namespace="calibration",
        seed=calibration_seed,
        count=calibration_count,
    )
    terminal = TerminalModel(
        template.terminal.prior,
        template.terminal.pricing,
        template.terminal.transport,
        0.7,
        256,
        grasp_required=True,
    )
    inputs = {
        "prior": terminal.prior,
        "model": template.model,
        "terminal_model": terminal,
        "probes": template.probes,
        "partitions": template.partitions,
        "depth": 2,
        "budget": 2,
        "overhead": 0.5,
        "calibration_bank": calibration,
    }
    with execution(
        out,
        "demo",
        "demonstration",
        synthetic=True,
        evidence="WB1.6b synthetic 2×2×2 joint terminal records",
        scenario_banks={
            "calibration": calibration.metadata,
            "evaluation": evaluation.metadata,
        },
        transport_digest=template.terminal.transport.digest,
    ):
        write_json(
            out / "synthetic-transport.json",
            policy16.artifact(terminal.prior.grid, terminal.transport.geometry),
        )
        initial = production.initial_states(inputs)
        policies = []
        for name, calibrate, build in (
            (
                "immediate",
                production.solve_terminal_rate,
                production.terminal_only_policy,
            ),
            ("adept", production.solve_adaptive_rate, production.adaptive_policy),
        ):
            rho, residual = calibrate(inputs, initial)
            controller = build(inputs, rho)
            rows = []
            for index in range(evaluation.count):
                env = production.Station(
                    inputs["prior"],
                    evaluation,
                    index,
                    template.model,
                    template.terminal.pricing.tiers,
                    template.terminal.pricing.cost,
                    0.5,
                    2,
                    transport=template.terminal.transport,
                )
                cycle, actions, state = execute(env, controller)
                rows.append(
                    {
                        "scenario_id": env.item.scenario.scenario_id,
                        "prior": env.observe().prior.joint,
                        "posterior": state.belief.probabilities.tolist(),
                        "readings": [
                            {
                                "kind": a.kind.name,
                                "force_N_per_jaw": a.force,
                                "features": r.features,
                            }
                            for a, r in zip(
                                (a for a in actions if isinstance(a, Probe)),
                                env.readings,
                                strict=True,
                            )
                        ],
                        "terminal": str(actions[-1]),
                        "grasp_force_N_per_jaw": getattr(actions[-1], "force", None),
                        "outcome": cycle.terminal.outcome.name,
                        "gross": cycle.gross,
                        "reward": cycle.reward,
                        "seconds": cycle.duration,
                    }
                )
            policies.append(
                {
                    "name": name,
                    "rho": rho,
                    "calibration_residual": residual(rho),
                    "value_per_second": fsum(r["reward"] for r in rows)
                    / fsum(r["seconds"] for r in rows),
                    "outcomes": dict(Counter(r["outcome"] for r in rows)),
                    "probe_counts": dict(Counter(len(r["readings"]) for r in rows)),
                    "arrivals": rows,
                }
            )
        write_json(out / "demo.json", {"synthetic": True, "policies": policies})
        print("Synthetic transport fixture. Reward and time are modeled units.")
        for policy in policies:
            print(
                policy["name"],
                "value/s",
                round(policy["value_per_second"], 6),
                "probes per arrival",
                policy["probe_counts"],
                "outcomes",
                policy["outcomes"],
            )
