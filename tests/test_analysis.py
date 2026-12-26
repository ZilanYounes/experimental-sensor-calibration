"""Regression and reconciliation tests on the immutable experimental snapshot."""

import unittest

import numpy as np

from sensor_analysis.analysis import analyse
from sensor_analysis.data import DEFAULT_ROOT, verify_manifest


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = DEFAULT_ROOT / "data"
        cls.results = analyse(cls.snapshot)
        cls.metrics = {
            (r["sensor"], r["model"]): r for r in cls.results["calibration_metrics"]
        }

    def test_phase1_matches(self):
        checks = self.results["phase1_reconciliation"]
        self.assertEqual(len(checks), 276)
        self.assertTrue(all(r["status"] == "match" for r in checks))

    def test_primary_coefficients_and_counts(self):
        expected = (
            ("rotary_potentiometer", 56.03398741632429, -61.77205734478693, 7),
            ("ultrasonic_distance_sensor", 140.22894521668027, -2.66966475878985, 7),
            ("piezoresistive_sensor", -2.7465893999758544, 6.383073765543885, 5),
        )
        for name, slope, intercept, n in expected:
            row = self.metrics[(name, "ols_all")]
            self.assertEqual(row["n"], n)
            np.testing.assert_allclose(
                [row["slope"], row["intercept"]], [slope, intercept]
            )
            self.assertAlmostEqual(row["mean_residual"], 0)

    def test_solver_agreement_all_and_restricted(self):
        rows = self.results["solver_agreement"]
        self.assertEqual(len(rows), 15)
        self.assertLess(max(abs(r["slope_delta"]) for r in rows), 1e-10)
        self.assertLess(max(abs(r["intercept_delta"]) for r in rows), 1e-10)

    def test_fixed_line_r_squared_not_ols_r_squared(self):
        key = "ultrasonic_distance_sensor"
        vi, ols = self.metrics[(key, "recorded_vi")], self.metrics[(key, "ols_all")]
        self.assertAlmostEqual(vi["r_squared"], 0.975703761429)
        self.assertAlmostEqual(ols["r_squared"], 0.981602616517)
        self.assertLess(vi["r_squared"], ols["r_squared"])

    def test_sensor_specific_restricted_rows(self):
        rows = self.results["sensitivity_analysis"]
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["omitted_reference"] for r in rows], ["180", "10"])
        self.assertEqual([r["full_n"] for r in rows], [7, 7])
        self.assertEqual([r["restricted_n"] for r in rows], [6, 6])
        self.assertAlmostEqual(rows[0]["omitted_residual"], 18.79849237803532)
        self.assertAlmostEqual(rows[1]["omitted_residual"], -8.69009584664537)

    def test_rounded_sonar_coefficients_not_sufficient(self):
        row = self.results["sonar_rounding_check"][0]
        self.assertFalse(row["conventional_rounding_sufficient"])
        self.assertGreater(row["margin_cm"], 0)

    def test_validation_no_predicted_or_voltage_values(self):
        rows = self.results["validation_observations"]
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(not r["raw_voltage_available"] for r in rows))
        self.assertTrue(
            all(
                "predicted_value" not in r and "output_voltage_V" not in r for r in rows
            )
        )
        self.assertEqual(
            [r["reference_shared_with_calibration"] for r in rows],
            [True, True, True, True, False, False],
        )
        self.assertEqual(
            [r["signed_error"] for r in rows], [2.3, 1.6, -0.1, -0.5, 0.0, 0.0]
        )

    def test_units_and_sensitivity(self):
        self.assertAlmostEqual(
            self.metrics[("rotary_potentiometer", "recorded_vi")][
                "inverse_sensitivity"
            ],
            1 / 56,
        )
        self.assertEqual(
            self.metrics[("rotary_potentiometer", "recorded_vi")]["physical_unit"],
            "deg",
        )
        self.assertEqual(
            self.metrics[("piezoresistive_sensor", "recorded_vi")]["physical_unit"],
            "cm",
        )
        sonar = [
            r
            for r in self.results["sensitivity_values"]
            if r["sensor"] == "ultrasonic_distance_sensor"
            and r["model"] == "recorded_vi"
        ]
        self.assertAlmostEqual(
            sonar[0]["sensitivity_V_per_physical_unit"],
            2 * sonar[1]["sensitivity_V_per_physical_unit"],
        )

    def test_influence_has_only_calibration_ids(self):
        rows = self.results["influence"]
        self.assertEqual(len(rows), 19)
        self.assertTrue(all("-C" in r["observation_id"] for r in rows))
        for key in (
            "rotary_potentiometer",
            "ultrasonic_distance_sensor",
            "piezoresistive_sensor",
        ):
            self.assertAlmostEqual(
                sum(r["leverage"] for r in rows if r["sensor"] == key), 2
            )

    def test_snapshot_is_unchanged(self):
        self.assertEqual(verify_manifest(self.snapshot), 16)
