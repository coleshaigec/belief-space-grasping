"""Diagnostic replays of coarse C and D points with full-size independent populations."""

from wb111_design import batch, config, point

if __name__ == "__main__":
    jobs = {}
    for m, x, y in [("C", 1, 0.3), ("D", 2, 0.5)]:
        for fine in [False, True]:
            name = "target" + m + ("fine" if fine else "")
            jobs[name] = config(name, fine=fine, **point(m, x, y))
    batch("resolution", jobs)
