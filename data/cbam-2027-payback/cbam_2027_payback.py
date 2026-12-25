#!/usr/bin/env python3
"""
EU CBAM 2027 Default Mark-up & Verification Dividend Calculator (Pure Stdlib).

Reproduces every row of tables/csv/cbam_2027_country_sector_dividend.csv and
provides a CLI + importable API for computing 2026 vs 2027 CBAM default-value
bills, verified-actual bills, verification dividends, and audit payback volumes
from Reg (EU) 2026/1740, Reg (EU) 2025/2620, Directive (EU) 2023/959, and the
companion ../cbam/ dataset.

Primary sources:
- Implementing Regulation (EU) 2026/1740 (default values and 10%/20%/30% mark-ups):
  https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1740
- Implementing Regulation (EU) 2025/2620 (CBAM benchmarks):
  https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R2620
- Directive (EU) 2023/959 Art. 10a(1a) (free allocation phase-out schedule):
  https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023L0959
- Interactive payback map and methodology:
  https://carbon3.net/policy/cbam-payback-map
- Free public company emissions API:
  https://carbon3.net/data/api
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional

PACKAGE_DIR = Path(__file__).resolve().parent
COMPANION_CBAM_DIR = PACKAGE_DIR.parent / "cbam" / "data" / "csv"

# European Commission Q3 2026 published CBAM certificate price (EUR/tCO2e)
DEFAULT_CBAM_PRICE_EUR = 82.32

# Free allocation phase-out factor (fa_factor), Directive (EU) 2023/959 Art. 10a(1a)
FA_FACTOR_BY_YEAR: Dict[int, float] = {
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

# Default-value mark-up schedule, Implementing Regulation (EU) 2026/1740
HEAVY_MARKUP_PCT_BY_YEAR: Dict[int, float] = {
    2026: 10.0,
    2027: 20.0,
    2028: 30.0,
    2029: 30.0,
    2030: 30.0,
    2031: 30.0,
    2032: 30.0,
    2033: 30.0,
    2034: 30.0,
}
FERTILIZER_MARKUP_PCT = 1.0


@dataclass(frozen=True)
class PaybackCalculation:
    year: int
    sector: str
    tonnes: float
    ets_price_eur_tco2e: float
    base_default_intensity_tco2e_per_t: float
    actual_verified_intensity_tco2e_per_t: float
    ets_benchmark_tco2e_per_t: float
    fa_factor: float
    markup_pct: float
    effective_default_intensity_tco2e_per_t: float
    bill_default_eur_t: float
    bill_verified_eur_t: float
    verification_dividend_eur_t: float
    total_default_bill_eur: float
    total_verified_bill_eur: float
    total_verification_dividend_eur: float
    audit_cost_eur: float
    audit_payback_tonnes: Optional[int]
    audit_payback_months: Optional[float]


def get_fa_factor(year: int) -> float:
    """Return statutory CBAM free-allocation factor for 2026-2034."""
    if year not in FA_FACTOR_BY_YEAR:
        raise ValueError(f"Unsupported CBAM year {year}. Expected 2026..2034.")
    return FA_FACTOR_BY_YEAR[year]


def get_markup_pct(sector: str, year: int) -> float:
    """Return statutory default-value mark-up percentage for a sector and year."""
    if year not in HEAVY_MARKUP_PCT_BY_YEAR:
        raise ValueError(f"Unsupported CBAM year {year}. Expected 2026..2034.")
    norm = sector.strip().lower()
    if norm in ("fertilizer", "fertilizers", "fertiliser", "fertilisers"):
        return FERTILIZER_MARKUP_PCT
    return HEAVY_MARKUP_PCT_BY_YEAR[year]


def compute_cbam_bill_eur_t(
    intensity_tco2e_per_t: float,
    benchmark_tco2e_per_t: float,
    fa_factor: float,
    ets_price_eur_tco2e: float,
    carbon_price_paid_origin_eur_tco2e: float = 0.0,
) -> float:
    """Compute net CBAM certificate cost per tonne of product (EUR/t)."""
    chargeable_tco2e = max(0.0, intensity_tco2e_per_t - benchmark_tco2e_per_t * fa_factor)
    effective_price = max(0.0, ets_price_eur_tco2e - carbon_price_paid_origin_eur_tco2e)
    return round(chargeable_tco2e * effective_price, 2)


def calculate_verification_dividend(
    base_default_intensity_tco2e_per_t: float,
    ets_benchmark_tco2e_per_t: float,
    sector: str = "steel",
    year: int = 2027,
    tonnes: float = 10_000.0,
    ets_price_eur_tco2e: float = DEFAULT_CBAM_PRICE_EUR,
    actual_verified_intensity_tco2e_per_t: Optional[float] = None,
    audit_cost_eur: float = 25_000.0,
    carbon_price_paid_origin_eur_tco2e: float = 0.0,
) -> PaybackCalculation:
    """
    Calculate CBAM default-value bill, verified-actual bill, verification dividend,
    and accredited audit payback volume and months.

    When actual_verified_intensity_tco2e_per_t is omitted, it defaults to
    base_default_intensity_tco2e_per_t (isolating the pure mark-up removal dividend).
    """
    fa = get_fa_factor(year)
    markup_pct = get_markup_pct(sector, year)
    eff_default = round(base_default_intensity_tco2e_per_t * (1.0 + markup_pct / 100.0), 4)
    actual_intensity = (
        base_default_intensity_tco2e_per_t
        if actual_verified_intensity_tco2e_per_t is None
        else actual_verified_intensity_tco2e_per_t
    )

    bill_def_t = compute_cbam_bill_eur_t(
        eff_default, ets_benchmark_tco2e_per_t, fa, ets_price_eur_tco2e, carbon_price_paid_origin_eur_tco2e
    )
    bill_ver_t = compute_cbam_bill_eur_t(
        actual_intensity, ets_benchmark_tco2e_per_t, fa, ets_price_eur_tco2e, carbon_price_paid_origin_eur_tco2e
    )
    dividend_t = round(bill_def_t - bill_ver_t, 2)

    total_def = round(bill_def_t * tonnes, 2)
    total_ver = round(bill_ver_t * tonnes, 2)
    total_div = round(dividend_t * tonnes, 2)

    if dividend_t > 0:
        payback_tonnes: Optional[int] = math.ceil(audit_cost_eur / dividend_t)
        payback_months: Optional[float] = round((audit_cost_eur / total_div) * 12.0, 2) if total_div > 0 else None
    else:
        payback_tonnes = None
        payback_months = None

    return PaybackCalculation(
        year=year,
        sector=sector,
        tonnes=tonnes,
        ets_price_eur_tco2e=ets_price_eur_tco2e,
        base_default_intensity_tco2e_per_t=round(base_default_intensity_tco2e_per_t, 4),
        actual_verified_intensity_tco2e_per_t=round(actual_intensity, 4),
        ets_benchmark_tco2e_per_t=round(ets_benchmark_tco2e_per_t, 4),
        fa_factor=fa,
        markup_pct=markup_pct,
        effective_default_intensity_tco2e_per_t=eff_default,
        bill_default_eur_t=bill_def_t,
        bill_verified_eur_t=bill_ver_t,
        verification_dividend_eur_t=dividend_t,
        total_default_bill_eur=total_def,
        total_verified_bill_eur=total_ver,
        total_verification_dividend_eur=total_div,
        audit_cost_eur=audit_cost_eur,
        audit_payback_tonnes=payback_tonnes,
        audit_payback_months=payback_months,
    )


def load_companion_cn_default(cn_code: str, cbam_csv_dir: Path = COMPANION_CBAM_DIR) -> Dict[str, str]:
    """Look up a CN code in ../cbam/data/csv/cbam_default_values_and_markups.csv."""
    norm = cn_code.replace(" ", "").strip()
    path = cbam_csv_dir / "cbam_default_values_and_markups.csv"
    with path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["cn_code"].replace(" ", "").strip() == norm:
                return row
    raise KeyError(f"CN code {cn_code!r} not found in {path}")


def load_companion_benchmark(cn_code_group: str, year: int = 2027, cbam_csv_dir: Path = COMPANION_CBAM_DIR) -> float:
    """Look up an EU ETS benchmark in ../cbam/data/csv/cbam_benchmarks_and_phaseout.csv."""
    path = cbam_csv_dir / "cbam_benchmarks_and_phaseout.csv"
    with path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["cn_code_group"].strip() == cn_code_group.strip() and int(row["year"]) == year:
                return float(row["eu_ets_benchmark_tco2e_per_t"])
    raise KeyError(f"Benchmark for {cn_code_group!r} year {year} not found in {path}")


def load_country_sector_routes(
    csv_path: Optional[Path] = None,
) -> List[Dict[str, str]]:
    """Load the 30 country-sector dividend rows from tables/csv/."""
    target = csv_path or (PACKAGE_DIR / "tables" / "csv" / "cbam_2027_country_sector_dividend.csv")
    with target.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def find_route(country: str, sector: str, csv_path: Optional[Path] = None) -> Dict[str, str]:
    """Find a route by country name or ISO2 code and sector."""
    c_norm = country.strip().lower()
    s_norm = sector.strip().lower()
    alias = {"turkiye": "türkiye", "turkey": "türkiye", "uk": "united kingdom", "us": "united states", "usa": "united states"}
    c_norm = alias.get(c_norm, c_norm)
    s_alias = {"aluminium": "aluminum", "iron-steel": "steel", "fertilisers": "fertilizers", "fertiliser": "fertilizers", "fertilizer": "fertilizers"}
    s_norm = s_alias.get(s_norm, s_norm)
    for row in load_country_sector_routes(csv_path):
        if (row["country"].lower() == c_norm or row["iso2"].lower() == c_norm) and row["sector"].lower() == s_norm:
            return row
    raise KeyError(f"Route ({country!r}, {sector!r}) not found in cbam_2027_country_sector_dividend.csv")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute EU CBAM 2026/2027 default-value mark-up and verification dividend."
    )
    parser.add_argument("--country", help="Country name or ISO2 code (e.g. China, IN, TR, UK)")
    parser.add_argument("--sector", default="steel", help="CBAM sector: steel, cement, aluminum, fertilizers")
    parser.add_argument("--cn-code", help="Optional CN code from ../cbam/data/csv/cbam_default_values_and_markups.csv (e.g. 7208, 7601, 2523100090, 28141000)")
    parser.add_argument("--benchmark-group", help="Optional cn_code_group from ../cbam/data/csv/cbam_benchmarks_and_phaseout.csv")
    parser.add_argument("--base-default", type=float, help="Custom base default intensity (tCO2e/t) before mark-up")
    parser.add_argument("--benchmark", type=float, help="Custom EU ETS benchmark (tCO2e/t)")
    parser.add_argument("--actual-intensity", type=float, default=None, help="Verified plant intensity (tCO2e/t); defaults to base default")
    parser.add_argument("--year", type=int, default=2027, help="CBAM year (2026..2034, default 2027)")
    parser.add_argument("--tonnes", type=float, default=10_000.0, help="Annual EU export volume in tonnes (default 10000)")
    parser.add_argument("--ets-price", type=float, default=DEFAULT_CBAM_PRICE_EUR, help=f"CBAM certificate price EUR/tCO2e (default {DEFAULT_CBAM_PRICE_EUR})")
    parser.add_argument("--audit-cost", type=float, default=25_000.0, help="Illustrative accredited verification audit cost in EUR (default 25000)")
    parser.add_argument("--origin-carbon-price", type=float, default=0.0, help="Carbon price effectively paid in origin country (EUR/tCO2e)")
    parser.add_argument("--json", action="store_true", help="Output result as JSON")
    args = parser.parse_args(argv)

    sector = args.sector
    base_default = args.base_default
    benchmark = args.benchmark

    if args.cn_code:
        cn_row = load_companion_cn_default(args.cn_code)
        m2026 = float(cn_row["markup_pct"])
        base_default = float(cn_row["effective_default_tco2e_t"]) / (1.0 + m2026 / 100.0)
        if m2026 == 1.0:
            sector = "fertilizers"
        if args.benchmark_group:
            benchmark = load_companion_benchmark(args.benchmark_group, args.year)
        elif benchmark is None:
            raise SystemExit("When using --cn-code, pass --benchmark-group or --benchmark.")
    elif args.country:
        route = find_route(args.country, args.sector)
        sector = route["sector"]
        base_default = float(route["base_default_intensity_tco2e_per_t"])
        benchmark = float(route["avg_ets_benchmark_tco2e_per_t"])
    elif base_default is None or benchmark is None:
        raise SystemExit("Provide --country (and --sector), --cn-code, or both --base-default and --benchmark.")

    res = calculate_verification_dividend(
        base_default_intensity_tco2e_per_t=base_default,
        ets_benchmark_tco2e_per_t=benchmark,
        sector=sector,
        year=args.year,
        tonnes=args.tonnes,
        ets_price_eur_tco2e=args.ets_price,
        actual_verified_intensity_tco2e_per_t=args.actual_intensity,
        audit_cost_eur=args.audit_cost,
        carbon_price_paid_origin_eur_tco2e=args.origin_carbon_price,
    )
    if args.json:
        print(json.dumps(asdict(res), indent=2))
    else:
        print(f"CBAM {res.year} Verification Dividend ({res.sector}, {res.tonnes:,.0f} t, EUR {res.ets_price_eur_tco2e:.2f}/tCO2e)")
        print(f"  Base default: {res.base_default_intensity_tco2e_per_t:.4f} tCO2e/t | Mark-up: +{res.markup_pct:.1f}% -> {res.effective_default_intensity_tco2e_per_t:.4f} tCO2e/t")
        print(f"  Benchmark: {res.ets_benchmark_tco2e_per_t:.4f} tCO2e/t | FA factor: {res.fa_factor:.3f}")
        print(f"  Default bill: EUR {res.bill_default_eur_t:,.2f}/t (EUR {res.total_default_bill_eur:,.2f} total)")
        print(f"  Verified bill: EUR {res.bill_verified_eur_t:,.2f}/t (EUR {res.total_verified_bill_eur:,.2f} total)")
        print(f"  Verification dividend: EUR {res.verification_dividend_eur_t:,.2f}/t (EUR {res.total_verification_dividend_eur:,.2f} total)")
        if res.audit_payback_tonnes is not None:
            print(f"  Audit payback (EUR {res.audit_cost_eur:,.0f}): {res.audit_payback_tonnes:,} t ({res.audit_payback_months:.2f} months at this volume)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
