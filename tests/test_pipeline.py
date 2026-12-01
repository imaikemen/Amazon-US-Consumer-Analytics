"""Comprehensive pytest suite: Data Quality, SQL/Pandas Reconciliation, Statistics, Excel COM, PDF & Privacy."""
from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import pandas as pd
import pymupdf
import pytest

from src.config import load_config, resolve_path
from src.economics import compute_13week_cashflow, compute_unit_economics


ROOT = Path(__file__).resolve().parent.parent
CFG = load_config(ROOT / "configs" / "project.yaml")


def test_sql_qa_checks_all_pass():
    qa_df = pd.read_csv(ROOT / "evidence" / "mart_sql_qa_checks.csv")
    assert len(qa_df) >= 17
    assert (qa_df["status"] == "PASS").all(), f"Failed SQL QA:\n{qa_df[qa_df['status'] != 'PASS']}"


def test_duckdb_vs_pandas_reconciliation_exact():
    rec = pd.read_csv(ROOT / "docs" / "qa_reconciliation.csv")
    assert len(rec) >= 90
    assert (rec["status"] == "PASS").all()
    assert rec["diff"].abs().max() <= 0.05


def test_lmdi_growth_decomposition_zero_residual():
    lmdi = pd.read_csv(ROOT / "evidence" / "growth_decomposition.csv")
    assert len(lmdi) == 4
    assert lmdi["identity1_residual_usd"].abs().max() < 1e-4
    assert lmdi["identity2_residual_usd"].abs().max() < 1e-4


def test_cohort_right_censoring_masked():
    coh = pd.read_csv(ROOT / "evidence" / "mart_cohort_retention.csv")
    cens = coh[coh["is_right_censored"] == True]
    if not cens.empty:
        assert cens["retention_rate_pct"].isna().all()
    non_cens = coh[coh["is_right_censored"] == False]
    assert non_cens["retention_rate_pct"].between(0, 100).all()


def test_demographics_privacy_n30_gate():
    demo = pd.read_csv(ROOT / "evidence" / "mart_demographic_summary.csv")
    assert (demo["buyers"] >= 30).all()
    # Ensure no sensitive survey attributes were loaded into dim_consumer
    db_path = resolve_path(CFG, "duckdb_path")
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        cols = [r[0].lower() for r in con.execute("DESCRIBE dim_consumer").fetchall()]
    finally:
        con.close()
    for forbidden in ("race", "hispanic", "gender", "sexual", "diabetes", "wheelchair", "cigarettes", "marijuana", "alcohol"):
        assert not any(forbidden in c for c in cols), f"Sensitive field {forbidden} leaked into dim_consumer!"


def test_native_excel_com_audit_and_python_reconciliation():
    audit_p = ROOT / "logs" / "excel_com_audit.json"
    assert audit_p.exists()
    audit = json.loads(audit_p.read_text(encoding="utf-8-sig"))
    assert audit["sheet_count"] == 10
    assert audit["formula_count"] >= 800
    assert len(audit["formula_errors"]) == 0
    assert audit["checks_master_status"] == "ALL PASS"
    assert len(audit["five_input_linkage_tests"]) == 5
    assert all(t["linked"] for t in audit["five_input_linkage_tests"])

    py_sc = pd.read_csv(ROOT / "evidence" / "economics_scenarios.csv")
    xl_sc = pd.DataFrame(audit["scenarios_excel_cached"])
    m = py_sc.merge(xl_sc, on=["candidate_id", "scenario"], suffixes=("_py", "_xl"))
    assert len(m) == 15
    assert (m["unit_contribution_usd_py"] - m["unit_contribution_usd_xl"]).abs().max() < 0.005
    assert (m["monthly_operating_profit_usd_py"] - m["monthly_operating_profit_usd_xl"]).abs().max() < 0.05


def test_breakeven_guard_negative_contribution_synthetic_test_only():
    """TEST_ONLY synthetic fixture validating zero/negative contribution guard returns '不可达'."""
    res = compute_unit_economics(
        price_usd=10.0, unit_cogs_cny=50.0, packaging_qc_cny=5.0, freight_usd=3.0,
        tariff_rate=0.25, fba_base_fee_usd=5.0, fba_fuel_rate=0.035, storage_inbound_usd=0.5,
        referral_rate=0.15, referral_min_usd=0.30, tacos_rate=0.20, return_rate=0.10,
        resellable_share=0.5, return_processing_usd=2.5, fx_cny_per_usd=6.66,
        fx_fee_rate=0.008, monthly_units=100, monthly_fixed_usd=260.0,
    )
    assert res["unit_contribution_usd"] < 0
    assert res["breakeven_units"] == "不可达"


def test_13week_cashflow_positive_peak_synthetic_test_only():
    """TEST_ONLY synthetic fixture verifying 13-week working capital deficit logic."""
    cf, peak = compute_13week_cashflow(
        candidate_id="TEST_ONLY", moq_units=200, landed_unit_cost_usd=10.0,
        monthly_units=120, expected_net_rev_usd=24.0, per_unit_platform_and_ad_usd=11.0,
        monthly_fixed_usd=260.0,
    )
    assert len(cf) == 13
    assert peak > 2000.0


def test_pdf_report_page_limit_fonts_and_links():
    pdf_p = ROOT / "reports" / "Amazon_US_Consumer_Analytics.pdf"
    assert pdf_p.exists()
    doc = pymupdf.open(str(pdf_p))
    try:
        assert 20 <= len(doc) <= 25
        fonts = {f[3] for page in doc for f in page.get_fonts() if len(f) >= 4}
        assert any("YaHei" in f or "SimHei" in f for f in fonts)
        links = sum(len(page.get_links()) for page in doc)
        assert links >= 15
    finally:
        doc.close()


def test_offline_html_dashboard_no_cdn_no_pii():
    html_p = ROOT / "dashboard" / "html" / "index.html"
    js_p = ROOT / "dashboard" / "html" / "plotly.min.js"
    assert html_p.exists() and js_p.exists()
    txt = html_p.read_text(encoding="utf-8")
    assert "cdn.plot.ly" not in txt and "https://cdn." not in txt
    assert "./plotly.min.js" in txt
    assert re.search(r"\bR_[A-Za-z0-9]{15}\b", txt) is None


def test_claim_evidence_map_complete():
    cm = pd.read_csv(ROOT / "docs" / "claim_evidence_map.csv")
    assert len(cm) >= 10
    assert cm["evidence_tag"].isin(["observed_historical", "observed_snapshot", "proxy", "assumption", "derived"]).all()


def test_tableau_twbx_hyper_integrity_and_no_pii():
    import xml.etree.ElementTree as ET
    import zipfile

    twbx = ROOT / "dashboard" / "tableau" / "Amazon_US_Consumer_Analytics_McKinsey.twbx"
    assert twbx.exists()
    with zipfile.ZipFile(twbx, "r") as zf:
        names = zf.namelist()
        assert "Amazon_US_Consumer_Analytics_McKinsey.twb" in names
        hypers = [n for n in names if n.startswith("Data/Extracts/") and n.endswith(".hyper")]
        assert len(hypers) == 17
        xml_bytes = zf.read("Amazon_US_Consumer_Analytics_McKinsey.twb")
    root_el = ET.fromstring(xml_bytes)
    assert len(root_el.findall("./worksheets/worksheet")) == 17
    assert len(root_el.findall("./dashboards/dashboard")) == 5
    for csv_f in (ROOT / "dashboard" / "tableau" / "data").glob("*.csv"):
        txt = csv_f.read_text(encoding="utf-8", errors="ignore")
        assert re.search(r"\bR_[A-Za-z0-9]{15}\b", txt) is None


def test_visual_portfolio_landscape_pdf():
    pdf_p = ROOT / "reports" / "Amazon_US_Consumer_Analytics_Visual_Portfolio.pdf"
    assert pdf_p.exists()
    doc = pymupdf.open(str(pdf_p))
    try:
        assert len(doc) == 18
        for page in doc:
            assert page.rect.width > page.rect.height
        fonts = {f[3] for page in doc for f in page.get_fonts() if len(f) >= 4}
        assert any("YaHei" in f or "SimHei" in f for f in fonts)
        full_txt = "\n".join(p.get_text() for p in doc)
        assert "E: ableau" not in full_txt
        assert "E:\\tableau\\bin\\tabpublic.exe" in full_txt
    finally:
        doc.close()
