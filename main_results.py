"""Regenerate the EK505 paper figures from the archived inputs."""

import argparse
import json
from pathlib import Path

from analysis.generate_manuscript_figures import commission_registry, generate
from analysis.manuscript_apparatus import SIZES, export_apparatus
from analysis.manuscript_legacy_plates import export_legacy_plates


def main():
    root = Path(__file__).resolve().parent
    packaged = (root / "data" / "sources" / "sources.json").is_file()
    default_data = root / ("data" if packaged else "outputs/manuscript-final")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=default_data)
    parser.add_argument("--output-dir", type=Path, default=root / "regenerated")
    args = parser.parse_args()

    # Selecting the commission registry explicitly leaves the historical plates
    # to the CSV-based renderer, without reading their archived PDF or PNG files.
    manifest = generate(
        args.data_dir, args.output_dir, list(commission_registry()), commission=True
    )
    manifest.update(export_legacy_plates(args.data_dir, args.output_dir))
    export_apparatus(root / "configs", args.output_dir / "principal")
    for layout, size in SIZES.items():
        name = f"apparatus-{layout}"
        manifest[name] = {
            "file": f"principal/{name}",
            "formats": ["pdf", "png", "svg"],
            "size_inches": size,
        }
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Generated {len(manifest)} figure filesets in {args.output_dir}")


if __name__ == "__main__":
    main()
