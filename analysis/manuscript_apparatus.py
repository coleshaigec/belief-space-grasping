"""Draw the nominal EK505 apparatus without importing the simulation runtime."""

import argparse
import json
from math import cos, radians, sin, sqrt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Ellipse, FancyArrowPatch, Polygon, Rectangle

from analysis.manuscript_style import STYLE

INK = "#222529"
SECONDARY = "#51575c"
FAINT = "#747b81"
METAL = ("#d9dcde", "#c3c8cc", "#f2f3f4")
PAD = ("#b9c0c6", "#a7afb6", "#d9dee2")
TABLE = ("#e7e9ea", "#dcdfe1", "#f7f8f8")
FRUIT = "#e5e7e9"
CONFIG_FILES = ("cartesian-synthetic.json", "cradle-synthetic.json", "transport17.json")
SIZES = {"single-column": (3.25, 3.94), "double-column": (6.875, 2.04)}
DPI = 600


def read_geometry(directory: Path):
    platform, cradle, transport = (
        json.loads((directory / name).read_text()) for name in CONFIG_FILES
    )
    population = transport["population"]
    a = sum(population["radius"]) / 2
    return (
        platform["platform"],
        platform["path"],
        cradle,
        transport["probe_opening"],
        (a, a * population["aspect_b"], a * population["aspect_c"]),
    )


def cradle_pads(cradle):
    """Centers and half-extents of all four boxes, matching cradle.install."""
    h = cradle["height"] / 2
    for axis, (inner, outer) in enumerate(
        zip(cradle["inner"], cradle["outer"], strict=True)
    ):
        half = [cradle["half_span"], cradle["half_span"], h]
        half[axis] = (outer - inner) / 2
        for sign in (-1, 1):
            center = [0.0, 0.0, h]
            center[axis] = sign * (outer + inner) / 2
            yield center, half


def projection(azimuth, elevation):
    az, el = radians(azimuth), radians(elevation)
    toward_viewer = np.array([cos(az), sin(az), 0])
    right = np.array([-sin(az), cos(az), 0])
    up = np.array([0, 0, cos(el)]) - toward_viewer * sin(el)
    return np.stack((right, up), axis=1), toward_viewer * cos(el)


def line(ax, points, *, color=INK, width=0.55, **kwargs):
    ax.plot(
        *np.asarray(points).T, color=color, lw=width, solid_capstyle="round", **kwargs
    )


def label(ax, x, y, value, *, size=7.3, align="left", weight="normal", **kwargs):
    ax.text(
        x,
        y,
        value,
        fontsize=size,
        color=INK,
        ha=align,
        va="center",
        fontweight=weight,
        **kwargs,
    )


def arrow(ax, start, end, *, color=INK, width=0.75, size=7, style="-|>"):
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle=style,
            mutation_scale=size,
            linewidth=width,
            color=color,
            shrinkA=0,
            shrinkB=0,
            zorder=12,
        )
    )


def box(ax, center, half, project, view, colors=METAL):
    """Project only the three viewer-facing faces of an axis-aligned box."""
    signs = np.where(view < 0, -1, 1)
    for axis in range(3):
        corners = np.ones((4, 3)) * signs[axis]
        other = [i for i in range(3) if i != axis]
        corners[:, other] = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        xy = (center + corners * half) @ project
        ax.add_patch(
            Polygon(
                xy,
                closed=True,
                facecolor=colors[axis],
                edgecolor=INK,
                linewidth=0.60,
                joinstyle="round",
                zorder=2,
            )
        )


def ellipsoid(ax, center, semi, project, *, ghost=False):
    # The singular values of the projected scaled unit sphere give its silhouette.
    axes, radii, _ = np.linalg.svd(project.T * np.asarray(semi))
    angle = np.degrees(np.arctan2(axes[1, 0], axes[0, 0]))
    ax.add_patch(
        Ellipse(
            np.asarray(center) @ project,
            *(2 * radii),
            angle=angle,
            facecolor="none" if ghost else FRUIT,
            edgecolor=FAINT if ghost else INK,
            lw=0.65,
            ls=(0, (2.8, 2.0)) if ghost else "-",
            zorder=2,
        )
    )


def transport_curve(path, center_y, fraction):
    u = np.asarray(fraction)
    return np.stack(
        (
            path["x_start"] + path["length"] * u,
            np.full_like(u, center_y),
            path["z_start"] + 4 * path["height"] * u * (1 - u),
        ),
        axis=-1,
    )


def workstation(ax: Axes, platform, path, cradle, semi, probe_opening):
    """Axonometric view with the commanded jaw-center path in the XZ plane."""
    project, view = projection(-68, 19)
    mx, my = platform["table_center"]
    x0, z0 = path["x_start"], path["z_start"]
    y0 = platform["center_y"]
    xd = platform["destination_x"]
    rz = platform["rail_z"]
    rail = platform["rail_half"]
    jaw = platform["jaw_half"]
    bridge = platform["bridge_half"]
    bridge_z = z0 + jaw[2] + bridge[2]

    box(
        ax,
        (mx, my, -platform["table_half"][2]),
        platform["table_half"],
        project,
        view,
        TABLE,
    )
    # The presentation marking is a conceptual index on the shared modeled table.
    angle = np.linspace(0, 2 * np.pi, 181)
    radius = platform["region_radius"]
    for x in (x0, xd):
        ring = np.column_stack(
            (
                x + radius * np.cos(angle),
                y0 + radius * np.sin(angle),
                np.zeros_like(angle),
            )
        )
        line(ax, ring @ project, color=FAINT, width=0.50, zorder=2)

    for sign in (-1, 1):
        xp = mx + sign * (rail[0] - rail[2])
        box(ax, (xp, y0, rz / 2), (rail[2], rail[1], rz / 2), project, view)
    pads = sorted(cradle_pads(cradle), key=lambda pad: np.dot(pad[0], view))
    for center, half in pads[:2]:
        box(ax, center, half, project, view, PAD)
    pickup_z = cradle["height"] + semi[2] * sqrt(
        1 - (cradle["inner"][0] / semi[0]) ** 2
    )
    jaw_y = probe_opening / 2 + jaw[1]
    box(ax, (x0, y0 + jaw_y, z0), jaw, project, view)
    ellipsoid(ax, (x0, y0, pickup_z), semi, project)
    for center, half in pads[2:]:
        box(ax, center, half, project, view, PAD)
    box(ax, (x0, y0 - jaw_y, z0), jaw, project, view)
    box(ax, (x0, y0, bridge_z), bridge, project, view)
    # The thin vertical stem is visual geometry in the modeled platform.
    r = platform["stem_radius"]
    stem_top = bridge_z + platform["stem_length"]
    left = np.array([-r, 0])
    right = -left
    corners = np.array([(x0, y0, bridge_z), (x0, y0, stem_top)]) @ project
    ax.add_patch(
        Polygon(
            [
                corners[0] + left,
                corners[0] + right,
                corners[1] + right,
                corners[1] + left,
            ],
            facecolor=METAL[2],
            edgecolor=INK,
            linewidth=0.60,
            zorder=2,
        )
    )
    box(ax, (mx, y0, rz), rail, project, view)
    box(ax, (x0, y0, rz), platform["carriage_half"], project, view)
    ellipsoid(ax, (xd, y0, semi[2]), semi, project, ghost=True)

    u = np.linspace(0, 1, 121)
    curve = transport_curve(path, y0, u) @ project
    start = np.searchsorted(
        u, 0.094
    )  # first visible segment beyond the pickup assembly
    line(ax, curve[start:], color=SECONDARY, width=0.88, ls=(0, (4, 2.6)), zorder=5)
    arrow(ax, curve[-7], curve[-1], color=SECONDARY, width=0.85)
    ax.set(xlim=(-0.248, 0.514), ylim=(-0.188, 0.397))
    label(ax, -0.239, 0.375, "(a)   Pickup and transfer", size=8.4, weight="bold")
    label(ax, 0.061, 0.244, "Cartesian stage")
    line(ax, [(0.046, 0.244), (0.012, 0.244)], color=SECONDARY, width=0.50)
    label(ax, 0.020, 0.162, "Transfer after grasp")
    line(ax, [(0.232, 0.144), (0.205, 0.112)], color=SECONDARY, width=0.50)
    label(ax, -0.230, -0.135, "Supported pickup")
    label(ax, -0.230, -0.164, "Indexed feed (conceptual)", size=7.0)
    line(
        ax,
        [(-0.144, -0.114), (-0.121, -0.077), (-0.036, -0.015)],
        color=SECONDARY,
        width=0.50,
    )
    label(ax, 0.351, -0.164, "Receiving surface", align="center")
    line(
        ax,
        [(0.325, -0.140), (0.321, -0.110), (0.286, -0.049)],
        color=SECONDARY,
        width=0.50,
    )

    origin = np.array([-0.202, 0.102])
    for axis, name in enumerate("xyz"):
        tip = origin + 0.064 * project[axis]
        arrow(ax, origin, tip, color=SECONDARY, size=5, width=0.55)
        offset = [(0.013, -0.005), (0.008, 0.018), (0, 0.016)][axis]
        x, y = tip + offset
        label(ax, x, y, f"${name}$", size=7.0, align="center")


def probe_view(ax: Axes, offset, platform, path, cradle, semi, *, traction):
    """Transverse section through the jaws and the two lateral pads."""
    half_width = 0.023  # exaggerated closure for a legible displacement annotation
    initial_half_width = semi[1]
    jaw_depth = platform["jaw_half"][1]
    jaw_height = platform["jaw_half"][2]
    z0 = path["z_start"] + (0.003 if traction else 0)
    inner, outer = cradle["inner"][1], cradle["outer"][1]
    top = cradle["height"]
    center_z = top + semi[2] * sqrt(1 - (inner / half_width) ** 2)
    label(
        ax,
        offset,
        0.107,
        "Traction" if traction else "Compression",
        align="center",
        size=7.75,
        weight="bold",
    )
    line(ax, [(offset - 0.049, 0), (offset + 0.049, 0)], width=0.65, zorder=2)
    for sign in (-1, 1):
        pad_left = offset + min(sign * inner, sign * outer)
        ax.add_patch(
            Rectangle(
                (pad_left, 0),
                outer - inner,
                top,
                facecolor=PAD[2],
                edgecolor=INK,
                lw=0.65,
                zorder=3,
            )
        )
        jaw_left = offset + min(sign * half_width, sign * (half_width + 2 * jaw_depth))
        ax.add_patch(
            Rectangle(
                (jaw_left, z0 - jaw_height),
                2 * jaw_depth,
                2 * jaw_height,
                facecolor=METAL[2],
                edgecolor=INK,
                lw=0.65,
                zorder=3,
            )
        )
        line(
            ax,
            [
                (offset + sign * half_width, z0 - jaw_height),
                (offset + sign * half_width, z0 + jaw_height),
            ],
            width=0.95,
            zorder=4,
        )

    ax.add_patch(
        Ellipse(
            (offset, center_z),
            2 * half_width,
            2 * semi[2],
            facecolor=FRUIT,
            edgecolor=INK,
            lw=0.70,
            zorder=4,
        )
    )
    if traction:
        for sign in (-1, 1):
            contact = offset + sign * (half_width - 0.0026)
            arrow(ax, (contact, center_z), (contact, center_z + 0.028))
        label(ax, offset, -0.013, r"Read $\delta$ and summed", align="center")
        label(ax, offset, -0.024, r"upward jaw force", align="center")
    else:
        for sign in (-1, 1):
            contact = offset + sign * half_width
            ax.plot(contact, center_z, marker="o", color=INK, markersize=1.8, zorder=8)
            arrow(ax, (offset + sign * 0.049, center_z), (contact, center_z))
            label(ax, offset + sign * 0.042, center_z + 0.011, r"$F_n$", align="center")
            edge = offset + sign * half_width
            ref = offset + sign * initial_half_width
            line(
                ax,
                [(edge, 0.044), (edge, 0.058)],
                color=SECONDARY,
                width=0.50,
                zorder=6,
            )
            line(
                ax, [(ref, 0.066), (ref, 0.078)], color=SECONDARY, width=0.50, zorder=6
            )
        arrow(
            ax,
            (offset - half_width, 0.052),
            (offset + half_width, 0.052),
            color=SECONDARY,
            size=5,
            width=0.50,
            style="<->",
        )
        arrow(
            ax,
            (offset - initial_half_width, 0.074),
            (offset + initial_half_width, 0.074),
            color=SECONDARY,
            size=5,
            width=0.50,
            style="<->",
        )
        for value, z in [(r"$d$", 0.059), (r"$d_0$", 0.082)]:
            label(ax, offset, z, value, align="center")
        label(ax, offset, -0.013, r"Read $\delta=d_0-d$", align="center")
        label(ax, offset, -0.024, r"$F_n$ per jaw", align="center")


def cradle_plan(ax, cradle, semi):
    """Shared plan inset showing the entire support footprint."""
    scale = 0.40
    origin = np.array([-0.026, -0.049])
    for center, half in cradle_pads(cradle):
        corner = origin + scale * (np.asarray(center[:2]) - half[:2])
        ax.add_patch(
            Rectangle(
                (float(corner[0]), float(corner[1])),
                2 * scale * half[0],
                2 * scale * half[1],
                facecolor=PAD[2],
                edgecolor=INK,
                lw=0.56,
                zorder=2,
            )
        )
    ax.add_patch(
        Ellipse(
            (float(origin[0]), float(origin[1])),
            2 * scale * semi[0],
            2 * scale * semi[1],
            facecolor="none",
            edgecolor=FAINT,
            lw=0.55,
            ls=(0, (2.6, 2)),
            zorder=3,
        )
    )
    label(ax, -0.007, -0.049, "Four-pad cradle (plan)", size=7.1)


def probes(ax: Axes, platform, path, cradle, semi):
    ax.set(xlim=(-0.118, 0.118), ylim=(-0.064, 0.144))
    label(ax, -0.114, 0.135, "(b)   Supported probing", size=8.4, weight="bold")
    probe_view(ax, -0.057, platform, path, cradle, semi, traction=False)
    probe_view(ax, 0.057, platform, path, cradle, semi, traction=True)
    cradle_plan(ax, cradle, semi)


def apparatus(geometry, layout) -> Figure:
    fig = plt.figure(figsize=SIZES[layout], facecolor="white")
    regions = (
        [(0.015, 0.518, 0.970, 0.474), (0.015, 0.01, 0.970, 0.495)]
        if layout == "single-column"
        else [(0.009, 0.016, 0.473, 0.973), (0.490, 0.016, 0.502, 0.973)]
    )
    overview, detail = (fig.add_axes(region) for region in regions)
    for ax in (overview, detail):
        ax.set_axis_off()
        ax.set_aspect("equal", adjustable="box")
    platform, path, cradle, opening, semi = geometry
    workstation(overview, platform, path, cradle, semi, opening)
    probes(detail, platform, path, cradle, semi)
    return fig


def export_apparatus(config_dir: Path, output_dir: Path) -> None:
    geometry = read_geometry(config_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with matplotlib.rc_context(
        {**STYLE, "svg.fonttype": "none", "svg.hashsalt": "ek505-apparatus"}
    ):
        for layout in SIZES:
            fig = apparatus(geometry, layout)
            stem = output_dir / f"apparatus-{layout}"
            try:
                fig.savefig(stem.with_suffix(".pdf"), metadata={"CreationDate": None})
                fig.savefig(stem.with_suffix(".png"), dpi=DPI)
                fig.savefig(stem.with_suffix(".svg"), metadata={"Date": None})
            finally:
                plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-dir", type=Path, default=Path("configs"))
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/manuscript-final/figures/principal"),
    )
    args = parser.parse_args()
    export_apparatus(args.config_dir, args.output_dir)


if __name__ == "__main__":
    main()
