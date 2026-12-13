"""Preserve selected legacy plates and assemble checked manuscript archives."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
from PIL import Image, ImageChops

from analysis.manuscript_apparatus import CONFIG_FILES, SIZES
from experiments.wb112_submit import archive, consolidate

LEGACY = {
    "S110-unrestricted": (
        "outputs/wb110",
        "02-cost",
        ("cost15", "nominal", "cost80"),
        "Unrestricted WB1.10 comparisons with voluntary diversion available, at three diversion-cost values. Intervals describe evaluation sampling uncertainty.",
    ),
    "S111-susceptibility": (
        "outputs/wb111",
        "04-susceptibility",
        ("C1", "A3", "C3", "C4", "C5"),
        "WB1.11 mechanical damage susceptibility contrasts. Tick pairs give normal and abrasion coefficient multipliers. Vertical intervals give marginal rate uncertainty.",
    ),
    "S111-grade-multipliers": (
        "outputs/wb111",
        "10-severity",
        ("mild", "A3", "severe"),
        "WB1.11 alternative commercial grade values. Mild, nominal and severe schedules vary the value of damaged produce and drop salvage.",
    ),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_plates(root):
    directory = root / "plates"
    directory.mkdir(exist_ok=True)
    manifest = {}
    for name, (source, figure, ids, caption) in LEGACY.items():
        old = Path(source)
        for ext in ("pdf", "png"):
            shutil.copyfile(
                old / "figures" / f"{figure}.{ext}", directory / f"{name}.{ext}"
            )
        key = "treatment" if name.startswith("S110") else "id"
        summary = pd.read_csv(old / "summary.csv").loc[
            lambda d, key=key, ids=ids: d[key].isin(ids)
        ]
        if key == "treatment":
            contrasts = pd.read_csv(old / "contrasts.csv").loc[
                lambda d, key=key, ids=ids: d[key].isin(ids)
            ]
            source_data = pd.concat(
                [
                    summary[[key, "policy", "rate", "lower", "upper"]].assign(
                        statistic="realized rate"
                    ),
                    contrasts[[key, "comparator", "difference", "lower", "upper"]]
                    .rename(columns={"comparator": "policy", "difference": "rate"})
                    .assign(statistic="adaptive contrast"),
                ],
                ignore_index=True,
            )
        else:
            source_data = summary[
                ["id", "policy", "probe_count", "downgrade", "rate", "lo", "hi"]
            ].copy()
            settings = []
            for tag in ids:
                ledger = old / "main" / tag / "production-experiment.json"
                cfg = json.loads(ledger.read_text())["config"]
                settings.append(
                    {
                        "id": tag,
                        **{k: cfg["tiers"][k] for k in ("v2", "v3", "v4")},
                        **{k: cfg["mechanics"][k] for k in ("beta", "eta")},
                    }
                )
            source_data = source_data.merge(
                pd.DataFrame(settings), on="id", validate="many_to_one"
            )
        source_data.to_csv(directory / f"{name}.csv", index=False)
        manifest[name] = {
            "caption": caption,
            "source": f"{source}/figures/{figure}",
            "source_tables": [
                f"{source}/summary.csv",
                *([f"{source}/contrasts.csv"] if key == "treatment" else []),
            ],
            "archived_plate": True,
            "hashes": {
                ext: digest(directory / f"{name}.{ext}")
                for ext in ("pdf", "png", "csv")
            },
        }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def regenerate(instructor, report, *, apparatus_only=False):
    guard = """
import sys,runpy

def offline(event,args):
    if event.startswith('socket.') or (event=='import' and args[0].split('.')[0] in ('mujoco','adaptive_grasping','experiments')):
        raise RuntimeError(event)

sys.addaudithook(offline)
sys.argv=sys.argv[1:]
entry = sys.argv[0]
if entry.endswith('.py'):
    runpy.run_path(entry, run_name='__main__')
else:
    sys.path.insert(0, '.')
    runpy.run_module(entry, run_name='__main__')
"""
    lines = []
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(instructor) as bundle:
        base = Path(tmp)
        bundle.extractall(base)
        expected = json.loads((base / "figures/manifest.json").read_text())
        env = {
            k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")
        }
        env["MPLBACKEND"] = "Agg"
        env.setdefault("MPLCONFIGDIR", str(base / ".mpl"))
        if (base / "configs" / CONFIG_FILES[0]).exists():
            command = [
                sys.executable,
                "-I",
                "-c",
                guard,
                "analysis.manuscript_apparatus",
                "--output-dir",
                "apparatus",
            ]
            subprocess.run(command, cwd=base, env=env, check=True)
            for layout in SIZES:
                for ext in ("pdf", "png", "svg"):
                    name = f"apparatus-{layout}.{ext}"
                    old = base / "figures" / "principal" / name
                    new = base / "apparatus" / name
                    assert new.read_bytes() == old.read_bytes(), name
            lines.append(
                "apparatus: both vector PDFs, PNGs and editable SVGs match byte for byte"
            )
        entries = [
            ("analysis/generate_manuscript_figures.py", "modular"),
            ("generate_manuscript_figures.py", "standalone"),
        ]
        for script, tag in [] if apparatus_only else entries:
            if tag == "standalone":
                shutil.rmtree(base / "analysis")
            command = [
                sys.executable,
                "-I",
                "-c",
                guard,
                script,
                "--commission",
                "--results-dir",
                "data",
                "--output-dir",
                tag,
            ]
            subprocess.run(command, cwd=base, env=env, check=True)
            actual = json.loads((base / tag / "manifest.json").read_text())
            assert actual == expected
            for entry in expected.values():
                new = base / tag / entry["file"]
                old = base / "figures" / entry["file"]
                assert (
                    new.with_suffix(".csv").read_bytes()
                    == old.with_suffix(".csv").read_bytes()
                )
                pdf = new.with_suffix(".pdf").read_bytes()
                assert pdf.startswith(b"%PDF") and b"%%EOF" in pdf
                assert b"/Subtype /Image" not in pdf, new
                with (
                    Image.open(new.with_suffix(".png")) as actual_png,
                    Image.open(old.with_suffix(".png")) as original_png,
                ):
                    assert (
                        actual_png.size == original_png.size
                        and min(actual_png.size) >= 900
                    )
                    assert (
                        ImageChops.difference(
                            actual_png.convert("RGB"), original_png.convert("RGB")
                        ).getbbox()
                        is None
                    )
            lines.append(
                f"{tag}: {len(expected)} manifests, source CSVs, vector PDFs and PNG pixel comparisons passed"
            )
    report.write_text("\n".join(lines) + "\n")


def write_index(root, *, destination=None, pdf_only=False):
    manifest = json.loads((root / "figures/manifest.json").read_text())
    links = {
        "A-preservation": "Commercial preservation (finding 2, T2)",
        "B-tolerance": "Commercial tolerance and the valuation floor (finding 3, T5)",
        "C-mechanical-value": "Mechanical uncertainty and economic value (findings 1 and 3, T1)",
        "E-stopping": "Observation-dependent stopping (finding 4, T4)",
        "F-decision-relevance": "Residual uncertainty and action separation (finding 4, T4)",
        "G-modalities": "Economic mechanisms of second-probe modalities (finding 5, T4)",
        "H-opportunity-cost": "Reoptimized time and continuation (finding 7, T6)",
        "S-mechanical-expenditure": "Time spent probing across mechanical priors (finding 3)",
        "S-signed-continuation": "Signed continuation advantage in reading space (finding 4)",
        "S-modality-workpieces": "Individual tradeoffs by second-probe modality (finding 5)",
        "S-time-regions": "Stopping regions under reoptimized time costs (finding 7)",
        "S-blind-informed": "Observation value and blind intervention (finding 6, T4)",
        "retention": "Physical characterization underpinning handling outcomes (T1–T3)",
        "noise": "Observation precision and probe expenditure (findings 3 and 7)",
        "failure-penalty": "Reoptimized failed-pickup cost sensitivity (finding 3, T5)",
        "drop-penalty": "Reoptimized direct drop fee sensitivity (findings 3 and 7, T5)",
        "common-time": "Common station overhead and probe expenditure (finding 7)",
        "probing-regime": "Population-level experimentation regimes (finding 3)",
        "partition": "Observation partition refinement (finding 7, T6)",
        "calibration": "Independent calibration sensitivity (finding 7, T6)",
        "S110-unrestricted": "Unrestricted voluntary diversion (different action set from T1–T6)",
        "S111-susceptibility": "Mechanical damage susceptibility (finding 3)",
        "S111-grade-multipliers": "Alternative commercial grade values (finding 3, T5)",
    }
    sections = ["# Figure-to-finding index", ""]
    for tier, heading in [
        ("principal", "Principal manuscript figures"),
        ("supplement", "Supplementary figures"),
    ]:
        sections.extend([f"## {heading}", ""])
        if (
            tier == "principal"
            and (root / "figures/principal/apparatus-single-column.pdf").is_file()
        ):
            sections.extend(["### Modeled experimental apparatus", ""])
            for layout in SIZES:
                path = f"figures/principal/apparatus-{layout}"
                downloads = f"[PDF]({path}.pdf)"
                if not pdf_only:
                    downloads += f" · [PNG]({path}.png) · [SVG]({path}.svg)"
                sections.extend([f"- {layout.capitalize()} · {downloads}", ""])
        for name, entry in manifest.items():
            if entry["file"].split("/")[0] != tier:
                continue
            path = entry["file"]
            downloads = f"[PDF](figures/{path}.pdf)"
            if not pdf_only:
                downloads += (
                    f" · [PNG](figures/{path}.png) · [Source CSV](figures/{path}.csv)"
                )
            sections.extend(
                [
                    f"### {links.get(name, name)}",
                    "",
                    entry["caption"],
                    "",
                    downloads,
                    "",
                ]
            )
    (destination or root / "figure-index.md").write_text("\n".join(sections))


def build_instructor(root, target, pairs, modules, report, *, apparatus_only=False):
    instructor = root / "instructor"
    instructor.mkdir(exist_ok=True)
    standalone = instructor / "generate_manuscript_figures.py"
    standalone.write_text(consolidate())
    shutil.copyfile("outputs/wb112/requirements.txt", instructor / "requirements.txt")
    shutil.copyfile(root / "reproduce.md", instructor / "README.md")
    data = [
        (p, Path("data") / p.relative_to(root))
        for folder in ("sources", "plates")
        for p in (root / folder).glob("*")
    ]
    apparatus = []
    if (root / "figures/principal/apparatus-single-column.pdf").is_file():
        apparatus.extend(
            (Path("configs") / name, Path("configs") / name) for name in CONFIG_FILES
        )
        for name in ("apparatus-caption.tex", "verification/apparatus-geometry.md"):
            if (root / name).is_file():
                apparatus.append((root / name, Path(name)))
    archive(
        target,
        pairs
        + modules
        + data
        + apparatus
        + [(p, p.relative_to(instructor)) for p in instructor.glob("*")]
        + [(root / "figure-index.md", Path("figure-index.md"))],
    )
    regenerate(target, root / "verification" / report, apparatus_only=apparatus_only)


def figure_files(root):
    write_index(root)
    files = sorted(p for p in (root / "figures").rglob("*") if p.is_file())
    return [(p, p.relative_to(root)) for p in files], [
        (p, p) for p in Path("analysis").glob("*.py")
    ]


def instructor_only(root):
    build_instructor(
        root,
        root.parent / "ek505-manuscript-instructor-with-apparatus.zip",
        *figure_files(root),
        report="instructor-apparatus-regeneration.txt",
        apparatus_only=True,
    )


def build(root):
    pairs, modules = figure_files(root)
    paths = [
        root.parent / f"ek505-manuscript-{kind}.zip"
        for kind in ("instructor", "figures", "review")
    ]
    build_instructor(root, paths[0], pairs, modules, "instructor-regeneration.txt")
    with tempfile.TemporaryDirectory() as tmp:
        compact = Path(tmp)
        index = compact / "figure-index.md"
        write_index(root, destination=index, pdf_only=True)
        manifest = json.loads((root / "figures/manifest.json").read_text())
        for entry in manifest.values():
            entry["formats"] = ["pdf"]
        manifest_path = compact / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
        archive(
            paths[1],
            [(p, n) for p, n in pairs if p.suffix == ".pdf"]
            + [
                (index, Path("figure-index.md")),
                (manifest_path, Path("figures/manifest.json")),
            ],
        )
    files = [
        p for p in root.rglob("*") if p.is_file() and p.name != "archive-inventory.json"
    ]
    scripts = [
        Path("experiments") / f"{name}.py"
        for name in (
            "manuscript_package",
            "manuscript_stopping",
            "manuscript_evidence",
            "wb112_submit",
        )
    ]
    archive(
        paths[2],
        [(p, p.relative_to(root)) for p in files]
        + [(p, p) for p in scripts]
        + modules
        + [
            (
                Path("outputs/wb112-diagnostics/b1f25-workpiece-diagnostics.csv"),
                Path("archived-inputs/b1f25-workpiece-diagnostics.csv"),
            ),
            (
                Path("outputs/wb111/main/B1F25/production-experiment.json"),
                Path("archived-inputs/B1F25-production-experiment.json"),
            ),
        ],
    )
    summary = {}
    for p in paths:
        with zipfile.ZipFile(p) as z:
            summary[p.name] = {
                "bytes": p.stat().st_size,
                "sha256": digest(p),
                "files": z.namelist(),
            }
    (root / "archive-inventory.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    stages = {
        "plates": prepare_plates,
        "instructor": instructor_only,
        "archives": build,
    }
    parser.add_argument("stage", choices=stages)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stages[args.stage](args.output)
