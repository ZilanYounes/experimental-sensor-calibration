"""Independently verify and regenerate report tables from audited inputs."""

from __future__ import annotations

import csv
import json
import math
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path

from .data import DEFAULT_ROOT, verify_manifest

SENSORS = (
    ("rotary_potentiometer", "Rotary", "angle_deg", "°", "Angle (°)"),
    ("ultrasonic_distance_sensor", "Ultrasonic", "distance_cm", "cm", "Distance (cm)"),
    ("piezoresistive_sensor", "Beam", "beam_position_cm", "cm", "Displacement (cm)"),
)
NAMES = ["Rotary potentiometer", "Ultrasonic distance", "Piezoresistive beam"]
VI = "recorded_vi"
OLS = "ols_all"
RESTRICTED = ("ols_without_180_sensitivity", "ols_20_to_70_sensitivity")


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def fit(data):
    x, y = zip(*data)
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((v - mx) ** 2 for v in x)
    a = sum((v - mx) * (q - my) for v, q in data) / sxx
    return a, my - a * mx


def metrics(data, a, b):
    x, y = zip(*data)
    my = sum(y) / len(y)
    e = [q - a * v - b for v, q in data]
    sse = sum(r * r for r in e)
    sst = sum((q - my) ** 2 for q in y)
    return dict(
        n=len(data),
        slope=a,
        intercept=b,
        inverse_sensitivity=1 / a,
        sse=sse,
        sst=sst,
        r_squared=1 - sse / sst,
        rmse=(sse / len(data)).sqrt(),
        mae=sum(abs(r) for r in e) / len(data),
        max_abs_residual=max(abs(r) for r in e),
        mean_residual=sum(e) / len(data),
    )


def tex_num(value, places):
    return f"{D(str(value)):.{places}f}".replace("-", r"\ensuremath{-}")


def write_csv(path, records):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def require(condition: bool, message: str) -> None:
    """Fail closed even when Python is invoked with optimisation enabled."""
    if not condition:
        raise ValueError(message)


def main(root: Path = DEFAULT_ROOT) -> None:
    """Reconcile report values using independent Decimal arithmetic."""
    n_manifest = verify_manifest(root / "data")
    generated = root / "report/generated"
    generated.mkdir(parents=True, exist_ok=True)
    result = root / "results"
    raw = root / "data/observations"
    mc = rows(result / "calibration_metrics.csv")
    lookup = {(r["sensor"], r["model"]): r for r in mc}
    sens = {r["sensor"]: r for r in rows(result / "sensitivity_analysis.csv")}
    inf = {
        (r["sensor"], r["observation_id"]): r for r in rows(result / "influence.csv")
    }
    val = rows(result / "validation_observations.csv")
    raw_coefficients = {
        r["sensor"]: r for r in rows(raw / "recorded_calibration_parameters.csv")
    }
    checks, macros, datasets = [], {}, {}

    def check(location, file, key, field, published, independent, places):
        a, b = D(str(published)), D(str(independent))
        require(
            math.isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-10),
            f"Report mismatch: {location}, {file}, {key}, {field}: {a} versus {b}",
        )
        display = f"{b:.{places}f}"
        checks.append(
            dict(
                report_location=location,
                result_source=file,
                row_key=key,
                field=field,
                source_value=str(a),
                independent_value=str(b),
                displayed_value=display,
                status="match",
            )
        )
        return display

    def macro(name, loc, file, key, field, value, independent, places):
        display = check(loc, file, key, field, value, independent, places)
        macros[name] = tex_num(display, places)
        return display

    model_lines = []
    sensitivity_lines = []
    validation_lines = []
    for j, (sensor, label, ref, unit, _) in enumerate(SENSORS):
        prefix = ("Rot", "Son", "Beam")[j]
        rr = rows(raw / f"{sensor}_calibration.csv")
        pairs = [(D(r["output_voltage_V"]), D(r[ref])) for r in rr]
        datasets[sensor] = pairs
        # Independently fit decimal arithmetic on all original rows, and on
        # the exploratory sensitivity subsets. The recorded VI line is fixed.
        a, b = fit(pairs)
        fixed = lookup[sensor, VI]
        original_coeff = raw_coefficients[sensor]
        fixed_a = D(original_coeff["vi_slope_physical_unit_per_V"])
        fixed_b = D(original_coeff["vi_intercept_physical_unit"])
        require(
            D(fixed["slope"]) == fixed_a and D(fixed["intercept"]) == fixed_b,
            f"Recorded coefficient mismatch: {sensor}",
        )
        for model, tag, pa, pb in [(VI, "VI", fixed_a, fixed_b), (OLS, "OLS", a, b)]:
            m = lookup[sensor, model]
            im = metrics(pairs, pa, pb)
            key = f"{sensor}/{model}"
            formatted = {}
            for field, places in [
                ("n", 0),
                ("slope", 3),
                ("intercept", 3),
                ("r_squared", 6),
                ("rmse", 4),
                ("mae", 4),
            ]:
                formatted[field] = check(
                    "Table 2; Results",
                    "results/calibration_metrics.csv",
                    key,
                    field,
                    m[field],
                    im[field],
                    places,
                )
            for field in (
                "sse",
                "sst",
                "inverse_sensitivity",
                "mean_residual",
                "max_abs_residual",
            ):
                check(
                    "Results; supporting metric audit",
                    "results/calibration_metrics.csv",
                    key,
                    field,
                    m[field],
                    im[field],
                    6,
                )
            # Fixed VI coefficients retain source precision in table.
            if model == VI:
                ps = original_coeff["vi_slope_physical_unit_per_V"]
                pi = original_coeff["vi_intercept_physical_unit"]
            else:
                ps, pi = formatted["slope"], formatted["intercept"]
            model_lines.append(
                " & ".join(
                    [
                        label if model == VI else "",
                        tag,
                        formatted["n"],
                        ps,
                        pi,
                        formatted["r_squared"],
                        formatted["rmse"],
                        formatted["mae"],
                    ]
                )
                + r" \\"
            )
            if model == OLS:
                macro(
                    prefix + "Sensitivity",
                    "Section 5",
                    "results/calibration_metrics.csv",
                    key,
                    "inverse_sensitivity",
                    m["inverse_sensitivity"],
                    1 / a,
                    6,
                )
        if j < 2:
            index = len(pairs) - 1 if j == 0 else 0
            keep = [r for i, r in enumerate(pairs) if i != index]
            ra, rb = fit(keep)
            f = metrics(pairs, a, b)
            r = metrics(keep, ra, rb)
            rf = metrics(pairs, ra, rb)
            fr = metrics(keep, a, b)
            v, q = pairs[index]
            d = sens[sensor]
            xmean = sum(vv for vv, _ in pairs) / len(pairs)
            h = D(1) / len(pairs) + (v - xmean) ** 2 / sum(
                (vv - xmean) ** 2 for vv, _ in pairs
            )
            residual = q - a * v - b
            cook = residual**2 / (2 * (f["sse"] / (len(pairs) - 2))) * h / (1 - h) ** 2
            ident = rr[index]["observation_id"]
            om = inf[sensor, ident]
            vals = [
                ("RestrictedSlope", "restricted_slope", ra, 3),
                ("RestrictedIntercept", "restricted_intercept", rb, 3),
                ("SlopeChange", "slope_change_pct", 100 * (ra - a) / a, 2),
                ("RestrictedRtwo", "restricted_fit_r_squared", r["r_squared"], 6),
                ("FullRMSE", "full_fit_rmse", f["rmse"], 4),
                ("RestrictedRMSE", "restricted_fit_rmse", r["rmse"], 4),
                ("FullOnRetained", "full_model_on_retained_rmse", fr["rmse"], 4),
                ("RestrictedOnFull", "restricted_model_on_full_rmse", rf["rmse"], 4),
                ("OmittedPrediction", "omitted_prediction", ra * v + rb, 3),
                ("OmittedResidual", "omitted_residual", q - ra * v - rb, 3),
            ]
            fmt = {}
            for suffix, field, ind, places in vals:
                fmt[suffix] = macro(
                    prefix + suffix,
                    "Table 3; Sections 5.2–5.3",
                    "results/sensitivity_analysis.csv",
                    sensor,
                    field,
                    d[field],
                    ind,
                    places,
                )
            macro(
                prefix + "Leverage",
                "Sections 5.2–5.3",
                "results/influence.csv",
                ident,
                "leverage",
                om["leverage"],
                h,
                3,
            )
            macro(
                prefix + "Cook",
                "Sections 5.2–5.3",
                "results/influence.csv",
                ident,
                "cooks_distance",
                om["cooks_distance"],
                cook,
                3,
            )
            macro(
                prefix + "Residual",
                "Sections 5.2–5.3",
                "results/influence.csv",
                ident,
                "full_residual",
                om["full_residual"],
                residual,
                3,
            )
            sensitivity_lines.append(
                " & ".join(
                    [
                        label,
                        fmt["SlopeChange"],
                        fmt["FullRMSE"],
                        fmt["RestrictedOnFull"],
                        fmt["FullOnRetained"],
                        fmt["RestrictedRMSE"],
                        fmt["OmittedResidual"],
                    ]
                )
                + r" \\"
            )
        # Independent check of reported indication pairs against raw values.
        vr = rows(raw / f"{sensor}_validation.csv")
        # Input headers vary by sensor; take two physical columns in their audited order.
        cols = list(vr[0])[1:3]
        for original in vr:
            y, z = [D(original[k]) for k in cols]
            match = next(
                r for r in val if r["observation_id"] == original["observation_id"]
            )
            require(
                D(match["reference_value"]) == y and D(match["indicated_value"]) == z,
                f"Indication pair mismatch: {original['observation_id']}",
            )
            error, rel = z - y, 100 * abs(z - y) / abs(y)
            key = original["observation_id"]
            es = check(
                "Table 4; Figure 4",
                "results/validation_observations.csv",
                key,
                "signed_error",
                match["signed_error"],
                error,
                1,
            )
            ae = check(
                "Table 4; Figure 4",
                "results/validation_observations.csv",
                key,
                "absolute_error",
                match["absolute_error"],
                abs(error),
                1,
            )
            rels = check(
                "Table 4",
                "results/validation_observations.csv",
                key,
                "absolute_relative_error_pct",
                match["absolute_relative_error_pct"],
                rel,
                2,
            )
            validation_lines.append(
                " & ".join([label, original[cols[0]], original[cols[1]], es, ae, rels])
                + r" \\"
            )
    # Conditional rounding bound is independently derived with exact decimals.
    d = rows(result / "sonar_rounding_check.csv")[0]
    sonar = datasets[SENSORS[1][0]]
    mx = sum(v for v, _ in sonar) / len(sonar)
    my = sum(q for _, q in sonar) / len(sonar)
    av, bv = D("132"), D("0.838")
    mean_e = my - av * mx - bv
    bound = abs(av) * D(".005") + D(".5") * abs(mx) + D(".5") * D(".005") + D(".0005")
    for suffix, field, number, places in [
        ("MeanV", "mean_voltage_V", mx, 6),
        ("MeanReference", "mean_reference_cm", my, 0),
        ("MeanResidual", "mean_residual_cm", mean_e, 6),
        ("RoundingBound", "maximum_rounding_change_cm", bound, 6),
        ("RoundingMargin", "margin_cm", abs(mean_e) - bound, 6),
    ]:
        macro(
            "Son" + suffix,
            "Section 5.4",
            "results/sonar_rounding_check.csv",
            "all_7",
            field,
            d[field],
            number,
            places,
        )
    require(
        abs(mean_e) > bound and d["conventional_rounding_sufficient"] == "False",
        "Sonar rounding condition mismatch",
    )
    # Check source evidence and all figure residuals independently.
    residuals = rows(result / "calibration_residuals.csv")
    for r in residuals:
        m = lookup[r["sensor"], r["model"]]
        pred = D(m["slope"]) * D(r["output_voltage_V"]) + D(m["intercept"])
        check(
            "Figure 2; underlying pointwise residuals",
            "results/calibration_residuals.csv",
            r["observation_id"] + "/" + r["model"],
            "residual",
            r["residual"],
            D(r["reference_value"]) - pred,
            6,
        )
    solvers = rows(result / "solver_agreement.csv")
    max_delta = max(abs(D(r["slope_delta"])) for r in solvers)
    require(
        len(solvers) == 15 and max_delta <= D("1e-10"), "Solver reconciliation failed"
    )
    receipt = json.loads((result / "run_receipt.json").read_text())
    matches = rows(result / "phase1_reconciliation.csv")
    require(
        len(matches) == 276 and all(r["status"] == "match" for r in matches),
        "Phase I comparison mismatch",
    )
    require(
        receipt["verified_manifest_records"] == 16, "Run receipt input count mismatch"
    )
    require(
        len(rows(raw / "recorded_calibration_parameters.csv")) == 3,
        "Recorded parameter count mismatch",
    )
    (generated / "numbers.tex").write_text(
        "\n".join(r"\newcommand{\%s}{%s}" % pair for pair in macros.items()) + "\n",
        encoding="utf-8",
    )
    for name, lines in [
        ("model_rows", model_lines),
        ("sensitivity_rows", sensitivity_lines),
        ("validation_rows", validation_lines),
    ]:
        (generated / f"{name}.tex").write_text(
            "\n".join(line.replace(" & -", r" & \ensuremath{-}") for line in lines)
            + "\n"
            + r"\bottomrule"
            + "\n"
        )
    require(len(checks) == 206, "Independent report comparison count mismatch")
    write_csv(result / "report_reconciliation.csv", checks)
    print(
        f"PASS: {n_manifest} candidate input manifest entries; {len(checks)} independent numerical checks."
    )
    print("PASS: 276/276 Phase I numerical reconciliations, 15 solver records.")


if __name__ == "__main__":
    with localcontext() as ctx:
        ctx.prec = 50
        main()
