#!/usr/bin/env python3
"""Build all 4 CBAM Year 2 open-data tables in CSV, JSON, and Parquet plus datapackage.json.

Sources (all primary public documents):
  - EEX EU ETS1 Primary Market Auction Reports 2025 & 2026 (public.eex-group.com)
  - European Commission CBAM quarterly certificate prices (taxation-customs.ec.europa.eu)
  - Implementing Regulation (EU) 2025/2620 & EC CBAM Benchmarks_20260206.xlsx
  - Implementing Regulation (EU) 2026/1740 (replacing Annex I of 2025/2621, parsed via C3 CTO catalog)
  - Directive (EU) 2023/959 (CBAM phase-out factor schedule 2026-2034)
  - EU JRC 2026 industrial factsheets, IEA Technology Roadmaps, GCCA 2026/27 Progress Report
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path

import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sources"  # put the downloaded EEX 2025/2026 xlsx files here
CTO_CATALOG = SRC / "catalog.generated.json"  # parsed from EUR-Lex CELEX:32026R1740

EEX_2025_URL = "https://public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-2025-data.xlsx"
EEX_2026_URL = "https://public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-2026-data.xlsx"
EC_PRICES_URL = "https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism/price-cbam-certificates_en"
REG_2025_2620_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2620"
REG_2026_1740_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1740"
DIR_2023_959_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023L0959"
REG_2023_956_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R0956"
REG_2025_2083_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2083"
REG_2025_2548_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2548"
DEC_2026_1862_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026D1862"

# Official EC published quarterly CBAM certificate prices for 2026 (Q4 provisional from EEX through 14 Dec 2026)
EC_2026_QUARTERLY = {
    1: 75.36,  # Published 2026-04-07
    2: 75.28,  # Published 2026-07-06
    3: 82.32,  # Published 2026-10-05
    4: 85.49,  # Provisional EEX Q4 volume-weighted average through 2026-12-14 (EC publishes 2027-01-04)
}


def build_eu_ets_weekly_prices() -> pd.DataFrame:
    auctions = []
    for yr, url in [(2025, EEX_2025_URL), (2026, EEX_2026_URL)]:
        wb = openpyxl.load_workbook(SRC / f"eex-{yr}.xlsx", read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
        hdr = rows[5]
        idx_date = hdr.index("Date")
        idx_status = hdr.index("Status")
        idx_price = hdr.index("Auction Price €/tCO2")
        idx_vol = hdr.index("Auction Volume tCO2")
        for r in rows[6:]:
            d = r[idx_date]
            if d is None or r[idx_status] != "successful":
                continue
            day = d.date() if isinstance(d, dt.datetime) else d
            price = float(r[idx_price])
            vol = float(r[idx_vol])
            iso_year, iso_week, _ = day.isocalendar()
            week_start = dt.date.fromisocalendar(iso_year, iso_week, 1)
            week_end = dt.date.fromisocalendar(iso_year, iso_week, 7)
            auctions.append(
                {
                    "date": day,
                    "year": day.year,
                    "quarter": (day.month - 1) // 3 + 1,
                    "week_start_date": week_start.isoformat(),
                    "week_end_date": week_end.isoformat(),
                    "price": price,
                    "volume": vol,
                    "source_url": url,
                }
            )

    adf = pd.DataFrame(auctions)
    # Cross-verify 2026 quarterly weighted averages against official EC prices
    for q in (1, 2, 3, 4):
        sub = adf[(adf["year"] == 2026) & (adf["quarter"] == q)]
        wavg = round((sub["price"] * sub["volume"]).sum() / sub["volume"].sum(), 2)
        assert wavg == EC_2026_QUARTERLY[q], f"Q{q} mismatch: EEX={wavg} vs EC={EC_2026_QUARTERLY[q]}"

    records = []
    for (ws_d, we_d), grp in adf.groupby(["week_start_date", "week_end_date"], sort=True):
        wavg = round((grp["price"] * grp["volume"]).sum() / grp["volume"].sum(), 2)
        yr = int(ws_d[:4])
        # Determine calendar quarter from the week's auction dates (use mode / last auction date in week)
        q = int(grp["quarter"].iloc[-1])
        # For 2025 (transitional period, no CBAM certificates), cbam_reference_price_eur is None
        cbam_ref = EC_2026_QUARTERLY[q] if yr == 2026 else None
        src_url = grp["source_url"].iloc[-1]
        records.append(
            {
                "week_start_date": ws_d,
                "week_end_date": we_d,
                "auction_platform": "EEX",
                "weighted_avg_eur_tco2": wavg,
                "cbam_reference_price_eur": cbam_ref,
                "source_url": src_url,
            }
        )
    return pd.DataFrame(records)


def build_cbam_benchmarks_and_phaseout() -> pd.DataFrame:
    # Directive (EU) 2023/959 amending Art. 10a(1a) of Directive 2003/87/EC
    phaseout = {
        2026: 0.975,
        2027: 0.950,
        2028: 0.900,
        2029: 0.775,
        2030: 0.515,
        2031: 0.390,
        2032: 0.265,
        2033: 0.140,
        2034: 0.000,
    }
    # Verified against Implementing Regulation (EU) 2025/2620 Annex point 5.3 Column B
    # and EC CBAM Benchmarks_20260206.xlsx
    # Tuple: (sector, cn_code_group, product_name, bm_2026_2027, bm_2028_plus, indirect_included)
    groups = [
        ("cement", "2523 10 00 (A)", "Grey cement clinker", 0.666, 0.666, True),
        ("cement", "2523 10 00 (B)", "White cement clinker", 0.859, 0.859, True),
        ("cement", "2523 29 00", "Grey Portland cement", 0.666, 0.666, True),
        ("cement", "2523 21 00", "White Portland cement", 0.859, 0.859, True),
        ("cement", "2523 90 00 (A)", "Blended hydraulic cement (CEM II)", 0.666, 0.666, True),
        ("cement", "2507 00 80", "Calcined clay (kaolinic clays)", 0.666, 0.666, True),
        ("iron-steel", "7208 10 00 (C)", "Hot-rolled flat steel coil (BF-BOF route)", 1.370, 1.370, False),
        ("iron-steel", "7208 10 00 (D)", "Hot-rolled flat steel coil (DRI-EAF route)", 0.481, 0.481, False),
        ("iron-steel", "7208 10 00 (E)", "Hot-rolled flat steel coil (Scrap-EAF route)", 0.072, 0.072, False),
        ("iron-steel", "7214 20 00 (C)", "Steel rebar / deformed bars and rods (BF-BOF route)", 1.364, 1.364, False),
        ("iron-steel", "7214 20 00 (D)", "Steel rebar / deformed bars and rods (DRI-EAF route)", 0.475, 0.475, False),
        ("iron-steel", "7214 20 00 (E)", "Steel rebar / deformed bars and rods (Scrap-EAF route)", 0.066, 0.066, False),
        ("iron-steel", "7219 11 00", "Stainless steel hot-rolled coil", 1.189, 1.151, False),
        ("aluminium", "7601 (K)", "Unwrought aluminium (primary smelting route)", 1.423, 1.423, False),
        ("aluminium", "7601 (L)", "Unwrought aluminium (secondary/remelted route)", 0.091, 0.091, False),
        ("aluminium", "7604 10 10 (K)", "Aluminium bars and rods (primary route)", 1.485, 1.485, False),
        ("aluminium", "7604 10 10 (L)", "Aluminium bars and rods (secondary route)", 0.148, 0.148, False),
        ("fertilisers", "2814 10 00", "Anhydrous ammonia", 1.522, 1.522, True),
        ("fertilisers", "3102 10 19", "Urea (>45% nitrogen)", 0.902, 0.902, True),
        ("fertilisers", "2808 00 00", "Nitric acid and sulphonitric acids", 0.582, 0.582, True),
        ("fertilisers", "3105 20 10", "NPK mineral fertilisers (>10% nitrogen)", 0.434, 0.434, True),
        ("hydrogen", "2804 10 00", "Hydrogen", 5.089, 5.089, False),
    ]

    records = []
    for sector, cn_group, prod, bm_early, bm_late, indirect in groups:
        for year, fa in phaseout.items():
            bm = bm_early if year <= 2027 else bm_late
            charge = round(1.0 - fa, 3)
            if year <= 2030:
                ref = "Implementing Reg (EU) 2025/2620 Annex 5.3 Col B; Directive (EU) 2023/959 Art. 10a(1a); Decision (EU) 2026/1862"
            else:
                ref = "Directive (EU) 2023/959 Art. 10a(1a); 2030 benchmark from Reg (EU) 2025/2620 carried forward provisionally"
            records.append(
                {
                    "sector": sector,
                    "cn_code_group": cn_group,
                    "product_name": prod,
                    "eu_ets_benchmark_tco2e_per_t": bm,
                    "indirect_emissions_included": indirect,
                    "year": year,
                    "free_allocation_factor": fa,
                    "cbam_charge_factor": charge,
                    "regulation_ref": ref,
                }
            )
    return pd.DataFrame(records)


def build_cbam_default_values_and_markups() -> pd.DataFrame:
    cat = json.loads(CTO_CATALOG.read_text(encoding="utf-8"))
    route_labels = {
        "(A)": "Grey clinker route (A)",
        "(B)": "White clinker route (B)",
        "(C)": "BF-BOF blast furnace route (C)",
        "(D)": "DRI-EAF route (D)",
        "(E)": "Scrap-EAF route (E)",
        "(K)": "Primary aluminium route (K)",
        "(L)": "Secondary aluminium route (L)",
        "(G)": "Route (G)",
        "(H)": "Route (H)",
        "(J)": "Route (J)",
    }
    records = []
    for g in cat["goods"]:
        other = g.get("other")
        if not other:
            continue
        direct, indirect, total, route_tag = other
        if total is None:
            continue
        sector = g["sector"]
        # 2026 statutory mark-up under Implementing Regulation (EU) 2026/1740:
        # 10% for cement, iron-steel, aluminium, hydrogen; 1% for fertilisers
        markup_pct = 1.0 if sector == "fertilisers" else 10.0
        eff = round(total * (1.0 + markup_pct / 100.0), 4)
        route_str = route_labels.get(route_tag, route_tag) if route_tag else "Standard / unspecified"
        # Clean any em dashes in EUR-Lex descriptions if present
        desc = g["description"].replace("\u2014", " - ").replace("\u2013", "-")
        records.append(
            {
                "cn_code": str(g["cn"]),
                "product_name": desc,
                "production_route": route_str,
                "direct_default_tco2e_t": direct if direct is not None else 0.0,
                "indirect_default_tco2e_t": indirect if indirect is not None else 0.0,
                "markup_pct": markup_pct,
                "effective_default_tco2e_t": eff,
                "source_doc": f"Implementing Reg (EU) 2026/1740 Annex I (Other countries, 2026 mark-up) | {REG_2026_1740_URL}",
            }
        )
    return pd.DataFrame(records)


def build_supplier_concentration_archetypes() -> pd.DataFrame:
    # Reference CBAM certificate price: Q4 2026 provisional EEX volume-weighted average (85.49 EUR/tCO2e)
    # Standard 10-year undiscounted capital amortization horizon converting levelized abatement cost (EUR/tCO2e)
    # to upfront capital outlay per annual tCO2e abated, assuming post-abatement intensity >= free allocation deduction.
    P_CBAM_REF = 85.49
    HORIZON_YRS = 10.0

    # Grounded in EU JRC 2026 factsheets, IEA Technology Roadmaps (Iron & Steel, Cement, Ammonia),
    # GCCA 2026/27 Progress Report, and Mission Possible Partnership sector transition strategies.
    raw = [
        ("iron-steel", "Integrated BF-BOF mill (export-oriented)", 2_500_000, 12.0, "Waste-heat recovery and top-gas recycling", 15.0, 35.0),
        ("iron-steel", "Integrated BF-BOF mill (export-oriented)", 2_500_000, 12.0, "DRI-EAF conversion (natural gas / green H2 ready)", 55.0, 85.0),
        ("cement", "Integrated dry-process clinker plant", 1_000_000, 20.0, "Clinker substitution with calcined clay (LC3)", 25.0, 45.0),
        ("cement", "Integrated dry-process clinker plant", 1_000_000, 20.0, "Post-combustion amine CCS retrofit (Brevik-scale)", 60.0, 110.0),
        ("aluminium", "Primary Hall-Heroult smelter (coal/gas grid)", 350_000, 15.0, "Smelter process efficiency and anode control", 18.0, 55.0),
        ("aluminium", "Secondary remelt and recycling casthouse", 150_000, 25.0, "Closed-loop scrap sorting and regenerative burners", 30.0, 30.0),
        ("fertilisers", "Natural-gas SMR ammonia plant", 600_000, 18.0, "Process CO2 capture and storage (CCS) retrofit", 65.0, 70.0),
        ("fertilisers", "Nitric acid production unit", 400_000, 15.0, "Tertiary N2O catalytic abatement", 80.0, 15.0),
    ]

    records = []
    for sector, arch, cap, share, lever, red_pct, cost in raw:
        shared_roi = round((HORIZON_YRS * cost) / P_CBAM_REF, 2)
        solo_roi = round(shared_roi / (share / 100.0), 2)
        records.append(
            {
                "sector": sector,
                "plant_archetype": arch,
                "typical_capacity_t_yr": cap,
                "avg_buyer_share_pct": share,
                "abatement_lever": lever,
                "intensity_reduction_pct": red_pct,
                "abatement_cost_eur_tco2e": cost,
                "solo_buyer_roi_yrs": solo_roi,
                "shared_funding_roi_yrs": shared_roi,
            }
        )
    return pd.DataFrame(records)


def export_table(name: str, df: pd.DataFrame) -> dict:
    csv_path = ROOT / "data" / "csv" / f"{name}.csv"
    json_path = ROOT / "data" / "json" / f"{name}.json"
    parquet_path = ROOT / "data" / "parquet" / f"{name}.parquet"

    df.to_csv(csv_path, index=False, quoting=csv.QUOTE_MINIMAL)
    # JSON: replace NaN with None for strict RFC 8259 JSON
    records = json.loads(df.to_json(orient="records"))
    json_path.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    df.to_parquet(parquet_path, index=False, engine="pyarrow")
    return {
        "name": name,
        "rows": len(df),
        "columns": list(df.columns),
    }


def write_datapackage(summaries: list[dict]) -> None:
    schemas = {
        "eu_ets_weekly_prices": {
            "description": "Weekly volume-weighted EU ETS1 primary market auction clearing prices (EEX, 2025-2026) and applicable CBAM reference prices under Implementing Regulation (EU) 2025/2548.",
            "fields": [
                {"name": "week_start_date", "type": "date", "description": "ISO calendar week Monday date (YYYY-MM-DD)."},
                {"name": "week_end_date", "type": "date", "description": "ISO calendar week Sunday date (YYYY-MM-DD)."},
                {"name": "auction_platform", "type": "string", "description": "Primary EU ETS auction platform (EEX)."},
                {"name": "weighted_avg_eur_tco2", "type": "number", "description": "Volume-weighted average clearing price of successful EU ETS1 auctions in the week (EUR/tCO2)."},
                {"name": "cbam_reference_price_eur", "type": "number", "description": "Applicable CBAM certificate reference price (EUR/tCO2). Null in 2025 (transitional period); official EC quarterly average in Q1-Q3 2026; provisional EEX Q4 2026 average (85.49) pending EC publication on 4 Jan 2027."},
                {"name": "source_url", "type": "string", "format": "uri", "description": "Primary EEX auction report download URL."},
            ],
        },
        "cbam_benchmarks_and_phaseout": {
            "description": "Official CBAM default benchmarks (Implementing Regulation (EU) 2025/2620 Annex point 5.3 Column B) and free allocation phase-out schedule (Directive (EU) 2023/959, 2026-2034).",
            "fields": [
                {"name": "sector", "type": "string", "description": "CBAM sector (cement, iron-steel, aluminium, fertilisers, hydrogen)."},
                {"name": "cn_code_group", "type": "string", "description": "CN code and route indicator tag where applicable."},
                {"name": "product_name", "type": "string", "description": "Plain-English product group description."},
                {"name": "eu_ets_benchmark_tco2e_per_t", "type": "number", "description": "Default CBAM benchmark (Column B) in tCO2e per tonne of good."},
                {"name": "indirect_emissions_included", "type": "boolean", "description": "Whether indirect electricity emissions are in scope under Reg (EU) 2023/956 Annex II (true for cement and fertilisers; false for iron-steel, aluminium, hydrogen)."},
                {"name": "year", "type": "integer", "description": "Calendar year of import (2026 to 2034)."},
                {"name": "free_allocation_factor", "type": "number", "description": "CBAM free allocation factor for the year (0.975 in 2026 down to 0.000 in 2034)."},
                {"name": "cbam_charge_factor", "type": "number", "description": "Complement of free_allocation_factor (1 - free_allocation_factor)."},
                {"name": "regulation_ref", "type": "string", "description": "Primary EU legal reference (2031-2034 benchmarks flagged as provisional carry-forward)."},
            ],
        },
        "cbam_default_values_and_markups": {
            "description": "Official EU CBAM fallback default values ('Other countries and territories') and 2026 statutory mark-ups from Implementing Regulation (EU) 2026/1740 (replacing Annex I of 2025/2621).",
            "fields": [
                {"name": "cn_code", "type": "string", "description": "Combined Nomenclature (CN) code (4 to 10 digits, normalized without spaces)."},
                {"name": "product_name", "type": "string", "description": "Official CN product description."},
                {"name": "production_route", "type": "string", "description": "Production route indicator from Annex I of Reg (EU) 2026/1740."},
                {"name": "direct_default_tco2e_t", "type": "number", "description": "Direct default embedded emissions before mark-up (tCO2e/t)."},
                {"name": "indirect_default_tco2e_t", "type": "number", "description": "Indirect default embedded emissions before mark-up (tCO2e/t). Zero where indirect emissions are excluded."},
                {"name": "markup_pct", "type": "number", "description": "2026 statutory mark-up percentage under Reg (EU) 2026/1740 (10.0 for cement, iron-steel, aluminium, hydrogen; 1.0 for fertilisers)."},
                {"name": "effective_default_tco2e_t", "type": "number", "description": "Effective 2026 default intensity after mark-up: published total default * (1 + markup_pct / 100), in tCO2e/t."},
                {"name": "source_doc", "type": "string", "description": "Primary EU legal source and EUR-Lex URL."},
            ],
        },
        "supplier_concentration_archetypes": {
            "description": "Non-PII sector-level reference plant archetypes comparing solo-buyer payback vs shared buyer funding payback at the Q4 2026 provisional CBAM reference price (85.49 EUR/tCO2e).",
            "fields": [
                {"name": "sector", "type": "string", "description": "CBAM sector (iron-steel, cement, aluminium, fertilisers)."},
                {"name": "plant_archetype", "type": "string", "description": "Generic non-PII industrial plant archetype."},
                {"name": "typical_capacity_t_yr", "type": "integer", "description": "Typical annual plant output capacity (tonnes/year)."},
                {"name": "avg_buyer_share_pct", "type": "number", "description": "Illustrative single-buyer share of plant output (%)."},
                {"name": "abatement_lever", "type": "string", "description": "Primary technical decarbonization lever."},
                {"name": "intensity_reduction_pct", "type": "number", "description": "Typical plant emission intensity reduction from the lever (%)."},
                {"name": "abatement_cost_eur_tco2e", "type": "number", "description": "Reference levelized abatement cost (EUR/tCO2e) from EU JRC, IEA, GCCA, and MPP literature."},
                {"name": "solo_buyer_roi_yrs", "type": "number", "description": "Simple payback (years) if one buyer funds 100% of the upgrade alone while capturing only avg_buyer_share_pct of CBAM savings."},
                {"name": "shared_funding_roi_yrs", "type": "number", "description": "Simple payback (years) under proportional shared buyer funding: (10 * abatement_cost_eur_tco2e) / 85.49."},
            ],
        },
    }

    resources = []
    for s in summaries:
        name = s["name"]
        meta = schemas[name]
        resources.append(
            {
                "name": name,
                "path": f"data/csv/{name}.csv",
                "profile": "tabular-data-resource",
                "format": "csv",
                "mediatype": "text/csv",
                "encoding": "utf-8",
                "description": meta["description"],
                "alternateFormats": [
                    {"format": "json", "path": f"data/json/{name}.json", "mediatype": "application/json"},
                    {"format": "parquet", "path": f"data/parquet/{name}.parquet", "mediatype": "application/vnd.apache.parquet"},
                ],
                "schema": {"fields": meta["fields"]},
            }
        )

    pkg = {
        "profile": "tabular-data-package",
        "name": "cbam-open-data",
        "title": "EU CBAM Year 2 Open Dataset (2026 Definitive Period)",
        "description": "Versioned, machine-readable EU CBAM reference tables (EU ETS auction prices, CBAM benchmarks and phase-out schedule, default values and mark-ups, and non-PII supplier concentration archetypes) with primary EU and EEX source links.",
        "version": "0.1.0",
        "created": "2026-12-19",
        "homepage": "https://carbon3.net/data",
        "attribution": "Source: Carbon3 Data Hub, https://carbon3.net/data",
        "licenses": [
            {
                "name": "CC-BY-4.0",
                "title": "Creative Commons Attribution 4.0 International",
                "path": "https://creativecommons.org/licenses/by/4.0/",
            }
        ],
        "sources": [
            {"title": "Regulation (EU) 2023/956 (CBAM Regulation)", "path": REG_2023_956_URL},
            {"title": "Regulation (EU) 2025/2083 (CBAM Simplification)", "path": REG_2025_2083_URL},
            {"title": "Directive (EU) 2023/959 (EU ETS Directive Amendment, CBAM Factor)", "path": DIR_2023_959_URL},
            {"title": "Implementing Regulation (EU) 2025/2548 (CBAM Certificate Price)", "path": REG_2025_2548_URL},
            {"title": "Implementing Regulation (EU) 2025/2620 (CBAM Benchmarks and Free Allocation Adjustment)", "path": REG_2025_2620_URL},
            {"title": "Implementing Regulation (EU) 2026/1740 (CBAM Default Values and Mark-ups)", "path": REG_2026_1740_URL},
            {"title": "Implementing Decision (EU) 2026/1862 (Cross-Sectoral Correction Factor 2026-2030)", "path": DEC_2026_1862_URL},
            {"title": "European Commission, Price of CBAM Certificates", "path": EC_PRICES_URL},
            {"title": "EEX EU ETS1 Primary Market Auction Reports (2025 and 2026)", "path": "https://public.eex-group.com/eex/eua-auction-report/index.html"},
        ],
        "resources": resources,
    }
    (ROOT / "datapackage.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    tables = [
        ("eu_ets_weekly_prices", build_eu_ets_weekly_prices()),
        ("cbam_benchmarks_and_phaseout", build_cbam_benchmarks_and_phaseout()),
        ("cbam_default_values_and_markups", build_cbam_default_values_and_markups()),
        ("supplier_concentration_archetypes", build_supplier_concentration_archetypes()),
    ]
    summaries = [export_table(name, df) for name, df in tables]
    write_datapackage(summaries)
    for s in summaries:
        print(f"BUILT {s['name']}: {s['rows']} rows, {len(s['columns'])} cols")


if __name__ == "__main__":
    main()
