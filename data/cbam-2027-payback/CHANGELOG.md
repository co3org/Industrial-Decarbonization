# Changelog

All notable changes to the EU CBAM 2027 Default Mark-up and Verification Payback Open Dataset are documented here.

## [0.1.0] - 2026-12-25

- Initial public release of three versioned reference tables in CSV, JSON, and Apache Parquet with Frictionless `datapackage.json` (CC BY 4.0):
  - `cbam_2027_country_sector_dividend` (30 rows: top 30 EU CBAM import routes by country and sector, comparing 2026 vs 2027 default-value and verified-actual bills, verification dividends, 10% abatement savings, and audit payback volumes)
  - `cbam_markup_schedule_2026_2034` (36 rows: 2026 to 2034 free-allocation phase-out `fa_factor`, 10%/20%/30% heavy-industry default mark-up schedule, 1% fertilizer mark-up, and EU ETS price sensitivity at EUR 75, 82.32, 85, and 100/tCO2e)
  - `exporter_payback_scenarios` (10 rows: illustrative non-PII export shipment archetypes across steel, aluminum, cement, and fertilizers from China, India, Türkiye, South Korea, Japan, Brazil, United Kingdom, and Egypt showing audit payback periods and shared buyer funding math)
- Added pure standard-library CLI and importable module `cbam_2027_payback.py`.
- Added executed reproducible Jupyter notebook `cbam_2027_payback_analysis.ipynb`.
- Added automated validator `validate_payback.py` and pytest suite `tests/test_cbam_2027_payback.py`.
