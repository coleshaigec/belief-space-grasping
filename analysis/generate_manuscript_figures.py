"""Generate publication figures offline from checked, compact source tables."""

import argparse
import hashlib
import inspect
import json
import shutil
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# BEGIN LOCAL IMPORTS
if __package__:
    from . import manuscript_final_plots as final_plots
    from . import manuscript_plots as plots
    from .manuscript_data import load_source
    from .manuscript_style import DOUBLE, STYLE
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from analysis import manuscript_final_plots as final_plots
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


def commission_registry():
    """Manuscript selections plus the reusable WB1.12 supplementary constructors."""

    def spec(source, function, caption, tier="principal", **kwargs):
        return {
            "source": source,
            "function": function,
            "caption": caption,
            "tier": tier,
            "kwargs": kwargs,
        }

    supplement = "supplement"
    result = {
        "A-preservation": spec(
            "A-preservation",
            final_plots.plot_preservation,
            "Commercial value per arrival at A3F25 (mixed incoming quality, quarter tolerance). Immediate and adaptive policies share 512 arrivals and identical incoming valuation. Bar segments partition incoming gross value into probing loss, terminal handling loss and retained final gross value.",
            figsize=(3.45, 2.65),
        ),
        "B-tolerance": spec(
            "B-tolerance",
            final_plots.plot_tolerance,
            "Adaptive sensing and absolute gain over immediate commitment across eleven tolerance values and three populations (512 arrivals per treatment). Pointwise paired 95% evaluation intervals condition on calibrated policies. At quarter tolerance all previously damaged arrivals start at the 0.05 valuation floor. The interior probing band depends on the failure penalties; here failed pickup costs 0.50 and drops have no direct fee.",
        ),
        "C-mechanical-value": spec(
            "C-priors",
            final_plots.plot_mechanical_value,
            "Adaptive minus immediate rate over three mechanical priors with matched means and jointly varying dispersion, using 512 arrivals per treatment. The horizontal coordinate is the initial joint entropy in all three regimes. Nominal mixed-quality arrivals use zero probes throughout. Intervals are paired pointwise 95% evaluation intervals.",
            figsize=(3.45, 2.75),
        ),
        "E-stopping": spec(
            "E-stopping",
            final_plots.plot_stopping_map,
            "Observed B1F25 stopping decisions after 0.20 N/jaw traction (512 workpieces) and controller predictions on a 101 × 101 continuous-reading grid at one archived geometry near the nominal size. Categories use the calibrated population rate and one remaining probe. Faded cells are below 1% of peak predictive reading density. Displacement is a noisy reading and can be negative.",
        ),
        "F-decision-relevance": spec(
            "F-states",
            final_plots.plot_state_relevance,
            "Post-first-probe uncertainty and economic decision relevance at B1F25 (442 stop, 46 compression and 24 traction continuations). The action margin is the difference between the two highest transformed terminal values. Continuation gain compares the best second intervention with stopping; the line marks zero gain.",
            figsize=(7.05, 4.85),
        ),
        "G-modalities": spec(
            "G-waterfall",
            final_plots.plot_waterfalls,
            "Expected change from the selected second probe relative to immediate stopping, conditional on continuation at B1F25 (46 compression, 24 traction). Operating time includes the probe and change in expected terminal time, valued at the adaptive population rate. The direct drop fee is zero. Contributions are conditional controller expectations.",
        ),
        "H-opportunity-cost": spec(
            "H-time",
            final_plots.plot_opportunity,
            "Observed fraction receiving a first and second measurement in B1F25 as noncontact time increases (512 arrivals at each evaluated level). Each treatment uses a separately calibrated population reward rate. The panels use different vertical scales.",
            figsize=(7.05, 2.45),
        ),
        "S-mechanical-expenditure": spec(
            "C-priors",
            final_plots.plot_mechanical_value,
            "Mean seconds spent on measurements at the three matched prior entropies of Figure C (512 arrivals per treatment).",
            supplement,
            expenditure=True,
            figsize=(3.45, 2.75),
        ),
        "S-signed-continuation": spec(
            "E-signed",
            final_plots.plot_signed_map,
            "Best signed second-probe advantage on the Figure E representative grid. The solid line marks zero gain and the dotted contour encloses reading densities above 1% of the grid peak.",
            supplement,
            figsize=(4.05, 2.85),
        ),
        "S-modality-workpieces": spec(
            "G-individual",
            final_plots.plot_modality_scatter,
            "Workpiece-level expected gross change and failed-pickup expenditure savings for the selected second probe (46 compression and 24 traction). Values are conditional predictions at B1F25.",
            supplement,
            figsize=(4.65, 3),
        ),
        "S-time-regions": spec(
            "H-regions",
            final_plots.plot_opportunity_regions,
            "Representative stopping regions at the four Figure H treatments. The geometry, prior and first command are held fixed, with each treatment using its archived recalibrated rate. Faded cells fall below 1% of peak predictive reading density.",
            supplement,
            figsize=(7.05, 5.1),
        ),
        "S-blind-informed": spec(
            "information-split",
            final_plots.plot_waterfalls,
            "Mean transformed-value decomposition for the best candidate in each B1F25 group. The blind intervention propagates the same mechanics as the informed case while retaining the preceding mechanical posterior. The observation term is the value of selecting the subsequent grasp with the reading. Direct probe time is charged once.",
            supplement,
            mechanism="blind",
            figsize=(7.05, 3.15),
        ),
    }
    old = registry()
    for key in (
        "retention",
        "noise",
        "failure-penalty",
        "drop-penalty",
        "common-time",
        "probing-regime",
        "partition",
        "calibration",
    ):
        result[key] = {**old[key], "tier": supplement}
    return result


def archived_plates(results_dir, output, formats, manifest):
    """Restore archived publication plates after validating every original export."""
    plates = Path(results_dir) / "plates"
    if not plates.exists():
        return
    entries = json.loads((plates / "manifest.json").read_text())
    for name, entry in entries.items():
        base = output / "supplement" / name
        base.parent.mkdir(exist_ok=True)
        for ext in (*formats, "csv"):
            path = plates / f"{name}.{ext}"
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry["hashes"][ext]:
                raise ValueError(f"Corrupted archived plate {name}.{ext}")
            shutil.copyfile(path, base.with_suffix("." + ext))
        manifest[name] = {
            **entry,
            "file": f"supplement/{name}",
            "formats": list(formats),
        }


def generate(
    results_dir, output_dir, figures=None, formats=("pdf", "png"), *, commission=False
):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    specs = commission_registry() if commission else registry()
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
            tier = spec.get(
                "tier", "principal" if name in list(specs)[:6] else "supplement"
            )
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
    if commission and figures is None:
        archived_plates(results_dir, output, formats, manifest)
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
    parser.add_argument(
        "--figures", nargs="+", choices=registry().keys() | commission_registry().keys()
    )
    parser.add_argument(
        "--format", nargs="+", choices=["pdf", "png"], default=["pdf", "png"]
    )
    parser.add_argument(
        "--commission",
        action="store_true",
        help="Generate the final manuscript selection",
    )
    args = parser.parse_args()
    generate(
        args.results_dir,
        args.output_dir,
        args.figures,
        args.format,
        commission=args.commission,
    )


if __name__ == "__main__":
    main()
