"""Frozen campaign inventory and repetition of the archived publication pipeline."""

import hashlib
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from adaptive_grasping.scenarios import write_json
from experiments.research_runs import (
    LEDGER,
    ROOT,
    checked_run,
    execution,
    production_inputs,
    read,
    resolve_treatment,
    run_batch,
    sha256,
    validate_ledger,
)

PROFILE = ROOT / "configs/paper-profile.json"
AUDIT = Path("outputs/manuscript-final/audit")
TRANSPORT = Path("outputs/wb18b/characterization/transport.json")


def check_file(path, digest):
    if not path.is_file() or sha256(path) != digest:
        raise ValueError(f"Missing or digest-mismatched paper input: {path}")


def campaign(out, transport, names, workers, execute):
    profile = read(PROFILE)
    entries = profile["treatments"]
    names = names or list(entries)
    if len(names) != len(set(names)) or set(names) - entries.keys():
        raise ValueError("Select unique treatment IDs from configs/paper-profile.json")
    if workers < 1:
        raise ValueError("Workers must be positive")
    rows = {}
    for name in names:
        rel, pin, _, _ = entries[name]
        path = ROOT / rel
        check_file(path, pin)
        cfg = resolve_treatment(path, transport)
        if cfg["transport_digest"] != profile["transport_digest"]:
            raise ValueError(f"Paper transport pin differs for {name}")
        rows[name] = (path, cfg)
    print(f"Paper campaign: {len(rows)} treatments, {workers} workers")
    for name, (path, cfg) in rows.items():
        print(
            name,
            path.relative_to(ROOT),
            cfg["calibration"]["count"],
            cfg["evaluation"]["count"],
        )
    if execute:
        production_inputs(next(iter(rows.values()))[1])
        run_batch(out, rows, workers, "paper")


def validate_archive(archive, profile):
    inputs = {
        ledger: digest for _, _, ledger, digest in profile["treatments"].values()
    } | profile["analysis_inputs"]
    for rel, pin in inputs.items():
        check_file(archive / rel, pin)
    config = resolve_treatment(ROOT / "configs/wb111/B1F25.json", archive / TRANSPORT)
    production_inputs(config)
    return inputs


def checked_campaign(campaign, profile):
    if campaign is None:
        return None
    doc = checked_run(campaign)
    entries = profile["treatments"]
    if (
        doc["command"] != "experiments"
        or doc["profile"] != "paper"
        or set(doc["treatments"]) != entries.keys()
    ):
        raise ValueError("Paper analysis requires a complete frozen campaign")
    paths = {}
    for name, (rel, pin, _, _) in entries.items():
        run = campaign / name
        checked_run(run)
        path = ROOT / rel
        check_file(path, pin)
        cfg = read(run / "config.resolved.json")
        frozen = resolve_treatment(path)
        frozen["transport_artifact"] = cfg["transport_artifact"]
        if cfg != frozen:
            raise ValueError(
                f"Campaign treatment differs from the frozen config: {name}"
            )
        paths[name] = run / "evaluation" / LEDGER
        validate_ledger(read(paths[name]), cfg)
    return paths


def evidence(out, archive, profile, campaign=None):
    from experiments import manuscript_evidence

    inputs = validate_archive(archive, profile)
    manuscript_evidence.main(
        out,
        archive_root=archive,
        audit_path=archive / AUDIT,
        ledger_paths=checked_campaign(campaign, profile),
    )
    write_json(out / "original-inputs.json", inputs)
    write_json(
        out / "table-checksums.json",
        {
            name: {"original": expected, "regenerated": sha256(out / "tables" / name)}
            for name, expected in profile["tables"].items()
        },
    )


@contextmanager
def figure_inputs(source, profile):
    pins = profile["figure_inputs"]
    if source.is_dir():
        for rel, pin in pins.items():
            check_file(source / rel, pin)
        yield source
    else:
        check_file(source, profile["figure_archive_sha256"])
        with TemporaryDirectory() as temp, ZipFile(source) as archive:
            root = Path(temp)
            for rel, pin in pins.items():
                path = root / rel
                data = archive.read("data/" + rel)
                if hashlib.sha256(data).hexdigest() != pin:
                    raise ValueError(f"Paper archive payload digest differs: {rel}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            yield root


def render(source, out, selected):
    if selected:
        from analysis.generate_manuscript_figures import commission_registry, generate

        if set(selected) - commission_registry().keys():
            raise ValueError("Unrecognized manuscript figure ID")
        generate(source, out, selected, commission=True)
    else:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "main_results.py"),
                "--data-dir",
                str(source),
                "--output-dir",
                str(out),
            ],
            check=True,
        )


def analyze(out, archive, campaign=None):
    with execution(
        out,
        "analyze",
        "paper",
        archive=str(archive.resolve()),
        campaign=str(campaign.resolve()) if campaign else None,
        profile_sha256=sha256(PROFILE),
    ):
        evidence(out, archive, read(PROFILE), campaign)


def figures(out, source, selected=(), archive=None, reproduce=False, campaign=None):
    profile = read(PROFILE)
    for rel, pin in profile["apparatus_inputs"].items():
        check_file(ROOT / rel, pin)
    with (
        figure_inputs(source.resolve(), profile) as original,
        execution(
            out,
            "reproduce" if reproduce else "figures",
            "paper",
            profile_sha256=sha256(PROFILE),
            figure_source=str(source.resolve()),
            archive=str(archive.resolve()) if archive else None,
            campaign=str(campaign.resolve()) if campaign else None,
        ),
    ):
        plot_source = original
        if archive is not None:
            plot_source = out / "evidence"
            evidence(plot_source, archive, profile, campaign)
            shutil.copytree(original / "plates", plot_source / "plates")
        render(plot_source, out / "figures", selected)
