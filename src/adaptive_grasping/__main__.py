import argparse
from pathlib import Path

from adaptive_grasping.bootstrap import create_application, execute


def main() -> int:
    parser = argparse.ArgumentParser(description="EK505 fruit grasping simulation")
    parser.add_argument("--config", type=Path, help="Run a configured experiment")
    parser.add_argument("--output", type=Path, help="Experiment results root")
    parser.add_argument(
        "--model", type=Path, help="MJCF path for a numerical smoke run"
    )
    parser.add_argument("--steps", type=int, help="Number of smoke simulation steps")
    args = parser.parse_args()

    if args.config is not None:
        if args.model is not None or args.steps is not None:
            parser.error("--config cannot be combined with --model or --steps")
        try:
            return execute(args.config, args.output or Path("results"))
        except (ValueError, TypeError, OSError) as error:
            parser.error(str(error))
    if args.output is not None:
        parser.error("--output requires --config")

    steps = args.steps if args.steps is not None else 1000
    model = args.model or Path("models/common/world.xml")
    if steps < 0:
        parser.error("--steps must be nonnegative")
    if not model.is_file():
        parser.error(f"Model not found: {model}")
    create_application(model).run(steps)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
