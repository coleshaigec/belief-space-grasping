"""Generate publication figures offline from checked, compact source tables."""

import argparse
import inspect
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# BEGIN LOCAL IMPORTS
if __package__:
    from . import manuscript_plots as plots
    from .manuscript_data import load_source
    from .manuscript_style import DOUBLE, STYLE
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from analysis import manuscript_plots as plots
    from analysis.manuscript_data import load_source
    from analysis.manuscript_style import DOUBLE, STYLE
# END LOCAL IMPORTS


def registry():
    """ID, data key, constructor, caption, arguments. Numerical values come from CSV."""

    def spec(table, func, caption, **opts):
        return {"source": table, "function": func, "caption": caption, "kwargs": opts}

    return {
        "commercial-tolerance": spec(
            "tolerance",
            plots.plot_commercial_tolerance_probe_count,
            "Adaptive probe expenditure across grade thresholds for each incoming quality population. Lines join discrete treatments.",
        ),
        "information-value": spec(
            "advantage",
            plots.plot_policy_advantage_sweep,
            "Adaptive minus immediate realized net value per second across grading regimes. Bars give pointwise paired 95% bootstrap intervals.",
        ),
        "failure-penalty": spec(
            "failure",
            plots.plot_failure_penalty_sensitivity,
            "Reoptimized gains over immediate grasp as failed pickup costs vary, without a direct drop penalty.",
        ),
        "economic-components": spec(
            "components",
            plots.plot_economic_gain_decomposition,
            "Change in value and direct costs at adaptive cycle duration, plus the time effect at immediate reward. B3 + drop charges 0.50 per drop.",
        ),
        "adaptive-continuation": spec(
            "B1F25",
            plots.plot_adaptive_continuation_tree,
            "Pristine arrivals at quarter tolerance. Second actions follow continuous observations. Gain compares adaptive operation with the calibration-selected fixed winner.",
        ),
        "probing-regime": spec(
            "map",
            plots.plot_probing_regime_map,
            "Adaptive expenditure at evaluated tolerance and incoming mean damage coordinates. Incoming width is 0.20. No interpolation.",
            label="Probes / arrival",
            disclosure="Diagnostic grid   •   6 calibration and 24 evaluation arrivals per point",
        ),
        "retention": spec(
            "physical",
            plots.plot_retention_probability_surface,
            "Successful delivery probabilities among accepted original records. Columns show distinct grasp commands at each stiffness.",
            figsize=(7.1, 2.65),
        ),
        "terminal-outcomes": spec(
            "composition",
            plots.plot_terminal_outcome_composition,
            "Reference outcome fractions at 1000 N/m for two jaw friction levels and three forces per jaw.",
        ),
        "commercial-loss": spec(
            "tolerance",
            plots.plot_commercial_tolerance_probe_loss,
            "Gross value lost during adaptive probing, before terminal handling.",
        ),
        "adaptivity-value": spec(
            "advantage",
            plots.plot_paired_uncertainty,
            "Adaptive minus optimized nonadaptive realized rate. Pointwise intervals condition on sequence selection.",
            against="P3",
        ),
        "drop-penalty": spec(
            "drop",
            plots.plot_drop_penalty_sensitivity,
            "Adaptive gain over immediate grasp at fixed failed pickup cost 0.50. The six-second drop route stays unchanged.",
        ),
        "positioning-time": spec(
            "extra",
            plots.plot_probe_count_vs_noncontact_time,
            "Additional seconds per probe affect occupancy only.",
        ),
        "positioning-value": spec(
            "extra",
            plots.plot_probe_value_vs_noncontact_time,
            "Paired adaptive rate gain over immediate grasp versus extra seconds per observation.",
        ),
        "common-time": spec(
            "common",
            plots.plot_probe_count_vs_common_overhead,
            "Adaptive expenditure versus common time charged once per cycle.",
        ),
        "prior-probes": spec(
            "prior",
            plots.plot_probe_count_vs_prior_uncertainty,
            "Stiffness and friction dispersion move jointly. The corresponding friction SDs are 0.071, 0.110 and 0.141.",
        ),
        "prior-value": spec(
            "prior",
            plots.plot_information_value_vs_prior_uncertainty,
            "Paired gains for three matched mechanical priors with equal means.",
        ),
        "information-gain": spec(
            "information",
            plots.plot_information_gain_vs_economic_gain,
            "One mandatory calibrated probe versus immediate commitment. Entropy reduction measures realized information, independently of its economic value.",
        ),
        "noise": spec(
            "noise",
            plots.plot_probe_count_sweep,
            "The same standard deviation multiplier is applied to inference and generation.",
            x_column="sigma",
            group_column="case",
            xlabel="Observation standard deviation multiplier",
        ),
        "adaptive-refined": spec(
            "B1F25fine",
            plots.plot_adaptive_continuation_tree,
            "Pristine quarter-tolerance continuation using refined observation partitions.",
        ),
        "partition": spec(
            "resolution",
            plots.plot_numerical_sensitivity,
            "Calibrated adaptive rates with original and refined partitions. Edge denotes the WB1.11 near-boundary control.",
        ),
        "calibration": spec(
            "calibration",
            plots.plot_calibration_sensitivity,
            "Refined adaptive rates using two independent calibration populations. Overlapping symbols indicate similar estimates.",
        ),
        "grades": spec(
            "grades",
            plots.plot_commercial_grade_composition,
            "Final commercial grade among adaptive arrivals including full-damage drops.",
        ),
        "unrestricted": spec(
            "diversion",
            plots.plot_diversion_supplement,
            "Supplementary WB1.10 results when voluntary diversion is available.",
        ),
    }


def generate(results_dir, output_dir, figures=None, formats=("pdf", "png")):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    specs = registry()
    manifest = {}
    with matplotlib.rc_context(STYLE):
        for name in figures or specs:
            spec = specs[name]
            data, source = load_source(results_dir, spec["source"])
            func = spec["function"]
            opts = {
                "figsize": (7.05, 2.7) if name.startswith("adaptive-") else DOUBLE,
                **spec["kwargs"],
            }
            tier = "principal" if name in list(specs)[:6] else "supplement"
            base = output / tier
            base.mkdir(exist_ok=True)
            fig, _axes = func(data, **opts)
            try:
                for ext in formats:
                    fig.savefig(base / (name + "." + ext), format=ext)
                data.to_csv(base / (name + ".csv"), index=False)
                manifest[name] = {
                    "file": tier + "/" + name,
                    "formats": list(formats),
                    "caption": spec["caption"],
                    "function": func.__name__,
                    "signature": str(inspect.signature(func)),
                    "arguments": opts,
                    "source": spec["source"],
                    **source,
                    "axes": [
                        [a.get_xlabel(), a.get_ylabel(), a.get_title()]
                        for a in fig.axes
                    ],
                }
            finally:
                plt.close(fig)
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False)
    )
    print("Generated", len(manifest), "figures in", output)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("outputs/wb112"))
    parser.add_argument(
        "--output-dir", type=Path, default=Path("outputs/manuscript-figures")
    )
    parser.add_argument("--figures", nargs="+", choices=registry())
    parser.add_argument(
        "--format", nargs="+", choices=["pdf", "png"], default=["pdf", "png"]
    )
    args = parser.parse_args()
    generate(args.results_dir, args.output_dir, args.figures, args.format)


if __name__ == "__main__":
    main()
