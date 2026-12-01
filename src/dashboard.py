"""P6: 5-Page Offline Interactive HTML Dashboard (local Plotly.js, zero CDN) + Power BI Starter Kit."""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import plotly

from src.config import resolve_path, write_run_manifest


def _copy_local_plotly_js(dest_dir: Path) -> str:
    """Copy bundled plotly.min.js from installed Python plotly package for 100% offline usage."""
    pkg_dir = Path(plotly.__file__).resolve().parent / "package_data"
    candidates = [pkg_dir / "plotly.min.js", pkg_dir / "plotly.js"]
    for src in candidates:
        if src.exists():
            dst = dest_dir / "plotly.min.js"
            shutil.copy2(src, dst)
            return dst.name
    raise FileNotFoundError("Could not locate local plotly.min.js in plotly package.")


def _df_records(path: Path) -> list[dict[str, Any]]:
    df = pd.read_csv(path)
    return json.loads(df.to_json(orient="records", force_ascii=False))


def build_powerbi_kit(cfg: dict[str, Any]) -> list[str]:
    pbi_dir = resolve_path(cfg, "powerbi_dir")
    pbi_dir.mkdir(parents=True, exist_ok=True)

    dax_text = """// ============================================================================
// Amazon US Consumer Analytics — Core DAX Measure Library
// Star Schema: single-direction 1:N relationships from dim_date / dim_state /
// dim_category to fact marts. Zero-denominator safe via DIVIDE().
// ============================================================================

// --- 01 Demand Overview ---
Sample Spend (USD) =
SUM(mart_monthly_trend[sample_spend_usd])

Real Spend (2018 USD) =
SUM(mart_monthly_trend[real_spend_2018_usd])

Purchase Lines =
SUM(mart_monthly_trend[purchase_lines])

Total Units =
SUM(mart_monthly_trend[total_units])

Active Buyers (Annual Grain) =
SUM(mart_annual_summary[active_buyers])

Spend per Active Buyer =
DIVIDE([Sample Spend (USD)], [Active Buyers (Annual Grain)], BLANK())

Spend per Purchase Line =
DIVIDE([Sample Spend (USD)], [Purchase Lines], BLANK())

Weighted ASP =
DIVIDE([Sample Spend (USD)], [Total Units], BLANK())

Sample Spend YoY % =
VAR PrevYearSpend = CALCULATE([Sample Spend (USD)], SAMEPERIODLASTYEAR(dim_date[order_date]))
RETURN DIVIDE([Sample Spend (USD)] - PrevYearSpend, PrevYearSpend, BLANK())

Balanced Panel Spend =
SUM(mart_monthly_trend[balanced_spend_usd])

// --- 02 Consumer & Retention ---
RFM High-Value Core Share % =
DIVIDE(
    CALCULATE(SUM(mart_rfm_summary[total_spend_usd]), mart_rfm_summary[rfm_segment] = "High-Value Core"),
    SUM(mart_rfm_summary[total_spend_usd]),
    BLANK()
)

Avg Cohort Retention % (Non-Censored) =
AVERAGEX(
    FILTER(mart_cohort_retention, NOT(mart_cohort_retention[is_right_censored])),
    mart_cohort_retention[retention_rate_pct]
)

// --- 03 Product & Selection ---
Home Storage Track Spend =
CALCULATE(
    SUM(mart_track_comparison[sample_spend_usd]),
    mart_track_comparison[candidate_track] = "Home Storage & Organization"
)

Candidate Base Unit Contribution =
CALCULATE(
    AVERAGE(economics_scenarios[unit_contribution_usd]),
    economics_scenarios[scenario] = "Base"
)

Candidate Base Contribution Margin % =
CALCULATE(
    AVERAGE(economics_scenarios[contribution_margin_pct]),
    economics_scenarios[scenario] = "Base"
)

Candidate Peak Working Capital =
CALCULATE(
    MAX(economics_scenarios[peak_working_capital_usd]),
    economics_scenarios[scenario] = "Base"
)
"""
    (pbi_dir / "Measures.dax").write_text(dax_text, encoding="utf-8")

    pq_text = """// ============================================================================
// Power Query (M) Parameterized Loader for Amazon US Consumer Analytics Marts
// Step 1: Create a Power BI Text Parameter named `MartsFolder` pointing to
//         `<project_root>\\dashboard\\powerbi\\marts`
// ============================================================================

let
    LoadCsv = (fileName as text) =>
        let
            Source = Csv.Document(
                File.Contents(MartsFolder & "\\" & fileName),
                [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
            ),
            Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
        in
            Promoted,

    dim_date = Table.TransformColumnTypes(
        LoadCsv("dim_date.csv"),
        {{"date_key", Int64.Type}, {"order_date", type date}, {"year", Int64.Type}, {"quarter", Int64.Type}, {"month", Int64.Type}}
    ),
    mart_monthly_trend = Table.TransformColumnTypes(
        LoadCsv("mart_monthly_trend.csv"),
        {{"year", Int64.Type}, {"month", Int64.Type}, {"purchase_lines", Int64.Type}, {"sample_spend_usd", type number}, {"real_spend_2018_usd", type number}, {"active_buyers", Int64.Type}}
    ),
    mart_category_summary = Table.TransformColumnTypes(
        LoadCsv("mart_category_summary.csv"),
        {{"spend_rank", Int64.Type}, {"sample_spend_usd", type number}, {"active_buyers", Int64.Type}, {"weighted_asp", type number}}
    ),
    economics_scenarios = Table.TransformColumnTypes(
        LoadCsv("economics_scenarios.csv"),
        {{"price_usd", type number}, {"unit_contribution_usd", type number}, {"contribution_margin_pct", type number}, {"monthly_operating_profit_usd", type number}, {"peak_working_capital_usd", type number}}
    )
in
    [
        dim_date = dim_date,
        mart_monthly_trend = mart_monthly_trend,
        mart_category_summary = mart_category_summary,
        economics_scenarios = economics_scenarios
    ]
"""
    (pbi_dir / "PowerQuery_AllTables.pq").write_text(pq_text, encoding="utf-8")

    pbi_readme = """# Power BI 语义模型与导入套件说明

> **本机状态披露**：当前 Windows 环境未安装 Microsoft Power BI Desktop（已核查标准安装路径及 WindowsApps Store 包），因此遵循**严禁改后缀伪造 PBIX**原则，交付完整的 Power BI 聚合集市（`marts/`，零个人隐私明细）、Power Query M 参数化脚本（`PowerQuery_AllTables.pq`）、DAX 度量库（`Measures.dax`）及 5 页交互设计规范；本机可运行的完整交互看板由 `dashboard/html/index.html`（离线 Plotly.js，零 CDN）实现。

## 快速在 Power BI Desktop 中装配（约 5 分钟）

1. 打开 Power BI Desktop → `Transform Data` → 新建文本参数 `MartsFolder`，填写本地 `dashboard\\powerbi\\marts` 绝对路径。
2. 新建空白查询并粘贴 `PowerQuery_AllTables.pq`（或直接通过 `Get Data -> Folder` 批量导入 `marts/*.csv`）。
3. 在 **Model View** 中建立单向 1:N 关系（严禁双向多对多过滤）：
   - `dim_date[year_month]` (1) → `mart_monthly_trend[year_month]` (*)
   - `dim_state[state_code]` (1) → `mart_state_summary[state_code]` (*)
   - `candidate_screening[candidate_id]` (1) → `economics_scenarios[candidate_id]` (*) & `economics_cashflow_13w[candidate_id]` (*)
4. 在度量表中粘贴 `Measures.dax`，与 `docs/qa_reconciliation.csv` 核对总支出 `$43,125,629.76`（1,810,793 条有效记录）。
5. 按 5 页蓝图排布：
   - **Page 01 消费需求总览**：KPI 卡片、月度名义/实际双线图、LMDI 拆解柱图、季节性指数、年份切片器。
   - **Page 02 消费者画像**：RFM 分层对比、Cohort 矩阵条件格式热力图、收入/年龄分层条形图（仅 `n>=30`）。
   - **Page 03 商品与市场**：Top 品类 Pareto、价格带分布、三赛道对比与当前核验状态提示卡。
   - **Page 04 统计与质量证据**：聚类回归森林图、90 天复购模型对比、数据质量与三方对账状态表。
   - **Page 05 选品与盈利情景**：候选矩阵、单件成本瀑布、三情景月经营利润、13 周资金曲线与预算红线参考线。
"""
    (pbi_dir / "README.md").write_text(pbi_readme, encoding="utf-8")
    return [
        "dashboard/powerbi/Measures.dax",
        "dashboard/powerbi/PowerQuery_AllTables.pq",
        "dashboard/powerbi/README.md",
    ]


def build_offline_html_dashboard(cfg: dict[str, Any]) -> Path:
    started = dt.datetime.now(dt.timezone.utc)
    ev = resolve_path(cfg, "evidence_dir")
    out_dir = resolve_path(cfg, "dashboard_html_dir")
    out_dir.mkdir(parents=True, exist_ok=True)

    _copy_local_plotly_js(out_dir)
    pbi_files = build_powerbi_kit(cfg)

    etl_sum = json.loads((ev / "etl_summary.json").read_text(encoding="utf-8"))
    model_meta = json.loads((ev / "model_metadata.json").read_text(encoding="utf-8"))

    payload = {
        "etl_summary": etl_sum,
        "model_metadata": model_meta,
        "annual": _df_records(ev / "mart_annual_summary.csv"),
        "monthly": _df_records(ev / "mart_monthly_trend.csv"),
        "quarterly_macro": _df_records(ev / "mart_quarterly_macro_compare.csv"),
        "lmdi": _df_records(ev / "growth_decomposition.csv"),
        "seasonality": _df_records(ev / "mart_seasonality.csv"),
        "states": _df_records(ev / "mart_state_summary.csv")[:15],
        "rfm": _df_records(ev / "mart_rfm_summary.csv"),
        "rfm_sens": _df_records(ev / "mart_rfm_window_sensitivity.csv"),
        "kmeans_eval": _df_records(ev / "kmeans_eval.csv"),
        "kmeans_profiles": _df_records(ev / "kmeans_profiles.csv"),
        "cohort": _df_records(ev / "mart_cohort_retention.csv"),
        "demographics": _df_records(ev / "mart_demographic_summary.csv"),
        "price_bands": _df_records(ev / "mart_price_band_summary.csv"),
        "categories": _df_records(ev / "mart_category_summary.csv")[:30],
        "tracks": _df_records(ev / "mart_track_comparison.csv"),
        "quality": _df_records(ev / "mart_quality_summary.csv"),
        "scopes": _df_records(ev / "mart_sensitivity_scopes.csv"),
        "sql_qa": _df_records(ev / "mart_sql_qa_checks.csv"),
        "stat_tests": _df_records(ev / "statistical_tests.csv"),
        "ols": _df_records(ev / "clustered_ols_regression.csv"),
        "ml_pred": _df_records(ev / "repeat_purchase_prediction.csv"),
        "backtest": _df_records(ev / "demand_backtest.csv"),
        "candidates": _df_records(ev / "candidate_screening.csv"),
        "perturbation": _df_records(ev / "candidate_weight_perturbation.csv"),
        "scenarios": _df_records(ev / "economics_scenarios.csv"),
        "cashflow_13w": _df_records(ev / "economics_cashflow_13w.csv"),
        "sensitivity": _df_records(ev / "economics_sensitivity.csv"),
        "heatmap_age_income": _df_records(ev / "heatmap_age_income.csv"),
        "hist_buyer_spend": _df_records(ev / "hist_buyer_spend_2022.csv"),
        "hist_storage_price": _df_records(ev / "hist_storage_price.csv"),
        "cat_annual_ranks": _df_records(ev / "category_annual_ranks.csv"),
        "scatter_days_spend": _df_records(ev / "scatter_active_days_spend_2022.csv"),
        "econ_config": cfg["economics"],
    }
    data_json = json.dumps(payload, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>亚马逊美国站消费需求分析与跨境选品决策看板 | Amazon US Consumer Analytics</title>
<script src="./plotly.min.js"></script>
<style>
  :root {{
    --navy: #051c2c;
    --slate: #2d4f9f;
    --teal: #00a8ed;
    --blue: #153ded;
    --orange: #ee884c;
    --gold: #3abcf0;
    --bg: #f8fafc;
    --card: #FFFFFF;
    --text: #051c2c;
    --muted: #64748B;
    --border: #E2E8F0;
    --pass: #153ded;
    --pass-bg: #dbeafe;
    --warn: #c2410c;
    --warn-bg: #ffedd5;
    --danger: #B91C1C;
    --danger-bg: #FEE2E2;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "Microsoft YaHei", "PingFang SC", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }}
  header {{
    background: #051c2c;
    border-left: 8px solid #153ded;
    color: #fff;
    padding: 18px 28px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    box-shadow: 0 2px 10px rgba(5, 28, 44, 0.16);
  }}
  .brand h1 {{ font-size: 1.28rem; font-weight: 700; letter-spacing: 0.3px; }}
  .brand p {{ font-size: 0.82rem; color: #CBD5E1; margin-top: 3px; }}
  .header-right {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
  .badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
  }}
  .badge-info {{ background: rgba(255,255,255,0.16); color: #F8FAFC; }}
  .badge-hist {{ background: #DBEAFE; color: #1E40AF; }}
  .badge-assum {{ background: var(--warn-bg); color: var(--warn); }}
  .badge-pass {{ background: var(--pass-bg); color: var(--pass); }}
  .badge-pending {{ background: var(--danger-bg); color: var(--danger); }}
  .lang-btn {{
    background: rgba(255,255,255,0.15);
    color: #fff;
    border: 1px solid rgba(255,255,255,0.35);
    padding: 5px 12px;
    border-radius: 6px;
    cursor: pointer;
    font-size: 0.8rem;
    font-weight: 600;
  }}
  .lang-btn:hover {{ background: rgba(255,255,255,0.28); }}
  nav {{
    background: #fff;
    border-bottom: 1px solid var(--border);
    padding: 0 24px;
    display: flex;
    gap: 6px;
    overflow-x: auto;
    position: sticky;
    top: 0;
    z-index: 20;
  }}
  .tab-btn {{
    padding: 13px 16px;
    border: none;
    background: transparent;
    color: var(--muted);
    font-size: 0.9rem;
    font-weight: 600;
    cursor: pointer;
    border-bottom: 3px solid transparent;
    white-space: nowrap;
    transition: all 0.15s;
  }}
  .tab-btn:hover {{ color: var(--navy); }}
  .tab-btn.active {{ color: var(--navy); border-bottom-color: var(--orange); }}
  main {{ max-width: 1420px; margin: 20px auto; padding: 0 20px 36px; }}
  .page {{ display: none; }}
  .page.active {{ display: block; }}
  .filter-bar {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 12px 18px;
    margin-bottom: 16px;
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
  }}
  .filter-group {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 0.85rem; }}
  .filter-group label {{ font-weight: 600; color: var(--slate); }}
  select, input[type="range"] {{
    padding: 5px 10px;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    font-size: 0.85rem;
    background: #fff;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px;
    margin-bottom: 18px;
  }}
  .kpi-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-top: 4px solid var(--navy);
    border-radius: 10px;
    padding: 14px 16px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }}
  .kpi-card.accent {{ border-top-color: var(--orange); }}
  .kpi-card.teal {{ border-top-color: var(--teal); }}
  .kpi-label {{ font-size: 0.78rem; color: var(--muted); font-weight: 600; }}
  .kpi-value {{ font-size: 1.55rem; font-weight: 700; color: var(--navy); margin: 4px 0; }}
  .kpi-sub {{ font-size: 0.75rem; color: var(--muted); }}
  .grid-2 {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
    margin-bottom: 16px;
  }}
  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px 18px;
    margin-bottom: 16px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }}
  .card-hdr {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .card-title {{ font-size: 0.98rem; font-weight: 700; color: var(--navy); }}
  .chart-box {{ width: 100%; height: 360px; }}
  .chart-box-tall {{ width: 100%; height: 430px; }}
  .chart-footer {{ font-size: 0.74rem; color: var(--muted); margin-top: 6px; border-top: 1px dashed var(--border); padding-top: 6px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  th, td {{ padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ background: #F8FAFC; color: var(--slate); font-weight: 700; }}
  tr:hover td {{ background: #F8FAFC; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .slider-panel {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 12px;
    background: #F8FAFC;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px;
    margin-bottom: 14px;
  }}
  .slider-item {{ display: flex; flex-direction: column; gap: 4px; font-size: 0.82rem; }}
  .slider-item strong {{ color: var(--navy); }}
  .notice-box {{
    background: #FFFBEB;
    border-left: 4px solid var(--orange);
    padding: 12px 16px;
    border-radius: 6px;
    font-size: 0.84rem;
    color: #78350F;
    margin-bottom: 16px;
  }}
  footer {{
    text-align: center;
    color: var(--muted);
    font-size: 0.78rem;
    padding: 18px 20px;
    border-top: 1px solid var(--border);
    background: #fff;
  }}
  @media (max-width: 960px) {{
    .grid-2 {{ grid-template-columns: 1fr; }}
    .chart-box {{ height: 320px; }}
    header {{ padding: 14px 16px; }}
    main {{ padding: 0 12px 28px; }}
  }}
  @media (max-width: 640px) {{
    .kpi-grid {{ grid-template-columns: 1fr; }}
    .slider-panel {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1 id="hdr-title">亚马逊美国站消费需求分析与跨境电商选品决策</h1>
    <p id="hdr-sub">陈凯迪 · 扬州大学金融专硕个人作品集 ｜ Open E-commerce 1.0 (2018–2022) ｜ HTML 离线实现（PBIX 导入套件已随附）</p>
  </div>
  <div class="header-right">
    <span class="badge badge-info">100% 离线零 CDN</span>
    <span class="badge badge-info">仅含匿名聚合数据</span>
    <button class="lang-btn" id="lang-toggle" onclick="toggleLang()">EN / 中文</button>
  </div>
</header>

<nav>
  <button class="tab-btn active" data-page="p1" onclick="showPage('p1', this)">01 消费需求总览</button>
  <button class="tab-btn" data-page="p2" onclick="showPage('p2', this)">02 消费者画像与留存</button>
  <button class="tab-btn" data-page="p3" onclick="showPage('p3', this)">03 商品结构与赛道筛选</button>
  <button class="tab-btn" data-page="p4" onclick="showPage('p4', this)">04 统计模型与数据证据</button>
  <button class="tab-btn" data-page="p5" onclick="showPage('p5', this)">05 选品决策与盈利模拟</button>
</nav>

<main>
  <!-- ==================== PAGE 1 ==================== -->
  <section id="p1" class="page active">
    <div class="filter-bar">
      <div class="filter-group">
        <label for="f-period">观察期间：</label>
        <select id="f-period" onchange="renderPage1()">
          <option value="ALL">全周期 (2018–2022, 60个月)</option>
          <option value="PRE">Pre-COVID (2018-01~2020-02)</option>
          <option value="SURGE">COVID 激增期 (2020-03~2021-06)</option>
          <option value="POST">后疫情常态期 (2021-07~2022-12)</option>
          <option value="2022">仅 2022 年 (最近完整年度)</option>
        </select>
        <label for="f-usd-mode">金额口径：</label>
        <select id="f-usd-mode" onchange="renderPage1()">
          <option value="nominal">名义美元 (Nominal USD)</option>
          <option value="real">BLS CPI 校准实际美元 (2018-01=100)</option>
        </select>
      </div>
      <div><span class="badge badge-hist">observed_historical</span></div>
    </div>

    <div class="kpi-grid" id="p1-kpis"></div>

    <div class="card">
      <div class="card-hdr">
        <span class="card-title">三联麦肯锡环形结构总览（商品形态 · 2022 RFM 集中度 · 全站单价带）</span>
        <span class="badge badge-hist">Donut Composition</span>
      </div>
      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 10px;">
        <div id="chart-p1-donut1" style="height:260px;"></div>
        <div id="chart-p1-donut2" style="height:260px;"></div>
        <div id="chart-p1-donut3" style="height:260px;"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <span class="card-title">月度样本商品支出与活跃买家数趋势（支持鼠标悬停与缩放）</span>
        <span class="badge badge-hist" id="p1-filter-status">全部 60 个月 · 名义美元</span>
      </div>
      <div id="chart-p1-monthly" class="chart-box"></div>
      <div class="chart-footer">数据来源：OE10_PURCHASES (2018-01~2022-12) &amp; MACRO_BLS_CPI (CPIAUCNS)｜口径：购买记录行（非唯一订单号），名义支出按单价×数量计算。</div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr">
          <span class="card-title">年度支出增长 LMDI 精确拆解：S = U × (L/U) × (S/L)</span>
          <span class="badge badge-hist">精确恒等式 · 残差=0</span>
        </div>
        <div id="chart-p1-lmdi" class="chart-box"></div>
        <div class="chart-footer">算术结构贡献分解，非因果归因；2022 年支出回落主要由人均购买记录数 (L/U) 下降驱动。</div>
      </div>
      <div class="card">
        <div class="card-hdr">
          <span class="card-title">季度样本指数 vs 平衡面板 vs US Census ECOMNSA</span>
          <span class="badge badge-hist">2018-Q1 = 100</span>
        </div>
        <div id="chart-p1-macro" class="chart-box"></div>
        <div class="chart-footer">US Census 宏观电商仅作趋势参照背景，严禁作为样本市场份额分母。</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr"><span class="card-title">跨年度月度季节性指数（总支出 vs 人均校正）</span></div>
        <div id="chart-p1-season" class="chart-box"></div>
        <div class="chart-footer">11–12 月 Q4 旺季及 7 月 Prime Day 呈现持续跨年峰值特征。</div>
      </div>
      <div class="card">
        <div class="card-hdr"><span class="card-title">Top 12 州样本买家占比 vs 全美 18+ 人口占比</span></div>
        <div id="chart-p1-states" class="chart-box"></div>
        <div class="chart-footer">仅展示 n≥30 州；用于评估志愿者样本的地理代表性，避免把样本州总支出当当地消费力。</div>
      </div>
    </div>
  </section>

  <!-- ==================== PAGE 2 ==================== -->
  <section id="p2" class="page">
    <div class="filter-bar">
      <div class="filter-group">
        <label for="f-demo-dim">人口统计维度（隐私脱敏，仅 n≥30）：</label>
        <select id="f-demo-dim" onchange="renderPage2Demo()">
          <option value="income_tier">家庭年收入三档 (Income Tier)</option>
          <option value="income_group">家庭年收入细档 (Income Group)</option>
          <option value="age_group">年龄区间 (Age Group)</option>
        </select>
      </div>
      <div><span class="badge badge-hist">2022 RFM 截点：2022-12-31 · F=活跃购买日数</span></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr"><span class="card-title">规则型 RFM 客群分层：买家占比 vs 支出贡献占比（2022）</span></div>
        <div id="chart-p2-rfm" class="chart-box"></div>
        <div class="chart-footer">低活跃组指样本观察窗内低频出现，不等同于亚马逊平台真实流失。</div>
      </div>
      <div class="card">
        <div class="card-hdr"><span class="card-title">标准化 log1p RFM K-Means 聚类画像（交叉验证）</span></div>
        <div id="chart-p2-kmeans" class="chart-box"></div>
        <div class="chart-footer">基于 2022 年活跃买家标准化 log1p(R,F,M) 聚类，双随机种子稳定性 ARI 接近 1.0。</div>
      </div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <span class="card-title">首次观察购买月份 Cohort 留存矩阵（M+0 至 M+12，右删失格显式置空）</span>
        <span class="badge badge-hist">首批 n≥30 队列</span>
      </div>
      <div id="chart-p2-cohort" class="chart-box-tall"></div>
      <div class="chart-footer">首次观察月份 ≠ 首次注册/首购日期；超出 2022-12 观察截点的单元格显式遮蔽为 null，避免右删失伪下跌。</div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr"><span class="card-title">年龄 × 家庭收入交叉热力矩阵（5年人均支出，n≥30）</span></div>
        <div id="chart-p2-age-income-hm" class="chart-box"></div>
        <div class="chart-footer">35–64 岁高收入家庭人均 5 年支出超 $14K–$15K，为多件套装核心客群。</div>
      </div>
      <div class="card">
        <div class="card-hdr"><span class="card-title">2022 活跃买家年度支出分布直方图（中位 $1,344 vs 均值 $2,204）</span></div>
        <div id="chart-p2-hist" class="chart-box"></div>
        <div class="chart-footer">典型右偏长尾分布，支持非参数检验与 log1p 稳健回归设定。</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr"><span class="card-title">人口统计分层：5 年人均累计支出（均值 vs 中位数）</span></div>
        <div id="chart-p2-demo" class="chart-box"></div>
        <div class="chart-footer">严格剔除健康/医疗/种族/性取向等敏感问卷字段；仅用于需求画像，不作个体排斥定价。</div>
      </div>
      <div class="card">
        <div class="card-hdr"><span class="card-title">RFM 观察窗口敏感性对比（6m / 12m / 24m）</span></div>
        <div id="tbl-p2-rfm-sens"></div>
        <div class="chart-footer">主口径选用 12 个月（2022 全年），同步核验 6 个月与 24 个月窗口下的买家覆盖与中位支出稳健性。</div>
      </div>
    </div>
  </section>

  <!-- ==================== PAGE 3 ==================== -->
  <section id="p3" class="page">
    <div class="filter-bar">
      <div class="filter-group">
        <label for="f-topn">展示品类数量 Top N：</label>
        <input type="range" id="f-topn" min="8" max="25" value="15" oninput="document.getElementById('topn-val').textContent=this.value; renderPage3Cats();">
        <strong id="topn-val">15</strong>
      </div>
      <div>
        <span class="badge badge-hist">历史证据：2018–2022</span>
        <span class="badge badge-pending">当前竞品快照：PENDING_LIVE_VERIFICATION</span>
      </div>
    </div>

    <div class="notice-box">
      <strong>历史与当前严格隔离声明：</strong>左侧与上方全部数据来自 2018–2022 年 Open E-commerce 1.0 真实历史样本（<code>observed_historical</code>）。因本环境未获 Amazon Seller API / Keepa 授权导出，当前市场竞争快照与评论文本标注为 <strong>待现场核验 (PENDING)</strong>，已配套 <code>docs/market_snapshot_template.csv</code> 与核验清单，绝不虚构 BSR 或销量。
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr"><span class="card-title">Top N 已知品类 Pareto 支出与累计贡献</span></div>
        <div id="chart-p3-pareto" class="chart-box"></div>
        <div class="chart-footer">剔除 UNKNOWN 后展示已知品类支出排名；头部品类集中度有限，长尾细分需求广阔。</div>
      </div>
      <div class="card">
        <div class="card-hdr"><span class="card-title">全站单价带分布：购买记录占比 vs 支出贡献占比</span></div>
        <div id="chart-p3-pband" class="chart-box"></div>
        <div class="chart-footer">$10–$35 价格带贡献最高单量频次且完美落入 Amazon 2026 标准件 FBA $10–$50 核心费率带。</div>
      </div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <span class="card-title">三大低合规风险备选赛道横向对比（排除儿童/食品/医疗/带电高风险词）</span>
        <span class="badge badge-pass">选定主赛道：家居收纳 (Home Storage)</span>
      </div>
      <div id="tbl-p3-tracks"></div>
      <div class="chart-footer">家居收纳在样本总支出、覆盖买家数与 ASIN 丰富度上全面领先非电宠物与非电办公收纳，且物理属性适合小批量海运试销。</div>
    </div>
  </section>

  <!-- ==================== PAGE 4 ==================== -->
  <section id="p4" class="page">
    <div class="notice-box">
      <strong>评论 NLP 模块诚实状态：</strong>公开语料 <code>McAuley-Lab/Amazon-Reviews-2023</code> 在本机直连网络下出现 SSL 握手中断，且无授权商业评论导出。依据“无评论则取消 NLP、不编造用户痛点”原则，本页聚焦<strong>已完成实跑验证的数据质量门禁、三方对账与深度统计/ML 模型证据</strong>。
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr">
          <span class="card-title">实证回归：家居收纳季度支出 log1p(S) 用户聚类稳健 SE</span>
          <span class="badge badge-hist" id="p4-ols-meta">OLS · Cluster SE</span>
        </div>
        <div id="chart-p4-ols" class="chart-box"></div>
        <div class="chart-footer">95% 置信区间基于 consumer_key 聚类稳健标准误，最大 VIF 远低于 5；仅代表样本内统计关联而非因果效应。</div>
      </div>
      <div class="card">
        <div class="card-hdr">
          <span class="card-title">未来 90 天观察购买预测（严格时间切分 + 未见用户泛化）</span>
          <span class="badge badge-pass">Zero Data Leakage</span>
        </div>
        <div id="chart-p4-ml" class="chart-box"></div>
        <div class="chart-footer">训练集 2022Q1 截点 → 验证集 2022Q2 截点（选阈值）→ 测试集 2022Q3 截点预测 Q4；标签为样本内观察购买而非平台真实流失。</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr"><span class="card-title">非参数检验（Kruskal-Wallis / Mann-Whitney U + BH-FDR 校正）</span></div>
        <div id="tbl-p4-stat"></div>
      </div>
      <div class="card">
        <div class="card-hdr"><span class="card-title">2022 滚动时间回测（Seasonal Naive vs Holt-Winters ETS）</span></div>
        <div id="tbl-p4-backtest"></div>
        <div class="chart-footer">严格限于 2018–2022 样本内回测，不将历史志愿者样本外推至 2026 实时市场。</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-hdr">
          <span class="card-title">原始 185 万行数据质量状态与口径敏感性</span>
          <span class="badge badge-pass">SQL vs Pandas 100% 对账一致</span>
        </div>
        <div id="tbl-p4-scopes"></div>
      </div>
      <div class="card">
        <div class="card-hdr"><span class="card-title">SQL 星型数仓完整性自动化门禁（17 项全 PASS）</span></div>
        <div id="tbl-p4-qa"></div>
      </div>
    </div>
  </section>

  <!-- ==================== PAGE 5 ==================== -->
  <section id="p5" class="page">
    <div class="notice-box">
      <strong>财务测算口径提示 (assumption)：</strong>本页盈利、盈亏平衡与 13 周资金峰值与 <code>models/Amazon_US_Product_Selection_Model.xlsx</code> 采用完全一致的公式逻辑，已通过原生 Excel 16.0 COM 实测对账。所有收益结果均为<strong>情景假设</strong>，绝不代表真实卖家历史业绩。
    </div>

    <div class="card">
      <div class="card-hdr">
        <span class="card-title">第一阶段选品权重实时交互实验室（调整权重自动归一化并重排候选名次）</span>
        <span class="badge badge-hist">历史需求初筛</span>
      </div>
      <div class="slider-panel">
        <div class="slider-item">
          <label>需求规模权重：<strong id="w-scale-v">35%</strong></label>
          <input type="range" id="w-scale" min="10" max="60" value="35" oninput="renderPage5Screening()">
        </div>
        <div class="slider-item">
          <label>买家覆盖权重：<strong id="w-reach-v">25%</strong></label>
          <input type="range" id="w-reach" min="10" max="60" value="25" oninput="renderPage5Screening()">
        </div>
        <div class="slider-item">
          <label>历史趋势权重：<strong id="w-trend-v">20%</strong></label>
          <input type="range" id="w-trend" min="10" max="60" value="20" oninput="renderPage5Screening()">
        </div>
        <div class="slider-item">
          <label>月度稳定权重：<strong id="w-stab-v">20%</strong></label>
          <input type="range" id="w-stab" min="10" max="60" value="20" oninput="renderPage5Screening()">
        </div>
      </div>
      <div id="tbl-p5-cand"></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <span class="card-title">单品单位经济与 13 周资金峰值 What-If 实时模拟器</span>
        <div class="filter-group">
          <label for="sim-cand">候选商品：</label>
          <select id="sim-cand" onchange="loadCandidateDefaults()"></select>
          <label for="sim-scen">预设情景：</label>
          <select id="sim-scen" onchange="loadCandidateDefaults()">
            <option value="Base">基准情景 (Base)</option>
            <option value="Optimistic">乐观情景 (Optimistic)</option>
            <option value="Pessimistic">悲观情景 (Pessimistic)</option>
          </select>
        </div>
      </div>

      <div class="slider-panel">
        <div class="slider-item">
          <label>目标售价：<strong id="sv-price">$29.99</strong></label>
          <input type="range" id="sl-price" min="12" max="45" step="0.01" value="29.99" oninput="runLiveSimulator()">
        </div>
        <div class="slider-item">
          <label>汇率 FX (CNY/USD)：<strong id="sv-fx">6.66</strong></label>
          <input type="range" id="sl-fx" min="6.10" max="7.30" step="0.02" value="6.66" oninput="runLiveSimulator()">
        </div>
        <div class="slider-item">
          <label>广告费率 TACOS：<strong id="sv-tacos">14.0%</strong></label>
          <input type="range" id="sl-tacos" min="5" max="30" step="0.5" value="14" oninput="runLiveSimulator()">
        </div>
        <div class="slider-item">
          <label>退货率：<strong id="sv-ret">6.0%</strong></label>
          <input type="range" id="sl-ret" min="1" max="18" step="0.5" value="6" oninput="runLiveSimulator()">
        </div>
        <div class="slider-item">
          <label>美国进口关税率：<strong id="sv-tariff">25.0%</strong></label>
          <input type="range" id="sl-tariff" min="0" max="50" step="1" value="25" oninput="runLiveSimulator()">
        </div>
      </div>

      <div class="kpi-grid" id="p5-sim-kpis"></div>

      <div class="grid-2">
        <div>
          <div id="chart-p5-waterfall" class="chart-box"></div>
        </div>
        <div>
          <div id="chart-p5-cashflow" class="chart-box"></div>
        </div>
      </div>
      <div class="chart-footer">硬门槛校验：基准单件贡献率 ≥ 18% 且 13 周营运资金峰值 ≤ $12,000；固定成本 = $39.99 专业月租 + $220 运营杂费。</div>
    </div>

    <div class="card">
      <div class="card-hdr"><span class="card-title">5 个候选三情景月度经营利润横向对比</span><span class="badge badge-assum">assumption</span></div>
      <div id="chart-p5-scenarios" class="chart-box"></div>
    </div>
  </section>
</main>

<footer>
  亚马逊美国站消费需求分析与跨境电商选品决策 (Amazon-US-Consumer-Analytics) ｜ 作者：陈凯迪（扬州大学金融专业硕士在读）｜ 数据截点：历史 2018–2022 / 费率参考 2026-12-01 ｜ 仅供作品集展示，非亚马逊官方报告
</footer>

<script>
const DATA = {data_json};
let CURRENT_LANG = 'zh';
const NAVY = '#051c2c', SLATE = '#2d4f9f', TEAL = '#00a8ed', BLUE = '#153ded', ORANGE = '#ee884c', GOLD = '#3abcf0', RED = '#c2410c', GRAY = '#94a3b8';
const PLOT_CFG = {{ responsive: true, displayModeBar: false }};

const fmtUSD = (v, d=2) => '$' + Number(v).toLocaleString('en-US', {{minimumFractionDigits: d, maximumFractionDigits: d}});
const fmtInt = (v) => Math.round(Number(v)).toLocaleString('en-US');
const fmtPct = (v, d=1) => Number(v).toFixed(d) + '%';

function toggleLang() {{
  CURRENT_LANG = CURRENT_LANG === 'zh' ? 'en' : 'zh';
  document.getElementById('hdr-title').textContent = CURRENT_LANG === 'zh'
    ? '亚马逊美国站消费需求分析与跨境电商选品决策'
    : 'Amazon US Consumer Analytics & Cross-border Product Selection';
  document.getElementById('hdr-sub').textContent = CURRENT_LANG === 'zh'
    ? '陈凯迪 · 扬州大学金融专硕个人作品集 ｜ Open E-commerce 1.0 (2018–2022) ｜ HTML 离线实现（PBIX 导入套件已随附）'
    : 'Chen Kaidi · M.Fin Portfolio (Yangzhou Univ.) | Open E-commerce 1.0 (2018-2022) | Offline HTML Dashboard (Power BI Starter Kit Included)';
  const tabLabels = CURRENT_LANG === 'zh'
    ? ['01 消费需求总览', '02 消费者画像与留存', '03 商品结构与赛道筛选', '04 统计模型与数据证据', '05 选品决策与盈利模拟']
    : ['01 Demand Overview', '02 Consumer & Cohort', '03 Products & Tracks', '04 Stats & QA Evidence', '05 Selection & Economics'];
  document.querySelectorAll('.tab-btn').forEach((b, idx) => b.textContent = tabLabels[idx]);
}}

function showPage(pid, btn) {{
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.getElementById(pid).classList.add('active');
  if (btn) btn.classList.add('active');
  setTimeout(() => {{
    if (pid === 'p1') renderPage1();
    if (pid === 'p2') renderPage2();
    if (pid === 'p3') renderPage3();
    if (pid === 'p4') renderPage4();
    if (pid === 'p5') {{ renderPage5Screening(); runLiveSimulator(); renderPage5Scenarios(); }}
    window.dispatchEvent(new Event('resize'));
  }}, 30);
}}

// -------------------- PAGE 1 --------------------
function renderPage1() {{
  const period = document.getElementById('f-period').value;
  const usdMode = document.getElementById('f-usd-mode').value;
  let rows = DATA.monthly;
  if (period === 'PRE') rows = rows.filter(r => r.covid_period.startsWith('Pre-COVID'));
  else if (period === 'SURGE') rows = rows.filter(r => r.covid_period.startsWith('COVID Surge'));
  else if (period === 'POST') rows = rows.filter(r => r.covid_period.startsWith('Post-Surge'));
  else if (period === '2022') rows = rows.filter(r => r.year === 2022);

  const spendKey = usdMode === 'real' ? 'real_spend_2018_usd' : 'sample_spend_usd';
  const totalSpend = rows.reduce((a, r) => a + r[spendKey], 0);
  const totalLines = rows.reduce((a, r) => a + r.purchase_lines, 0);
  const totalUnits = rows.reduce((a, r) => a + r.total_units, 0);
  const avgMonthlyBuyers = rows.reduce((a, r) => a + r.active_buyers, 0) / rows.length;
  const weightedASP = totalSpend / totalUnits;
  const buyersLabel = period === 'ALL' ? fmtInt(DATA.etl_summary.active_buyers) + ' (5年去重)' : fmtInt(avgMonthlyBuyers) + ' (月均活跃)';

  document.getElementById('p1-filter-status').textContent = `${{rows.length}} 个月 · ${{usdMode === 'real' ? '2018 CPI 实际美元' : '名义美元'}}`;
  document.getElementById('p1-kpis').innerHTML = `
    <div class="kpi-card"><div class="kpi-label">样本商品总支出 (${{usdMode==='real'?'2018 实际':'名义'}})</div><div class="kpi-value">${{fmtUSD(totalSpend, 0)}}</div><div class="kpi-sub">单价×数量 · 不含未披露税费退货</div></div>
    <div class="kpi-card teal"><div class="kpi-label">有效购买记录数 (Lines)</div><div class="kpi-value">${{fmtInt(totalLines)}}</div><div class="kpi-sub">总件数 ${{fmtInt(totalUnits)}} · 非唯一订单数</div></div>
    <div class="kpi-card"><div class="kpi-label">样本活跃买家规模</div><div class="kpi-value">${{buyersLabel}}</div><div class="kpi-sub">5年平衡面板固定买家 ${{fmtInt(DATA.etl_summary.balanced_panel_buyers)}} 人</div></div>
    <div class="kpi-card accent"><div class="kpi-label">加权平均商品单价 (ASP)</div><div class="kpi-value">${{fmtUSD(weightedASP, 2)}}</div><div class="kpi-sub">每购买记录均额 ${{fmtUSD(totalSpend/totalLines, 2)}}</div></div>
  `;

  // McKinsey Triple Donuts on Page 1
  const physS = DATA.etl_summary.physical_spend_usd;
  const digS = DATA.etl_summary.valid_spend_usd - physS;
  Plotly.newPlot('chart-p1-donut1', [{{
    type: 'pie', hole: 0.60, values: [physS, digS], labels: ['实体物理商品', '数字/礼品卡(排除)'],
    marker: {{ colors: [NAVY, GOLD] }}, textinfo: 'percent', hoverinfo: 'label+value+percent'
  }}], {{ title: {{text: '实体商品占比 96.8%', font: {{size: 12, color: NAVY}}}}, margin: {{t: 34, b: 16, l: 10, r: 10}}, legend: {{orientation: 'h', y: -0.05}} }}, PLOT_CFG);

  const rfmMap = Object.fromEntries(DATA.rfm.map(r => [r.rfm_segment, r.total_spend_usd]));
  Plotly.newPlot('chart-p1-donut2', [{{
    type: 'pie', hole: 0.60,
    values: [rfmMap['High-Value Core']||0, rfmMap['High-Spend Cooling']||0, (rfmMap['Active Loyal']||0)+(rfmMap['Moderate Activity']||0), (rfmMap['Low-Activity / Dormant-in-Sample']||0)+(rfmMap['Recent Light']||0)],
    labels: ['High-Value Core', 'High-Spend Cooling', 'Active & Moderate', 'Low-Activity & Light'],
    marker: {{ colors: [NAVY, BLUE, TEAL, '#cbd5e1'] }}, textinfo: 'percent'
  }}], {{ title: {{text: 'Top 20.5% 买家贡献 46.5%', font: {{size: 12, color: NAVY}}}}, margin: {{t: 34, b: 16, l: 10, r: 10}}, legend: {{orientation: 'h', y: -0.08}} }}, PLOT_CFG);

  const pbMap = Object.fromEntries(DATA.price_bands.map(r => [r.price_band, r.sample_spend_usd]));
  Plotly.newPlot('chart-p1-donut3', [{{
    type: 'pie', hole: 0.60,
    values: [pbMap['<$10']||0, pbMap['$10-$20']||0, pbMap['$20-$35']||0, pbMap['$35-$60']||0, (pbMap['$60-$100']||0)+(pbMap['>$100']||0)],
    labels: ['<$10', '$10-$20', '$20-$35', '$35-$60', '>$60'],
    marker: {{ colors: ['#cbd5e1', GOLD, BLUE, SLATE, ORANGE] }}, textinfo: 'percent'
  }}], {{ title: {{text: '$10–$60 价格带占 58.7%', font: {{size: 12, color: NAVY}}}}, margin: {{t: 34, b: 16, l: 10, r: 10}}, legend: {{orientation: 'h', y: -0.05}} }}, PLOT_CFG);

  Plotly.newPlot('chart-p1-monthly', [
    {{ x: rows.map(r => r.year_month), y: rows.map(r => r[spendKey]), type: 'scatter', mode: 'lines+markers', name: usdMode==='real'?'CPI实际支出(USD)':'名义支出(USD)', line: {{color: NAVY, width: 2.4}}, marker: {{size: 4}} }},
    {{ x: rows.map(r => r.year_month), y: rows.map(r => r.active_buyers), type: 'bar', name: '月活跃买家数', yaxis: 'y2', marker: {{color: 'rgba(42,157,143,0.28)'}} }}
  ], {{
    margin: {{t: 20, r: 55, b: 45, l: 65}},
    yaxis: {{title: '月度支出 (USD)', gridcolor: '#E2E8F0'}},
    yaxis2: {{title: '活跃买家数', overlaying: 'y', side: 'right', showgrid: false}},
    legend: {{orientation: 'h', y: 1.12}}
  }}, PLOT_CFG);

  const lmdi = DATA.lmdi;
  Plotly.newPlot('chart-p1-lmdi', [
    {{ x: lmdi.map(r => r.period), y: lmdi.map(r => r.contrib_active_buyers_usd), type: 'bar', name: '活跃买家数 (U)', marker: {{color: NAVY}} }},
    {{ x: lmdi.map(r => r.period), y: lmdi.map(r => r.contrib_lines_per_buyer_usd), type: 'bar', name: '人均购买记录 (L/U)', marker: {{color: TEAL}} }},
    {{ x: lmdi.map(r => r.period), y: lmdi.map(r => r.contrib_spend_per_line_usd), type: 'bar', name: '行均支出 (S/L)', marker: {{color: ORANGE}} }},
    {{ x: lmdi.map(r => r.period), y: lmdi.map(r => r.delta_spend_usd), type: 'scatter', mode: 'lines+markers', name: '净增量 ΔS', line: {{color: '#111827', width: 2}}, marker: {{size: 7, symbol: 'diamond'}} }}
  ], {{
    barmode: 'group', margin: {{t: 20, r: 20, b: 40, l: 65}},
    yaxis: {{title: '增量分解 (USD)', gridcolor: '#E2E8F0'}},
    legend: {{orientation: 'h', y: 1.15}}
  }}, PLOT_CFG);

  const qm = DATA.quarterly_macro;
  Plotly.newPlot('chart-p1-macro', [
    {{ x: qm.map(r => r.year_quarter), y: qm.map(r => r.sample_index_2018q1), name: '全样本指数', line: {{color: NAVY, width: 2.3}} }},
    {{ x: qm.map(r => r.year_quarter), y: qm.map(r => r.balanced_index_2018q1), name: '5年平衡面板指数', line: {{color: TEAL, width: 2, dash: 'dash'}} }},
    {{ x: qm.map(r => r.year_quarter), y: qm.map(r => r.census_ecom_index_2018q1), name: 'US Census ECOMNSA', line: {{color: ORANGE, width: 2.2}} }}
  ], {{
    margin: {{t: 20, r: 20, b: 50, l: 55}},
    yaxis: {{title: '指数 (2018-Q1=100)', gridcolor: '#E2E8F0'}},
    legend: {{orientation: 'h', y: 1.15}}
  }}, PLOT_CFG);

  const sea = DATA.seasonality;
  Plotly.newPlot('chart-p1-season', [
    {{ x: sea.map(r => r.month + '月'), y: sea.map(r => r.spend_seasonality_index), type: 'bar', name: '总支出季节指数', marker: {{color: NAVY}} }},
    {{ x: sea.map(r => r.month + '月'), y: sea.map(r => r.per_buyer_seasonality_index), type: 'scatter', mode: 'lines+markers', name: '人均支出季节指数', line: {{color: ORANGE, width: 2.2}} }}
  ], {{
    margin: {{t: 20, r: 20, b: 40, l: 55}},
    yaxis: {{title: '季节指数 (年均=100)', gridcolor: '#E2E8F0'}},
    legend: {{orientation: 'h', y: 1.15}}
  }}, PLOT_CFG);

  const st = DATA.states.filter(r => r.state_code !== 'UNKNOWN').slice(0, 12).reverse();
  Plotly.newPlot('chart-p1-states', [
    {{ y: st.map(r => r.state_code), x: st.map(r => r.sample_buyer_share_pct), type: 'bar', orientation: 'h', name: '样本买家占比 (%)', marker: {{color: TEAL}} }},
    {{ y: st.map(r => r.state_code), x: st.map(r => r.us_adult_pop_share_pct), type: 'bar', orientation: 'h', name: '全美18+人口占比 (%)', marker: {{color: GRAY}} }}
  ], {{
    barmode: 'group', margin: {{t: 20, r: 20, b: 40, l: 45}},
    xaxis: {{title: '占比 (%)', gridcolor: '#E2E8F0'}},
    legend: {{orientation: 'h', y: 1.15}}
  }}, PLOT_CFG);
}}

// -------------------- PAGE 2 --------------------
function renderPage2() {{
  const rfm = [...DATA.rfm].sort((a,b) => a.spend_share_pct - b.spend_share_pct);
  Plotly.newPlot('chart-p2-rfm', [
    {{ y: rfm.map(r => r.rfm_segment), x: rfm.map(r => r.buyer_share_pct), type: 'bar', orientation: 'h', name: '买家占比 (%)', marker: {{color: SLATE}} }},
    {{ y: rfm.map(r => r.rfm_segment), x: rfm.map(r => r.spend_share_pct), type: 'bar', orientation: 'h', name: '支出占比 (%)', marker: {{color: ORANGE}} }}
  ], {{ barmode: 'group', margin: {{t: 15, r: 20, b: 40, l: 170}}, xaxis: {{title: '占比 (%)'}}, legend: {{orientation: 'h', y: 1.14}} }}, PLOT_CFG);

  const km = [...DATA.kmeans_profiles].sort((a,b) => a.spend_share_pct - b.spend_share_pct);
  Plotly.newPlot('chart-p2-kmeans', [
    {{ y: km.map(r => r.cluster_label), x: km.map(r => r.buyer_share_pct), type: 'bar', orientation: 'h', name: '买家占比 (%)', marker: {{color: NAVY}} }},
    {{ y: km.map(r => r.cluster_label), x: km.map(r => r.spend_share_pct), type: 'bar', orientation: 'h', name: '支出占比 (%)', marker: {{color: TEAL}} }}
  ], {{ barmode: 'group', margin: {{t: 15, r: 20, b: 40, l: 195}}, xaxis: {{title: '占比 (%)'}}, legend: {{orientation: 'h', y: 1.14}} }}, PLOT_CFG);

  // Cohort Heatmap
  const cohorts = [...new Set(DATA.cohort.map(r => r.cohort_month))].slice(0, 16);
  const offsets = [...Array(13).keys()];
  const z = cohorts.map(cm => offsets.map(off => {{
    const rec = DATA.cohort.find(r => r.cohort_month === cm && r.month_offset === off);
    return (rec && !rec.is_right_censored) ? rec.retention_rate_pct : null;
  }}));
  const yLabels = cohorts.map(cm => {{
    const rec = DATA.cohort.find(r => r.cohort_month === cm);
    return `${{cm}} (n=${{rec.cohort_buyers}})`;
  }});
  Plotly.newPlot('chart-p2-cohort', [{{
    z: z.reverse(), x: offsets.map(o => 'M+' + o), y: yLabels.reverse(),
    type: 'heatmap', colorscale: 'YlGnBu', zmin: 20, zmax: 100,
    hovertemplate: 'Cohort: %{{y}}<br>Offset: %{{x}}<br>Retention: %{{z:.1f}}%<extra></extra>'
  }}], {{ margin: {{t: 15, r: 20, b: 40, l: 130}} }}, PLOT_CFG);

  renderPage2Demo();

  // Age x Income Cross Heatmap on Page 2
  const ages = ['18 - 24 years', '25 - 34 years', '35 - 44 years', '45 - 54 years', '55 - 64 years', '65 and older'];
  const incs = ['Low (<$50k)', 'Mid ($50k-$99k)', 'High ($100k+)'];
  const zAI = ages.map(a => incs.map(inc => {{
    const rec = DATA.heatmap_age_income.find(r => r.age_group === a && r.income_tier === inc);
    return rec ? rec.mean_spend_5yr : null;
  }}));
  Plotly.newPlot('chart-p2-age-income-hm', [{{
    z: zAI, x: ['低收入 (<$50k)', '中等收入 ($50k-$99k)', '高收入 ($100k+)'], y: ages,
    type: 'heatmap', colorscale: 'Blues', reversescale: false,
    text: zAI.map(row => row.map(v => v ? '$' + Math.round(v).toLocaleString() : 'n<30')),
    texttemplate: '%{{text}}', textfont: {{size: 11}}
  }}], {{ margin: {{t: 15, r: 20, b: 45, l: 110}} }}, PLOT_CFG);

  // 2022 Buyer Annual Spend Histogram on Page 2
  const hb = DATA.hist_buyer_spend;
  Plotly.newPlot('chart-p2-hist', [{{
    x: hb.map(r => r.bin_mid), y: hb.map(r => r.buyer_count), type: 'bar', name: '买家人数',
    marker: {{ color: TEAL, line: {{color: '#fff', width: 0.6}} }}
  }}], {{
    margin: {{t: 18, r: 20, b: 45, l: 55}},
    xaxis: {{ title: '2022 年单买家支出 (USD)' }}, yaxis: {{ title: '买家人数' }},
    shapes: [
      {{ type: 'line', x0: hb[0].median_all, x1: hb[0].median_all, y0: 0, y1: 720, line: {{color: BLUE, dash: 'dash', width: 2}} }},
      {{ type: 'line', x0: hb[0].mean_all, x1: hb[0].mean_all, y0: 0, y1: 720, line: {{color: ORANGE, dash: 'dash', width: 2}} }}
    ]
  }}, PLOT_CFG);

  const rs = DATA.rfm_sens;
  document.getElementById('tbl-p2-rfm-sens').innerHTML = `
    <table><thead><tr><th>观察窗口</th><th class="num">活跃买家</th><th class="num">窗口总支出(USD)</th><th class="num">中位活跃购买日</th><th class="num">中位支出(USD)</th></tr></thead>
    <tbody>${{rs.map(r => `<tr><td><strong>${{r.window_label}}</strong></td><td class="num">${{fmtInt(r.buyers)}}</td><td class="num">${{fmtUSD(r.spend_usd,0)}}</td><td class="num">${{r.median_active_days}}</td><td class="num">${{fmtUSD(r.median_spend,2)}}</td></tr>`).join('')}}</tbody></table>
  `;
}}

function renderPage2Demo() {{
  const dim = document.getElementById('f-demo-dim').value;
  const rows = DATA.demographics.filter(r => r.dimension === dim);
  Plotly.newPlot('chart-p2-demo', [
    {{ x: rows.map(r => `${{r.segment}} (n=${{r.buyers}})`), y: rows.map(r => r.mean_spend_per_buyer), type: 'bar', name: '人均支出均值 (USD)', marker: {{color: NAVY}} }},
    {{ x: rows.map(r => `${{r.segment}} (n=${{r.buyers}})`), y: rows.map(r => r.median_spend_per_buyer), type: 'bar', name: '人均支出中位数 (USD)', marker: {{color: TEAL}} }}
  ], {{ barmode: 'group', margin: {{t: 15, r: 20, b: 75, l: 60}}, yaxis: {{title: '5年累计支出 (USD)'}}, legend: {{orientation: 'h', y: 1.15}} }}, PLOT_CFG);
}}

// -------------------- PAGE 3 --------------------
function renderPage3() {{
  renderPage3Cats();
  const pb = DATA.price_bands;
  Plotly.newPlot('chart-p3-pband', [
    {{ x: pb.map(r => r.price_band), y: pb.map(r => r.line_share_pct), type: 'bar', name: '购买记录占比 (%)', marker: {{color: SLATE}} }},
    {{ x: pb.map(r => r.price_band), y: pb.map(r => r.spend_share_pct), type: 'bar', name: '支出贡献占比 (%)', marker: {{color: ORANGE}} }}
  ], {{ barmode: 'group', margin: {{t: 20, r: 20, b: 40, l: 55}}, yaxis: {{title: '占比 (%)'}}, legend: {{orientation: 'h', y: 1.14}} }}, PLOT_CFG);

  const tr = DATA.tracks;
  document.getElementById('tbl-p3-tracks').innerHTML = `
    <table><thead><tr><th>备选赛道</th><th class="num">购买行</th><th class="num">样本支出(USD)</th><th class="num">活跃买家数</th><th class="num">买家渗透率</th><th class="num">ASIN覆盖率</th><th class="num">加权ASP</th><th class="num">$10-$50占比</th><th class="num">19→22增速</th><th class="num">月度CV</th><th>选择结论</th></tr></thead>
    <tbody>${{tr.map((r, i) => `<tr>
      <td><strong>${{r.candidate_track}}</strong></td>
      <td class="num">${{fmtInt(r.purchase_lines)}}</td>
      <td class="num">${{fmtUSD(r.sample_spend_usd, 0)}}</td>
      <td class="num">${{fmtInt(r.active_buyers)}}</td>
      <td class="num">${{fmtPct(r.buyer_penetration_pct)}}</td>
      <td class="num">${{fmtPct(r.asin_coverage_pct)}}</td>
      <td class="num">${{fmtUSD(r.weighted_asp)}}</td>
      <td class="num">${{fmtPct(r.target_band_10_50_pct)}}</td>
      <td class="num">${{fmtPct(r.growth_2019_2022_pct)}}</td>
      <td class="num">${{r.monthly_spend_cv}}</td>
      <td>${{i===0?'<span class="badge badge-pass">首选深挖</span>':'<span class="badge badge-hist">次选对照</span>'}}</td>
    </tr>`).join('')}}</tbody></table>
  `;
}}

function renderPage3Cats() {{
  const topn = Number(document.getElementById('f-topn').value);
  const cats = DATA.categories.filter(r => r.clean_category !== 'UNKNOWN').slice(0, topn);
  Plotly.newPlot('chart-p3-pareto', [
    {{ x: cats.map(r => r.clean_category), y: cats.map(r => r.sample_spend_usd), type: 'bar', name: '5年支出 (USD)', marker: {{color: NAVY}} }},
    {{ x: cats.map(r => r.clean_category), y: cats.map(r => r.cum_spend_share_pct), type: 'scatter', mode: 'lines+markers', yaxis: 'y2', name: '累计支出占比 (%)', line: {{color: ORANGE, width: 2.2}} }}
  ], {{
    margin: {{t: 20, r: 50, b: 95, l: 65}},
    yaxis: {{title: '样本支出 (USD)'}},
    yaxis2: {{title: '累计占比 (%)', overlaying: 'y', side: 'right', showgrid: false}},
    legend: {{orientation: 'h', y: 1.14}}
  }}, PLOT_CFG);
}}

// -------------------- PAGE 4 --------------------
function renderPage4() {{
  const om = DATA.model_metadata.clustered_ols;
  document.getElementById('p4-ols-meta').textContent = `N=${{fmtInt(om.n_obs_buyer_quarters)}} 买家-季度 · R²=${{om.r_squared}} · Max VIF=${{om.max_vif}}`;
  const ols = DATA.ols.filter(r => r.term !== 'const').reverse();
  Plotly.newPlot('chart-p4-ols', [{{
    y: ols.map(r => r.term),
    x: ols.map(r => r.coef),
    error_x: {{ type: 'data', symmetric: false, array: ols.map(r => r.ci95_high - r.coef), arrayminus: ols.map(r => r.coef - r.ci95_low), color: ORANGE }},
    type: 'scatter', mode: 'markers', marker: {{ color: ols.map(r => r.p_value < 0.05 ? ORANGE : GRAY), size: 9 }}
  }}], {{
    margin: {{t: 15, r: 20, b: 40, l: 155}},
    shapes: [{{ type: 'line', x0: 0, x1: 0, y0: -0.5, y1: ols.length - 0.5, line: {{color: '#334155', dash: 'dash', width: 1}} }}],
    xaxis: {{title: '回归系数 & 95% 聚类稳健置信区间'}}
  }}, PLOT_CFG);

  const ml = DATA.ml_pred.filter(r => r.split.includes('Test'));
  Plotly.newPlot('chart-p4-ml', [
    {{ x: ml.map(r => r.model), y: ml.map(r => r.roc_auc), type: 'bar', name: 'ROC-AUC', marker: {{color: NAVY}} }},
    {{ x: ml.map(r => r.model), y: ml.map(r => r.pr_auc), type: 'bar', name: 'PR-AUC', marker: {{color: TEAL}} }},
    {{ x: ml.map(r => r.model), y: ml.map(r => r.f1), type: 'bar', name: 'F1 Score', marker: {{color: ORANGE}} }}
  ], {{ barmode: 'group', margin: {{t: 15, r: 20, b: 65, l: 55}}, yaxis: {{range: [0.5, 1.02], title: '指标得分'}}, legend: {{orientation: 'h', y: 1.15}} }}, PLOT_CFG);

  document.getElementById('tbl-p4-stat').innerHTML = `
    <table><thead><tr><th>检验编号</th><th>方法</th><th class="num">样本量</th><th class="num">效应量</th><th class="num">BH-FDR p</th><th>显著性</th></tr></thead>
    <tbody>${{DATA.stat_tests.map(r => `<tr><td><code>${{r.test_id}}</code></td><td>${{r.method}}</td><td class="num">${{fmtInt(r.sample_n)}}</td><td class="num">${{r.effect_size}} (${{r.effect_size_metric}})</td><td class="num">${{r.p_value_bh_fdr < 0.0001 ? '<0.0001' : r.p_value_bh_fdr.toFixed(4)}}</td><td><span class="badge ${{r.significant_fdr_05?'badge-pass':'badge-hist'}}">${{r.significant_fdr_05?'显著':'不显著'}}</span></td></tr>`).join('')}}</tbody></table>
  `;

  document.getElementById('tbl-p4-backtest').innerHTML = `
    <table><thead><tr><th>序列</th><th>模型</th><th class="num">MAE (USD)</th><th class="num">WAPE (%)</th><th class="num">80%区间覆盖</th></tr></thead>
    <tbody>${{DATA.backtest.map(r => `<tr><td>${{r.series}}</td><td>${{r.model}}</td><td class="num">${{fmtUSD(r.mae_usd, 0)}}</td><td class="num">${{fmtPct(r.wape_pct)}}</td><td class="num">${{r.pi80_coverage_pct ? fmtPct(r.pi80_coverage_pct) : 'N/A'}}</td></tr>`).join('')}}</tbody></table>
  `;

  document.getElementById('tbl-p4-scopes').innerHTML = `
    <table><thead><tr><th>清洗/敏感性口径</th><th class="num">记录行</th><th class="num">总件数</th><th class="num">总支出(USD)</th><th class="num">买家数</th></tr></thead>
    <tbody>${{DATA.scopes.map(r => `<tr><td>${{r.scope_name}}</td><td class="num">${{fmtInt(r.lines)}}</td><td class="num">${{fmtInt(r.units)}}</td><td class="num">${{fmtUSD(r.spend_usd, 0)}}</td><td class="num">${{fmtInt(r.buyers)}}</td></tr>`).join('')}}</tbody></table>
  `;

  document.getElementById('tbl-p4-qa').innerHTML = `
    <table><thead><tr><th>SQL 门禁校验项</th><th class="num">差值</th><th>状态</th></tr></thead>
    <tbody>${{DATA.sql_qa.slice(0, 10).map(r => `<tr><td><code>${{r.check_name}}</code></td><td class="num">${{r.diff_val}}</td><td><span class="badge badge-pass">${{r.status}}</span></td></tr>`).join('')}}</tbody></table>
  `;
}}

// -------------------- PAGE 5 --------------------
function renderPage5Screening() {{
  const ws = Number(document.getElementById('w-scale').value);
  const wr = Number(document.getElementById('w-reach').value);
  const wt = Number(document.getElementById('w-trend').value);
  const wst = Number(document.getElementById('w-stab').value);
  const tot = ws + wr + wt + wst;
  const nw = [ws/tot, wr/tot, wt/tot, wst/tot];
  document.getElementById('w-scale-v').textContent = (nw[0]*100).toFixed(1) + '%';
  document.getElementById('w-reach-v').textContent = (nw[1]*100).toFixed(1) + '%';
  document.getElementById('w-trend-v').textContent = (nw[2]*100).toFixed(1) + '%';
  document.getElementById('w-stab-v').textContent = (nw[3]*100).toFixed(1) + '%';

  const scored = DATA.candidates.map(c => ({{
    ...c,
    live_score: c.score_demand_scale*nw[0] + c.score_buyer_reach*nw[1] + c.score_hist_trend*nw[2] + c.score_stability*nw[3]
  }})).sort((a,b) => b.live_score - a.live_score);

  document.getElementById('tbl-p5-cand').innerHTML = `
    <table><thead><tr><th>实时排名</th><th>候选ID</th><th>细分方向</th><th class="num">历史支出(USD)</th><th class="num">买家数</th><th class="num">21-22增速</th><th class="num">月度CV</th><th class="num">实时加权分</th><th>扰动排名区间</th><th>当前市场状态</th></tr></thead>
    <tbody>${{scored.map((c, idx) => `<tr>
      <td><strong>#${{idx+1}}</strong></td>
      <td><strong>${{c.candidate_id}}</strong></td>
      <td>${{c.name_zh}}</td>
      <td class="num">${{fmtUSD(c.sample_spend_usd, 0)}}</td>
      <td class="num">${{fmtInt(c.active_buyers)}}</td>
      <td class="num">${{fmtPct(c.growth_2122_vs_1819_pct)}}</td>
      <td class="num">${{c.monthly_spend_cv}}</td>
      <td class="num"><strong>${{c.live_score.toFixed(1)}}</strong></td>
      <td>#${{c.rank_min_perturbed}} ~ #${{c.rank_max_perturbed}}</td>
      <td><span class="badge badge-pending">待现场核验</span></td>
    </tr>`).join('')}}</tbody></table>
  `;
}}

function initSimulatorSelector() {{
  const sel = document.getElementById('sim-cand');
  sel.innerHTML = DATA.econ_config.candidates.map(c => `<option value="${{c.id}}">${{c.id}} · ${{c.name_zh}}</option>`).join('');
  sel.value = 'C3';
  loadCandidateDefaults();
}}

function loadCandidateDefaults() {{
  const cid = document.getElementById('sim-cand').value;
  const sc = document.getElementById('sim-scen').value;
  const cand = DATA.econ_config.candidates.find(c => c.id === cid);
  const mod = sc === 'Optimistic' ? {{pm:1.05, td:-0.02, rd:-0.01, fx:DATA.econ_config.fx_cny_per_usd.optimistic}}
            : sc === 'Pessimistic' ? {{pm:0.94, td:0.03, rd:0.02, fx:DATA.econ_config.fx_cny_per_usd.pessimistic}}
            : {{pm:1.00, td:0, rd:0, fx:DATA.econ_config.fx_cny_per_usd.base}};
  document.getElementById('sl-price').value = (cand.target_price_usd * mod.pm).toFixed(2);
  document.getElementById('sl-fx').value = mod.fx.toFixed(2);
  document.getElementById('sl-tacos').value = Math.max(2, (cand.tacos_rate + mod.td)*100).toFixed(1);
  document.getElementById('sl-ret').value = Math.max(1, (cand.return_rate + mod.rd)*100).toFixed(1);
  document.getElementById('sl-tariff').value = (cand.tariff_rate*100).toFixed(0);
  runLiveSimulator();
}}

function runLiveSimulator() {{
  const cid = document.getElementById('sim-cand').value;
  const sc = document.getElementById('sim-scen').value;
  const cand = DATA.econ_config.candidates.find(c => c.id === cid);
  const ec = DATA.econ_config;

  const price = Number(document.getElementById('sl-price').value);
  const fx = Number(document.getElementById('sl-fx').value);
  const tacos = Number(document.getElementById('sl-tacos').value) / 100.0;
  const ret = Number(document.getElementById('sl-ret').value) / 100.0;
  const tariff = Number(document.getElementById('sl-tariff').value) / 100.0;
  const cogsMult = sc === 'Optimistic' ? 0.92 : (sc === 'Pessimistic' ? 1.08 : 1.0);
  const frMult = sc === 'Optimistic' ? 0.90 : (sc === 'Pessimistic' ? 1.15 : 1.0);
  const units = sc === 'Optimistic' ? cand.monthly_units_opt : (sc === 'Pessimistic' ? cand.monthly_units_pess : cand.monthly_units_base);

  document.getElementById('sv-price').textContent = fmtUSD(price);
  document.getElementById('sv-fx').textContent = fx.toFixed(2);
  document.getElementById('sv-tacos').textContent = (tacos*100).toFixed(1) + '%';
  document.getElementById('sv-ret').textContent = (ret*100).toFixed(1) + '%';
  document.getElementById('sv-tariff').textContent = (tariff*100).toFixed(0) + '%';

  const cogsUsd = (cand.unit_cogs_cny * cogsMult) / fx;
  const pkgUsd = (cand.packaging_qc_cny * cogsMult) / fx;
  const freightUsd = cand.freight_usd * frMult;
  const tariffUsd = (cogsUsd + pkgUsd) * tariff;
  const landed = cogsUsd + pkgUsd + freightUsd + tariffUsd;

  const netRev = price * (1 - ret);
  const refGross = Math.max(price * ec.referral_fee_rate_home, ec.referral_fee_min_usd);
  const expRef = refGross * (1 - ret) + Math.min(refGross * 0.2, 5.0) * ret;
  const fbaTotal = cand.fba_base_fee_usd * (1 + ec.fba_fuel_surcharge_rate);
  const adSpend = price * tacos;
  const retCost = ret * ((1 - cand.resellable_share) * landed + cand.return_processing_usd);
  const fxFee = netRev * ec.fx_conversion_fee_rate;
  const keptLanded = landed * (1 - ret);
  const totalVar = keptLanded + expRef + fbaTotal + cand.storage_inbound_usd + adSpend + retCost + fxFee;
  const unitContrib = netRev - totalVar;
  const cmPct = netRev > 0 ? unitContrib / netRev : 0;
  const fixedMo = ec.pro_seller_monthly_fee_usd + ec.monthly_fixed_ops_usd;
  const moOp = units * unitContrib - fixedMo;
  const bep = unitContrib > 0 ? Math.ceil(fixedMo / unitContrib) + ' 件/月' : '不可达 (贡献≤0)';

  // 13-week working capital
  const wkUnits = units / 4.3333;
  const netPayoutU = netRev - (expRef + fbaTotal + cand.storage_inbound_usd + adSpend + retCost + fxFee);
  const wkFixed = fixedMo / 4.3333;
  const moqTotal = cand.moq_units * landed;
  let cum = 0, minCum = 0;
  const weeks = [], cumArr = [];
  for (let w = 1; w <= 13; w++) {{
    const cin = w >= 10 ? wkUnits * netPayoutU : 0;
    const invOut = w === 1 ? moqTotal * 0.30 : (w === 4 ? moqTotal * 0.70 : (w === 11 ? moqTotal * 0.15 : 0));
    cum += (cin - invOut - wkFixed);
    if (cum < minCum) minCum = cum;
    weeks.push('W' + w);
    cumArr.push(Number(cum.toFixed(2)));
  }}
  const peakWC = -minCum;
  const cmPass = cmPct >= ec.min_contribution_margin_gate;
  const wcPass = peakWC <= ec.trial_capital_budget_usd;

  document.getElementById('p5-sim-kpis').innerHTML = `
    <div class="kpi-card ${{cmPass?'teal':'accent'}}"><div class="kpi-label">单件边际贡献 / 贡献率</div><div class="kpi-value">${{fmtUSD(unitContrib)}} (${{fmtPct(cmPct*100)}})</div><div class="kpi-sub">${{cmPass?'✓ 通过 18% 贡献率硬门槛':'✗ 低于 18% 贡献率红线'}}</div></div>
    <div class="kpi-card"><div class="kpi-label">月度经营利润情景 (${{units}}件/月)</div><div class="kpi-value">${{fmtUSD(moOp, 0)}}</div><div class="kpi-sub">盈亏平衡销量：${{bep}}</div></div>
    <div class="kpi-card ${{wcPass?'teal':'accent'}}"><div class="kpi-label">13 周营运资金峰值需求</div><div class="kpi-value">${{fmtUSD(peakWC, 0)}}</div><div class="kpi-sub">${{wcPass?'✓ 低于 $12,000 预算红线':'✗ 超出 $12,000 试销预算'}} (MOQ ${{cand.moq_units}}件)</div></div>
    <div class="kpi-card"><div class="kpi-label">单件到岸总成本 (Landed)</div><div class="kpi-value">${{fmtUSD(landed)}}</div><div class="kpi-sub">广告容忍上限 TACOS: ${{fmtPct((unitContrib/price + tacos)*100)}}</div></div>
  `;

  Plotly.newPlot('chart-p5-waterfall', [{{
    type: 'waterfall',
    orientation: 'v',
    measure: ['absolute', 'relative', 'total', 'relative', 'relative', 'relative', 'relative', 'relative', 'total'],
    x: ['目标售价', '退货折让', '期望净收', '到岸成本', '平台佣金', 'FBA履约', '广告TACOS', '退损/仓储/汇', '单件贡献'],
    y: [price, -(price-netRev), 0, -keptLanded, -expRef, -fbaTotal, -adSpend, -(retCost+cand.storage_inbound_usd+fxFee), 0],
    connector: {{line: {{color: '#CBD5E1'}}}},
    increasing: {{marker: {{color: NAVY}}}},
    decreasing: {{marker: {{color: ORANGE}}}},
    totals: {{marker: {{color: TEAL}}}}
  }}], {{
    title: {{text: `${{cid}} 单件单位经济拆解 (USD/件)`, font: {{size: 13}}}},
    margin: {{t: 38, r: 15, b: 65, l: 50}},
    yaxis: {{title: 'USD'}}
  }}, PLOT_CFG);

  Plotly.newPlot('chart-p5-cashflow', [
    {{ x: weeks, y: cumArr, type: 'scatter', mode: 'lines+markers', name: `${{cid}} 累积现金流`, line: {{color: NAVY, width: 2.5}}, fill: 'tozeroy', fillcolor: 'rgba(27,54,93,0.08)' }},
    {{ x: weeks, y: weeks.map(() => -ec.trial_capital_budget_usd), type: 'scatter', mode: 'lines', name: '预算红线 (-$12,000)', line: {{color: RED, dash: 'dash', width: 1.8}} }}
  ], {{
    title: {{text: `${{cid}} 试销期 13 周累积现金流轨迹 (USD)`, font: {{size: 13}}}},
    margin: {{t: 38, r: 15, b: 40, l: 60}},
    yaxis: {{title: '累积净现金 (USD)'}},
    legend: {{orientation: 'h', y: 1.12}}
  }}, PLOT_CFG);
}}

function renderPage5Scenarios() {{
  const cids = ['C1', 'C2', 'C3', 'C4', 'C5'];
  const getArr = (sc) => cids.map(id => DATA.scenarios.find(r => r.candidate_id === id && r.scenario === sc).monthly_operating_profit_usd);
  Plotly.newPlot('chart-p5-scenarios', [
    {{ x: cids, y: getArr('Optimistic'), type: 'bar', name: '乐观情景', marker: {{color: TEAL}} }},
    {{ x: cids, y: getArr('Base'), type: 'bar', name: '基准情景', marker: {{color: NAVY}} }},
    {{ x: cids, y: getArr('Pessimistic'), type: 'bar', name: '悲观情景', marker: {{color: ORANGE}} }}
  ], {{ barmode: 'group', margin: {{t: 20, r: 20, b: 40, l: 65}}, yaxis: {{title: '月度经营利润情景 (USD)'}}, legend: {{orientation: 'h', y: 1.14}} }}, PLOT_CFG);
}}

window.addEventListener('DOMContentLoaded', () => {{
  initSimulatorSelector();
  const params = new URLSearchParams(window.location.search);
  const qp = params.get('page') || (window.location.hash || '').replace('#', '');
  if (['p1', 'p2', 'p3', 'p4', 'p5'].includes(qp)) {{
    const btn = document.querySelector(`.tab-btn[data-page="${{qp}}"]`);
    showPage(qp, btn);
  }} else {{
    renderPage1();
  }}
  window.scrollTo(0, 0);
}});
</script>
</body>
</html>
"""
    html_path = out_dir / "index.html"
    html_path.write_text(html, encoding="utf-8")

    write_run_manifest(
        cfg,
        stage="p6_dashboard",
        status="PASS",
        started_at=started,
        metrics={"html_bytes": html_path.stat().st_size, "pages": 5, "offline_plotly_bundled": True},
        outputs=["dashboard/html/index.html", "dashboard/html/plotly.min.js", *pbi_files],
    )
    return html_path
