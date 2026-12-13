"""Publication settings. Apply with matplotlib.rc_context."""

SINGLE = (3.45, 2.55)
DOUBLE = (7.05, 3.05)
COLORS = ("#1366a4", "#c75717", "#007869", "#8049a1", "#536370")
POPULATIONS = {
    "Pristine": 0,
    "Mixed": 1,
    "Damaged": 2,
    "B1F25": 0,
    "A3F25": 1,
    "B3": 2,
    "A3": 4,
    "A3F50": 3,
}
POLICIES = {"P0": 4, "P1": 0, "P2": 3, "P3": 2, "P4": 1}
MARKERS = ("o", "s", "^", "D", "v")
LINES = ("-", "--", "-.", ":", (0, (6, 2)))
STYLE: dict = {
    "font.size": 9,
    "axes.labelsize": 9,
    "axes.titlesize": 9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.65,
    "axes.edgecolor": "#617483",
    "legend.fontsize": 8,
    "legend.frameon": False,
    "legend.columnspacing": 1.3,
    "lines.linewidth": 1.55,
    "lines.markersize": 5,
    "pdf.fonttype": 42,
    "font.family": "DejaVu Sans",
    "savefig.dpi": 400,
}
