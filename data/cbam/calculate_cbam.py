"""Reference EU CBAM certificate cost calculator (Regulation (EU) 2023/956).

Matches C3 CTO's CBAM 2026 Bill Estimator v2 (schema v2.1.0) to the exact cent.
Standard-library only.
"""
from __future__ import annotations

CBAM_FACTOR = {2026: 0.975, 2027: 0.95, 2028: 0.9, 2029: 0.775, 2030: 0.515, 2031: 0.39, 2032: 0.265, 2033: 0.14, 2034: 0.0}
CSCF = 1.0  # Commission Implementing Decision (EU) 2026/1862 (100% for 2026-2030)
EXEMPT_ORIGINS = {"exempt", "iceland", "liechtenstein", "norway", "switzerland", "is", "li", "no", "ch"}


def cbam_markup(sector: str, year: int) -> float:
    """Statutory default-value mark-up under Implementing Regulation (EU) 2026/1740."""
    if sector.strip().lower() in ("fertilisers", "fertilizers"):
        return 0.01
    return 0.10 if year <= 2026 else (0.20 if year == 2027 else 0.30)


def quarterly_holding_eur(annual_bill_eur: float) -> float:
    """50% quarterly holding requirement from 2027 (Reg (EU) 2025/2083 Art. 22(2))."""
    return round(0.50 * (max(0.0, float(annual_bill_eur)) / 4.0), 2)


def calculate_cbam(
    tonnes: float,
    see_tco2e_per_t: float,
    benchmark_tco2e_per_t: float | None,
    year: int,
    cbam_price_eur: float,
    origin_carbon_price_eur: float = 0.0,
    markup_rate: float = 0.0,
    origin: str | None = None,
) -> dict[str, float]:
    """Calculate CBAM embedded emissions, deductions, certificates, and cash liability (EUR)."""
    if origin and origin.strip().lower() in EXEMPT_ORIGINS:
        return {"effective_see": 0.0, "fad_per_t": 0.0, "embedded_tco2e": 0.0, "free_allocation_tco2e": 0.0, "certificates": 0.0, "cost_eur": 0.0}
    t = max(0.0, float(tonnes))
    see = max(0.0, float(see_tco2e_per_t))
    effective_see = see * (1.0 + max(0.0, float(markup_rate)))
    fad = 0.0 if benchmark_tco2e_per_t is None else CBAM_FACTOR.get(year, 0.0) * CSCF * max(0.0, float(benchmark_tco2e_per_t))
    ce = max(0.0, effective_see - fad)
    base_ce = max(0.0, see - fad)
    markup_ce = max(0.0, ce - base_ce)
    price = max(0.0, float(cbam_price_eur))
    origin_cp = max(0.0, float(origin_carbon_price_eur))
    # Origin carbon price credits only un-marked-up chargeable emissions; mark-up pays full ETS price
    cost_eur = t * (base_ce * max(0.0, price - origin_cp) + markup_ce * price)
    return {
        "effective_see": round(effective_see, 4),
        "fad_per_t": round(fad, 4),
        "embedded_tco2e": round(effective_see * t, 3),
        "free_allocation_tco2e": round(fad * t, 3),
        "certificates": round(ce * t, 4),
        "cost_eur": round(cost_eur, 2),
    }
