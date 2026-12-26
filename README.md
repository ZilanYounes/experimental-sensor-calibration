# Experimental sensor calibration

[![Numerical checks](https://github.com/ZilanYounes/experimental-sensor-calibration/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/ZilanYounes/experimental-sensor-calibration/actions/workflows/checks.yml)

An experimental characterisation of three sensor measurement chains, based on undergraduate laboratory coursework at Cyprus University of Technology. The computational extension independently verifies the inverse linear calibration relationships and examines how individual observations affect the fitted models. No new experiments were performed.

## Results

All 19 calibration observations are retained in the primary models. Each sensor is fitted separately using the recorded output voltage to estimate its nominal physical reference.

| Sensor | n | OLS slope | OLS intercept | In-sample R² | In-sample RMSE |
|---|---:|---:|---:|---:|---:|
| Rotary potentiometer | 7 | 56.034 °/V | −61.772 ° | 0.991268 | 5.607 ° |
| Ultrasonic distance | 7 | 140.229 cm/V | −2.670 cm | 0.981603 | 2.713 cm |
| Piezoresistive beam | 5 | −2.747 cm/V | 6.383 cm | 0.999759 | 0.011 cm |

- **Numerical agreement:** centred closed-form OLS, NumPy least squares and SciPy linear regression agree within floating-point tolerance for all five fitted models (three primary fits and two exploratory subsets).
- **Rotary endpoint:** omitting the 180° observation changes the slope by −5.91%; the restricted line predicts an omitted-point residual of +18.798°. The observation remains in the primary model.
- **Ultrasonic range:** the 10 cm row lies below the documented nominal minimum of 15.24 cm. Fitting the other six changes the slope by −7.73%; the omitted-point residual is −8.690 cm. The recorded LabVIEW line (132 cm/V, 0.838 cm) differs from all-row OLS. Under stated conventional rounding assumptions, a 0.815143 cm bound cannot account for the 1.003714 cm absolute mean residual; the cause remains unresolved.
- **Piezoresistive beam:** the negative slope reflects the recorded decreasing voltage with displacement. The exceptionally high R² is descriptive for five rounded pairs, not proof of accuracy, repeatability or physical linearity.

![Exploratory rotary endpoint and ultrasonic range sensitivity; original observations, full and restricted lines, omitted-point predictions](figures/03_sensitivity.png)

*Exploratory sensitivity, not prospective exclusion criteria or independent validation. On the common full samples, restricted-fit RMSE is higher than full-fit RMSE.*

## Mathematical approach

Fit the inverse calibration model **q = aV + b**, where V is recorded output voltage and q is the nominal physical reference. OLS minimises the sum of squared reference-minus-prediction residuals. The centred closed-form slope is Σ(Vᵢ − V̄)(qᵢ − q̄) / Σ(Vᵢ − V̄)²; the intercept is q̄ − aV̄. NumPy uses a centred design matrix without explicitly inverting the normal equations. SciPy provides a separate implementation.

The inverse slope a has units °/V or cm/V; the reciprocal 1/a is the fitted voltage sensitivity in V/° or V/cm at the recorded output stage, not a separately measured sensor property. Residuals, leverage, Cook's distance and explicit leave-one-out refits are descriptive diagnostics. See [mathematical methodology](docs/methodology.md) and [technical report](report/report.pdf).

## Repository layout

| Path | Purpose |
|---|---|
| [data/](data/README.md) | Exact measurement strings, reference calculations and pinned integrity manifest |
| [sensor_analysis/](sensor_analysis/) | Validated input loading, OLS, metrics, influence, figures and independent report checks |
| [notebooks/](notebooks/analysis.ipynb) | Executed explanatory notebook |
| [tests/](tests/) | Integrity, numerical regression and edge-case tests |
| [results/](results/) | Machine-readable outputs; [dictionary](docs/output_dictionary.md) |
| [figures/](figures/) | Programmatically generated PNG and PDF figures |
| [report/](report/) | Revised technical report, LaTeX source and generated tables |
| [docs/](docs/) | Reproducibility, limitations and verification |

## Reproduce

Tested on CPython 3.12.16 (Linux) and 3.12.10 (Windows). Start in the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-linux-py312.lock
python -m pip check
python -m ipykernel install --sys-prefix --name python3
python run_all.py
```

On Windows, run from PowerShell without changing the execution policy:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-notebook.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ipykernel install --sys-prefix --name python3
.\.venv\Scripts\python.exe run_all.py
```

macOS has not been tested.

- Analysis and figures: `python -m sensor_analysis`.
- Tests: `python -m unittest discover -s tests -v`.
- Notebook: `python scripts/execute_notebook.py` or `jupyter lab notebooks/analysis.ipynb` (select the environment's Python 3 kernel).
- Report tables: `python -m sensor_analysis.report_assets`.
- Report PDF: from `report/`, run `pdflatex -halt-on-error -interaction=nonstopmode report.tex` twice, using a configured TeX Live installation with Latin Modern, standard LaTeX and the packages listed in the [reproduction guide](docs/reproducibility.md).

The workflow verifies data before reading them and again after running, generates all analysis tables and four figures, runs the test suite, executes the notebook and independently checks the report tables. PDF compilation is a separate step. The Linux workflow passed with the explicit `--ipython` fallback because the restricted host blocked standard Jupyter kernel startup. On Windows, the author ran the default workflow successfully, including all six notebook cells through a standard Jupyter kernel and all 33 unit tests. See [verification record](docs/verification.md). The first GitHub Actions workflow passed successfully on 26 December 2026.

## Limitations

There are only 7, 7 and 5 calibration pairs and two later indication checks per sensor. Reference uncertainty, repeat measurements, raw voltage/time traces, validation voltages and beam zeroing records are unavailable. The 10 cm ultrasonic datum conflicts with other protocol descriptions and is retained unchanged. The six indication checks cannot evaluate alternative models without the corresponding voltage predictors. Even the two zero recorded beam indication errors do not establish zero physical measurement error. No confidence intervals, distributional tests or claims of out-of-sample accuracy are made. Refer to the [discrepancy register](docs/discrepancies.csv).

## Attribution and reuse

Zilan Younes, Mechanical Engineering and Materials Science, Cyprus University of Technology. The experimental work was conducted collaboratively with other students during undergraduate laboratory coursework. The original laboratory report and accompanying Excel workbook were completed individually by Zilan Younes. AI tools were used to support the subsequent computational analysis and documentation. The completed workflow was executed by the author, who confirmed that its automated checks passed. This is a coursework-based project, not independently peer-reviewed research or an institutional endorsement. The author reports having obtained permission to share the project from the instructor and fellow experimental contributors. Original source documents and private identifiers are withheld.

Numerical references: NumPy [least squares](https://numpy.org/doc/2.3/reference/generated/numpy.linalg.lstsq.html); SciPy [linear regression](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.stats.linregress.html). The report includes the fuller methodology and bibliographic references. No additional reuse licence is granted for this repository or its underlying experimental records.
