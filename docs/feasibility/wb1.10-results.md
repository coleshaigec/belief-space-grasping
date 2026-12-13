# When does mechanical information pay for itself?

## Manuscript results brief

In a stylized numerical study, five policies faced the same 512 evaluation arrivals per condition. The primary outcome was total net reward divided by total workstation time in normalized full-value units per second. Every policy was calibrated separately on 32 other arrivals. Intervals below are paired 95% percentile bootstrap intervals conditional on the fitted policies and the empirical transport model.

|Single change from nominal|Terminal only|Fixed N|Fixed T|Fixed N then T|Adaptive|Adaptive − terminal [95% interval]|
|---|---:|---:|---:|---:|---:|---:|
|None|.063487|.053939|.057483|.050758|.063487|0 [0, 0]|
|Diversion cost .15|.137171|.109747|.100901|.085199|.137171|0 [0, 0]|
|Diversion cost .80|.036590|.033758|.044548|.038647|.046015|.009424 [.007083, .011703]|
|Overhead .5 s|.241250|.124081|.107221|.083992|.241250|0 [0, 0]|
|Overhead 12 s|.026221|.026838|.028861|.027192|.028953|.002732 [.001813, .003646]|
|Independent stiffness and damage|.062664|.053568|.056675|.049822|.062664|0 [0, 0]|

**Nominal economics favored immediate diversion.** At a diversion cost of .50 and a four-second overhead, the adaptive and terminal-only policies both diverted all 512 arrivals. They earned 154.4 units over 2,432 seconds. Fixed traction increased average reward from .302 to .459 per arrival but lengthened the cycle from 4.75 to 7.99 seconds. Its reward rate fell by .006004 [.003691, .008305]. Fixed normal and the two-probe sequence also lost throughput. Before terminal handling, the mean modeled damage increments from mandatory normal, traction and sequential probes were .00246, .00463 and .00709. Differences in final damage also include changes in the ensuing terminal decisions.

**Expensive alternative handling favored information acquisition.** At cost .80 the terminal-only policy committed every arrival at 1.50 N per jaw, delivering 404 and failing pickup on 108. Adaptive control began with .35 N traction for every arrival, then stopped after one probe on 510 of 512. It delivered 410, diverted 79 voluntarily, failed pickup on three and dropped 20. Average reward increased from .297 to .424 despite a cycle-time increase from 8.11 to 9.21 seconds. Reward rate increased by 25.8% relative to terminal-only. The higher rate came with more drops, an important trade-off under the assumed salvage schedule.

The high-cost advantage over prescribed fixed traction was smaller, .001466 [.000481, .002524]. Fixed traction used .20 N while the adaptive controller chose .35 N initially. This comparison includes force selection and the decision to continue. It cannot isolate the value of stopping flexibility. The prescribed fixed sequences were not globally optimized. High cost had already been examined during commissioning. This result is a planned follow-up on fresh evaluation draws and does not constitute independent confirmation of an unanticipated effect.

**Long overhead reduced the relative penalty of probing.** At 12 s overhead terminal-only committed all workpieces at 1 N. Adaptive control began with .20 N traction, continued on 37 arrivals and ultimately delivered 292, diverted 210 voluntarily, failed pickup on five and dropped five. Relative to terminal-only it raised average reward from .427 to .475 with a .14 s increase in mean cycle duration. Rate increased by 10.4%. Against fixed traction the difference was .000092 [−.000100, .000321], leaving no clear incremental benefit. Longer overhead reduced absolute rates even as it increased the relative incentive to obtain information.

**Incoming dependence had little effect on the primary decision in the nominal regime.** Setting the latent copula correlation to zero left every adaptive and terminal-only decision unchanged. The paired change in adaptive rate was −.000822 [−.003947, .002138]. Damage draws changed under the new coupling. Mean incoming damage shifted from .20328 to .19741 in this finite bank despite an unchanged marginal law. Fixed N, T and N then T changed 45, 16 and 16 action sequences respectively. All five paired changes in rate included zero. This comparison cannot establish irrelevance of dependence in other regimes.

**Numerical checks.** In the high-cost condition, finer observation partitions raised calibrated adaptive rate from .044651 to .045958 (+2.93%). Realized rate changed by less than .0000001. Three action histories and one outcome changed. The refined advantage over fixed traction was .001566 [.000567, .002647]. In both nominal and high-cost conditions three 128-arrival calibrations preserved all evaluated decisions. The 12-second case was not a refinement treatment. Evaluation intervals exclude uncertainty about the reference plant, omitted invalid trials, calibration, discretization and all uncalibrated industrial assumptions.

**Interpretive boundary.** The experiment supports a conditional economic mechanism. A short, inexpensive diversion can dominate even when probing improves per-item reward. High diversion cost or long fixed overhead can make probing worthwhile. In the two regimes with probing, most decisions used a single traction observation. These results do not demonstrate that a second probe is generally valuable, or that the controller would outperform optimal fixed sequences or industrial practice.

[Methods, exact settings and figure captions](wb1.10.md) · [Full policy results](../../outputs/wb110/summary.csv) · [All paired contrasts](../../outputs/wb110/contrasts.csv)
