# Changelog

All notable changes to the `scope3-sbti-divergence` open dataset are documented in this file.

## [0.1.0] - 2026-12-25

### Added
- Initial release of the Scope 3 Corporate Trajectory and Sector Divergence open dataset (`v0.1.0`, CC BY 4.0).
- `scope3_trajectory_snapshot` (961 companies, CSV/JSON/Parquet): multi-year disclosed Scope 3 trajectories retrieved live on 2026-12-25 from Carbon3's free public API (`https://carbon3.net/api/data/scope3-reality-check`), with primary corporate disclosure URLs and Carbon3 Data Hub links. Bulk SBTi registry fields are intentionally excluded from redistributed tables pending SBTi redistribution permission.
- `sector_divergence_summary` (78 sectors, CSV/JSON/Parquet): sector-level counts and shares of rising, flat, and falling Scope 3 trajectories, company-level median percentage change, and volume-weighted Scope 3 change.
- `fetch_and_analyze.py`: pure-stdlib Python starter script querying Carbon3's free public Emissions API (`https://carbon3.net/data/api`) with polite retry/rate-limit handling and `--offline` snapshot mode.
- `scope3_sbti_divergence_analysis.ipynb`: executed reproducible Jupyter notebook (nbformat v4) walking from live API requests to sector divergence analysis.
- `validate_divergence.py` and `tests/test_scope3_sbti_divergence.py`: automated CSV/JSON/Parquet zero-drift parity checks, exact mathematical reconciliation checks, live API HTTP 200 smoke tests, notebook execution verification, and copy guardrail linting.
