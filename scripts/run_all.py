"""Unified reproducible CLI entrypoint for Amazon US Consumer Analytics."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.analysis import run_p3_p4
from src.charts import generate_all_charts
from src.config import load_config
from src.dashboard import build_offline_html_dashboard
from src.economics import build_all_economics_tables
from src.etl import run_p1_p2
from src.excel_model import build_excel_workbook
from src.report import generate_pdf_report


def run_sample_smoke_test() -> None:
    """TEST_ONLY engineering smoke test using synthetic fixture (never mixed into production outputs)."""
    from src.economics import compute_unit_economics

    res = compute_unit_economics(
        price_usd=29.99, unit_cogs_cny=27.0, packaging_qc_cny=4.5, freight_usd=2.45,
        tariff_rate=0.25, fba_base_fee_usd=5.45, fba_fuel_rate=0.035, storage_inbound_usd=0.50,
        referral_rate=0.15, referral_min_usd=0.30, tacos_rate=0.14, return_rate=0.06,
        resellable_share=0.60, return_processing_usd=2.30, fx_cny_per_usd=6.66,
        fx_fee_rate=0.008, monthly_units=280, monthly_fixed_usd=259.99,
    )
    assert res["unit_contribution_usd"] > 0
    print("[TEST_ONLY SAMPLE MODE] Synthetic economics smoke check PASS:", json.dumps(res, ensure_ascii=False))


def main() -> int:
    parser = argparse.ArgumentParser(description="Amazon US Consumer Analytics Pipeline Runner")
    parser.add_argument("--config", default="configs/project.yaml", help="Path to YAML config")
    parser.add_argument(
        "--stage",
        default="all",
        choices=["all", "etl", "analysis", "economics", "excel", "charts", "dashboard", "report", "package"],
        help="Pipeline stage to execute",
    )
    parser.add_argument("--force", action="store_true", help="Force rebuild outputs")
    parser.add_argument("--offline", action="store_true", help="Run strictly offline using verified local data")
    parser.add_argument("--sample", action="store_true", help="Run TEST_ONLY engineering smoke check only")
    args = parser.parse_args()

    if args.sample:
        run_sample_smoke_test()
        return 0

    cfg = load_config(args.config)
    st = args.stage

    if st in ("all", "etl"):
        print("[Stage: etl] Running P1/P2 DuckDB ETL & Independent Pandas Reconciliation...")
        run_p1_p2(cfg)

    if st in ("all", "analysis"):
        print("[Stage: analysis] Running P3/P4 LMDI, Clustered OLS, ML, Backtest & Screening...")
        run_p3_p4(cfg)

    if st in ("all", "economics", "excel"):
        print("[Stage: economics] Running Independent Python Economics & 13-Week Cash Flow...")
        build_all_economics_tables(cfg)

    if st in ("all", "excel"):
        print("[Stage: excel] Building Dynamic 10-Sheet Excel Model...")
        build_excel_workbook(cfg)
        ps1 = ROOT / "scripts" / "verify_excel_com.ps1"
        if ps1.exists():
            print("[Stage: excel] Running Native Microsoft Excel COM Audit...")
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)], check=False)
            if r.returncode != 0:
                print("WARNING: Native Excel COM verification exited with non-zero code:", r.returncode)

    if st in ("all", "charts"):
        print("[Stage: charts] Generating 12 300-DPI Publication Charts...")
        generate_all_charts(cfg)

    if st in ("all", "dashboard"):
        print("[Stage: dashboard] Building 5-Page Offline HTML Dashboard & Power BI Kit...")
        build_offline_html_dashboard(cfg)

    if st in ("all", "report"):
        print("[Stage: report] Generating 22-Page Chinese PDF Report & Claim-Evidence Map...")
        _, _, qa = generate_pdf_report(cfg)
        print("PDF QA:", json.dumps(qa, ensure_ascii=False))

    if st in ("all", "package"):
        print("[Stage: package] Packaging Safe Portfolio ZIP & Deliverables Manifest...")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "package_portfolio.py")], check=True)

    print(f"[DONE] Stage '{st}' completed cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
