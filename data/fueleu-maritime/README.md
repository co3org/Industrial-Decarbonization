# FuelEU Maritime Year 2 Open Dataset (Regulation (EU) 2023/1805)

Versioned, machine-readable reference tables and a pure standard-library Python calculator for **FuelEU Maritime** ([Regulation (EU) 2023/1805](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805), OJ L 234, 22.9.2023), covering the 2025 to 2050 greenhouse gas (GHG) intensity reduction trajectory, Annex II default well-to-wake emission factors, compliance penalties, flexibility rules, and multi-charterer corridor shared funding for renewable methanol.

Every table is exported in **CSV** (`tables/csv/`), **JSON** (`tables/json/`), and **Apache Parquet** (`tables/parquet/`), described by a Frictionless Data Package manifest (`datapackage.json`), and linked to its primary EU Official Journal (EUR-Lex) or European Commission source.

## Tables

| Table | Rows | Coverage | Primary Source |
| --- | ---: | --- | --- |
| `fueleu_ghg_targets` | 26 | Annual targets 2025 to 2050, RFNBO 2x reward window (2025-2033), conditional 2% sub-target (2034+) | [Reg (EU) 2023/1805 Art. 4(2) & Art. 5](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805) |
| `fueleu_annex2_default_factors` | 38 | Complete Annex II default emission factors (fossil, biofuels, RFNBO e-fuels, OPS electricity) with explicit TBM, N/A, and RED II flags | [Reg (EU) 2023/1805 Annex II (OJ L 234 pp. 90-94)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805) |
| `fueleu_compliance_rules` | 23 | Machine-readable constants for scope, IPCC AR4 GWP100, EUR 2,400/t VLSFO-eq penalty, consecutive surcharge, OPS penalty, banking, borrowing, pooling, and wind reward | [Reg (EU) 2023/1805 Arts. 2, 4, 5, 6, 20, 21, 23 & Annexes I, IV](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805) |
| `corridor_charterer_archetypes` | 6 | Non-PII illustrative multi-charterer corridor cases comparing baseline VLSFO penalties against bio-methanol and e-methanol shared funding | [Reg (EU) 2023/1805](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805); [EC Guidance Oct 2025](https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en); [IRENA & Methanol Institute (2021)](https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2021/Jan/IRENA_Innovation_Renewable_Methanol_2021.pdf) |

## Key Legal Rules Reflected Here

- **Scope (Article 2):** Applies to commercial passenger and cargo ships above **5,000 GT**, regardless of flag, covering **100%** of energy used at berth in EU/EEA ports and on intra-EU/EEA voyages, and **50%** of energy used on voyages between an EU/EEA port and a third-country or outermost-region port. [Reg (EU) 2023/1805 Art. 2(1)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805)
- **GHG intensity limits (Article 4(2)):** Calculated from the 2020 fleet reference of **91.16 gCO2eq/MJ** with step reductions of **-2%** (2025: 89.33680), **-6%** (2030: 85.69040), **-14.5%** (2035: 77.94180), **-31%** (2040: 62.90040), **-62%** (2045: 34.64080), and **-80%** (2050: 18.23200). [Reg (EU) 2023/1805 Art. 4(2)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805)
- **Well-to-wake formula & GWP100 (Annex I):** Combines Well-to-Tank (WtT) and Tank-to-Wake (TtW, including fugitive/slipped methane `C_slip`) using IPCC AR4 100-year Global Warming Potentials from [Directive (EU) 2018/2001 Annex V Part C para 4](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018L2001) (CO2 = 1, CH4 = 25, N2O = 298). On-shore power supply (OPS) electricity enters the denominator with zero WtT numerator emissions.
- **RFNBO 2x reward & 2034 sub-target (Article 5):** Renewable Fuels of Non-Biological Origin (such as certified e-methanol) receive a **2x energy denominator multiplier (`RWD = 2`)** from **1 January 2025 to 31 December 2033**. If the 2031 fleet RFNBO share is below 1%, a **2% RFNBO sub-target** applies from **1 January 2034** subject to Commission availability and price assessment. [Reg (EU) 2023/1805 Art. 5(1)-(5)](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805)
- **FuelEU penalties (Article 23 & Annex IV Part B):**
  - Compliance balance: `CB [gCO2eq] = (GHGIE_target - GHGIE_actual) * Energy_in_scope [MJ]`.
  - GHG deficit penalty: `Penalty [EUR] = |CB| / (GHGIE_actual * 41,000) * 2,400`, where 41,000 MJ equals 1 metric tonne of VLSFO equivalent.
  - Consecutive non-compliant periods (Article 23(2)): multiplied by `1 + (n - 1) / 10` for `n >= 2` consecutive deficit periods.
  - OPS at-berth non-compliance from 2030 (Article 23(5)): `EUR 1.50/kWh * established berth power demand (kW) * ceil(non-compliant hours)` (port calls under 2 hours are exempt).
- **Banking, borrowing, and pooling (Articles 20 and 21):** Verified surplus may be banked to the next period for the same ship. Borrowing is capped at **2%** of `GHGIE_target * Energy_in_scope`, repaid the next period at **1.1x**, prohibited for two consecutive periods, and prohibited while in a pool. Pooling requires at least two ships, a non-negative total pool balance, no deficit ship worsening, and no surplus ship turning negative.

## Reference Python Calculator (`calculate_fueleu.py`)

`calculate_fueleu.py` uses only the Python standard library and works both as an importable module and as a CLI tool.

### 1. Single-ship FuelEU penalty

```bash
python3 data/fueleu-maritime/calculate_fueleu.py penalty --year 2026 --fuel HFO --tonnes 12000 --scope 1.0
```

### 2. Multi-charterer corridor shared funding (bio-methanol or e-methanol)

Multiple charterers sharing a shipping corridor can pool funds to cover the green premium of certified bio-methanol or e-methanol rather than paying FuelEU penalties. In 2026, on an illustrative Rotterdam to Shanghai container corridor burning 24,000 t VLSFO (50% extra-EU scope, 5 equal-share charterers), the baseline FuelEU penalty is **EUR 746,505** (EUR 149,301 per charterer). Funding a **1.41%** energy blend of certified e-methanol (343.66 t in scope, benefiting from the 2025-2033 RFNBO 2x reward) eliminates the deficit for a green premium of **EUR 336,702** (EUR 67,340 per charterer), saving **EUR 409,803** compared with paying the penalty.

```bash
python3 data/fueleu-maritime/calculate_fueleu.py corridor-pool \
  --year 2026 --vlsfo-tonnes 24000 --scope 0.5 --alt-fuel e-methanol --charterers 5
```

## Validation and Tests

Run the dataset validator (checks every regulatory row against Reg (EU) 2023/1805 and verifies zero CSV/JSON/Parquet drift) and the pytest suite (reproducing six official [European Commission DG MOVE October 2025 Guidance](https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en) worked examples within 0.1%):

```bash
uv run --with pyarrow --with pandas python3 data/fueleu-maritime/validate_fueleu.py
uv run --with pyarrow --with pandas --with pytest pytest -q data/fueleu-maritime/tests/test_fueleu.py
```

## License and Attribution

Released under **Creative Commons Attribution 4.0 International (CC BY 4.0)** (see `LICENSE`). Credit as: `Source: Carbon3 Data Hub, https://carbon3.net/data`. Underlying EU legislative texts remain public official publications of the European Union.
