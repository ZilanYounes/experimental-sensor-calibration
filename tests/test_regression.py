"""Analytical tests. All numeric fixtures in this module are synthetic."""

import unittest

import numpy as np

from sensor_analysis.regression import (
    absolute_relative_pct,
    calibration_metrics,
    fit_closed_form,
    fit_numpy,
    fit_scipy,
    observation_influence,
    validation_metrics,
    verify_solvers,
)


class RegressionTests(unittest.TestCase):
    def test_exact_synthetic_line(self):
        v = np.array([0.0, 1.0, 2.0, 3.0])
        x = 2 * v + 3
        for model in verify_solvers(v, x).values():
            self.assertAlmostEqual(model.slope, 2)
            self.assertAlmostEqual(model.intercept, 3)
            self.assertAlmostEqual(model.inverse_sensitivity, 0.5)

    def test_negative_slope(self):
        m = fit_closed_form(np.array([1.0, 2.0, 3.0]), np.array([4.0, 1.0, -2.0]))
        self.assertEqual(m.slope, -3.0)
        self.assertAlmostEqual(m.inverse_sensitivity, -1 / 3)

    def test_large_predictor_offset(self):
        v = np.array([1e10, 1e10 + 1, 1e10 + 2, 1e10 + 3])
        x = 4 * (v - 1e10) + 2
        for m in verify_solvers(v, x).values():
            self.assertAlmostEqual(m.slope, 4)
            np.testing.assert_allclose(m.predict(v), x)

    def test_constant_predictor_rejected(self):
        for solver in (fit_closed_form, fit_numpy, fit_scipy):
            with self.subTest(solver=solver.__name__), self.assertRaises(ValueError):
                solver(np.ones(3), np.arange(3))

    def test_zero_slope_sensitivity_undefined(self):
        model = fit_closed_form(np.arange(3), np.ones(3))
        self.assertEqual(model.slope, 0.0)
        self.assertIsNone(model.inverse_sensitivity)

    def test_dimensions_and_nonfinite(self):
        for v, x in (([1, 2], [1]), ([1, np.nan], [1, 2]), ([[1, 2]], [[3, 4]])):
            with self.subTest(v=v), self.assertRaises(ValueError):
                fit_closed_form(v, x)

    def test_metrics_hand_calculation(self):
        x, y = np.array([1.0, 2.0, 3.0]), np.array([0.0, 2.0, 5.0])
        m = calibration_metrics(x, y)
        self.assertEqual(m["sse"], 5)
        self.assertEqual(m["sst"], 2)
        self.assertEqual(m["r_squared"], -1.5)
        self.assertAlmostEqual(m["rmse"], np.sqrt(5 / 3))
        self.assertEqual(m["mae"], 1)
        self.assertEqual(m["max_abs_residual"], 2)
        self.assertAlmostEqual(m["mean_residual"], -1 / 3)

    def test_constant_reference_r_squared_undefined(self):
        self.assertIsNone(calibration_metrics(np.ones(3), np.zeros(3))["r_squared"])

    def test_zero_reference_relative_error(self):
        self.assertIsNone(absolute_relative_pct(0.0, 0.5))
        self.assertIsNone(absolute_relative_pct(0.0, 0.0))
        self.assertAlmostEqual(absolute_relative_pct(-2, -1), 50)
        self.assertEqual(absolute_relative_pct(2, 2), 0)

    def test_validation_sign(self):
        m = validation_metrics([1, 3], [2, 1])
        self.assertAlmostEqual(m["mean_signed_error"], -0.5)
        self.assertAlmostEqual(m["mae"], 1.5)
        self.assertAlmostEqual(m["rmse"], np.sqrt(2.5))

    def test_leverage_and_press(self):
        v, x = np.arange(5, dtype=float), np.array([1, 3, 5, 6, 12])
        rows = observation_influence(v, x)
        self.assertAlmostEqual(sum(r["leverage"] for r in rows), 2)
        for row in rows:
            self.assertAlmostEqual(row["deleted_residual"], row["press_identity"])

    def test_influence_exact_fit_undefined_cook(self):
        v = np.arange(5, dtype=float)
        self.assertTrue(
            all(
                r["cooks_distance"] is None for r in observation_influence(v, 2 * v + 1)
            )
        )

    def test_influence_rank_loss(self):
        rows = observation_influence([0, 0, 1], [1, 2, 3])
        self.assertIsNone(rows[2]["deleted_slope"])
        self.assertIsNone(rows[2]["deleted_residual"])
