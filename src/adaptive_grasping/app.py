from collections.abc import Callable
from dataclasses import dataclass

from adaptive_grasping.simulation.mujoco_adapter import MuJoCoAdapter


@dataclass
class Application:
    simulator: MuJoCoAdapter

    def run(
        self,
        steps: int = 1000,
        *,
        check_interrupted: Callable[[], None] | None = None,
        on_state: Callable[[], None] | None = None,
    ) -> None:
        self.simulator.reset()
        if on_state is not None:
            on_state()

        for _ in range(steps):
            if check_interrupted is not None:
                check_interrupted()
            self.simulator.step()
            if on_state is not None:
                on_state()
