"""Public native and container research commands for AdEPT."""

import argparse
import signal
from pathlib import Path

from experiments import research_characterization as characterization
from experiments import research_demo as demo
from experiments import research_paper as paper
from experiments import research_runs as runs


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)

    def command(name, help_text, *, output=True):
        spec = commands.add_parser(name, help=help_text)
        if output:
            spec.add_argument(
                "--output", required=True, type=Path, help="Fresh run directory"
            )
        return spec

    p = command(
        "demo", "Run a bounded AdEPT simulation using disclosed synthetic evidence"
    )
    for setting, default in (
        ("calibration-seed", 504),
        ("evaluation-seed", 505),
        ("calibration-count", 8),
        ("evaluation-count", 16),
    ):
        p.add_argument("--" + setting, type=int, default=default)

    p = command("experiment", "Calibrate and evaluate one named or explicit treatment")
    p.add_argument("treatment", help="Config name under configs/ or a JSON path")
    p.add_argument(
        "--transport", type=Path, help="Override the input artifact location"
    )
    for setting in (
        "calibration-seed",
        "evaluation-seed",
        "calibration-count",
        "evaluation-count",
    ):
        p.add_argument("--" + setting, type=int)

    p = command("experiments", "Plan or execute the frozen manuscript treatments")
    p.add_argument("--transport", type=Path)
    plan = p.add_mutually_exclusive_group()
    plan.add_argument(
        "--treatment",
        action="append",
        help="Paper treatment ID. Repeat to select a subset.",
    )
    plan.add_argument(
        "--research-config",
        action="append",
        type=Path,
        help="Run a research batch from explicit JSON files",
    )
    p.add_argument("--workers", type=int, default=1)
    p.add_argument(
        "--execute", action="store_true", help="Run the selected full-size treatments"
    )

    p = command(
        "characterize",
        "Run authorized local physical trials or reconstruct archived transport",
    )
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--cell", nargs=3, type=float, action="append", metavar=("K", "MU", "FORCE")
    )
    mode.add_argument("--raw", type=Path, help="Original WB1.8a4 raw shard directory")
    p.add_argument("--candidates", type=Path, help="Original WB1.8a4 candidate root")
    p.add_argument("--routes", type=Path, default=characterization.ROUTES)
    p.add_argument("--seed", type=int, default=1718)
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--workers", type=int, default=1)

    p = command(
        "verify-characterization",
        "Check a pinned transport artifact and optional treatment",
        output=False,
    )
    p.add_argument("transport", type=Path)
    p.add_argument(
        "--digest",
        required=True,
        help="Expected logical SHA-256 from an independent record",
    )
    p.add_argument("--config", type=Path)
    p.add_argument(
        "--counts", type=Path, help="Original WB1.8a4 independent Bernoulli audit CSV"
    )
    p.add_argument("--routes", type=Path, default=characterization.ROUTES)
    p.add_argument(
        "--output", type=Path, help="Fresh output directory for the independent audit"
    )

    p = command(
        "analyze",
        "Aggregate completed research ledgers or rebuild published numerical evidence",
    )
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--run", type=Path, action="append")
    modes.add_argument(
        "--archive-root", type=Path, help="Root of the original research archive tree"
    )
    p.add_argument(
        "--campaign",
        type=Path,
        help="Optional completed frozen campaign with the original archive",
    )

    p = command("figures", "Render from the frozen numerical figure archive")
    p.add_argument(
        "--sources",
        required=True,
        type=Path,
        help="Original ZIP or the extracted data directory",
    )
    p.add_argument(
        "--figure",
        action="append",
        help="Optional figure ID. Repeat for multiple figures.",
    )
    p = command("reproduce", "Regenerate the paper from original published inputs")
    p.add_argument(
        "--sources",
        required=True,
        type=Path,
        help="Original ZIP or extracted data directory",
    )
    p.add_argument(
        "--archive-root",
        type=Path,
        help="Also reconstruct numeric sources and tables from original ledgers",
    )
    p.add_argument(
        "--campaign",
        type=Path,
        help="Optional completed frozen campaign with the original archive",
    )

    p = command(
        "clean-results",
        "Remove one verified WP2 run from its results root",
        output=False,
    )
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("run", help="Run directory name within that root")
    return cli


def dispatch(args):
    match args.command:
        case "demo":
            demo.run(
                args.output,
                args.calibration_seed,
                args.evaluation_seed,
                args.calibration_count,
                args.evaluation_count,
            )
        case "experiment":
            path = runs.config_path(args.treatment)
            cfg = runs.resolve_treatment(
                path,
                args.transport,
                {
                    key: getattr(args, key)
                    for key in (
                        "calibration_seed",
                        "evaluation_seed",
                        "calibration_count",
                        "evaluation_count",
                    )
                },
            )
            runs.run_treatment(args.output, path, cfg, "research")
        case "experiments":
            if args.research_config is not None:
                runs.research_batch(
                    args.output,
                    args.research_config,
                    args.transport,
                    args.workers,
                    args.execute,
                )
            else:
                paper.campaign(
                    args.output,
                    args.transport,
                    args.treatment,
                    args.workers,
                    args.execute,
                )
        case "characterize":
            if args.raw is not None:
                if args.candidates is None:
                    raise ValueError("--raw requires --candidates")
                characterization.reconcile(
                    args.output, args.raw, args.candidates, args.routes
                )
            else:
                if args.candidates is not None:
                    raise ValueError("--candidates requires --raw")
                characterization.physical(
                    args.output,
                    [tuple(cell) for cell in args.cell],
                    args.seed,
                    args.count,
                    args.workers,
                    args.routes,
                )
        case "verify-characterization":
            if (args.output is None) != (args.counts is None):
                raise ValueError(
                    "Use --counts and --output together for the independent audit"
                )
            if args.counts is None:
                characterization.verify(args.transport, args.digest, args.config)
            else:
                if args.config is not None:
                    characterization.verify(args.transport, args.digest, args.config)
                characterization.audit(
                    args.output, args.transport, args.digest, args.counts, args.routes
                )
        case "analyze":
            if args.archive_root is None:
                if args.campaign is not None:
                    raise ValueError("--campaign requires --archive-root")
                runs.analyze(args.output, args.run)
            else:
                paper.analyze(args.output, args.archive_root, args.campaign)
        case "figures":
            paper.figures(args.output, args.sources, selected=args.figure)
        case "reproduce":
            if args.campaign is not None and args.archive_root is None:
                raise ValueError("--campaign requires --archive-root")
            paper.figures(
                args.output,
                args.sources,
                archive=args.archive_root,
                reproduce=True,
                campaign=args.campaign,
            )
        case "clean-results":
            runs.cleanup(args.root, args.run)


def main():
    cli = parser()
    args = cli.parse_args()
    signal.signal(signal.SIGTERM, runs.interrupt_on_term)
    try:
        dispatch(args)
    except KeyboardInterrupt:
        cli.exit(130, "Research execution interrupted\n")
    except (ValueError, OSError, TypeError, KeyError, RuntimeError) as error:
        cli.exit(1, f"{args.command}: {error}\n")


if __name__ == "__main__":
    main()
