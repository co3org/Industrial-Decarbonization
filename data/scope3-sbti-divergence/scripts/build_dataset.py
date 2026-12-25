"""Build CSV, JSON, and Parquet tables for data/scope3-sbti-divergence/.

Usage:
    uv run --with pyarrow --with pandas python scripts/build_dataset.py [--input /path/to/reality-check.json]

If --input is omitted, fetches live JSON directly from:
    https://carbon3.net/api/data/scope3-reality-check

SBTi licensing note:
    Bulk SBTi registry columns (sbtiId, nearTermStatus, nearTermTargetYear,
    netZeroStatus, netZeroYear, hasFlagTarget) are intentionally omitted from
    the redistributed CC BY 4.0 tables. Developers who want the live SBTi-linked
    view can query https://carbon3.net/data/scope3-reality-check or the public
    Emissions API at https://carbon3.net/data/api directly.
"""
from __future__ import annotations

import argparse
import json
import statistics
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
LIVE_API_URL = "https://carbon3.net/api/data/scope3-reality-check"
DEFAULT_RETRIEVED_AT = "2026-12-25"


def sanitize_text(value: str) -> str:
    """Normalize em dashes to plain ASCII hyphens to satisfy repository copy guardrails."""
    return value.replace("\u2014", "-").strip()


def fetch_live_payload(url: str = LIVE_API_URL, timeout: int = 30) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "co3org-Industrial-Decarbonization-scope3-sbti-divergence/0.1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_snapshot_rows(payload: dict[str, Any], retrieved_at: str) -> list[dict[str, Any]]:
    companies = payload.get("companies", [])
    rows: list[dict[str, Any]] = []
    for c in companies:
        first_s3 = float(c["firstScope3T"])
        last_s3 = float(c["lastScope3T"])
        delta_s3 = round(last_s3 - first_s3, 6)
        # Keep integer representation clean when whole numbers
        if first_s3.is_integer():
            first_s3_val: int | float = int(first_s3)
        else:
            first_s3_val = round(first_s3, 6)
        if last_s3.is_integer():
            last_s3_val: int | float = int(last_s3)
        else:
            last_s3_val = round(last_s3, 6)
        if float(delta_s3).is_integer():
            delta_val: int | float = int(delta_s3)
        else:
            delta_val = delta_s3

        pct_change = round(((last_s3 - first_s3) / first_s3) * 100.0, 1)
        if pct_change > 2.0:
            trajectory = "rising"
        elif pct_change < -2.0:
            trajectory = "falling"
        else:
            trajectory = "flat"

        slug = str(c["slug"]).strip()
        rows.append(
            {
                "company": sanitize_text(str(c["name"])),
                "slug": slug,
                "sector": sanitize_text(str(c["sector"])),
                "primary_category": str(c.get("primaryCategory") or "other").strip(),
                "baseline_year": int(c["firstYear"]),
                "baseline_scope3_tco2e": first_s3_val,
                "latest_year": int(c["lastYear"]),
                "latest_scope3_tco2e": last_s3_val,
                "years_disclosed": int(c["yearsDisclosed"]),
                "scope3_delta_tco2e": delta_val,
                "scope3_pct_change": pct_change,
                "trajectory": trajectory,
                "source_url": str(c["sourceUrl"]).strip(),
                "datahub_url": f"https://carbon3.net/data/companies/{slug}",
                "retrieved_at": retrieved_at,
            }
        )

    # Deterministic sort: highest latest Scope 3 descending, then slug ascending
    rows.sort(key=lambda r: (-float(r["latest_scope3_tco2e"]), r["slug"]))
    return rows


def build_sector_summary_rows(snapshot_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in snapshot_rows:
        grouped.setdefault(row["sector"], []).append(row)

    summary_rows: list[dict[str, Any]] = []
    for sector, rows in grouped.items():
        total = len(rows)
        rising = sum(1 for r in rows if r["trajectory"] == "rising")
        flat = sum(1 for r in rows if r["trajectory"] == "flat")
        falling = sum(1 for r in rows if r["trajectory"] == "falling")
        pcts = [float(r["scope3_pct_change"]) for r in rows]
        med_pct = round(float(statistics.median(pcts)), 1)

        total_base = round(sum(float(r["baseline_scope3_tco2e"]) for r in rows), 6)
        total_latest = round(sum(float(r["latest_scope3_tco2e"]) for r in rows), 6)
        total_delta = round(total_latest - total_base, 6)
        vol_weighted_pct = round((total_delta / total_base) * 100.0, 1) if total_base > 0 else 0.0

        summary_rows.append(
            {
                "sector": sector,
                "total_companies": total,
                "rising_count": rising,
                "flat_count": flat,
                "falling_count": falling,
                "rising_pct": round((rising / total) * 100.0, 1),
                "flat_pct": round((flat / total) * 100.0, 1),
                "falling_pct": round((falling / total) * 100.0, 1),
                "median_pct_change": med_pct,
                "total_baseline_scope3_tco2e": int(total_base) if total_base.is_integer() else total_base,
                "total_latest_scope3_tco2e": int(total_latest) if total_latest.is_integer() else total_latest,
                "total_delta_tco2e": int(total_delta) if total_delta.is_integer() else total_delta,
                "volume_weighted_pct_change": vol_weighted_pct,
            }
        )

    summary_rows.sort(key=lambda r: (-float(r["total_latest_scope3_tco2e"]), r["sector"]))
    return summary_rows


def write_table(name: str, rows: list[dict[str, Any]], float_cols: set[str], int_cols: set[str]) -> None:
    csv_path = ROOT / "tables" / "csv" / f"{name}.csv"
    json_path = ROOT / "tables" / "json" / f"{name}.json"
    pq_path = ROOT / "tables" / "parquet" / f"{name}.parquet"

    for p in (csv_path, json_path, pq_path):
        p.parent.mkdir(parents=True, exist_ok=True)

    # JSON
    json_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # DataFrame with explicit dtypes for exact CSV/Parquet parity
    df = pd.DataFrame(rows)
    for col in int_cols:
        df[col] = df[col].astype("int64")
    for col in float_cols:
        df[col] = df[col].astype("float64")

    # CSV
    df.to_csv(csv_path, index=False, lineterminator="\n")

    # Parquet with explicit Arrow schema
    fields = []
    for col in df.columns:
        if col in int_cols:
            fields.append(pa.field(col, pa.int64()))
        elif col in float_cols:
            fields.append(pa.field(col, pa.float64()))
        else:
            fields.append(pa.field(col, pa.string()))
    table = pa.Table.from_pandas(df, schema=pa.schema(fields), preserve_index=False)
    pq.write_table(table, pq_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build scope3-sbti-divergence tables.")
    parser.add_argument("--input", type=Path, default=None, help="Optional local JSON file from /api/data/scope3-reality-check")
    parser.add_argument("--retrieved-at", default=DEFAULT_RETRIEVED_AT, help="ISO date YYYY-MM-DD")
    args = parser.parse_args()

    if args.input is not None:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
    else:
        payload = fetch_live_payload()

    retrieved_at = args.retrieved_at
    if payload.get("generatedAt") and args.retrieved_at == DEFAULT_RETRIEVED_AT:
        retrieved_at = str(payload["generatedAt"])[:10]

    snapshot_rows = build_snapshot_rows(payload, retrieved_at=retrieved_at)
    sector_rows = build_sector_summary_rows(snapshot_rows)

    write_table(
        "scope3_trajectory_snapshot",
        snapshot_rows,
        float_cols={"baseline_scope3_tco2e", "latest_scope3_tco2e", "scope3_delta_tco2e", "scope3_pct_change"},
        int_cols={"baseline_year", "latest_year", "years_disclosed"},
    )
    write_table(
        "sector_divergence_summary",
        sector_rows,
        float_cols={
            "rising_pct",
            "flat_pct",
            "falling_pct",
            "median_pct_change",
            "total_baseline_scope3_tco2e",
            "total_latest_scope3_tco2e",
            "total_delta_tco2e",
            "volume_weighted_pct_change",
        },
        int_cols={"total_companies", "rising_count", "flat_count", "falling_count"},
    )

    print(
        f"Built scope3_trajectory_snapshot ({len(snapshot_rows)} rows) and "
        f"sector_divergence_summary ({len(sector_rows)} rows) for {retrieved_at}."
    )


if __name__ == "__main__":
    main()
