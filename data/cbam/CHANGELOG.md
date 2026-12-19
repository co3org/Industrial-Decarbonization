# Changelog

All notable changes to the EU CBAM Year 2 Open Dataset are documented here, along with every primary regulatory source and publication date.

## [0.1.0] - 2026-12-19

### Added
- **`eu_ets_weekly_prices`** (CSV, JSON, Parquet): 100 weekly rows covering ISO weeks 2025-W02 (2025-01-06) through 2026-W51 (2026-12-14, final EEX EU ETS1 auction of 2026).
  - Source: EEX EU ETS1 Primary Market Auction Reports for 2025 and 2026 (`https://public.eex-group.com/eex/eua-auction-report/index.html`), retrieved 2026-12-19.
  - Cross-verified against European Commission official 2026 quarterly CBAM certificate prices (`https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism/price-cbam-certificates_en`): Q1 2026 = EUR 75.36 (published 2026-04-07), Q2 2026 = EUR 75.28 (published 2026-07-06), Q3 2026 = EUR 82.32 (published 2026-10-05). Q4 2026 = EUR 85.49 is provisional from EEX volume-weighted auctions through 2026-12-14 pending official EC publication on 2027-01-04.
  - Pricing methodology governed by Regulation (EU) 2025/2083 (published 2025-10-08) and Commission Implementing Regulation (EU) 2025/2548 (quarterly averages in 2026; weekly averages from 2027).
- **`cbam_benchmarks_and_phaseout`** (CSV, JSON, Parquet): 198 rows covering 22 representative CN code product groups across all 5 physical CBAM sectors (cement, iron-steel, aluminium, fertilisers, hydrogen) for calendar years 2026 through 2034.
  - Benchmarks: Commission Implementing Regulation (EU) 2025/2620, Annex point 5.3 Column B (`CELEX:32025R2620`), cross-verified against European Commission `CBAM Benchmarks_20260206.xlsx`. Post-2030 rows (2031 to 2034) carry forward 2030 benchmarks provisionally.
  - Phase-out schedule: Directive (EU) 2023/959 amending Article 10a(1a) of Directive 2003/87/EC (`CELEX:32023L0959`), and Regulation (EU) 2023/956 Article 31 (`CELEX:32023R0956`).
  - Cross-sectoral correction factor (CSCF = 1.00 for 2026 to 2030): Commission Implementing Decision (EU) 2026/1862 (`CELEX:32026D1862`).
  - Indirect emissions scope: Regulation (EU) 2023/956 Annex II (included for cement and fertilisers; excluded for iron-steel, aluminium, and hydrogen).
- **`cbam_default_values_and_markups`** (CSV, JSON, Parquet): 260 CN codes with official "Other countries and territories" fallback default values and 2026 statutory mark-ups.
  - Source: Commission Implementing Regulation (EU) 2026/1740, replacing Annex I of Commission Implementing Regulation (EU) 2025/2621 (`CELEX:32026R1740`).
  - 2026 statutory mark-up: 10% for cement, iron-steel, aluminium, and hydrogen; 1% for fertilisers (stepping up to 20% in 2027 and 30% from 2028 for non-fertiliser sectors).
- **`supplier_concentration_archetypes`** (CSV, JSON, Parquet): 8 non-PII sector-level reference plant archetypes across iron-steel, cement, aluminium, and fertilisers comparing solo-buyer payback against proportional shared buyer funding.
  - Grounded in EU JRC 2026 industrial decarbonisation factsheets, IEA Technology Roadmaps (Iron & Steel, Cement, Ammonia), GCCA 2026/27 Progress Report, and Mission Possible Partnership sector transition strategies.
- **`calculate_cbam.py`**, **`datapackage.json`**, **Excel / Google Sheets formula reference**, and **`tests/`** suite verified to the exact cent against all 15 golden vectors (V01 to V15) of C3 CTO's CBAM 2026 Bill Estimator v2 (schema v2.1.0).
