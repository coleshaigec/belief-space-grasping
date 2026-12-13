"""Package the actual plotting modules and verify extracted, offline regeneration."""

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageChops

root = Path("outputs/wb112")
figures = Path("outputs/manuscript-figures")
modules = Path("analysis")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def consolidate():
    # Inline module bodies, with the same public constructors and registry.
    text = (modules / "generate_manuscript_figures.py").read_text()
    head, rest = text.split("# BEGIN LOCAL IMPORTS")
    bodies = []
    for file in (
        "manuscript_style",
        "manuscript_data",
        "manuscript_plots",
        "manuscript_final_plots",
    ):
        raw = (modules / (file + ".py")).read_text()
        lines = raw.splitlines()
        for node in ast.parse(raw).body:
            if isinstance(node, ast.ImportFrom) and node.level:
                for i in range(node.lineno - 1, node.end_lineno or node.lineno):
                    lines[i] = ""
        bodies.append("\n".join(lines))
    code = (
        head
        + "\n\n".join(bodies)
        + rest.split("# END LOCAL IMPORTS")[1]
        .replace("final_plots.plot_", "plot_")
        .replace("plots.plot_", "plot_")
    )
    ast.parse(code)
    return code


def archive(target, pairs):
    hashes = []
    with zipfile.ZipFile(
        target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=5
    ) as z:
        for f, name in sorted(pairs):
            assert f.is_file() and not f.is_symlink()
            z.write(f, name)
            hashes.append(f"{digest(f)}  {name}\n")
        z.writestr("SHA256SUMS", "".join(hashes))
    with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        z.extractall(temp)
        for line in (Path(temp) / "SHA256SUMS").read_text().splitlines():
            sha, file = line.split("  ", 1)
            assert digest(Path(temp) / file) == sha
    print(
        target.resolve(), len(hashes), target.stat().st_size, digest(target), flush=True
    )


def regenerate(archive_path):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        with zipfile.ZipFile(archive_path) as z:
            z.extractall(base)
        # Isolate the consolidated file from all other Python files in the package.
        for script, tag in [
            ("analysis/generate_manuscript_figures.py", "modular"),
            ("generate_manuscript_figures.py", "single"),
        ]:
            if tag == "single":
                shutil.rmtree(base / "analysis")
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in ("PYTHONPATH", "PYTHONHOME")
            }
            env["MPLBACKEND"] = "Agg"
            guard = """import sys,runpy
def offline(event,args):
    if event.startswith('socket.') or (event=='import' and args[0].split('.')[0] in ('mujoco','adaptive_grasping')):raise RuntimeError(event)
sys.addaudithook(offline)
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')"""
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    guard,
                    script,
                    "--results-dir",
                    "data",
                    "--output-dir",
                    tag,
                    "--format",
                    "pdf",
                    "png",
                ],
                cwd=base,
                env=env,
                check=True,
            )
            manifest = json.loads((base / tag / "manifest.json").read_text())
            assert manifest == json.loads((base / "figures/manifest.json").read_text())
            for entry in manifest.values():
                p = base / tag / entry["file"]
                ref = base / "figures" / entry["file"]
                assert (
                    p.with_suffix(".csv").read_bytes()
                    == ref.with_suffix(".csv").read_bytes()
                )
                doc = p.with_suffix(".pdf").read_bytes()
                assert (
                    doc.startswith(b"%PDF")
                    and b"%%EOF" in doc
                    and b"/Subtype /Image" not in doc
                )
                with (
                    Image.open(p.with_suffix(".png")) as a,
                    Image.open(ref.with_suffix(".png")) as b,
                ):
                    assert min(a.size) > 800 and a.size == b.size
                    assert (
                        ImageChops.difference(
                            a.convert("RGB"), b.convert("RGB")
                        ).getbbox()
                        is None
                    )
            print(
                tag,
                len(manifest),
                "manifests, CSV, PDF structure and PNG pixels verified",
                flush=True,
            )


def package():
    standalone = root / "generate_manuscript_figures.py"
    standalone.write_text(consolidate())
    all_figs = [p for p in figures.rglob("*") if p.is_file()]
    archive(
        Path("outputs/ek505-wb1.12-figures.zip"),
        [
            (p, p.relative_to(figures))
            for p in all_figs
            if p.suffix in (".pdf", ".png", ".json")
        ],
    )
    pairs = [(p, Path("figures") / p.relative_to(figures)) for p in all_figs]
    pairs.extend((p, p) for p in modules.glob("*.py"))
    pairs.extend(
        (p, Path("data/sources") / p.name)
        for p in (root / "sources").glob("*")
        if p.suffix in (".csv", ".json")
    )
    pairs.extend(
        (p, Path(p.name))
        for p in [
            standalone,
            root / "README.md",
            root / "requirements.txt",
            root / "figure-index.md",
        ]
    )
    target = Path("outputs/ek505-wb1.12-plotting.zip")
    archive(target, pairs)
    regenerate(target)


if __name__ == "__main__":
    package()
