# When does probing pay?

This exploratory numerical investigation prices workstation occupancy, commercial downgrading and direct consequences separately. All rates below use normalized value per modeled second. Commercial schedules and penalties are assumptions. The robot must attempt a grasp. A higher reward rate alone establishes neither safer handling nor more deliveries.

## Gross preservation versus net reward

The independent audit reconstructs gross rates from individual commercial values in 37 earlier treatments. In seven, adaptive operation probed and improved the sample net rate over immediate grasp. Five had **lower** gross commercial value per second. The table uses adaptive minus immediate. Avoided cost has the opposite sign to expenditure. There was no direct drop charge. Differences reflect realized policies held fixed for this accounting identity. New cost experiments below reoptimize.

|Condition|Gross rate change|Failed-pickup cost avoided per second|Net change|
|---|---:|---:|---:|
|A3F25|+.005487|.000436|+.005923|
|A3F50|−.015626|.019366|+.003740|
|B1F25|−.013683|.019079|+.005396|
|B3|−.005443|.010125|+.004682|
|B3C1|−.007837|.010222|+.002385|
|B3C3|−.015773|.021654|+.005881|
|B3F50|+.000415|.000434|+.000849|

The largest preservation signal in gross rate occurs for mixed produce at quarter tolerance. A positive gross rate change combines time and product value. Consult gross value per arrival and stage-specific loss alongside it. Workstation throughput counts every completed cycle, including failures. Successful delivery throughput counts only intended deliveries over the same time. The acid.csv table distinguishes them. The decomposition figure separates the time term from per-arrival changes.

## Failure consequences

Under zero direct penalty for either loss route, all five focal adaptive controllers committed immediately. With a .25 failed-pickup penalty alone, only mixed quarter-tolerance produce continued to justify probing among these cases. Consequently the original net gains cannot be generalized to a cost-free alternative process. The policy can alter the grasp and thus the mix of failures and drops. Additional direct charges on drops are separate from the unchanged six-second station route.

When incoming damage is uniform on [.2,.6] and the last threshold is .15, every workpiece already has gross value .05. With both fees at .50 the realized immediate rate was −.002942 and two compulsory traction measurements achieved −.002107. The adaptive controller also used two probes. With negative expected net returns a longer denominator can improve the ratio even when each arrival loses money. No commercial value can be preserved here. These negative-rate cases should not be interpreted as positive productivity or evidence that prolonged sensing improves product quality.

For mixed quarter tolerance at .25 failure cost, adaptive minus immediate was +.002229 [.000713,.003671]. At .50 failure and zero direct drop cost its +.005923 included a +.006501 gross per-arrival contribution at adaptive duration and −.000579 from time. Failure incidence contributed zero to that decomposition. In contrast, pristine quarter tolerance had a −.007815 commercial contribution, +.014755 from failure avoidance and −.001545 from time. This is the clearest contrast between preservation and penalty avoidance.

Charging .50 for drops at .50 failure cost reduced the previously damaged nominal-tolerance advantage from .004682 to .001588 [.000313,.002887]. Pristine and mixed quarter-tolerance gains over immediate handling remained +.005513 and +.005611 approximately. Neither direct penalty is externally calibrated. Joint cases include zero failure with .50 drop and .25 for both, in addition to single-factor sweeps. See metrics.csv for actual exposure to each route and contrasts.csv for paired differences. Rates conditional on a particular fee schedule should be compared within that schedule.

## Quality shifts the range of valuable information

At the original .50 failure and zero drop charges, the default numerical controller probed pristine arrivals only at λ=.25, mixed arrivals at .25,.375,.50 and previously damaged arrivals at .50 through 1.25 inclusive on the .125 grid. All other tested levels produced immediate commitment in those respective populations. The damaged response is nonmonotone. At the lower end there is little commercial value left to protect. At the upper end the grading schedule gives more tolerance for direct handling. The previously damaged gain was about .0061 at .875 but only .0013 at 1.25, where its interval included zero. Threshold proximity is a population mechanism. Individual incoming damage was hidden.

The damaged four-point cross-check at .25,.50,1,1.50 removes that interior band with zero failure and drop charges. With both charges .50 the adaptive policy uses two probes at .25 and .50, roughly one at 1 and none at 1.50. Thus the nonmonotonicity depends on the penalty schedule. This cross-check does not establish every intermediate switch. Finer observation cells also changed the pristine .375 and mixed .625 decisions from immediate to probing. At mixed .625 the refined realized advantage was −.000341 [−.002142,.001461]. These are uncertain numerical boundaries.

## Time and mechanical uncertainty

At quarter tolerance the pristine controller used 582, 559, 539 and 514 probes per 512 arrivals as noncontact duration rose from zero to .5, 1.5 and 3 seconds. Mixed counts were 515, 514, 513 and 512. The first traction measurement persisted. At three seconds the pristine comparison with immediate grasp was +.001589 [−.000850,.004005]. The mixed comparison remained about +.00374. Increasing fixed overhead from .5 through 4 to 12 seconds instead increased pristine totals from 549 through 582 to 626, consistent with amortization. The mixed totals changed little at 514, 515 and 518. Contact mechanics did not change.

Increasing joint uncertainty from low through moderate to high increased pristine mean counts from 0 to 1.088 and 1.137. Corresponding advantages were 0, .003768 and .005396. Mixed mean counts fell from 1.113 to 1.006 and 1.006 while gains rose from .003182 to .004583 and .005923. Both prior dispersions varied together. These contrasts cannot identify a single causal mechanical parameter. Halving versus doubling observation SD gave pristine gains of .006699 versus .003381. The most precise sensor did not induce the most probes. In the nominal mixed case a compulsory optimized one-probe policy removed 2.131 bits on average yet lost .003862 per second versus immediate grasp.

## Is adaptive continuation worth it?

The strongest illustrative case is pristine quarter tolerance with .50 failed-pickup cost and no direct drop cost. All 512 received a .20 N traction probe. Of these 442 stopped and 70 continued, 46 with compression and 24 with traction. Adaptive gained .005396 [.003194,.007609] over immediate grasp and .000831 [.000186,.001542] over the calibration-selected fixed policy. Refinement gave 73 continuations and a .001052 [.000405,.001765] incremental gain. Most of the gain therefore came from permitting one measurement. For mixed quarter tolerance the default incremental estimate was −.000009.

Under both .50 charges in the pristine case, refinement switched the selected fixed force from .35 to .20 N and reversed the incremental estimate from −.000644 [−.001339,.000019] to +.000671 [−.000001,.001398]. Neither excludes zero. Under both fees for mixed quarter tolerance the refined controller underperformed fixed probing by .000872 [.000171,.001598] in this sample. Calibration optimizes a partition approximation. Continuous observations, independent evaluation and selection among near ties can change rankings. These paired 95% intervals describe evaluation uncertainty conditional on the learned policies. They do not cover calibration, numerical resolution, transport uncertainty or stylized assumptions. There is no multiplicity correction. This exploratory evidence supports selective continuation in particular regimes only.

## Figure sequence

Lead with commercial-tolerance and information-value to show where experimentation occurs and when it pays. Use failure-penalty and economic-components to distinguish two mechanisms. Use adaptive-continuation to show the smaller incremental gain. Include probing-regime as a diagnostic overview if space permits, explicitly identifying its 6/24 samples per point and fixed-width incoming distributions. The supplement includes time, noise, prior, drop, calibration, partition and independent physical context. The figure index maps filenames to data and functions.
