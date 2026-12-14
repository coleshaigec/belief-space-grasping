# When to Stop Probing: Bayesian Estimation and Optimal Stopping for Robotic Grasping under Mechanical Uncertainty

A robot sorting delicate produce must apply enough grip to retain each item while limiting the damage that reduces its sale value. Stiffness and jaw friction vary by item, so the same force can damage one workpiece or fail to hold another. A tactile probe can improve the grasp choice, but contact can also cause irreversible damage and occupy the workstation.

**AdEPT** chooses whether to grasp now, compress the supported workpiece, or apply a short supported traction probe. It uses a Bayesian model of stiffness and friction to select the final grip force and optimize **net commercial value per second of workstation time**.

![Modeled Cartesian manipulator, pickup cradle, transfer path, and separate compression and traction probes](docs/figures/apparatus.png)

## Research contributions

- **Decision-relevant tactile exploration.** The stopping criterion extends grasp-risk-based exploration to include commercial grade, damage from probing and handling, failure costs, and workstation occupancy. The controller evaluates a reading by its expected effect on subsequent actions and realized value. See the [decision specification and literature register](docs/specifications/information.md#literature-register).
- **A damage-aware belief model.** A joint posterior over stiffness and friction is paired with hypothesis-specific estimates of viscoelastic deformation, compressive exposure, and abrasion. Mechanical response can recover between actions while modeled commercial damage accumulates. See the [constitutive model](docs/specifications/constitutive-mechanics.md).
- **A finite-horizon policy backed by simulated transport evidence.** The planner compares probe modalities, probe forces, and terminal grasp forces using joint empirical records of delivery outcome, exposure, and duration. Keeping those records together preserves their dependence when the same handling evidence is repriced under different economic assumptions. See the [controller](src/adaptive_grasping/controller.py) and [transport evidence loader](src/adaptive_grasping/transport.py).

## Key findings

| Evaluated regime | Finding |
| --- | --- |
| Nominal grading, mixed incoming quality | A calibration-selected fixed traction probe improved successful delivery from **56.25% to 68.16%** and reduced mean joint entropy from **4.64 to 2.51 bits**. Longer cycles outweighed the increase in net value per arrival, and net value per second fell **7.18%** relative to immediate grasping. [Source table](docs/evidence/nominal-mixed.csv) |
| Quarter grading tolerance, mixed incoming quality | Across **512 paired arrivals**, adaptive probing increased retained gross value from **0.0500 to 0.1143** per arrival. Net rate increased by **0.005923 value/s** over immediate grasping (paired 95% interval **[0.004371, 0.007580]**). Successful deliveries moved from **436 to 433**. The gain came from commercial preservation. [Outcome table](docs/evidence/commercial-preservation.csv) · [Paired contrasts](docs/evidence/paired-policy-contrasts.csv) |
| Quarter grading tolerance, pristine incoming quality | AdEPT gained **0.000831 value/s** over the calibration-selected nonadaptive schedule (paired 95% interval **[0.000186, 0.001542]**). Both schedules took an initial traction reading in this regime. AdEPT stopped after it for **442 of 512** arrivals and took a second reading for **70**. [Policy comparison](docs/evidence/pristine-policy-comparison.csv) · [Stopping figure](docs/figures/stopping-decision.png) |

These are simulation results in normalized commercial value units. Grading tolerance scales the modeled damage thresholds. The paired intervals capture evaluation variation conditional on the calibrated policies and archived transport evidence. Physical calibration and deployment introduce additional uncertainty outside those intervals.

## Experimental apparatus

The MuJoCo workstation uses a Cartesian stage with opposing planar jaws, a four-pad pickup cradle, and a flat receiving surface. Jaw closure acts across the workpiece. The traction probe applies an upward jaw stroke while the workpiece is supported. After grasp commitment, the stage follows a prescribed parabola to delivery. Indexed feeding in the schematic represents the workstation concept.

The nominal workpiece is a **60 × 50 × 40 mm** ellipsoid. Physical characterization uses a volumetric MuJoCo flex mesh with an explicit viscoelastic bond model. The transport archive contains **2,987 accepted simulations across 150 stiffness, friction, and grasp-force cells**. Each accepted record retains outcome, normal exposure, abrasion work, and terminal occupancy. The characterization record documents **13 excluded trials** separately from failed pickups and drops. [Platform geometry](docs/cartesian-platform.md) · [Characterization record](docs/feasibility/wb1.8b.md)

## Methodology

**Estimation.** Let $\theta=(k,\mu)$ denote effective stiffness and jaw friction. A compression probe observes diametral shortening. Supported traction also observes summed upward jaw force. The reduced model supplies action-conditioned Gaussian likelihoods and updates the discrete joint belief using $b'(\theta)\propto p(y\mid\theta,s,a)b(\theta)$. The planner's state $s$ includes public workpiece geometry and pose, the belief, predicted mechanical history for each hypothesis, and the remaining probe budget. [Observation model](src/adaptive_grasping/reduced.py) · [Belief and prediction](src/adaptive_grasping/information.py)

**Economics and stopping.** The policy maximizes the ratio of expected net reward per arrival to expected cycle time, $\rho^\star=\max_\pi \mathbb{E}_\pi[R]/\mathbb{E}_\pi[T]$. Reward reflects post-handling commercial value and configured failure penalties. Time includes common overhead, executed probes, and the terminal handling route. For a candidate time price $\rho$, a positive-budget backup compares the best immediate grasp $g$ with each feasible probe $a$:

$$
V_n(s;\rho)=\max\left\{
\max_g \mathbb{E}[R_g-\rho T_g\mid s,g],\quad
\max_a \mathbb{E}[V_{n-1}(s';\rho)-\rho t_a\mid s,a]
\right\}.
$$

When the budget is exhausted, only terminal choices remain. The planner integrates prospective readings over a finite observation partition and updates from the continuous reading once it arrives. A separate calibration population sets the common time price by finding the zero of the expected transformed cycle return, including common overhead. The headline treatments require a grasp attempt. [Policy backup](src/adaptive_grasping/controller.py) · [Economic accounting](docs/specifications/economic-accounting.md)

## Software architecture

```mermaid
flowchart LR
    P["MuJoCo transport characterization"] --> A["Versioned terminal trial records"]
    A -->|Joint outcomes, exposures, durations| T["Terminal reward and time model"]
    A -->|Sampled terminal outcomes| S["Reduced station model"]
    G["Scenario banks and quality priors"] --> S
    S -->|Public geometry and probe readings| B["Bayesian belief and predicted exposure"]
    B --> C["AdEPT finite-horizon controller"]
    T --> C
    C -->|Probe or grasp command| S
    E["Campaign runner"] -->|Calibrate and evaluate policies| C
    S -->|Cycle outcomes and durations| E
    E --> L["Paired experiment ledgers"]
    L --> F["Figure inputs and offline rendering"]
```

The MuJoCo characterization runs separately from policy evaluation. The latter uses the [reduced station](src/adaptive_grasping/reduced.py) and [versioned transport evidence](src/adaptive_grasping/transport.py). The [experiment runner](experiments/production_experiment.py) separates calibration and evaluation streams. [Figure generation](main_results.py) consumes archived tables and evaluated decision grids.

## Results

![Commercial value per arrival partitioned into probing loss, terminal handling loss, and retained value](docs/figures/commercial-preservation.png)

**Commercial preservation under strict grading.** With the same incoming mixed-quality population, the adaptive policy spent some value during probing and lost less during terminal handling. The green segment is retained gross value per arrival. [Numerical source](docs/evidence/commercial-preservation.csv)

![Empirical stopping decisions against residual mechanical entropy and terminal action margin](docs/figures/stopping-decision.png)

**Residual uncertainty and the stopping boundary.** In panel (d), information states with similar entropy can lie on either side of zero continuation gain. Smaller gaps between the leading grasp actions are associated with continued probing in this pristine, quarter-tolerance regime. [Policy comparison](docs/evidence/pristine-policy-comparison.csv)

![First- and second-measurement frequencies as additional noncontact time increases](docs/figures/probe-time.png)

**The opportunity cost of a second reading.** With the policy reoptimized at each time setting, adding **3 s per probe** reduced second measurements from **70 to 2 of 512** arrivals. Every arrival still received the first measurement in this sweep. [Numerical source](docs/evidence/probe-time.csv)

## Installation and reproducibility

**Development and tests.** Use Python 3.12, uv, and Node.js for Pyright. The [locked environment](uv.lock) includes the development and research tools. The smoke target runs a local MuJoCo fixture with rendering disabled.

```sh
make setup
make verify
make smoke STEPS=5
```

Run the full suite with `make test PYTEST_ARGS=` after restoring the [archived transport artifact](docs/manuscript-submission.md#reproduce-the-experiments-or-audit-archived-evidence). See the [build engineering guide](docs/build-engineering.md) for container commands, platform verification, and the WP1 audit.

Use the [research orchestration guide](docs/research-orchestration.md) for the standalone AdEPT demo, characterization, named experiments, and paper reproduction.

**Regenerate the figures.** The separate figure archive, `ek505-final-code-submission.zip`, bundles `main_results.py`, pinned plotting dependencies, the derived data, and reference exports. Obtain and extract it alongside a checkout, or use it on its own. From the extracted root:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python main_results.py
```

The command writes `regenerated/` and runs offline after dependency installation. In a research checkout that already has the archived manuscript inputs, use `uv run --locked python main_results.py --output-dir regenerated`. See the [clean-extraction record](docs/evidence/figure-regeneration.json).

**Reproduce an experiment.** The economic runner needs an archived, digest-matched transport artifact and a corresponding treatment configuration. Set `TREATMENT_CONFIG` to that configuration and `NEW_RUN_DIR` to a fresh output directory, then run the following from the repository root:

```sh
uv run --locked python -m experiments.production_experiment "$TREATMENT_CONFIG" "$NEW_RUN_DIR"
```

This executes calibration and policy evaluation. Rebuilding physical characterization is a separate, compute-intensive campaign that also requires the original bank and environment definitions. The [reproduction guide](docs/manuscript-submission.md) identifies the required research archives and runbooks.

## Repository organization

```text
src/adaptive_grasping/
  simulation/              Cartesian platform, cradle, and MuJoCo adapter
  mechanics.py, bonds.py   Compression, abrasion accounting, and bond dynamics
  reduced.py               Stochastic probe observations and station transitions
  information.py           Bayesian belief and predicted mechanical history
  controller.py            Lookahead and population rate calibration
  transport.py            Validation and sampling of joint terminal records
experiments/               Physical evaluation and economic campaign drivers
configs/                   Platform, population, and treatment settings
analysis/                  Figure constructors and data loading
main_results.py            Offline manuscript figure entrypoint
tests/                     Numerical, model, and integration checks
docs/                      Specifications, experiment records, and figure assets
```

## Limitations and future work

The evidence comes from simulation and uses stylized incoming populations, damage laws, sensing noise, grade schedules, and route times. The workpiece family is limited to similar ellipsoids. The population-averaged transport kernel leaves some effects of probe-induced pose changes and probe history unresolved. Small policy differences can change with the resolution of the observation partition. Physical validation would require calibrated tactile likelihoods and damage measurements, followed by matched trials on a real gripper with independently measured grade and throughput. [Evidence and qualifications](docs/evidence/) · [Characterization scope](docs/specifications/reliability-characterization.md)

## Paper and citation

This project accompanies an unpublished research manuscript. A manuscript PDF is unavailable in this repository. The citation uses the repository author attribution.

```bibtex
@unpublished{shaigecWhenToStopProbing,
  author = {Shaigec, Cole},
  title  = {When to Stop Probing: {Bayesian} Estimation and Optimal Stopping
            for Robotic Grasping under Mechanical Uncertainty},
  note   = {Unpublished research manuscript}
}
```

AI tools assisted implementation, exploratory diagnostics, and documentation. The reported comparisons are grounded in archived experiment records and independently checked numerical analyses. [Evidence provenance](docs/evidence/)
