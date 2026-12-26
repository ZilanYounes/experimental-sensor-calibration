# Verification record

Local computational verification is recorded separately from scientific interpretation and remote continuous integration.

| Check | Result |
|---|---|
| Linux, CPython 3.12.16 | Fresh dependency installation; full workflow passed using explicit IPython fallback because of host socket restrictions |
| Windows, CPython 3.12.10 | Author's local PowerShell run of the default workflow completed; screenshot reviewed |
| Dependency consistency (Windows) | `pip check`: no broken requirements found |
| Automated tests (Windows) | 33/33 passed |
| Notebook (Windows) | All 6 code cells executed through the standard Jupyter kernel (nbclient) |
| Input integrity (Windows) | 16 files, 19 calibration observations, 6 indication checks |
| Independent numerical report checks (Windows) | 206 checks passed |
| Prior calculation reconciliation (Windows) | 276/276 comparisons passed; 15 solver records |
| GitHub Actions | Configured; remote execution not yet verified |

The Windows run emitted a non-fatal zmq event-loop warning and completed successfully. These checks support numerical consistency and reproducibility on the tested environments; they do not establish instrument accuracy or validate the experimental design. The original source records and private audit materials are withheld. The report PDF is compiled separately from the Python workflow.
