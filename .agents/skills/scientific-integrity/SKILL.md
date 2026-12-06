---
name: scientific-integrity
description: Protect mathematical correctness and experimental validity when modifying or reviewing this repository's scientific code.
---

Read the applicable approved specification under `docs/specifications/`. Trace equations into the implementation and check SI units, frames, signs, conventions, initial and boundary conditions, contact transitions, and discontinuities. Check applicable conservation, monotonicity, and boundedness. Use independent analytical references and convergence checks where relevant. Expose consequential ambiguities and obtain the owner's authorization before changing scientific semantics.

Verify that policy inputs exclude privileged plant state and that plant and predictive models can vary independently. Compare policies on comparable scenarios, use common random numbers where compatible, and keep evaluation independent from characterization. Keep synthetic fixtures separate from scientific data. Describe modeling assumptions and calibration limits explicitly. Agreement with an approved mathematical model verifies its implementation. Empirical validation requires independent physical evidence.
