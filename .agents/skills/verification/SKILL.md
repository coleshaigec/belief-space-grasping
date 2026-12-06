---
name: verification
description: Verify changes to this repository's code, configuration, packaging, simulation integration, or runtime infrastructure.
---

Inspect the actual diff, applicable approved specifications, existing tests, and affected invariants. Identify likely regressions along the real execution path. Run the relevant existing tests and add focused cases for reproducible defects or consequential gaps. Run `make check` and the applicable reference container smoke targets when runtime behavior changes. Use fresh output paths and protect prior results.

Record exact commands, exit statuses, and salient results. Separate static inspection, unit and analytical numerical verification, integration checks, and empirical scientific validation. Passing lint, formatting, and typing establishes static quality only. Report checks skipped, environment blockers, and residual uncertainty. Preserve test strength, numerical tolerances, diagnostics, and approved scientific requirements when diagnosing failures.
