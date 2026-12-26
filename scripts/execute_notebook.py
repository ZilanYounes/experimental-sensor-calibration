"""Execute notebook with a standard kernel or an explicit local IPython fallback."""

import argparse
import os
import platform
import sys
from pathlib import Path

import nbformat
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/analysis.ipynb"


def execute_ipython(notebook: nbformat.NotebookNode) -> None:
    """Execute pure Python cells in-process without a Jupyter socket."""
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    shell = InteractiveShell.instance()
    count = 0
    for cell in notebook.cells:
        if cell.cell_type != "code":
            continue
        count += 1
        with capture_output(stdout=True, stderr=True, display=True) as captured:
            result = shell.run_cell(cell.source, store_history=True, silent=False)
        if result.error_before_exec or result.error_in_exec:
            raise RuntimeError(f"Notebook cell {count} failed") from (
                result.error_before_exec or result.error_in_exec
            )
        cell.outputs = []
        for name, value in (("stdout", captured.stdout), ("stderr", captured.stderr)):
            if value:
                cell.outputs.append(
                    nbformat.v4.new_output("stream", name=name, text=value)
                )
        for output in captured.outputs:
            cell.outputs.append(
                nbformat.v4.new_output(
                    "display_data", data=output.data, metadata=output.metadata
                )
            )
        cell.execution_count = count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ipython",
        action="store_true",
        help="Explicit in-process fallback if kernel sockets are unavailable.",
    )
    args = parser.parse_args()
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    nbformat.validate(notebook)
    if args.ipython:
        execute_ipython(notebook)
        engine = "IPython InteractiveShell (no Jupyter kernel)"
    else:
        NotebookClient(
            notebook,
            timeout=180,
            kernel_name="python3",
            resources={"metadata": {"path": str(ROOT)}},
        ).execute()
        engine = "Jupyter kernel (nbclient)"
    count = sum(c.cell_type == "code" for c in notebook.cells)
    notebook.metadata.execution = {
        "engine": engine,
        "executed_code_cells": count,
        "python": platform.python_version(),
        "status": "success",
    }
    nbformat.validate(notebook)
    nbformat.write(notebook, NOTEBOOK)
    print(f"PASS: executed {count} code cells using {engine}.")


if __name__ == "__main__":
    main()
