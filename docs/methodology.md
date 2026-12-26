# Mathematical methodology

## 1. Model orientation and the normal equations

Let xᵢ denote the recorded output voltage in V and yᵢ denote the nominal physical reference in units u (° for rotary, cm for the other sensors). The inverse calibration function gives an indicated position: ŷᵢ = axᵢ + b. The slope a has units u/V; b has units u. The recorded VI coefficients are fixed and evaluated without fitting. Independent OLS chooses a and b to minimise

S(a,b) = Σ(yᵢ − axᵢ − b)².

Taking partial derivatives gives ∂S/∂b = −2Σeᵢ = 0 and ∂S/∂a = −2Σxᵢeᵢ = 0, where eᵢ = yᵢ − ŷᵢ. Thus b = ȳ − a x̄. Substituting into the second equation gives

Sxx = Σ(xᵢ − x̄)², Sxy = Σ(xᵢ − x̄)(yᵢ − ȳ),

a = Sxy/Sxx, b = ȳ − a x̄.

The objective is a convex quadratic, strictly convex in both coefficients when the two design columns are linearly independent (at least two distinct predictor values). Sxx = 0 or numerical rank deficiency prevents unique slope estimation. This is why a constant-voltage series cannot be fitted uniquely. The intercept forces Σeᵢ to zero up to floating-point rounding; a fixed VI line need not satisfy this constraint. Residuals are also orthogonal to the predictor for OLS.

Implementation: centred dot products for the closed form; NumPy `lstsq` on a centred design matrix with columns (x − x̄, 1), then convert the centred intercept back; SciPy `stats.linregress` as an independent library cross-check, using only coefficients. Never compute the explicit inverse of XᵀX: squaring the condition number amplifies ill-conditioning, and inversion is unnecessary. Agreement to floating-point tolerance confirms reproducibility of the objective, not separate experimental corroboration. When data are near machine precision or highly ill-scaled, relative and absolute tolerances and rank checks need review; the supplied voltages span ordinary scales.

## 2. Metrics and explicit units

For n observations in one specified evaluation sample (no implicit pooling across different units):

| Quantity | Definition | Units / interpretation |
|---|---|---|
| eᵢ | yᵢ − ŷᵢ | u; positive means underestimation |
| SSE | Σeᵢ² | u²; lower means better squared-error fit on that sample |
| SST | Σ(yᵢ − ȳ)² | u²; variability about that sample's mean |
| R² | 1 − SSE/SST | Dimensionless; undefined if SST = 0; can be negative for a fixed or externally evaluated line |
| RMSE | √(SSE/n) | u; descriptive, not √(SSE/(n−2)) residual standard error |
| MAE | Σabs(eᵢ)/n | u; equal linear weight to residual magnitudes |
| Maximum absolute residual | max abs(eᵢ) | u; worst recorded deviation |
| Mean signed residual | Σeᵢ/n | u; cancellation can hide magnitude |
| Reciprocal sensitivity | 1/a | V/u, signed; undefined when a = 0 |

R² is not accuracy and does not measure bias against a traceable instrument. R² compares residual sum of squares to reference spread, so a change of data subset changes the benchmark as well as the fit. In intercept OLS on a fixed sample it equals squared correlation under non-degenerate conditions; that identity is not valid for arbitrary recorded VI lines. Never compare errors in degrees and centimetres as if they were interchangeable.

Physical sensor sensitivity conventionally is dV/dq, and inverse calibration estimates dq/dV. The algebraic derivative dV/dq = 1/a of a fitted line is useful at the *recorded output stage*; it does not mean that voltage-regressed-on-position OLS estimates 1/a. For an approximately linear amplifier of gain G, the upstream equivalent is (1/a)/G, conditional on known gain. The nominal sonar gain of two is documented, but not verified by measurement. Beam displacement is not strain: strain gauge factor requires true strain and resistance change, neither supplied.

## 3. When OLS is useful — and what is missing

The least-squares projection is a well-defined descriptive calculation without probability assumptions. For conventional inference about a linear conditional mean, a correctly specified mean function, sufficiently varying predictors, exogeneity E[ε|x] = 0 and appropriate independence/variance assumptions are required; Gaussian errors are not needed for the computation. Here the nominal reference is not necessarily the actual physical position and voltage has measurement/rounding error. If x is noisy, ordinary regression of position on measured voltage can suffer errors-in-variables bias; attenuation is a familiar result under specific classical measurement-error assumptions, not a diagnosis of these data. Forward regression of voltage on controlled reference then algebraic inversion minimises different residuals. Their trade-off depends on the prediction objective and knowledge of uncertainty in both axes.

No repeated readings, calibrated reference uncertainty, raw ADC logs, temperature/humidity record, hysteresis sweep, independent experiment or characterised noise model are available. With n = 7, 7 and 5 (only 5, 5 and 3 residual degrees of freedom respectively), even a smooth residual plot is weak evidence. Do not claim independence, normality or homoscedasticity, or report inferential p-values/confidence intervals. Instrument precision is not DAQ resolution; decimal places do not establish physical uncertainty. A nearest-rounding voltage bound of ±0.005 V implies approximate indication half-steps 0.28°, 0.66 cm and 0.01375 cm for the three VI slopes, conditional on that rounding. Those are not measured error bars.

## 4. Observation-deletion diagnostics

In simple intercept OLS, leverage hᵢ = 1/n + (xᵢ−x̄)²/Sxx (dimensionless), from the diagonal of the projection matrix H. The leverages sum to 2 for full rank. High leverage concerns predictor geometry, not residual size. Refit explicitly after deleting row i to compute a₍₋ᵢ₎ and b₍₋ᵢ₎. The held-out residual (same original point evaluated by the modified line) satisfies

e₍₋ᵢ₎ = eᵢ/(1−hᵢ).

This identity is checked against explicit refits in the software; it requires the retained design to remain full rank. For p = 2 coefficients and s² = SSE/(n−p), Cook's distance is Dᵢ = (eᵢ²/(p s²)) hᵢ/(1−hᵢ)². It measures the change in fitted values due to deleting one row, scaled by the fitted residual variance. It is undefined when s² = 0 or rank is lost. No thresholds or p-values are used as automatic exclusion rules. These diagnostics are deterministic sensitivity checks within the same dataset rather than independent hold-out evidence.

The 180° rotary and 10 cm sonar observations were specified in Phase I, not selected by optimisation in this phase. Restricted fits are reported alongside common-sample comparisons and extrapolated omitted-point residuals. A drop in RMSE within the retained sample is mechanically favoured because OLS is refitted there; it does not justify a claim of superior future performance.

## 5. Conditional rounding test for the sonar coefficient mismatch

For intercept OLS with fixed exact nominal references, ȳ = a*x̄* + b* where a* and b* are the unrounded coefficients and x̄* the mean original voltage. The displayed a = 132 cm/V, b = 0.838 cm and x̄ = 0.304285714 V imply mean residual −1.003714 cm. Assume nearest rounding: |δa| ≤ 0.5 cm/V, |δb| ≤ 0.0005 cm and |δx̄| ≤ 0.005 V. Expand the difference:

|(a + δa)(x̄ + δx̄) + b + δb − (ax̄+b)|
≤ |a|·0.005 + 0.5·|x̄| + 0.5·0.005 + 0.0005 = 0.815143 cm.

As 1.003714 > 0.815143, rounding at these precisions alone cannot make the coefficients satisfy the intercept normal equation under these assumptions. If nominal references, sample, method, rounding scheme or input precision differ, the conclusion is not exhaustive. Do not infer the VI algorithm or invent unrounded values.

## 6. Separately recorded indication checks

Define error E = indication − nominal reference (opposite sign convention to calibration residual). Absolute error = |E|, absolute relative error = 100|E|/|reference| in percent, undefined at reference zero. A negative beam position is allowed; absolute reference magnitude is the denominator. The check voltage is not supplied. It is impossible to apply the alternative OLS models without that predictor. A zero difference between rounded reported numbers is not proof of zero physical error.

## 7. Alternatives and defensible next experiments

- Weighted least squares: appropriate with defensible known relative measurement variances; unnecessary/unsupported here.
- Orthogonal distance or Deming regression: requires a meaningful error variance ratio in the two axes (with units accounted for); not estimable from these few single readings.
- Forward physical transfer modelling and inversion: attractive if references are controlled and voltage noise dominates; may not minimise indication error and can be unstable for near-zero response slope.
- Robust regression: useful under a documented contamination mechanism; not a licence to downweight an inconvenient endpoint. With these samples, a leave-one-out comparison is more transparent.
- Non-linear models: only if independent physical evidence and sufficiently replicated data warrant complexity; a polynomial interpolant is especially misleading here.
- Follow-up: repeat ascending and descending sweeps at each position, measure independent reference uncertainty, record unrounded voltage and DAQ settings, confirm gain and the datum/zeroing, measure below/within nominal operating range under controlled conditions, and reserve genuinely independent validation sessions and positions.
