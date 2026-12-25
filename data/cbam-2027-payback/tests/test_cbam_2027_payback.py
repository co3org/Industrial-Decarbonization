"""Pytest suite for data/cbam-2027-payback/."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PACKAGE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PACKAGE_DIR))

import cbam_2027_payback as calc
import validate_payback as val


def test_statutory_factors_and_markups():
    assert calc.get_fa_factor(2026) == 0.975
    assert calc.get_fa_factor(2027) == 0.950
    assert calc.get_fa_factor(2028) == 0.900
    assert calc.get_fa_factor(2034) == 0.000

    assert calc.get_markup_pct("steel", 2026) == 10.0
    assert calc.get_markup_pct("steel", 2027) == 20.0
    assert calc.get_markup_pct("steel", 2028) == 30.0
    assert calc.get_markup_pct("aluminum", 2027) == 20.0
    assert calc.get_markup_pct("cement", 2027) == 20.0
    assert calc.get_markup_pct("fertilizers", 2026) == 1.0
    assert calc.get_markup_pct("fertilizers", 2027) == 1.0
    assert calc.get_markup_pct("fertilizers", 2028) == 1.0


@pytest.mark.parametrize(
    "country,sector,expected_cost_round,expected_div_round,expected_red10_round",
    [
        ("China", "steel", 310, 71, 35),
        ("Indonesia", "steel", 709, 136, 68),
        ("Türkiye", "steel", 180, 49, 24),
        ("India", "steel", 324, 72, 36),
        ("South Korea", "steel", 127, 40, 20),
        ("Türkiye", "cement", 88, 24, 12),
        ("United Kingdom", "steel", 160, 45, 23),
        ("Egypt", "fertilizers", 46, 1, 11),
        ("China", "aluminum", 367, 81, 40),
        ("Brazil", "steel", 66, 29, 14),
        ("Japan", "steel", 124, 40, 20),
    ],
)
def test_reconciles_live_cbam_payback_map(country, sector, expected_cost_round, expected_div_round, expected_red10_round):
    route = calc.find_route(country, sector)
    assert round(float(route["bill_default_2027_eur_t"])) == expected_cost_round
    assert round(float(route["verification_dividend_2027_eur_t"])) == expected_div_round
    assert round(float(route["reduction_10pct_saving_2027_eur_t"])) == expected_red10_round


def test_cli_country_and_cn_code():
    out_country = subprocess.check_output(
        [
            sys.executable,
            str(PACKAGE_DIR / "cbam_2027_payback.py"),
            "--country",
            "China",
            "--sector",
            "steel",
            "--year",
            "2027",
            "--tonnes",
            "10000",
            "--json",
        ],
        text=True,
    )
    data = json.loads(out_country)
    assert data["markup_pct"] == 20.0
    assert data["fa_factor"] == 0.95
    assert abs(data["bill_default_eur_t"] - 310.27) <= 0.02
    assert abs(data["verification_dividend_eur_t"] - 70.71) <= 0.02

    out_cn = subprocess.check_output(
        [
            sys.executable,
            str(PACKAGE_DIR / "cbam_2027_payback.py"),
            "--cn-code",
            "7208",
            "--benchmark-group",
            "7208 10 00 (C)",
            "--year",
            "2027",
            "--ets-price",
            "85",
            "--json",
        ],
        text=True,
    )
    cn_data = json.loads(out_cn)
    assert cn_data["ets_benchmark_tco2e_per_t"] == 1.37
    assert cn_data["markup_pct"] == 20.0
    assert cn_data["verification_dividend_eur_t"] > 60.0


def test_csv_json_parquet_parity():
    assert val.validate_parity_and_datapackage() == []


def test_regulatory_crosschecks():
    assert val.validate_regulatory_crosschecks() == []


def test_notebook_executed_cleanly():
    assert val.validate_notebook() == []


def test_guardrail_lint():
    assert val.validate_guardrails() == []
