"""Targeted diagnostic replays. Coordinates chosen after coarse inspection."""

import json

from wb111_design import batch, config, folder, point, principal

if __name__ == "__main__":
    params = principal()
    params["edge"] = point("B", 5 / 12, 0.5)
    jobs = {}
    for n in ["A3", "C3", "T30", "B3", "B1F25", "A3F50", "edge"]:
        for suffix, options in [
            ("fine", {"fine": True}),
            ("", {}),
            ("seed", {"fine": True, "seed": 111091}),
        ]:
            if (
                not suffix
                and n != "edge"
                or suffix == "seed"
                and n not in ("edge", "B1F25")
            ):
                continue
            name = n + suffix
            jobs[name] = config(name, **params[n], **options)
    batch("resolution", jobs)
    coords = []
    for m, xs, ys in [
        ("B", [1 / 4, 5 / 12, 7 / 12, 1], [0.4375, 0.5, 0.625]),
        ("C", [0.3125, 0.4375, 0.625, 0.875, 1.125], [0.2, 0.3, 0.4]),
        ("D", [0.625, 1.125, 1.875], [0.4375, 0.625]),
    ]:
        for x in xs:
            for y in ys:
                if m == "B" and x == 1 and y == 0.5:
                    continue
                coords.append([m, x, y, "edge" + str(len(coords))])
    (folder / "midpoints.json").write_text(json.dumps(coords, indent=1))
    batch(
        "edges", {n: config(n, small=True, **point(m, x, y)) for m, x, y, n in coords}
    )
