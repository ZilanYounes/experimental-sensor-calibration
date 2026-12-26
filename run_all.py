"""One-command execution of the gated analysis, tests and notebook."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ipython",
        action="store_true",
        help="Explicit local notebook fallback for restricted hosts.",
    )
    args = parser.parse_args()
    notebook = [sys.executable, "scripts/execute_notebook.py"]
    if args.ipython:
        notebook.append("--ipython")
    commands = [
        [sys.executable, "-m", "sensor_analysis.data"],
        [sys.executable, "-m", "sensor_analysis"],
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        notebook,
        [sys.executable, "-m", "sensor_analysis.report_assets"],
        [sys.executable, "-m", "sensor_analysis.data"],
    ]
    # Integrity verifies before the pipeline; every stage aborts on failure.
    for command in commands:
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
