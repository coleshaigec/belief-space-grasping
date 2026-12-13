# WB1.7b readiness record

Local qualification on main from 10f20ec0c034e05c8dc15a76aa4ce7bd07c27976. That commit already contains WB1.7a. Retain its limits, including the unresolved positive normal-compression prediction bias. No controller changes, comparative experiment, calibration, new material model or remote execution.

[Candidate decision register and timing](../specifications/reliability-characterization.md) · [Local evaluator](../../experiments/volumetric/transport17.py) · [Approval-gated launch procedure](../wb17b-launch.md)

## Local physical evidence

[check17.py](../../experiments/volumetric/check17.py) ran three deterministic synthetic trajectories. The first pair used characterization seed 1707 index 0 and the weak pickup used seed 1708 index 1. Initial positive x offsets +.140098 and +.173839 mm. These fixtures are disjoint from proposed trial banks. The last two rows are replays of existing WB1.7a traces. All forces in N per jaw. Reported seconds are measured protocol occupancy including actual simulated return where present. Complete failure-route times await the overlay. No economic reward or failure frequency is inferred.

|Case|k, μ, Fg|History|Outcome|ΔLn s|ΔLs mJ|P seconds|Min clearance mm|
|---|---|---|---|---:|---:|---:|---:|
|strong|1500,.6,1.5|none|SUCCESS|.082485072|.475700|3.75|8.77576|
|contrast|1500,.6,1.5|T .20|SUCCESS|.082407342|.472481|3.75|8.77642|
|weak|500,.2,.50|none|FAILED|.001463986|.009751|2.75|8.80000|
|historical low|500,.2,.50|N,T|FAILED|.001381315|.009010|2.75|8.79920|
|historical large|750,.3,1|N,T|FAILED|.018342197|4.191811|2.75|8.79840|

Historical low aborted at .64025 s, maximum settled rise .04358 mm and final support .58033 N. Historical large aborted at .80950 s, maximum rise 1.18086 mm and final support .65309 N. Brief support losses in large did not establish a 5 mm lift. Both ended supported near pickup without qualifying lift. The new weak case also aborted at .64025 s, with maximum settled rise .000512 mm. The programmed WB1.4 latch requires both reactions above .5 N before .64 s. Commands near .5 N can fail this screen even with some contact. This is protocol-dependent and retained in the evidence.

Precommitment COM in mm (before P settling) was (.14010,−.02010,22.5000) for strong and (−.15111,−.11345,21.11628) for contrast. The weak case started at (.17384,.09916,22.5000). Unprobed cases had relaxed memory and zero exposure. Contrast entered P with replayed x=.025847 mm, bond memory norm .00012752 m, Ln=.000099163 s and Ls=.001285406 J. Physical state evolved continuously throughout the extra 1.63 s probe and subsequent P. Both transfers reached about 120.53 mm peak COM height. Relative changes in P increments were about −.094% normal and −.677% jaw work. One contrast cannot establish history independence.

**Keep .20 N supported traction provisionally in the pilot.** At 54 mm approach, grip was bilateral at stroke onset. Upward stroke support stayed ≥.34570 N, COM vertical range .05335 mm, bilateral coverage 93.583%, longest loss .50 ms, integrated load-weighted slip 2.717 mm and numerical work .63913 mJ. Final probe jaw reactions were zero. Combined with WB1.7a near_low this supports feasible supported sliding at two different mechanical extremes. Do not assume continuously bilateral sliding. Keep .35 N as the alternative. Mesh-dependent work and hypothetical sensor noise remain separate. See outputs/wb17b/results.jsonl for all precommitment diagnostics and scenario IDs.

## Independent checks

* [Classifier fixtures](../../tests/test_delivery17.py) supply 11,000 samples per P. The analytic carry has z=.02+.4u(1−u) m, x=.3u and u clipped from (t−.7)/.9. Intended supported delivery and controlled release into destination before touchdown both give SUCCESS despite slip. Removing jaw control over samples 4200–4299 while unsupported gives DROP including a case that recovers by delivery. A 1 mm, 4 ms excursion with abort gives FAILED. Invalid clearance, interference, missing return, post-release roll-out, NaN and truncation raise InvalidExecution. All exact categorical checks passed. No new physical drop was deliberately induced.
* Synthetic seconds (reset, diversion, failed return, drop return, cleanup)=(.25,.50,.75,1,2) give delivery 4, failed pickup 4.25, drop 6 with either tested return status and voluntary diversion .75. These binary-exact test numbers are not recommendations for production durations.
* 150 cells each with the same 20 distinct IDs. Extension to 21 preserves the original 3,000 trial prefix. Four-worker interleaved pilot fixture rejects missing or changed parts and incompatible image, and repeated task execution resumes. A separately tagged synthetic one-scenario tensor exercises the population adapter, counts, joint-row validation, missing/duplicate rejection and production-source rejection. These are local software checks only.
* Reproduce stored evidence from the review root using `PYTHONPATH=experiments/volumetric .venv/bin/python outputs/wb17b/final/verify.py`. It regenerates both candidate files and passes the three stored simulator outputs through the evaluator wrapper in place of another integration. The two historical traces use the same record extractor. All five agree exactly. Physical loops took 5.77, 9.01 and 3.58 local seconds for strong, contrast and weak respectively, excluding setup and final serialization.

## Proposed resource disclosure

Pilot purpose is to verify the physical outcome rules, repeatability, support, near-retention cases, history contrast, runtime and storage in the eventual target image. Principal purpose is population-averaged joint characterization. Both are pending approval. Candidate identities below are SHA-256 of the plans. The final job bank must additionally bind a verified SIF and be reported before submission.

|Plan|Characterization seed|Workpiece-bank SHA-256|Candidate SHA-256|
|---|---:|---|---|
|Pilot|1717|dee188cef78ed9ee51fd222c97f9c3c595347c72039fea6706487beeed8ffe1c|394fa5beb883e378bee9b11321c9eb076bf4ba21156f897e4011081ed4207046|
|Principal|1718|e56b97f22aaaf4a60099d74bd855f27b1a4452dd6f8a962851a4bd20cd064c43|20f655003587d89925cd1aecc9126e5f1d667919c37be3d33c48ae4a5fc1d68b|

Pilot uses two independent workpieces at each of (500,.2,1.5), (500,.6,.75), (1500,.2,2), (1500,.6,1), (1000,.4,1.25), (1500,.6,1.5). Repeat the first and last with preceding T=.20 N. The nominal static two-jaw limit mg/(2μ) motivates near-threshold coverage. It cannot predict retention on the accelerating trajectory. The principal grid is the full [configured](../../configs/transport17.json) 5×5×6 with no probe history.

|Plan|Trials|Single-slot tasks × wall|Concurrency|Expected occupied core-h|Maximum requested core-h|Expected SU at unit rate|Elapsed excluding queue|
|---|---:|---|---:|---:|---:|---:|---|
|Pilot|16|4 × 300 s|4|.1556|.3333|.1556|~155 s|
|Principal|3000|150 × 900 s|16|25.2083|37.5000|25.2083|~101 min|

The [historical WB1.5a](wb1.5a.md) SCC P loop took 13.97 s. For planning allow 30 s for P with diagnostics and return, 45 s for TP and 5 s per worker startup. These are conservative assumptions, not new SCC measurements. Pilot occupancy is 12×30+4×45+4×5=560 slot-seconds. Principal occupancy is 3000×30+150×5=90,750 slot-seconds. At full concurrency principal needs ten waves of up to 605 s. Queue delay, fair share and partial dispatch can extend elapsed time. Combined request 136,200 core-seconds (37.8333 core-hours), maximum 37.8333 SU only under the assumed 1 SU per occupied core-hour. Recompute at the confirmed charge rate and after the pilot. No billed amount is known for a future job.

Reserve 10 MB pilot and 100 MB principal project output space for compact shards and scheduler logs, plus ~1 GB for the private archive and SIF based on prior deployment. Allow at least 50 MB transient local space per slot for one trial and separate scratch for conversion. No persistent per-step telemetry in the proposed array. These are estimates, not measured quotas. One-shot schedule guards apply per deployment directory. No SCC merge allocation, automated retry or extra verification job is included.

### Researcher decisions

Approve provisional predicates and treatment of ambiguous endpoints, the weak T pilot and its contact limitations, the exact banks and physical version, and the five timing inputs before conversion to a complete economic artifact. Approve deployment and pilot independently of full characterization. Check current SCC balances, rate, storage and queue conditions. Inspect pilot classifications including invalid executions, trajectory plausibility and measured costs before releasing principal work. Preserve resources for ME570. The 50 SU planning ceiling grants no execution permission.
