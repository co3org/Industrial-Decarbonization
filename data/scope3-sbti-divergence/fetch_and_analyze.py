"""Starter script for Carbon3's free public Emissions API and Scope 3 divergence analysis.

Pure Python standard library (zero third-party dependencies). Queries Carbon3's free,
no-API-key public endpoints:
  - Scope 3 Reality Check leaderboard: https://carbon3.net/api/data/scope3-reality-check
  - Company Emissions API (v1):        https://carbon3.net/api/v1/emissions?company=<query>
  - OpenAPI spec & docs:               https://carbon3.net/data/api

Examples:
    # Live sector divergence summary from Carbon3's public API
    python3 fetch_and_analyze.py --top 10

    # Offline deterministic analysis against the bundled 2026-12-25 snapshot
    python3 fetch_and_analyze.py --offline --top 10

    # Filter to a single sector and emit machine-readable JSON
    python3 fetch_and_analyze.py --offline --sector "Financial Services" --json

    # Look up a specific company live via /api/v1/emissions (no API key needed)
    python3 fetch_and_analyze.py --company "Maersk" --limit 3
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REALITY_CHECK_API = "https://carbon3.net/api/data/scope3-reality-check"
EMISSIONS_V1_API = "https://carbon3.net/api/v1/emissions"
DEFAULT_SNAPSHOT_CSV = ROOT / "tables" / "csv" / "scope3_trajectory_snapshot.csv"
USER_AGENT = "co3org-Industrial-Decarbonization-scope3-sbti-divergence/0.1.0"


def http_get_json(url: str, timeout: int = 30, max_retries: int = 3) -> dict[str, Any]:
    """Fetch JSON with polite rate-limit (HTTP 429) and transient error backoff."""
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    for attempt in range(1, max_retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < max_retries:
                retry_after = exc.headers.get("Retry-After")
                delay = float(retry_after) if retry_after and retry_after.isdigit() else 2.0 * attempt
                time.sleep(min(delay, 15.0))
                continue
            if 500 <= exc.code < 600 and attempt < max_retries:
                time.sleep(1.5 * attempt)
                continue
            raise
        except urllib.error.URLError:
            if attempt < max_retries:
                time.sleep(1.5 * attempt)
                continue
            raise
    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts")


def query_company_emissions(company: str, limit: int = 5) -> dict[str, Any]:
    """Query Carbon3's free public /api/v1/emissions endpoint by company name."""
    params = urllib.parse.urlencode({"company": company, "limit": max(1, min(limit, 25))})
    return http_get_json(f"{EMISSIONS_V1_API}?{params}")


def load_offline_snapshot(csv_path: Path = DEFAULT_SNAPSHOT_CSV) -> list[dict[str, Any]]:
    """Load the bundled Scope 3 trajectory snapshot from CSV."""
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        for raw in csv.DictReader(fh):
            rows.append(
                {
                    "company": raw["company"],
                    "slug": raw["slug"],
                    "sector": raw["sector"],
                    "primary_category": raw["primary_category"],
                    "baseline_year": int(raw["baseline_year"]),
                    "baseline_scope3_tco2e": float(raw["baseline_scope3_tco2e"]),
                    "latest_year": int(raw["latest_year"]),
                    "latest_scope3_tco2e": float(raw["latest_scope3_tco2e"]),
                    "years_disclosed": int(raw["years_disclosed"]),
                    "scope3_delta_tco2e": float(raw["scope3_delta_tco2e"]),
                    "scope3_pct_change": float(raw["scope3_pct_change"]),
                    "trajectory": raw["trajectory"],
                    "source_url": raw["source_url"],
                    "datahub_url": raw["datahub_url"],
                    "retrieved_at": raw["retrieved_at"],
                }
            )
    return rows


def load_live_trajectories() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fetch live multi-year Scope 3 trajectories from /api/data/scope3-reality-check."""
    payload = http_get_json(REALITY_CHECK_API)
    retrieved_at = str(payload.get("generatedAt", ""))[:10]
    rows: list[dict[str, Any]] = []
    for c in payload.get("companies", []):
        first_s3 = float(c["firstScope3T"])
        last_s3 = float(c["lastScope3T"])
        delta_s3 = round(last_s3 - first_s3, 6)
        pct_change = round(((last_s3 - first_s3) / first_s3) * 100.0, 1)
        trajectory = "rising" if pct_change > 2.0 else ("falling" if pct_change < -2.0 else "flat")
        slug = str(c["slug"]).strip()
        rows.append(
            {
                "company": str(c["name"]).replace("\u2014", "-").strip(),
                "slug": slug,
                "sector": str(c["sector"]).replace("\u2014", "-").strip(),
                "primary_category": str(c.get("primaryCategory") or "other").strip(),
                "baseline_year": int(c["firstYear"]),
                "baseline_scope3_tco2e": first_s3,
                "latest_year": int(c["lastYear"]),
                "latest_scope3_tco2e": last_s3,
                "years_disclosed": int(c["yearsDisclosed"]),
                "scope3_delta_tco2e": delta_s3,
                "scope3_pct_change": pct_change,
                "trajectory": trajectory,
                "source_url": str(c["sourceUrl"]).strip(),
                "datahub_url": f"https://carbon3.net/data/companies/{slug}",
                "retrieved_at": retrieved_at,
            }
        )
    return rows, payload


def compute_divergence_summary(
    rows: list[dict[str, Any]], sector_filter: str | None = None
) -> dict[str, Any]:
    """Compute overall and sector-by-sector Scope 3 divergence metrics."""
    if sector_filter:
        needle = sector_filter.lower()
        filtered = [r for r in rows if needle in r["sector"].lower()]
    else:
        filtered = list(rows)

    total = len(filtered)
    if total == 0:
        return {
            "total_companies": 0,
            "rising_count": 0,
            "flat_count": 0,
            "falling_count": 0,
            "rising_pct": 0.0,
            "flat_pct": 0.0,
            "falling_pct": 0.0,
            "median_pct_change": 0.0,
            "total_baseline_scope3_tco2e": 0.0,
            "total_latest_scope3_tco2e": 0.0,
            "total_delta_tco2e": 0.0,
            "volume_weighted_pct_change": 0.0,
            "sectors": [],
        }

    rising = sum(1 for r in filtered if r["trajectory"] == "rising")
    flat = sum(1 for r in filtered if r["trajectory"] == "flat")
    falling = sum(1 for r in filtered if r["trajectory"] == "falling")
    tot_base = round(sum(float(r["baseline_scope3_tco2e"]) for r in filtered), 6)
    tot_last = round(sum(float(r["latest_scope3_tco2e"]) for r in filtered), 6)
    tot_delta = round(tot_last - tot_base, 6)

    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in filtered:
        grouped.setdefault(r["sector"], []).append(r)

    sector_rows: list[dict[str, Any]] = []
    for sector, s_rows in grouped.items():
        n = len(s_rows)
        s_rising = sum(1 for r in s_rows if r["trajectory"] == "rising")
        s_flat = sum(1 for r in s_rows if r["trajectory"] == "flat")
        s_falling = sum(1 for r in s_rows if r["trajectory"] == "falling")
        s_base = round(sum(float(r["baseline_scope3_tco2e"]) for r in s_rows), 6)
        s_last = round(sum(float(r["latest_scope3_tco2e"]) for r in s_rows), 6)
        s_delta = round(s_last - s_base, 6)
        sector_rows.append(
            {
                "sector": sector,
                "total_companies": n,
                "rising_count": s_rising,
                "flat_count": s_flat,
                "falling_count": s_falling,
                "rising_pct": round((s_rising / n) * 100.0, 1),
                "flat_pct": round((s_flat / n) * 100.0, 1),
                "falling_pct": round((s_falling / n) * 100.0, 1),
                "median_pct_change": round(
                    float(statistics.median(float(r["scope3_pct_change"]) for r in s_rows)), 1
                ),
                "total_baseline_scope3_tco2e": s_base,
                "total_latest_scope3_tco2e": s_last,
                "total_delta_tco2e": s_delta,
                "volume_weighted_pct_change": round((s_delta / s_base) * 100.0, 1) if s_base > 0 else 0.0,
            }
        )

    sector_rows.sort(key=lambda r: (-r["total_latest_scope3_tco2e"], r["sector"]))

    return {
        "total_companies": total,
        "rising_count": rising,
        "flat_count": flat,
        "falling_count": falling,
        "rising_pct": round((rising / total) * 100.0, 1),
        "flat_pct": round((flat / total) * 100.0, 1),
        "falling_pct": round((falling / total) * 100.0, 1),
        "median_pct_change": round(
            float(statistics.median(float(r["scope3_pct_change"]) for r in filtered)), 1
        ),
        "total_baseline_scope3_tco2e": tot_base,
        "total_latest_scope3_tco2e": tot_last,
        "total_delta_tco2e": tot_delta,
        "volume_weighted_pct_change": round((tot_delta / tot_base) * 100.0, 1) if tot_base > 0 else 0.0,
        "sectors": sector_rows,
    }


def format_text_report(summary: dict[str, Any], top_n: int, mode_label: str) -> str:
    lines = [
        f"Scope 3 Trajectory & Sector Divergence ({mode_label})",
        "Source: Carbon3 Data Hub (https://carbon3.net/data/scope3-reality-check | https://carbon3.net/data/api)",
        "-" * 88,
        (
            f"Companies: {summary['total_companies']} | "
            f"Rising (>+2%): {summary['rising_count']} ({summary['rising_pct']}%) | "
            f"Flat (-2%..+2%): {summary['flat_count']} ({summary['flat_pct']}%) | "
            f"Falling (<-2%): {summary['falling_count']} ({summary['falling_pct']}%)"
        ),
        (
            f"Latest Scope 3 total: {summary['total_latest_scope3_tco2e'] / 1e9:.3f} Gt CO2e | "
            f"Delta vs baseline: {summary['total_delta_tco2e'] / 1e6:+.2f} Mt CO2e "
            f"(volume-weighted {summary['volume_weighted_pct_change']:+.1f}%, "
            f"company median {summary['median_pct_change']:+.1f}%)"
        ),
        "",
        f"Top {min(top_n, len(summary['sectors']))} sectors by latest disclosed Scope 3 volume:",
        f"{'Sector':42s} {'N':>4s} {'Rise%':>6s} {'Med%':>7s} {'Vol%':>7s} {'Latest Mt':>10s}",
    ]
    for s in summary["sectors"][:top_n]:
        name = s["sector"]
        if len(name) > 40:
            name = name[:37] + "..."
        lines.append(
            f"{name:42s} {s['total_companies']:4d} {s['rising_pct']:6.1f} "
            f"{s['median_pct_change']:+7.1f} {s['volume_weighted_pct_change']:+7.1f} "
            f"{s['total_latest_scope3_tco2e'] / 1e6:10.1f}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Query Carbon3's free public Emissions API and analyze Scope 3 divergence."
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Read the bundled CSV snapshot instead of calling carbon3.net live.",
    )
    parser.add_argument(
        "--company",
        type=str,
        default=None,
        help="Query /api/v1/emissions?company=<query> directly (live API call).",
    )
    parser.add_argument("--limit", type=int, default=5, help="Max results for --company (1-25).")
    parser.add_argument("--sector", type=str, default=None, help="Case-insensitive sector substring filter.")
    parser.add_argument("--top", type=int, default=15, help="Number of sectors to print in table mode.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON instead of text.")
    args = parser.parse_args(argv)

    if args.company:
        result = query_company_emissions(args.company, limit=args.limit)
        if args.as_json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(f"Carbon3 Data Hub /api/v1/emissions search for {args.company!r} (matches: {result.get('total_matches', 0)})")
            for item in result.get("results", []):
                comp = item.get("company", {})
                em = item.get("emissions", [])
                latest = em[0] if em else {}
                print(
                    f"- {comp.get('name')} ({comp.get('sector')}, {comp.get('country')}) | "
                    f"Latest year: {latest.get('year')} | Scope 3: {latest.get('scope3_tco2e')} tCO2e | "
                    f"{item.get('datahub_url')}"
                )
        return 0

    if args.offline:
        rows = load_offline_snapshot()
        mode_label = f"offline snapshot {rows[0]['retrieved_at'] if rows else 'empty'}"
    else:
        rows, _ = load_live_trajectories()
        mode_label = f"live API {rows[0]['retrieved_at'] if rows else 'empty'}"

    summary = compute_divergence_summary(rows, sector_filter=args.sector)
    if args.as_json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(format_text_report(summary, top_n=args.top, mode_label=mode_label))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
