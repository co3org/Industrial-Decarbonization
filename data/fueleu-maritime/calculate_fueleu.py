#!/usr/bin/env python3
"""Pure standard-library FuelEU Maritime (Regulation (EU) 2023/1805) calculator.

Implements:
  - Annex I well-to-wake GHG intensity (GHGIE) with IPCC AR4 GWP100 (1, 25, 298),
    methane slip (C_slip), wind-assisted propulsion factor (f_wind), and the
    2025-2033 RFNBO 2x reward factor (RWD = 2).
  - Annex IV compliance balance (CB), EUR 2,400/t VLSFO-eq penalty (41,000 MJ/t),
    consecutive-period multiplier 1 + (n - 1) / 10 (Article 23(2)), RFNBO
    sub-target penalty (Annex IV Part B(b)), and OPS at-berth penalty
    (Article 23(5), EUR 1.50/kWh).
  - Article 20 banking and borrowing (2% cap, 1.1x next-period repayment, no
    consecutive borrowing, no borrowing in a pool) and Article 21 pooling
    validation.
  - Multi-charterer corridor shared-funding model comparing baseline VLSFO
    FuelEU penalties against pooling funds to cover the bio-methanol or
    e-methanol green premium.

Primary legal source:
  Regulation (EU) 2023/1805 of 13 September 2023 (OJ L 234, 22.9.2023)
  https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from typing import Any, Sequence

# Regulation (EU) 2023/1805 constants
REFERENCE_2020_GHGIE: float = 91.16  # gCO2eq/MJ (Article 4(2))
VLSFO_LCV_MJ_PER_TONNE: float = 41_000.0  # MJ/t VLSFO-eq (Annex IV Part B)
PENALTY_EUR_PER_T_VLSFO: float = 2_400.0  # EUR/t VLSFO-eq (Annex IV Part B)
OPS_PENALTY_EUR_PER_KWH: float = 1.5  # EUR/kWh (Article 23(5))

# IPCC AR4 GWP100 from Directive (EU) 2018/2001 Annex V Part C para 4 (Annex I)
GWP_CO2: float = 1.0
GWP_CH4: float = 25.0
GWP_N2O: float = 298.0

# Article 4(2) reduction schedule (start_year, reduction_pct)
TARGET_SCHEDULE: tuple[tuple[int, float], ...] = (
    (2025, 2.0),
    (2030, 6.0),
    (2035, 14.5),
    (2040, 31.0),
    (2045, 62.0),
    (2050, 80.0),
)

# Standard Annex II default fossil fuel factors used by CLI shortcuts
DEFAULT_FOSSIL_FUELS: dict[str, dict[str, float]] = {
    "HFO": {
        "lcv_mj_per_g": 0.0405,
        "wtt_gco2eq_per_mj": 13.5,
        "cf_co2": 3.114,
        "cf_ch4": 0.00005,
        "cf_n2o": 0.00018,
        "c_slip_pct": 0.0,
    },
    "LFO": {
        "lcv_mj_per_g": 0.041,
        "wtt_gco2eq_per_mj": 13.2,
        "cf_co2": 3.151,
        "cf_ch4": 0.00005,
        "cf_n2o": 0.00018,
        "c_slip_pct": 0.0,
    },
    "MDO": {
        "lcv_mj_per_g": 0.0427,
        "wtt_gco2eq_per_mj": 14.4,
        "cf_co2": 3.206,
        "cf_ch4": 0.00005,
        "cf_n2o": 0.00018,
        "c_slip_pct": 0.0,
    },
    "MGO": {
        "lcv_mj_per_g": 0.0427,
        "wtt_gco2eq_per_mj": 14.4,
        "cf_co2": 3.206,
        "cf_ch4": 0.00005,
        "cf_n2o": 0.00018,
        "c_slip_pct": 0.0,
    },
    "LNG_OTTO_MS": {
        "lcv_mj_per_g": 0.0491,
        "wtt_gco2eq_per_mj": 18.5,
        "cf_co2": 2.750,
        "cf_ch4": 0.0,
        "cf_n2o": 0.00011,
        "c_slip_pct": 3.1,
    },
    "LNG_OTTO_SS": {
        "lcv_mj_per_g": 0.0491,
        "wtt_gco2eq_per_mj": 18.5,
        "cf_co2": 2.750,
        "cf_ch4": 0.0,
        "cf_n2o": 0.00011,
        "c_slip_pct": 1.7,
    },
    "LNG_DIESEL_SS": {
        "lcv_mj_per_g": 0.0491,
        "wtt_gco2eq_per_mj": 18.5,
        "cf_co2": 2.750,
        "cf_ch4": 0.0,
        "cf_n2o": 0.00011,
        "c_slip_pct": 0.2,
    },
    "LNG_LBSI": {
        "lcv_mj_per_g": 0.0491,
        "wtt_gco2eq_per_mj": 18.5,
        "cf_co2": 2.750,
        "cf_ch4": 0.0,
        "cf_n2o": 0.00011,
        "c_slip_pct": 2.6,
    },
}


@dataclass(frozen=True)
class FuelEntry:
    """Single fuel batch consumed within FuelEU Maritime scope."""

    name: str
    mass_tonnes: float
    lcv_mj_per_g: float
    wtt_gco2eq_per_mj: float
    cf_co2: float
    cf_ch4: float = 0.0
    cf_n2o: float = 0.0
    c_slip_pct: float = 0.0
    is_rfnbo: bool = False
    scope_factor: float = 1.0  # 1.0 intra-EU/at-berth, 0.5 extra-EU/outermost


def target_reduction_pct(year: int) -> float:
    """Return Article 4(2) percentage reduction below 91.16 gCO2eq/MJ."""
    if year < 2025:
        raise ValueError(f"FuelEU Maritime GHG targets start in 2025, got {year}")
    pct = 2.0
    for start_year, reduction in TARGET_SCHEDULE:
        if year >= start_year:
            pct = reduction
    return pct


def target_ghgie(year: int) -> float:
    """Return Article 4(2) GHG intensity limit in gCO2eq/MJ."""
    pct = target_reduction_pct(year)
    return round(REFERENCE_2020_GHGIE * (1.0 - pct / 100.0), 5)


def rfnbo_reward_factor(year: int, is_rfnbo: bool) -> float:
    """Return Annex I RWD factor: 2.0 for RFNBOs in 2025-2033, else 1.0."""
    if is_rfnbo and 2025 <= year <= 2033:
        return 2.0
    return 1.0


def wind_reward_factor(p_wind_over_p_prop: float) -> float:
    """Return Annex I wind-assisted propulsion factor f_wind."""
    if p_wind_over_p_prop >= 0.15:
        return 0.95
    if p_wind_over_p_prop >= 0.10:
        return 0.97
    if p_wind_over_p_prop >= 0.05:
        return 0.99
    return 1.0


def fuel_ttw_gco2eq_per_g(
    cf_co2: float,
    cf_ch4: float,
    cf_n2o: float,
    c_slip_pct: float = 0.0,
) -> float:
    """Return Annex I TtW emissions per gram of fuel [gCO2eq/gFuel]."""
    combusted = cf_co2 * GWP_CO2 + cf_ch4 * GWP_CH4 + cf_n2o * GWP_N2O
    slip_frac = c_slip_pct / 100.0
    # Annex I: Csf_CO2 = 0, Csf_N2O = 0, Csf_CH4 = 1 -> slipped fuel is 1 * GWP_CH4
    slipped = 1.0 * GWP_CH4
    return (1.0 - slip_frac) * combusted + slip_frac * slipped


def fuel_wtw_gco2eq_per_mj(
    lcv_mj_per_g: float,
    wtt_gco2eq_per_mj: float,
    cf_co2: float,
    cf_ch4: float,
    cf_n2o: float,
    c_slip_pct: float = 0.0,
) -> tuple[float, float]:
    """Return (ttw_gco2eq_per_mj, wtw_gco2eq_per_mj) before RWD multiplier."""
    ttw_per_g = fuel_ttw_gco2eq_per_g(cf_co2, cf_ch4, cf_n2o, c_slip_pct)
    ttw_per_mj = ttw_per_g / lcv_mj_per_g
    return ttw_per_mj, wtt_gco2eq_per_mj + ttw_per_mj


def calculate_ghgie(
    fuels: Sequence[FuelEntry],
    year: int = 2025,
    ops_electricity_mj: float = 0.0,
    f_wind: float = 1.0,
) -> dict[str, float]:
    """Compute Annex I GHG intensity and energy totals for a ship."""
    wtt_num = 0.0
    ttw_num = 0.0
    energy_actual_mj = 0.0
    energy_rwd_mj = 0.0

    for f in fuels:
        if f.mass_tonnes < 0:
            raise ValueError(f"Fuel mass must be non-negative: {f.name}")
        mass_g = f.mass_tonnes * 1_000_000.0 * f.scope_factor
        energy_mj = mass_g * f.lcv_mj_per_g
        rwd = rfnbo_reward_factor(year, f.is_rfnbo)

        wtt_num += energy_mj * f.wtt_gco2eq_per_mj
        ttw_num += mass_g * fuel_ttw_gco2eq_per_g(f.cf_co2, f.cf_ch4, f.cf_n2o, f.c_slip_pct)
        energy_actual_mj += energy_mj
        energy_rwd_mj += energy_mj * rwd

    # Annex I: OPS electricity WtT numerator term is set to zero; E_k enters denominator
    denom_rwd = energy_rwd_mj + ops_electricity_mj
    total_energy_mj = energy_actual_mj + ops_electricity_mj
    if denom_rwd <= 0:
        raise ValueError("Total energy in scope must be positive")

    wtt_intensity = wtt_num / denom_rwd
    ttw_intensity = ttw_num / denom_rwd
    ghgie_actual = f_wind * (wtt_intensity + ttw_intensity)

    return {
        "energy_in_scope_mj": total_energy_mj,
        "energy_with_rwd_mj": denom_rwd,
        "wtt_gco2eq_per_mj": wtt_intensity,
        "ttw_gco2eq_per_mj": ttw_intensity,
        "ghgie_actual_gco2eq_per_mj": ghgie_actual,
    }


def calculate_compliance_balance(
    ghgie_target: float,
    ghgie_actual: float,
    energy_in_scope_mj: float,
) -> float:
    """Compute Annex IV Part A(a) compliance balance in gCO2eq."""
    return (ghgie_target - ghgie_actual) * energy_in_scope_mj


def calculate_penalty_eur(
    compliance_balance_gco2eq: float,
    ghgie_actual: float,
    consecutive_deficit_periods: int = 1,
) -> float:
    """Compute Annex IV Part B(a) and Article 23(2) FuelEU penalty in EUR."""
    if compliance_balance_gco2eq >= 0:
        return 0.0
    if ghgie_actual <= 0:
        raise ValueError("ghgie_actual must be positive")
    if consecutive_deficit_periods < 1:
        raise ValueError("consecutive_deficit_periods must be >= 1")

    base_penalty = (
        abs(compliance_balance_gco2eq)
        / (ghgie_actual * VLSFO_LCV_MJ_PER_TONNE)
        * PENALTY_EUR_PER_T_VLSFO
    )
    multiplier = 1.0 + (consecutive_deficit_periods - 1) / 10.0
    return base_penalty * multiplier


def calculate_ops_penalty_eur(power_demand_kw: float, non_compliant_hours: float) -> float:
    """Compute Article 23(5) OPS at-berth penalty in EUR (hours rounded up)."""
    if power_demand_kw < 0 or non_compliant_hours < 0:
        raise ValueError("power_demand_kw and non_compliant_hours must be non-negative")
    if non_compliant_hours == 0:
        return 0.0
    billed_hours = math.ceil(non_compliant_hours)
    return OPS_PENALTY_EUR_PER_KWH * power_demand_kw * billed_hours


def calculate_rfnbo_subtarget_penalty_eur(
    total_fuel_energy_mj: float,
    rfnbo_energy_mj: float,
    price_diff_eur_per_t_vlsfo: float,
    subtarget_share: float = 0.02,
) -> dict[str, float]:
    """Compute Annex IV Part A(b) & B(b) RFNBO 2% sub-target deficit & penalty."""
    cb_rfnbo_mj = subtarget_share * total_fuel_energy_mj - rfnbo_energy_mj
    penalty = 0.0
    if cb_rfnbo_mj > 0:
        penalty = (cb_rfnbo_mj / VLSFO_LCV_MJ_PER_TONNE) * price_diff_eur_per_t_vlsfo
    return {"cb_rfnbo_mj": cb_rfnbo_mj, "penalty_eur": penalty}


def evaluate_borrowing(
    compliance_balance_gco2eq: float,
    ghgie_target: float,
    energy_in_scope_mj: float,
    borrowed_previous_period: bool = False,
    in_pool: bool = False,
) -> dict[str, Any]:
    """Check Article 20(2) borrowing eligibility, 2% cap, and 1.1x repayment."""
    if compliance_balance_gco2eq >= 0:
        return {
            "eligible": False,
            "reason": "Ship has no compliance deficit",
            "max_borrow_gco2eq": 0.0,
            "borrowed_gco2eq": 0.0,
            "next_period_deduction_gco2eq": 0.0,
            "remaining_deficit_gco2eq": 0.0,
        }
    if in_pool:
        return {
            "eligible": False,
            "reason": "Article 21(7): ship participating in a pool cannot borrow",
            "max_borrow_gco2eq": 0.0,
            "borrowed_gco2eq": 0.0,
            "next_period_deduction_gco2eq": 0.0,
            "remaining_deficit_gco2eq": abs(compliance_balance_gco2eq),
        }
    if borrowed_previous_period:
        return {
            "eligible": False,
            "reason": "Article 20(2)(b): cannot borrow for two consecutive reporting periods",
            "max_borrow_gco2eq": 0.0,
            "borrowed_gco2eq": 0.0,
            "next_period_deduction_gco2eq": 0.0,
            "remaining_deficit_gco2eq": abs(compliance_balance_gco2eq),
        }

    max_borrow = 0.02 * ghgie_target * energy_in_scope_mj
    deficit = abs(compliance_balance_gco2eq)
    borrowed = min(deficit, max_borrow)
    return {
        "eligible": True,
        "reason": "Eligible under Article 20(2)",
        "max_borrow_gco2eq": max_borrow,
        "borrowed_gco2eq": borrowed,
        "next_period_deduction_gco2eq": borrowed * 1.1,
        "remaining_deficit_gco2eq": max(0.0, deficit - borrowed),
    }


def validate_pool(
    pre_pool_balances_gco2eq: dict[str, float],
    post_pool_balances_gco2eq: dict[str, float],
) -> dict[str, Any]:
    """Validate an Article 21 compliance pool allocation."""
    errors: list[str] = []
    if len(pre_pool_balances_gco2eq) < 2:
        errors.append("Article 21(1): a pool requires at least two ships")
    if set(pre_pool_balances_gco2eq.keys()) != set(post_pool_balances_gco2eq.keys()):
        errors.append("Pre-pool and post-pool ship sets must match")

    total_pre = sum(pre_pool_balances_gco2eq.values())
    total_post = sum(post_pool_balances_gco2eq.values())

    if total_pre < -1e-6:
        errors.append("Article 21(4): total pooled compliance balance must be >= 0")
    if abs(total_pre - total_post) > 1e-3:
        errors.append("Total post-pool balance must equal total pre-pool balance")

    for ship, pre in pre_pool_balances_gco2eq.items():
        if ship not in post_pool_balances_gco2eq:
            continue
        post = post_pool_balances_gco2eq[ship]
        if pre < 0 and post < pre - 1e-6:
            errors.append(
                f"Article 21(4): deficit ship {ship} worsened from {pre:.2f} to {post:.2f}"
            )
        if pre >= 0 and post < -1e-6:
            errors.append(
                f"Article 21(4): surplus ship {ship} turned negative ({post:.2f})"
            )

    return {
        "valid": len(errors) == 0,
        "total_pool_balance_gco2eq": total_pre,
        "errors": errors,
    }


def calculate_corridor_shared_funding(
    year: int,
    baseline_vlsfo_tonnes: float,
    scope_factor: float,
    vlsfo_price_eur_per_t: float,
    alt_fuel_name: str,
    alt_fuel_lcv_mj_per_g: float,
    alt_fuel_wtw_gco2eq_per_mj: float,
    alt_fuel_price_eur_per_t: float,
    alt_fuel_is_rfnbo: bool,
    charterer_shares: Sequence[tuple[str, float]],
    consecutive_deficit_periods: int = 1,
) -> dict[str, Any]:
    """Model how charterers sharing a corridor pool funds for bio-/e-methanol vs FuelEU penalties.

    Computes the exact alternative-fuel energy share needed to reach zero
    compliance deficit (GHGIE_actual == GHGIE_target) under Annex I, including
    the 2025-2033 RFNBO 2x reward factor when alt_fuel_is_rfnbo is True.
    """
    if abs(sum(s for _, s in charterer_shares) - 1.0) > 1e-6:
        raise ValueError("charterer_shares must sum to 1.0")

    vlsfo = DEFAULT_FOSSIL_FUELS["HFO"]
    _, vlsfo_wtw = fuel_wtw_gco2eq_per_mj(
        vlsfo["lcv_mj_per_g"],
        vlsfo["wtt_gco2eq_per_mj"],
        vlsfo["cf_co2"],
        vlsfo["cf_ch4"],
        vlsfo["cf_n2o"],
        vlsfo["c_slip_pct"],
    )
    ghgie_target = target_ghgie(year)
    rwd = rfnbo_reward_factor(year, alt_fuel_is_rfnbo)

    # Baseline: 100% VLSFO (HFO Annex II defaults)
    total_energy_in_scope_mj = (
        baseline_vlsfo_tonnes * 1_000_000.0 * scope_factor * vlsfo["lcv_mj_per_g"]
    )
    baseline_cb = calculate_compliance_balance(ghgie_target, vlsfo_wtw, total_energy_in_scope_mj)
    baseline_penalty_eur = calculate_penalty_eur(
        baseline_cb, vlsfo_wtw, consecutive_deficit_periods=consecutive_deficit_periods
    )

    # Solve for exact energy share x of alternative fuel so GHGIE_actual == ghgie_target:
    # ((1 - x) * vlsfo_wtw + x * alt_wtw) / ((1 - x) + x * rwd) = ghgie_target
    # => x * ((vlsfo_wtw - alt_wtw) + ghgie_target * (rwd - 1)) = vlsfo_wtw - ghgie_target
    if vlsfo_wtw <= ghgie_target:
        alt_energy_share = 0.0
    else:
        denom = (vlsfo_wtw - alt_fuel_wtw_gco2eq_per_mj) + ghgie_target * (rwd - 1.0)
        if denom <= 0:
            raise ValueError("Alternative fuel cannot reduce GHGIE below target")
        alt_energy_share = min(1.0, (vlsfo_wtw - ghgie_target) / denom)

    alt_energy_in_scope_mj = total_energy_in_scope_mj * alt_energy_share
    displaced_vlsfo_energy_mj = alt_energy_in_scope_mj

    # Convert in-scope energy to physical tonnes of fuel bunkered for the in-scope share
    alt_fuel_tonnes_in_scope = alt_energy_in_scope_mj / (alt_fuel_lcv_mj_per_g * 1_000_000.0)
    displaced_vlsfo_tonnes_in_scope = displaced_vlsfo_energy_mj / (
        vlsfo["lcv_mj_per_g"] * 1_000_000.0
    )

    alt_fuel_cost_eur = alt_fuel_tonnes_in_scope * alt_fuel_price_eur_per_t
    displaced_vlsfo_cost_eur = displaced_vlsfo_tonnes_in_scope * vlsfo_price_eur_per_t
    green_premium_eur = alt_fuel_cost_eur - displaced_vlsfo_cost_eur

    # Physical WtW emissions abated (without RWD artificial halving)
    physical_co2e_abated_tonnes = (
        alt_energy_in_scope_mj * (vlsfo_wtw - alt_fuel_wtw_gco2eq_per_mj) / 1_000_000.0
    )
    net_savings_vs_penalty_eur = baseline_penalty_eur - green_premium_eur
    net_cost_per_tco2e_abated_eur = (
        (green_premium_eur - baseline_penalty_eur) / physical_co2e_abated_tonnes
        if physical_co2e_abated_tonnes > 0
        else 0.0
    )

    allocations = []
    for name, share in charterer_shares:
        allocations.append(
            {
                "charterer": name,
                "cargo_share": round(share, 4),
                "baseline_penalty_share_eur": round(baseline_penalty_eur * share, 2),
                "shared_funding_contribution_eur": round(green_premium_eur * share, 2),
                "net_savings_vs_penalty_eur": round(net_savings_vs_penalty_eur * share, 2),
                "abated_tco2e_share": round(physical_co2e_abated_tonnes * share, 2),
            }
        )

    return {
        "year": year,
        "alt_fuel_name": alt_fuel_name,
        "rfnbo_reward_factor": rwd,
        "ghgie_target_gco2eq_per_mj": ghgie_target,
        "baseline_vlsfo_wtw_gco2eq_per_mj": round(vlsfo_wtw, 5),
        "total_energy_in_scope_mj": round(total_energy_in_scope_mj, 2),
        "baseline_compliance_balance_gco2eq": round(baseline_cb, 2),
        "baseline_penalty_eur": round(baseline_penalty_eur, 2),
        "required_alt_energy_share_pct": round(alt_energy_share * 100.0, 4),
        "alt_fuel_tonnes_in_scope": round(alt_fuel_tonnes_in_scope, 2),
        "displaced_vlsfo_tonnes_in_scope": round(displaced_vlsfo_tonnes_in_scope, 2),
        "green_premium_eur": round(green_premium_eur, 2),
        "net_savings_vs_penalty_eur": round(net_savings_vs_penalty_eur, 2),
        "physical_co2e_abated_tonnes": round(physical_co2e_abated_tonnes, 2),
        "net_cost_per_tco2e_abated_eur": round(net_cost_per_tco2e_abated_eur, 2),
        "charterer_allocations": allocations,
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="FuelEU Maritime (Regulation (EU) 2023/1805) compliance & corridor shared-funding calculator"
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    s_pen = sub.add_parser("penalty", help="Calculate ship GHGIE, compliance balance, and FuelEU penalty")
    s_pen.add_argument("--year", type=int, default=2026)
    s_pen.add_argument("--fuel", choices=sorted(DEFAULT_FOSSIL_FUELS.keys()), default="HFO")
    s_pen.add_argument("--tonnes", type=float, required=True)
    s_pen.add_argument("--scope", type=float, default=1.0, help="1.0 intra-EU, 0.5 extra-EU")
    s_pen.add_argument("--consecutive-periods", type=int, default=1)

    s_cor = sub.add_parser("corridor-pool", help="Model multi-charterer corridor shared funding for bio-/e-methanol")
    s_cor.add_argument("--year", type=int, default=2026)
    s_cor.add_argument("--vlsfo-tonnes", type=float, required=True)
    s_cor.add_argument("--scope", type=float, default=0.5, help="1.0 intra-EU, 0.5 extra-EU")
    s_cor.add_argument("--vlsfo-price", type=float, default=550.0)
    s_cor.add_argument("--alt-fuel", choices=["bio-methanol", "e-methanol"], default="e-methanol")
    s_cor.add_argument("--alt-wtw", type=float, default=None, help="Certified WtW gCO2eq/MJ")
    s_cor.add_argument("--alt-price", type=float, default=None, help="EUR per tonne")
    s_cor.add_argument("--charterers", type=int, default=4, help="Equal-share charterers if shares omitted")
    s_cor.add_argument("--consecutive-periods", type=int, default=1)

    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.cmd == "penalty":
        f = DEFAULT_FOSSIL_FUELS[args.fuel]
        entry = FuelEntry(
            name=args.fuel,
            mass_tonnes=args.tonnes,
            lcv_mj_per_g=f["lcv_mj_per_g"],
            wtt_gco2eq_per_mj=f["wtt_gco2eq_per_mj"],
            cf_co2=f["cf_co2"],
            cf_ch4=f["cf_ch4"],
            cf_n2o=f["cf_n2o"],
            c_slip_pct=f["c_slip_pct"],
            scope_factor=args.scope,
        )
        res = calculate_ghgie([entry], year=args.year)
        tgt = target_ghgie(args.year)
        cb = calculate_compliance_balance(tgt, res["ghgie_actual_gco2eq_per_mj"], res["energy_in_scope_mj"])
        pen = calculate_penalty_eur(cb, res["ghgie_actual_gco2eq_per_mj"], args.consecutive_periods)
        out = {
            "year": args.year,
            "fuel": args.fuel,
            "ghgie_target_gco2eq_per_mj": tgt,
            "ghgie_actual_gco2eq_per_mj": round(res["ghgie_actual_gco2eq_per_mj"], 5),
            "energy_in_scope_mj": round(res["energy_in_scope_mj"], 2),
            "compliance_balance_gco2eq": round(cb, 2),
            "penalty_eur": round(pen, 2),
        }
        print(json.dumps(out, indent=2))
        return 0

    if args.cmd == "corridor-pool":
        is_rfnbo = args.alt_fuel == "e-methanol"
        alt_wtw = args.alt_wtw if args.alt_wtw is not None else (10.0 if is_rfnbo else 15.0)
        alt_price = args.alt_price if args.alt_price is not None else (1250.0 if is_rfnbo else 700.0)
        shares = [(f"Charterer {i + 1}", 1.0 / args.charterers) for i in range(args.charterers)]
        out = calculate_corridor_shared_funding(
            year=args.year,
            baseline_vlsfo_tonnes=args.vlsfo_tonnes,
            scope_factor=args.scope,
            vlsfo_price_eur_per_t=args.vlsfo_price,
            alt_fuel_name=args.alt_fuel,
            alt_fuel_lcv_mj_per_g=0.0199,
            alt_fuel_wtw_gco2eq_per_mj=alt_wtw,
            alt_fuel_price_eur_per_t=alt_price,
            alt_fuel_is_rfnbo=is_rfnbo,
            charterer_shares=shares,
            consecutive_deficit_periods=args.consecutive_periods,
        )
        print(json.dumps(out, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
