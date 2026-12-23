# Changelog

All notable changes to the FuelEU Maritime Year 2 Open Dataset are documented here.

## [0.1.0] - 2026-12-23

- Initial public release of four versioned reference tables in CSV, JSON, and Apache Parquet with Frictionless `datapackage.json` (CC BY 4.0):
  - `fueleu_ghg_targets` (26 rows, 2025 to 2050, Article 4(2) and Article 5(1),(3))
  - `fueleu_annex2_default_factors` (38 rows, complete Annex II default emission factors with explicit TBM, N/A, and RED II certification flags)
  - `fueleu_compliance_rules` (23 rows, structured constants and rules for scope, GWP100, penalties, OPS, banking, borrowing, pooling, and wind reward)
  - `corridor_charterer_archetypes` (6 rows, illustrative multi-charterer shipping corridor shared-funding cases comparing VLSFO penalties against bio-methanol and e-methanol)
- Added pure standard-library calculator `calculate_fueleu.py` covering Annex I GHGIE, Annex IV compliance balance and penalties, Article 20/21 flexibility checks, and multi-charterer corridor shared funding.
- Added automated dataset validator `validate_fueleu.py` and pytest suite `tests/test_fueleu.py` reproducing six official European Commission DG MOVE (October 2025) worked examples within 0.1%.
