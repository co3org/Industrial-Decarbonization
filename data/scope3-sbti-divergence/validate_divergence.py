"""Automated validator for data/scope3-sbti-divergence/.

Checks:
1. Exact CSV / JSON / Parquet parity (zero row, column, or rounding drift).
2. Row-level mathematical consistency in scope3_trajectory_snapshot.
3. Exact mathematical reconciliation of every row in sector_divergence_summary
   against scope3_trajectory_snapshot.
4. Frictionless datapackage.json metadata, schema, and row_count consistency.
5. SBTi bulk-redistribution exclusion (no bulk SBTi registry columns in tables).
6. Repository copy guardrails across every text file in data/scope3-sbti-divergence/.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent
TABLES = ("scope3_trajectory_snapshot", "sector_divergence_summary")

FORBIDDEN_SBTI_COLUMNS = {
    "sbti_id",
    "sbtiid",
    "sbti_near_term_status",
    "sbti_near_term_target_year",
    "sbti_net_zero_status",
    "sbti_net_zero_year",
    "has_flag_target",
}

TEXT_EXTENSIONS = {".md", ".py", ".json", ".csv", ".ipynb", ".txt", ".yml", ".yaml"}


def check_format_parity() -> list[str]:
    errors: list[str] = []
    for name in TABLES:
        csv_path = ROOT / "tables" / "csv" / f"{name}.csv"
        json_path = ROOT / "tables" / "json" / f"{name}.json"
        pq_path = ROOT / "tables" / "parquet" / f"{name}.parquet"

        for p in (csv_path, json_path, pq_path):
            if not p.exists():
                errors.append(f"Missing table file: {p}")
        if errors:
            continue

        csv_df = pd.read_csv(csv_path)
        json_rows = json.loads(json_path.read_text(encoding="utf-8"))
        json_df = pd.DataFrame(json_rows)
        pq_df = pd.read_parquet(pq_path)

        if list(csv_df.columns) != list(json_df.columns) or list(csv_df.columns) != list(pq_df.columns):
            errors.append(f"{name}: column mismatch across CSV/JSON/Parquet")
            continue

        if not (len(csv_df) == len(json_df) == len(pq_df)):
            errors.append(
                f"{name}: row count mismatch CSV={len(csv_df)} JSON={len(json_df)} Parquet={len(pq_df)}"
            )
            continue

        for col in csv_df.columns:
            if col.lower() in FORBIDDEN_SBTI_COLUMNS:
                errors.append(f"{name}: forbidden bulk SBTi column present: {col}")
            if pd.api.types.is_numeric_dtype(pq_df[col]):
                c_vals = csv_df[col].astype(float).tolist()
                j_vals = json_df[col].astype(float).tolist()
                p_vals = pq_df[col].astype(float).tolist()
                for idx, (cv, jv, pv) in enumerate(zip(c_vals, j_vals, p_vals)):
                    if not (math.isclose(cv, jv, rel_tol=1e-12, abs_tol=1e-9) and math.isclose(cv, pv, rel_tol=1e-12, abs_tol=1e-9)):
                        errors.append(f"{name}.{col}[{idx}]: numeric drift CSV={cv} JSON={jv} Parquet={pv}")
                        break
            else:
                c_vals = csv_df[col].fillna("").astype(str).tolist()
                j_vals = json_df[col].fillna("").astype(str).tolist()
                p_vals = pq_df[col].fillna("").astype(str).tolist()
                if c_vals != j_vals or c_vals != p_vals:
                    errors.append(f"{name}.{col}: string parity mismatch across CSV/JSON/Parquet")
    return errors


def check_snapshot_consistency() -> list[str]:
    errors: list[str] = []
    rows = json.loads((ROOT / "tables" / "json" / "scope3_trajectory_snapshot.json").read_text(encoding="utf-8"))
    if len(rows) < 500:
        errors.append(f"Expected >= 500 snapshot rows, got {len(rows)}")

    seen_slugs: set[str] = set()
    for idx, r in enumerate(rows):
        slug = r["slug"]
        if slug in seen_slugs:
            errors.append(f"Duplicate slug at row {idx}: {slug}")
        seen_slugs.add(slug)

        b_yr, l_yr = int(r["baseline_year"]), int(r["latest_year"])
        if l_yr <= b_yr:
            errors.append(f"{slug}: latest_year ({l_yr}) <= baseline_year ({b_yr})")

        b_s3, l_s3 = float(r["baseline_scope3_tco2e"]), float(r["latest_scope3_tco2e"])
        if b_s3 <= 0 or l_s3 <= 0:
            errors.append(f"{slug}: non-positive Scope 3 values ({b_s3}, {l_s3})")
            continue

        expected_delta = round(l_s3 - b_s3, 6)
        if not math.isclose(float(r["scope3_delta_tco2e"]), expected_delta, rel_tol=1e-9, abs_tol=1e-4):
            errors.append(f"{slug}: delta mismatch got {r['scope3_delta_tco2e']} expected {expected_delta}")

        expected_pct = round(((l_s3 - b_s3) / b_s3) * 100.0, 1)
        if not math.isclose(float(r["scope3_pct_change"]), expected_pct, abs_tol=1e-9):
            errors.append(f"{slug}: pct_change mismatch got {r['scope3_pct_change']} expected {expected_pct}")

        expected_traj = "rising" if expected_pct > 2.0 else ("falling" if expected_pct < -2.0 else "flat")
        if r["trajectory"] != expected_traj:
            errors.append(f"{slug}: trajectory mismatch got {r['trajectory']} expected {expected_traj}")

        if not str(r["source_url"]).startswith(("http://", "https://")):
            errors.append(f"{slug}: invalid source_url {r['source_url']!r}")
        if r["datahub_url"] != f"https://carbon3.net/data/companies/{slug}":
            errors.append(f"{slug}: unexpected datahub_url {r['datahub_url']!r}")
    return errors


def check_sector_reconciliation() -> list[str]:
    errors: list[str] = []
    snap = json.loads((ROOT / "tables" / "json" / "scope3_trajectory_snapshot.json").read_text(encoding="utf-8"))
    sec = json.loads((ROOT / "tables" / "json" / "sector_divergence_summary.json").read_text(encoding="utf-8"))

    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in snap:
        grouped.setdefault(r["sector"], []).append(r)

    if len(sec) != len(grouped):
        errors.append(f"Sector count mismatch: summary={len(sec)} vs snapshot={len(grouped)}")

    sec_by_name = {r["sector"]: r for r in sec}
    total_companies_sum = 0
    for sector, rows in grouped.items():
        if sector not in sec_by_name:
            errors.append(f"Sector missing from summary: {sector}")
            continue
        s = sec_by_name[sector]
        n = len(rows)
        total_companies_sum += n
        rising = sum(1 for r in rows if r["trajectory"] == "rising")
        flat = sum(1 for r in rows if r["trajectory"] == "flat")
        falling = sum(1 for r in rows if r["trajectory"] == "falling")
        med = round(float(statistics.median(float(r["scope3_pct_change"]) for r in rows)), 1)
        sum_base = round(sum(float(r["baseline_scope3_tco2e"]) for r in rows), 6)
        sum_last = round(sum(float(r["latest_scope3_tco2e"]) for r in rows), 6)
        sum_delta = round(sum_last - sum_base, 6)
        vol_pct = round((sum_delta / sum_base) * 100.0, 1)

        checks = [
            ("total_companies", s["total_companies"], n),
            ("rising_count", s["rising_count"], rising),
            ("flat_count", s["flat_count"], flat),
            ("falling_count", s["falling_count"], falling),
            ("rising_pct", s["rising_pct"], round(rising / n * 100.0, 1)),
            ("flat_pct", s["flat_pct"], round(flat / n * 100.0, 1)),
            ("falling_pct", s["falling_pct"], round(falling / n * 100.0, 1)),
            ("median_pct_change", s["median_pct_change"], med),
            ("total_baseline_scope3_tco2e", s["total_baseline_scope3_tco2e"], sum_base),
            ("total_latest_scope3_tco2e", s["total_latest_scope3_tco2e"], sum_last),
            ("total_delta_tco2e", s["total_delta_tco2e"], sum_delta),
            ("volume_weighted_pct_change", s["volume_weighted_pct_change"], vol_pct),
        ]
        for field, got, exp in checks:
            if not math.isclose(float(got), float(exp), rel_tol=1e-9, abs_tol=1e-4):
                errors.append(f"Sector {sector!r}.{field}: got {got}, expected {exp}")

    if total_companies_sum != len(snap):
        errors.append(f"Sum of sector total_companies ({total_companies_sum}) != snapshot rows ({len(snap)})")
    return errors


def check_datapackage() -> list[str]:
    errors: list[str] = []
    pkg = json.loads((ROOT / "datapackage.json").read_text(encoding="utf-8"))
    if pkg.get("version") != "0.1.0":
        errors.append(f"Unexpected datapackage version: {pkg.get('version')}")
    licenses = [lic.get("name") for lic in pkg.get("licenses", [])]
    if "CC-BY-4.0" not in licenses:
        errors.append(f"CC-BY-4.0 missing from datapackage licenses: {licenses}")

    resources = {r["name"]: r for r in pkg.get("resources", [])}
    for name in TABLES:
        if name not in resources:
            errors.append(f"Missing resource in datapackage.json: {name}")
            continue
        res = resources[name]
        df = pd.read_csv(ROOT / res["path"])
        if res.get("row_count") != len(df):
            errors.append(f"datapackage row_count for {name} is {res.get('row_count')}, actual {len(df)}")
        schema_cols = [f["name"] for f in res["schema"]["fields"]]
        if schema_cols != list(df.columns):
            errors.append(f"datapackage schema columns mismatch for {name}")
    return errors


def check_guardrails() -> list[str]:
    """Enforce zero em dashes, zero co-finance, zero blockchain/crypto/token, zero Carbon3 AMI/compliance/SBTi claims."""
    errors: list[str] = []
    banned_patterns = [
        ("co-finance", re.compile(r"co-?financ", re.IGNORECASE)),
        ("blockchain/crypto/token", re.compile(r"\b(blockchain|crypto|cryptocurrency|token|tokens|web3)\b", re.IGNORECASE)),
        (
            "carbon3-false-claim",
            re.compile(
                r"carbon3\s+(is|are|provides?|offers?)\s+(sbti[- ]validated|compliance|ami[- ]certified)",
                re.IGNORECASE,
            ),
        ),
    ]
    self_files = {"validate_divergence.py", "test_scope3_sbti_divergence.py"}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        if "__pycache__" in path.parts or ".pytest_cache" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "\u2014" in text:
            errors.append(f"{path.relative_to(ROOT)}: contains literal em dash (U+2014)")
        if path.name in self_files:
            continue
        for label, pat in banned_patterns:
            match = pat.search(text)
            if match:
                errors.append(f"{path.relative_to(ROOT)}: forbidden {label} term {match.group(0)!r}")
    return errors


def run_all_checks() -> list[str]:
    errors: list[str] = []
    errors.extend(check_format_parity())
    errors.extend(check_snapshot_consistency())
    errors.extend(check_sector_reconciliation())
    errors.extend(check_datapackage())
    errors.extend(check_guardrails())
    return errors


def main() -> int:
    errors = run_all_checks()
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors[:50]:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("ALL VALIDATION CHECKS PASSED (parity, snapshot consistency, sector reconciliation, datapackage, guardrails).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
