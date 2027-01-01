# EU CBAM 2027 Default Mark-up and Verification Payback Open Dataset

Version **0.1.0** | License: **CC BY 4.0** | Format: **CSV, JSON, Apache Parquet** (Frictionless Data Package)

Interactive map and full narrative guide: **[carbon3.net/policy/cbam-payback-map](https://carbon3.net/policy/cbam-payback-map)**
Companion base CBAM Year 2 tables (260 CN default values, benchmarks, EEX auction prices): **[../cbam/](../cbam/)**
Free public company Scope 1/2/3 emissions API (no key required): **[carbon3.net/data/api](https://carbon3.net/data/api)**

> **Update (1 January 2027):** This dataset was built before [Commission Implementing Regulation (EU) 2026/2865](https://eur-lex.europa.eu/eli/reg_impl/2026/2865/oj/eng) began to apply. For Turkish cement and Egyptian iron and steel, the 2027 defaults and, for many Egyptian steel codes, the production routes used to select the free-allocation benchmark have changed. The corresponding figures in this version still use the earlier values. See [EU CBAM Default Values from 1 January 2027: Turkish Cement, Egyptian Steel and Electricity Factors](../../policies/eu-cbam-default-values-2027.md) for the revised values.

---

## Why 2027 Is a Step-Change for CBAM Importers and Exporters

On 1 January 2027, two statutory shifts hit EU importers of iron and steel, aluminum, cement, and fertilizers at once:

1. **Default-value mark-ups double for heavy industry:** Under [Commission Implementing Regulation (EU) 2026/1740](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1740), when an EU importer lacks accredited third-party verified emissions from a non-EU plant, the country default value carries a **20% mark-up in 2027** (up from 10% in 2026, and rising to 30% from 2028 onward) for steel, cement, aluminum, and hydrogen. Fertilizers remain at a **1% mark-up**.
2. **EU ETS free allocation steps down:** Under [Directive (EU) 2023/959, Article 10a(1a)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023L0959), the CBAM free-allocation factor (`fa_factor`) drops from **0.975 in 2026** to **0.950 in 2027**, doubling the benchmark-covered CBAM charge factor from 2.5% to 5.0%.

Replacing a country default value with accredited, plant-level verified emissions removes the mark-up immediately. At the European Commission's Q3 2026 published CBAM certificate price of **EUR 82.32/tCO2e**, this **verification dividend** reaches **EUR 40 to EUR 136 per tonne of steel** across major exporting countries (for example, EUR 70.71/t for China steel, EUR 72.25/t for India steel, EUR 48.59/t for Türkiye steel, and EUR 80.67/t for China aluminum). An illustrative EUR 25,000 accredited verification audit pays back in roughly **350 to 630 tonnes** of exported steel.

> **Important note on credits:** Carbon credits and inset credits do not reduce a CBAM bill. Savings come strictly from verified actual plant emissions and physical plant-level reductions. Buyers pay for shared verification or abatement funding; Carbon3 is neutral coordination infrastructure.

---

## Tables Included

All three tables are published with exact zero-drift parity in `tables/csv/`, `tables/json/`, and `tables/parquet/`, described by `datapackage.json`.

| Table | Rows | Description |
| --- | ---: | --- |
| `cbam_2027_country_sector_dividend` | 30 | Top 30 country x sector EU import routes (Eurostat Comext 2025), comparing 2026 vs 2027 default and verified CBAM bills, verification dividends, 10% plant abatement savings, and EUR 25,000 audit payback volumes. Reconciles 100% with [carbon3.net/policy/cbam-payback-map](https://carbon3.net/policy/cbam-payback-map). |
| `cbam_markup_schedule_2026_2034` | 36 | Annual phase-out schedule (2026 to 2034) across four EU ETS price scenarios (EUR 75, 82.32, 85, and 100/tCO2e), pulling CN benchmarks and default intensities directly from `../cbam/`. |
| `exporter_payback_scenarios` | 10 | Illustrative non-PII export shipment archetypes across steel, aluminum, cement, and fertilizers (China, India, Türkiye, South Korea, Japan, Brazil, United Kingdom, Egypt) showing audit payback months and buyer-funded shared verification economics. |

---

## Quick Start

### 1. Run the Pure-Stdlib Python CLI Calculator

No third-party dependencies are required for `cbam_2027_payback.py`:

```bash
# Top-30 route lookup (e.g., 25,000 t of Chinese steel in 2027)
python3 data/cbam-2027-payback/cbam_2027_payback.py --country China --sector steel --year 2027 --tonnes 25000

# Compare 2026 vs 2027 at custom EU ETS price (EUR 100/tCO2e)
python3 data/cbam-2027-payback/cbam_2027_payback.py --country India --sector steel --year 2027 --ets-price 100 --json

# Direct CN-code lookup from companion ../cbam/ tables
python3 data/cbam-2027-payback/cbam_2027_payback.py --cn-code 7208 --benchmark-group "7208 10 00 (C)" --year 2027 --tonnes 10000
```

### 2. Explore the Executed Jupyter Notebook

Open `cbam_2027_payback_analysis.ipynb` to inspect the executed reproduction of the 2026-to-2027 mark-up shock, top country-sector dividends, ETS price sensitivity (EUR 75 to 100/t), and exporter payback curves.

### 3. Rebuild, Validate, and Test

```bash
# Rebuild all CSV, JSON, Parquet tables and datapackage.json
uv run --with pandas --with pyarrow python data/cbam-2027-payback/scripts/build_dataset.py

# Run full cross-check, parity, notebook, and guardrail validator
uv run --with pandas --with pyarrow --with nbformat python data/cbam-2027-payback/validate_payback.py

# Run pytest suite
uv run --with pyarrow --with pandas --with pytest --with nbformat pytest -q data/cbam-2027-payback/tests/test_cbam_2027_payback.py
```

---

## Core Formulas

For a product with base default intensity $e_{\text{default}}$ (tCO2e/t), EU ETS CBAM benchmark $b$ (tCO2e/t), year $y$, statutory free-allocation factor $f_y$, mark-up $m_{s,y}$, and CBAM certificate price $P$ (EUR/tCO2e):

- **Default-value CBAM bill (EUR/t):** $\max(0, e_{\text{default}}(1 + m_{s,y}) - b \cdot f_y) \cdot P$
- **Verified-actual CBAM bill at base intensity (EUR/t):** $\max(0, e_{\text{default}} - b \cdot f_y) \cdot P$
- **Pure verification dividend (EUR/t):** $\text{Bill}_{\text{default}} - \text{Bill}_{\text{verified}}$
- **10% plant abatement saving (EUR/t):** $0.10 \cdot e_{\text{default}} \cdot P$ (when chargeable emissions remain above zero)
- **Audit payback volume (tonnes):** $\lceil \text{AuditCost} / \text{Dividend}_{\text{EUR/t}} \rceil$

---

## Primary Sources and Caveats

- [Commission Implementing Regulation (EU) 2026/1740](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1740) (CBAM default values and 10%/20%/30% mark-up schedule; 1% for fertilizers).
- [Commission Implementing Regulation (EU) 2025/2620](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2620) (CBAM benchmarks, Column B including precursors).
- [Directive (EU) 2023/959, Article 10a(1a)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023L0959) (2026 to 2034 free-allocation phase-out schedule).
- [Carbon3 CBAM Payback Map](https://carbon3.net/policy/cbam-payback-map) (Eurostat Comext 2025 import volumes and Q3 2026 published certificate price EUR 82.32/tCO2e).
- **Policy status note:** A 17 July 2026 European Commission proposal would adjust free-allocation phase-out from 2028 onward; it is not yet law and does not alter 2027 figures. Russian steel and fertilizer routes are flagged `sanctioned` under EU sanctions (Reg (EU) 833/2014 Art. 3g; Reg (EU) 2025/1227). UK steel is flagged `uk_ets_link_pending` (in EU CBAM until an EU-UK ETS link enters into force, targeted for 2028).
- This dataset is for open research and modeling and is not legal or tax advice.
