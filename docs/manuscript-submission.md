# EK505 final code submission

This archive accompanies *When to Stop Probing: Bayesian Estimation and Optimal Stopping for Robotic Grasping under Mechanical Uncertainty*.

## Generate the paper figures

Use Python 3.12. From the extracted ZIP root:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python main_results.py
```

The pinned direct dependencies are NumPy, pandas and Matplotlib. Pip installs their transitive dependencies. Once installed, figure generation runs offline and needs no Git checkout, MuJoCo, cluster credentials, SCC access or policy execution. Use `python main_results.py --output-dir /path/to/new-directory` to direct the exports elsewhere. The default is `regenerated/` next to the script, regardless of the current working directory.

The entrypoint writes the 23 evidence plates and the two layouts of the apparatus illustration. Each has a vector PDF and PNG. The apparatus also has editable SVGs, and each evidence plate has an exported numerical CSV. `regenerated/manifest.json` and the bundle's `figure-index.md` list the filesets. The two apparatus layouts represent the same paper figure. The bundle's `figures/` contains the archived publication exports for comparison.

- `data/sources/` contains checked, archived figure input tables and evaluated policy grids. The default entrypoint reads these directly.
- `data/plates/` contains compact WB1.10 and WB1.11 source tables and the original publication exports. The three historical plates are drawn from CSV. The supplemental `susceptibility-handling-loss.csv` supplies the missing handling-loss series from the original WB1.11 summary. The historical PDF and PNG inputs are reference copies.
- `configs/` contains the geometry definitions used to draw the apparatus.
- `SHA256SUMS` lists the hashes of every bundled payload file.

## Reproduce the experiments or audit archived evidence

Use a separate, fresh EK505 checkout with the research-version source and the original research review archives. The compact submission supplies all figure inputs. Full experimental reproduction additionally uses the repository lockfile, numerical execution code and the original ledgers, trial banks and transport artifact. Install the research environment with `uv sync --locked` under Python 3.12. Keep the original artifacts read-only and use new output destinations. Linux ARM64 Docker is the repository reference environment. The economic runbooks also document local execution.

1. **Physical characterization.** Follow the WB1.7b and WB1.8a runbooks with the original bank, image, manifests and seed records. The historical SCC instructions are provided for provenance and require explicit researcher authorization for any new cluster workload. To use the frozen terminal records, restore `outputs/wb18b/characterization/transport.json` from `ek505-wb18b-review.zip` and use the WB1.8b verification procedure.
2. **Economic campaigns.** Execute the WB1.10, WB1.11 and WB1.12 runbooks in order with their revision-matched source and configurations. The corresponding `ek505-wb1.10-review.zip`, `ek505-wb1.11-review.zip` and `ek505-wb1.12-review.zip` contain research snapshots and archived outputs. The runbooks give the exact commands for the local treatments, sensitivities, refinements, audit and ARM reference replays.
3. **Final manuscript evidence.** To reconstruct the figure input tables from completed ledgers, follow `reproduce-evidence.md` in the figure bundle. Run those commands in the research checkout. Restore the WB1.12-S diagnostics from `ek505-wb112-s-diagnostics-review.zip` when required by the evidence analysis. The commands in this step reconstruct the numeric evidence from archived inputs. The figure command above bypasses this step entirely.

Runbook copies are bundled under `docs/`. Their command paths refer to the research checkout.

- [WB1.7b characterization](feasibility/wb1.7b.md) and [historical launch protocol](wb17b-launch.md)
- [WB1.8a coverage and reconciliation](feasibility/wb1.8a4.md) and [WB1.8b terminal records](feasibility/wb1.8b.md)
- [WB1.10 unrestricted economy](feasibility/wb1.10.md), [WB1.11 sensitivities](feasibility/wb1.11.md) and [WB1.12 final campaign](feasibility/wb1.12.md)
