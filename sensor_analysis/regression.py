"""Regression, descriptive loss metrics and exploratory observation influence."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class LinearModel:
    """Inverse calibration: physical reference = slope * voltage + intercept."""

    slope: float
    intercept: float

    def predict(self, voltage: np.ndarray) -> np.ndarray:
        return self.slope * np.asarray(voltage, dtype=float) + self.intercept

    @property
    def inverse_sensitivity(self) -> float | None:
        """Reciprocal slope (V/physical unit), not a direct forward regression."""
        return None if self.slope == 0 else 1.0 / self.slope


def paired(
    a: np.ndarray, b: np.ndarray, minimum: int = 1
) -> tuple[np.ndarray, np.ndarray]:
    """Require paired, finite, one-dimensional arrays of sufficient length."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.ndim != 1 or a.shape != b.shape or len(a) < minimum:
        raise ValueError("Expected equally sized one-dimensional paired arrays.")
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError("Non-finite measurement.")
    return a, b


def _fit_inputs(
    voltage: np.ndarray, reference: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    v, x = paired(voltage, reference, 2)
    if np.ptp(v) == 0:
        raise ValueError("OLS slope undefined for a constant predictor.")
    return v, x


def fit_closed_form(voltage: np.ndarray, reference: np.ndarray) -> LinearModel:
    """Centred closed-form OLS; avoids raw-sum cancellation."""
    v, x = _fit_inputs(voltage, reference)
    vc, xc = v - v.mean(), x - x.mean()
    slope = float(np.dot(vc, xc) / np.dot(vc, vc))
    return LinearModel(slope, float(x.mean() - slope * v.mean()))


def fit_numpy(voltage: np.ndarray, reference: np.ndarray) -> LinearModel:
    """Solve a centred design by NumPy least squares, not normal equations."""
    v, x = _fit_inputs(voltage, reference)
    design = np.column_stack((v - v.mean(), np.ones(len(v))))
    beta, _, rank, _ = np.linalg.lstsq(design, x, rcond=None)
    if rank != 2:
        raise ValueError("Numerically rank-deficient design.")
    return LinearModel(float(beta[0]), float(beta[1] - beta[0] * v.mean()))


def fit_scipy(voltage: np.ndarray, reference: np.ndarray) -> LinearModel:
    """Cross-check with SciPy linregress; only use descriptive coefficients."""
    v, x = _fit_inputs(voltage, reference)
    result = stats.linregress(v, x)
    return LinearModel(float(result.slope), float(result.intercept))


def verify_solvers(
    voltage: np.ndarray, reference: np.ndarray
) -> dict[str, LinearModel]:
    """Independent code paths; fail if coefficient or prediction agreement fails."""
    models = {
        "closed_form": fit_closed_form(voltage, reference),
        "numpy_lstsq": fit_numpy(voltage, reference),
        "scipy_linregress": fit_scipy(voltage, reference),
    }
    primary = models["closed_form"]
    for name, model in models.items():
        np.testing.assert_allclose(
            [model.slope, model.intercept],
            [primary.slope, primary.intercept],
            rtol=1e-11,
            atol=1e-11,
            err_msg=name,
        )
        np.testing.assert_allclose(
            model.predict(voltage),
            primary.predict(voltage),
            rtol=1e-11,
            atol=1e-11,
            err_msg=name,
        )
    return models


def calibration_metrics(reference: np.ndarray, prediction: np.ndarray) -> dict:
    """Evaluate one fixed model on one stated calibration sample.

    Residual is reference minus prediction. R² is undefined for zero SST.
    """
    x, y = paired(reference, prediction)
    r = x - y
    sse = float(np.dot(r, r))
    sst = float(np.dot(x - x.mean(), x - x.mean()))
    return {
        "n": len(x),
        "sse": sse,
        "sst": sst,
        "r_squared": None if sst == 0 else 1.0 - sse / sst,
        "rmse": float(np.sqrt(sse / len(x))),
        "mae": float(np.mean(np.abs(r))),
        "max_abs_residual": float(np.max(np.abs(r))),
        "mean_residual": float(np.mean(r)),
    }


def absolute_relative_pct(reference: float, indicated: float) -> float | None:
    """Relative absolute error in percent, undefined at zero reference."""
    if reference == 0:
        return None
    return 100 * abs(indicated - reference) / abs(reference)


def validation_metrics(reference: np.ndarray, indication: np.ndarray) -> dict:
    """Summarise observed indications only (indicated minus reference)."""
    x, y = paired(reference, indication)
    e = y - x
    return {
        "n": len(x),
        "mean_signed_error": float(np.mean(e)),
        "mae": float(np.mean(np.abs(e))),
        "rmse": float(np.sqrt(np.mean(e**2))),
        "max_absolute_error": float(np.max(np.abs(e))),
    }


def observation_influence(voltage: np.ndarray, reference: np.ndarray) -> list[dict]:
    """Refit after deleting each row; optional Cook's D is descriptive only.

    Use exact deleted refits, cross-checked against the PRESS identity.
    Undefined deleted fits (rank loss) or Cook's D (zero residual variance)
    are represented by None; no thresholds or significance claims.
    """
    v, x = _fit_inputs(voltage, reference)
    if len(v) < 3:
        raise ValueError("Need at least three rows for deleted-fit diagnostics.")
    model = fit_closed_form(v, x)
    r = x - model.predict(v)
    vc = v - v.mean()
    leverage = 1.0 / len(v) + vc**2 / np.dot(vc, vc)
    sse = float(np.dot(r, r))
    mse = sse / (len(v) - 2)
    # Treat a residual vector within floating-point noise as exact agreement.
    scale = max(1.0, float(np.max(np.abs(x))))
    zero_variance = np.max(np.abs(r)) <= 32 * np.finfo(float).eps * scale
    results = []
    for i, h in enumerate(leverage):
        keep = np.arange(len(v)) != i
        row = dict(index=i, leverage=float(h), full_residual=float(r[i]))
        if 1 - h <= 32 * np.finfo(float).eps or np.ptp(v[keep]) == 0:
            row.update(
                deleted_slope=None,
                deleted_intercept=None,
                delta_slope=None,
                delta_intercept=None,
                deleted_prediction=None,
                deleted_residual=None,
                press_identity=None,
                cooks_distance=None,
            )
        else:
            deleted = fit_closed_form(v[keep], x[keep])
            prediction = float(deleted.predict(v[i]))
            error = float(x[i] - prediction)
            press = float(r[i] / (1 - h))
            np.testing.assert_allclose(error, press, rtol=1e-9, atol=1e-9)
            cooks = (
                None
                if zero_variance
                else float(r[i] ** 2 * h / (2 * mse * (1 - h) ** 2))
            )
            row.update(
                deleted_slope=deleted.slope,
                deleted_intercept=deleted.intercept,
                delta_slope=deleted.slope - model.slope,
                delta_intercept=deleted.intercept - model.intercept,
                deleted_prediction=prediction,
                deleted_residual=error,
                press_identity=press,
                cooks_distance=cooks,
            )
        results.append(row)
    return results
