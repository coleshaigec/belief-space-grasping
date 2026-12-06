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
