#!/usr/bin/env python3
"""Automated validator for the FuelEU Maritime Year 2 open dataset.

Verifies:
  1. CSV, JSON, and Apache Parquet exact parity (zero row, column, or rounding drift).
  2. datapackage.json manifest consistency (row counts, schemas, files present).
  3. Every regulatory table row against Regulation (EU) 2023/1805 Articles 2, 4, 5,
     20, 21, 23 and Annexes I, II, IV reference assertions.
  4. Corridor archetype rows match live calculate_fueleu.py computations to the cent.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from calculate_fueleu import (
    REFERENCE_2020_GHGIE,
    calculate_corridor_shared_funding,
    fuel_wtw_gco2eq_per_mj,
    target_ghgie,
    target_reduction_pct,
)

TABLES = [
    "fueleu_ghg_targets",
    "fueleu_annex2_default_factors",
    "fueleu_compliance_rules",
    "corridor_charterer_archetypes",
]


def _norm_val(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if pd.isna(v):
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    return str(v)


def check_format_parity() -> list[str]:
    errors: list[str] = []
    dp = json.loads((ROOT / "datapackage.json").read_text(encoding="utf-8"))
    dp_by_name = {r["name"]: r for r in dp["resources"]}

    for name in TABLES:
        csv_df = pd.read_csv(ROOT / "tables" / "csv" / f"{name}.csv", keep_default_na=True)
        parq_df = pd.read_parquet(ROOT / "tables" / "parquet" / f"{name}.parquet")
        json_rows = json.loads((ROOT / "tables" / "json" / f"{name}.json").read_text(encoding="utf-8"))
        json_df = pd.DataFrame(json_rows)

        if dp_by_name[name]["row_count"] != len(csv_df):
            errors.append(f"{name}: datapackage row_count mismatch")

        if list(csv_df.columns) != list(parq_df.columns) or list(csv_df.columns) != list(json_df.columns):
            errors.append(f"{name}: column mismatch across CSV/JSON/Parquet")
            continue

        if not (len(csv_df) == len(parq_df) == len(json_df)):
            errors.append(f"{name}: row count mismatch across CSV/JSON/Parquet")
            continue

        for i in range(len(csv_df)):
            for col in csv_df.columns:
                vc = _norm_val(csv_df.iloc[i][col])
                vp = _norm_val(parq_df.iloc[i][col])
                vj = _norm_val(json_df.iloc[i][col])
                if isinstance(vc, float) and isinstance(vp, float) and isinstance(vj, float):
                    if not (math.isclose(vc, vp, rel_tol=0.0, abs_tol=1e-9) and math.isclose(vc, vj, rel_tol=0.0, abs_tol=1e-9)):
                        errors.append(f"{name}[{i}].{col}: numeric drift csv={vc} parquet={vp} json={vj}")
                else:
                    # Handle empty string in CSV (read as NaN -> None) vs "" in JSON/Parquet
                    vals = [None if x == "" else x for x in (vc, vp, vj)]
                    if not (vals[0] == vals[1] == vals[2]):
                        errors.append(f"{name}[{i}].{col}: value drift csv={vc!r} parquet={vp!r} json={vj!r}")
    return errors


def check_ghg_targets() -> list[str]:
    errors: list[str] = []
    df = pd.read_parquet(ROOT / "tables" / "parquet" / "fueleu_ghg_targets.parquet")
    if len(df) != 26:
        errors.append(f"fueleu_ghg_targets: expected 26 rows (2025-2050), got {len(df)}")
    for _, r in df.iterrows():
        yr = int(r["year"])
        exp_pct = target_reduction_pct(yr)
        exp_tgt = target_ghgie(yr)
        if not math.isclose(float(r["reference_2020_gco2eq_per_mj"]), REFERENCE_2020_GHGIE, abs_tol=1e-9):
            errors.append(f"targets[{yr}]: wrong reference_2020_gco2eq_per_mj")
        if not math.isclose(float(r["reduction_pct"]), exp_pct, abs_tol=1e-9):
            errors.append(f"targets[{yr}]: reduction_pct {r['reduction_pct']} != {exp_pct}")
        if not math.isclose(float(r["target_gco2eq_per_mj"]), exp_tgt, abs_tol=1e-9):
            errors.append(f"targets[{yr}]: target {r['target_gco2eq_per_mj']} != {exp_tgt}")
        if bool(r["rfnbo_2x_reward_active"]) != (2025 <= yr <= 2033):
            errors.append(f"targets[{yr}]: rfnbo_2x_reward_active mismatch")
        if bool(r["rfnbo_2pct_subtarget_conditional"]) != (yr >= 2034):
            errors.append(f"targets[{yr}]: rfnbo_2pct_subtarget_conditional mismatch")
    return errors


def check_annex2_factors() -> list[str]:
    errors: list[str] = []
    df = pd.read_parquet(ROOT / "tables" / "parquet" / "fueleu_annex2_default_factors.parquet")
    if len(df) != 38:
        errors.append(f"fueleu_annex2_default_factors: expected 38 rows, got {len(df)}")

    # Spot-check key OJ L 234 Annex II fossil & RFNBO rows exactly
    expected_fossil = {
        "fossil_hfo": (0.0405, 13.5, 3.114, 0.00005, 0.00018, None),
        "fossil_lfo": (0.041, 13.2, 3.151, 0.00005, 0.00018, None),
        "fossil_mdo_mgo": (0.0427, 14.4, 3.206, 0.00005, 0.00018, None),
        "fossil_lng_otto_ms": (0.0491, 18.5, 2.750, 0.0, 0.00011, 3.1),
        "fossil_lng_otto_ss": (0.0491, 18.5, 2.750, 0.0, 0.00011, 1.7),
        "fossil_lng_diesel_ss": (0.0491, 18.5, 2.750, 0.0, 0.00011, 0.2),
        "fossil_lng_lbsi": (0.0491, 18.5, 2.750, 0.0, 0.00011, 2.6),
        "fossil_h2_fc": (0.12, 132.0, 0.0, 0.0, None, None),
        "fossil_methanol": (0.0199, 31.3, 1.375, None, None, None),
    }
    by_id = {r["pathway_id"]: r for _, r in df.iterrows()}
    for pid, (lcv, wtt, co2, ch4, n2o, slip) in expected_fossil.items():
        if pid not in by_id:
            errors.append(f"annex2 missing {pid}")
            continue
        r = by_id[pid]
        for col, exp in [
            ("lcv_mj_per_g", lcv),
            ("wtt_gco2eq_per_mj", wtt),
            ("cf_co2_g_per_g", co2),
            ("cf_ch4_g_per_g", ch4),
            ("cf_n2o_g_per_g", n2o),
            ("c_slip_pct", slip),
        ]:
            val = _norm_val(r[col])
            if exp is None:
                if val is not None:
                    errors.append(f"annex2[{pid}].{col}: expected None, got {val}")
            else:
                if val is None or not math.isclose(val, exp, abs_tol=1e-9):
                    errors.append(f"annex2[{pid}].{col}: {val} != {exp}")

    # Recompute TtW & WtW for every numeric row and verify zero drift
    for _, r in df.iterrows():
        if pd.notna(r["computed_ttw_gco2eq_per_mj"]):
            ch4 = 0.0 if pd.isna(r["cf_ch4_g_per_g"]) else float(r["cf_ch4_g_per_g"])
            n2o = 0.0 if pd.isna(r["cf_n2o_g_per_g"]) else float(r["cf_n2o_g_per_g"])
            slip = 0.0 if pd.isna(r["c_slip_pct"]) else float(r["c_slip_pct"])
            ttw, _ = fuel_wtw_gco2eq_per_mj(float(r["lcv_mj_per_g"]), 0.0, float(r["cf_co2_g_per_g"]), ch4, n2o, slip)
            if not math.isclose(float(r["computed_ttw_gco2eq_per_mj"]), round(ttw, 5), abs_tol=1e-9):
                errors.append(f"annex2[{r['pathway_id']}]: computed_ttw drift")
            if pd.notna(r["computed_wtw_gco2eq_per_mj"]):
                exp_wtw = round(float(r["wtt_gco2eq_per_mj"]) + ttw, 5)
                if not math.isclose(float(r["computed_wtw_gco2eq_per_mj"]), exp_wtw, abs_tol=1e-9):
                    errors.append(f"annex2[{r['pathway_id']}]: computed_wtw drift")
    return errors


def check_compliance_rules() -> list[str]:
    errors: list[str] = []
    df = pd.read_parquet(ROOT / "tables" / "parquet" / "fueleu_compliance_rules.parquet")
    by_id = {r["rule_id"]: float(r["numeric_value"]) for _, r in df.iterrows()}
    expected = {
        "scope_gt_threshold": 5000.0,
        "scope_intra_eu_and_berth_share": 1.0,
        "scope_extra_eu_and_outermost_share": 0.5,
        "ghgie_2020_reference": 91.16,
        "gwp100_co2": 1.0,
        "gwp100_ch4": 25.0,
        "gwp100_n2o": 298.0,
        "rfnbo_reward_factor": 2.0,
        "rfnbo_subtarget_2034_share": 0.02,
        "penalty_vlsfo_lcv_mj_per_t": 41000.0,
        "penalty_eur_per_t_vlsfo": 2400.0,
        "penalty_consecutive_step": 0.1,
        "penalty_ops_eur_per_kwh": 1.5,
        "borrowing_cap_pct_of_target": 0.02,
        "borrowing_repayment_multiplier": 1.1,
        "pooling_min_ships": 2.0,
    }
    for k, exp in expected.items():
        if k not in by_id or not math.isclose(by_id[k], exp, abs_tol=1e-9):
            errors.append(f"compliance_rules[{k}]: {by_id.get(k)} != {exp}")
    return errors


def check_corridor_archetypes() -> list[str]:
    errors: list[str] = []
    df = pd.read_parquet(ROOT / "tables" / "parquet" / "corridor_charterer_archetypes.parquet")
    for _, r in df.iterrows():
        n = int(r["charterer_count"])
        shares = [(f"Charterer {i + 1}", 1.0 / n) for i in range(n)]
        res = calculate_corridor_shared_funding(
            year=int(r["year"]),
            baseline_vlsfo_tonnes=float(r["baseline_vlsfo_tonnes"]),
            scope_factor=float(r["scope_factor"]),
            vlsfo_price_eur_per_t=float(r["vlsfo_price_eur_per_t"]),
            alt_fuel_name=str(r["alt_fuel_name"]),
            alt_fuel_lcv_mj_per_g=float(r["alt_fuel_lcv_mj_per_g"]),
            alt_fuel_wtw_gco2eq_per_mj=float(r["alt_fuel_wtw_gco2eq_per_mj"]),
            alt_fuel_price_eur_per_t=float(r["alt_fuel_price_eur_per_t"]),
            alt_fuel_is_rfnbo=(float(r["rfnbo_reward_factor"]) == 2.0),
            charterer_shares=shares,
        )
        for col in [
            "baseline_penalty_eur",
            "required_alt_energy_share_pct",
            "alt_fuel_tonnes_in_scope",
            "green_premium_eur",
            "net_savings_vs_penalty_eur",
            "physical_co2e_abated_tonnes",
        ]:
            if not math.isclose(float(r[col]), float(res[col]), abs_tol=0.01):
                errors.append(f"corridor[{r['archetype_id']}].{col}: {r[col]} != {res[col]}")
    return errors


def main() -> int:
    all_errors: list[str] = []
    for label, fn in [
        ("CSV/JSON/Parquet parity", check_format_parity),
        ("GHG targets (Art. 4(2) & Art. 5)", check_ghg_targets),
        ("Annex II default factors", check_annex2_factors),
        ("Compliance rules", check_compliance_rules),
        ("Corridor shared-funding archetypes", check_corridor_archetypes),
    ]:
        errs = fn()
        status = "PASS" if not errs else f"FAIL ({len(errs)} errors)"
        print(f"[{status}] {label}")
        all_errors.extend(errs)

    if all_errors:
        for e in all_errors:
            print("  ERROR:", e, file=sys.stderr)
        return 1
    print("All FuelEU Maritime dataset validations passed with zero drift.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
