# Phase 2.2 contact and reuse feasibility

These measurements use disposable single-interface fixtures with synthetic values. They do not establish research geometry, material calibration, or a physical handling criterion. The experiments ran headlessly on Linux ARM64 with MuJoCo 3.17.0.

At 2 mm imposed compression, the approved SLS predicted a per-interface force of 2.000 N initially and 1.367 N after a 0.4 s hold.

| Fixture | Initial → final normal (N) | Initial → final saturated tangential force (N) |
|---|---:|---:|
| Native contact only | 2.276 → 2.276 | 0.910 → 0.910 |
| Native contact plus SLS-magnitude external load into interface | 3.914 → 3.395 | 1.566 → 1.358 |
| Explicit SLS normal force and scalar joint friction set to μF_SLS | 2.000 → 1.367 | 0.800 → 0.547 |

External load and native reaction were distinct. A free normal DOF reached force balance under low tangential load, while a larger tangential load caused loss of contact in that fixture. The scalar proxy matched its specified cap across 1, 2, and 3 mm holds and gave zero friction at zero SLS force. Under a 0.8 N cap, a 1.0 N load produced sliding and saturated friction. Sub-cap loading exhibited small drift. The proxy constrains one joint direction and did not verify a general contact cone.

Model reuse passed A → B → A and fresh-model comparison bitwise for the checked positions, velocities, and constitutive state. Reuse reset MuJoCo data, restored the modified joint friction field, and recreated the constitutive state. Compile plus allocation took about 1.03 ms, versus 5.14 µs for reset, field restoration, and forward. Native stepping measured about 271,000 steps/s and the proxy with Python SLS propagation about 94,800 steps/s. These rates do not predict research-scene throughput.

The [disposable scripts](../../experiments/contact-feasibility/) use the repository's Python environment. From the repository root, run `MUJOCO_GL=disable uv run --locked python experiments/contact-feasibility/probe.py` and `MUJOCO_GL=disable uv run --locked python experiments/contact-feasibility/reuse_and_slip.py`. The second also exercises bounded slip and setup-cost measurements.
