"""Generate standalone 18-slide A4 Landscape Large-Font McKinsey Visual & Tableau Portfolio PDF."""
from __future__ import annotations

import base64
import datetime as dt
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any

import pandas as pd

from src.config import resolve_path, write_run_manifest


def _img_b64(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _find_chrome() -> str:
    for cand in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(cand).exists():
            return cand
    for exe in ("chrome", "msedge"):
        p = shutil.which(exe)
        if p:
            return p
    raise FileNotFoundError("Chrome/Edge not found for landscape PDF generation.")


def build_visual_portfolio(cfg: dict[str, Any]) -> Path:
    started = dt.datetime.now(dt.timezone.utc)
    root = Path(cfg["_root"])
    ev = resolve_path(cfg, "evidence_dir")
    charts = resolve_path(cfg, "charts_dir")
    rep_dir = resolve_path(cfg, "reports_dir")
    rep_dir.mkdir(parents=True, exist_ok=True)

    etl = json.loads((ev / "etl_summary.json").read_text(encoding="utf-8"))
    yr = pd.read_csv(ev / "mart_annual_summary.csv")
    rfm = pd.read_csv(ev / "mart_rfm_summary.csv")
    st = pd.read_csv(ev / "mart_state_summary.csv")
    st_top = st[(st["state_code"] != "UNKNOWN") & (~st["census_region"].str.contains("Unknown", na=False))].sort_values(
        "sample_spend_usd", ascending=False
    ).head(10)
    cand = pd.read_csv(ev / "candidate_screening.csv").set_index("candidate_id")
    sc = pd.read_csv(ev / "economics_scenarios.csv")
    cf = pd.read_csv(ev / "economics_cashflow_13w.csv")
    peaks = cf.groupby("candidate_id")["cumulative_cash_usd"].min().abs()

    short_c = {
        "C1": "C1 可折叠收纳袋",
        "C2": "C2 不锈钢挂钩",
        "C3": "C3 抽屉收纳盒",
        "C4": "C4 防滑衣架",
        "C5": "C5 厨房密封罐",
    }
    dec_map = {
        "C3": ("首推测款 GO", "badge-go"),
        "C1": ("次推测款 GO", "badge-go"),
        "C2": ("备选测款 GO", "badge-go2"),
        "C4": ("抛重淘汰 NO", "badge-no"),
        "C5": ("抛重淘汰 NO", "badge-no"),
    }

    # 13 Full-Page Landscape Exhibit Slides (each spans 275mm width for huge crisp readability!)
    exhibit_specs = [
        ("03", "EXHIBIT 01｜宏观月度走势", "2018–2022 月度名义支出 vs BLS CPI 实际购买力（2022 实际收缩 10.7%）",
         "疫情居家红利推动 2020–2021 跃升至平台高位；2022 年名义仅降 3.5%，但剔除 8% 美国 CPI 通胀后实际消费收缩 10.7%。",
         charts / "fig01_monthly_nominal_real_trend.png", "数据来源：Open E-commerce 1.0 (n=1,810,793) & BLS CPI-U；口径：名义美元 vs 2018 不变价。"),
        ("04", "EXHIBIT 02｜宏观外部校准", "5 年平衡面板堆叠面积结构 + US Census 全美电商零售指数双轴对标",
         "3,962 名五年固定活跃买家贡献超 90% 总支出，排除样本扩充假增长；与美国人口普查局官方电商指数走势高度同步。",
         charts / "fig02_macro_census_comparison.png", "数据来源：Open E-commerce 1.0 平衡面板 & US Census Quarterly E-Commerce Retail Sales。"),
        ("05", "EXHIBIT 03｜LMDI 增长拆解", "年度消费增长 LMDI 精确乘法分解（2022 年频次收缩拖累 -$629K）",
         "采用对数平均迪氏指数将总支出精确拆解为活跃买家数 (U)、人均频次 (L/U) 与行均支出 (S/L)，残差严格 = $0.00。",
         charts / "fig03_lmdi_growth_decomposition.png", "数据来源：LMDI 精确分解结果表 evidence/growth_decomposition.csv。"),
        ("06", "EXHIBIT 04｜跨周期季节性", "疫情前 (2018–19) vs 后疫情 (2021–22) 月度季节性指数哑铃对比",
         "7 月 Prime Day 与 11–12 月 Q4 构成清晰双峰；1–2 月低谷期广告 CPC 成本低，是家居收纳新品冷启动的最佳窗口。",
         charts / "fig04_seasonality_dumbbell.png", "数据来源：各年度月均值标准化 (=100) 季节性指数 evidence/seasonality_pre_post_covid.csv。"),
        ("07", "EXHIBIT 05｜客群与区域构成", "三联环形图：RFM 2022 买家数 vs 支出占比 vs 全美四大 Census 区域结构",
         "仅占 20.5% 的 High-Value Core 买家贡献 46.5% 年度总支出；全美四大区域消费份额与官方人口分布基本一致。",
         charts / "fig05_triple_donut_composition.png", "数据来源：2022 RFM 分层与 US Census 州域人口基准对比。"),
        ("08", "EXHIBIT 06｜支出与价格分布", "双直方图：活跃买家年度支出右偏长尾 vs 家居收纳 SKU 成交价格带",
         "买家年支出呈典型右偏分布（中位 $1,344 vs 均值 $2,204）；家居收纳历史 P75 位于 $24–$30 区间，支撑多件套装定价。",
         charts / "fig06_distribution_histograms.png", "数据来源：evidence/hist_buyer_spend_2022.csv & hist_storage_price.csv。"),
        ("09", "EXHIBIT 07｜人群与留存热力矩阵", "双热力图：年龄 × 家庭收入 5 年人均消费矩阵（n≥30）& Cohort 月度留存",
         "35–54 岁高收入家庭 ($100k+) 人均 5 年消费超 $15,000；2018-01 首批大队列（n=2,632）M+12 样本内留存稳居 79%。",
         charts / "fig07_dual_heatmaps.png", "数据来源：evidence/heatmap_age_income.csv & mart_cohort_retention.csv（严格执行 n≥30 隐私与右删失遮蔽）。"),
        ("10", "EXHIBIT 08｜品类竞争位次演变", "Top 10 已知品类五年排名凹凸图 (Bump Chart, 2018–2022)",
         "居家日用、营养保健与宠物用品长期稳居头部；Gift Card 与电子耐用品在后疫情阶段相对回落。",
         charts / "fig08_category_bump_chart.png", "数据来源：evidence/category_annual_ranks.csv（仅统计有明确品类的有效记录）。"),
        ("11", "EXHIBIT 09｜跨境赛道筛选", "五大备选跨境赛道增速与客群渗透率差值箭头对比",
         "家居收纳（Home Storage）凭借 68.3% 买家渗透率、+150% 后疫情增速及轻小合规优势，从五大备选赛道中胜出。",
         charts / "fig09_difference_arrow_tracks.png", "数据来源：全站五大跨境备选赛道历史需求筛选矩阵。"),
        ("12", "EXHIBIT 10｜单品候选与消费关系", "混合双图：家居收纳 5 候选战略气泡四象限 + 买家活跃天数 vs 年度支出趋势",
         "气泡面积=历史总支出：C3 抽屉收纳盒以 $102K 规模与 +190% 增速领跑第一象限；买家活跃天数与消费呈强正相关。",
         charts / "fig10_bubble_scatter_combo.png", "数据来源：evidence/candidate_screening.csv & scatter_active_days_spend_2022.csv。"),
        ("13", "EXHIBIT 11｜统计推断与预测验证", "双验证图：用户聚类稳健 OLS + BH-FDR 森林图 & 无泄露 90 天复购预测 ROC/PR",
         "高收入（+$1,179/年）与多口家庭消费差异在 BH-FDR 多重检验校正后仍高度显著；2022 滚动外推验证无数据泄露。",
         charts / "fig11_statistical_ml_validation.png", "数据来源：statsmodels 聚类稳健回归与 scikit-learn 时间切分回测结果。"),
        ("14", "EXHIBIT 12｜单品成本与三情景盈利", "100% 堆叠单品成本结构拆解 + 乐观/基准/悲观三情景月度经营利润",
         "P75 多件套装下 C3/C1/C2 基准贡献率超 17%–23% 且悲观情景守盈亏平衡；C4/C5 受 FBA 大件抛重费用压制而淘汰。",
         charts / "fig12_unit_economics_structure.png", "情景假设：FX=6.66 / 关税 25% / Amazon 2026 FBA 费率（经原生 Excel 16.0 COM 894 条公式对账误差 $0.00000）。"),
        ("15", "EXHIBIT 13｜营运资金与双敏感性", "试销期 13 周累积现金流轨迹 + C3 二维敏感性热力矩阵（售价×采购 / TACOS×退货）",
         "C3 ($3,885) / C1 ($3,422) / C2 ($2,998) 第 9 周资金峰值远低于 $12,000 红线；售价弹性显著高于采购成本波动。",
         charts / "fig13_working_capital_sensitivity.png", "数据来源：evidence/economics_cashflow_13w.csv & economics_sensitivity.csv。"),
    ]

    exhibit_slides_html = []
    for pno, tag, title, insight, img_p, footer in exhibit_slides_html if False else exhibit_specs:
        exhibit_slides_html.append(
            f"""<section class="slide">
  <div class="top-bar"></div>
  <div class="slide-header">
    <div>
      <div class="kicker">{tag}</div>
      <h2>{title}</h2>
    </div>
    <div class="page-pill">PAGE {pno} / 18</div>
  </div>
  <div class="insight-strip"><strong>核心商业洞察：</strong>{insight}</div>
  <div class="chart-frame">
    <img src="{_img_b64(img_p)}" alt="{title}" />
  </div>
  <div class="slide-footer">
    <span>{footer}</span>
    <span>陈凯迪 · 亚马逊美国站商业数据分析视觉作品集</span>
  </div>
</section>"""
        )

    # Slide 16: 3 Large-Font Summary Tables (Yearly Macro + RFM 2022 + Top 10 States)
    yr_rows = "".join(
        f"<tr><td><strong>{int(r['year'])}</strong></td><td class='num'>${r['sample_spend_usd']/1e6:.2f}M</td>"
        f"<td class='num'>{int(r['active_buyers']):,}</td><td class='num'>{r['lines_per_buyer']:.1f}</td>"
        f"<td class='num'>${r['weighted_asp']:.2f}</td></tr>"
        for _, r in yr.iterrows()
    )
    def _fmt_usd(v: float, dec: int = 0) -> str:
        if dec == 0:
            return f"-${abs(v):,.0f}" if v < 0 else f"${v:,.0f}"
        return f"-${abs(v):,.{dec}f}" if v < 0 else f"${v:,.{dec}f}"

    rfm_short = {
        "Low-Activity / Dormant-in-Sample": "Low-Activity / Dormant",
    }
    rfm_rows = "".join(
        f"<tr><td><strong>{rfm_short.get(r['rfm_segment'], r['rfm_segment'])}</strong></td><td class='num'>{int(r['buyers']):,}</td>"
        f"<td class='num'>{r['buyer_share_pct']:.1f}%</td><td class='num'>${r['total_spend_usd']/1e6:.2f}M</td>"
        f"<td class='num'><strong>{r['spend_share_pct']:.1f}%</strong></td></tr>"
        for _, r in rfm.iterrows()
    )
    rfm_top2_buyers = rfm.nlargest(2, "spend_share_pct")["buyer_share_pct"].sum()
    rfm_top2_spend = rfm.nlargest(2, "spend_share_pct")["spend_share_pct"].sum()
    rfm_core = rfm.iloc[0]
    st_rows = "".join(
        f"<tr><td><strong>{r['state_name']} ({r['state_code']})</strong></td><td>{r['census_region']}</td>"
        f"<td class='num'>{int(r['active_buyers'])}</td><td class='num'>${r['sample_spend_usd']/1e6:.2f}M</td>"
        f"<td class='num'>${r['sample_spend_usd']/r['active_buyers']:,.0f}</td></tr>"
        for _, r in st_top.iterrows()
    )

    # Slide 17: Large-Font 5-Candidate Financial & Go/No-Go Scorecard Table
    opt_sc = sc[sc["scenario"] == "Optimistic"].set_index("candidate_id")
    base_sc = sc[sc["scenario"] == "Base"].set_index("candidate_id")
    pess_sc = sc[sc["scenario"] == "Pessimistic"].set_index("candidate_id")
    c3_base = base_sc.loc["C3"]
    score_rows = []
    for cid in ["C3", "C1", "C2", "C4", "C5"]:
        c_row = cand.loc[cid]
        b = base_sc.loc[cid]
        o = opt_sc.loc[cid]
        p = pess_sc.loc[cid]
        dec_txt, dec_cls = dec_map[cid]
        be_txt = str(b["breakeven_units"]) if str(b["breakeven_units"]) == "不可达" else f"{int(float(b['breakeven_units'])):,} 件"
        score_rows.append(
            f"<tr>"
            f"<td><strong>{short_c[cid]}</strong></td>"
            f"<td class='num'>${c_row['sample_spend_usd']:,.0f}</td>"
            f"<td class='num'>+{c_row['growth_2122_vs_1819_pct']:.0f}%</td>"
            f"<td class='num'><strong>${b['price_usd']:.2f}</strong></td>"
            f"<td class='num'>{_fmt_usd(b['unit_contribution_usd'], 2)} ({b['contribution_margin_pct']*100:.1f}%)</td>"
            f"<td class='num'>{_fmt_usd(o['monthly_operating_profit_usd'])}</td>"
            f"<td class='num'><strong>{_fmt_usd(b['monthly_operating_profit_usd'])}</strong></td>"
            f"<td class='num' style='color:{'#051c2c' if p['monthly_operating_profit_usd']>=0 else '#c2410c'};font-weight:700;'>{_fmt_usd(p['monthly_operating_profit_usd'])}</td>"
            f"<td class='num'>{be_txt}</td>"
            f"<td class='num'>${peaks.loc[cid]:,.0f}</td>"
            f"<td><span class='badge {dec_cls}'>{dec_txt}</span></td>"
            f"</tr>"
        )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<title>亚马逊美国站消费需求分析与跨境电商选品决策 — 麦肯锡风格数据可视化与 Tableau 作品集</title>
<style>
  @page {{ size: 297mm 210mm; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "Microsoft YaHei", "SimHei", sans-serif;
    color: #051c2c;
    background: #ffffff;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .slide {{
    width: 297mm;
    height: 210mm;
    padding: 9mm 11mm 8mm 11mm;
    position: relative;
    page-break-after: always;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    background: #ffffff;
  }}
  .slide:last-child {{ page-break-after: auto; }}
  .top-bar {{
    position: absolute; top: 0; left: 0; right: 0; height: 4.5mm;
    background: linear-gradient(90deg, #051c2c 0%, #153ded 68%, #00a8ed 100%);
  }}
  /* Cover Slide */
  .cover {{
    background: #051c2c;
    color: #ffffff;
    padding: 20mm 18mm 16mm 18mm;
    justify-content: space-between;
  }}
  .cover-accent {{
    position: absolute; right: 0; top: 0; bottom: 0; width: 22mm;
    background: linear-gradient(180deg, #153ded 0%, #00a8ed 55%, #3abcf0 100%);
  }}
  .cover-kicker {{
    font-size: 13pt; letter-spacing: 2px; color: #3abcf0; font-weight: 700; margin-bottom: 6mm;
  }}
  .cover h1 {{
    font-size: 32pt; line-height: 1.25; font-weight: 700; max-width: 235mm; margin-bottom: 5mm;
  }}
  .cover-sub {{
    font-size: 13.8pt; line-height: 1.5; color: #cbd5e1; max-width: 248mm;
  }}
  .cover-badges {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 6mm; margin-top: 10mm; max-width: 242mm;
  }}
  .c-badge {{
    background: rgba(255,255,255,0.07);
    border-left: 4px solid #00a8ed;
    padding: 5mm 5.5mm;
  }}
  .c-badge .v {{ font-size: 20pt; font-weight: 700; color: #ffffff; }}
  .c-badge .l {{ font-size: 10pt; color: #94a3b8; margin-top: 1.5mm; }}
  .cover-meta {{
    display: flex; justify-content: space-between; align-items: flex-end;
    border-top: 1px solid rgba(255,255,255,0.2); padding-top: 5mm; max-width: 242mm;
    font-size: 11.5pt; color: #e2e8f0;
  }}
  /* Standard Content Slide Header */
  .slide-header {{
    display: flex; justify-content: space-between; align-items: flex-start;
    border-bottom: 1.5px solid #cbd5e1; padding-bottom: 2.5mm; margin-top: 1.5mm;
  }}
  .kicker {{ font-size: 9.5pt; font-weight: 700; color: #153ded; letter-spacing: 0.8px; margin-bottom: 1mm; }}
  .slide-header h2 {{ font-size: 17pt; font-weight: 700; color: #051c2c; line-height: 1.22; }}
  .page-pill {{
    background: #051c2c; color: #ffffff; font-size: 9.5pt; font-weight: 700;
    padding: 1.5mm 3.5mm; border-radius: 2px; white-space: nowrap; margin-left: 4mm;
  }}
  .insight-strip {{
    background: #f0f9ff; border-left: 4px solid #153ded;
    padding: 2.4mm 4mm; margin: 2.8mm 0 2.5mm 0;
    font-size: 10.8pt; line-height: 1.42; color: #0f172a;
  }}
  .chart-frame {{
    flex: 1; display: flex; align-items: center; justify-content: center;
    min-height: 0; overflow: hidden;
  }}
  .chart-frame img {{
    max-width: 100%; max-height: 100%; width: auto; height: auto; object-fit: contain;
  }}
  .slide-footer {{
    display: flex; justify-content: space-between; font-size: 8.8pt; color: #64748b;
    border-top: 1px solid #e2e8f0; padding-top: 2mm; margin-top: 2mm;
  }}
  /* KPI Cards */
  .kpi-row {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 4mm; margin: 3.5mm 0 4.5mm 0; }}
  .kpi-card {{
    background: #f8fafc; border: 1px solid #cbd5e1; border-top: 4px solid #153ded;
    padding: 4mm 4.5mm;
  }}
  .kpi-card .k-lbl {{ font-size: 9.8pt; color: #475569; font-weight: 700; }}
  .kpi-card .k-val {{ font-size: 21pt; color: #051c2c; font-weight: 700; margin: 1.5mm 0; }}
  .kpi-card .k-sub {{ font-size: 9.2pt; color: #0077b6; font-weight: 700; }}
  /* Large Readable Tables */
  table.mck {{ width: 100%; border-collapse: collapse; font-size: 10.2pt; }}
  table.mck th {{
    background: #051c2c; color: #ffffff; font-weight: 700; text-align: left;
    padding: 2.4mm 2.8mm; font-size: 10pt;
  }}
  table.mck td {{
    padding: 2.1mm 2.8mm; border-bottom: 1px solid #e2e8f0; color: #1e293b; vertical-align: middle;
  }}
  table.mck tr:nth-child(even) td {{ background: #f8fafc; }}
  table.mck .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  table.mck.big {{ font-size: 10.6pt; }}
  table.mck.big th {{ font-size: 10.2pt; padding: 2.6mm 2.6mm; }}
  table.mck.big td {{ padding: 2.6mm 2.6mm; }}
  table.mck.compact {{ font-size: 9.6pt; }}
  table.mck.compact th {{ font-size: 9.5pt; padding: 1.9mm 2.2mm; }}
  table.mck.compact td {{ padding: 1.75mm 2.2mm; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; flex: 1; }}
  .grid-3 {{ display: grid; grid-template-columns: 1fr 1.15fr 1.15fr; gap: 5mm; flex: 1; margin-top: 2mm; }}
  .tbl-title {{
    font-size: 11.5pt; font-weight: 700; color: #051c2c; border-left: 4px solid #00a8ed;
    padding-left: 2.5mm; margin-bottom: 2.2mm;
  }}
  .badge {{ display: inline-block; padding: 1mm 2.5mm; border-radius: 2px; font-size: 9.5pt; font-weight: 700; }}
  .badge-go {{ background: #dbeafe; color: #153ded; }}
  .badge-go2 {{ background: #e0f2fe; color: #0369a1; }}
  .badge-no {{ background: #ffedd5; color: #c2410c; }}
  .card-box {{
    background: #f8fafc; border: 1px solid #cbd5e1; border-top: 4px solid #051c2c;
    padding: 4.5mm 5mm;
  }}
  .card-box h3 {{ font-size: 12.5pt; color: #051c2c; margin-bottom: 2.5mm; }}
  .card-box ul {{ padding-left: 5mm; font-size: 10.5pt; line-height: 1.65; color: #1e293b; }}
</style>
</head>
<body>

<!-- SLIDE 1: COVER -->
<section class="slide cover">
  <div class="cover-accent"></div>
  <div>
    <div class="cover-kicker">COMMERCIAL DATA ANALYTICS &amp; TABLEAU VISUAL PORTFOLIO · MCKINSEY EDITION</div>
    <h1>亚马逊美国站消费需求分析<br/>与跨境电商选品决策</h1>
    <div class="cover-sub">数据可视化图表与大字号决策表独立作品集（配套 Tableau Public 2025.1 原生 .hyper 交互工作簿）</div>
    <div class="cover-badges">
      <div class="c-badge"><div class="v">${etl['valid_spend_usd']/1e6:.2f}M</div><div class="l">2018–2022 有效消费样本总支出</div></div>
      <div class="c-badge"><div class="v">{int(etl['valid_lines']):,}</div><div class="l">有效清洗购买记录行（{int(etl['active_buyers']):,} 买家）</div></div>
      <div class="c-badge"><div class="v">13 + 17</div><div class="l">13 张麦肯锡 Exhibit + 17 张 Tableau 工作表</div></div>
      <div class="c-badge"><div class="v">C3 / C1 / C2</div><div class="l">通过盈利与 $12K 资金红线三款选品</div></div>
    </div>
  </div>
  <div class="cover-meta">
    <div><strong>作者：陈凯迪</strong> ｜ 扬州大学金融专业硕士（商业数据分析 / 跨境电商运营分析方向作品集）</div>
    <div><strong>数据口径：</strong>MIT Open E-commerce 1.0 · US Census · BLS CPI · Amazon 2026 FBA</div>
  </div>
</section>

<!-- SLIDE 2: EXECUTIVE KPI & VISUAL PORTFOLIO CATALOG -->
<section class="slide">
  <div class="top-bar"></div>
  <div class="slide-header">
    <div>
      <div class="kicker">EXECUTIVE OVERVIEW &amp; PORTFOLIO INDEX</div>
      <h2>核心经营指标总览与全套 18 页麦肯锡图表 / Tableau 仪表板导航</h2>
    </div>
    <div class="page-pill">PAGE 02 / 18</div>
  </div>
  <div class="kpi-row">
    <div class="kpi-card"><div class="k-lbl">样本总支出 (名义)</div><div class="k-val">${etl['valid_spend_usd']/1e6:.2f}M</div><div class="k-sub">2018–2022 完整 5 年</div></div>
    <div class="kpi-card"><div class="k-lbl">有效购买记录行</div><div class="k-val">{int(etl['valid_lines']):,}</div><div class="k-sub">95/95 SQL-Pandas 对账 0 误差</div></div>
    <div class="kpi-card"><div class="k-lbl">美国活跃买家</div><div class="k-val">{int(etl['active_buyers']):,}</div><div class="k-sub">5 年平衡面板 3,962 人</div></div>
    <div class="kpi-card"><div class="k-lbl">家居收纳渗透率</div><div class="k-val">68.3%</div><div class="k-sub">3,433 买家 · 后疫情 +150%</div></div>
    <div class="kpi-card" style="border-top-color:#00a8ed;"><div class="k-lbl">首推 C3 基准月利</div><div class="k-val">${c3_base['monthly_operating_profit_usd']:,.0f}/月</div><div class="k-sub">13 周资金峰值 ${peaks.loc['C3']:,.0f} &lt; $12K</div></div>
  </div>
  <table class="mck">
    <thead>
      <tr><th style="width:12%;">模块章节</th><th style="width:26%;">对应麦肯锡图表 (本作品集页码)</th><th style="width:28%;">涵盖可视化类型</th><th style="width:34%;">配套 Tableau Public 2025.1 交互仪表板</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>一、宏观趋势与拆解</strong></td><td>Exhibit 01–04（P03–P06）</td><td>双线事件带、堆叠面积+双轴、LMDI 瀑布柱图、阴影哑铃图</td><td><code>D01_宏观消费与增长总览</code>（W01–W05）</td></tr>
      <tr><td><strong>二、客群分层与留存</strong></td><td>Exhibit 05–07（P07–P09）</td><td>三联环形图、双直方分布图、年龄×收入 &amp; Cohort 双热力矩阵</td><td><code>D02_消费者画像与双热力矩阵</code>（W08–W11）</td></tr>
      <tr><td><strong>三、品类与候选选品</strong></td><td>Exhibit 08–10（P10–P12）</td><td>Top10 凹凸排名图、赛道差值箭头图、气泡四象限+散点混合图</td><td><code>D03_品类竞争与家居收纳选品</code>（W12–W13）</td></tr>
      <tr><td><strong>四、统计与预测验证</strong></td><td>Exhibit 11（P13）</td><td>用户聚类稳健 OLS+BH-FDR 森林图、无泄露滚动预测 ROC/PR 曲线</td><td>全链路证据留痕 <code>evidence/*.csv</code> 与 <code>pytest</code> 自动化门禁</td></tr>
      <tr><td><strong>五、盈利与资金抗压</strong></td><td>Exhibit 12–13（P14–P15）</td><td>100% 堆叠成本拆解、三情景分组柱图、13 周资金曲线、双二维敏感热力图</td><td><code>D04_单品盈利与13周营运资金</code>（W14–W16）</td></tr>
      <tr><td><strong>六、汇总表与地理视图</strong></td><td>Table 01–02 &amp; Guide（P16–P18）</td><td>年度/RFM/州域三大汇总表、五候选 Go/No-Go 评分卡、全美州填色地图</td><td><code>D05_全美区域分布与选品决策总表</code>（W06, W07, W17）</td></tr>
    </tbody>
  </table>
  <div class="slide-footer">
    <span>设计规范：麦肯锡官方色盘（#051c2c / #153ded / #00a8ed / #ee884c）· 全横版 A4 单页大图 · 微软雅黑清晰大字号</span>
    <span>陈凯迪 · 亚马逊美国站商业数据分析视觉作品集</span>
  </div>
</section>

{"".join(exhibit_slides_html)}

<!-- SLIDE 16: TABLE 01 - 3 STRUCTURED EXECUTIVE SUMMARY TABLES -->
<section class="slide">
  <div class="top-bar"></div>
  <div class="slide-header">
    <div>
      <div class="kicker">TABLE 01｜核心经营、客群分层与州域汇总大表</div>
      <h2>关键指标全景底表：年度增长走势 × 2022 RFM 客群 × Top 10 美国州域</h2>
    </div>
    <div class="page-pill">PAGE 16 / 18</div>
  </div>
  <div class="insight-strip"><strong>口径说明：</strong>全部数字由 DuckDB SQL 与分块 Pandas 双向精确核对（95/95 项最大差值 $0.0000），严格区分购买记录行与唯一订单号。</div>
  <div class="grid-3">
    <div>
      <div class="tbl-title">A. 2018–2022 年度核心指标</div>
      <table class="mck">
        <thead><tr><th>年份</th><th class="num">样本支出</th><th class="num">活跃买家</th><th class="num">人均行数</th><th class="num">均单价</th></tr></thead>
        <tbody>{yr_rows}</tbody>
      </table>
      <div class="card-box" style="margin-top:4mm;padding:3.5mm 4mm;">
        <h3 style="font-size:11pt;margin-bottom:1.5mm;">关键口径核查</h3>
        <ul style="font-size:9.6pt;line-height:1.55;">
          <li>2020 支出同比跳升 <strong>+45.1%</strong>，2021 续增 +19.1%；</li>
          <li>2022 名义微降 -3.5%，BLS CPI 实际缩水 -10.7%；</li>
          <li>2022 消费承压主因为人均频次下降（LMDI -$629K）。</li>
        </ul>
      </div>
    </div>
    <div>
      <div class="tbl-title">B. 2022 RFM 六大价值分层</div>
      <table class="mck compact">
        <thead><tr><th>RFM 客群分层</th><th class="num">买家数</th><th class="num">人数比</th><th class="num">年度支出</th><th class="num">支出占比</th></tr></thead>
        <tbody>{rfm_rows}</tbody>
      </table>
      <div class="card-box" style="margin-top:3mm;padding:3mm 3.8mm;">
        <h3 style="font-size:10.6pt;margin-bottom:1.2mm;">客群经营启示</h3>
        <ul style="font-size:9.3pt;line-height:1.48;">
          <li><strong>High-Value Core</strong>（{rfm_core['buyer_share_pct']:.1f}% 人数）贡献 <strong>{rfm_core['spend_share_pct']:.1f}%</strong> 支出；</li>
          <li>前两大高价值分层占 {rfm_top2_buyers:.1f}% 买家，锁定 <strong>{rfm_top2_spend:.1f}%</strong> GMV；</li>
          <li>家居收纳主攻中高频家庭复购，适合套装拉升客单。</li>
        </ul>
      </div>
    </div>
    <div>
      <div class="tbl-title">C. 全美 Top 10 消费州域 (2018–2022)</div>
      <table class="mck compact">
        <thead><tr><th>州名 (代码)</th><th>区域</th><th class="num">买家</th><th class="num">5年支出</th><th class="num">人均5年</th></tr></thead>
        <tbody>{st_rows}</tbody>
      </table>
    </div>
  </div>
  <div class="slide-footer">
    <span>数据来源：evidence/mart_annual_summary.csv, mart_rfm_summary.csv, mart_state_summary.csv</span>
    <span>陈凯迪 · 亚马逊美国站商业数据分析视觉作品集</span>
  </div>
</section>

<!-- SLIDE 17: TABLE 02 - 5 CANDIDATES DECISION SCORECARD -->
<section class="slide">
  <div class="top-bar"></div>
  <div class="slide-header">
    <div>
      <div class="kicker">TABLE 02｜跨境选品与单品财务抗压量化评分总表</div>
      <h2>家居收纳五候选综合决策评分卡：P75 多件套装盈利、三情景抗压与 13 周资金峰值</h2>
    </div>
    <div class="page-pill">PAGE 17 / 18</div>
  </div>
  <div class="insight-strip"><strong>情景参数与门禁红线：</strong>汇率 6.66 CNY/USD · 关税 25% · Amazon 2026 FBA 费率（经原生 Excel 16.0 COM 894 条公式验算 0 报错）。上线红线：基准贡献率 ≥ 17%、悲观情景守盈亏平衡、13 周资金峰值 ≤ $12,000。</div>
  <table class="mck big" style="margin-top:2mm;">
    <thead>
      <tr>
        <th>候选 SKU 方案</th>
        <th class="num">历史支出</th>
        <th class="num">21-22增速</th>
        <th class="num">建议售价</th>
        <th class="num">基准贡献(率)</th>
        <th class="num">乐观月利</th>
        <th class="num">基准月利</th>
        <th class="num">悲观月利</th>
        <th class="num">保本销量</th>
        <th class="num">13周资金峰值</th>
        <th>决策结论</th>
      </tr>
    </thead>
    <tbody>{"".join(score_rows)}</tbody>
  </table>
  <div class="grid-2" style="margin-top:3.5mm;flex:0;">
    <div class="card-box" style="padding:3.8mm 4.5mm;">
      <h3 style="font-size:11.8pt;margin-bottom:1.8mm;">为什么淘汰 C4（防滑衣架）与 C5（厨房密封罐）？</h3>
      <ul style="font-size:10pt;line-height:1.55;">
        <li><strong>体积抛重吞噬毛利：</strong>两者包装尺寸落入 FBA Large Standard / 偏重档位，单件 FBA 配送+头程占比超过售价 38%，即便调高售价仍难以覆盖 TACOS 与退货损耗。</li>
        <li><strong>悲观情景失血严重：</strong>当广告费率上行且退货率抬升时，C4/C5 单件贡献转为微利甚至亏损，月经营利润跌入负值，不满足小团队试错风控要求。</li>
      </ul>
    </div>
    <div class="card-box" style="border-top-color:#153ded;padding:3.8mm 4.5mm;">
      <h3 style="font-size:11.8pt;margin-bottom:1.8mm;">为什么锁定 C3 首推、C1 次推、C2 备选？</h3>
      <ul style="font-size:10pt;line-height:1.55;">
        <li><strong>需求底盘与增速双强：</strong>C3 抽屉收纳盒历史消费 $102K、增速 +190% 居首；可嵌套叠放包装大幅压缩 FBA 体积重，基准单件贡献 ${c3_base['unit_contribution_usd']:.2f}（{c3_base['contribution_margin_pct']*100:.1f}%），月利 ${c3_base['monthly_operating_profit_usd']:,.0f}。</li>
        <li><strong>现金流轻资产安全：</strong>三款首批次 MOQ 试销期第 9 周资金峰值仅 ${peaks.loc['C2']:,.0f}–${peaks.loc['C3']:,.0f}，远低于 $12,000 预算上限，支持 1–2 月淡季并行小步快跑测款。</li>
      </ul>
    </div>
  </div>
  <div class="slide-footer">
    <span>模型验证：Python 引擎与原生 Excel 16.0 COM（models/Amazon_US_Product_Selection_Model.xlsx）15 情景对账最大误差 $0.00000</span>
    <span>陈凯迪 · 亚马逊美国站商业数据分析视觉作品集</span>
  </div>
</section>

<!-- SLIDE 18: TABLEAU PUBLIC 2025.1 INTERACTIVE WORKBOOK ARCHITECTURE -->
<section class="slide">
  <div class="top-bar"></div>
  <div class="slide-header">
    <div>
      <div class="kicker">TABLEAU PUBLIC 2025.1 DELIVERABLE GUIDE</div>
      <h2>配套 Tableau Public 2025.1 交互工作簿架构（17 原生 .hyper 提取 · 17 工作表 · 5 宽屏仪表板）</h2>
    </div>
    <div class="page-pill">PAGE 18 / 18</div>
  </div>
  <div class="insight-strip"><strong>实测验证：</strong>已在本机 <code>E:\\tableau\\bin\\tabpublic.exe</code>（Tableau Public 2025.1）完成原生 <code>.hyper</code> 提取加载实测（1.16 秒零报错打开，全部 17 个数据源查询返回 <code>rk=ok</code>），并同步安装麦肯锡官方色板 <code>Preferences.tps</code>。</div>
  <table class="mck" style="margin-top:1.5mm;">
    <thead>
      <tr><th style="width:22%;">Tableau 仪表板 (1600×960)</th><th style="width:44%;">内嵌大字号工作表（微软雅黑 11–20pt · 整个视图铺满）</th><th style="width:34%;">图表类型与交互亮点</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>D01_宏观消费与增长总览</strong></td><td>W01 核心 KPI、W02 月度名义 vs 实际、W03 季度堆叠面积、W04 LMDI 拆解、W05 季节性</td><td>KPI 20pt 巨幅看板 + 双线 + 面积 + 正负分色柱图</td></tr>
      <tr><td><strong>D02_消费者画像与双热力矩阵</strong></td><td>W08 RFM 占比饼图、W09 买家支出直方图、W10 年龄×收入热力图、W11 Cohort 留存热力图</td><td>饼图 + $500 宽分箱直方图 + 蓝青渐变双热力矩阵</td></tr>
      <tr><td><strong>D03_品类竞争与家居收纳选品</strong></td><td>W12 Top10 品类凹凸排名图、W13 家居收纳候选气泡四象限</td><td>倒序排名凹凸折线 + 支出规模气泡四象限</td></tr>
      <tr><td><strong>D04_单品盈利与13周营运资金</strong></td><td>W14 三情景月利润分组柱图、W15 13 周营运资金轨迹、W16 C3 二维敏感性矩阵</td><td>三情景分色柱图 + 多线资金轨迹 + 售价×成本热力矩</td></tr>
      <tr><td><strong>D05_全美区域分布与选品决策总表</strong></td><td>W06 全美 50 州地理填色地图、W07 Top15 州消费排行、W17 五候选综合财务评分表</td><td>原生美国地图填色 + 区域着色条形图 + 13pt 决策交叉表</td></tr>
    </tbody>
  </table>
  <div class="grid-2" style="margin-top:4mm;flex:0;">
    <div class="card-box">
      <h3>本地打开与交互演示步骤</h3>
      <ul>
        <li>双击打开 <code>dashboard/tableau/Amazon_US_Consumer_Analytics_McKinsey.twbx</code>（已内嵌全部 17 个 <code>.hyper</code> 数据提取，无需外部数据库，断网秒开）。</li>
        <li>点击底部标签页在 <code>D01</code>–<code>D05</code> 五张宽屏仪表板与 <code>W01</code>–<code>W17</code> 单张工作表间自由切换，悬停查看精准美元/百分比提示框。</li>
      </ul>
    </div>
    <div class="card-box" style="border-top-color:#00a8ed;">
      <h3>作品集配套全栈交付物</h3>
      <ul>
        <li><strong>独立视觉作品集 PDF（本文件）：</strong><code>reports/Amazon_US_Consumer_Analytics_Visual_Portfolio.pdf</code>（18 页横版大字号）</li>
        <li><strong>22 页深度商业报告 PDF：</strong><code>reports/Amazon_US_Consumer_Analytics.pdf</code></li>
        <li><strong>动态 Excel 模型 &amp; 离线 HTML 看板：</strong><code>models/*.xlsx</code> · <code>dashboard/html/index.html</code></li>
      </ul>
    </div>
  </div>
  <div class="slide-footer">
    <span>GitHub 独立开源作品集：https://github.com/imaikemen/Amazon-US-Consumer-Analytics</span>
    <span>陈凯迪 · 亚马逊美国站商业数据分析视觉作品集</span>
  </div>
</section>

</body>
</html>
"""

    html_path = rep_dir / "Amazon_US_Consumer_Analytics_Visual_Portfolio.html"
    pdf_path = rep_dir / "Amazon_US_Consumer_Analytics_Visual_Portfolio.pdf"
    html_path.write_text(html, encoding="utf-8")

    chrome = _find_chrome()
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--print-to-pdf-no-header",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True, capture_output=True)

    write_run_manifest(
        cfg,
        stage="visual_portfolio_pdf",
        status="PASS",
        started_at=started,
        metrics={"pdf_bytes": pdf_path.stat().st_size, "slides": 18},
        outputs=[
            "reports/Amazon_US_Consumer_Analytics_Visual_Portfolio.pdf",
            "reports/Amazon_US_Consumer_Analytics_Visual_Portfolio.html",
        ],
    )
    return pdf_path
