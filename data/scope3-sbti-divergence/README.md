# Scope 3 Corporate Trajectory and Sector Divergence Open Dataset

A reproducible, developer-first open dataset and analysis toolkit examining multi-year corporate Scope 3 emissions trajectories across **961 companies** and **78 sectors** (11.602 Gt CO2e of latest disclosed Scope 3 emissions), grounded directly in Carbon3's free public Emissions API.

- **Live interactive leaderboard:** [Carbon3 Scope 3 Reality Check](https://carbon3.net/data/scope3-reality-check)
- **Free public API docs (no API key):** [Carbon3 Data Hub Emissions API](https://carbon3.net/data/api) ([OpenAPI v1 spec](https://carbon3.net/api/v1/openapi.json))
- **Version:** `0.1.0` (retrieved `2026-12-25`)
- **License:** [CC BY 4.0](LICENSE) (attribution: Carbon3 Data Hub, `https://carbon3.net/data`; individual company reports remain subject to each publisher's terms)

## Key Findings (2026-12-25 Snapshot)

Across the 961 multi-year Scope 3 trajectories passing Carbon3's outlier and primary-source quality filters:

- **Company-count split:** **398 rising** (41.4%, `> +2.0%`), **117 flat** (12.2%, `-2.0%` to `+2.0%`), and **446 falling** (46.4%, `< -2.0%`).
- **Volume-weighted reality:** Aggregate disclosed Scope 3 moved from **11.696 Gt CO2e** (baseline) to **11.602 Gt CO2e** (latest), a net change of **-94.04 Mt CO2e (-0.8%)**, showing that large absolute increases at major emitters offset most company-level reductions.
- **Company-count vs volume divergence in top sectors:**
  - **Financial Services** (21 companies, 1,573.1 Mt latest): 11 of 21 companies are falling (company median **-2.7%**), yet volume-weighted Scope 3 **rose +8.9%**.
  - **Technology Hardware and Equipment** (32 companies, 921.7 Mt latest): evenly split (15 rising, 15 falling, median **+0.3%**), yet volume-weighted Scope 3 **rose +6.4%**.
  - **Oil & Gas** (4 companies, 1,385.8 Mt latest): 3 of 4 rising (median **+4.2%**, volume-weighted **+4.2%**).
  - **Food and Staples Retailing** (8 companies, 314.5 Mt latest): 5 of 8 rising, 0 falling (median **+3.9%**, volume-weighted **+2.5%**).
  - **Electrical Equipment and Machinery** (39 companies, 1,600.6 Mt latest): 25 of 39 falling (median **-7.1%**, volume-weighted **-15.9%**).

## What Is Included

| Path | Description |
| --- | --- |
| `tables/{csv,json,parquet}/scope3_trajectory_snapshot.*` | 961 verified multi-year corporate Scope 3 trajectories (exact zero-drift parity across CSV, JSON, Parquet) |
| `tables/{csv,json,parquet}/sector_divergence_summary.*` | 78 sector-level divergence summaries reconciling mathematically to `scope3_trajectory_snapshot` |
| `fetch_and_analyze.py` | Pure-stdlib Python starter script for Carbon3's free public API (`--offline`, `--company`, `--sector`, `--json`) |
| `scope3_sbti_divergence_analysis.ipynb` | Executed reproducible Jupyter notebook (nbformat v4) walking from live API calls to sector divergence metrics |
| `datapackage.json` | Frictionless Tabular Data Package `v0.1.0` descriptor |
| `validate_divergence.py` | Automated parity, mathematical reconciliation, schema, and copy-guardrail validator |
| `tests/test_scope3_sbti_divergence.py` | `pytest` suite including offline unit tests, live API HTTP 200 smoke checks, and notebook execution |

## Quick Start

### 1. Query Carbon3's free public API with `curl` (no API key)

```bash
# Search a company by name (rate limit: 60 units/min per IP; name search = 3 units, slug lookup = 1 unit)
curl -s "https://carbon3.net/api/v1/emissions?company=Maersk&limit=2" | python3 -m json.tool

# Fetch a single company by slug (includes country, region, Scope 1/2/3 history, and source links)
curl -s "https://carbon3.net/api/v1/emissions/a-p-m-ller-m-rsk-a-s-maersk-b" | python3 -m json.tool

# Fetch the live Scope 3 Reality Check JSON payload
curl -s "https://carbon3.net/api/data/scope3-reality-check" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['generatedAt'], len(d['companies']), d['headline'])"
```

### 2. Run the pure-stdlib Python starter script

```bash
# Analyze live data directly from carbon3.net (zero external packages required)
python3 data/scope3-sbti-divergence/fetch_and_analyze.py --top 10

# Run deterministically offline against the bundled 2026-12-25 snapshot
python3 data/scope3-sbti-divergence/fetch_and_analyze.py --offline --top 10

# Filter to a sector as JSON
python3 data/scope3-sbti-divergence/fetch_and_analyze.py --offline --sector "Technology Hardware" --json

# Look up a specific company live via /api/v1/emissions
python3 data/scope3-sbti-divergence/fetch_and_analyze.py --company "NVIDIA" --limit 2
```

### 3. Verify parity, reconciliation, live API, and notebook execution

```bash
uv run --with pyarrow --with pandas python3 data/scope3-sbti-divergence/validate_divergence.py
uv run --with pyarrow --with pandas --with pytest --with nbformat --with nbclient --with ipykernel \
  pytest -q data/scope3-sbti-divergence/tests/test_scope3_sbti_divergence.py
```

## Methodology, Quality Filters, and Licensing Notes

- **Trajectory classification:** `rising` when `scope3_pct_change > +2.0%`, `flat` when `-2.0% <= scope3_pct_change <= +2.0%`, and `falling` when `scope3_pct_change < -2.0%`.
- **Outlier quarantine & primary sources:** Upstream Carbon3 filters exclude rows with Scope 3 changes of `>= +100%`, `<= -90%`, or zero latest Scope 3 (88 of 1,084 candidate multi-year rows quarantined as unverified unit slips or boundary restatements), and exclude 35 additional rows citing third-party aggregator domains so every remaining row links to a primary corporate sustainability report or filing host.
- **Disclosure caveats:** Corporate sustainability reports lag by 6 to 18 months, follow differing fiscal calendars, and occasionally restate historical baselines or expand Scope 3 category coverage. Always inspect the primary `source_url` before relying on a single company figure.
- **SBTi licensing boundary:** Bulk SBTi registry columns (`sbti_id`, target statuses, target years, FLAG flags) are intentionally omitted from the redistributed CC BY 4.0 tables in `tables/` pending explicit SBTi redistribution permission. For the live SBTi-linked leaderboard and target context, visit [carbon3.net/data/scope3-reality-check](https://carbon3.net/data/scope3-reality-check) or query the live public API at [carbon3.net/data/api](https://carbon3.net/data/api).
- **Neutrality note:** Carbon3 is neutral coordination infrastructure for shared funding of industrial decarbonization (buyers help pay for emissions reductions); Carbon3 does not claim compliance, SBTi, or AMI status.
