# EU CBAM Year 2 Open Dataset (2026 Definitive Period)

Versioned, machine-readable reference tables and a 20-line Python and spreadsheet calculator for the EU Carbon Border Adjustment Mechanism (CBAM) definitive period starting 1 January 2026.

Every table is exported in **CSV** (`data/csv/`), **JSON** (`data/json/`), and **Apache Parquet** (`data/parquet/`), described by a Frictionless Data Package manifest (`datapackage.json`), and linked to its primary EU Official Journal (EUR-Lex) or EEX source.

## Tables

| Table | Rows | Coverage | Primary Source |
| --- | ---: | --- | --- |
| `eu_ets_weekly_prices` | 100 | 2025-W02 to 2026-W51 (Jan 2025 to 14 Dec 2026) | EEX EU ETS1 Primary Market Auction Reports (2025, 2026); EC CBAM quarterly certificate prices |
| `cbam_benchmarks_and_phaseout` | 198 | 22 product groups across 5 sectors, years 2026 to 2034 | Implementing Reg (EU) 2025/2620 Annex 5.3 Col B; Directive (EU) 2023/959; Decision (EU) 2026/1862 |
| `cbam_default_values_and_markups` | 260 | 260 CN codes ("Other countries" fallback + 2026 mark-ups) | Implementing Reg (EU) 2026/1740 (replacing Annex I of 2025/2621) |
| `supplier_concentration_archetypes` | 8 | Non-PII reference plant archetypes (steel, cement, aluminium, fertilisers) | EU JRC 2026 factsheets, IEA Technology Roadmaps, GCCA 2026/27 Progress Report, MPP |

## Key 2026 Legal Rules Reflected Here

- **Quarterly pricing in 2026, weekly from 2027**: Under Regulation (EU) 2025/2083 and Implementing Regulation (EU) 2025/2548, CBAM certificates for 2026 imports are priced at the quarterly volume-weighted average of EU ETS1 auction clearing prices (Q1: EUR 75.36, Q2: EUR 75.28, Q3: EUR 82.32; Q4 provisional through 14 Dec 2026: EUR 85.49, pending official EC publication on 4 January 2027). Weekly CBAM certificate pricing begins in 2027.
- **Purchase and surrender dates**: CBAM certificates go on sale on the Common Central Platform on **1 February 2027**. The first annual declaration and surrender (for 2026 imports) is due **30 September 2027**. From 2027 onward, authorised declarants must hold certificates covering at least **50%** of year-to-date embedded emissions at the end of each quarter (Regulation (EU) 2025/2083).
- **50-tonne mass threshold**: Importers below or equal to 50 tonnes of combined net mass per calendar year across cement, iron and steel, aluminium, and fertilisers are exempt. Hydrogen and electricity have no mass threshold and are always in scope.
- **Indirect emissions scope**: Under Regulation (EU) 2023/956 Annex II, indirect electricity emissions are included for **cement** and **fertilisers** (`indirect_emissions_included = true`) and excluded for **iron and steel**, **aluminium**, and **hydrogen** (`indirect_emissions_included = false`).
- **Default value mark-ups**: Implementing Regulation (EU) 2026/1740 applies a mark-up to published default total emissions of **10%** in 2026, **20%** in 2027, and **30%** from 2028 for cement, iron and steel, aluminium, and hydrogen, and **1%** from 2026 for fertilisers.
- **Post-2030 benchmarks**: Implementing Regulation (EU) 2025/2620 and Decision (EU) 2026/1862 (CSCF = 1.00) cover 2026 to 2030. Rows for 2031 to 2034 carry forward 2030 benchmark values provisionally until the post-2030 EU ETS benchmark revision is adopted.

## Reference Python Calculator (`calculate_cbam.py`)

```python
from calculate_cbam import calculate_cbam, cbam_markup

# Worked example: 1,000 t grey Portland cement (CN 2523 29 00), Algeria default 1.300 tCO2e/t,
# 2026 mark-up (10%), benchmark 0.666 tCO2e/t, Q3 2026 price EUR 82.32/tCO2e
res = calculate_cbam(
    tonnes=1000,
    see_tco2e_per_t=1.300,
    benchmark_tco2e_per_t=0.666,
    year=2026,
    cbam_price_eur=82.32,
    origin_carbon_price_eur=0.0,
    markup_rate=cbam_markup("cement", 2026),
)
# res["certificates"] == 780.65, res["cost_eur"] == 64263.11
```

## Identical Excel / Google Sheets Formula Reference

The formulas below match `calculate_cbam.py` and C3's web estimator to the exact cent.

### Input Cells (Column B)

| Cell | Input | Example (Grey Portland Cement, 2026 Default) |
| --- | --- | --- |
| `B2` | Annual EU import volume (tonnes) | `1000` |
| `B3` | Pre-markup SEE (default total or verified actual, tCO2e/t) | `1.300` |
| `B4` | Mark-up rate (`0` for verified actuals; `0.10` for 2026 non-fertiliser default; `0.01` for fertilisers) | `0.10` |
| `B5` | Default CBAM benchmark (tCO2e/t, from `cbam_benchmarks_and_phaseout.csv`; `0` if none) | `0.666` |
| `B6` | Free allocation factor `FA` (`0.975` in 2026, `0.950` in 2027, `0.515` in 2030) | `0.975` |
| `B7` | Cross-sectoral correction factor `CSCF` (`1.0` for 2026 to 2030) | `1.0` |
| `B8` | CBAM certificate price (EUR/tCO2e) | `82.32` |
| `B9` | Effective carbon price paid in country of origin (EUR/tCO2e, net of rebates) | `0` |

### Output Cells (Column B)

| Cell | Metric | Exact Excel / Google Sheets Formula | Example Result |
| --- | --- | --- | ---: |
| `B11` | Effective SEE (tCO2e/t) | `=ROUND(B3*(1+MAX(0,B4)),4)` | `1.4300` |
| `B12` | Free allocation deduction per tonne `FAD` (tCO2e/t) | `=B6*B7*MAX(0,B5)` | `0.6494` |
| `B13` | Chargeable emissions per tonne `CE` (tCO2e/t) | `=MAX(0,B3*(1+MAX(0,B4))-B12)` | `0.7807` |
| `B14` | Un-marked-up chargeable emissions `baseCE` (tCO2e/t) | `=MAX(0,B3-B12)` | `0.6507` |
| `B15` | Mark-up chargeable emissions `markupCE` (tCO2e/t) | `=MAX(0,B13-B14)` | `0.1300` |
| `B16` | CBAM certificates required | `=ROUND(MAX(0,B2)*B13,4)` | `780.6500` |
| `B17` | Net CBAM cash liability (EUR) | `=ROUND(MAX(0,B2)*(B14*MAX(0,B8-MAX(0,B9))+B15*B8),2)` | `64263.11` |
| `B18` | 2027+ quarterly holding lockup (50%, EUR, Art. 22(2)) | `=ROUND(0.5*(B17/4),2)` | `8032.89` |

*Note on Article 9 origin carbon price deduction*: `B17` applies `B9` only to un-marked-up chargeable emissions (`B14`), never to the EU regulatory mark-up (`B15`) or the free-allocation portion (`B12`). Under Regulation (EU) 2023/956 Article 9, verified third-country carbon pricing is legally surrendered as an equivalent certificate reduction; the EUR cash liability is mathematically identical. Goods originating from EEA/Switzerland exempt origins (Iceland, Liechtenstein, Norway, Switzerland) owe EUR 0.00.

*Planning conventions*: Both `calculate_cbam.py` and the spreadsheet retain fractional certificates (official CBAM declarations surrender whole 1 tCO2e certificates) and compute `cost_eur` from unrounded intermediates to match C3's web estimator v2 to the exact cent. Statutory Article 9 claims require documented proof of carbon price effectively paid and net of rebates.

## Supplier Concentration Archetypes Methodology

`supplier_concentration_archetypes` provides non-PII, sector-level reference cases showing why single buyers rarely clear internal payback hurdles when funding plant-level decarbonization alone, and how proportional shared buyer funding changes payback:

- **Reference CBAM price (`P_ref`)**: EUR 85.49/tCO2e (Q4 2026 provisional EEX volume-weighted average).
- **Capital amortization horizon (`H`)**: 10 years (undiscounted), converting published levelized abatement cost (`abatement_cost_eur_tco2e`, from EU JRC 2026 factsheets, IEA Technology Roadmaps, GCCA 2026/27 Progress Report, and MPP) into upfront capital outlay per annual tCO2e abated (`10 * abatement_cost_eur_tco2e`).
- **Marginal CBAM saving**: Assuming the plant's post-abatement intensity remains at or above the free allocation deduction (`SEE_after >= FAD`), every 1 tCO2e/t reduction in verified embedded emissions avoids 1 full CBAM certificate (`P_ref` EUR/year).
- **Formulas**:
  - `shared_funding_roi_yrs = round((10 * abatement_cost_eur_tco2e) / 85.49, 2)`
  - `solo_buyer_roi_yrs = round(shared_funding_roi_yrs / (avg_buyer_share_pct / 100), 2)`

Carbon3 does not fund emissions reductions itself; buyers fund supplier upgrades directly, and Carbon3 provides neutral coordination infrastructure. Carbon credits cannot be surrendered for CBAM: only lower verified embedded emissions in the imported goods reduce CBAM certificates.

## Primary Sources

1. [Regulation (EU) 2023/956 (CBAM Regulation)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R0956)
2. [Regulation (EU) 2025/2083 (CBAM Simplification)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2083)
3. [Directive (EU) 2023/959 (EU ETS Directive Amendment, CBAM Factor)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023L0959)
4. [Commission Implementing Regulation (EU) 2025/2548 (Price of CBAM Certificates)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2548)
5. [Commission Implementing Regulation (EU) 2025/2620 (Free Allocation Adjustment and CBAM Benchmarks)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2620)
6. [Commission Implementing Regulation (EU) 2026/1740 (Default Values and Mark-ups)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1740)
7. [Commission Implementing Decision (EU) 2026/1862 (Cross-Sectoral Correction Factor 2026 to 2030)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026D1862)
8. [European Commission, Price of CBAM Certificates](https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism/price-cbam-certificates_en)
9. [EEX EU ETS1 Primary Market Auction Reports (2025 and 2026)](https://public.eex-group.com/eex/eua-auction-report/index.html)

## Running Tests

```bash
uv run --with pytest --with pandas --with pyarrow pytest -v
```

## License and Attribution

Released under **Creative Commons Attribution 4.0 International (CC BY 4.0)** (see `LICENSE`).

Attribution: **Source: Carbon3 Data Hub, https://carbon3.net/data**

*Disclaimer: This dataset and reference calculator are provided for analysis and planning, not legal, tax, or compliance advice.*
