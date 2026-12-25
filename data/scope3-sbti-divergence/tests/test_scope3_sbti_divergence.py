"""Verification suite for data/scope3-sbti-divergence/.

Verifies:
1. Exact CSV / JSON / Parquet parity with zero drift.
2. Row-level trajectory consistency and exact sector reconciliation.
3. Frictionless datapackage.json metadata and schema alignment.
4. Offline deterministic CLI behavior of fetch_and_analyze.py.
5. Live HTTP 200 smoke checks against Carbon3's free public Emissions API.
6. End-to-end execution of scope3_sbti_divergence_analysis.ipynb.
7. Strict repository copy guardrails across every file in data/scope3-sbti-divergence/.
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import nbformat
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import fetch_and_analyze as fa
from validate_divergence import (
    TABLES,
    check_datapackage,
    check_format_parity,
    check_guardrails,
    check_sector_reconciliation,
    check_snapshot_consistency,
)


def test_csv_json_parquet_exact_parity() -> None:
    assert check_format_parity() == []
    for name in TABLES:
        csv_df = pd.read_csv(ROOT / "tables" / "csv" / f"{name}.csv")
        pq_df = pd.read_parquet(ROOT / "tables" / "parquet" / f"{name}.parquet")
        assert len(csv_df) == len(pq_df) > 0


def test_snapshot_and_sector_reconciliation() -> None:
    assert check_snapshot_consistency() == []
    assert check_sector_reconciliation() == []


def test_datapackage_descriptor() -> None:
    assert check_datapackage() == []


def test_guardrail_lint_zero_violations() -> None:
    assert check_guardrails() == []


def test_offline_starter_script_cli_and_math() -> None:
    rows = fa.load_offline_snapshot()
    assert len(rows) == 961
    summary = fa.compute_divergence_summary(rows)
    assert summary["total_companies"] == 961
    assert summary["rising_count"] + summary["flat_count"] + summary["falling_count"] == 961
    assert len(summary["sectors"]) == 78

    proc = subprocess.run(
        [sys.executable, str(ROOT / "fetch_and_analyze.py"), "--offline", "--sector", "Financial Services", "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    parsed = json.loads(proc.stdout)
    assert parsed["total_companies"] >= 21
    assert sum(s["total_companies"] for s in parsed["sectors"]) == parsed["total_companies"]
    fin = [s for s in parsed["sectors"] if s["sector"] == "Financial Services"]
    assert len(fin) == 1 and fin[0]["total_companies"] == 21


def test_live_carbon3_public_api_smoke() -> None:
    """Verify Carbon3's free public API endpoints return HTTP 200 without an API key."""
    urls = [
        "https://carbon3.net/data/api",
        "https://carbon3.net/api/v1/openapi.json",
        "https://carbon3.net/api/v1/emissions?company=Maersk&limit=1",
        "https://carbon3.net/api/data/scope3-reality-check",
    ]
    for url in urls:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "co3org-Industrial-Decarbonization-pytest/0.1.0"},
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            assert resp.status == 200, f"Expected HTTP 200 from {url}, got {resp.status}"
            body = resp.read(2048)
            assert len(body) > 50, f"Empty body from {url}"


def test_notebook_valid_and_executes_cleanly() -> None:
    nb_path = ROOT / "scope3_sbti_divergence_analysis.ipynb"
    assert nb_path.exists()
    nb = nbformat.read(nb_path, as_version=4)
    assert nb.nbformat == 4
    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    assert len(code_cells) >= 5
    # Verify bundled outputs are present and error-free
    for cell in code_cells:
        assert len(cell.get("outputs", [])) > 0, "Expected executed outputs in bundled notebook"
        for out in cell["outputs"]:
            assert out.get("output_type") != "error", f"Notebook cell had error output: {out}"

    # Execute every code cell cleanly in an isolated namespace
    ns: dict[str, object] = {}
    orig_cwd = Path.cwd()
    import os
    os.chdir(ROOT)
    try:
        for cell in code_cells:
            exec(compile(cell.source, "<notebook>", "exec"), ns)
    finally:
        os.chdir(orig_cwd)
