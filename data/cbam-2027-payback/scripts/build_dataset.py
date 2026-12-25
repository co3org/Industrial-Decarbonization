#!/usr/bin/env python3
"""
Build data/cbam-2027-payback/ tables (CSV, JSON, Parquet) and Frictionless datapackage.json.

Reconciles every value directly against:
- ../cbam/data/csv/cbam_benchmarks_and_phaseout.csv
- ../cbam/data/csv/cbam_default_values_and_markups.csv
- Reg (EU) 2026/1740, Reg (EU) 2025/2620, Directive (EU) 2023/959
- https://carbon3.net/policy/cbam-payback-map (Eurostat Comext 2025 + EC Q3 2026 price EUR 82.32/tCO2e)
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

PACKAGE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PACKAGE_DIR))

from cbam_2027_payback import (
    DEFAULT_CBAM_PRICE_EUR,
    FA_FACTOR_BY_YEAR,
    FERTILIZER_MARKUP_PCT,
    HEAVY_MARKUP_PCT_BY_YEAR,
    compute_cbam_bill_eur_t,
    load_companion_benchmark,
    load_companion_cn_default,
)

TABLES_DIR = PACKAGE_DIR / "tables"
SOURCE_PROVENANCE = (
    "Implementing Reg (EU) 2026/1740 Annex I; Implementing Reg (EU) 2025/2620; "
    "Directive (EU) 2023/959 Art. 10a(1a); Eurostat Comext 2025; "
    "https://carbon3.net/policy/cbam-payback-map"
)

# Top 30 country x CBAM sector EU import routes (reconciled with https://carbon3.net/policy/cbam-payback-map)
RAW_ROUTES: List[Dict[str, Any]] = [
    {
        "rank": 1,
        "iso2": "CN",
        "country": "China",
        "sector": "steel",
        "top_cn_codes": "7308 (20%); 7210 (8%); 72071210 (6%)",
        "eu_imports_2025_tonnes": 9121598,
        "eu_imports_2025_mt": 9.12,
        "embedded_emissions_default_mtco2e": 39.2,
        "base_default_intensity_tco2e_per_t": 4.295,
        "avg_ets_benchmark_tco2e_per_t": 1.4578,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 7.5,
        "policy_flag": ""
    },
    {
        "rank": 2,
        "iso2": "ID",
        "country": "Indonesia",
        "sector": "steel",
        "top_cn_codes": "7208 (65%); 7213 (14%); 721891 (10%)",
        "eu_imports_2025_tonnes": 3183705,
        "eu_imports_2025_mt": 3.18,
        "embedded_emissions_default_mtco2e": 26.3,
        "base_default_intensity_tco2e_per_t": 8.2592,
        "avg_ets_benchmark_tco2e_per_t": 1.3663,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 3,
        "iso2": "TR",
        "country": "Türkiye",
        "sector": "steel",
        "top_cn_codes": "7208 (23%); 7308 (14%); 7210 (8%)",
        "eu_imports_2025_tonnes": 7445763,
        "eu_imports_2025_mt": 7.45,
        "embedded_emissions_default_mtco2e": 22,
        "base_default_intensity_tco2e_per_t": 2.951,
        "avg_ets_benchmark_tco2e_per_t": 1.4196,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 13.7,
        "policy_flag": ""
    },
    {
        "rank": 4,
        "iso2": "IN",
        "country": "India",
        "sector": "steel",
        "top_cn_codes": "7210 (20%); 7208 (19%); 7209 (12%)",
        "eu_imports_2025_tonnes": 4060544,
        "eu_imports_2025_mt": 4.06,
        "embedded_emissions_default_mtco2e": 17.8,
        "base_default_intensity_tco2e_per_t": 4.3886,
        "avg_ets_benchmark_tco2e_per_t": 1.3949,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 7.2,
        "policy_flag": ""
    },
    {
        "rank": 5,
        "iso2": "RU",
        "country": "Russia",
        "sector": "steel",
        "top_cn_codes": "72071210 (75%); 7201 (13%); 7203 (7%)",
        "eu_imports_2025_tonnes": 5172095,
        "eu_imports_2025_mt": 5.17,
        "embedded_emissions_default_mtco2e": 15.9,
        "base_default_intensity_tco2e_per_t": 3.0698,
        "avg_ets_benchmark_tco2e_per_t": 1.2402,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": "sanctioned"
    },
    {
        "rank": 6,
        "iso2": "UA",
        "country": "Ukraine",
        "sector": "steel",
        "top_cn_codes": "7208 (31%); 72071116 (18%); 7201 (12%)",
        "eu_imports_2025_tonnes": 4246905,
        "eu_imports_2025_mt": 4.25,
        "embedded_emissions_default_mtco2e": 10.3,
        "base_default_intensity_tco2e_per_t": 2.4307,
        "avg_ets_benchmark_tco2e_per_t": 1.359,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 19.4,
        "policy_flag": ""
    },
    {
        "rank": 7,
        "iso2": "KR",
        "country": "South Korea",
        "sector": "steel",
        "top_cn_codes": "7208 (31%); 7210 (26%); 7209 (10%)",
        "eu_imports_2025_tonnes": 3641865,
        "eu_imports_2025_mt": 3.64,
        "embedded_emissions_default_mtco2e": 8.8,
        "base_default_intensity_tco2e_per_t": 2.4172,
        "avg_ets_benchmark_tco2e_per_t": 1.4304,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 20.9,
        "policy_flag": ""
    },
    {
        "rank": 8,
        "iso2": "TR",
        "country": "Türkiye",
        "sector": "cement",
        "top_cn_codes": "25231000 (52%); 25232900 (40%); 25232100 (6%)",
        "eu_imports_2025_tonnes": 6118805,
        "eu_imports_2025_mt": 6.12,
        "embedded_emissions_default_mtco2e": 8.7,
        "base_default_intensity_tco2e_per_t": 1.4279,
        "avg_ets_benchmark_tco2e_per_t": 0.6785,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 9,
        "iso2": "VN",
        "country": "Vietnam",
        "sector": "steel",
        "top_cn_codes": "7210 (33%); 72071210 (19%); 7208 (13%)",
        "eu_imports_2025_tonnes": 2941244,
        "eu_imports_2025_mt": 2.94,
        "embedded_emissions_default_mtco2e": 7.3,
        "base_default_intensity_tco2e_per_t": 2.4902,
        "avg_ets_benchmark_tco2e_per_t": 1.4265,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 19.4,
        "policy_flag": ""
    },
    {
        "rank": 10,
        "iso2": "RU",
        "country": "Russia",
        "sector": "fertilizers",
        "top_cn_codes": "31021019 (37%); 28141000 (21%); 31052010 (11%)",
        "eu_imports_2025_tonnes": 4930683,
        "eu_imports_2025_mt": 4.93,
        "embedded_emissions_default_mtco2e": 7.2,
        "base_default_intensity_tco2e_per_t": 1.4635,
        "avg_ets_benchmark_tco2e_per_t": 0.7766,
        "markup_2026_pct": 1,
        "markup_2027_pct": 1,
        "steel_capex_payback_years": None,
        "policy_flag": "sanctioned"
    },
    {
        "rank": 11,
        "iso2": "TW",
        "country": "Taiwan",
        "sector": "steel",
        "top_cn_codes": "7210 (25%); 7208 (18%); 7209 (11%)",
        "eu_imports_2025_tonnes": 2379433,
        "eu_imports_2025_mt": 2.38,
        "embedded_emissions_default_mtco2e": 6.6,
        "base_default_intensity_tco2e_per_t": 2.7549,
        "avg_ets_benchmark_tco2e_per_t": 1.4041,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 15.5,
        "policy_flag": ""
    },
    {
        "rank": 12,
        "iso2": "GB",
        "country": "United Kingdom",
        "sector": "steel",
        "top_cn_codes": "7213 (11%); 7308 (10%); 72259900 (9%)",
        "eu_imports_2025_tonnes": 2247026,
        "eu_imports_2025_mt": 2.25,
        "embedded_emissions_default_mtco2e": 6.2,
        "base_default_intensity_tco2e_per_t": 2.7609,
        "avg_ets_benchmark_tco2e_per_t": 1.4465,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 16,
        "policy_flag": "uk_ets_link_pending"
    },
    {
        "rank": 13,
        "iso2": "EG",
        "country": "Egypt",
        "sector": "fertilizers",
        "top_cn_codes": "31021019 (76%); 28141000 (6%); 31021090 (4%)",
        "eu_imports_2025_tonnes": 3764309,
        "eu_imports_2025_mt": 3.76,
        "embedded_emissions_default_mtco2e": 5.1,
        "base_default_intensity_tco2e_per_t": 1.3626,
        "avg_ets_benchmark_tco2e_per_t": 0.8613,
        "markup_2026_pct": 1,
        "markup_2027_pct": 1,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 14,
        "iso2": "EG",
        "country": "Egypt",
        "sector": "steel",
        "top_cn_codes": "722830 (35%); 72142000 (21%); 7208 (17%)",
        "eu_imports_2025_tonnes": 913134,
        "eu_imports_2025_mt": 0.91,
        "embedded_emissions_default_mtco2e": 4.1,
        "base_default_intensity_tco2e_per_t": 4.454,
        "avg_ets_benchmark_tco2e_per_t": 1.4583,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 7.1,
        "policy_flag": ""
    },
    {
        "rank": 15,
        "iso2": "CN",
        "country": "China",
        "sector": "aluminum",
        "top_cn_codes": "761090 (20%); 76109090 (20%); 76169990 (18%)",
        "eu_imports_2025_tonnes": 764814,
        "eu_imports_2025_mt": 0.76,
        "embedded_emissions_default_mtco2e": 3.7,
        "base_default_intensity_tco2e_per_t": 4.8991,
        "avg_ets_benchmark_tco2e_per_t": 1.4993,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 16,
        "iso2": "DZ",
        "country": "Algeria",
        "sector": "fertilizers",
        "top_cn_codes": "31021019 (47%); 28141000 (45%); 31021090 (6%)",
        "eu_imports_2025_tonnes": 1823461,
        "eu_imports_2025_mt": 1.82,
        "embedded_emissions_default_mtco2e": 3,
        "base_default_intensity_tco2e_per_t": 1.6267,
        "avg_ets_benchmark_tco2e_per_t": 1.1091,
        "markup_2026_pct": 1,
        "markup_2027_pct": 1,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 17,
        "iso2": "BR",
        "country": "Brazil",
        "sector": "steel",
        "top_cn_codes": "72071210 (40%); 7201 (25%); 72026000 (10%)",
        "eu_imports_2025_tonnes": 1672986,
        "eu_imports_2025_mt": 1.67,
        "embedded_emissions_default_mtco2e": 2.9,
        "base_default_intensity_tco2e_per_t": 1.7598,
        "avg_ets_benchmark_tco2e_per_t": 1.3809,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 52.1,
        "policy_flag": ""
    },
    {
        "rank": 18,
        "iso2": "ZA",
        "country": "South Africa",
        "sector": "steel",
        "top_cn_codes": "7201 (50%); 720241 (22%); 7213 (8%)",
        "eu_imports_2025_tonnes": 860856,
        "eu_imports_2025_mt": 0.86,
        "embedded_emissions_default_mtco2e": 2.8,
        "base_default_intensity_tco2e_per_t": 3.2629,
        "avg_ets_benchmark_tco2e_per_t": 1.2244,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 10.7,
        "policy_flag": ""
    },
    {
        "rank": 19,
        "iso2": "UA",
        "country": "Ukraine",
        "sector": "cement",
        "top_cn_codes": "25232900 (87%); 25231000 (8%); 25239000 (5%)",
        "eu_imports_2025_tonnes": 1893549,
        "eu_imports_2025_mt": 1.89,
        "embedded_emissions_default_mtco2e": 2.6,
        "base_default_intensity_tco2e_per_t": 1.3758,
        "avg_ets_benchmark_tco2e_per_t": 0.666,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 20,
        "iso2": "MY",
        "country": "Malaysia",
        "sector": "steel",
        "top_cn_codes": "7208 (67%); 7213 (10%); 721933 (4%)",
        "eu_imports_2025_tonnes": 630843,
        "eu_imports_2025_mt": 0.63,
        "embedded_emissions_default_mtco2e": 2.5,
        "base_default_intensity_tco2e_per_t": 3.9345,
        "avg_ets_benchmark_tco2e_per_t": 1.3679,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 8.3,
        "policy_flag": ""
    },
    {
        "rank": 21,
        "iso2": "TT",
        "country": "Trinidad and Tobago",
        "sector": "fertilizers",
        "top_cn_codes": "28141000 (62%); 31028000 (38%); 31021019 (1%)",
        "eu_imports_2025_tonnes": 1287486,
        "eu_imports_2025_mt": 1.29,
        "embedded_emissions_default_mtco2e": 2.5,
        "base_default_intensity_tco2e_per_t": 1.9093,
        "avg_ets_benchmark_tco2e_per_t": 1.0647,
        "markup_2026_pct": 1,
        "markup_2027_pct": 1,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 22,
        "iso2": "DZ",
        "country": "Algeria",
        "sector": "steel",
        "top_cn_codes": "7208 (38%); 72071210 (26%); 72142000 (15%)",
        "eu_imports_2025_tonnes": 883234,
        "eu_imports_2025_mt": 0.88,
        "embedded_emissions_default_mtco2e": 2.4,
        "base_default_intensity_tco2e_per_t": 2.7646,
        "avg_ets_benchmark_tco2e_per_t": 1.2667,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 14.1,
        "policy_flag": ""
    },
    {
        "rank": 23,
        "iso2": "CN",
        "country": "China",
        "sector": "fertilizers",
        "top_cn_codes": "31022100 (83%); 31021019 (8%); 31026000 (4%)",
        "eu_imports_2025_tonnes": 1644394,
        "eu_imports_2025_mt": 1.64,
        "embedded_emissions_default_mtco2e": 2.3,
        "base_default_intensity_tco2e_per_t": 1.3824,
        "avg_ets_benchmark_tco2e_per_t": 0.4341,
        "markup_2026_pct": 1,
        "markup_2027_pct": 1,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 24,
        "iso2": "XS",
        "country": "Serbia",
        "sector": "steel",
        "top_cn_codes": "7208 (58%); 7210 (9%); 7209 (8%)",
        "eu_imports_2025_tonnes": 918339,
        "eu_imports_2025_mt": 0.92,
        "embedded_emissions_default_mtco2e": 2.2,
        "base_default_intensity_tco2e_per_t": 2.4148,
        "avg_ets_benchmark_tco2e_per_t": 1.4033,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 20.3,
        "policy_flag": ""
    },
    {
        "rank": 25,
        "iso2": "DZ",
        "country": "Algeria",
        "sector": "cement",
        "top_cn_codes": "25231000 (85%); 25232900 (9%); 25232100 (6%)",
        "eu_imports_2025_tonnes": 1707194,
        "eu_imports_2025_mt": 1.71,
        "embedded_emissions_default_mtco2e": 2.2,
        "base_default_intensity_tco2e_per_t": 1.2867,
        "avg_ets_benchmark_tco2e_per_t": 0.6763,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 26,
        "iso2": "TR",
        "country": "Türkiye",
        "sector": "aluminum",
        "top_cn_codes": "7606 (28%); 76042990 (21%); 76042100 (13%)",
        "eu_imports_2025_tonnes": 714408,
        "eu_imports_2025_mt": 0.71,
        "embedded_emissions_default_mtco2e": 2.2,
        "base_default_intensity_tco2e_per_t": 3.0472,
        "avg_ets_benchmark_tco2e_per_t": 1.4992,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 27,
        "iso2": "EG",
        "country": "Egypt",
        "sector": "cement",
        "top_cn_codes": "25231000 (81%); 25232100 (10%); 25232900 (9%)",
        "eu_imports_2025_tonnes": 1650895,
        "eu_imports_2025_mt": 1.65,
        "embedded_emissions_default_mtco2e": 2.1,
        "base_default_intensity_tco2e_per_t": 1.2806,
        "avg_ets_benchmark_tco2e_per_t": 0.6842,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 28,
        "iso2": "MZ",
        "country": "Mozambique",
        "sector": "aluminum",
        "top_cn_codes": "7601 (91%); 7605 (9%); 7614 (0%)",
        "eu_imports_2025_tonnes": 619186,
        "eu_imports_2025_mt": 0.62,
        "embedded_emissions_default_mtco2e": 2,
        "base_default_intensity_tco2e_per_t": 3.2659,
        "avg_ets_benchmark_tco2e_per_t": 1.4275,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 29,
        "iso2": "US",
        "country": "United States",
        "sector": "fertilizers",
        "top_cn_codes": "28141000 (51%); 31028000 (43%); 31023090 (4%)",
        "eu_imports_2025_tonnes": 866793,
        "eu_imports_2025_mt": 0.87,
        "embedded_emissions_default_mtco2e": 2,
        "base_default_intensity_tco2e_per_t": 2.284,
        "avg_ets_benchmark_tco2e_per_t": 0.9207,
        "markup_2026_pct": 1,
        "markup_2027_pct": 1,
        "steel_capex_payback_years": None,
        "policy_flag": ""
    },
    {
        "rank": 30,
        "iso2": "JP",
        "country": "Japan",
        "sector": "steel",
        "top_cn_codes": "7208 (37%); 7209 (20%); 72251100 (13%)",
        "eu_imports_2025_tonnes": 809757,
        "eu_imports_2025_mt": 0.81,
        "embedded_emissions_default_mtco2e": 1.9,
        "base_default_intensity_tco2e_per_t": 2.4027,
        "avg_ets_benchmark_tco2e_per_t": 1.4452,
        "markup_2026_pct": 10,
        "markup_2027_pct": 20,
        "steel_capex_payback_years": 21.4,
        "policy_flag": ""
    }
]


def build_country_sector_dividend() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    price = DEFAULT_CBAM_PRICE_EUR
    fa_2026 = FA_FACTOR_BY_YEAR[2026]
    fa_2027 = FA_FACTOR_BY_YEAR[2027]
    audit_ref_eur = 25_000.0

    for r in RAW_ROUTES:
        base = float(r["base_default_intensity_tco2e_per_t"])
        bench = float(r["avg_ets_benchmark_tco2e_per_t"])
        m26 = float(r["markup_2026_pct"])
        m27 = float(r["markup_2027_pct"])

        bill_def_2026 = compute_cbam_bill_eur_t(base * (1.0 + m26 / 100.0), bench, fa_2026, price)
        bill_ver_2026 = compute_cbam_bill_eur_t(base, bench, fa_2026, price)
        div_2026 = round(bill_def_2026 - bill_ver_2026, 2)

        bill_def_2027 = compute_cbam_bill_eur_t(base * (1.0 + m27 / 100.0), bench, fa_2027, price)
        bill_ver_2027 = compute_cbam_bill_eur_t(base, bench, fa_2027, price)
        div_2027 = round(bill_def_2027 - bill_ver_2027, 2)

        yoy_def_inc = round(bill_def_2027 - bill_def_2026, 2)
        yoy_div_jump = round(div_2027 - div_2026, 2)
        red10_2027 = round(base * 0.10 * price, 2)
        payback_tonnes = int(math.ceil(audit_ref_eur / div_2027)) if div_2027 > 0 else 0

        rows.append(
            {
                "rank": int(r["rank"]),
                "iso2": str(r["iso2"]),
                "country": str(r["country"]),
                "sector": str(r["sector"]),
                "top_cn_codes": str(r["top_cn_codes"]),
                "eu_imports_2025_tonnes": int(r["eu_imports_2025_tonnes"]),
                "eu_imports_2025_mt": float(r["eu_imports_2025_mt"]),
                "embedded_emissions_default_mtco2e": float(r["embedded_emissions_default_mtco2e"]),
                "base_default_intensity_tco2e_per_t": base,
                "avg_ets_benchmark_tco2e_per_t": bench,
                "markup_2026_pct": m26,
                "markup_2027_pct": m27,
                "cbam_certificate_price_eur_tco2e": price,
                "bill_default_2026_eur_t": bill_def_2026,
                "bill_verified_2026_eur_t": bill_ver_2026,
                "verification_dividend_2026_eur_t": div_2026,
                "bill_default_2027_eur_t": bill_def_2027,
                "bill_verified_2027_eur_t": bill_ver_2027,
                "verification_dividend_2027_eur_t": div_2027,
                "yoy_default_bill_increase_eur_t": yoy_def_inc,
                "yoy_dividend_jump_eur_t": yoy_div_jump,
                "reduction_10pct_saving_2027_eur_t": red10_2027,
                "audit_payback_tonnes_at_25k_eur": payback_tonnes,
                "steel_capex_payback_years": r["steel_capex_payback_years"],
                "policy_flag": str(r["policy_flag"]),
                "source_url": SOURCE_PROVENANCE,
            }
        )
    return rows


def build_markup_schedule() -> List[Dict[str, Any]]:
    # Pull exact base default intensities and benchmarks from ../cbam/data/csv/
    steel_row = load_companion_cn_default("7208")
    alu_row = load_companion_cn_default("7601")
    cem_row = load_companion_cn_default("2523100090")
    fert_row = load_companion_cn_default("28141000")

    steel_base = round(float(steel_row["effective_default_tco2e_t"]) / (1.0 + float(steel_row["markup_pct"]) / 100.0), 4)
    alu_base = round(float(alu_row["effective_default_tco2e_t"]) / (1.0 + float(alu_row["markup_pct"]) / 100.0), 4)
    cem_base = round(float(cem_row["effective_default_tco2e_t"]) / (1.0 + float(cem_row["markup_pct"]) / 100.0), 4)
    fert_base = round(float(fert_row["effective_default_tco2e_t"]) / (1.0 + float(fert_row["markup_pct"]) / 100.0), 4)

    scenarios = [
        ("ets_75_low", 75.0),
        ("cbam_q3_2026_ref", 82.32),
        ("ets_85_central", 85.0),
        ("ets_100_high", 100.0),
    ]

    rows: List[Dict[str, Any]] = []
    for year in range(2026, 2035):
        fa = FA_FACTOR_BY_YEAR[year]
        charge = round(1.0 - fa, 3)
        m_heavy = HEAVY_MARKUP_PCT_BY_YEAR[year]
        m_fert = FERTILIZER_MARKUP_PCT

        steel_bm = load_companion_benchmark("7208 10 00 (C)", year)
        alu_bm = load_companion_benchmark("7601 (K)", year)
        cem_bm = load_companion_benchmark("2523 10 00 (A)", year)
        fert_bm = load_companion_benchmark("2814 10 00", year)

        for scen_id, ets_price in scenarios:
            steel_def = compute_cbam_bill_eur_t(steel_base * (1.0 + m_heavy / 100.0), steel_bm, fa, ets_price)
            steel_ver = compute_cbam_bill_eur_t(steel_base, steel_bm, fa, ets_price)
            alu_def = compute_cbam_bill_eur_t(alu_base * (1.0 + m_heavy / 100.0), alu_bm, fa, ets_price)
            alu_ver = compute_cbam_bill_eur_t(alu_base, alu_bm, fa, ets_price)
            cem_def = compute_cbam_bill_eur_t(cem_base * (1.0 + m_heavy / 100.0), cem_bm, fa, ets_price)
            cem_ver = compute_cbam_bill_eur_t(cem_base, cem_bm, fa, ets_price)
            fert_def = compute_cbam_bill_eur_t(fert_base * (1.0 + m_fert / 100.0), fert_bm, fa, ets_price)
            fert_ver = compute_cbam_bill_eur_t(fert_base, fert_bm, fa, ets_price)

            rows.append(
                {
                    "year": year,
                    "ets_price_scenario": scen_id,
                    "ets_price_eur_tco2e": ets_price,
                    "fa_factor": fa,
                    "cbam_charge_factor": charge,
                    "heavy_industry_markup_pct": m_heavy,
                    "fertilizer_markup_pct": m_fert,
                    "steel_cn7208_default_bill_eur_t": steel_def,
                    "steel_cn7208_verification_dividend_eur_t": round(steel_def - steel_ver, 2),
                    "aluminum_cn7601_default_bill_eur_t": alu_def,
                    "aluminum_cn7601_verification_dividend_eur_t": round(alu_def - alu_ver, 2),
                    "cement_cn2523_default_bill_eur_t": cem_def,
                    "cement_cn2523_verification_dividend_eur_t": round(cem_def - cem_ver, 2),
                    "ammonia_cn2814_default_bill_eur_t": fert_def,
                    "ammonia_cn2814_verification_dividend_eur_t": round(fert_def - fert_ver, 2),
                    "regulation_ref": (
                        "Implementing Reg (EU) 2026/1740; Implementing Reg (EU) 2025/2620; "
                        "Directive (EU) 2023/959 Art. 10a(1a)"
                    ),
                }
            )
    return rows


def build_exporter_scenarios(dividend_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_key = {(r["country"], r["sector"]): r for r in dividend_rows}
    specs = [
        ("cn-steel-mid", "China", "steel", "7308 / 7210", 25_000, 4, 30_000, "Illustrative mid-size Chinese flat-steel exporter supplying 4 EU industrial buyers."),
        ("in-steel-mid", "India", "steel", "7210 / 7208", 20_000, 3, 28_000, "Illustrative Indian hot-rolled and coated steel exporter supplying 3 EU buyers."),
        ("tr-steel-large", "Türkiye", "steel", "7208 / 7308", 40_000, 5, 30_000, "Illustrative Turkish steel mill supplying 5 EU construction and manufacturing buyers."),
        ("kr-steel-mid", "South Korea", "steel", "7208 / 7210", 30_000, 4, 30_000, "Illustrative South Korean flat-steel exporter; K-ETS free allocation leaves minimal deductible origin price."),
        ("jp-steel-spec", "Japan", "steel", "7208 / 7225", 15_000, 3, 30_000, "Illustrative Japanese specialty steel exporter supplying 3 EU automotive and machinery buyers."),
        ("br-steel-mid", "Brazil", "steel", "7207 / 7208", 25_000, 3, 28_000, "Illustrative Brazilian semi-finished and flat steel exporter with lower base default intensity."),
        ("uk-steel-mid", "United Kingdom", "steel", "7208 / 7308", 20_000, 4, 25_000, "Illustrative UK steel exporter; subject to EU CBAM in 2027 until EU-UK ETS link enters into force (target 2028)."),
        ("cn-aluminum-mid", "China", "aluminum", "7606 / 7604", 12_000, 3, 30_000, "Illustrative Chinese aluminum extrusion and rolled-product exporter supplying 3 EU buyers."),
        ("tr-cement-bulk", "Türkiye", "cement", "2523 10 / 2523 29", 60_000, 4, 25_000, "Illustrative Turkish grey clinker and Portland cement exporter supplying 4 EU terminals."),
        ("eg-fertilizers-bulk", "Egypt", "fertilizers", "3102 10 19", 80_000, 4, 35_000, "Illustrative Egyptian urea exporter; 1% statutory fertilizer mark-up yields modest pure-verification dividend, making plant abatement the main lever."),
    ]

    rows: List[Dict[str, Any]] = []
    for scen_id, country, sector, cn_rep, tonnes, buyers, audit_eur, note in specs:
        r = by_key[(country, sector)]
        def_bill_yr = round(r["bill_default_2027_eur_t"] * tonnes, 2)
        ver_bill_yr = round(r["bill_verified_2027_eur_t"] * tonnes, 2)
        div_yr = round(r["verification_dividend_2027_eur_t"] * tonnes, 2)
        red10_yr = round(r["reduction_10pct_saving_2027_eur_t"] * tonnes, 2)
        payback_tonnes = int(math.ceil(audit_eur / r["verification_dividend_2027_eur_t"]))
        payback_months = round((audit_eur / div_yr) * 12.0, 2)
        shared_per_buyer = round(audit_eur / buyers, 2)
        net_y1_per_buyer = round((div_yr - audit_eur) / buyers, 2)

        rows.append(
            {
                "scenario_id": scen_id,
                "country": country,
                "iso2": r["iso2"],
                "sector": sector,
                "representative_cn_code": cn_rep,
                "annual_eu_export_tonnes": tonnes,
                "buyer_count_in_corridor": buyers,
                "base_default_intensity_tco2e_per_t": r["base_default_intensity_tco2e_per_t"],
                "avg_ets_benchmark_tco2e_per_t": r["avg_ets_benchmark_tco2e_per_t"],
                "ets_price_eur_tco2e": DEFAULT_CBAM_PRICE_EUR,
                "markup_2027_pct": r["markup_2027_pct"],
                "annual_default_bill_2027_eur": def_bill_yr,
                "annual_verified_bill_2027_eur": ver_bill_yr,
                "annual_verification_dividend_2027_eur": div_yr,
                "accredited_audit_cost_eur": float(audit_eur),
                "audit_payback_tonnes": payback_tonnes,
                "audit_payback_months": payback_months,
                "annual_10pct_abatement_saving_2027_eur": red10_yr,
                "shared_funding_per_buyer_eur": shared_per_buyer,
                "net_year1_buyer_savings_per_buyer_eur": net_y1_per_buyer,
                "notes": note,
            }
        )
    return rows


def write_table(name: str, rows: List[Dict[str, Any]], schema_fields: List[Dict[str, str]]) -> None:
    fieldnames = [f["name"] for f in schema_fields]
    csv_path = TABLES_DIR / "csv" / f"{name}.csv"
    json_path = TABLES_DIR / "json" / f"{name}.json"
    parquet_path = TABLES_DIR / "parquet" / f"{name}.parquet"

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            out = {k: ("" if row[k] is None else row[k]) for k in fieldnames}
            writer.writerow(out)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
        f.write("\n")

    pa_fields = []
    for fspec in schema_fields:
        t = fspec["type"]
        if t == "integer":
            pa_type = pa.int64()
        elif t == "number":
            pa_type = pa.float64()
        else:
            pa_type = pa.string()
        pa_fields.append(pa.field(fspec["name"], pa_type, nullable=True))

    pa_schema = pa.schema(pa_fields)
    df = pd.DataFrame(rows, columns=fieldnames)
    table = pa.Table.from_pandas(df, schema=pa_schema, preserve_index=False)
    pq.write_table(table, parquet_path)


def build_datapackage(
    tables_meta: List[Dict[str, Any]],
) -> None:
    resources = []
    for tm in tables_meta:
        name = tm["name"]
        resources.append(
            {
                "name": name,
                "profile": "tabular-data-resource",
                "title": tm["title"],
                "description": tm["description"],
                "path": f"tables/csv/{name}.csv",
                "format": "csv",
                "mediatype": "text/csv",
                "encoding": "utf-8",
                "alternates": [
                    {
                        "format": "json",
                        "path": f"tables/json/{name}.json",
                        "mediatype": "application/json",
                    },
                    {
                        "format": "parquet",
                        "path": f"tables/parquet/{name}.parquet",
                        "mediatype": "application/vnd.apache.parquet",
                    },
                ],
                "row_count": tm["row_count"],
                "schema": {"fields": tm["fields"]},
            }
        )

    dp = {
        "profile": "tabular-data-package",
        "name": "cbam-2027-payback-open-data",
        "title": "EU CBAM 2027 Default Mark-up & Verification Payback Open Dataset",
        "description": (
            "Versioned, machine-readable tables reproducing the 2027 EU CBAM default-value mark-up "
            "(20% for steel, cement, aluminum; 1% for fertilizers under Implementing Reg (EU) 2026/1740), "
            "free-allocation phase-out (Directive (EU) 2023/959), country-sector verification dividends "
            "for the top 30 EU import routes, and illustrative exporter audit payback scenarios."
        ),
        "version": "0.1.0",
        "created": "2026-12-25",
        "homepage": "https://github.com/co3org/Industrial-Decarbonization/tree/main/data/cbam-2027-payback",
        "attribution": "Source: Carbon3 Data Hub, https://carbon3.net/policy/cbam-payback-map",
        "licenses": [
            {
                "name": "CC-BY-4.0",
                "title": "Creative Commons Attribution 4.0 International",
                "path": "https://creativecommons.org/licenses/by/4.0/",
            }
        ],
        "sources": [
            {
                "title": "Commission Implementing Regulation (EU) 2026/1740 (CBAM default values and mark-ups)",
                "path": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1740",
            },
            {
                "title": "Commission Implementing Regulation (EU) 2025/2620 (CBAM benchmarks)",
                "path": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2620",
            },
            {
                "title": "Directive (EU) 2023/959 Art. 10a(1a) (EU ETS free allocation phase-out for CBAM)",
                "path": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023L0959",
            },
            {
                "title": "Carbon3 CBAM 2027 Payback Map",
                "path": "https://carbon3.net/policy/cbam-payback-map",
            },
            {
                "title": "Carbon3 Free Public Company Emissions API",
                "path": "https://carbon3.net/data/api",
            },
        ],
        "resources": resources,
    }
    with (PACKAGE_DIR / "datapackage.json").open("w", encoding="utf-8") as f:
        json.dump(dp, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main() -> int:
    div_rows = build_country_sector_dividend()
    sched_rows = build_markup_schedule()
    scen_rows = build_exporter_scenarios(div_rows)

    div_fields = [
        {"name": "rank", "type": "integer", "description": "Rank by 2025 default-basis embedded CO2e (1..30)"},
        {"name": "iso2", "type": "string", "description": "ISO 3166-1 alpha-2 country code"},
        {"name": "country", "type": "string", "description": "Exporting country name"},
        {"name": "sector", "type": "string", "description": "CBAM sector: steel, cement, aluminum, or fertilizers"},
        {"name": "top_cn_codes", "type": "string", "description": "Top CN codes by 2025 EU import tonnage share"},
        {"name": "eu_imports_2025_tonnes", "type": "integer", "description": "2025 EU-27 import volume in tonnes (Eurostat Comext)"},
        {"name": "eu_imports_2025_mt", "type": "number", "description": "2025 EU-27 import volume in million tonnes"},
        {"name": "embedded_emissions_default_mtco2e", "type": "number", "description": "2025 embedded CO2e on default-value basis (MtCO2e)"},
        {"name": "base_default_intensity_tco2e_per_t", "type": "number", "description": "Trade-weighted base default intensity before mark-up (tCO2e/t)"},
        {"name": "avg_ets_benchmark_tco2e_per_t", "type": "number", "description": "Trade-weighted EU ETS CBAM benchmark (tCO2e/t)"},
        {"name": "markup_2026_pct", "type": "number", "description": "2026 statutory default mark-up percentage"},
        {"name": "markup_2027_pct", "type": "number", "description": "2027 statutory default mark-up percentage"},
        {"name": "cbam_certificate_price_eur_tco2e", "type": "number", "description": "CBAM certificate price in EUR/tCO2e (EC Q3 2026: 82.32)"},
        {"name": "bill_default_2026_eur_t", "type": "number", "description": "2026 CBAM bill using default value with mark-up (EUR/t)"},
        {"name": "bill_verified_2026_eur_t", "type": "number", "description": "2026 CBAM bill at verified intensity equal to base default (EUR/t)"},
        {"name": "verification_dividend_2026_eur_t", "type": "number", "description": "2026 verification dividend removing mark-up (EUR/t)"},
        {"name": "bill_default_2027_eur_t", "type": "number", "description": "2027 CBAM bill using default value with mark-up (EUR/t)"},
        {"name": "bill_verified_2027_eur_t", "type": "number", "description": "2027 CBAM bill at verified intensity equal to base default (EUR/t)"},
        {"name": "verification_dividend_2027_eur_t", "type": "number", "description": "2027 verification dividend removing mark-up (EUR/t)"},
        {"name": "yoy_default_bill_increase_eur_t", "type": "number", "description": "2026-to-2027 increase in default-value CBAM bill (EUR/t)"},
        {"name": "yoy_dividend_jump_eur_t", "type": "number", "description": "2026-to-2027 jump in verification dividend (EUR/t)"},
        {"name": "reduction_10pct_saving_2027_eur_t", "type": "number", "description": "Additional 2027 CBAM saving from a 10% plant emissions reduction (EUR/t)"},
        {"name": "audit_payback_tonnes_at_25k_eur", "type": "integer", "description": "Export tonnes needed for 2027 verification dividend to pay back an illustrative EUR 25,000 audit"},
        {"name": "steel_capex_payback_years", "type": "number", "description": "Illustrative steel route-switch payback in years (SSAB Lulea EUR 1,800/t proxy); null where not applicable"},
        {"name": "policy_flag", "type": "string", "description": "Policy screening note (sanctioned, uk_ets_link_pending, or empty)"},
        {"name": "source_url", "type": "string", "description": "Primary regulatory and model provenance"},
    ]

    sched_fields = [
        {"name": "year", "type": "integer", "description": "CBAM compliance year (2026..2034)"},
        {"name": "ets_price_scenario", "type": "string", "description": "ETS price sensitivity scenario identifier"},
        {"name": "ets_price_eur_tco2e", "type": "number", "description": "Assumed EU ETS / CBAM certificate price (EUR/tCO2e)"},
        {"name": "fa_factor", "type": "number", "description": "Free-allocation factor under Directive (EU) 2023/959 Art. 10a(1a)"},
        {"name": "cbam_charge_factor", "type": "number", "description": "CBAM phase-in factor (1 - fa_factor)"},
        {"name": "heavy_industry_markup_pct", "type": "number", "description": "Default-value mark-up for steel, cement, aluminum, hydrogen (%)"},
        {"name": "fertilizer_markup_pct", "type": "number", "description": "Default-value mark-up for fertilizers (%)"},
        {"name": "steel_cn7208_default_bill_eur_t", "type": "number", "description": "BF-BOF hot-rolled steel coil (CN 7208) default bill (EUR/t)"},
        {"name": "steel_cn7208_verification_dividend_eur_t", "type": "number", "description": "BF-BOF hot-rolled steel coil (CN 7208) verification dividend (EUR/t)"},
        {"name": "aluminum_cn7601_default_bill_eur_t", "type": "number", "description": "Primary unwrought aluminum (CN 7601) default bill (EUR/t)"},
        {"name": "aluminum_cn7601_verification_dividend_eur_t", "type": "number", "description": "Primary unwrought aluminum (CN 7601) verification dividend (EUR/t)"},
        {"name": "cement_cn2523_default_bill_eur_t", "type": "number", "description": "Grey cement clinker (CN 2523100090) default bill (EUR/t)"},
        {"name": "cement_cn2523_verification_dividend_eur_t", "type": "number", "description": "Grey cement clinker (CN 2523100090) verification dividend (EUR/t)"},
        {"name": "ammonia_cn2814_default_bill_eur_t", "type": "number", "description": "Anhydrous ammonia (CN 28141000) default bill (EUR/t)"},
        {"name": "ammonia_cn2814_verification_dividend_eur_t", "type": "number", "description": "Anhydrous ammonia (CN 28141000) verification dividend (EUR/t)"},
        {"name": "regulation_ref", "type": "string", "description": "Primary EU regulatory citations"},
    ]

    scen_fields = [
        {"name": "scenario_id", "type": "string", "description": "Illustrative exporter archetype identifier (non-PII)"},
        {"name": "country", "type": "string", "description": "Exporting country"},
        {"name": "iso2", "type": "string", "description": "ISO 3166-1 alpha-2 country code"},
        {"name": "sector", "type": "string", "description": "CBAM sector"},
        {"name": "representative_cn_code", "type": "string", "description": "Representative CN code headings"},
        {"name": "annual_eu_export_tonnes", "type": "integer", "description": "Illustrative annual EU export shipment volume (tonnes)"},
        {"name": "buyer_count_in_corridor", "type": "integer", "description": "Number of EU buyers sharing verification funding in the corridor"},
        {"name": "base_default_intensity_tco2e_per_t", "type": "number", "description": "Country-sector trade-weighted base default intensity (tCO2e/t)"},
        {"name": "avg_ets_benchmark_tco2e_per_t", "type": "number", "description": "Country-sector trade-weighted EU ETS benchmark (tCO2e/t)"},
        {"name": "ets_price_eur_tco2e", "type": "number", "description": "CBAM certificate price (EUR/tCO2e)"},
        {"name": "markup_2027_pct", "type": "number", "description": "2027 statutory default mark-up (%)"},
        {"name": "annual_default_bill_2027_eur", "type": "number", "description": "Annual 2027 CBAM bill on default values (EUR)"},
        {"name": "annual_verified_bill_2027_eur", "type": "number", "description": "Annual 2027 CBAM bill with verified data at base default (EUR)"},
        {"name": "annual_verification_dividend_2027_eur", "type": "number", "description": "Annual 2027 verification dividend across the shipment (EUR)"},
        {"name": "accredited_audit_cost_eur", "type": "number", "description": "Illustrative annual accredited CBAM verification audit cost (EUR)"},
        {"name": "audit_payback_tonnes", "type": "integer", "description": "Tonnes required to recover the audit cost from the 2027 dividend"},
        {"name": "audit_payback_months", "type": "number", "description": "Months required to recover the audit cost at illustrative volume"},
        {"name": "annual_10pct_abatement_saving_2027_eur", "type": "number", "description": "Additional annual 2027 CBAM saving from a 10% plant intensity cut (EUR)"},
        {"name": "shared_funding_per_buyer_eur", "type": "number", "description": "Buyer-funded share of accredited audit cost per EU buyer (EUR)"},
        {"name": "net_year1_buyer_savings_per_buyer_eur", "type": "number", "description": "Net Year-1 CBAM savings per EU buyer after funding the audit (EUR)"},
        {"name": "notes", "type": "string", "description": "Archetype context and caveats"},
    ]

    write_table("cbam_2027_country_sector_dividend", div_rows, div_fields)
    write_table("cbam_markup_schedule_2026_2034", sched_rows, sched_fields)
    write_table("exporter_payback_scenarios", scen_rows, scen_fields)

    build_datapackage(
        [
            {
                "name": "cbam_2027_country_sector_dividend",
                "title": "CBAM 2027 Country-Sector Default Mark-up & Verification Dividend (Top 30 EU Import Routes)",
                "description": "2026 vs 2027 default-value and verified-actual CBAM bills, verification dividends, 10% abatement savings, and audit payback volumes for the 30 largest EU import routes.",
                "row_count": len(div_rows),
                "fields": div_fields,
            },
            {
                "name": "cbam_markup_schedule_2026_2034",
                "title": "CBAM Default Mark-up & Free-Allocation Phase-Out Schedule (2026-2034)",
                "description": "Annual free-allocation phase-out (fa_factor), default-value mark-ups (10%/20%/30% heavy industry; 1% fertilizers), and EU ETS price sensitivity across EUR 75, 82.32, 85, and 100/tCO2e.",
                "row_count": len(sched_rows),
                "fields": sched_fields,
            },
            {
                "name": "exporter_payback_scenarios",
                "title": "Illustrative Exporter Verification Payback & Shared Buyer Funding Scenarios",
                "description": "Non-PII export shipment archetypes across steel, aluminum, cement, and fertilizers showing audit payback periods and buyer-funded shared verification economics.",
                "row_count": len(scen_rows),
                "fields": scen_fields,
            },
        ]
    )

    print(
        f"Built tables: cbam_2027_country_sector_dividend ({len(div_rows)} rows), "
        f"cbam_markup_schedule_2026_2034 ({len(sched_rows)} rows), "
        f"exporter_payback_scenarios ({len(scen_rows)} rows)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
