"""Validate the provenance-preserving distribution candidate before reading measurements."""

from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import numpy as np

MANIFEST_SHA256 = "0fb4e16b3779d9a158a43345726b82388e956f1521f0429636fcc02d230bf2a7"
DEFAULT_ROOT = Path(__file__).resolve().parents[1]
PHASE1_ARCHIVE_SHA256 = (
    "b1389a1599ec98c5fc19467f5eedd2397955b147512ae181e439c03e690e5a8b"
)


class IntegrityError(ValueError):
    """The input snapshot does not match the authorised audit."""


@dataclass(frozen=True)
class SensorSpec:
    key: str
    label: str
    reference: str
    indicated: str
    unit: str
    reference_decimals: int
    nominal_references: tuple[str, ...]
    validation_references: tuple[str, ...]
    coefficient_decimals: tuple[int, int]


SPECS = (
    SensorSpec(
        "rotary_potentiometer",
        "Rotary potentiometer",
        "angle_deg",
        "angle_indicated_deg",
        "deg",
        0,
        ("0", "30", "60", "90", "120", "150", "180"),
        ("60", "120"),
        (0, 1),
    ),
    SensorSpec(
        "ultrasonic_distance_sensor",
        "Ultrasonic distance sensor",
        "distance_cm",
        "distance_indicated_cm",
        "cm",
        0,
        ("10", "20", "30", "40", "50", "60", "70"),
        ("60", "50"),
        (0, 3),
    ),
    SensorSpec(
        "piezoresistive_sensor",
        "Piezoresistive sensor",
        "beam_position_cm",
        "beam_position_indicated_cm",
        "cm",
        1,
        ("-1.0", "-0.5", "0.0", "0.5", "1.0"),
        ("-0.8", "0.7"),
        (2, 2),
    ),
)
NOMINAL_SONAR_MIN_CM = Decimal("15.24")
NOMINAL_SONAR_MAX_CM = Decimal("645.16")


@dataclass(frozen=True)
class CalibrationData:
    spec: SensorSpec
    ids: tuple[str, ...]
    reference_text: tuple[str, ...]
    voltage_text: tuple[str, ...]
    vi_slope: float
    vi_intercept: float

    @property
    def reference(self) -> np.ndarray:
        """Return a new numeric array, preserving immutable source strings."""
        return np.array(self.reference_text, dtype=float)

    @property
    def voltage(self) -> np.ndarray:
        return np.array(self.voltage_text, dtype=float)

    @property
    def in_nominal_range(self) -> np.ndarray:
        """Return the documented nominal-range mask for the ultrasonic sensor."""
        if self.spec.key == "ultrasonic_distance_sensor":
            return np.array(
                [
                    NOMINAL_SONAR_MIN_CM <= Decimal(x) <= NOMINAL_SONAR_MAX_CM
                    for x in self.reference_text
                ]
            )
        raise ValueError("No verified nominal operating range for this sensor.")


@dataclass(frozen=True)
class ValidationData:
    spec: SensorSpec
    ids: tuple[str, ...]
    reference_text: tuple[str, ...]
    indicated_text: tuple[str, ...]

    @property
    def reference(self) -> np.ndarray:
        return np.array(self.reference_text, dtype=float)

    @property
    def indicated(self) -> np.ndarray:
        return np.array(self.indicated_text, dtype=float)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: Path, fields: list[str] | None = None) -> list[dict[str, str]]:
    """Read CSV as strings; reject malformed records or unexpected columns."""
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(
            reader.fieldnames
        ):
            raise IntegrityError(f"Missing or duplicate headers: {path}")
        if fields is not None and reader.fieldnames != fields:
            raise IntegrityError(f"Unexpected schema: {path}")
        rows = list(reader)
    if not rows or any(None in r or None in r.values() for r in rows):
        raise IntegrityError(f"Empty or malformed rows: {path}")
    return rows


def verify_manifest(snapshot: Path) -> int:
    """Check all manifest records, including the manifest's pinned digest."""
    manifest = snapshot / "integrity_manifest.csv"
    if snapshot.is_symlink() or manifest.is_symlink():
        raise IntegrityError("Symlinked data or manifest.")
    if not manifest.is_file() or sha256(manifest) != MANIFEST_SHA256:
        raise IntegrityError("Candidate data manifest missing or altered.")
    rows = read_csv(manifest, ["relative_path", "sha256", "size_bytes"])
    seen = set()
    for row in rows:
        rel = Path(row["relative_path"])
        if rel.is_absolute() or ".." in rel.parts or rel in seen:
            raise IntegrityError(f"Unsafe or duplicate manifest path: {rel}")
        seen.add(rel)
        path = snapshot / rel
        if (
            not path.is_file()
            or path.is_symlink()
            or path.parent.is_symlink()
            or path.stat().st_size != int(row["size_bytes"])
            or sha256(path) != row["sha256"]
        ):
            raise IntegrityError(f"File missing or altered: {rel}")
    actual = {
        p.relative_to(snapshot)
        for folder in ("observations", "reference_calculations")
        for p in (snapshot / folder).rglob("*")
        if p.is_file() or p.is_symlink()
    }
    if actual != seen:
        raise IntegrityError(
            "Unmanifested or missing files in candidate data directories."
        )
    return len(rows)


def decimal_token(value: str, decimals: int) -> Decimal:
    """Reject malformed values, exponent notation, and lost trailing zeros."""
    suffix = rf"\.\d{{{decimals}}}" if decimals else ""
    if not re.fullmatch(r"-?\d+" + suffix, value):
        raise IntegrityError(f"Incorrect source precision: {value!r} ({decimals} dp)")
    return Decimal(value)


def load_verified(snapshot: Path) -> tuple[list[CalibrationData], list[ValidationData]]:
    """Verify all bytes and validate sensor schemas, identifiers and precision."""
    verify_manifest(snapshot)
    raw = snapshot / "observations"
    params = read_csv(
        raw / "recorded_calibration_parameters.csv",
        [
            "sensor",
            "physical_unit",
            "vi_slope_physical_unit_per_V",
            "vi_intercept_physical_unit",
            "evidence_status",
        ],
    )
    if [r["sensor"] for r in params] != [s.key for s in SPECS]:
        raise IntegrityError("Unexpected parameter sensor keys or order.")
    calibrations, validations = [], []
    ids = set()
    for spec, param in zip(SPECS, params):
        if param["physical_unit"] != spec.unit:
            raise IntegrityError(f"Coefficient unit mismatch: {spec.key}")
        a = decimal_token(
            param["vi_slope_physical_unit_per_V"], spec.coefficient_decimals[0]
        )
        b = decimal_token(
            param["vi_intercept_physical_unit"], spec.coefficient_decimals[1]
        )
        if a == 0:
            raise IntegrityError("Zero recorded inverse slope.")
        c = read_csv(
            raw / f"{spec.key}_calibration.csv",
            [
                "observation_id",
                spec.reference,
                "output_voltage_V",
            ],
        )
        v = read_csv(
            raw / f"{spec.key}_validation.csv",
            [
                "observation_id",
                spec.reference,
                spec.indicated,
                "evidence_status",
            ],
        )
        for records, nominal, phase in (
            (c, spec.nominal_references, "C"),
            (v, spec.validation_references, "V"),
        ):
            expected_ids = tuple(
                f"{spec.key}-{phase}{i:02}" for i in range(1, len(nominal) + 1)
            )
            actual_ids = tuple(row["observation_id"] for row in records)
            if actual_ids != expected_ids or ids.intersection(actual_ids):
                raise IntegrityError(f"Unexpected IDs/row count: {spec.key} {phase}")
            ids.update(actual_ids)
            if tuple(row[spec.reference] for row in records) != nominal:
                raise IntegrityError(f"Reference precision/order mismatch: {spec.key}")
            for row in records:
                decimal_token(row[spec.reference], spec.reference_decimals)
        for row in c:
            decimal_token(row["output_voltage_V"], 2)
        for row in v:
            decimal_token(row[spec.indicated], 1)
            if row["evidence_status"] != "transcription_only":
                raise IntegrityError("Validation evidence classification changed.")
        if len(set(r["output_voltage_V"] for r in c)) < 2:
            raise IntegrityError("Constant calibration predictor.")
        if param["evidence_status"] != (
            "transcription_only"
            if spec.key == SPECS[0].key
            else "photographed_transcription"
        ):
            raise IntegrityError("Parameter provenance mismatch.")
        calibrations.append(
            CalibrationData(
                spec,
                tuple(r["observation_id"] for r in c),
                tuple(r[spec.reference] for r in c),
                tuple(r["output_voltage_V"] for r in c),
                float(a),
                float(b),
            )
        )
        validations.append(
            ValidationData(
                spec,
                tuple(r["observation_id"] for r in v),
                tuple(r[spec.reference] for r in v),
                tuple(r[spec.indicated] for r in v),
            )
        )
    if len(ids) != 25:
        raise IntegrityError("Expected 25 unique observations.")
    return calibrations, validations


if __name__ == "__main__":
    snapshot = DEFAULT_ROOT / "data"
    calibration, validation = load_verified(snapshot)
    print(
        f"PASS: {verify_manifest(snapshot)} files, "
        f"{sum(len(c.ids) for c in calibration)} calibration rows, "
        f"{sum(len(v.ids) for v in validation)} validation rows."
    )
