"""Verification suite for the FuelEU Maritime Year 2 open dataset and calculator.

Reproduces six official European Commission DG MOVE worked examples (Guidance on
the FuelEU Maritime Regulation, Version 08 October 2025) within 0.1%, checks
CSV/JSON/Parquet exact parity with zero drift, validates Article 20/21 flexibility
rules, tests multi-charterer corridor shared funding, and enforces Carbon3 copy
and wording guardrails across all files in data/fueleu-maritime/.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from calculate_fueleu import (
    DEFAULT_FOSSIL_FUELS,
    FuelEntry,
    calculate_compliance_balance,
    calculate_corridor_shared_funding,
    calculate_ghgie,
    calculate_ops_penalty_eur,
    calculate_penalty_eur,
    calculate_rfnbo_subtarget_penalty_eur,
    evaluate_borrowing,
    fuel_wtw_gco2eq_per_mj,
    target_ghgie,
    validate_pool,
    wind_reward_factor,
)
from validate_fueleu import (
    TABLES,
    check_annex2_factors,
    check_compliance_rules,
    check_corridor_archetypes,
    check_format_parity,
    check_ghg_targets,
)


def test_csv_json_parquet_exact_parity() -> None:
    """Every table must have zero row, column, or rounding drift across CSV, JSON, and Parquet."""
    assert check_format_parity() == []
    for name in TABLES:
        csv_df = pd.read_csv(ROOT / "tables" / "csv" / f"{name}.csv")
        parq_df = pd.read_parquet(ROOT / "tables" / "parquet" / f"{name}.parquet")
        json_rows = json.loads((ROOT / "tables" / "json" / f"{name}.json").read_text(encoding="utf-8"))
        assert len(csv_df) == len(parq_df) == len(json_rows) > 0


def test_regulatory_tables_against_reg_2023_1805() -> None:
    """Cross-check every table against Regulation (EU) 2023/1805 Annexes I, II, IV."""
    assert check_ghg_targets() == []
    assert check_annex2_factors() == []
    assert check_compliance_rules() == []
    assert check_corridor_archetypes() == []


def test_benchmark_ec_guidance_2025_example1_hfo_mdo() -> None:
    """Reproduce EC Guidance (Oct 2025) Section 10.2.3, Tables 10.2-10.3 (pp. 106-107).

    Source: https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en
    Inputs: 12,000 t HFO + 1,400 t MDO, 100% EEA scope, 2025 target 89.33680 gCO2eq/MJ.
    Published outputs: energy=545,780,000 MJ, GHGIE_actual=91.63722 gCO2eq/MJ,
    compliance_balance=-1,255,523,227.6 gCO2eq.
    """
    hfo = DEFAULT_FOSSIL_FUELS["HFO"]
    mdo = DEFAULT_FOSSIL_FUELS["MDO"]
    fuels = [
        FuelEntry("HFO", 12_000.0, hfo["lcv_mj_per_g"], hfo["wtt_gco2eq_per_mj"], hfo["cf_co2"], hfo["cf_ch4"], hfo["cf_n2o"]),
        FuelEntry("MDO", 1_400.0, mdo["lcv_mj_per_g"], mdo["wtt_gco2eq_per_mj"], mdo["cf_co2"], mdo["cf_ch4"], mdo["cf_n2o"]),
    ]
    res = calculate_ghgie(fuels, year=2025)
    tgt = target_ghgie(2025)
    cb = calculate_compliance_balance(tgt, res["ghgie_actual_gco2eq_per_mj"], res["energy_in_scope_mj"])

    assert tgt == pytest.approx(89.33680, rel=1e-6)
    assert res["energy_in_scope_mj"] == pytest.approx(545_780_000.0, rel=1e-6)
    assert res["ghgie_actual_gco2eq_per_mj"] == pytest.approx(91.63722, rel=1e-4)
    assert cb == pytest.approx(-1_255_523_227.6, rel=1e-3)


def test_benchmark_ec_guidance_2025_example3_mgo_hvo_surplus() -> None:
    """Reproduce EC Guidance (Oct 2025) Section 10.2.5, Tables 10.6-10.7 (pp. 110-111).

    Source: https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en
    Inputs: Prioritized allocation of 88,000,000 MJ HVO (LCV 0.044, WtT -37.90,
    Cf_CO2 3.115, Cf_CH4 0.00005, Cf_N2O 0.00018) + 105,500,000 MJ MGO (LCV 0.0427,
    WtT 14.40) = 193,500,000 MJ total in scope.
    Published outputs: GHGIE_actual=65.02034 gCO2eq/MJ, CB=+4,705,235,010 gCO2eq.
    """
    mgo = DEFAULT_FOSSIL_FUELS["MGO"]
    mgo_tonnes = 105_500_000.0 / (mgo["lcv_mj_per_g"] * 1_000_000.0)
    hvo_tonnes = 88_000_000.0 / (0.044 * 1_000_000.0)
    fuels = [
        FuelEntry("MGO", mgo_tonnes, mgo["lcv_mj_per_g"], mgo["wtt_gco2eq_per_mj"], mgo["cf_co2"], mgo["cf_ch4"], mgo["cf_n2o"]),
        FuelEntry("HVO", hvo_tonnes, 0.044, -37.90, 3.115, 0.00005, 0.00018),
    ]
    res = calculate_ghgie(fuels, year=2025)
    cb = calculate_compliance_balance(target_ghgie(2025), res["ghgie_actual_gco2eq_per_mj"], res["energy_in_scope_mj"])

    assert res["energy_in_scope_mj"] == pytest.approx(193_500_000.0, rel=1e-6)
    assert res["ghgie_actual_gco2eq_per_mj"] == pytest.approx(65.02034, rel=1e-3)
    assert cb == pytest.approx(4_705_235_010.0, rel=1e-3)
    assert calculate_penalty_eur(cb, res["ghgie_actual_gco2eq_per_mj"]) == 0.0


def test_benchmark_ec_guidance_2025_rfnbo_2x_reward_ediesel() -> None:
    """Reproduce EC Guidance (Oct 2025) Section 4.3.6 (p. 50) RFNBO 2x reward example.

    Source: https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en
    Inputs: 1 t e-diesel (LCV 0.0427, WtT -63.20, Cf_CO2 3.206, Cf_CH4 0.00005,
    Cf_N2O 0.00018, RWD=2 in 2025).
    Published outputs: WtT=-31.60, TtW=38.18372, WtW=6.58372 gCO2eq/MJ.
    """
    ediesel = FuelEntry("e-diesel", 1.0, 0.0427, -63.20, 3.206, 0.00005, 0.00018, is_rfnbo=True)
    res_2025 = calculate_ghgie([ediesel], year=2025)
    assert res_2025["wtt_gco2eq_per_mj"] == pytest.approx(-31.60, rel=1e-5)
    assert res_2025["ttw_gco2eq_per_mj"] == pytest.approx(38.18372, rel=1e-5)
    assert res_2025["ghgie_actual_gco2eq_per_mj"] == pytest.approx(6.58372, rel=1e-4)

    # From 2034 onward, RWD returns to 1 (intensity doubles)
    res_2034 = calculate_ghgie([ediesel], year=2034)
    assert res_2034["ghgie_actual_gco2eq_per_mj"] == pytest.approx(6.58372 * 2.0, rel=1e-4)


def test_benchmark_ec_guidance_2025_ghg_deficit_penalty_and_consecutive_surcharge() -> None:
    """Reproduce EC Guidance (Oct 2025) Section 11.4 (pp. 124-125) worked penalty examples.

    Source: https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en
    Inputs: deficit = -1,221,220,000 gCO2eq, GHGIE_actual = 90.77 gCO2eq/MJ.
    Published outputs: n=1 -> EUR 787,551; n=3 (20% surcharge) -> EUR 945,061.
    """
    p1 = calculate_penalty_eur(-1_221_220_000.0, 90.77, consecutive_deficit_periods=1)
    assert abs(p1 - 787_551.0) / 787_551.0 < 0.001  # <0.1% (actual ~0.00006%)

    p3 = calculate_penalty_eur(-1_221_220_000.0, 90.77, consecutive_deficit_periods=3)
    assert abs(p3 - 945_061.0) / 945_061.0 < 0.001  # <0.1% (actual ~0.00004%)


def test_benchmark_ec_guidance_2025_ops_at_berth_penalty() -> None:
    """Reproduce EC Guidance (Oct 2025) Section 11.4 (p. 125) OPS penalty example.

    Source: https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en
    Inputs: 2,000 kW berth power demand, 12 non-compliant hours.
    Published output: EUR 36,000.
    """
    assert calculate_ops_penalty_eur(2_000.0, 12.0) == pytest.approx(36_000.0, rel=1e-9)
    # Article 23(5) rounds non-compliant hours up to nearest whole hour
    assert calculate_ops_penalty_eur(2_000.0, 11.2) == pytest.approx(36_000.0, rel=1e-9)


def test_methane_slip_and_wind_reward() -> None:
    """Verify LNG Otto medium-speed 3.1% methane slip increases WtW intensity above Diesel 0.2%."""
    otto = DEFAULT_FOSSIL_FUELS["LNG_OTTO_MS"]
    diesel = DEFAULT_FOSSIL_FUELS["LNG_DIESEL_SS"]
    _, wtw_otto = fuel_wtw_gco2eq_per_mj(otto["lcv_mj_per_g"], otto["wtt_gco2eq_per_mj"], otto["cf_co2"], otto["cf_ch4"], otto["cf_n2o"], otto["c_slip_pct"])
    _, wtw_diesel = fuel_wtw_gco2eq_per_mj(diesel["lcv_mj_per_g"], diesel["wtt_gco2eq_per_mj"], diesel["cf_co2"], diesel["cf_ch4"], diesel["cf_n2o"], diesel["c_slip_pct"])
    assert wtw_otto > wtw_diesel
    assert wind_reward_factor(0.15) == 0.95
    assert wind_reward_factor(0.10) == 0.97
    assert wind_reward_factor(0.05) == 0.99
    assert wind_reward_factor(0.01) == 1.0


def test_borrowing_and_pooling_rules() -> None:
    """Verify Article 20(2) borrowing limits and Article 21 pooling constraints."""
    tgt = target_ghgie(2026)
    energy = 100_000_000.0
    max_cap = 0.02 * tgt * energy

    b_ok = evaluate_borrowing(-max_cap * 1.5, tgt, energy)
    assert b_ok["eligible"] is True
    assert b_ok["borrowed_gco2eq"] == pytest.approx(max_cap, rel=1e-9)
    assert b_ok["next_period_deduction_gco2eq"] == pytest.approx(max_cap * 1.1, rel=1e-9)
    assert b_ok["remaining_deficit_gco2eq"] == pytest.approx(max_cap * 0.5, rel=1e-9)

    assert evaluate_borrowing(-1000.0, tgt, energy, borrowed_previous_period=True)["eligible"] is False
    assert evaluate_borrowing(-1000.0, tgt, energy, in_pool=True)["eligible"] is False

    # Valid pool: surplus ship covers deficit ship without turning negative
    valid_pool = validate_pool({"ShipA": 500.0, "ShipB": -300.0}, {"ShipA": 200.0, "ShipB": 0.0})
    assert valid_pool["valid"] is True

    # Invalid pool: total CB < 0
    bad_total = validate_pool({"ShipA": 100.0, "ShipB": -300.0}, {"ShipA": 0.0, "ShipB": -200.0})
    assert bad_total["valid"] is False

    # Invalid pool: surplus ship turns negative
    bad_surplus = validate_pool({"ShipA": 500.0, "ShipB": -300.0}, {"ShipA": -10.0, "ShipB": 210.0})
    assert bad_surplus["valid"] is False


def test_rfnbo_subtarget_penalty() -> None:
    """Verify Annex IV Part A(b) & B(b) RFNBO 2% sub-target penalty formula."""
    res = calculate_rfnbo_subtarget_penalty_eur(
        total_fuel_energy_mj=410_000_000.0,
        rfnbo_energy_mj=4_100_000.0,  # 1% actual vs 2% target -> 4,100,000 MJ deficit = 100 t VLSFO-eq
        price_diff_eur_per_t_vlsfo=1_500.0,
    )
    assert res["cb_rfnbo_mj"] == pytest.approx(4_100_000.0, rel=1e-9)
    assert res["penalty_eur"] == pytest.approx(150_000.0, rel=1e-9)


def test_corridor_shared_funding_biomethanol_and_emethanol() -> None:
    """Verify multi-charterer corridor shared funding for both bio-methanol and e-methanol."""
    shares = [("Charterer A", 0.4), ("Charterer B", 0.35), ("Charterer C", 0.25)]
    e_res = calculate_corridor_shared_funding(
        year=2026,
        baseline_vlsfo_tonnes=24_000.0,
        scope_factor=0.5,
        vlsfo_price_eur_per_t=550.0,
        alt_fuel_name="e-methanol",
        alt_fuel_lcv_mj_per_g=0.0199,
        alt_fuel_wtw_gco2eq_per_mj=10.0,
        alt_fuel_price_eur_per_t=1250.0,
        alt_fuel_is_rfnbo=True,
        charterer_shares=shares,
    )
    b_res = calculate_corridor_shared_funding(
        year=2026,
        baseline_vlsfo_tonnes=24_000.0,
        scope_factor=0.5,
        vlsfo_price_eur_per_t=550.0,
        alt_fuel_name="bio-methanol",
        alt_fuel_lcv_mj_per_g=0.0199,
        alt_fuel_wtw_gco2eq_per_mj=15.0,
        alt_fuel_price_eur_per_t=700.0,
        alt_fuel_is_rfnbo=False,
        charterer_shares=shares,
    )
    # RFNBO 2x reward means e-methanol needs less than half the energy blend of bio-methanol
    assert e_res["rfnbo_reward_factor"] == 2.0
    assert b_res["rfnbo_reward_factor"] == 1.0
    assert e_res["required_alt_energy_share_pct"] < b_res["required_alt_energy_share_pct"] * 0.5
    assert e_res["net_savings_vs_penalty_eur"] > 0
    assert b_res["net_savings_vs_penalty_eur"] > 0

    # Charterer contributions sum to total green premium
    assert sum(a["shared_funding_contribution_eur"] for a in e_res["charterer_allocations"]) == pytest.approx(
        e_res["green_premium_eur"], abs=0.05
    )


def test_copy_and_wording_guardrails() -> None:
    """Enforce zero em dashes and Carbon3 wording guardrails across all files in data/fueleu-maritime/."""
    forbidden_patterns = [
        ("\u2014", "em dash"),
        (r"co-?financ(?:e|ing|ed)", "co-finance wording"),
        (r"\b(?:blockchain|crypto|cryptocurrency|web3|nft|tokeni[sz])", "crypto/blockchain/token wording"),
        (r"Carbon3\s+(?:funds|provides\s+compliance|is\s+SBTi|is\s+AMI)", "Carbon3 funding/compliance claim"),
    ]
    checked = 0
    for path in ROOT.rglob("*"):
        if path.is_dir() or path.suffix in (".parquet", ".pyc") or "__pycache__" in path.parts:
            continue
        # Skip the regex definitions inside this test file itself
        if path.resolve() == Path(__file__).resolve():
            continue
        text = path.read_text(encoding="utf-8")
        checked += 1
        for pat, desc in forbidden_patterns:
            matches = re.findall(pat, text, flags=re.IGNORECASE)
            assert not matches, f"Guardrail violation ({desc}) in {path.relative_to(ROOT)}: {matches}"
    assert checked >= 12
