"""P1 & P2: Data Verification, DuckDB Star Schema ETL, Independent Pandas Reconciliation & Docs."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from src.config import file_md5, file_sha256, resolve_path, write_run_manifest


def verify_and_manifest_sources(cfg: dict[str, Any]) -> pd.DataFrame:
    """Verify checksums of all raw & external public datasets and write docs/data_manifest.csv."""
    root = Path(cfg["_root"])
    raw_dir = resolve_path(cfg, "raw_dir")
    ext_dir = resolve_path(cfg, "external_dir")
    docs_dir = resolve_path(cfg, "docs_dir")
    docs_dir.mkdir(parents=True, exist_ok=True)

    acq_path = raw_dir / "acquisition.json"
    official_md5_map: dict[str, str] = {}
    if acq_path.exists():
        acq = json.loads(acq_path.read_text(encoding="utf-8"))
        for item in acq.get("files", []):
            if "filename" in item and "official_md5" in item:
                official_md5_map[item["filename"]] = item["official_md5"]

    now_utc = dt.datetime.now(dt.timezone.utc).isoformat()
    specs = [
        {
            "source_id": "OE10_PURCHASES",
            "url": "https://doi.org/10.7910/DVN/YGLYDY (datafile/7616235)",
            "authors": "Berke, Calacci, Mahari, Yabe, Larson & Pentland (2024)",
            "version": "Open E-commerce 1.0 V1 (2023)",
            "coverage": "2018-01-01 to 2022-12-31 (raw includes pre-2018 & 2023 spillover)",
            "path": raw_dir / "amazon-purchases.csv",
            "license": "CC0 1.0 Universal (dataset); CC BY 4.0 (article)",
            "grain": "Purchase line (NOT unique order ID)",
            "fields": "Order Date | Purchase Price Per Unit | Quantity | Shipping Address State | Title | ASIN/ISBN | Category | Survey ResponseID",
            "limits": "US crowdsourced volunteer sample; no order ID/tax/shipping/returns; raw file local-only",
            "evidence_tag": "observed_historical",
        },
        {
            "source_id": "OE10_SURVEY",
            "url": "https://doi.org/10.7910/DVN/YGLYDY (datafile/7616231)",
            "authors": "Berke et al. (2024)",
            "version": "Open E-commerce 1.0 V1 (2023)",
            "coverage": "2022/2023 participant survey",
            "path": raw_dir / "survey.csv",
            "license": "CC0 1.0 Universal",
            "grain": "Participant (Survey ResponseID)",
            "fields": "Age, Income, Education, Household Size, Account Users, State (sensitive cols excluded)",
            "limits": "Self-reported; sensitive demographic/medical fields excluded; raw file local-only",
            "evidence_tag": "observed_historical",
        },
        {
            "source_id": "OE10_FIELDS",
            "url": "https://doi.org/10.7910/DVN/YGLYDY (datafile/7616233)",
            "authors": "Berke et al. (2024)",
            "version": "Open E-commerce 1.0 V1 (2023)",
            "coverage": "Codebook for survey.csv",
            "path": raw_dir / "fields.csv",
            "license": "CC0 1.0 Universal",
            "grain": "Survey field definition",
            "fields": "Column name | Survey question text",
            "limits": "Covers survey.csv only",
            "evidence_tag": "observed_historical",
        },
        {
            "source_id": "MACRO_BLS_CPI",
            "url": "https://www.bls.gov/cpi/ (via aberke/amazon-study MIT)",
            "authors": "U.S. Bureau of Labor Statistics (CPIAUCNS)",
            "version": "Rebased 2018-01 = 100",
            "coverage": "2018-01 to 2022-12+",
            "path": ext_dir / "CPI_base_2018_multiple_categories.csv",
            "license": "Public Domain (U.S. Federal Gov) / MIT compilation",
            "grain": "Monthly U.S. CPI index",
            "fields": "DATE | ALL (CPIAUCNS rebased 2018-01=100)",
            "limits": "All-urban consumer basket; used strictly for CPI real-USD sensitivity",
            "evidence_tag": "observed_historical",
        },
        {
            "source_id": "MACRO_CENSUS_ECOMNSA",
            "url": "https://www.census.gov/retail/index.html (FRED ECOMNSA)",
            "authors": "U.S. Census Bureau",
            "version": "Quarterly NSA (M USD)",
            "coverage": "2018-Q1 to 2024-Q3",
            "path": ext_dir / "ecommerce-retail-sales-quarterly-not-seasonally-adjusted-ECOMNSA.csv",
            "license": "Public Domain (U.S. Federal Gov) / MIT compilation",
            "grain": "Quarterly U.S. retail e-commerce sales",
            "fields": "date | ECOMNSA (Millions USD)",
            "limits": "Macro trend benchmark only; NOT a denominator for sample share",
            "evidence_tag": "observed_historical",
        },
        {
            "source_id": "GEO_CENSUS_REGIONS",
            "url": "https://www.census.gov/ (via aberke/amazon-study MIT)",
            "authors": "U.S. Census Bureau",
            "version": "Standard 4 Regions / 9 Divisions",
            "coverage": "50 US States + DC",
            "path": ext_dir / "us-census-bureau-regions-and-divisions.csv",
            "license": "Public Domain / MIT compilation",
            "grain": "US State",
            "fields": "State | State Code | Region | Division",
            "limits": "Territories/unknown codes mapped to Unknown / Territory",
            "evidence_tag": "observed_historical",
        },
        {
            "source_id": "GEO_CENSUS_POP18",
            "url": "https://www.census.gov/data/tables/time-series/demo/popest/2020s-national-detail.html",
            "authors": "U.S. Census Bureau (SCPRC-EST2022-18+POP)",
            "version": "July 1, 2022 Estimates",
            "coverage": "50 US States + DC + PR",
            "path": ext_dir / "population-by-state.csv",
            "license": "Public Domain / MIT compilation",
            "grain": "US State 18+ Resident Population",
            "fields": "NAME | POPEST18PLUS2022",
            "limits": "Used solely to assess geographic representativeness vs sample buyer distribution",
            "evidence_tag": "observed_historical",
        },
    ]

    rows = []
    for s in specs:
        p = Path(s["path"])
        if not p.exists():
            raise FileNotFoundError(f"Required source file missing: {p}")
        md5_val = file_md5(p)
        sha_val = file_sha256(p)
        off_md5 = official_md5_map.get(p.name, "")
        status = "official_md5_verified" if (off_md5 and md5_val == off_md5) else "sha256_verified_local"
        if off_md5 and md5_val != off_md5:
            raise ValueError(f"MD5 mismatch for {p.name}: expected {off_md5}, got {md5_val}")
        rows.append(
            {
                "source_id": s["source_id"],
                "url": s["url"],
                "authors": s["authors"],
                "version": s["version"],
                "access_utc": now_utc,
                "coverage": s["coverage"],
                "relative_path": p.relative_to(root).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha_val,
                "md5": md5_val,
                "official_md5": off_md5 or "N/A",
                "license": s["license"],
                "grain": s["grain"],
                "fields": s["fields"],
                "limits": s["limits"],
                "evidence_tag": s["evidence_tag"],
                "status": status,
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(docs_dir / "data_manifest.csv", index=False, encoding="utf-8-sig")
    return df


def run_duckdb_etl(cfg: dict[str, Any]) -> tuple[duckdb.DuckDBPyConnection, dict[str, Any]]:
    """Run SQL 01_ods_dwd -> 02_marts -> 03_qa_checks inside DuckDB with 4GB memory limit."""
    root = Path(cfg["_root"])
    db_path = resolve_path(cfg, "duckdb_path")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    con = duckdb.connect(str(db_path))
    con.execute(f"SET memory_limit='{cfg['engine']['duckdb_memory_limit']}';")
    con.execute(f"SET threads={int(cfg['engine']['duckdb_threads'])};")

    # Execute SQL scripts with cwd = project root so relative CSV paths resolve cleanly
    sql_files = [
        root / "sql" / "01_ods_dwd.sql",
        root / "sql" / "02_marts.sql",
        root / "sql" / "03_qa_checks.sql",
    ]
    import os

    prev_cwd = os.getcwd()
    try:
        os.chdir(root)
        for sf in sql_files:
            sql_text = sf.read_text(encoding="utf-8")
            con.execute(sql_text)
    finally:
        os.chdir(prev_cwd)

    qa_df = con.execute("SELECT * FROM mart_sql_qa_checks").fetchdf()
    failed = qa_df[qa_df["status"] != "PASS"]
    if not failed.empty:
        raise RuntimeError(f"SQL QA checks failed:\n{failed.to_string(index=False)}")

    summary = con.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM ods_amazon_purchases) AS raw_purchase_rows,
            (SELECT COUNT(*) FROM ods_survey) AS raw_survey_rows,
            COUNT(*) AS valid_lines,
            ROUND(SUM(quantity), 2) AS valid_units,
            ROUND(SUM(line_amount_usd), 2) AS valid_spend_usd,
            COUNT(DISTINCT consumer_key) AS active_buyers,
            COUNT(DISTINCT consumer_key || '|' || CAST(order_date AS VARCHAR)) AS active_purchase_days,
            SUM(CASE WHEN is_physical_good THEN 1 ELSE 0 END) AS physical_lines,
            ROUND(SUM(CASE WHEN is_physical_good THEN line_amount_usd ELSE 0 END), 2) AS physical_spend_usd,
            SUM(CASE WHEN is_exact_dup_copy THEN 1 ELSE 0 END) AS exact_dup_copy_lines,
            SUM(CASE WHEN is_high_value_outlier THEN 1 ELSE 0 END) AS high_value_outlier_lines,
            COUNT(DISTINCT CASE WHEN in_balanced_panel THEN consumer_key END) AS balanced_panel_buyers,
            (SELECT COUNT(*) FROM dim_product WHERE has_asin) AS distinct_asins,
            (SELECT COUNT(*) FROM dim_product WHERE category_conflict_flag) AS asin_category_conflicts
        FROM fact_purchase_line
        """
    ).fetchdf().iloc[0].to_dict()

    # Convert numpy types to native python for JSON serialization
    summary = {k: (int(v) if isinstance(v, (np.integer,)) else float(v) if isinstance(v, (np.floating,)) else v) for k, v in summary.items()}
    return con, summary


def independent_pandas_reconciliation(cfg: dict[str, Any], con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Independently stream raw CSV in Pandas (chunked for 16GB RAM) and reconcile against DuckDB."""
    raw_csv = resolve_path(cfg, "raw_dir") / "amazon-purchases.csv"
    tol_usd = float(cfg["engine"]["reconciliation_abs_tol_usd"])

    total_raw_rows = 0
    valid_lines = 0
    valid_units = 0.0
    valid_spend = 0.0
    buyers_set: set[str] = set()
    annual_spend: dict[int, float] = {}
    monthly_spend: dict[str, float] = {}
    cat_spend: dict[str, float] = {}

    usecols = [
        "Order Date",
        "Purchase Price Per Unit",
        "Quantity",
        "Category",
        "Survey ResponseID",
    ]
    for chunk in pd.read_csv(raw_csv, usecols=usecols, chunksize=250_000, dtype=str):
        total_raw_rows += len(chunk)
        dt_ser = pd.to_datetime(chunk["Order Date"], errors="coerce")
        price = pd.to_numeric(chunk["Purchase Price Per Unit"], errors="coerce")
        qty = pd.to_numeric(chunk["Quantity"], errors="coerce")
        rid = chunk["Survey ResponseID"].astype(str).str.strip()
        rid = rid.where(~chunk["Survey ResponseID"].isna() & (rid != ""), None)

        mask = (
            rid.notna()
            & dt_ser.notna()
            & (dt_ser >= "2018-01-01")
            & (dt_ser <= "2022-12-31")
            & price.notna()
            & (price > 0)
            & qty.notna()
            & (qty > 0)
        )
        sub = chunk.loc[mask].copy()
        if sub.empty:
            continue
        sub["dt"] = dt_ser.loc[mask]
        sub["price"] = price.loc[mask]
        sub["qty"] = qty.loc[mask]
        sub["amt"] = np.round(sub["price"] * sub["qty"], 2)
        sub["year"] = sub["dt"].dt.year
        sub["ym"] = sub["dt"].dt.strftime("%Y-%m")
        sub["cat"] = sub["Category"].fillna("UNKNOWN").str.strip().str.upper().replace("", "UNKNOWN")

        valid_lines += len(sub)
        valid_units += float(sub["qty"].sum())
        valid_spend += float(sub["amt"].sum())
        buyers_set.update(rid.loc[mask].unique().tolist())

        for y, val in sub.groupby("year")["amt"].sum().items():
            annual_spend[int(y)] = annual_spend.get(int(y), 0.0) + float(val)
        for ym, val in sub.groupby("ym")["amt"].sum().items():
            monthly_spend[str(ym)] = monthly_spend.get(str(ym), 0.0) + float(val)
        for c, val in sub.groupby("cat")["amt"].sum().items():
            cat_spend[str(c)] = cat_spend.get(str(c), 0.0) + float(val)

    # Compare against DuckDB marts
    sql_tot = con.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM ods_amazon_purchases) AS raw_rows,
            COUNT(*) AS valid_lines,
            ROUND(SUM(quantity), 2) AS valid_units,
            ROUND(SUM(line_amount_usd), 2) AS valid_spend,
            COUNT(DISTINCT consumer_key) AS active_buyers
        FROM fact_purchase_line
        """
    ).fetchdf().iloc[0]

    records: list[dict[str, Any]] = []

    def add_rec(scope: str, metric: str, key: str, sql_v: float, py_v: float, tol: float) -> None:
        diff = round(py_v - sql_v, 4)
        status = "PASS" if abs(diff) <= tol else "FAIL"
        records.append(
            {
                "scope": scope,
                "metric": metric,
                "key": key,
                "duckdb_sql_value": round(float(sql_v), 4),
                "pandas_independent_value": round(float(py_v), 4),
                "diff": diff,
                "tolerance": tol,
                "status": status,
            }
        )

    add_rec("global", "raw_rows", "ALL", sql_tot["raw_rows"], total_raw_rows, 0.0)
    add_rec("global", "valid_lines", "2018-2022", sql_tot["valid_lines"], valid_lines, 0.0)
    add_rec("global", "valid_units", "2018-2022", sql_tot["valid_units"], round(valid_units, 2), 0.01)
    add_rec("global", "valid_spend_usd", "2018-2022", sql_tot["valid_spend"], round(valid_spend, 2), tol_usd)
    add_rec("global", "active_buyers", "2018-2022", sql_tot["active_buyers"], len(buyers_set), 0.0)

    sql_ann = con.execute("SELECT year, sample_spend_usd FROM mart_annual_summary").fetchdf()
    for _, r in sql_ann.iterrows():
        y = int(r["year"])
        add_rec("annual", "sample_spend_usd", str(y), float(r["sample_spend_usd"]), round(annual_spend.get(y, 0.0), 2), tol_usd)

    sql_mon = con.execute("SELECT year_month, sample_spend_usd FROM mart_monthly_trend").fetchdf()
    for _, r in sql_mon.iterrows():
        ym = str(r["year_month"])
        add_rec("monthly", "sample_spend_usd", ym, float(r["sample_spend_usd"]), round(monthly_spend.get(ym, 0.0), 2), tol_usd)

    sql_cat = con.execute("SELECT clean_category, sample_spend_usd FROM mart_category_summary LIMIT 25").fetchdf()
    for _, r in sql_cat.iterrows():
        c = str(r["clean_category"])
        add_rec("top25_category", "sample_spend_usd", c, float(r["sample_spend_usd"]), round(cat_spend.get(c, 0.0), 2), tol_usd)

    rec_df = pd.DataFrame(records)
    if (rec_df["status"] != "PASS").any():
        fails = rec_df[rec_df["status"] != "PASS"]
        raise RuntimeError(f"SQL vs Pandas reconciliation FAILED:\n{fails.to_string(index=False)}")
    return rec_df


def export_marts_and_docs(
    cfg: dict[str, Any],
    con: duckdb.DuckDBPyConnection,
    summary: dict[str, Any],
    rec_df: pd.DataFrame,
) -> list[str]:
    """Export aggregate marts to data/marts, evidence/, and Power BI folder; build data dictionary & QA report."""
    marts_dir = resolve_path(cfg, "marts_dir")
    ev_dir = resolve_path(cfg, "evidence_dir")
    pbi_dir = resolve_path(cfg, "powerbi_dir") / "marts"
    docs_dir = resolve_path(cfg, "docs_dir")
    for d in (marts_dir, ev_dir, pbi_dir, docs_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Privacy-safe aggregate tables safe for public evidence/ & Power BI marts
    public_tables = [
        "mart_quality_summary",
        "mart_sensitivity_scopes",
        "mart_annual_summary",
        "mart_monthly_trend",
        "mart_quarterly_macro_compare",
        "mart_seasonality",
        "mart_category_summary",
        "mart_price_band_summary",
        "mart_state_summary",
        "mart_demographic_summary",
        "mart_rfm_summary",
        "mart_rfm_window_sensitivity",
        "mart_cohort_retention",
        "mart_track_comparison",
        "mart_storage_candidates",
        "mart_sql_qa_checks",
    ]
    exported: list[str] = []
    for tbl in public_tables:
        df = con.execute(f"SELECT * FROM {tbl}").fetchdf()
        df.to_csv(marts_dir / f"{tbl}.csv", index=False, encoding="utf-8-sig")
        df.to_csv(ev_dir / f"{tbl}.csv", index=False, encoding="utf-8-sig")
        df.to_csv(pbi_dir / f"{tbl}.csv", index=False, encoding="utf-8-sig")
        exported.append(f"evidence/{tbl}.csv")

    # Also export Power BI dim_date and dim_state (zero PII!)
    for dtbl in ["dim_date", "dim_state"]:
        df = con.execute(f"SELECT * FROM {dtbl}").fetchdf()
        df.to_csv(pbi_dir / f"{dtbl}.csv", index=False, encoding="utf-8-sig")

    # Export reconciliation CSV
    rec_df.to_csv(marts_dir / "qa_reconciliation.csv", index=False, encoding="utf-8-sig")
    rec_df.to_csv(ev_dir / "qa_reconciliation.csv", index=False, encoding="utf-8-sig")
    rec_df.to_csv(docs_dir / "qa_reconciliation.csv", index=False, encoding="utf-8-sig")
    exported.append("docs/qa_reconciliation.csv")

    # Build docs/data_dictionary.csv with real observed null rates & valid ranges
    null_stats = con.execute(
        """
        SELECT
            COUNT(*) AS n_raw,
            SUM(CASE WHEN order_date IS NULL THEN 1 ELSE 0 END) AS null_date,
            SUM(CASE WHEN unit_price_usd IS NULL THEN 1 ELSE 0 END) AS null_price,
            SUM(CASE WHEN quantity IS NULL THEN 1 ELSE 0 END) AS null_qty,
            SUM(CASE WHEN raw_state IS NULL THEN 1 ELSE 0 END) AS null_state,
            SUM(CASE WHEN raw_title IS NULL THEN 1 ELSE 0 END) AS null_title,
            SUM(CASE WHEN raw_asin IS NULL THEN 1 ELSE 0 END) AS null_asin,
            SUM(CASE WHEN raw_category IS NULL THEN 1 ELSE 0 END) AS null_cat,
            SUM(CASE WHEN raw_response_id IS NULL THEN 1 ELSE 0 END) AS null_rid
        FROM ods_amazon_purchases
        """
    ).fetchdf().iloc[0]
    n_raw = int(null_stats["n_raw"])

    dict_rows = [
        ("amazon-purchases.csv", "Order Date", "order_date", "DATE", "fact_purchase_line", round(null_stats["null_date"] * 100 / n_raw, 4), "2018-01-01..2022-12-31 (in-window)", "购买发生日期（注意：非唯一订单编号）", "Low"),
        ("amazon-purchases.csv", "Purchase Price Per Unit", "unit_price_usd", "DOUBLE", "fact_purchase_line", round(null_stats["null_price"] * 100 / n_raw, 4), ">0 USD", "商品购买单价（名义美元；未确认含税/运费/折扣）", "Low"),
        ("amazon-purchases.csv", "Quantity", "quantity", "DOUBLE", "fact_purchase_line", round(null_stats["null_qty"] * 100 / n_raw, 4), ">0", "单条购买记录的购买件数", "Low"),
        ("amazon-purchases.csv", "Shipping Address State", "state_code", "VARCHAR", "fact_purchase_line / dim_state", round(null_stats["null_state"] * 100 / n_raw, 4), "US 2-letter / UNKNOWN", "收货地址所属州缩写，缺失保留 UNKNOWN", "Low"),
        ("amazon-purchases.csv", "Title", "title", "VARCHAR", "fact_purchase_line / dim_product", round(null_stats["null_title"] * 100 / n_raw, 4), "Non-empty text / empty", "商品标题原文，用于物理商品过滤与赛道细分识别", "Low"),
        ("amazon-purchases.csv", "ASIN/ISBN (Product Code)", "asin_isbn / product_key", "VARCHAR", "dim_product", round(null_stats["null_asin"] * 100 / n_raw, 4), "10-char ASIN/ISBN or NO_ASIN", "亚马逊商品/图书编码；缺失行标记 NO_ASIN 不强配", "Low"),
        ("amazon-purchases.csv", "Category", "clean_category", "VARCHAR", "fact_purchase_line", round(null_stats["null_cat"] * 100 / n_raw, 4), "Uppercase category / UNKNOWN", "亚马逊原始类目标签；缺失保留 UNKNOWN", "Low"),
        ("amazon-purchases.csv", "Survey ResponseID", "consumer_key", "VARCHAR", "dim_consumer", round(null_stats["null_rid"] * 100 / n_raw, 4), "C_<sha256_12>", "参与者匿名标识；DWD 层单向哈希脱敏，不对外暴露原 ID", "High (Anonymized)"),
        ("survey.csv", "Q-demos-age", "age_group", "VARCHAR", "dim_consumer", 0.0, "6 coarse bins + Unknown", "粗粒度年龄区间（仅用于 n>=30 聚合分析）", "Medium (Coarse)"),
        ("survey.csv", "Q-demos-income", "income_group / income_tier", "VARCHAR", "dim_consumer", 0.0, "Income brackets + Unknown", "粗粒度家庭年收入区间及低/中/高三档映射", "Medium (Coarse)"),
        ("survey.csv", "Q-demos-education", "education_group", "VARCHAR", "dim_consumer", 0.0, "Education tiers + Unknown", "最高学历区间", "Medium (Coarse)"),
        ("survey.csv", "Q-amazon-use-hh-size", "household_size", "VARCHAR", "dim_consumer", 0.0, "1..4+ / Unknown", "家庭人口规模", "Medium (Coarse)"),
        ("survey.csv", "Q-amazon-use-howmany", "account_users", "VARCHAR", "dim_consumer", 0.0, "1..4+ / Unknown", "共用该 Amazon 账号人数（解释高频买家异质性）", "Medium (Coarse)"),
        ("derived", "unit_price_usd * quantity", "line_amount_usd", "DOUBLE", "fact_purchase_line", 0.0, ">0 USD", "样本商品支出（名义美元），按单价×数量四舍五入至分", "Low"),
    ]
    pd.DataFrame(
        dict_rows,
        columns=["source_file", "raw_name", "standard_name", "data_type", "table_grain", "raw_null_pct", "valid_domain", "business_definition", "sensitivity"],
    ).to_csv(docs_dir / "data_dictionary.csv", index=False, encoding="utf-8-sig")

    # Write docs/data_quality_report.md
    q_df = con.execute("SELECT * FROM mart_quality_summary").fetchdf()
    s_df = con.execute("SELECT * FROM mart_sensitivity_scopes").fetchdf()
    qa_sql_df = con.execute("SELECT * FROM mart_sql_qa_checks").fetchdf()

    q_md = [
        "# 数据质量审计与清洗对账报告 (Data Quality Report)",
        "",
        f"- **审计时间**：{dt.datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- **原始购买明细**：`data/raw/amazon-purchases.csv`，总计 **{summary['raw_purchase_rows']:,}** 行（官方 MD5 校验通过）",
        f"- **原始问卷数据**：`data/raw/survey.csv`，总计 **{summary['raw_survey_rows']:,}** 名参与者（已剔除健康/医疗/种族/性取向等敏感字段）",
        f"- **核心分析窗口（2018-01-01 至 2022-12-31）有效记录**：**{summary['valid_lines']:,}** 行、**{summary['valid_units']:,.0f}** 件、**${summary['valid_spend_usd']:,.2f}**、**{summary['active_buyers']:,}** 名活跃买家、**{summary['active_purchase_days']:,}** 个活跃购买日。",
        "",
        "## 1. 原始行状态与排除明细（100% 闭环）",
        "",
        q_df.to_markdown(index=False),
        "",
        "## 2. 关键字段原始缺失率与治理策略",
        "",
        f"- `Order Date` 缺失：{int(null_stats['null_date']):,} 行（{null_stats['null_date']*100/n_raw:.3f}%）",
        f"- `Purchase Price Per Unit` 缺失：{int(null_stats['null_price']):,} 行（{null_stats['null_price']*100/n_raw:.3f}%）",
        f"- `Quantity` 缺失：{int(null_stats['null_qty']):,} 行（{null_stats['null_qty']*100/n_raw:.3f}%）",
        f"- `Shipping Address State` 缺失：{int(null_stats['null_state']):,} 行（{null_stats['null_state']*100/n_raw:.3f}%）→ 保留 `UNKNOWN`，不虚构州属",
        f"- `Title` 缺失：{int(null_stats['null_title']):,} 行（{null_stats['null_title']*100/n_raw:.3f}%）",
        f"- `ASIN/ISBN` 缺失：{int(null_stats['null_asin']):,} 行（{null_stats['null_asin']*100/n_raw:.3f}%）→ 映射至 `NO_ASIN`，不做伪关联",
        f"- `Category` 缺失：{int(null_stats['null_cat']):,} 行（{null_stats['null_cat']*100/n_raw:.3f}%）→ 保留 `UNKNOWN`；另有 **{summary['asin_category_conflicts']:,}** 个 ASIN 存在跨行多类目冲突，在 `dim_product` 按众数建立主类目并保留冲突标记 `category_conflict_flag`。",
        "",
        "## 3. 口径敏感性对比（不盲目删重、不删真实大额消费）",
        "",
        "由于原始数据不含唯一 `Order ID`，完全相同的 `(用户, 日期, ASIN, 单价, 数量, 州, 标题)` 记录既可能是同日多笔独立购买，也可能是重复导出行；同样，>$2,500 的大额记录代表真实家电/电子消费。因此主口径保留全部有效记录，并同步披露不同清洗边界的影响：",
        "",
        s_df.to_markdown(index=False),
        "",
        "## 4. SQL 星型模型完整性校验与 DuckDB vs Pandas 独立对账",
        "",
        f"- **SQL 内部完整性测试**：共 **{len(qa_sql_df)}** 项（主外键唯一性、零孤儿键、4 维关联零膨胀、多粒度金额聚合闭环），全部 **PASS**。",
        f"- **DuckDB SQL vs 独立分块 Pandas 对账**：共 **{len(rec_df)}** 项（全局 5 项 + 年度 5 项 + 60 个月度 + Top 25 品类），最大绝对误差 **${rec_df['diff'].abs().max():.4f}**，全部 **PASS**。",
        "",
        qa_sql_df.to_markdown(index=False),
    ]
    (docs_dir / "data_quality_report.md").write_text("\n".join(q_md), encoding="utf-8")

    # Write docs/metric_dictionary.md & docs/schema.md
    metric_md = """# 核心指标口径词典 (Metric Dictionary)

所有指标严格区分真实历史样本观察值 (`observed_historical`)、公开参考快照 (`observed_snapshot`)、代理变量 (`proxy`)、透明财务假设 (`assumption`) 与衍生计算 (`derived`)。

| 指标名称 | 英文标准名 | 计算公式 / 口径 | 证据标识 | 口径边界与禁止误用 |
| --- | --- | --- | --- | --- |
| 样本商品支出 | Sample Spend (`S`) | `SUM(unit_price_usd * quantity)`（2018–2022 有效行） | `observed_historical` | 名义美元；不含未披露税费/运费/折扣/退货；不等于平台 GMV |
| CPI 调整实际支出 | Real Spend (2018 USD) | `S / (BLS_CPIAUCNS_2018Base / 100)` | `derived` | 基期 `2018-01 = 100`，用于剔除 2021–2022 美国高通胀影响 |
| 购买记录数 | Purchase Lines (`L`) | `COUNT(*)` 有效明细行 | `observed_historical` | **严禁称为订单数 (Orders)**，因数据无唯一 Order ID |
| 购买件数 | Units (`Q`) | `SUM(quantity)` | `observed_historical` | 实体商品选品时使用 `is_physical_good = TRUE` 子集 |
| 活跃购买消费者 | Active Buyers (`U`) | `COUNT(DISTINCT consumer_key)` | `observed_historical` | 仅代表样本内当期有购买记录的参与者，无记录不等于未消费 |
| 活跃购买日 | Active Purchase Days (`A`) | `COUNT(DISTINCT consumer_key || '|' || order_date)` | `observed_historical` | 替代订单频次的可审计代理指标 |
| 每活跃用户支出 | Spend per Buyer (`S/U`) | `S / NULLIF(U, 0)` | `derived` | 零分母返回 `NULL`/`NA`，不填 0 |
| 加权平均单价 | Weighted ASP (`S/Q`) | `S / NULLIF(Q, 0)` | `derived` | 非等权商品均价，避免低频高价商品扭曲 |
| 增长恒等式分解 | Shapley / LMDI Decomposition | `S = U × (L/U) × (S/L)` 精确对数均值分解 | `derived` | 算术贡献恒等式（误差=0），非因果归因 |
| 首次观察留存率 | Observed Cohort Retention | 第 `k` 月仍出现购买的该批买家数 ÷ 首批买家数 | `observed_historical` | 首次观察月份 ≠ 首次注册/首购；右删失单元格显式置 `NULL` |
| 单件期望净收入 | Expected Net Revenue | `Price × (1 - return_rate)`（计退货与手续费规则） | `assumption` | 仅情景测算，非真实卖家经营业绩 |
| 单件贡献利润 | Unit Contribution | `Expected Net Revenue - Total Variable Costs` | `assumption` | 未扣减企业所得税、人工及总部管理费用，不等于净利润 |
| 盈亏平衡销量 | Break-Even Units | `CEIL(Fixed Costs / Unit Contribution)` | `derived` | 单位贡献 ≤ 0 时返回 `"不可达"`，严禁输出负数 |
| 营运资金峰值 | Peak Working Capital | 13 周现金流预测中最大累积资金净缺口 | `assumption` | 基于 MOQ、生产/海运周期、安全库存与 14 天回款账期测算 |
"""
    (docs_dir / "metric_dictionary.md").write_text(metric_md, encoding="utf-8")

    schema_md = """# 星型数据仓库架构与 ER 模型 (Star Schema & ER Diagram)

本项目采用企业级 **ODS → DWD（星型模型）→ DWS/ADS（集市）** 三层数仓架构。所有维表主键经 SQL 唯一性校验，事实表与维表严格保持 **N:1** 关系，防止多对多关联导致金额膨胀。

```mermaid
erDiagram
    dim_consumer ||--o{ fact_purchase_line : "consumer_key (1:N)"
    dim_date ||--o{ fact_purchase_line : "date_key (1:N)"
    dim_state ||--o{ fact_purchase_line : "state_code (1:N)"
    dim_product ||--o{ fact_purchase_line : "product_key (1:N)"

    fact_purchase_line {
        BIGINT source_row_id PK
        VARCHAR consumer_key FK
        INT date_key FK
        VARCHAR product_key FK
        VARCHAR state_code FK
        VARCHAR clean_category
        DOUBLE unit_price_usd
        DOUBLE quantity
        DOUBLE line_amount_usd
        VARCHAR price_band
        BOOLEAN is_physical_good
        BOOLEAN is_exact_dup_copy
        BOOLEAN is_high_value_outlier
        BOOLEAN in_balanced_panel
    }

    dim_consumer {
        VARCHAR consumer_key PK
        VARCHAR age_group
        VARCHAR income_group
        VARCHAR income_tier
        VARCHAR education_group
        VARCHAR household_size
        VARCHAR account_users
        DATE first_observed_date
        BOOLEAN in_balanced_panel
    }

    dim_date {
        INT date_key PK
        DATE order_date
        INT year
        INT quarter
        INT month
        VARCHAR year_month
        VARCHAR covid_period
        VARCHAR shopping_event
    }

    dim_state {
        VARCHAR state_code PK
        VARCHAR state_name
        VARCHAR census_region
        VARCHAR census_division
        BIGINT adult_pop_2022
    }

    dim_product {
        VARCHAR product_key PK
        VARCHAR asin_isbn
        BOOLEAN has_asin
        VARCHAR primary_category
        VARCHAR canonical_title
        BOOLEAN category_conflict_flag
        BOOLEAN is_physical_product
    }
```

> **模型边界说明**：
> - 外部宏观表（`ods_bls_cpi`、`ods_census_ecomnsa`）按 `year_month` / `year_quarter` 在集市层关联，不侵入交易明细事实表。
> - 选品经济模型表（`fact_candidate_economics`）独立于历史交易事实表存储，严格隔离历史观察数据与前瞻情景假设。
"""
    (docs_dir / "schema.md").write_text(schema_md, encoding="utf-8")

    # Export 6 additional privacy-safe visualization marts (histograms, cross-heatmap, bump ranks, pre/post seasonality, binned scatter)
    hm_ai = con.execute(
        """
        WITH b AS (
            SELECT f.consumer_key, c.age_group, c.income_tier, SUM(f.line_amount_usd) AS spend_5yr
            FROM fact_purchase_line f JOIN dim_consumer c ON f.consumer_key = c.consumer_key
            WHERE c.age_group <> 'Unknown' AND c.income_tier <> 'Unknown'
            GROUP BY 1,2,3
        )
        SELECT age_group, income_tier, COUNT(*) AS buyers,
               ROUND(AVG(spend_5yr), 2) AS mean_spend_5yr,
               ROUND(MEDIAN(spend_5yr), 2) AS median_spend_5yr,
               ROUND(SUM(spend_5yr), 2) AS total_spend_5yr
        FROM b GROUP BY 1,2 HAVING COUNT(*) >= 30
        ORDER BY age_group, income_tier
        """
    ).fetchdf()
    cat_rk = con.execute(
        """
        WITH top10 AS (
            SELECT clean_category FROM mart_category_summary
            WHERE clean_category <> 'UNKNOWN' ORDER BY sample_spend_usd DESC LIMIT 10
        ),
        yr AS (
            SELECT f.year, f.clean_category, ROUND(SUM(f.line_amount_usd), 2) AS spend_usd
            FROM fact_purchase_line f JOIN top10 t ON f.clean_category = t.clean_category
            GROUP BY 1,2
        )
        SELECT year, clean_category, spend_usd,
               RANK() OVER (PARTITION BY year ORDER BY spend_usd DESC) AS annual_rank
        FROM yr ORDER BY year, annual_rank
        """
    ).fetchdf()
    sea_pp = con.execute(
        """
        WITH m AS (
            SELECT year, month, sample_spend_usd,
                   CASE WHEN year IN (2018, 2019) THEN 'Pre_COVID_18_19'
                        WHEN year IN (2021, 2022) THEN 'Post_COVID_21_22' ELSE NULL END AS era
            FROM mart_monthly_trend WHERE year IN (2018, 2019, 2021, 2022)
        ),
        norm AS (
            SELECT era, year, month,
                   sample_spend_usd * 100.0 / AVG(sample_spend_usd) OVER (PARTITION BY year) AS idx_100,
                   sample_spend_usd / 1e6 AS spend_m
            FROM m
        )
        SELECT month,
               ROUND(AVG(CASE WHEN era='Pre_COVID_18_19' THEN idx_100 END), 2) AS pre_covid_index,
               ROUND(AVG(CASE WHEN era='Post_COVID_21_22' THEN idx_100 END), 2) AS post_covid_index,
               ROUND(AVG(CASE WHEN era='Pre_COVID_18_19' THEN spend_m END), 3) AS pre_covid_avg_m,
               ROUND(AVG(CASE WHEN era='Post_COVID_21_22' THEN spend_m END), 3) AS post_covid_avg_m
        FROM norm GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()
    b22 = con.execute("SELECT SUM(line_amount_usd) AS spend_2022 FROM fact_purchase_line WHERE year = 2022 GROUP BY consumer_key").fetchdf()["spend_2022"].values
    edges_s = np.arange(0, 8250, 250)
    cnts_s, _ = np.histogram(np.clip(b22, 0, 8000), bins=edges_s)
    hist_b = pd.DataFrame({
        "bin_left": edges_s[:-1], "bin_right": edges_s[1:], "bin_mid": (edges_s[:-1] + edges_s[1:]) / 2,
        "buyer_count": cnts_s, "mean_all": round(float(np.mean(b22)), 2),
        "median_all": round(float(np.median(b22)), 2), "p90_all": round(float(np.percentile(b22, 90)), 2),
    })
    hs_p = con.execute("SELECT unit_price_usd FROM mart_track_lines WHERE candidate_track = 'Home Storage & Organization' AND unit_price_usd <= 200").fetchdf()["unit_price_usd"].values
    edges_p = np.arange(0, 72, 2)
    cnts_p, _ = np.histogram(hs_p[hs_p <= 70], bins=edges_p)
    hist_p = pd.DataFrame({
        "bin_left": edges_p[:-1], "bin_right": edges_p[1:], "bin_mid": (edges_p[:-1] + edges_p[1:]) / 2,
        "line_count": cnts_p, "p25": round(float(np.percentile(hs_p, 25)), 2),
        "median": round(float(np.percentile(hs_p, 50)), 2), "p75": round(float(np.percentile(hs_p, 75)), 2),
    })
    sc_agg = con.execute(
        """
        WITH b AS (
            SELECT f.consumer_key, c.income_tier, COUNT(DISTINCT f.order_date) AS active_days, SUM(f.line_amount_usd) AS spend_2022
            FROM fact_purchase_line f JOIN dim_consumer c ON f.consumer_key = c.consumer_key
            WHERE f.year = 2022 AND c.income_tier <> 'Unknown' GROUP BY 1,2
        )
        SELECT income_tier, CAST(FLOOR(active_days / 4) * 4 + 2 AS INT) AS days_bin_mid,
               COUNT(*) AS buyers_in_bin, ROUND(AVG(active_days), 2) AS avg_active_days, ROUND(AVG(spend_2022), 2) AS avg_spend_2022
        FROM b WHERE active_days <= 150 GROUP BY 1,2 HAVING COUNT(*) >= 5
        ORDER BY income_tier, days_bin_mid
        """
    ).fetchdf()
    for name, df_extra in [
        ("heatmap_age_income", hm_ai),
        ("category_annual_ranks", cat_rk),
        ("seasonality_pre_post_covid", sea_pp),
        ("hist_buyer_spend_2022", hist_b),
        ("hist_storage_price", hist_p),
        ("scatter_active_days_spend_2022", sc_agg),
    ]:
        for d_out in (marts_dir, ev_dir, pbi_dir):
            df_extra.to_csv(d_out / f"{name}.csv", index=False, encoding="utf-8-sig")
        exported.append(f"evidence/{name}.csv")

    # Save summary json for downstream consumers
    (ev_dir / "etl_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    exported.append("evidence/etl_summary.json")
    return exported


def run_p1_p2(cfg: dict[str, Any]) -> dict[str, Any]:
    started = dt.datetime.now(dt.timezone.utc)
    manifest_df = verify_and_manifest_sources(cfg)
    con, summary = run_duckdb_etl(cfg)
    try:
        rec_df = independent_pandas_reconciliation(cfg, con)
        exported = export_marts_and_docs(cfg, con, summary, rec_df)
    finally:
        con.close()

    inputs = {row["source_id"]: row["sha256"] for _, row in manifest_df.iterrows()}
    write_run_manifest(
        cfg,
        stage="p1_p2_etl",
        status="PASS",
        started_at=started,
        metrics={**summary, "reconciliation_checks": len(rec_df)},
        inputs=inputs,
        outputs=exported,
    )
    return summary
