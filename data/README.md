# Observations and provenance

The observations originate from a collaborative undergraduate laboratory exercise; the original report and Excel workbook were completed individually by Zilan Younes. The author reports instructor and fellow contributor permission to share this project. The original source documents are not distributed. Full source and cross-check locators remain in the confidential Phase I archive. All seven observational files are lossless *column projections* of the SHA-256-verified Phase I transcriptions: source-locator fields were removed for privacy, while measurement strings, row order, IDs, coefficient precision and evidence labels were retained. No numerical corrections, extrapolation or imputation were performed. The nine `reference_calculations/` tables are unchanged Phase I calculated benchmarks, not additional measurements.

## Dictionary and source classes

| Field | Unit | Recorded precision / meaning | Provenance |
|---|---|---|---|
| observation_id | — | Unique sensor-prefixed C (calibration) or V (later check) ID | Phase I assigned ID |
| angle_deg | ° | Integer nominal angle | Lab calibration/indication record |
| distance_cm | cm | Integer nominal distance | Lab calibration/indication record |
| beam_position_cm | cm | One decimal nominal beam displacement | Lab calibration/indication record |
| output_voltage_V | V | Two decimal places; output stage, not upstream sensor voltage | Recorded calibration measurement |
| angle_indicated_deg | ° | One decimal | Later report/workbook transcription |
| distance_indicated_cm | cm | One decimal | Later report/workbook transcription |
| beam_position_indicated_cm | cm | One decimal | Later report/workbook transcription |
| sensor | — | Stable sensor key | Assigned identifier |
| physical_unit | — | deg or cm | Documented dimensional interpretation |
| vi_slope_physical_unit_per_V | °/V or cm/V | Rotary 56, ultrasonic 132, beam −2.75, exact source strings | Recorded LabVIEW parameter, not re-estimated |
| vi_intercept_physical_unit | ° or cm | Rotary −61.8, ultrasonic 0.838, beam 6.38, exact source strings | Recorded LabVIEW parameter |
| evidence_status | — | `transcription_only`: consistent secondary report/workbook record; direct instrument record missing | Phase I classification |

Decimal precision is display precision, not a measurement uncertainty. The nominal ultrasonic range (15.24–645.16 cm) is from the lab instructional specification and is not empirically established by the data. The 10 cm original observation is below that range and remains part of the primary model.

There are exactly 19 calibration rows (7 rotary, 7 ultrasonic, 5 beam), 6 later indication pairs and 3 recorded parameter pairs. Indication pairs have no available validation voltage, and cannot be fitted or evaluated with alternative models.

## Verification

`integrity_manifest.csv` lists SHA-256 and exact byte size for all 16 CSVs in the two input directories. Its own digest is pinned in `sensor_analysis/data.py`. The loader checks schema, units, IDs, completeness, precision and scope before conversion. Run `python -m sensor_analysis.data`. This is a fixed historical snapshot, not an ingestion tool. Changes require a new version, audit and explicit approval; do not regenerate the manifest to hide a discrepancy.
