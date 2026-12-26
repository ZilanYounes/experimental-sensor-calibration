# Analytical output dictionary

Original input schema, precision and provenance are documented in [data/README.md](../data/README.md); the unchanged Phase I metadata remain in the private audit archive. These additional tables are computed outputs, not original measurements. UTF-8 CSVs, one header row, decimal point as separator; original reference/voltage/indication strings retain their recorded decimal places. IEEE-754 binary64 derived values are written without rounding for analysis; digits beyond the source precision are computational, not metrological. Undefined numeric entries are blank. All physical quantities use the relevant per-row unit u, `deg` (degrees) or `cm` (centimetres); voltage is V. All IDs are Phase I IDs, never re-indexed.

## Common fields

- `sensor`: rotary_potentiometer, ultrasonic_distance_sensor or piezoresistive_sensor.
- `physical_unit`: native reference/response unit u. Never aggregate error metrics across units.
- `observation_id`: exact source ID; C = calibration, V = validation. No row duplication across phases.
- `reference_value`, `omitted_reference`: nominal physical reference (u), original text in point-level tables.
- `output_voltage_V`, `omitted_voltage_V`: original decimal voltage string in V.
- `n`, `full_n`, `restricted_n`: count of observations.
- `slope`, `intercept`: inverse calibration coefficients, u/V and u respectively.
- `model`: fixed `recorded_vi`; full independently fitted `ols_all`; restricted `ols_without_180_sensitivity` or `ols_20_to_70_sensitivity`; a VI evaluation on only the retained sample (`recorded_vi_without_180_evaluation` or `recorded_vi_20_to_70_evaluation`); full OLS evaluated on retained rows (`ols_all_on_retained_sample`); restricted OLS evaluated on all rows (`restricted_ols_on_full_sample`). The last four kinds of evaluation are not new fitted coefficients.

## Tables (ten CSVs)

| File | Rows | Meaning and remaining variables |
|---|---:|---|
| calibration_metrics.csv |14| `inverse_sensitivity` = 1/slope (V/u, signed); `sse`, `sst` (u²); `r_squared` (dimensionless); `rmse`, `mae`, `max_abs_residual`, `mean_residual` (u). Each row specifies its sample and model. |
| calibration_residuals.csv |88| Each evaluated calibration point; `predicted_value` (u) = slope × V + intercept; `residual` (u) = reference − prediction; `absolute_residual` (u). Multiple model rows use the same underlying observation intentionally. |
| solver_agreement.csv |15| `sample`: all or named restricted model; `method`: closed_form, numpy_lstsq, scipy_linregress; `slope_delta` (u/V) and `intercept_delta` (u) relative to closed form on same sample. |
| influence.csv |19| `leverage` dimensionless; `full_residual` (u); `deleted_slope` (u/V), `deleted_intercept` (u), `delta_slope` (u/V), `delta_intercept` (u), changes deleted minus full; `deleted_prediction`, `deleted_residual`, `press_identity` (u), values for omitted point; `cooks_distance` dimensionless. Defined for eligible rank-preserving refits only. Figure 03 normalises the signed slope change by absolute full slope magnitude. |
| sensitivity_analysis.csv |2| `omitted_id` identifies highlighted observation; `full_slope`, `restricted_slope`, `delta_slope` (u/V); `slope_change_pct` = 100 × (restricted − full)/full; `full_intercept`, `restricted_intercept`, `delta_intercept` (u); `full_fit_r_squared`, `restricted_fit_r_squared` dimensionless with respective samples; `full_fit_rmse`, `restricted_fit_rmse`, `full_model_on_retained_rmse`, `restricted_model_on_full_rmse`, `omitted_prediction`, `omitted_residual` (u). |
| sensitivity_values.csv |8| `signal_stage`: recorded_output or pre_amplifier_assuming_nominal_gain_2 (conditional sonar only); `sensitivity_V_per_physical_unit` (V/u) signed reciprocal for all-row models, divided by nominal gain for upstream equivalent. Restricted sensitivities appear in calibration_metrics.csv. |
| validation_observations.csv |6| `indicated_value` (u) original indication string; `signed_error` = indicated − reference (u); `absolute_error` (u); `absolute_relative_error_pct` (%) blank if reference zero; `reference_shared_with_calibration` boolean, same nominal value, not necessarily same acquisition; `raw_voltage_available` boolean (False for all); `evidence_status` transcription_only. |
| validation_metrics.csv |3| `mean_signed_error`, `mae`, `rmse`, `max_absolute_error` (u), from observed indication errors only. |
| phase1_reconciliation.csv |276| `key` combined identity of original model/point/metric group; `metric` quantity being compared; `phase1_value`, `phase2_value`, `difference` (Phase II minus Phase I; units inherited from metric and sensor); `status` match/mismatch under absolute and relative tolerances 1e-10. |
| sonar_rounding_check.csv |1| `sample` all_7; `mean_voltage_V` (V), `mean_reference_cm` (cm), `mean_residual_cm` (cm), `maximum_rounding_change_cm` (cm), `margin_cm` (cm), `conventional_rounding_sufficient` boolean within stated assumption, `assumption` text. |

`run_receipt.json` reports runtime versions, archive/manifest digests, matched record counts and numerical reconciliation status; it is execution metadata, not experimental data.

Calibration residuals and indication errors intentionally have different signs. No voltage is supplied in the post-calibration results and none may be inferred or reconstructed from the indicated measurement.

`report_reconciliation.csv` (206 rows): report_location, result_source, row_key, field, source_value, independent_value, displayed_value, status. Independent values use 50-digit Decimal arithmetic, compared with the analytical results under the stated tolerance; displayed values use report precision. Values use the units of the underlying named field.
