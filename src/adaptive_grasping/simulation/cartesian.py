# pyright: reportAttributeAccessIssue=false
"""Configurable Cartesian engineering scene. All lengths in metres."""

import math
from dataclasses import dataclass, fields
from typing import Any

import mujoco as mj
import numpy as np

from adaptive_grasping.scenarios import Scenario


@dataclass(frozen=True)
class Axis:
    limits: tuple[float, float]
    mass: float
    kp: float
    kv: float
    force_limit: float


@dataclass(frozen=True)
class Platform:
    dt: float
    gravity: float
    table_center: tuple[float, float]
    table_half: tuple[float, float, float]
    pickup_x: float
    destination_x: float
    region_radius: float
    center_y: float
    initial: tuple[float, float, float]
    rail_z: float
    rail_half: tuple[float, float, float]
    carriage_half: tuple[float, float, float]
    bridge_half: tuple[float, float, float]
    jaw_half: tuple[float, float, float]
    stem_radius: float
    stem_length: float
    x_axis: Axis
    z_axis: Axis
    jaw_axis: Axis
    overview: tuple[float, float, float]
    closeup: tuple[float, float, float]

    @classmethod
    def parse(cls, values: dict[str, Any]) -> "Platform":
        args = values.copy()
        for name in ("x_axis", "z_axis", "jaw_axis"):
            args[name] = Axis(
                **{**values[name], "limits": tuple(values[name]["limits"])}
            )
        for key, value in values.items():
            if isinstance(value, list):
                args[key] = tuple(value)
        return cls(**args)

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, Axis):
                if not all(
                    math.isfinite(x) and x > 0
                    for x in (value.mass, value.kp, value.kv, value.force_limit)
                ) or not (-math.inf < value.limits[0] < value.limits[1] < math.inf):
                    raise ValueError("Invalid axis")
            elif not all(
                map(math.isfinite, value if isinstance(value, tuple) else [value])
            ):
                raise ValueError(field.name)
        if (
            any(
                len(v) != 3
                for v in (
                    self.initial,
                    self.table_half,
                    self.rail_half,
                    self.carriage_half,
                    self.bridge_half,
                    self.jaw_half,
                    self.overview,
                    self.closeup,
                )
            )
            or len(self.table_center) != 2
        ):
            raise ValueError("Invalid coordinate dimensions")
        if (
            min(
                self.dt,
                self.rail_z,
                self.region_radius,
                self.stem_length,
                self.stem_radius,
                *self.table_half,
                *self.rail_half,
                *self.carriage_half,
                *self.bridge_half,
                *self.jaw_half,
            )
            <= 0
            or self.jaw_axis.limits[0] < 0
        ):
            raise ValueError("Invalid dimensions or opening")
        self.targets(*self.initial)

    def targets(
        self, x: float, z: float, opening: float
    ) -> tuple[float, float, float, float]:
        for value, axis in zip(
            (x, z, opening / 2), (self.x_axis, self.z_axis, self.jaw_axis), strict=True
        ):
            if not axis.limits[0] <= value <= axis.limits[1]:
                raise ValueError("Position outside travel limits")
        return x, z, opening / 2, opening / 2


def vec(*values: float) -> str:
    return " ".join(str(float(x)) for x in values)


def scene_xml(c: Platform, scenario: Scenario) -> str:
    """Generate a fresh MJCF with explicit scenario inertia and native defaults."""
    g = scenario.geometry
    mid, y = c.table_center
    h = c.jaw_half[2]
    bridge = h + c.bridge_half[2]
    actuators = []
    x0, z0, half_gap, _ = c.targets(*c.initial)

    def slide(name: str, axis: str, spec: Axis, ref: float) -> str:
        bounds = vec(*spec.limits)
        actuators.append(
            f'<position name="{name}" joint="{name}" kp="{spec.kp}" kv="{spec.kv}" ctrlrange="{bounds}" forcerange="{-spec.force_limit} {spec.force_limit}"/>'
        )
        return f'<joint type="slide" ref="{ref}" name="{name}" axis="{axis}" range="{bounds}"/>'

    horizontal = slide("x", "1 0 0", c.x_axis, x0)
    vertical = slide("z", "0 0 1", c.z_axis, z0)
    jaws = "".join(
        f"""
      <body name="{name}" gravcomp="1" pos="0 {sign * (half_gap + c.jaw_half[1])} 0">
        {slide(name, vec(0, sign, 0), c.jaw_axis, half_gap)}
        <geom type="box" name="{name}" size="{vec(*c.jaw_half)}" mass="{c.jaw_axis.mass}" rgba=".08 .18 .25 1"/>
      </body>"""
        for sign, name in ((-1, "minus_y"), (1, "plus_y"))
    )
    return f"""<mujoco model="Cartesian">
    <option timestep="{c.dt}" gravity="0 0 {-c.gravity}" integrator="implicitfast"/>
    <visual><global offwidth="1280" offheight="720"/><headlight ambient=".45 .45 .45"/></visual>
    <default><default class="visual"><geom contype="0" conaffinity="0" mass="0" rgba=".24 .36 .45 1"/></default></default>
    <worldbody>
      <light pos="{mid} {y} {3 * c.rail_z}" dir="0 0 -1"/>
      <body name="overview_target" pos="{mid} {c.center_y} {c.rail_z / 2}"/>
      <body name="pickup_target" pos="{c.pickup_x} {c.center_y} {c.initial[1]}"/>
      <camera name="overview" pos="{vec(*c.overview)}" mode="targetbody" target="overview_target" fovy="36"/>
      <camera name="closeup" pos="{vec(*c.closeup)}" mode="targetbody" target="pickup_target" fovy="36"/>
      <geom name="table" type="box" size="{vec(*c.table_half)}" pos="{mid} {y} {-c.table_half[2]}" rgba=".75 .81 .84 1"/>
      <geom class="visual" name="pickup" type="cylinder" size="{c.region_radius} .0001" pos="{c.pickup_x} {c.center_y} 0" rgba=".10 .48 .72 1"/>
      <geom class="visual" name="destination" type="cylinder" size="{c.region_radius} .0001" pos="{c.destination_x} {c.center_y} 0" rgba=".12 .66 .47 1"/>
      <geom class="visual" type="box" size="{vec(*c.rail_half)}" pos="{mid} {c.center_y} {c.rail_z}"/>
      <geom class="visual" type="box" size="{c.rail_half[2]} {c.rail_half[1]} {c.rail_z / 2}" pos="{mid - c.rail_half[0] + c.rail_half[2]} {c.center_y} {c.rail_z / 2}"/>
      <geom class="visual" type="box" size="{c.rail_half[2]} {c.rail_half[1]} {c.rail_z / 2}" pos="{mid + c.rail_half[0] - c.rail_half[2]} {c.center_y} {c.rail_z / 2}"/>
      <body name="carriage" gravcomp="1" pos="{x0} {c.center_y} 0">
        {horizontal}
        <geom class="visual" type="box" size="{vec(*c.carriage_half)}" pos="0 0 {c.rail_z}" mass="{c.x_axis.mass}" rgba=".95 .55 .09 1"/>
        <body name="gripper" pos="0 0 {z0}" gravcomp="1">
          {vertical}
          <geom class="visual" type="cylinder" size="{c.stem_radius} {c.stem_length / 2}" pos="0 0 {bridge + c.stem_length / 2}"/>
          <geom class="visual" type="box" size="{vec(*c.bridge_half)}" pos="0 0 {bridge}" mass="{c.z_axis.mass}" rgba=".96 .56 .10 1"/>
          {jaws}
        </body>
      </body>
      <body name="workpiece" pos="{vec(*scenario.position)}" quat="{vec(*scenario.orientation_wxyz)}">
        <freejoint/>
        <inertial pos="0 0 0" mass="{g.mass}" diaginertia="{vec(*g.inertia)}"/>
        <geom name="fruit" type="ellipsoid" size="{vec(g.a, g.b, g.c)}" rgba=".87 .13 .06 1"/>
      </body>
    </worldbody><actuator>{"".join(actuators)}</actuator></mujoco>"""


class Cartesian:
    def __init__(self, config: Platform, scenario: Scenario):
        self.config = config
        self.model = mj.MjModel.from_xml_string(scene_xml(config, scenario))
        self.data = mj.MjData(self.model)
        self.reset()

    def reset(self) -> None:
        mj.mj_resetData(self.model, self.data)
        self.command(*self.config.initial)
        mj.mj_forward(self.model, self.data)

    def command(self, x: float, z: float, opening: float) -> None:
        """Position targets. Opening is the full inside gap, never a force."""
        self.data.ctrl[:] = self.config.targets(x, z, opening)

    def step(self) -> None:
        mj.mj_step(self.model, self.data)
        if self.data.warning.number.any():
            raise RuntimeError("MuJoCo warning during Cartesian step")

    def observe(self) -> dict[str, Any]:
        """Refresh at the current timestamp including acceleration and reaction."""
        m, d = self.model, self.data
        mj.mj_forward(m, d)
        if d.warning.number.any():
            raise RuntimeError("MuJoCo warning during observation")
        contacts = []
        for i, contact in enumerate(d.contact):
            wrench = np.zeros(6)
            mj.mj_contactForce(m, d, i, wrench)
            contacts.append(
                {
                    "geoms": [m.geom(int(j)).name for j in contact.geom],
                    "position": contact.pos.tolist(),
                    "normal": wrench[0],
                    "force_world": (
                        contact.frame.reshape(3, 3).T @ wrench[:3]
                    ).tolist(),
                }
            )
        velocity = np.zeros(6)
        mj.mj_objectVelocity(
            m, d, mj.mjtObj.mjOBJ_BODY, m.body("workpiece").id, velocity, 0
        )
        fruit = d.body("workpiece")
        gap = (
            d.geom("plus_y").xpos[1]
            - d.geom("minus_y").xpos[1]
            - 2 * self.config.jaw_half[1]
        )
        return {
            "time": d.time,
            "dt": m.opt.timestep,
            "targets": d.ctrl.tolist(),
            "q": d.qpos[:4].tolist(),
            "v": d.qvel[:4].tolist(),
            "a": d.qacc[:4].tolist(),
            "opening": float(gap),
            "position": fruit.xpos.tolist(),
            "quaternion": fruit.xquat.tolist(),
            "angular": velocity[:3].tolist(),
            "linear": velocity[3:].tolist(),
            "relative": (fruit.xpos - d.body("gripper").xpos).tolist(),
            "relative_velocity": (
                velocity[3:] - np.array([d.qvel[0], 0, d.qvel[1]])
            ).tolist(),
            "contacts": contacts,
        }
