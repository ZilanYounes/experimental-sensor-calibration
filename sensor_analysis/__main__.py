"""Command-line entry point: verified data in, machine-readable results out."""

from __future__ import annotations

import argparse
import csv
import json
import platform
from pathlib import Path

import matplotlib
import numpy
import scipy

from .analysis import analyse
from .data import DEFAULT_ROOT, MANIFEST_SHA256, PHASE1_ARCHIVE_SHA256, verify_manifest
from .plotting import create_figures


def run(root: Path = DEFAULT_ROOT) -> dict:
    """Run the full pipeline, writing only derived results and figures."""
    snapshot = root / "data"
    result = analyse(snapshot)  # integrity gate before output writing
    out = root / "results"
    out.mkdir(exist_ok=True)
    for name, rows in result.items():
        with (out / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
    create_figures(snapshot, result, root / "figures")
    receipt = dict(
        python=platform.python_version(),
        numpy=numpy.__version__,
        scipy=scipy.__version__,
        matplotlib=matplotlib.__version__,
        phase1_archive_sha256=PHASE1_ARCHIVE_SHA256,
        candidate_data_manifest_sha256=MANIFEST_SHA256,
        verified_manifest_records=verify_manifest(snapshot),
        output_rows={k: len(v) for k, v in result.items()},
        numerical_reconciliation="all matched",
    )
    (out / "run_receipt.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print("PASS: verified inputs; all solvers and Phase I checks agree.")
    print(f"Written {len(result)} CSV result tables and four figures (PDF + PNG).")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Project root, default inferred from module location.",
    )
    args = parser.parse_args()
    run(args.root.resolve())


if __name__ == "__main__":
    main()
