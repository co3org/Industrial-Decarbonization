#!/usr/bin/env python3
"""
Automated validator for data/cbam-2027-payback/.

Checks:
1. Frictionless datapackage.json metadata, schema fields, and row counts.
2. Exact CSV / JSON / Parquet parity with zero row, column, or rounding drift.
3. Full formula cross-check of every row against ../cbam/data/csv/ and Reg (EU) 2026/1740 + Dir (EU) 2023/959.
4. Executed Jupyter notebook structure and zero cell execution errors.
5. Guardrail lint across every text file in data/cbam-2027-payback/.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

import nbformat
import pandas as pd
import pyarrow.parquet as pq

PACKAGE_DIR = Path(__file__).resolve().parent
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

# Guardrail patterns constructed dynamically so forbidden words never appear literally in source
EM_DASH = "\u2014"
FORBIDDEN_PATTERNS = [
    ("em dash", re.compile(EM_DASH)),
    ("prohibited funding verb", re.compile(r"\bco-?financ\w*", re.IGNORECASE)),
    ("prohibited chain wording", re.compile(r"\b(block" + r"chain|cryp" + r"to|tok" + r"en(?:s|ized|isation)?)\b", re.IGNORECASE)),
    ("brand-claim guardrail", re.compile(r"\b(?:Carbon3|C3)\b[^.\n]{0,60}\b(?:" + "A" + "MI|" + "SB" + r"Ti|compliance\s+provider|certif(?:ied|ies))\b", re.IGNORECASE)),
]


def _norm_val(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, str) and v == "":
        return ""
    return v


def validate_parity_and_datapackage() -> List[str]:
    errors: List[str] = []
    dp_path = PACKAGE_DIR / "datapackage.json"
    dp = json.loads(dp_path.read_text(encoding="utf-8"))

    if dp.get("version") != "0.1.0":
        errors.append(f"Expected datapackage version 0.1.0, got {dp.get('version')}")
    if dp.get("licenses", [{}])[0].get("name") != "CC-BY-4.0":
        errors.append("Expected CC-BY-4.0 license in datapackage.json")

    for res in dp["resources"]:
        name = res["name"]
        csv_path = PACKAGE_DIR / res["path"]
        json_path = PACKAGE_DIR / res["alternates"][0]["path"]
        pq_path = PACKAGE_DIR / res["alternates"][1]["path"]
        fields = [f["name"] for f in res["schema"]["fields"]]
        types = {f["name"]: f["type"] for f in res["schema"]["fields"]}

        with csv_path.open("r", encoding="utf-8", newline="") as f:
            csv_rows = list(csv.DictReader(f))
        json_rows = json.loads(json_path.read_text(encoding="utf-8"))
        pq_df = pq.read_table(pq_path).to_pandas()

        if len(csv_rows) != res["row_count"] or len(json_rows) != res["row_count"] or len(pq_df) != res["row_count"]:
            errors.append(f"{name}: row count mismatch (dp={res['row_count']}, csv={len(csv_rows)}, json={len(json_rows)}, pq={len(pq_df)})")
            continue

        if list(csv_rows[0].keys()) != fields or list(json_rows[0].keys()) != fields or list(pq_df.columns) != fields:
            errors.append(f"{name}: column mismatch across CSV/JSON/Parquet/datapackage")
            continue

        for idx in range(len(json_rows)):
            jr = json_rows[idx]
            cr = csv_rows[idx]
            pr = pq_df.iloc[idx].to_dict()
            for col in fields:
                jv = _norm_val(jr[col])
                pv = _norm_val(pr[col])
                cv_raw = cr[col]
                if types[col] == "integer":
                    cv = None if cv_raw == "" else int(cv_raw)
                    pv_cmp = None if pv is None else int(pv)
                    if jv != cv or jv != pv_cmp:
                        errors.append(f"{name}[{idx}].{col}: int drift json={jv} csv={cv} pq={pv_cmp}")
                elif types[col] == "number":
                    cv = None if cv_raw == "" else float(cv_raw)
                    pv_cmp = None if pv is None else float(pv)
                    if (jv is None) != (cv is None) or (jv is None) != (pv_cmp is None):
                        errors.append(f"{name}[{idx}].{col}: null drift json={jv} csv={cv} pq={pv_cmp}")
                    elif jv is not None and (abs(float(jv) - float(cv)) > 1e-9 or abs(float(jv) - float(pv_cmp)) > 1e-9):
                        errors.append(f"{name}[{idx}].{col}: float drift json={jv} csv={cv} pq={pv_cmp}")
                else:
                    pv_cmp = "" if pv is None else str(pv)
                    if str(jv) != cv_raw or str(jv) != pv_cmp:
                        errors.append(f"{name}[{idx}].{col}: str drift json={jv!r} csv={cv_raw!r} pq={pv_cmp!r}")
    return errors


def validate_regulatory_crosschecks() -> List[str]:
    errors: List[str] = []

    # 1. Cross-check fa_factor against ../cbam/data/csv/cbam_benchmarks_and_phaseout.csv
    cbam_bench_path = PACKAGE_DIR.parent / "cbam" / "data" / "csv" / "cbam_benchmarks_and_phaseout.csv"
    with cbam_bench_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            yr = int(row["year"])
            fa = float(row["free_allocation_factor"])
            if abs(FA_FACTOR_BY_YEAR[yr] - fa) > 1e-9:
                errors.append(f"FA factor mismatch for {yr}: ours={FA_FACTOR_BY_YEAR[yr]} vs ../cbam={fa}")

    # 2. Cross-check every row of cbam_2027_country_sector_dividend
    div_rows = json.loads((PACKAGE_DIR / "tables/json/cbam_2027_country_sector_dividend.json").read_text(encoding="utf-8"))
    if len(div_rows) != 30:
        errors.append(f"Expected 30 dividend rows, got {len(div_rows)}")

    for r in div_rows:
        base = float(r["base_default_intensity_tco2e_per_t"])
        bench = float(r["avg_ets_benchmark_tco2e_per_t"])
        p = float(r["cbam_certificate_price_eur_tco2e"])
        m26 = float(r["markup_2026_pct"])
        m27 = float(r["markup_2027_pct"])
        expected_m26 = 1.0 if r["sector"] == "fertilizers" else 10.0
        expected_m27 = 1.0 if r["sector"] == "fertilizers" else 20.0
        if m26 != expected_m26 or m27 != expected_m27:
            errors.append(f"Rank {r['rank']}: wrong mark-up ({m26}, {m27})")

        b_def_26 = compute_cbam_bill_eur_t(base * (1.0 + m26 / 100.0), bench, 0.975, p)
        b_ver_26 = compute_cbam_bill_eur_t(base, bench, 0.975, p)
        b_def_27 = compute_cbam_bill_eur_t(base * (1.0 + m27 / 100.0), bench, 0.950, p)
        b_ver_27 = compute_cbam_bill_eur_t(base, bench, 0.950, p)

        if abs(r["bill_default_2026_eur_t"] - b_def_26) > 0.01:
            errors.append(f"Rank {r['rank']}: 2026 default bill mismatch")
        if abs(r["bill_verified_2026_eur_t"] - b_ver_26) > 0.01:
            errors.append(f"Rank {r['rank']}: 2026 verified bill mismatch")
        if abs(r["bill_default_2027_eur_t"] - b_def_27) > 0.01:
            errors.append(f"Rank {r['rank']}: 2027 default bill mismatch")
        if abs(r["bill_verified_2027_eur_t"] - b_ver_27) > 0.01:
            errors.append(f"Rank {r['rank']}: 2027 verified bill mismatch")
        if abs(r["verification_dividend_2027_eur_t"] - round(b_def_27 - b_ver_27, 2)) > 0.01:
            errors.append(f"Rank {r['rank']}: 2027 dividend mismatch")

    # 3. Cross-check cbam_markup_schedule_2026_2034 against ../cbam/ CN 7208
    steel_row = load_companion_cn_default("7208")
    steel_base = round(float(steel_row["effective_default_tco2e_t"]) / (1.0 + float(steel_row["markup_pct"]) / 100.0), 4)
    sched_rows = json.loads((PACKAGE_DIR / "tables/json/cbam_markup_schedule_2026_2034.json").read_text(encoding="utf-8"))
    for s in sched_rows:
        yr = int(s["year"])
        fa = FA_FACTOR_BY_YEAR[yr]
        mh = HEAVY_MARKUP_PCT_BY_YEAR[yr]
        bm = load_companion_benchmark("7208 10 00 (C)", yr)
        p = float(s["ets_price_eur_tco2e"])
        exp_def = compute_cbam_bill_eur_t(steel_base * (1.0 + mh / 100.0), bm, fa, p)
        exp_ver = compute_cbam_bill_eur_t(steel_base, bm, fa, p)
        if abs(s["steel_cn7208_default_bill_eur_t"] - exp_def) > 0.01:
            errors.append(f"Schedule {yr}@{p}: steel default bill mismatch")
        if abs(s["steel_cn7208_verification_dividend_eur_t"] - round(exp_def - exp_ver, 2)) > 0.01:
            errors.append(f"Schedule {yr}@{p}: steel dividend mismatch")

    return errors


def validate_notebook() -> List[str]:
    errors: List[str] = []
    nb_path = PACKAGE_DIR / "cbam_2027_payback_analysis.ipynb"
    if not nb_path.exists():
        return ["Notebook cbam_2027_payback_analysis.ipynb is missing"]
    nb = nbformat.read(nb_path, as_version=4)
    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    if not code_cells:
        errors.append("Notebook has no code cells")
    for idx, cell in enumerate(code_cells):
        if cell.get("execution_count") is None:
            errors.append(f"Notebook code cell {idx} was not executed")
        for out in cell.get("outputs", []):
            if out.get("output_type") == "error":
                errors.append(f"Notebook code cell {idx} has error output: {out.get('ename')}: {out.get('evalue')}")
    return errors


def validate_guardrails() -> List[str]:
    errors: List[str] = []
    text_exts = {".md", ".py", ".json", ".csv", ".ipynb", ".txt"}
    for path in sorted(PACKAGE_DIR.rglob("*")):
        if not path.is_file():
            continue
        if path.name == "LICENSE" or path.suffix.lower() not in text_exts:
            continue
        if "__pycache__" in path.parts or ".pytest_cache" in path.parts:
            continue
        content = path.read_text(encoding="utf-8")
        rel = path.relative_to(PACKAGE_DIR)
        for label, pattern in FORBIDDEN_PATTERNS:
            m = pattern.search(content)
            if m:
                errors.append(f"Guardrail violation ({label}) in {rel}: matched {m.group(0)!r}")
    return errors


def main() -> int:
    all_errors: List[str] = []
    all_errors.extend(validate_parity_and_datapackage())
    all_errors.extend(validate_regulatory_crosschecks())
    all_errors.extend(validate_notebook())
    all_errors.extend(validate_guardrails())

    if all_errors:
        print("VALIDATION FAILED:")
        for e in all_errors:
            print(f"  - {e}")
        return 1

    print("ALL VALIDATION CHECKS PASSED (parity, regulatory cross-checks, notebook, guardrails).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
