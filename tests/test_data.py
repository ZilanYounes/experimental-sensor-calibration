"""Integrity and schema tests using a verified snapshot and isolated copies."""

import shutil
import tempfile
import unittest
from pathlib import Path

from sensor_analysis.data import (
    DEFAULT_ROOT,
    SPECS,
    IntegrityError,
    decimal_token,
    load_verified,
    verify_manifest,
)

SNAPSHOT = DEFAULT_ROOT / "data"


class DataTests(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(verify_manifest(SNAPSHOT), 16)

    def test_calibration_and_validation_separation(self):
        cal, val = load_verified(SNAPSHOT)
        self.assertEqual([len(c.ids) for c in cal], [7, 7, 5])
        self.assertEqual([len(v.ids) for v in val], [2, 2, 2])
        ids = [ident for item in cal + val for ident in item.ids]
        self.assertEqual(len(set(ids)), 25)
        self.assertTrue(all("-C" in ident for item in cal for ident in item.ids))
        self.assertTrue(all("-V" in ident for item in val for ident in item.ids))
        self.assertTrue(all(not hasattr(v, "voltage") for v in val))

    def test_exact_precision_and_units(self):
        cal, val = load_verified(SNAPSHOT)
        self.assertEqual([c.spec.unit for c in cal], ["deg", "cm", "cm"])
        self.assertEqual(cal[0].voltage_text[1], "1.60")
        self.assertEqual(cal[2].voltage_text[1], "2.50")
        self.assertEqual(cal[2].reference_text[2], "0.0")
        self.assertEqual(val[2].indicated_text, ("-0.8", "0.7"))
        self.assertTrue(
            all(len(v.split(".")[1]) == 2 for c in cal for v in c.voltage_text)
        )

    def test_numeric_array_is_copy(self):
        cal, _ = load_verified(SNAPSHOT)
        v = cal[0].voltage
        v[0] = 999.0
        self.assertEqual(cal[0].voltage[0], 1.06)

    def test_inclusion_rules(self):
        cal, _ = load_verified(SNAPSHOT)
        sonar = cal[1]
        self.assertEqual(
            sonar.in_nominal_range.tolist(), [False, True, True, True, True, True, True]
        )
        self.assertEqual(sonar.reference[0], 10.0)
        self.assertEqual(cal[0].reference[-1], 180.0)
        self.assertEqual(len(cal[0].reference), 7)
        with self.assertRaises(ValueError):
            _ = cal[0].in_nominal_range

    def test_precision_rejects_bad_tokens(self):
        for token in ("1.6", "1.600", "1e0", "nan", " 1.60"):
            with self.subTest(token=token), self.assertRaises(IntegrityError):
                decimal_token(token, 2)

    def test_bad_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "phase1"
            shutil.copytree(SNAPSHOT, snapshot)
            file = snapshot / "observations" / f"{SPECS[0].key}_calibration.csv"
            file.write_bytes(file.read_bytes().replace(b"1.60", b"1.61"))
            with self.assertRaises(IntegrityError):
                load_verified(snapshot)

    def test_missing_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "phase1"
            shutil.copytree(SNAPSHOT, snapshot)
            (snapshot / "observations" / "recorded_calibration_parameters.csv").unlink()
            with self.assertRaises(IntegrityError):
                verify_manifest(snapshot)

    def test_manifest_tamper_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "phase1"
            shutil.copytree(SNAPSHOT, snapshot)
            path = snapshot / "integrity_manifest.csv"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(IntegrityError):
                verify_manifest(snapshot)

    def test_unmanifested_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "phase1"
            shutil.copytree(SNAPSHOT, snapshot)
            (snapshot / "observations/unmanifested.txt").write_text("unexpected")
            with self.assertRaises(IntegrityError):
                verify_manifest(snapshot)
