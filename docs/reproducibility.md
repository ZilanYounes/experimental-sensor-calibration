# Reproduction protocol

1. Use CPython 3.12 (tested 3.12.16 on Linux and 3.12.10 on Windows), an isolated virtual environment, and the installation instructions in the [README](../README.md). Linux lock contains all installed package versions from the fresh environment, without wheel hashes: it pins resolved versions, not an immutable supply-chain artefact. The exact direct dependencies are in requirements.txt and requirements-notebook.txt. Other platforms and Python releases have not been tested.
2. Run `python -m pip check` and install the environment's standard Python kernel via `python -m ipykernel install --sys-prefix --name python3`. Activate the same environment before notebook execution.
3. Run `python run_all.py` from the root. Paths derive from the source modules; the notebook accepts root or notebooks directory. Analysis validates data first; it never writes input files. The notebook repeats the analytical workflow through the reusable module. The separate Decimal report-table check verifies 206 comparisons. The pipeline stops on a non-zero command result. The host blocked standard Jupyter TCP sockets and local IPC socket binding. The fresh environment executed all cells via `python run_all.py --ipython`; this explicit in-process fallback is not a standard Jupyter-kernel pass. The author subsequently ran the default command on Windows: all six notebook cells executed through nbclient with the standard Jupyter kernel, and all 33 tests passed. The default command is also the CI path.
4. See results/run_receipt.json for actual numerical-library versions, input hashes and counts; [verification record](verification.md) for the observed local checks. The first GitHub Actions workflow passed on 26 December 2026. Numerical agreement is tested with 1e-10 absolute and relative tolerances. Binary figure/PDF/notebook metadata may differ between runs; matching numeric arrays and displayed values is the scientific criterion.
5. For the report, use TeX Live with packages fontenc, lmodern, amsmath, graphicx, booktabs, array, geometry, xcolor, fancyhdr, microtype, caption, hyperref and titlesec. A configured pdfLaTeX format and Latin Modern maps are required. From the repository root:

   ```bash
   python -m sensor_analysis
   python -m sensor_analysis.report_assets
   cd report
   pdflatex -halt-on-error -interaction=nonstopmode report.tex
   pdflatex -halt-on-error -interaction=nonstopmode report.tex
   ```

   Phase IV tested a properly generated user-space pdfLaTeX format with a local standard font map, because the host's default system TeX format configuration was incomplete. No custom format or font-map override is required in report.tex on a normal installation. The included report is compiled separately from the numerical workflow.
6. GitHub Actions config installs the locked Linux dependencies, runs the workflow, compiles Python bytecode and checks that input data are unchanged. The GitHub Actions workflow completed successfully on 26 December 2026. TeX is intentionally not part of CI; compile it separately.

Regenerating notebook, figures and report may change their hashes, even on the same machine. The pinned data manifest must still match.

Optional style checks (verified separately): install `requirements-dev.txt`, then run `ruff format --check sensor_analysis scripts tests run_all.py` and `ruff check sensor_analysis scripts tests run_all.py`. The selected Ruff checks cover import order, undefined/unused names and basic syntax/style; they are not a complete PEP 8 or mathematical correctness guarantee. `.gitattributes` disables text conversion for the hashed data files so Windows checkout does not silently change their bytes.
