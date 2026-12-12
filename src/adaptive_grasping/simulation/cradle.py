"""Operating envelope for the indexed pickup fixture (SI units)."""

import math
from xml.etree import ElementTree as ET

from adaptive_grasping.mechanics import finite

PRECLOSURE = 0.060
MIN_Z = 0.050


def clearance(
    command_z: float,
    actual_z: float,
    half_height: float = 0.035,
    pad_height: float = 0.0062,
) -> float:
    if not MIN_Z <= finite(command_z, "jaw center target") <= 0.185:
        raise ValueError("Outside verified cradle command domain")
    gap = finite(actual_z, "jaw center") - half_height - pad_height
    if not gap > 0:
        raise ValueError("Cradle clearance lost")
    return gap


def compression(center_distance: float, thickness: float, envelope: float) -> float:
    """Diametral closure. Thickness is the full thickness of one of two equal jaws."""
    if (
        not 0
        < finite(thickness, "jaw thickness")
        <= finite(center_distance, "jaw centers")
        or finite(envelope, "width") <= 0
    ):
        raise ValueError("Invalid jaw geometry")
    return envelope - (center_distance - thickness)


class Cradle:
    """Resolve geometry from the compiled axis-aligned Cartesian apparatus."""

    def __init__(self, m):
        self.jaws = tuple(m.geom(name).id for name in ("minus_y", "plus_y"))
        self.pads = {
            m.geom(f"cradle_{i}_{sign}").id for i in (0, 1) for sign in (-1, 1)
        }
        self.top = max(float(m.geom_pos[j, 2] + m.geom_size[j, 2]) for j in self.pads)
        self.half = max(float(m.geom_size[j, 2]) for j in self.jaws)
        if not math.isclose(self.top, 0.0062, abs_tol=1e-12) or not math.isclose(
            self.half, 0.035, abs_tol=1e-12
        ):
            raise ValueError("Unverified apparatus dimensions")
        self.minimum = math.inf

    def command(self, d, x, z, opening):
        clearance(z, z, self.half, self.top)
        if not -0.045 <= x <= 0.345 or not 0.01 <= opening <= 0.13:
            raise ValueError("Invalid carriage or opening target")
        d.ctrl[:] = x, z, opening / 2, opening / 2

    def monitor(self, d):
        for j in self.jaws:
            self.minimum = min(
                self.minimum,
                clearance(d.ctrl[1], float(d.geom_xpos[j, 2]), self.half, self.top),
            )
        for contact in d.contact:
            if set(contact.geom) & self.pads and min(contact.geom) >= 0:
                raise ArithmeticError("Unexpected rigid contact with cradle")


def install(tree, c):
    world = tree.find("worldbody")
    table = tree.find(".//geom[@name='table']")
    h = c["height"] / 2
    for axis, (a, b) in enumerate(zip(c["inner"], c["outer"], strict=True)):
        if not 0 < a < b or min(h, c["half_span"]) <= 0:
            raise ValueError("Invalid pad dimensions")
        for sign in (-1, 1):
            pos = [0.0, 0.0, h]
            size = [c["half_span"], c["half_span"], h]
            pos[axis] = sign * (a + b) / 2
            size[axis] = (b - a) / 2
            attr = {
                key: table.attrib[key]
                for key in ("priority", "friction", "solref", "solimp")
            }
            ET.SubElement(
                world,
                "geom",
                name=f"cradle_{axis}_{sign}",
                type="box",
                pos=" ".join(map(str, pos)),
                size=" ".join(map(str, size)),
                rgba=".08 .55 .48 1",
                **attr,
            )
