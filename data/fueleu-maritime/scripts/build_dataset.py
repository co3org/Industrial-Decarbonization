#!/usr/bin/env python3
"""Build all 4 FuelEU Maritime Year 2 open-data tables in CSV, JSON, and Parquet plus datapackage.json.

Primary legal and technical sources:
  - Regulation (EU) 2023/1805 of 13 September 2023 (OJ L 234, 22.9.2023)
    https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805
  - European Commission DG MOVE, Guidance on the FuelEU Maritime Regulation (Oct 2025)
    https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en
  - Directive (EU) 2018/2001 (RED II), Annex III, Annex V, Annex VI
    https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018L2001
  - IRENA & Methanol Institute, Innovation Outlook: Renewable Methanol (2021)
    https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2021/Jan/IRENA_Innovation_Renewable_Methanol_2021.pdf
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from calculate_fueleu import (
    REFERENCE_2020_GHGIE,
    calculate_corridor_shared_funding,
    fuel_wtw_gco2eq_per_mj,
    target_ghgie,
    target_reduction_pct,
)

REG_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1805"
EC_GUIDANCE_URL = "https://transport.ec.europa.eu/document/download/d4426ccc-ef46-4292-8b6d-5bf7a620f5ba_en"
RED2_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018L2001"
IRENA_MI_URL = "https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2021/Jan/IRENA_Innovation_Renewable_Methanol_2021.pdf"


def build_ghg_targets() -> pd.DataFrame:
    """Table 1: Annual FuelEU Maritime GHG intensity targets (2025 to 2050)."""
    rows: list[dict[str, Any]] = []
    for year in range(2025, 2051):
        pct = target_reduction_pct(year)
        tgt = target_ghgie(year)
        if year <= 2029:
            period = "2025-2029"
        elif year <= 2034:
            period = "2030-2034"
        elif year <= 2039:
            period = "2035-2039"
        elif year <= 2044:
            period = "2040-2044"
        elif year <= 2049:
            period = "2045-2049"
        else:
            period = "2050+"

        rfnbo_2x = 2025 <= year <= 2033
        rfnbo_2pct = year >= 2034
        rows.append(
            {
                "year": year,
                "compliance_period": period,
                "reference_2020_gco2eq_per_mj": REFERENCE_2020_GHGIE,
                "reduction_pct": pct,
                "target_gco2eq_per_mj": tgt,
                "rfnbo_2x_reward_active": rfnbo_2x,
                "rfnbo_2pct_subtarget_conditional": rfnbo_2pct,
                "legal_citation": "Reg (EU) 2023/1805 Art. 4(2) & Art. 5(1),(3)",
                "source_url": REG_URL,
            }
        )
    return pd.DataFrame(rows)


def _annex2_row(
    pathway_id: str,
    fuel_class: str,
    pathway_name: str,
    fuel_consumer_unit: str,
    lcv: float | None,
    lcv_status: str,
    wtt: float | None,
    wtt_status: str,
    cf_co2: float | None,
    cf_co2_status: str,
    cf_ch4: float | None,
    cf_ch4_status: str,
    cf_n2o: float | None,
    cf_n2o_status: str,
    c_slip: float | None,
    c_slip_status: str,
    requires_red_cert: bool,
    notes: str = "",
) -> dict[str, Any]:
    statuses = [lcv_status, wtt_status, cf_co2_status, cf_ch4_status, cf_n2o_status, c_slip_status]
    has_tbm_or_na = any(s in ("TBM", "not_available") for s in statuses)

    computed_ttw: float | None = None
    computed_wtw: float | None = None
    if (
        lcv is not None
        and cf_co2 is not None
        and cf_ch4_status in ("numeric", "not_applicable")
        and cf_n2o_status in ("numeric", "not_applicable")
        and c_slip_status in ("numeric", "not_applicable")
    ):
        ch4_val = 0.0 if cf_ch4 is None else cf_ch4
        n2o_val = 0.0 if cf_n2o is None else cf_n2o
        slip_val = 0.0 if c_slip is None else c_slip
        ttw_val, _ = fuel_wtw_gco2eq_per_mj(lcv, 0.0, cf_co2, ch4_val, n2o_val, slip_val)
        computed_ttw = round(ttw_val, 5)
        if wtt is not None:
            computed_wtw = round(wtt + ttw_val, 5)

    return {
        "pathway_id": pathway_id,
        "fuel_class": fuel_class,
        "pathway_name": pathway_name,
        "fuel_consumer_unit": fuel_consumer_unit,
        "lcv_mj_per_g": lcv,
        "lcv_status": lcv_status,
        "wtt_gco2eq_per_mj": wtt,
        "wtt_status": wtt_status,
        "cf_co2_g_per_g": cf_co2,
        "cf_co2_status": cf_co2_status,
        "cf_ch4_g_per_g": cf_ch4,
        "cf_ch4_status": cf_ch4_status,
        "cf_n2o_g_per_g": cf_n2o,
        "cf_n2o_status": cf_n2o_status,
        "c_slip_pct": c_slip,
        "c_slip_status": c_slip_status,
        "computed_ttw_gco2eq_per_mj": computed_ttw,
        "computed_wtw_gco2eq_per_mj": computed_wtw,
        "has_tbm_or_na": has_tbm_or_na,
        "requires_red_certification": requires_red_cert,
        "notes": notes,
        "legal_citation": "Reg (EU) 2023/1805 Annex II (OJ L 234 pp. 90-94)",
        "source_url": REG_URL,
    }


def build_annex2_default_factors() -> pd.DataFrame:
    """Table 2: Complete Regulation (EU) 2023/1805 Annex II default emission factors."""
    rows = [
        # Fossil fuels
        _annex2_row("fossil_hfo", "Fossil", "HFO (ISO 8217 Grades RME to RMK)", "ALL ICEs", 0.0405, "numeric", 13.5, "numeric", 3.114, "numeric", 0.00005, "numeric", 0.00018, "numeric", None, "not_applicable", False),
        _annex2_row("fossil_lfo", "Fossil", "LFO (ISO 8217 Grades RMA to RMD)", "ALL ICEs", 0.041, "numeric", 13.2, "numeric", 3.151, "numeric", 0.00005, "numeric", 0.00018, "numeric", None, "not_applicable", False),
        _annex2_row("fossil_mdo_mgo", "Fossil", "MDO / MGO (ISO 8217 Grades DMX to DMB)", "ALL ICEs", 0.0427, "numeric", 14.4, "numeric", 3.206, "numeric", 0.00005, "numeric", 0.00018, "numeric", None, "not_applicable", False),
        _annex2_row("fossil_lng_otto_ms", "Fossil", "LNG", "LNG Otto (dual fuel medium speed)", 0.0491, "numeric", 18.5, "numeric", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 3.1, "numeric", False, "C_slip at 50% engine load"),
        _annex2_row("fossil_lng_otto_ss", "Fossil", "LNG", "LNG Otto (dual fuel slow speed)", 0.0491, "numeric", 18.5, "numeric", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 1.7, "numeric", False, "C_slip at 50% engine load"),
        _annex2_row("fossil_lng_diesel_ss", "Fossil", "LNG", "LNG Diesel (dual fuel slow speed)", 0.0491, "numeric", 18.5, "numeric", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 0.2, "numeric", False, "C_slip at 50% engine load"),
        _annex2_row("fossil_lng_lbsi", "Fossil", "LNG", "LBSI", 0.0491, "numeric", 18.5, "numeric", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 2.6, "numeric", False, "C_slip at 50% engine load"),
        _annex2_row("fossil_lpg_butane", "Fossil", "LPG (Butane)", "ALL ICEs", 0.046, "numeric", 7.8, "numeric", 3.030, "numeric", None, "TBM", None, "TBM", None, "not_available", False, "TBM defaults to highest fossil class value unless demonstrated under Art. 10"),
        _annex2_row("fossil_lpg_propane", "Fossil", "LPG (Propane)", "ALL ICEs", 0.046, "numeric", 7.8, "numeric", 3.000, "numeric", None, "TBM", None, "TBM", None, "not_available", False, "TBM defaults to highest fossil class value unless demonstrated under Art. 10"),
        _annex2_row("fossil_h2_fc", "Fossil", "H2 (natural gas)", "Fuel Cells", 0.12, "numeric", 132.0, "numeric", 0.0, "numeric", 0.0, "numeric", None, "not_applicable", None, "not_applicable", False),
        _annex2_row("fossil_h2_ice", "Fossil", "H2 (natural gas)", "ICE", 0.12, "numeric", 132.0, "numeric", 0.0, "numeric", 0.0, "numeric", None, "TBM", None, "not_applicable", False),
        _annex2_row("fossil_nh3_fc", "Fossil", "NH3 (natural gas)", "Fuel Cells", 0.0186, "numeric", 121.0, "numeric", 0.0, "numeric", None, "not_available", None, "TBM", None, "not_available", False),
        _annex2_row("fossil_nh3_ice", "Fossil", "NH3 (natural gas)", "ICE", 0.0186, "numeric", 121.0, "numeric", 0.0, "numeric", None, "not_available", None, "TBM", None, "not_available", False),
        _annex2_row("fossil_methanol", "Fossil", "Methanol (natural gas)", "ALL ICEs", 0.0199, "numeric", 31.3, "numeric", 1.375, "numeric", None, "TBM", None, "TBM", None, "not_applicable", False),
        # Biofuels (RED II Annex III LCV and E - Cf_CO2/LCV WtT)
        _annex2_row("bio_ethanol", "Biofuels", "Ethanol (RED II pathways)", "ALL ICEs", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 1.913, "numeric", None, "TBM", None, "TBM", None, "not_applicable", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_diesel", "Biofuels", "Bio-diesel (RED II pathways)", "ALL ICEs", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 2.834, "numeric", None, "TBM", None, "TBM", None, "not_applicable", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_hvo", "Biofuels", "Hydrotreated Vegetable Oil (HVO) (RED II pathways)", "ALL ICEs", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 3.115, "numeric", 0.00005, "numeric", 0.00018, "numeric", None, "not_applicable", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_lng_otto_ms", "Biofuels", "Liquefied Bio-methane (Bio-LNG) (RED II pathways)", "LNG Otto (dual fuel medium speed)", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 3.1, "numeric", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_lng_otto_ss", "Biofuels", "Liquefied Bio-methane (Bio-LNG) (RED II pathways)", "LNG Otto (dual fuel slow speed)", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 1.7, "numeric", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_lng_diesel", "Biofuels", "Liquefied Bio-methane (Bio-LNG) (RED II pathways)", "LNG Diesel (dual fuels)", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 0.2, "numeric", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_lng_lbsi", "Biofuels", "Liquefied Bio-methane (Bio-LNG) (RED II pathways)", "LBSI", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 2.6, "numeric", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_methanol", "Biofuels", "Bio-methanol (RED II pathways)", "ALL ICEs", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 1.375, "numeric", None, "TBM", None, "TBM", None, "not_applicable", True, "LCV per Dir (EU) 2018/2001 Annex III (0.0199 MJ/g); WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_other", "Biofuels", "Other biofuels (RED II pathways)", "ALL ICEs", None, "RED_II_ANNEX_III", None, "RED_II_E_MINUS_CF_OVER_LCV", 3.115, "numeric", 0.00005, "numeric", 0.00018, "numeric", None, "not_applicable", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT = E - Cf_CO2/LCV"),
        _annex2_row("bio_h2_fc", "Biofuels", "Bio-H2 (RED II pathways)", "Fuel Cells", None, "RED_II_ANNEX_III", None, "not_available", 0.0, "numeric", 0.0, "numeric", 0.0, "numeric", None, "not_applicable", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT N/A in Annex II"),
        _annex2_row("bio_h2_ice", "Biofuels", "Bio-H2 (RED II pathways)", "ICE", None, "RED_II_ANNEX_III", None, "not_available", 0.0, "numeric", 0.0, "numeric", None, "TBM", None, "not_applicable", True, "LCV per Dir (EU) 2018/2001 Annex III; WtT N/A in Annex II"),
        # RFNBO - e-Fuels
        _annex2_row("rfnbo_e_diesel", "RFNBO - e-Fuels", "e-diesel", "ALL ICEs", 0.0427, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 3.206, "numeric", 0.00005, "numeric", 0.00018, "numeric", None, "not_applicable", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified"),
        _annex2_row("rfnbo_e_methanol", "RFNBO - e-Fuels", "e-methanol", "ALL ICEs", 0.0199, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 1.375, "numeric", None, "TBM", None, "TBM", None, "not_applicable", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified; TBM defaults to fossil class max unless certified"),
        _annex2_row("rfnbo_e_lng_otto_ms", "RFNBO - e-Fuels", "e-LNG", "LNG Otto (dual fuel medium speed)", 0.0491, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 3.1, "numeric", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified"),
        _annex2_row("rfnbo_e_lng_otto_ss", "RFNBO - e-Fuels", "e-LNG", "LNG Otto (dual fuel slow speed)", 0.0491, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 1.7, "numeric", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified"),
        _annex2_row("rfnbo_e_lng_diesel", "RFNBO - e-Fuels", "e-LNG", "LNG Diesel (dual fuels)", 0.0491, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 0.2, "numeric", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified"),
        _annex2_row("rfnbo_e_lng_lbsi", "RFNBO - e-Fuels", "e-LNG", "LBSI", 0.0491, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 2.750, "numeric", 0.0, "numeric", 0.00011, "numeric", 2.6, "numeric", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified"),
        _annex2_row("rfnbo_e_h2_fc", "RFNBO - e-Fuels", "e-H2", "Fuel Cells", 0.12, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 0.0, "numeric", 0.0, "numeric", 0.0, "numeric", None, "not_applicable", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified"),
        _annex2_row("rfnbo_e_h2_ice", "RFNBO - e-Fuels", "e-H2", "ICE", 0.12, "numeric", None, "RED_II_RFNBO_DELEGATED_ACT", 0.0, "numeric", 0.0, "numeric", None, "TBM", None, "not_applicable", True, "Eligible for RWD=2 in 2025-2033 if RED II RFNBO certified"),
        _annex2_row("rfnbo_e_nh3_fc", "RFNBO - e-Fuels", "e-NH3", "Fuel Cells", 0.0186, "numeric", None, "not_available", 0.0, "numeric", None, "not_available", None, "TBM", None, "not_available", True, "WtT and slip N/A in Annex II"),
        _annex2_row("rfnbo_e_nh3_ice", "RFNBO - e-Fuels", "e-NH3", "ICE", 0.0186, "numeric", None, "not_available", 0.0, "numeric", None, "not_available", None, "TBM", None, "not_available", True, "WtT and slip N/A in Annex II"),
        _annex2_row("rfnbo_e_lpg", "RFNBO - e-Fuels", "e-LPG", "Unspecified", None, "not_available", None, "not_available", None, "not_available", None, "not_available", None, "not_available", None, "not_available", True, "All numeric columns N/A in Annex II"),
        _annex2_row("rfnbo_e_dme", "RFNBO - e-Fuels", "e-DME", "Unspecified", None, "not_available", None, "not_available", None, "not_available", None, "not_available", None, "not_available", None, "not_applicable", True, "All numeric columns N/A in Annex II"),
        # Others
        _annex2_row("other_electricity_ops", "Others", "Electricity", "On-shore power supply (OPS)", None, "not_applicable", None, "EU_ENERGY_MIX_ZERO_IN_EQ1", None, "not_applicable", None, "not_applicable", None, "not_applicable", None, "not_applicable", False, "Annex I sets sum(E_k * CO2eq_electricity,k) to 0 in Equation (1) numerator"),
    ]
    return pd.DataFrame(rows)


def build_compliance_rules() -> pd.DataFrame:
    """Table 3: Structured machine-readable FuelEU Maritime regulatory rules and constants."""
    rules = [
        ("scope_gt_threshold", "scope", "Gross tonnage threshold for commercial ships", 5000.0, "GT", "Ships above 5,000 GT transporting passengers or cargo for commercial purposes", "Art. 2(1)", REG_URL),
        ("scope_intra_eu_and_berth_share", "scope", "Energy scope for intra-EU/EEA voyages and EU port stays", 1.0, "fraction", "100% of energy used at berth in EU/EEA ports and on intra-EU/EEA voyages", "Art. 2(1)(a)-(b)", REG_URL),
        ("scope_extra_eu_and_outermost_share", "scope", "Energy scope for extra-EU/EEA and outermost region voyages", 0.5, "fraction", "50% of energy used on voyages between an EU/EEA port and a third-country or outermost-region port", "Art. 2(1)(c)-(d)", REG_URL),
        ("ghgie_2020_reference", "targets", "2020 fleet reference GHG intensity", 91.16, "gCO2eq/MJ", "Baseline value from which Article 4(2) percentage reductions are calculated", "Art. 4(2)", REG_URL),
        ("gwp100_co2", "ghgie_formula", "GWP100 for CO2 (IPCC AR4 via RED II)", 1.0, "gCO2eq/gCO2", "Defined in Directive (EU) 2018/2001 Annex V Part C para 4", "Annex I", REG_URL),
        ("gwp100_ch4", "ghgie_formula", "GWP100 for CH4 (IPCC AR4 via RED II)", 25.0, "gCO2eq/gCH4", "Defined in Directive (EU) 2018/2001 Annex V Part C para 4", "Annex I", REG_URL),
        ("gwp100_n2o", "ghgie_formula", "GWP100 for N2O (IPCC AR4 via RED II)", 298.0, "gCO2eq/gN2O", "Defined in Directive (EU) 2018/2001 Annex V Part C para 4", "Annex I", REG_URL),
        ("rfnbo_reward_factor", "rfnbo", "RFNBO energy denominator multiplier (2025-2033)", 2.0, "multiplier", "RWD=2 applies from 1 Jan 2025 to 31 Dec 2033 in Annex I Equation (1) denominator", "Art. 5(1) & Annex I", REG_URL),
        ("rfnbo_subtarget_2034_share", "rfnbo", "Conditional RFNBO sub-target from 1 Jan 2034", 0.02, "fraction", "Applies from 1 Jan 2034 if 2031 fleet RFNBO share is below 1%, subject to Art. 5(4)-(5)", "Art. 5(3)", REG_URL),
        ("penalty_vlsfo_lcv_mj_per_t", "penalty", "Energy equivalence of 1 metric tonne VLSFO", 41000.0, "MJ/t", "Denominator constant in Annex IV Part B penalty formulas", "Annex IV Part B", REG_URL),
        ("penalty_eur_per_t_vlsfo", "penalty", "FuelEU GHG intensity deficit penalty rate", 2400.0, "EUR/t VLSFO-eq", "Penalty = |CB| / (GHGIE_actual * 41,000) * 2,400", "Art. 23(2) & Annex IV Part B(a)", REG_URL),
        ("penalty_consecutive_step", "penalty", "Annual surcharge increment for consecutive deficit periods", 0.1, "fraction/year", "Multiplier = 1 + (n - 1) / 10 for n >= 2 consecutive non-compliant periods", "Art. 23(2)", REG_URL),
        ("penalty_ops_eur_per_kwh", "ops", "OPS at-berth non-compliance penalty rate", 1.5, "EUR/kWh", "EUR 1.50 * established berth power demand (kW) * ceil(non-compliant hours); starts 2030", "Art. 6 & Art. 23(5)", REG_URL),
        ("ops_short_stay_exemption_hours", "ops", "Port stay exemption threshold for OPS obligation", 2.0, "hours", "Port calls of less than 2 hours are exempt from the OPS connection requirement", "Art. 6(5)(a)", REG_URL),
        ("banking_surplus_next_period", "flexibility", "Banking of verified compliance surplus", 1.0, "boolean_flag", "Verified surplus may be banked to the same ship for the following reporting period", "Art. 20(1)", REG_URL),
        ("borrowing_cap_pct_of_target", "flexibility", "Maximum advance compliance surplus borrowing cap", 0.02, "fraction", "Capped at 2% of GHGIE_target multiplied by ship energy consumption in scope", "Art. 20(2)(a)", REG_URL),
        ("borrowing_repayment_multiplier", "flexibility", "Borrowing next-period repayment multiplier", 1.1, "multiplier", "Borrowed advance compliance surplus is subtracted at 1.1x in the following reporting period", "Art. 20(2)", REG_URL),
        ("borrowing_consecutive_allowed", "flexibility", "Borrowing in two consecutive periods allowed", 0.0, "boolean_flag", "Borrowing is prohibited for two consecutive reporting periods", "Art. 20(2)(b)", REG_URL),
        ("pooling_min_ships", "pooling", "Minimum number of ships in a compliance pool", 2.0, "ships", "Two or more ships controlled by one or more companies may pool compliance balances", "Art. 21(1),(3)", REG_URL),
        ("pooling_max_pools_per_ship", "pooling", "Maximum GHG intensity pools per ship per reporting period", 1.0, "pools", "A ship may not be included in more than one GHG intensity pool in the same period", "Art. 21(1)", REG_URL),
        ("pooling_borrowing_allowed", "pooling", "Borrowing allowed while participating in a pool", 0.0, "boolean_flag", "Article 20(2) borrowing does not apply to a ship participating in a pool", "Art. 21(7)", REG_URL),
        ("pooling_total_cb_min", "pooling", "Minimum total pooled compliance balance", 0.0, "gCO2eq", "Total pool CB must be >= 0; deficit ships cannot worsen; surplus ships cannot turn negative", "Art. 21(4)", REG_URL),
        ("wind_reward_high_ratio", "wind", "Wind-assisted propulsion factor for P_wind/P_prop >= 0.15", 0.95, "multiplier", "Annex I reward factor: 0.99 (>=0.05), 0.97 (>=0.10), 0.95 (>=0.15)", "Annex I", REG_URL),
    ]
    return pd.DataFrame(
        rules,
        columns=[
            "rule_id",
            "category",
            "description",
            "numeric_value",
            "unit",
            "rule_detail",
            "legal_citation",
            "source_url",
        ],
    )


def build_corridor_charterer_archetypes() -> pd.DataFrame:
    """Table 4: Non-PII illustrative multi-charterer corridor shared-funding cases.

    Compares baseline VLSFO FuelEU Maritime penalties against pooling funds across
    charterers sharing a shipping corridor to cover the bio-methanol or e-methanol
    green premium. All numbers are computed directly by calculate_fueleu.py.
    """
    cases = [
        {
            "archetype_id": "rotterdam_shanghai_2026_emethanol",
            "corridor": "Rotterdam - Shanghai (container)",
            "voyage_scope": "extra_eu_50pct",
            "scope_factor": 0.5,
            "year": 2026,
            "baseline_vlsfo_tonnes": 24000.0,
            "vlsfo_price_eur_per_t": 550.0,
            "alt_fuel_name": "e-methanol",
            "alt_fuel_wtw_gco2eq_per_mj": 10.0,
            "alt_fuel_price_eur_per_t": 1250.0,
            "alt_fuel_is_rfnbo": True,
            "charterer_count": 5,
            "consecutive_deficit_periods": 1,
            "fuel_price_source": "IRENA & Methanol Institute (2021) pp. 4-5 (e-methanol bioenergy CO2 USD 800-1,600/t); EC Guidance Oct 2025 p. 49 (E=10 gCO2eq/MJ)",
        },
        {
            "archetype_id": "rotterdam_shanghai_2026_biomethanol",
            "corridor": "Rotterdam - Shanghai (container)",
            "voyage_scope": "extra_eu_50pct",
            "scope_factor": 0.5,
            "year": 2026,
            "baseline_vlsfo_tonnes": 24000.0,
            "vlsfo_price_eur_per_t": 550.0,
            "alt_fuel_name": "bio-methanol",
            "alt_fuel_wtw_gco2eq_per_mj": 15.0,
            "alt_fuel_price_eur_per_t": 700.0,
            "alt_fuel_is_rfnbo": False,
            "charterer_count": 5,
            "consecutive_deficit_periods": 1,
            "fuel_price_source": "IRENA & Methanol Institute (2021) pp. 4-5, 60 (bio-methanol USD 320-770/t; waste wood 5.3-22.6 gCO2eq/MJ)",
        },
        {
            "archetype_id": "rotterdam_singapore_2026_emethanol",
            "corridor": "Rotterdam - Singapore (container)",
            "voyage_scope": "extra_eu_50pct",
            "scope_factor": 0.5,
            "year": 2026,
            "baseline_vlsfo_tonnes": 18000.0,
            "vlsfo_price_eur_per_t": 550.0,
            "alt_fuel_name": "e-methanol",
            "alt_fuel_wtw_gco2eq_per_mj": 10.0,
            "alt_fuel_price_eur_per_t": 1250.0,
            "alt_fuel_is_rfnbo": True,
            "charterer_count": 4,
            "consecutive_deficit_periods": 1,
            "fuel_price_source": "IRENA & Methanol Institute (2021) pp. 4-5; EC Guidance Oct 2025 p. 49",
        },
        {
            "archetype_id": "rotterdam_gothenburg_2026_biomethanol",
            "corridor": "Rotterdam - Gothenburg (intra-EU feeder)",
            "voyage_scope": "intra_eu_100pct",
            "scope_factor": 1.0,
            "year": 2026,
            "baseline_vlsfo_tonnes": 6000.0,
            "vlsfo_price_eur_per_t": 550.0,
            "alt_fuel_name": "bio-methanol",
            "alt_fuel_wtw_gco2eq_per_mj": 15.0,
            "alt_fuel_price_eur_per_t": 700.0,
            "alt_fuel_is_rfnbo": False,
            "charterer_count": 3,
            "consecutive_deficit_periods": 1,
            "fuel_price_source": "IRENA & Methanol Institute (2021) pp. 4-5, 60",
        },
        {
            "archetype_id": "antwerp_new_york_2026_emethanol",
            "corridor": "Antwerp - New York (transatlantic container/Ro-Ro)",
            "voyage_scope": "extra_eu_50pct",
            "scope_factor": 0.5,
            "year": 2026,
            "baseline_vlsfo_tonnes": 14000.0,
            "vlsfo_price_eur_per_t": 550.0,
            "alt_fuel_name": "e-methanol",
            "alt_fuel_wtw_gco2eq_per_mj": 10.0,
            "alt_fuel_price_eur_per_t": 1250.0,
            "alt_fuel_is_rfnbo": True,
            "charterer_count": 4,
            "consecutive_deficit_periods": 1,
            "fuel_price_source": "IRENA & Methanol Institute (2021) pp. 4-5; EC Guidance Oct 2025 p. 49",
        },
        {
            "archetype_id": "rotterdam_shanghai_2030_emethanol",
            "corridor": "Rotterdam - Shanghai (container, 2030 -6% step)",
            "voyage_scope": "extra_eu_50pct",
            "scope_factor": 0.5,
            "year": 2030,
            "baseline_vlsfo_tonnes": 24000.0,
            "vlsfo_price_eur_per_t": 550.0,
            "alt_fuel_name": "e-methanol",
            "alt_fuel_wtw_gco2eq_per_mj": 10.0,
            "alt_fuel_price_eur_per_t": 1250.0,
            "alt_fuel_is_rfnbo": True,
            "charterer_count": 5,
            "consecutive_deficit_periods": 1,
            "fuel_price_source": "IRENA & Methanol Institute (2021) pp. 4-5; EC Guidance Oct 2025 p. 49; Reg (EU) 2023/1805 Art. 4(2)",
        },
    ]

    rows: list[dict[str, Any]] = []
    for c in cases:
        shares = [(f"Charterer {i + 1}", 1.0 / c["charterer_count"]) for i in range(c["charterer_count"])]
        res = calculate_corridor_shared_funding(
            year=c["year"],
            baseline_vlsfo_tonnes=c["baseline_vlsfo_tonnes"],
            scope_factor=c["scope_factor"],
            vlsfo_price_eur_per_t=c["vlsfo_price_eur_per_t"],
            alt_fuel_name=c["alt_fuel_name"],
            alt_fuel_lcv_mj_per_g=0.0199,
            alt_fuel_wtw_gco2eq_per_mj=c["alt_fuel_wtw_gco2eq_per_mj"],
            alt_fuel_price_eur_per_t=c["alt_fuel_price_eur_per_t"],
            alt_fuel_is_rfnbo=c["alt_fuel_is_rfnbo"],
            charterer_shares=shares,
            consecutive_deficit_periods=c["consecutive_deficit_periods"],
        )
        rows.append(
            {
                "archetype_id": c["archetype_id"],
                "corridor": c["corridor"],
                "voyage_scope": c["voyage_scope"],
                "scope_factor": c["scope_factor"],
                "year": c["year"],
                "charterer_count": c["charterer_count"],
                "baseline_vlsfo_tonnes": c["baseline_vlsfo_tonnes"],
                "vlsfo_price_eur_per_t": c["vlsfo_price_eur_per_t"],
                "alt_fuel_name": c["alt_fuel_name"],
                "alt_fuel_lcv_mj_per_g": 0.0199,
                "alt_fuel_wtw_gco2eq_per_mj": c["alt_fuel_wtw_gco2eq_per_mj"],
                "alt_fuel_price_eur_per_t": c["alt_fuel_price_eur_per_t"],
                "rfnbo_reward_factor": res["rfnbo_reward_factor"],
                "ghgie_target_gco2eq_per_mj": res["ghgie_target_gco2eq_per_mj"],
                "total_energy_in_scope_mj": res["total_energy_in_scope_mj"],
                "baseline_penalty_eur": res["baseline_penalty_eur"],
                "required_alt_energy_share_pct": res["required_alt_energy_share_pct"],
                "alt_fuel_tonnes_in_scope": res["alt_fuel_tonnes_in_scope"],
                "green_premium_eur": res["green_premium_eur"],
                "net_savings_vs_penalty_eur": res["net_savings_vs_penalty_eur"],
                "per_charterer_contribution_eur": round(res["green_premium_eur"] / c["charterer_count"], 2),
                "per_charterer_penalty_avoided_eur": round(res["baseline_penalty_eur"] / c["charterer_count"], 2),
                "physical_co2e_abated_tonnes": res["physical_co2e_abated_tonnes"],
                "net_cost_per_tco2e_abated_eur": res["net_cost_per_tco2e_abated_eur"],
                "fuel_price_source": c["fuel_price_source"],
                "source_url": IRENA_MI_URL,
            }
        )
    return pd.DataFrame(rows)


def _frictionless_type(dtype: Any) -> str:
    s = str(dtype)
    if "bool" in s:
        return "boolean"
    if "int" in s:
        return "integer"
    if "float" in s:
        return "number"
    return "string"


def export_table(df: pd.DataFrame, name: str) -> dict[str, Any]:
    csv_path = ROOT / "tables" / "csv" / f"{name}.csv"
    json_path = ROOT / "tables" / "json" / f"{name}.json"
    parquet_path = ROOT / "tables" / "parquet" / f"{name}.parquet"

    df.to_csv(csv_path, index=False)
    # Write JSON with NaN converted to None for clean RFC 8259 JSON
    records = json.loads(df.to_json(orient="records"))
    json_path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    df.to_parquet(parquet_path, index=False, engine="pyarrow")

    return {
        "name": name,
        "profile": "tabular-data-resource",
        "path": f"tables/csv/{name}.csv",
        "format": "csv",
        "mediatype": "text/csv",
        "encoding": "utf-8",
        "alternates": [
            {"format": "json", "path": f"tables/json/{name}.json", "mediatype": "application/json"},
            {"format": "parquet", "path": f"tables/parquet/{name}.parquet", "mediatype": "application/vnd.apache.parquet"},
        ],
        "row_count": int(len(df)),
        "schema": {
            "fields": [{"name": col, "type": _frictionless_type(df[col].dtype)} for col in df.columns]
        },
    }


def main() -> None:
    tables = {
        "fueleu_ghg_targets": build_ghg_targets(),
        "fueleu_annex2_default_factors": build_annex2_default_factors(),
        "fueleu_compliance_rules": build_compliance_rules(),
        "corridor_charterer_archetypes": build_corridor_charterer_archetypes(),
    }

    resources = []
    for name, df in tables.items():
        res = export_table(df, name)
        resources.append(res)
        print(f"Exported {name}: {len(df)} rows, {len(df.columns)} cols")

    dp = {
        "profile": "tabular-data-package",
        "name": "fueleu-maritime-open-data",
        "title": "FuelEU Maritime Year 2 Open Dataset (Regulation (EU) 2023/1805)",
        "description": "Versioned, machine-readable FuelEU Maritime reference tables (2025-2050 GHG intensity targets, Annex II default emission factors, compliance/penalty/pooling rules, and illustrative multi-charterer corridor shared-funding archetypes) with primary EUR-Lex and European Commission source links.",
        "version": "0.1.0",
        "created": "2026-12-23",
        "homepage": "https://github.com/co3org/Industrial-Decarbonization/tree/main/data/fueleu-maritime",
        "attribution": "Source: Carbon3 Data Hub, https://carbon3.net/data",
        "licenses": [
            {
                "name": "CC-BY-4.0",
                "title": "Creative Commons Attribution 4.0 International",
                "path": "https://creativecommons.org/licenses/by/4.0/",
            }
        ],
        "sources": [
            {
                "title": "Regulation (EU) 2023/1805 of 13 September 2023 (FuelEU Maritime, OJ L 234, 22.9.2023)",
                "path": REG_URL,
            },
            {
                "title": "European Commission DG MOVE, Guidance on the FuelEU Maritime Regulation (Version 08 October 2025)",
                "path": EC_GUIDANCE_URL,
            },
            {
                "title": "Directive (EU) 2018/2001 (Renewable Energy Directive II, Annex III, V, VI)",
                "path": RED2_URL,
            },
            {
                "title": "IRENA and Methanol Institute, Innovation Outlook: Renewable Methanol (2021)",
                "path": IRENA_MI_URL,
            },
        ],
        "resources": resources,
    }

    (ROOT / "datapackage.json").write_text(json.dumps(dp, indent=2) + "\n", encoding="utf-8")
    print("Wrote datapackage.json")


if __name__ == "__main__":
    main()
