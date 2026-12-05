# pyright: reportAttributeAccessIssue=false

import time
from pathlib import Path

import mujoco


class MuJoCoAdapter:
    def __init__(self, model_path: Path) -> None:
        self.model = mujoco.MjModel.from_xml_path(str(model_path))
        self.data = mujoco.MjData(self.model)

    def reset(self) -> None:
        mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_forward(self.model, self.data)

    def step(self) -> None:
        mujoco.mj_step(self.model, self.data)

    def view(self, steps: int = 1000) -> None:
        """Run a simulation with an interactive viewer."""

        import mujoco.viewer

        self.reset()

        with mujoco.viewer.launch_passive(
            self.model,
            self.data,
        ) as viewer:
            for _ in range(steps):
                if not viewer.is_running():
                    break

                start = time.monotonic()

                self.step()
                viewer.sync()

                # Pace the simulation to approximately real time.
                elapsed = time.monotonic() - start
                remaining = self.model.opt.timestep - elapsed

                if remaining > 0:
                    time.sleep(remaining)
