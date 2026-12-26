"""Compute calibration, sensitivity, influence and validation results."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import numpy as np

from .data import CalibrationData, ValidationData, load_verified, read_csv
from .regression import (
    LinearModel,
    absolute_relative_pct,
    calibration_metrics,
    observation_influence,
    validation_metrics,
    verify_solvers,
)


def model_rows(
    c: CalibrationData, name: str, model: LinearModel, mask: np.ndarray
) -> tuple[dict, list[dict]]:
    """Evaluate a specified model and explicit sample; preserve provenance IDs."""
    v, x = c.voltage[mask], c.reference[mask]
    predictions = model.predict(v)
    m = calibration_metrics(x, predictions)
    summary = dict(
        sensor=c.spec.key,
        model=name,
        physical_unit=c.spec.unit,
        slope=model.slope,
        intercept=model.intercept,
        inverse_sensitivity=model.inverse_sensitivity,
        **m,
    )
    rows = []
    indices = np.flatnonzero(mask)
    for i, prediction in zip(indices, predictions):
        residual = float(c.reference[i] - prediction)
        rows.append(
            dict(
                sensor=c.spec.key,
                model=name,
                observation_id=c.ids[i],
                physical_unit=c.spec.unit,
                reference_value=c.reference_text[i],
                output_voltage_V=c.voltage_text[i],
                predicted_value=float(prediction),
                residual=residual,
                absolute_residual=abs(residual),
            )
        )
    return summary, rows


def analyse(snapshot: Path) -> dict[str, list[dict]]:
    """Run the complete audit-gated analysis; never fit validation indications."""
    calibrations, checks = load_verified(snapshot)
    out = {
        k: []
        for k in (
            "calibration_metrics",
            "calibration_residuals",
            "solver_agreement",
            "influence",
            "sensitivity_analysis",
            "validation_observations",
            "validation_metrics",
            "sensitivity_values",
            "phase1_reconciliation",
            "sonar_rounding_check",
        )
    }
    for c in calibrations:
        x, v = c.reference, c.voltage
        full = np.ones(len(v), dtype=bool)
        vi = LinearModel(c.vi_slope, c.vi_intercept)
        models = verify_solvers(v, x)
        ols = models["closed_form"]

        def add_model(name: str, model: LinearModel, mask: np.ndarray) -> dict:
            m, rows = model_rows(c, name, model, mask)
            out["calibration_metrics"].append(m)
            out["calibration_residuals"].extend(rows)
            return m

        def add_solvers(sample: str, fits: dict[str, LinearModel]) -> None:
            primary = fits["closed_form"]
            for method, fitted in fits.items():
                out["solver_agreement"].append(
                    dict(
                        sensor=c.spec.key,
                        sample=sample,
                        method=method,
                        physical_unit=c.spec.unit,
                        slope=fitted.slope,
                        intercept=fitted.intercept,
                        slope_delta=fitted.slope - primary.slope,
                        intercept_delta=fitted.intercept - primary.intercept,
                    )
                )

        add_solvers("all", models)
        vi_metrics = add_model("recorded_vi", vi, full)
        ols_metrics = add_model("ols_all", ols, full)
        for label, model in (("recorded_vi", vi), ("ols_all", ols)):
            out["sensitivity_values"].append(
                dict(
                    sensor=c.spec.key,
                    model=label,
                    signal_stage="recorded_output",
                    sensitivity_V_per_physical_unit=model.inverse_sensitivity,
                    physical_unit=c.spec.unit,
                )
            )
            if c.spec.key == "ultrasonic_distance_sensor":
                out["sensitivity_values"].append(
                    dict(
                        sensor=c.spec.key,
                        model=label,
                        signal_stage="pre_amplifier_assuming_nominal_gain_2",
                        sensitivity_V_per_physical_unit=model.inverse_sensitivity / 2,
                        physical_unit=c.spec.unit,
                    )
                )
        for diag in observation_influence(v, x):
            i = diag.pop("index")
            out["influence"].append(
                dict(
                    sensor=c.spec.key,
                    observation_id=c.ids[i],
                    physical_unit=c.spec.unit,
                    reference_value=c.reference_text[i],
                    output_voltage_V=c.voltage_text[i],
                    **diag,
                )
            )

        if c.spec.key == "rotary_potentiometer":
            subset = x != 180
            subset_name = "ols_without_180_sensitivity"
            vi_subset_name = "recorded_vi_without_180_evaluation"
        elif c.spec.key == "ultrasonic_distance_sensor":
            subset = c.in_nominal_range
            subset_name = "ols_20_to_70_sensitivity"
            vi_subset_name = "recorded_vi_20_to_70_evaluation"
            # Necessary OLS intercept condition under nearest rounding.
            mean_v = float(v.mean())
            mean_residual = vi_metrics["mean_residual"]
            bound = abs(vi.slope) * 0.005 + 0.5 * (mean_v + 0.005) + 0.0005
            out["sonar_rounding_check"].append(
                dict(
                    sample="all_7",
                    mean_voltage_V=mean_v,
                    mean_reference_cm=float(x.mean()),
                    mean_residual_cm=mean_residual,
                    maximum_rounding_change_cm=bound,
                    margin_cm=abs(mean_residual) - bound,
                    conventional_rounding_sufficient=abs(mean_residual) <= bound,
                    assumption="fixed nominal positions; intercept OLS; nearest rounding",
                )
            )
        else:
            continue
        subset_models = verify_solvers(v[subset], x[subset])
        add_solvers(subset_name, subset_models)
        restricted = subset_models["closed_form"]
        restricted_metrics = add_model(subset_name, restricted, subset)
        add_model(vi_subset_name, vi, subset)
        # Compare both fits on the same retained observations as well as native sets.
        full_on_subset = add_model("ols_all_on_retained_sample", ols, subset)
        restricted_on_full = add_model(
            "restricted_ols_on_full_sample", restricted, full
        )
        omitted = np.flatnonzero(~subset)
        if len(omitted) != 1:
            raise ValueError("Expected one exploratory omission.")
        i = omitted[0]
        out["sensitivity_analysis"].append(
            dict(
                sensor=c.spec.key,
                physical_unit=c.spec.unit,
                omitted_id=c.ids[i],
                omitted_reference=c.reference_text[i],
                omitted_voltage_V=c.voltage_text[i],
                full_n=len(v),
                restricted_n=int(subset.sum()),
                full_slope=ols.slope,
                restricted_slope=restricted.slope,
                delta_slope=restricted.slope - ols.slope,
                slope_change_pct=100 * (restricted.slope - ols.slope) / abs(ols.slope),
                full_intercept=ols.intercept,
                restricted_intercept=restricted.intercept,
                delta_intercept=restricted.intercept - ols.intercept,
                full_fit_r_squared=ols_metrics["r_squared"],
                restricted_fit_r_squared=restricted_metrics["r_squared"],
                full_fit_rmse=ols_metrics["rmse"],
                restricted_fit_rmse=restricted_metrics["rmse"],
                full_model_on_retained_rmse=full_on_subset["rmse"],
                restricted_model_on_full_rmse=restricted_on_full["rmse"],
                omitted_prediction=float(restricted.predict(v[i])),
                omitted_residual=float(x[i] - restricted.predict(v[i])),
            )
        )

    for c, check in zip(calibrations, checks):
        if c.spec != check.spec:
            raise ValueError("Mismatched sensor phases.")
        append_validation(out, c, check)
    reconcile_phase1(out, snapshot)
    return out


def append_validation(out: dict, c: CalibrationData, check: ValidationData) -> None:
    """Process actual reported indications, never reconstruct missing voltages."""
    for ident, xs, ys in zip(check.ids, check.reference_text, check.indicated_text):
        x, y = float(xs), float(ys)
        # Decimal subtraction preserves recorded error precision.
        e = float(Decimal(ys) - Decimal(xs))
        out["validation_observations"].append(
            dict(
                sensor=check.spec.key,
                observation_id=ident,
                physical_unit=check.spec.unit,
                reference_value=xs,
                indicated_value=ys,
                signed_error=e,
                absolute_error=abs(e),
                absolute_relative_error_pct=absolute_relative_pct(x, y),
                reference_shared_with_calibration=x in c.reference,
                raw_voltage_available=False,
                evidence_status="transcription_only",
            )
        )
    out["validation_metrics"].append(
        dict(
            sensor=check.spec.key,
            physical_unit=check.spec.unit,
            **validation_metrics(check.reference, check.indicated),
        )
    )


def reconcile_phase1(out: dict, snapshot: Path) -> None:
    """Compare computed metrics with Phase I reference values, not fit inputs."""
    rows = out["phase1_reconciliation"]

    def compare(key: str, field: str, expected: str, actual: float | int) -> None:
        target = float(expected)
        passed = bool(np.isclose(float(actual), target, rtol=1e-10, atol=1e-10))
        rows.append(
            dict(
                key=key,
                metric=field,
                phase1_value=expected,
                phase2_value=actual,
                difference=float(actual) - target,
                status="match" if passed else "mismatch",
            )
        )
        if not passed:
            raise ArithmeticError(f"Phase I reconciliation failed: {key}: {field}")

    for file, result, keys in (
        ("calibration_metrics.csv", "calibration_metrics", ["sensor", "model"]),
        ("validation_metrics.csv", "validation_metrics", ["sensor"]),
    ):
        index = {tuple(r[k] for k in keys): r for r in out[result]}
        for reference in read_csv(snapshot / "reference_calculations" / file):
            key = tuple(reference[k] for k in keys)
            actual = index[key]
            if actual["physical_unit"] != reference["physical_unit"]:
                raise ArithmeticError("Metric unit mismatch.")
            for field in reference:
                if field not in keys + ["physical_unit"]:
                    compare("/".join(key), field, reference[field], actual[field])
    # Match the Phase I row-level outputs as well as aggregate metrics.
    raw_cal, raw_validation = load_verified(snapshot)
    calibration_index = {
        (r["observation_id"], r["model"]): r for r in out["calibration_residuals"]
    }
    validation_index = {r["observation_id"]: r for r in out["validation_observations"]}
    for c, check in zip(raw_cal, raw_validation):
        file = (
            snapshot
            / "reference_calculations"
            / f"{c.spec.key}_calibration_calculations.csv"
        )
        for row in read_csv(file):
            for prefix, model in (("vi", "recorded_vi"), ("ols", "ols_all")):
                new = calibration_index[(row["observation_id"], model)]
                for old, field in (
                    ("prediction", "predicted_value"),
                    ("residual", "residual"),
                    ("absolute_residual", "absolute_residual"),
                ):
                    compare(
                        f"{row['observation_id']}/{model}",
                        old,
                        row[f"{prefix}_{old}"],
                        new[field],
                    )
                if prefix == "vi":
                    if row["vi_signed_residual_over_reference"]:
                        compare(
                            f"{row['observation_id']}/{model}",
                            "signed_residual_over_reference",
                            row["vi_signed_residual_over_reference"],
                            new["residual"] / float(row["reference_value"]),
                        )
                    elif float(row["reference_value"]) != 0:
                        raise ArithmeticError("Unexpected undefined Phase I ratio.")
        file = (
            snapshot
            / "reference_calculations"
            / f"{check.spec.key}_validation_calculations.csv"
        )
        for row in read_csv(file):
            actual = validation_index[row["observation_id"]]
            for field in (
                "signed_error",
                "absolute_error",
                "absolute_relative_error_pct",
            ):
                compare(row["observation_id"], field, row[field], actual[field])
    for row in read_csv(
        snapshot / "reference_calculations/ultrasonic_20_to_70_sensitivity.csv"
    ):
        for prefix, model in (
            ("ols_subset", "ols_20_to_70_sensitivity"),
            ("vi", "recorded_vi_20_to_70_evaluation"),
        ):
            new = calibration_index[(row["observation_id"], model)]
            for old, field in (
                ("prediction", "predicted_value"),
                ("residual", "residual"),
            ):
                compare(
                    f"{row['observation_id']}/{model}",
                    old,
                    row[f"{prefix}_{old}"],
                    new[field],
                )
