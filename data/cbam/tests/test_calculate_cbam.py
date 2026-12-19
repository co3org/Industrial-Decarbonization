"""Verification suite for EU CBAM Year 2 open dataset and reference calculator."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from calculate_cbam import CBAM_FACTOR, CSCF, EXEMPT_ORIGINS, calculate_cbam, cbam_markup, quarterly_holding_eur

CTO_V2_VECTORS = json.loads((ROOT / "tests" / "cto_v2_vectors.json").read_text(encoding="utf-8"))
TABLES = [
    "eu_ets_weekly_prices",
    "cbam_benchmarks_and_phaseout",
    "cbam_default_values_and_markups",
    "supplier_concentration_archetypes",
]


def excel_formula_eval(
    b2_tonnes: float,
    b3_see: float,
    b4_markup: float,
    b5_benchmark: float,
    b6_fa: float,
    b7_cscf: float,
    b8_price: float,
    b9_origin_price: float,
    origin: str | None = None,
) -> dict[str, float]:
    """Direct 1:1 translation of the Excel / Google Sheets formulas in README.md."""
    if origin and origin.strip().lower() in EXEMPT_ORIGINS:
        return {"effective_see": 0.0, "fad_per_t": 0.0, "certificates": 0.0, "cost_eur": 0.0, "quarterly_holding_eur": 0.0}
    b11 = round(b3_see * (1.0 + max(0.0, b4_markup)), 4)
    b12 = b6_fa * b7_cscf * max(0.0, b5_benchmark)
    b13 = max(0.0, b3_see * (1.0 + max(0.0, b4_markup)) - b12)
    b14 = max(0.0, b3_see - b12)
    b15 = max(0.0, b13 - b14)
    b16 = round(max(0.0, b2_tonnes) * b13, 4)
    b17 = round(max(0.0, b2_tonnes) * (b14 * max(0.0, b8_price - max(0.0, b9_origin_price)) + b15 * b8_price), 2)
    b18 = round(0.5 * (b17 / 4.0), 2)
    return {
        "effective_see": b11,
        "fad_per_t": round(b12, 4),
        "certificates": b16,
        "cost_eur": b17,
        "quarterly_holding_eur": b18,
    }


@pytest.mark.parametrize("gv", CTO_V2_VECTORS, ids=[v["id"] for v in CTO_V2_VECTORS])
def test_calculate_cbam_matches_cto_v2_vectors(gv: dict) -> None:
    inp = gv["input"]
    exp = gv["expected"]
    use_ver = inp["verified_status"]
    see_in = inp["verified_see"] if use_ver else inp["default_intensity"]
    mk = 0.0 if use_ver else cbam_markup(inp["sector"], inp["year"])
    res = calculate_cbam(
        tonnes=inp["tonnes"],
        see_tco2e_per_t=see_in,
        benchmark_tco2e_per_t=inp["benchmark_tco2e_per_t"],
        year=inp["year"],
        cbam_price_eur=inp["ets_price_eur"],
        origin_carbon_price_eur=inp["origin_carbon_price_eur"],
        markup_rate=mk,
        origin=inp["origin"],
    )
    assert res["cost_eur"] == pytest.approx(float(exp["bill_eur"]), abs=1e-6)
    assert res["certificates"] == pytest.approx(float(exp["certificates"]), abs=1e-4)
    assert res["effective_see"] == pytest.approx(float(exp["see_effective"]), abs=1e-4)

    # Also verify 2027 quarterly holding lockup (50% of quarterly 2027 bill, Reg 2025/2083 Art. 22(2))
    mk_2027 = 0.0 if use_ver else cbam_markup(inp["sector"], 2027)
    res_2027 = calculate_cbam(
        tonnes=inp["tonnes"],
        see_tco2e_per_t=see_in,
        benchmark_tco2e_per_t=inp["benchmark_tco2e_per_t"],
        year=2027,
        cbam_price_eur=inp["ets_price_eur"],
        origin_carbon_price_eur=inp["origin_carbon_price_eur"],
        markup_rate=mk_2027,
        origin=inp["origin"],
    )
    # Note: for V05 (stainless 2030), benchmark in 2027 is 1.189 vs 1.151 in 2030; check when year <= 2027
    if inp["year"] <= 2027:
        assert quarterly_holding_eur(res_2027["cost_eur"]) == pytest.approx(float(exp["quarterly_holding_lockup_2027_eur"]), abs=0.011)


@pytest.mark.parametrize("gv", CTO_V2_VECTORS, ids=[v["id"] for v in CTO_V2_VECTORS])
def test_excel_formulas_match_cto_v2_vectors_to_the_cent(gv: dict) -> None:
    inp = gv["input"]
    exp = gv["expected"]
    use_ver = inp["verified_status"]
    see_in = inp["verified_see"] if use_ver else inp["default_intensity"]
    mk = 0.0 if use_ver else cbam_markup(inp["sector"], inp["year"])
    excel_res = excel_formula_eval(
        b2_tonnes=inp["tonnes"],
        b3_see=see_in,
        b4_markup=mk,
        b5_benchmark=inp["benchmark_tco2e_per_t"],
        b6_fa=CBAM_FACTOR.get(inp["year"], 0.0),
        b7_cscf=CSCF,
        b8_price=inp["ets_price_eur"],
        b9_origin_price=inp["origin_carbon_price_eur"],
        origin=inp["origin"],
    )
    assert excel_res["cost_eur"] == pytest.approx(float(exp["bill_eur"]), abs=1e-6)
    assert excel_res["certificates"] == pytest.approx(float(exp["certificates"]), abs=1e-4)


def test_markup_schedule_matches_reg_2026_1740() -> None:
    assert cbam_markup("iron-steel", 2026) == 0.10
    assert cbam_markup("cement", 2027) == 0.20
    assert cbam_markup("aluminium", 2028) == 0.30
    assert cbam_markup("hydrogen", 2030) == 0.30
    assert cbam_markup("fertilisers", 2026) == 0.01
    assert cbam_markup("Fertilisers", 2029) == 0.01
    assert cbam_markup("fertilizers", 2028) == 0.01


@pytest.mark.parametrize("table", TABLES)
def test_csv_json_parquet_parity(table: str) -> None:
    df_csv = pd.read_csv(ROOT / "data" / "csv" / f"{table}.csv", dtype={"cn_code": str} if "default" in table else None)
    df_json = pd.DataFrame(json.loads((ROOT / "data" / "json" / f"{table}.json").read_text(encoding="utf-8")))
    df_pq = pd.read_parquet(ROOT / "data" / "parquet" / f"{table}.parquet")

    assert len(df_csv) > 0
    assert len(df_csv) == len(df_json) == len(df_pq)
    assert list(df_csv.columns) == list(df_json.columns) == list(df_pq.columns)


def test_datapackage_manifest_valid() -> None:
    pkg = json.loads((ROOT / "datapackage.json").read_text(encoding="utf-8"))
    assert pkg["version"] == "0.1.0"
    assert pkg["licenses"][0]["name"] == "CC-BY-4.0"
    assert len(pkg["resources"]) == 4
    for res in pkg["resources"]:
        assert (ROOT / res["path"]).is_file(), f"Missing {res['path']}"
        for alt in res["alternateFormats"]:
            assert (ROOT / alt["path"]).is_file(), f"Missing {alt['path']}"
        df = pd.read_csv(ROOT / res["path"])
        schema_cols = [f["name"] for f in res["schema"]["fields"]]
        assert list(df.columns) == schema_cols


def test_archetype_roi_reproducible() -> None:
    df = pd.read_csv(ROOT / "data" / "csv" / "supplier_concentration_archetypes.csv")
    for _, row in df.iterrows():
        expected_shared = round((10.0 * row["abatement_cost_eur_tco2e"]) / 85.49, 2)
        expected_solo = round(expected_shared / (row["avg_buyer_share_pct"] / 100.0), 2)
        assert row["shared_funding_roi_yrs"] == pytest.approx(expected_shared, abs=1e-6)
        assert row["solo_buyer_roi_yrs"] == pytest.approx(expected_solo, abs=1e-6)


def test_carbon3_style_and_safety_lint() -> None:
    banned_patterns = [
        (r"\u2014", "em dash"),
        (r"co-?financ\w*", "co-finance"),
        (r"co-?fund\w*", "co-fund"),
        (r"co-?invest\w*", "co-invest"),
        (r"\bblockchain\b", "blockchain"),
        (r"\btoken\b", "token"),
        (r"\bAMI\b", "AMI"),
        (r"\bWilkes\b", "Wilkes"),
        (r"SET Award", "SET Award"),
        (r"HellYeah", "HellYeah"),
        (r"Web Summit 2027", "Web Summit 2027"),
        (r"AIza[0-9A-Za-z_-]{20,}", "possible Google API key"),
        (r"sk-[0-9A-Za-z]{20,}", "possible OpenAI/secret key"),
    ]
    text_exts = {".md", ".py", ".json", ".csv", ".txt", ""}
    checked = 0
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        if p.name == "test_calculate_cbam.py" or p.name == "LICENSE":
            continue
        if p.suffix not in text_exts or p.suffix == ".parquet":
            continue
        content = p.read_text(encoding="utf-8", errors="replace")
        checked += 1
        for pat, label in banned_patterns:
            m = re.search(pat, content, flags=re.IGNORECASE if label not in ("AMI", "em dash", "possible Google API key", "possible OpenAI/secret key") else 0)
            assert m is None, f"Banned pattern ({label}) found in {p.relative_to(ROOT)}: {m.group(0)!r}"
    assert checked >= 12
