# Repository instructions

- **Simplicity.** Use the smallest architecture that satisfies approved research requirements. Avoid speculative abstractions, frameworks, and optimization.
- **Rigor.** Preserve approved equations, units, conventions, explicit assumptions, reproducible experiments, and meaningful numerical verification.
- **Reliability.** Protect experiment artifacts and completed trial records. Keep failure behavior predictable and distinguish verified results from unverified claims.

The project owner approves mathematical models, scientific assumptions, experiment designs, and consequential architecture decisions. Implement the approved specification. Surface consequential ambiguities and obtain authorization before changing equations, observation availability, economic semantics, outcome definitions, or experimental conditions. Routine reversible implementation choices are delegated. Preserve existing user changes and generated results. Commit only when explicitly requested.

## Invariants

- Keep plant ground truth out of ordinary policy inputs. Configure plant mechanics and controller predictions independently.
- Keep economic settings outside physical characterization identity.
- Make rendering optional and independent of numerical execution.
- Classify infrastructure exceptions separately from physical handling failures. Keep synthetic fixtures out of research inputs and results.
- Preserve explicit configurations, scenario identities, and seed provenance for reproducibility.

Read the applicable [approved specifications](docs/specifications/) before scientific changes. Use the repository skills for [verification](.agents/skills/verification/SKILL.md), [scientific integrity](.agents/skills/scientific-integrity/SKILL.md), and [reliability characterization](.agents/skills/reliability-characterization/SKILL.md) when relevant. Run the relevant tests, `make check`, and affected container smoke commands before reporting completion. Report actual results and skipped checks. The [README](README.md) documents execution commands.

### Execution Environment and SCC Resource Governance

All software development, implementation, testing, verification, debugging, profiling, synthetic experimentation, and container builds must execute locally by default.

The SCC is a restricted production execution environment, not a general-purpose development environment.

Without explicit researcher authorization for a particular workload, agents must not:

- Execute remote computational workloads through SSH.
- Submit SCC batch jobs through qsub or equivalent mechanisms.
- Request interactive SCC compute sessions.
- Launch remote diagnostic or verification workloads.
- Automatically resubmit failed SCC jobs.
- Reestablish remote authentication.

An existing authenticated SSH connection does not constitute authorization to consume remote computational resources.

Before any proposed SCC workload, report:

- Scientific purpose.
- Approved trial-bank identity.
- Number of trials.
- Requested CPU slots.
- Expected occupied core-hours.
- Maximum possible requested core-hours.
- Applicable or assumed SU charge rate.
- Estimated SU consumption.
- Expected execution time.
- Output storage requirements.
- Relevant scientific and computational prerequisites.

Await explicit researcher approval before submission.

The researcher has confirmed the following SCC resource allocation:

| Resource | Value |
|---|---:|
| Personal SU allocation | 500 |
| Reported personal SU balance | 500 |
| Concurrent CPU slots | 32 |
| Shared project SU balance | 4939.7486 |
| Shared project storage available | Approximately 88 GB |
| Account expiration | March 7, 2027 |

These resources must be conserved for both EK505 and ME570.

The provisional EK505 planning ceiling is 50 SU. This is a budgeting assumption, not authorization to consume those resources.

Every completion report must explicitly identify the execution environment used, whether any SCC jobs were submitted, their scheduler identities if applicable, and resulting resource consumption.
