"""P7: 22-Page Corporate Chinese Commercial Analysis Report (HTML source -> Headless Chrome PDF + Claim-Evidence Map)."""
from __future__ import annotations

import base64
import datetime as dt
import json
import subprocess
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import pandas as pd

from src.config import resolve_path, write_run_manifest


def _img_b64(path: Path) -> str:
    raw = path.read_bytes()
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def _fmt_usd(v: float, dec: int = 2) -> str:
    return f"${v:,.{dec}f}"


def build_claim_evidence_map(cfg: dict[str, Any]) -> pd.DataFrame:
    ev = resolve_path(cfg, "evidence_dir")
    docs_dir = resolve_path(cfg, "docs_dir")
    etl = json.loads((ev / "etl_summary.json").read_text(encoding="utf-8"))
    ann = pd.read_csv(ev / "mart_annual_summary.csv").set_index("year")
    lmdi = pd.read_csv(ev / "growth_decomposition.csv").set_index("period")
    tracks = pd.read_csv(ev / "mart_track_comparison.csv").set_index("candidate_track")
    cand = pd.read_csv(ev / "candidate_screening.csv").set_index("candidate_id")
    scen = pd.read_csv(ev / "economics_scenarios.csv")
    st = pd.read_csv(ev / "statistical_tests.csv").set_index("test_id")
    ml = pd.read_csv(ev / "repeat_purchase_prediction.csv")
    lr_te = ml[(ml["model"] == "Logistic Regression (L2)") & (ml["split"] == "Temporal Test (2022Q4)")].iloc[0]

    c3_b = scen[(scen["candidate_id"] == "C3") & (scen["scenario"] == "Base")].iloc[0]
    c2_b = scen[(scen["candidate_id"] == "C2") & (scen["scenario"] == "Base")].iloc[0]
    c1_b = scen[(scen["candidate_id"] == "C1") & (scen["scenario"] == "Base")].iloc[0]

    claims = [
        ("CLM-01", "2018–2022 有效窗口含 1,810,793 条购买记录、5,026 名买家、总支出 $43,125,629.76", "evidence/etl_summary.json; docs/qa_reconciliation.csv", "sql/01_ods_dwd.sql; src/etl.py", "2018-01-01..2022-12-31 valid lines", "Page 2, 6", "observed_historical"),
        ("CLM-02", f"2022 年样本名义支出同比 {ann.loc[2022,'spend_yoy_pct']:+.2f}%，但经 BLS CPI 校准后实际购买力同比 {ann.loc[2022,'real_spend_yoy_pct']:+.2f}%", "evidence/mart_annual_summary.csv", "sql/02_marts.sql", "Full valid sample vs BLS CPIAUCNS (2018-01=100)", "Fig 1, Page 7", "derived"),
        ("CLM-03", f"5 年平衡面板（3,962 名固定买家）2022 年支出同比 {ann.loc[2022,'balanced_yoy_pct']:+.2f}%，证实增长放缓非样本构成噪声", "evidence/mart_annual_summary.csv; evidence/mart_quarterly_macro_compare.csv", "sql/02_marts.sql", "in_balanced_panel = TRUE", "Fig 2, Page 8", "observed_historical"),
        ("CLM-04", f"2021→2022 支出减少 ${abs(lmdi.loc['2021->2022','delta_spend_usd']):,.2f}，其中人均购买记录(L/U)精确贡献 ${lmdi.loc['2021->2022','contrib_lines_per_buyer_usd']:+,.2f}（残差=$0.00）", "evidence/growth_decomposition.csv", "src/analysis.py", "LMDI S = U*(L/U)*(S/L)", "Fig 3, Page 9", "derived"),
        ("CLM-05", "2022 年 12 个月 RFM 中 High-Value Core 仅占 20.52% 买家却贡献 46.46% 支出", "evidence/mart_rfm_summary.csv", "sql/02_marts.sql", "2022-01-01..2022-12-31, F=active purchase days", "Fig 5, Page 10", "observed_historical"),
        ("CLM-06", f"家居收纳赛道累计支出 ${tracks.loc['Home Storage & Organization','sample_spend_usd']:,.2f}、覆盖 {int(tracks.loc['Home Storage & Organization','active_buyers']):,} 名买家（渗透率 {tracks.loc['Home Storage & Organization','buyer_penetration_pct']:.2f}%）、19→22 增速 +{tracks.loc['Home Storage & Organization','growth_2019_2022_pct']:.2f}%", "evidence/mart_track_comparison.csv", "sql/02_marts.sql", "Physical goods excl. excluded risk keywords", "Fig 8, Page 13", "observed_historical"),
        ("CLM-07", f"2022 年高收入组($100k+)家居收纳购买参与率高于低收入组(<$50k) {st.loc['PROP_High_vs_Low_Income_2022','effect_size']:.2f} 个百分点（95% CI: {st.loc['PROP_High_vs_Low_Income_2022','ci95_low']:.2f}~{st.loc['PROP_High_vs_Low_Income_2022','ci95_high']:.2f} pp，BH-FDR p<1e-22）", "evidence/statistical_tests.csv; evidence/clustered_ols_regression.csv", "src/analysis.py", "2022 active buyers with known income tier (n=3,027)", "Fig 9A, Page 15", "observed_historical"),
        ("CLM-08", f"严格时间顺序 90 天复购预测：Logistic 回归时间测试集 ROC-AUC={lr_te['roc_auc']:.4f}、PR-AUC={lr_te['pr_auc']:.4f}、Brier={lr_te['brier_score']:.4f}（未见用户 ROC-AUC=0.8945）", "evidence/repeat_purchase_prediction.csv", "src/analysis.py", "Train 2022Q1 -> Val 2022Q2 -> Test 2022Q3->Q4", "Fig 9B, Page 16", "derived"),
        ("CLM-09", f"第一阶段选品评分及 ±20% 权重扰动下，C3（{cand.loc['C3','stage1_base_score']:.1f}分）稳居第 1、C4（{cand.loc['C4','stage1_base_score']:.1f}分）第 2、C2（{cand.loc['C2','stage1_base_score']:.1f}分）第 3、C1（{cand.loc['C1','stage1_base_score']:.1f}分）第 4", "evidence/candidate_screening.csv; evidence/candidate_weight_perturbation.csv", "src/analysis.py", "10 weight scenarios (base, equal, +-20%)", "Fig 10, Page 17", "observed_historical"),
        ("CLM-10", f"P75 多件套装情景下，C3/C1/C2 基准贡献率分别为 {c3_b['contribution_margin_pct']*100:.1f}% / {c1_b['contribution_margin_pct']*100:.1f}% / {c2_b['contribution_margin_pct']*100:.1f}% 且 13 周资金峰值均低于 $4,000（通过双红线）；C4/C5 受抛重压制未过 18% 门槛", "evidence/economics_scenarios.csv; logs/excel_com_audit.json", "src/economics.py; src/excel_model.py", "FX=6.66, Tariff=25%, Amazon 2026 Fee Framework (15% + FBA*1.035)", "Fig 11-12, Page 18-19", "assumption"),
    ]
    df = pd.DataFrame(
        claims,
        columns=["claim_id", "claim_summary_zh", "evidence_files", "source_scripts", "filter_and_scope", "report_location", "evidence_tag"],
    )
    df.to_csv(docs_dir / "claim_evidence_map.csv", index=False, encoding="utf-8-sig")
    return df


def _find_browser() -> Path:
    for p in [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]:
        if p.exists():
            return p
    raise FileNotFoundError("Neither Chrome nor Edge found for PDF generation.")


def generate_pdf_report(cfg: dict[str, Any]) -> tuple[Path, Path, dict[str, Any]]:
    started = dt.datetime.now(dt.timezone.utc)
    ev = resolve_path(cfg, "evidence_dir")
    charts_dir = resolve_path(cfg, "charts_dir")
    reports_dir = resolve_path(cfg, "reports_dir")
    pages_dir = resolve_path(cfg, "pdf_pages_dir")
    logs_dir = resolve_path(cfg, "logs_dir")
    for d in (reports_dir, pages_dir, logs_dir):
        d.mkdir(parents=True, exist_ok=True)

    claims_df = build_claim_evidence_map(cfg)

    # Load all real tables for exact inline rendering
    etl = json.loads((ev / "etl_summary.json").read_text(encoding="utf-8"))
    model_meta = json.loads((ev / "model_metadata.json").read_text(encoding="utf-8"))
    xl_audit = json.loads((logs_dir / "excel_com_audit.json").read_text(encoding="utf-8-sig"))
    ann = pd.read_csv(ev / "mart_annual_summary.csv")
    lmdi = pd.read_csv(ev / "growth_decomposition.csv")
    scopes = pd.read_csv(ev / "mart_sensitivity_scopes.csv")
    qual = pd.read_csv(ev / "mart_quality_summary.csv")
    rfm = pd.read_csv(ev / "mart_rfm_summary.csv")
    rfm_sens = pd.read_csv(ev / "mart_rfm_window_sensitivity.csv")
    tracks = pd.read_csv(ev / "mart_track_comparison.csv")
    cand = pd.read_csv(ev / "candidate_screening.csv")
    ols = pd.read_csv(ev / "clustered_ols_regression.csv")
    st = pd.read_csv(ev / "statistical_tests.csv")
    ml = pd.read_csv(ev / "repeat_purchase_prediction.csv")
    bt = pd.read_csv(ev / "demand_backtest.csv")
    scen = pd.read_csv(ev / "economics_scenarios.csv")
    base_sc = scen[scen["scenario"] == "Base"].set_index("candidate_id")
    pess_sc = scen[scen["scenario"] == "Pessimistic"].set_index("candidate_id")
    opt_sc = scen[scen["scenario"] == "Optimistic"].set_index("candidate_id")

    # Load base64 charts
    imgs = {f"fig{i:02d}": _img_b64(next(charts_dir.glob(f"fig{i:02d}_*.png"))) for i in range(1, 13)}

    ann_2022 = ann[ann["year"] == 2022].iloc[0]
    ann_2021 = ann[ann["year"] == 2021].iloc[0]
    lmdi_22 = lmdi[lmdi["period"] == "2021->2022"].iloc[0]
    hs_tr = tracks[tracks["candidate_track"] == "Home Storage & Organization"].iloc[0]
    st_hl = st[st["test_id"] == "PROP_High_vs_Low_Income_2022"].iloc[0]
    lr_te = ml[(ml["model"] == "Logistic Regression (L2)") & (ml["split"] == "Temporal Test (2022Q4)")].iloc[0]

    # Build HTML tables cleanly
    def html_table(headers: list[str], rows: list[list[str]], num_cols: set[int] | None = None) -> str:
        nc = num_cols or set()
        th = "".join(f'<th class="{"num" if i in nc else ""}">{h}</th>' for i, h in enumerate(headers))
        trs = []
        for r in rows:
            tds = "".join(f'<td class="{"num" if i in nc else ""}">{v}</td>' for i, v in enumerate(r))
            trs.append(f"<tr>{tds}</tr>")
        return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"

    ann_tbl = html_table(
        ["年份", "购买行 (L)", "总件数 (Q)", "名义支出 ($)", "CPI实际支出 (2018$)", "活跃买家 (U)", "人均支出 ($)", "名义YoY", "实际YoY", "平衡面板YoY"],
        [
            [
                str(int(r["year"])), f"{int(r['purchase_lines']):,}", f"{int(r['total_units']):,}",
                f"${r['sample_spend_usd']:,.0f}", f"${r['real_spend_2018_usd']:,.0f}", f"{int(r['active_buyers']):,}",
                f"${r['spend_per_buyer']:,.0f}",
                "—" if pd.isna(r["spend_yoy_pct"]) else f"{r['spend_yoy_pct']:+.2f}%",
                "—" if pd.isna(r["real_spend_yoy_pct"]) else f"{r['real_spend_yoy_pct']:+.2f}%",
                "—" if pd.isna(r["balanced_yoy_pct"]) else f"{r['balanced_yoy_pct']:+.2f}%",
            ]
            for _, r in ann.iterrows()
        ],
        {1, 2, 3, 4, 5, 6, 7, 8, 9},
    )

    scopes_tbl = html_table(
        ["清洗与敏感性口径", "有效记录行", "总件数", "样本支出 (USD)", "活跃买家数", "相对全口径支出占比"],
        [
            [
                r["scope_name"], f"{int(r['lines']):,}", f"{int(r['units']):,}",
                f"${r['spend_usd']:,.2f}", f"{int(r['buyers']):,}",
                f"{r['spend_usd']*100/etl['valid_spend_usd']:.2f}%",
            ]
            for _, r in scopes.iterrows()
        ],
        {1, 2, 3, 4, 5},
    )

    qual_tbl = html_table(
        ["原始记录审计分类 (qa_status)", "记录行数", "占原始总行比例", "涉及金额 (USD)", "治理处理规则"],
        [
            [
                r["qa_status"], f"{int(r['line_count']):,}", f"{r['line_share_pct']:.3f}%",
                f"${r['gross_amount_usd']:,.2f}",
                "纳入核心分析窗口 (2018–2022)" if r["qa_status"] == "valid_in_window"
                else ("2023/2024 溢出数据，排除以保年度可比" if r["qa_status"] == "after_2022_window" else "窗口外/缺失或非正单价数量，隔离审计"),
            ]
            for _, r in qual.iterrows()
        ],
        {1, 2, 3},
    )

    rfm_tbl = html_table(
        ["2022 RFM 客群分层", "买家数", "买家占比", "总支出 (USD)", "支出占比", "中位R(天)", "中位活跃日", "中位支出($)"],
        [
            [
                r["rfm_segment"], f"{int(r['buyers']):,}", f"{r['buyer_share_pct']:.2f}%",
                f"${r['total_spend_usd']:,.0f}", f"{r['spend_share_pct']:.2f}%",
                f"{r['median_recency_days']:.0f}", f"{r['median_active_days']:.0f}", f"${r['median_monetary_usd']:,.0f}",
            ]
            for _, r in rfm.iterrows()
        ],
        {1, 2, 3, 4, 5, 6, 7},
    )

    track_tbl = html_table(
        ["备选赛道（已排除高风险词）", "购买行", "样本支出($)", "活跃买家", "渗透率", "ASIN覆盖", "加权ASP", "$10-$50占比", "19→22增速", "月度CV"],
        [
            [
                r["candidate_track"], f"{int(r['purchase_lines']):,}", f"${r['sample_spend_usd']:,.0f}",
                f"{int(r['active_buyers']):,}", f"{r['buyer_penetration_pct']:.1f}%", f"{r['asin_coverage_pct']:.2f}%",
                f"${r['weighted_asp']:.2f}", f"{r['target_band_10_50_pct']:.1f}%", f"{r['growth_2019_2022_pct']:+.1f}%", f"{r['monthly_spend_cv']:.3f}",
            ]
            for _, r in tracks.iterrows()
        ],
        {1, 2, 3, 4, 5, 6, 7, 8, 9},
    )

    cand_tbl = html_table(
        ["ID", "细分方向名称", "历史支出($)", "买家数", "P25/中位/P75($)", "21-22增速", "Top10 ASIN占比", "阶段1得分", "扰动排名", "当前市场"],
        [
            [
                r["candidate_id"], r["name_zh"][:16], f"${r['sample_spend_usd']:,.0f}", f"{int(r['active_buyers']):,}",
                f"{r['p25_price']:.0f} / {r['median_unit_price']:.0f} / {r['p75_price']:.0f}",
                f"{r['growth_2122_vs_1819_pct']:+.1f}%", f"{r['top10_asin_spend_share_pct']:.2f}%",
                f"<strong>{r['stage1_base_score']:.1f}</strong>", f"#{int(r['rank_min_perturbed'])}~#{int(r['rank_max_perturbed'])}", "待核验",
            ]
            for _, r in cand.iterrows()
        ],
        {2, 3, 5, 6, 7},
    )

    short_names = {
        "C1": "可折叠收纳袋（6件装）",
        "C2": "不锈钢门后挂钩（2件装）",
        "C3": "抽屉分隔收纳盒（6件嵌套装）",
        "C4": "防滑植绒衣架（30件装）",
        "C5": "食品级密封罐（6件装）",
    }
    econ_tbl = html_table(
        ["ID", "试销套装规格 (P75锚定)", "售价", "到岸成本", "FBA+佣金", "广告TACOS", "单件贡献", "贡献率", "盈亏销量", "13周峰值", "双红线"],
        [
            [
                cid,
                short_names[cid],
                f"${base_sc.loc[cid, 'price_usd']:.2f}",
                f"${base_sc.loc[cid, 'landed_unit_cost_usd']:.2f}",
                f"${base_sc.loc[cid, 'fba_total_fee_usd'] + base_sc.loc[cid, 'expected_referral_fee_usd']:.2f}",
                f"${base_sc.loc[cid, 'ad_spend_usd']:.2f}",
                f"<strong>${base_sc.loc[cid, 'unit_contribution_usd']:.2f}</strong>",
                f"<strong>{base_sc.loc[cid, 'contribution_margin_pct']*100:.1f}%</strong>",
                str(base_sc.loc[cid, "breakeven_units"]),
                f"${base_sc.loc[cid, 'peak_working_capital_usd']:,.0f}",
                '<span class="tag-pass">PASS</span>' if (base_sc.loc[cid, "passes_cm_gate_18pct"] and base_sc.loc[cid, "passes_budget_gate_12k"]) else '<span class="tag-fail">未过CM</span>',
            ]
            for cid in ["C3", "C1", "C2", "C4", "C5"]
        ],
        {2, 3, 4, 5, 6, 7, 8, 9},
    )

    ml_tbl = html_table(
        ["预测模型", "评估切分", "样本数", "正例比", "ROC-AUC", "PR-AUC", "Brier(校准)", "Precision", "Recall", "F1"],
        [
            [
                r["model"], r["split"], f"{int(r['n_samples']):,}", f"{r['positive_rate_pct']:.1f}%",
                f"<strong>{r['roc_auc']:.4f}</strong>", f"{r['pr_auc']:.4f}", f"{r['brier_score']:.4f}",
                f"{r['precision']:.4f}", f"{r['recall']:.4f}", f"{r['f1']:.4f}",
            ]
            for _, r in ml.iterrows()
        ],
        {2, 3, 4, 5, 6, 7, 8, 9},
    )

    bt_tbl = html_table(
        ["时间序列", "模型", "滚动回测窗口", "MAE (USD)", "WAPE (%)", "80% 区间覆盖率"],
        [
            [
                r["series"], r["model"], r["backtest_window"],
                f"${r['mae_usd']:,.0f}", f"<strong>{r['wape_pct']:.2f}%</strong>",
                "—" if pd.isna(r["pi80_coverage_pct"]) else f"{r['pi80_coverage_pct']:.1f}%",
            ]
            for _, r in bt.iterrows()
        ],
        {3, 4, 5},
    )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>亚马逊美国站消费需求分析与跨境电商选品决策报告</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 14mm 14mm 15mm 14mm;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "Microsoft YaHei", "SimHei", "PingFang SC", sans-serif;
    color: #1E293B;
    font-size: 9.2pt;
    line-height: 1.52;
    background: #fff;
  }}
  .page {{
    width: 100%;
    min-height: 266mm;
    max-height: 268mm;
    page-break-after: always;
    position: relative;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }}
  .page:last-child {{ page-break-after: auto; }}
  /* Cover Page */
  .cover {{
    background: linear-gradient(155deg, #0F2342 0%, #1B365D 62%, #244775 100%);
    color: #fff;
    padding: 24mm 18mm 18mm 18mm;
    justify-content: space-between;
    border-radius: 2px;
  }}
  .cover-tag {{
    display: inline-block;
    background: rgba(231, 111, 81, 0.92);
    color: #fff;
    padding: 4px 14px;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
    border-radius: 3px;
    margin-bottom: 14px;
  }}
  .cover h1 {{ font-size: 25pt; line-height: 1.28; font-weight: 700; margin-bottom: 10px; }}
  .cover h2 {{ font-size: 12.5pt; font-weight: 400; color: #CBD5E1; margin-bottom: 24px; letter-spacing: 0.4px; }}
  .cover-line {{ width: 72px; height: 4px; background: #E76F51; margin-bottom: 22px; }}
  .cover-grid {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.18);
    border-radius: 6px;
    padding: 16px;
    margin: 16px 0;
  }}
  .cover-kpi .k-lbl {{ font-size: 8pt; color: #CBD5E1; }}
  .cover-kpi .k-val {{ font-size: 14.5pt; font-weight: 700; color: #F8FAFC; margin-top: 2px; }}
  .cover-meta {{
    border-top: 1px solid rgba(255,255,255,0.22);
    padding-top: 14px;
    font-size: 9pt;
    color: #E2E8F0;
    line-height: 1.75;
  }}
  .cover-disclaimer {{
    margin-top: 10px;
    font-size: 7.8pt;
    color: #94A3B8;
    background: rgba(15, 23, 42, 0.45);
    padding: 9px 12px;
    border-left: 3px solid #E9C46A;
  }}
  /* Running Header & Footer */
  .pg-hdr {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1.5px solid #1B365D;
    padding-bottom: 5px;
    margin-bottom: 9px;
    font-size: 7.8pt;
    color: #64748B;
  }}
  .pg-hdr .sec-pill {{
    background: #1B365D;
    color: #fff;
    padding: 2px 8px;
    border-radius: 2px;
    font-weight: 700;
    font-size: 7.6pt;
  }}
  .pg-title {{
    font-size: 13.5pt;
    font-weight: 700;
    color: #1B365D;
    margin-bottom: 8px;
    line-height: 1.3;
  }}
  .pg-lead {{
    background: #F1F5F9;
    border-left: 3.5px solid #E76F51;
    padding: 7px 11px;
    font-size: 8.8pt;
    color: #0F172A;
    margin-bottom: 10px;
  }}
  .pg-ftr {{
    margin-top: auto;
    border-top: 0.8px solid #CBD5E1;
    padding-top: 4px;
    display: flex;
    justify-content: space-between;
    font-size: 7.4pt;
    color: #64748B;
  }}
  /* Content blocks */
  h3 {{
    font-size: 10pt;
    color: #1B365D;
    margin: 8px 0 4px 0;
    border-left: 3px solid #2A9D8F;
    padding-left: 6px;
  }}
  p {{ margin-bottom: 5px; text-align: justify; }}
  ul {{ margin-left: 16px; margin-bottom: 6px; }}
  li {{ margin-bottom: 3px; }}
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 10px;
  }}
  .kpi-box {{
    border: 1px solid #E2E8F0;
    border-top: 3px solid #1B365D;
    border-radius: 4px;
    padding: 7px 9px;
    background: #F8FAFC;
  }}
  .kpi-box.accent {{ border-top-color: #E76F51; }}
  .kpi-box.teal {{ border-top-color: #2A9D8F; }}
  .kpi-box .kl {{ font-size: 7.4pt; color: #64748B; }}
  .kpi-box .kv {{ font-size: 12.5pt; font-weight: 700; color: #1B365D; margin: 2px 0; }}
  .kpi-box .ks {{ font-size: 7pt; color: #475569; }}
  .cols-2 {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 10px; margin-bottom: 7px; }}
  .box {{
    border: 1px solid #E2E8F0;
    border-radius: 4px;
    padding: 8px 10px;
    background: #F8FAFC;
    min-width: 0;
  }}
  .box.warn {{ background: #FFFBEB; border-color: #FDE68A; }}
  .fig-wrap {{
    text-align: center;
    margin: 5px 0 7px 0;
    border: 1px solid #E2E8F0;
    border-radius: 4px;
    padding: 4px;
    background: #fff;
  }}
  .fig-wrap img {{ width: 100%; max-height: 112mm; object-fit: contain; display: block; margin: 0 auto; }}
  .fig-wrap.tall img {{ max-height: 128mm; }}
  .fig-wrap.compact img {{ max-height: 82mm; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 7.6pt; margin: 5px 0 7px 0; }}
  th, td {{ border: 1px solid #E2E8F0; padding: 4px 5px; text-align: left; }}
  th {{ background: #1B365D; color: #fff; font-weight: 700; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .tag-pass {{ background: #DCFCE7; color: #15803D; padding: 1px 5px; border-radius: 3px; font-weight: 700; font-size: 7pt; white-space: nowrap; display: inline-block; }}
  .tag-fail {{ background: #FEE2E2; color: #B91C1C; padding: 1px 5px; border-radius: 3px; font-weight: 700; font-size: 7pt; white-space: nowrap; display: inline-block; }}
  .tag-hist {{ background: #DBEAFE; color: #1E40AF; padding: 1px 5px; border-radius: 3px; font-weight: 700; font-size: 7pt; white-space: nowrap; display: inline-block; }}
  .tag-assm {{ background: #FEF3C7; color: #B45309; padding: 1px 5px; border-radius: 3px; font-weight: 700; font-size: 7pt; white-space: nowrap; display: inline-block; }}
  pre {{
    background: #0F172A;
    color: #E2E8F0;
    padding: 7px 9px;
    border-radius: 4px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 6.9pt;
    line-height: 1.38;
    white-space: pre-wrap;
    word-break: break-word;
    overflow: hidden;
    margin: 4px 0 6px 0;
  }}
  a {{ color: #1D4ED8; text-decoration: none; }}
  .toc-row {{
    display: flex;
    justify-content: space-between;
    border-bottom: 1px dotted #CBD5E1;
    padding: 4.5px 2px;
    font-size: 9pt;
  }}
  .toc-sec {{ font-weight: 700; color: #1B365D; }}
</style>
</head>
<body>

<!-- ==================== PAGE 1: COVER ==================== -->
<section class="page cover">
  <div>
    <div class="cover-tag">COMMERCIAL ANALYTICS &amp; PRODUCT SELECTION PORTFOLIO</div>
    <h1>亚马逊美国站消费需求分析与<br>跨境电商选品决策报告</h1>
    <h2>Amazon US Consumer Analytics &amp; Cross-border Product Selection</h2>
    <div class="cover-line"></div>
    <p style="color:#E2E8F0; font-size:10pt; max-width:92%;">
      基于 2018–2022 年 Open E-commerce 1.0 真实美国消费者购买记录（185 万行原始明细）与 US Census / BLS CPI 宏观基准，贯通“历史消费需求识别 → 低风险赛道筛选 → 实证统计与无泄漏预测 → 单品单位经济与 13 周营运资金测算 → 小批量试销决策”全链路。
    </p>
    <div class="cover-grid">
      <div class="cover-kpi"><div class="k-lbl">有效购买记录 (2018–2022)</div><div class="k-val">1,810,793 行</div></div>
      <div class="cover-kpi"><div class="k-lbl">样本商品总支出 (名义美元)</div><div class="k-val">$43,125,630</div></div>
      <div class="cover-kpi"><div class="k-lbl">核心选定细分赛道</div><div class="k-val">家居收纳 (3,433 买家)</div></div>
      <div class="cover-kpi"><div class="k-lbl">工程与财务自动化验收</div><div class="k-val">SQL/Pandas/Excel 零误差</div></div>
    </div>
  </div>
  <div>
    <div class="cover-meta">
      <strong>作者</strong>：陈凯迪（扬州大学金融专业硕士在读）<br>
      <strong>历史交易样本窗口</strong>：2018-01-01 至 2022-12-31（Harvard Dataverse V1, DOI: 10.7910/DVN/YGLYDY）<br>
      <strong>费率/汇率参考与报告截点</strong>：2026-12-01（Amazon US 2026 公开费率框架 &amp; FRED DEXCHUS 基准 6.66）<br>
      <strong>技术栈</strong>：DuckDB SQL · Python (statsmodels/scikit-learn) · 原生 Excel 16.0 动态模型 · 离线 Plotly HTML 看板 · Power BI 套件
    </div>
    <div class="cover-disclaimer">
      <strong>非官方作品集声明</strong>：本项目系个人求职商业分析作品集，非亚马逊官方研究报告，亦非真实企业商业委托。所有单品盈利、盈亏平衡与 13 周资金占用结果均基于公开费率框架与透明情景假设（<code>assumption</code>），未获取授权实时竞品快照或卖家后台业绩数据，不代表真实经营利润承诺。
    </div>
  </div>
</section>

<!-- ==================== PAGE 2: EXECUTIVE SUMMARY ==================== -->
<section class="page" id="sec-exec">
  <div class="pg-hdr"><span class="sec-pill">00 执行摘要</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">核心结论：美国站需求高位企稳，家居收纳多件套装具备小批量试销验证价值</div>
  <div class="pg-lead">
    <strong>管理决策一言蔽之</strong>：历史样本证实美国消费者线上高频支出已从疫情脉冲步入常态分化；<strong>家居收纳赛道</strong>以 68.3% 买家渗透率与 +150.0% 跨周期增速脱颖而出。在 2026 年 FBA 履约费与 25% 关税约束下，单件低价模式毛利承压，建议锚定 P75 历史价格带，优先对 <strong>C3（抽屉收纳盒6件嵌套装）、C1（可折叠收纳袋6件装）、C2（不锈钢门后挂钩2件装）</strong>开展现场竞品与报价核验后再放行小批量试销。
  </div>
  <div class="kpi-row">
    <div class="kpi-box"><div class="kl">2018–2022 样本总支出</div><div class="kv">$43.13M</div><div class="ks">1,810,793 行 · 5,026 名买家</div></div>
    <div class="kpi-box accent"><div class="kl">2022 实际购买力同比</div><div class="kv">-10.68%</div><div class="ks">名义 -3.54% · 频次拖累 -$629K</div></div>
    <div class="kpi-box teal"><div class="kl">家居收纳赛道覆盖</div><div class="kv">3,433 人</div><div class="ks">渗透率 68.3% · 19→22 +150%</div></div>
    <div class="kpi-box"><div class="kl">优先试销资金峰值</div><div class="kv">$3.0K–$3.9K</div><div class="ks">C3/C1/C2 均过 18% CM &amp; $12K 红线</div></div>
  </div>
  <h3>五大核心量化发现（全部数字映射至 <code>docs/claim_evidence_map.csv</code>）</h3>
  <ul>
    <li><strong>发现 1（通胀剥离与增长拆解｜CLM-02/03/04）</strong>：2022 年样本名义支出回落 <strong>-3.54%</strong>（$11.12M→$10.73M），但扣除 BLS CPI 通胀后实际购买力收缩 <strong>-10.68%</strong>；5 年平衡面板（3,962 名固定买家）同步回落 -3.93%。LMDI 精确分解（残差=$0.00）证实 2022 年主要拖累项为人均购买记录数下降（<strong>-$629,053</strong>），而非活跃买家流失（+$13,470）。</li>
    <li><strong>发现 2（客群集中度与高粘性结构｜CLM-05）</strong>：2022 年 12 个月 RFM 显示，仅占 <strong>20.52%</strong> 的 High-Value Core 买家贡献 <strong>46.46%</strong> 总支出（中位年支出 $4,009、中位活跃 74 天），K-Means 聚类（双随机种子 ARI=0.998）交叉印证了高集中度头部结构。</li>
    <li><strong>发现 3（赛道筛选与抗周期韧性｜CLM-06/07）</strong>：在排除儿童/食品/医疗/带电高风险词后，家居收纳以 <strong>$563,770</strong> 支出、<strong>72.54%</strong> 处于 $10–$50 黄金 FBA 价格带领先非电宠物与办公收纳。用户聚类稳健回归（N=79,472 买家-季度）表明：高收入家庭（$100k+）家居收纳参与率比低收入组高 <strong>18.45 pp</strong>（95% CI: 15.00–21.77 pp），且后疫情期家居收纳需求（+0.140, p&lt;1e-33）较疫情期更具持续性。</li>
    <li><strong>发现 4（无泄漏模型稳健性｜CLM-08）</strong>：严格时间顺序 90 天复购预测中，L2 Logistic 回归在时间测试集取得 <strong>ROC-AUC=0.8801、PR-AUC=0.9816、Brier=0.0682</strong>（未见用户泛化 ROC-AUC=0.8945），与 HistGBDT（0.8796）持平，故优先采用更可解释的线性模型。</li>
    <li><strong>发现 5（多件套装破局单品经济｜CLM-09/10）</strong>：第一阶段 10 组权重扰动下 C3 稳居第 1（80.0 分）、C4 第 2（68.8 分）、C2 第 3（48.1 分）。但在 2026 FBA + 25% 关税假设下，<strong>仅多件嵌套/轻小套装（C3: 18.2%、C1: 20.8%、C2: 26.0%）通过 18% 贡献率与 $12,000 资金双红线</strong>；抛重衣架（C4: 4.4%）与易碎食品罐（C5: -1.8%，盈亏不可达）被财务硬门槛拦截。</li>
  </ul>
  <h3>分级行动决策速览（当前市场竞品与报价核验放行后执行）</h3>
  {html_table(
      ["梯队", "候选方向", "历史排名", "基准贡献率", "13周峰值资金", "建议状态", "试销前必核项"],
      [
          ["Tier 1", "C3 模块化抽屉收纳盒 (6件嵌套装)", "#1", "18.2%", "$3,885", '<span class="tag-pass">优先核验</span>', "嵌套外箱抛重、Amazon 首页价格带"],
          ["Tier 1", "C2 不锈钢门后/壁挂挂钩 (2件套装)", "#3", "26.0%", "$2,998", '<span class="tag-pass">优先核验</span>', "门厚适配兼容性、低价竞争与差评"],
          ["Tier 1", "C1 可折叠衣物棉被收纳袋 (6件装)", "#4", "20.8%", "$3,422", '<span class="tag-pass">优先核验</span>', "无纺布拉链/提手牢度、布艺 HTS 税率"],
          ["Tier 2", "C4 防滑植绒衣架 (30件套装)", "#2", "4.4%", "$4,355", '<span class="tag-assm">财务观察</span>', "3 lb 抛重压缩与采购降本 15%+ 可行性"],
          ["Hold", "C5 食品级干货密封罐 (6件装)", "#5", "-1.8%", "$4,629", '<span class="tag-fail">暂缓首试</span>', "破损退货风险高 + FDA 21 CFR 食品合规"],
      ],
      {3, 4},
  )}
  <div class="pg-ftr"><span>证据标记：CLM-01~CLM-10 见 docs/claim_evidence_map.csv</span><span>第 2 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 3: TOC & FRAMEWORK ==================== -->
<section class="page" id="sec-toc">
  <div class="pg-hdr"><span class="sec-pill">01 目录与分析框架</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">报告目录与端到端商业决策闭环框架</div>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">报告章节导航（可点击页内跳转）</h3>
      <div class="toc-row"><a href="#sec-exec"><span class="toc-sec">00 执行摘要</span>：五大核心发现与选品决策速览</a><span>P02</span></div>
      <div class="toc-row"><a href="#sec-scope"><span class="toc-sec">01 业务定位</span>：跨境痛点、范围控制与证据分级</a><span>P04</span></div>
      <div class="toc-row"><a href="#sec-data"><span class="toc-sec">02 数据架构</span>：数据源全景、星型数仓与隐私脱敏</a><span>P05</span></div>
      <div class="toc-row"><a href="#sec-qa"><span class="toc-sec">03 质量门禁</span>：185 万行审计、清洗敏感性与三方对账</a><span>P06</span></div>
      <div class="toc-row"><a href="#sec-trend"><span class="toc-sec">04 需求总览</span>：名义 vs CPI 实际趋势（2018–2022）</a><span>P07</span></div>
      <div class="toc-row"><a href="#sec-macro"><span class="toc-sec">05 样本校验</span>：5 年平衡面板 vs US Census 宏观电商</a><span>P08</span></div>
      <div class="toc-row"><a href="#sec-lmdi"><span class="toc-sec">06 增长拆解</span>：LMDI 精确分解、季节性与州域代表性</a><span>P09</span></div>
      <div class="toc-row"><a href="#sec-rfm"><span class="toc-sec">07 客群分层</span>：2022 RFM 规则与 K-Means 聚类验证</a><span>P10</span></div>
      <div class="toc-row"><a href="#sec-cohort"><span class="toc-sec">08 留存规律</span>：首次观察月份 Cohort 与右删失控制</a><span>P11</span></div>
      <div class="toc-row"><a href="#sec-demo"><span class="toc-sec">09 消费画像</span>：收入/年龄分层与全站价格带结构</a><span>P12</span></div>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">下半篇：选品实证、财务建模与落地风控</h3>
      <div class="toc-row"><a href="#sec-track"><span class="toc-sec">10 赛道筛选</span>：品类 Pareto 与三大低风险赛道对比</a><span>P13</span></div>
      <div class="toc-row"><a href="#sec-sub"><span class="toc-sec">11 细分机会</span>：家居收纳 C1–C5 证据与核验缺口披露</a><span>P14</span></div>
      <div class="toc-row"><a href="#sec-ols"><span class="toc-sec">12 统计实证</span>：用户聚类稳健回归与 BH-FDR 检验</a><span>P15</span></div>
      <div class="toc-row"><a href="#sec-ml"><span class="toc-sec">13 预测回测</span>：无泄漏 90 天复购预测与滚动回测</a><span>P16</span></div>
      <div class="toc-row"><a href="#sec-score"><span class="toc-sec">14 选品评分</span>：第一阶段加权评分与 ±20% 权重扰动</a><span>P17</span></div>
      <div class="toc-row"><a href="#sec-ue"><span class="toc-sec">15 单位经济</span>：多件套装单品瀑布与三情景盈利对比</a><span>P18</span></div>
      <div class="toc-row"><a href="#sec-wc"><span class="toc-sec">16 营运资金</span>：13 周现金流峰值与二维敏感性热力图</a><span>P19</span></div>
      <div class="toc-row"><a href="#sec-pilot"><span class="toc-sec">17 试销风控</span>：小批量试销设计、止损与补货门禁</a><span>P20</span></div>
      <div class="toc-row"><a href="#sec-tech"><span class="toc-sec">18 技术交付</span>：SQL/Excel COM/离线看板实证摘要</a><span>P21</span></div>
      <div class="toc-row"><a href="#sec-limit"><span class="toc-sec">19 局限附录</span>：方法边界、来源许可与作者复核清单</a><span>P22</span></div>
    </div>
  </div>
  <h3>端到端五阶段业务分析主线（严格分离历史观察与前瞻情景假设）</h3>
  {html_table(
      ["阶段", "核心业务问题", "数据与证据标识", "关键方法与工具", "核心交付成果"],
      [
          ["S1 历史消费需求识别", "美国消费者支出、频次与价格带如何演变？", "observed_historical (OE10 + CPI/Census)", "DuckDB 星型数仓、LMDI 恒等分解、平衡面板", "60 个月趋势、三方对账表、RFM/Cohort"],
          ["S2 低风险赛道初筛", "中小卖家应切入哪条可控细分赛道？", "observed_historical (排除高风险词)", "三赛道横向比较、品类 Pareto、ASIN 覆盖率", "锁定家居收纳及 C1–C5 候选池"],
          ["S3 统计与模型验证", "哪些客群/季节特征具有统计稳健性？", "observed_historical / derived", "用户聚类稳健 OLS、BH-FDR、无泄漏 ML、滚动回测", "排除伪相关与数据泄漏风险"],
          ["S4 单品经济与资金", "2026 费率与关税下能否形成正现金回报？", "observed_snapshot + assumption", "10 表动态 Excel (894 公式)、原生 COM 校验、13 周现金流", "识别多件套装破局点，筛出 C3/C1/C2"],
          ["S5 小批量试销决策", "试销前核什么？上线后如何止损与补货？", "PENDING 市场核验清单 + 试销规则", "硬门槛拦截、±20% 扰动、ACOS/退货率监控红线", "市场抽样模板与分阶段进入标准"],
      ],
  )}
  <div class="box warn">
    <strong>证据分级阅读指引</strong>：全文所有图表与表格严格使用统一标签——<span class="tag-hist">observed_historical</span> 表示 2018–2022 真实样本观察值；<span class="tag-pass">observed_snapshot</span> 表示 2026-12 核验的公开费率/汇率基准；<span class="tag-assm">assumption</span> 表示透明财务与销量情景假设；<span class="tag-fail">PENDING</span> 表示因缺合法授权数据而未强行填充的实时竞品/评论环节。
  </div>
  <div class="pg-ftr"><span>架构设计参考：ODS→DWD→DWS 商业分析规范</span><span>第 3 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 4: BUSINESS PROBLEM & SCOPE ==================== -->
<section class="page" id="sec-scope">
  <div class="pg-hdr"><span class="sec-pill">01 业务问题与分析范围</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">业务靶向：为资源受限的中国中小跨境卖家锁定可控、可验证的首批试销赛道</div>
  <div class="pg-lead">
    <strong>业务背景</strong>：模拟一家启动营运资金预算上限 <strong>$12,000</strong>、无海外自建仓的中国中小跨境电商企业拟切入 Amazon.com 美国站。面对 2026 年美国站标准件 FBA 价格分档调价（含 3.5% 燃油附加）及对华关税不确定性，盲目铺货极易陷入“高广告费 + 高头程抛重 + 库存积压”亏损陷阱。
  </div>
  <h3>五大核心商业决策问题</h3>
  <ul>
    <li><strong>Q1 需求增长拆解</strong>：2018–2022 年样本消费者名义与 CPI 实际支出、购买频次、件数及价格带如何演变？2022 年放缓由买家数、频次还是单价驱动？</li>
    <li><strong>Q2 客群与季节证据</strong>：哪些收入/年龄群体、季节窗口存在跨年稳定证据？哪些波动源于样本构成、疫情冲击或观察窗右删失？</li>
    <li><strong>Q3 赛道与候选机会</strong>：在低合规风险约束下，家居收纳、非电宠物、非电办公收纳哪条赛道最具样本需求深度与价格带匹配度？</li>
    <li><strong>Q4 单品盈利与现金安全</strong>：在采购、包装、海运、25% 关税、15% 佣金、FBA、TACOS、退货与汇率约束下，何种规格/定价能同时满足 <strong>贡献率 ≥ 18%</strong> 与 <strong>13 周资金峰值 ≤ $12,000</strong>？</li>
    <li><strong>Q5 试销验证闭环</strong>：在缺少卖家后台实时数据前，如何界定“优先核验 / 观察 / 暂缓”标准，并用试销期真实指标验证判断？</li>
  </ul>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">项目范围控制与排除清单（非行业否定）</h3>
      <p>为契合中小卖家首单合规与资金承受力，赛道筛选阶段显式排除以下高风险商品（仅作为本项目首批试销边界）：</p>
      <ul>
        <li><strong>儿童/婴幼儿用品</strong>（CPC 认证、ASTM 物理/铅含量强制测试成本高）；</li>
        <li><strong>食品/宠物零食/保健品</strong>（FDA 注册、效期滞销及不可二次销售损耗高）；</li>
        <li><strong>医疗器械/个人护理</strong>（FDA 510(k)/类目审核壁垒高）；</li>
        <li><strong>带电/锂电池/无线产品</strong>（UL/FCC 认证、海运危险品附加费及高退货率）。</li>
      </ul>
    </div>
    <div class="box warn">
      <h3 style="margin-top:0;">严谨口径边界（防行业常见误区）</h3>
      <ul>
        <li><strong>无唯一 Order ID</strong>：原始表仅含 <code>Order Date</code> 与明细行，全报告严禁将购买记录行数称为“订单数”，改用“购买记录数 (Lines)”与“活跃购买日 (Active Days)”；</li>
        <li><strong>样本非平台全量</strong>：Open E-commerce 1.0 为美国志愿者样本，不直接外推为亚马逊官方 GMV 或全美人口总体；</li>
        <li><strong>历史不等于当前热销</strong>：缺授权实时竞品快照与评论时，当前竞争状态诚实降级为“待现场核验”，绝不编造 BSR、销量或差评痛点。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>范围定义见 configs/project.yaml｜风险词过滤清单共 19 项</span><span>第 4 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 5: DATA SOURCES & STAR SCHEMA ==================== -->
<section class="page" id="sec-data">
  <div class="pg-hdr"><span class="sec-pill">02 数据来源与星型数仓</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">数据工程：MD5/SHA-256 校验溯源、隐私脱敏与防膨胀星型数仓建模</div>
  <div class="pg-lead">
    <strong>可审计架构</strong>：全部核心与外部宏观数据均记录字节数、SHA-256 与官方 MD5 校验和（<code>docs/data_manifest.csv</code>）；数仓采用 <strong>ODS（只读原样）→ DWD（严格 1:N 星型模型）→ DWS/ADS（聚合集市）</strong> 三层分层，运行于本地 DuckDB（4 GB 内存上限，兼容 16 GB 普通 PC），并配套 MySQL 8.0 适配脚本。
  </div>
  <h3>数据来源全景登记（共 7 个已验证文件，全部合法公开许可）</h3>
  {html_table(
      ["Source ID", "数据集名称", "覆盖区间", "许可条款", "用途与边界"],
      [
          ["OE10_PURCHASES", "Open E-commerce 1.0 购买明细 (1,850,717 行)", "2018–2022 (+溢出)", "CC0 1.0", "核心消费事实表；仅本地存储不进公开 Git"],
          ["OE10_SURVEY", "参与者人口统计问卷 (5,027 人)", "2022–2023 采集", "CC0 1.0", "仅取粗粒度年龄/收入/学历/家庭规模；剔除敏感字段"],
          ["OE10_FIELDS", "问卷字段字典 codebook", "V1", "CC0 1.0", "字段语义核验与数据字典生成"],
          ["MACRO_BLS_CPI", "美国城市居民消费物价指数 (CPIAUCNS)", "2018-01=100", "US Public Domain", "计算 2018 不变美元实际支出，剥离通胀干扰"],
          ["MACRO_CENSUS_ECOMNSA", "美国商务部季度电商零售额 (ECOMNSA)", "2018Q1–2024Q3", "US Public Domain", "宏观趋势对照基准（严禁作为样本份额分母）"],
          ["GEO_CENSUS_REGIONS/POP18", "美国 50 州区域划分与 2022 年 18+ 成年人口", "2022-07 估算", "US Public Domain", "核查志愿者样本在各州的地理代表性偏差"],
          ["FEE_SNAPSHOT_2026", "Amazon US 2026 公开费率 + FRED DEXCHUS", "2026-11/12 核验", "公开文档参考", "佣金 15%($0.30保底)、FBA 3.5%附加、基准汇率 6.66"],
      ],
  )}
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">星型数仓 1:N 关系与防关联膨胀设计</h3>
      <ul>
        <li><strong><code>fact_purchase_line</code></strong>（粒度：1 条有效购买行）：保留 <code>source_row_id</code>、脱敏 <code>consumer_key</code>、<code>date_key</code>、<code>product_key</code>、<code>state_code</code>、金额、价格带及物理/重复/大额/平衡面板标记。</li>
        <li><strong><code>dim_consumer</code></strong>（5,026 行）：对原始 ID 执行单向 SHA-256 截断脱敏（<code>C_&lt;12位&gt;</code>），按 <code>ROW_NUMBER()</code> 强制 1:1 唯一性。</li>
        <li><strong><code>dim_product</code></strong>（922,100 行）：按 ASIN 聚合，16,826 个存在跨行多类目冲突的 ASIN 按众数建立主类目并打标 <code>category_conflict_flag</code>；无 ASIN 行归入 <code>NO_ASIN</code> 不强配。</li>
        <li><strong><code>dim_date</code> / <code>dim_state</code></strong>：连续 1,826 天完整日历（含 Prime Day/BFCM/COVID 阶段标签）与全美州/区域维表。</li>
      </ul>
    </div>
    <div class="box warn">
      <h3 style="margin-top:0;">严格数据隐私与伦理边界</h3>
      <ul>
        <li><strong>敏感字段零加载</strong>：<code>sql/01_ods_dwd.sql</code> 在 ODS 读取阶段即显式跳过种族、族裔、性别、性取向、烟酒大麻使用、糖尿病/轮椅医疗状态及个人生活变故等敏感问卷列。</li>
        <li><strong>小样本聚合抑制</strong>：所有人口统计与州域展示严格执行 <code>n ≥ 30</code> 门槛，避免个体反推。</li>
        <li><strong>仓库与打包隔离</strong>：<code>.gitignore</code> 与作品集打包脚本强制排除 <code>data/raw/</code>、<code>*.duckdb</code> 与明细表，仅对外发布匿名聚合证据表（<code>evidence/</code>）。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>详见 docs/data_manifest.csv、docs/data_dictionary.csv 与 docs/schema.md</span><span>第 5 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 6: DATA QUALITY & RECONCILIATION ==================== -->
<section class="page" id="sec-qa">
  <div class="pg-hdr"><span class="sec-pill">03 数据质量与三方对账</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">质量门禁：185 万行 100% 闭环审计，DuckDB 与独立 Pandas 95 项对账零偏差</div>
  <div class="pg-lead">
    <strong>清洗治理原则</strong>：不盲目删除“完全相同行”（因无 Order ID，同日买两笔完全一致商品属合理现象），不为了图表美观删除真实大额家电消费；通过标记位透明披露不同清洗边界的敏感性影响。
  </div>
  <h3>1. 原始 1,850,717 行记录审计闭环（100% 行数归类可追溯）</h3>
  {qual_tbl}
  <h3>2. 核心口径敏感性对比（实物体、保守去重、大额截断与 5 年平衡面板）</h3>
  {scopes_tbl}
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">关键字段原始缺失率实测</h3>
      <ul>
        <li><code>Order Date</code> / <code>Survey ResponseID</code>：缺失 0.000%（完整）；</li>
        <li><code>Purchase Price Per Unit</code> / <code>Quantity</code>：缺失/非正占比 &lt; 0.03%，已隔离；</li>
        <li><code>Shipping Address State</code>：缺失 4.74% → 保留 <code>UNKNOWN</code>；</li>
        <li><code>Category</code>：缺失 5.06% → 保留 <code>UNKNOWN</code>，品类排名与赛道筛选显式区分已知品类；</li>
        <li><code>ASIN/ISBN</code>：缺失 &lt; 0.05% → 映射至 <code>NO_ASIN</code>。</li>
      </ul>
    </div>
    <div class="box" style="background:#F0FDF4; border-color:#BBF7D0;">
      <h3 style="margin-top:0; border-left-color:#15803D;">自动化完整性校验与独立对账结果</h3>
      <ul>
        <li><strong>SQL 星型模型内部门禁（17 项）</strong>：4 张维表主键唯一、0 孤儿外键、4 维全连接行数与金额零膨胀（diff=$0.00）、年/月/品类/州/价格带五维聚合闭环，<strong>17/17 PASS</strong>。</li>
        <li><strong>DuckDB vs 独立分块 Pandas 对账（95 项）</strong>：覆盖全局 5 指标、5 个年度、60 个月度与 Top 25 品类，最大绝对误差 <strong>$0.0000</strong>（远优于 $0.05 阈值），<strong>95/95 PASS</strong>。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>完整审计日志见 docs/data_quality_report.md 与 docs/qa_reconciliation.csv</span><span>第 6 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 7: NOMINAL VS REAL TREND ==================== -->
<section class="page" id="sec-trend">
  <div class="pg-hdr"><span class="sec-pill">04 宏观消费需求趋势</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">2022 年名义支出仅微降 3.5%，但扣除美国高通胀后实际购买力回落 10.7%</div>
  <div class="pg-lead">
    <strong>业务问题</strong>：2018–2022 年样本消费者支出经历了怎样的结构性跃迁？2021–2022 年美国高通胀是否掩盖了真实消费件数与频次的回调？
  </div>
  <div class="fig-wrap"><img src="{imgs['fig01']}" alt="Fig 1 Monthly Nominal vs Real Trend"></div>
  <h3>年度核心消费指标总表（名义美元 vs BLS CPI 2018-01 不变美元）</h3>
  {ann_tbl}
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">关键发现</h3>
      <ul>
        <li><strong>疫情跃迁</strong>：2020 年名义支出暴涨 <strong>+45.11%</strong>（$6.44M→$9.34M），2021 年继续增长 <strong>+19.08%</strong> 至峰值 $11.12M，月度历史最高峰出现在 2021 年 12 月（<strong>$1.14M</strong>）。</li>
        <li><strong>通胀剪刀差</strong>：2022 年 BLS CPI 均值由 109.32 飙升至 118.07（+8.0%），导致名义支出看似仅降 3.54%，实则 2018 不变美元支出大幅回落 <strong>-10.68%</strong>（件数同步下降 5.44%）。</li>
      </ul>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">商业决策启示与局限</h3>
      <ul>
        <li><strong>选品启示</strong>：美国线上消费已从“无差别普涨”转向“存量精选”，高溢价非刚需品抗通胀能力弱，实用型刚需收纳更具韧性。</li>
        <li><strong>口径局限</strong>：CPIAUCNS 为全美城市全篮子通胀指数，并非亚马逊专属价格指数，仅作购买力敏感性校准。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig01｜数据源：OE10_PURCHASES &amp; MACRO_BLS_CPI (observed_historical / derived)</span><span>第 7 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 8: BALANCED PANEL VS CENSUS ==================== -->
<section class="page" id="sec-macro">
  <div class="pg-hdr"><span class="sec-pill">05 样本构成与宏观对照</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">5 年平衡面板与 US Census 宏观电商趋势高度吻合，排除了样本扩充伪增长</div>
  <div class="pg-lead">
    <strong>业务问题</strong>：样本中 2018 年活跃买家 4,281 人，2022 年增至 4,868 人。前期高速增长是否仅仅由“新纳入样本的参与者”造成？样本趋势与全美宏观电商零售走势是否一致？
  </div>
  <div class="fig-wrap"><img src="{imgs['fig02']}" alt="Fig 2 Macro Census Comparison"></div>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">平衡面板（n = 3,962 固定买家）验证结论</h3>
      <ul>
        <li>在 5,026 名总买家中，有 <strong>3,962 人（78.8%）</strong>在 2018–2022 每一年均持续产生购买，贡献 2022 年总支出的 <strong>90.7%</strong>（$9.73M）。</li>
        <li>固定同批买家口径下，2020 年支出依然跃升 <strong>+39.71%</strong>、2021 年增长 <strong>+16.12%</strong>、2022 年回落 <strong>-3.93%</strong>，人均年支出由 2018 年 $1,358 抬升至 2021 年 $2,556，2022 年小幅回调至 $2,455。</li>
        <li><strong>结论</strong>：疫情驱动的线上消费迁移与 2022 年消费降温均系真实行为变化，而非样本构成漂移。</li>
      </ul>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">与美国商务部 ECOMNSA 宏观基准对比</h3>
      <ul>
        <li>将三者统一指数化（2018-Q1 = 100）：2020-Q2 疫情封锁期，样本指数与 US Census <code>ECOMNSA</code> 同步出现陡峭跳升，且 Q4 季节尖峰形态完全同频。</li>
        <li><strong>细微背离洞察</strong>：2022 年美国宏观电商名义总额仍在缓慢上行，而本亚马逊样本微降 3.5%，反映 2022 年线下零售重启及多渠道分流（如 Walmart/Target/DTC）对亚马逊单平台钱包份额的边际分流效应。</li>
        <li><strong>方法红线</strong>：宏观 <code>ECOMNSA</code> 仅用于趋势外部效度验证，严禁将样本支出除以 <code>ECOMNSA</code> 计算市占率。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig02｜数据源：OE10_PURCHASES &amp; MACRO_CENSUS_ECOMNSA (2018Q1–2022Q4)</span><span>第 8 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 9: LMDI + SEASONALITY + STATE ==================== -->
<section class="page" id="sec-lmdi">
  <div class="pg-hdr"><span class="sec-pill">06 增长分解、季节性与区域</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">LMDI 分解揭示 2022 回落源于购买频次收缩，且 7 月与 Q4 呈刚性跨年旺季</div>
  <div class="fig-wrap compact"><img src="{imgs['fig03']}" alt="Fig 3 LMDI Decomposition"></div>
  <div class="fig-wrap compact"><img src="{imgs['fig04']}" alt="Fig 4 Seasonality & States"></div>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">LMDI 精确恒等分解核心解读（误差 = $0.00）</h3>
      <ul>
        <li>基于 <code>S = U × (L/U) × (S/L)</code>：2019→2020 增量 +$2.90M 中，<strong>人均购买记录数 (L/U) 贡献 +$3.02M</strong>（完全抵消了居家刚需小件拉低行均支出 -$0.46M 的影响）。</li>
        <li>2021→2022 净减少 <strong>-$393,264</strong>：活跃买家微增贡献 +$13,470，通胀推升行均支出贡献 +$222,318，而<strong>人均频次由 96.23 降至 90.84 行拖累 -$629,053</strong>。</li>
      </ul>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">季节窗口与州域地理代表性</h3>
      <ul>
        <li><strong>双峰旺季</strong>：11–12 月总支出与人均季节指数均高达 125–145（BFCM + 圣诞），7 月 Prime Day 形成年中次峰；1–2 月为全年低谷，但适合家居收纳“新年整理”冷启动测款。</li>
        <li><strong>地理代表性</strong>：Top 12 州样本买家分布与全美 18+ 人口占比基本贴合（CA/TX/FL/NY 居前），未见极端单州失衡，但仍属志愿者抽样，不外推各州真实购买力。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig03, fig04｜说明：LMDI 反映算术贡献而非因果归因；州域展示均满足 n≥30</span><span>第 9 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 10: RFM & K-MEANS ==================== -->
<section class="page" id="sec-rfm">
  <div class="pg-hdr"><span class="sec-pill">07 消费者价值分层</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">核心 20.5% 高价值买家贡献 46.5% 支出，K-Means 聚类验证高集中度结构</div>
  <div class="pg-lead">
    <strong>口径规范</strong>：以 <code>2022-12-31</code> 为截点、过去 12 个月（2022 全年）为主观察窗；<code>R</code>=距最近购买日天数、<code>F</code>=活跃购买日数（避免同日多行重复计数）、<code>M</code>=窗口样本总支出；同步验证 6 个月与 24 个月窗口敏感性。
  </div>
  <div class="fig-wrap"><img src="{imgs['fig05']}" alt="Fig 5 RFM & K-Means"></div>
  <h3>2022 年 12 个月规则型 RFM 客群明细（n = 4,868 名活跃买家）</h3>
  {rfm_tbl}
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">K-Means 交叉验证与窗口敏感性</h3>
      <ul>
        <li>对 <code>log1p(R, F, M)</code> 标准化后评测 k=3..7，<strong>k=5 轮廓系数 0.3420、双随机种子 ARI=0.9983（高度稳定）</strong>，与规则型 RFM 调整兰德指数 ARI=0.4337，两者一致指向“头部约 20% 高频高额客群撑起近半支出”。</li>
        <li>窗口敏感性：6m（4,619 人，中位 $685）→ 12m（4,868 人，中位 $1,334）→ 24m（4,992 人，中位 $2,740），核心客群留存密度极高。</li>
      </ul>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">对跨境选品的直接业务启示</h3>
      <ul>
        <li><strong>重套装与复购场景</strong>：高频买家（中位 74 个活跃购买日/年）追求“一站式购齐 + 稳定品质”，多件装模块化收纳盒/收纳袋天然契合家庭持续整理需求。</li>
        <li><strong>防误读边界</strong>：<code>Low-Activity / Dormant-in-Sample</code> 仅表示样本内低频记录，不可等同于平台真实流失或已销户。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig05｜底表：evidence/mart_rfm_summary.csv, kmeans_eval.csv, mart_rfm_window_sensitivity.csv</span><span>第 10 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 11: COHORT RETENTION ==================== -->
<section class="page" id="sec-cohort">
  <div class="pg-hdr"><span class="sec-pill">08 队列留存观察</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">样本买家跨月再次出现率稳居 65%–85%，高频复购土壤支撑长尾品类冷启动</div>
  <div class="pg-lead">
    <strong>右删失严谨处理</strong>：以买家在样本中“首次观察到购买的月份”划分 Cohort（显式声明 ≠ 亚马逊首次注册/首购日期），追踪 M+0 至 M+12 后续月份的再次出现比例；凡超出 <code>2022-12</code> 截点的单元格显式置空（灰色 NA），杜绝右删失导致的伪断崖下跌。
  </div>
  <div class="fig-wrap tall"><img src="{imgs['fig06']}" alt="Fig 6 Cohort Retention Heatmap"></div>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">核心队列观察发现</h3>
      <ul>
        <li><strong>极强高频基座</strong>：2018-01 首批大队列（<strong>n=2,632</strong>）在 M+1 保持 <strong>76%</strong> 月度活跃出现率，M+11 达 84%、M+12 仍高达 <strong>79%</strong>（叠加年底旺季效应），说明样本主体为成熟的亚马逊高频家庭用户。</li>
        <li><strong>后续批次特征</strong>：2018-02（n=451）及之后首次观察到的队列，M+1 再次出现率普遍在 34%–61% 区间，且在 M+6 至 M+12 呈平稳或缓慢爬坡，印证美国消费者使用亚马逊习惯随年份加深。</li>
      </ul>
    </div>
    <div class="box warn">
      <h3 style="margin-top:0;">口径界定与选品意义</h3>
      <ul>
        <li><strong>指标正名</strong>：因无唯一订单号，本指标严格定义为“队列内后续月份至少出现 1 个购买日的买家占比”，而非商家级“真实订单复购率”。</li>
        <li><strong>选品应用</strong>：平台级高复购流量池意味着中小卖家无需依赖极低客单价消耗品换复购，而应聚焦 <strong>单次交易贡献利润 ≥ $5 的中客单实用套装</strong>，并利用家庭多房间扩展需求（卧室→衣柜→玄关→厨房）获取自然复购。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig06｜底表：evidence/mart_cohort_retention.csv (仅展示首批 n≥30 队列)</span><span>第 11 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 12: DEMOGRAPHICS & PRICE BANDS ==================== -->
<section class="page" id="sec-demo">
  <div class="pg-hdr"><span class="sec-pill">09 客群画像与价格带</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">高收入家庭人均消费显著领先，$10–$35 价格带承载最高频日常购买需求</div>
  <div class="pg-lead">
    <strong>隐私合规前提</strong>：仅使用业务相关的粗粒度家庭年收入、年龄区间与家庭人口规模（严格满足 <code>n ≥ 30</code>），彻底排除种族、医疗、政治等敏感变量；严禁用于个体歧视性定价，仅指导产品定位与套装价格带设计。
  </div>
  <div class="fig-wrap"><img src="{imgs['fig07']}" alt="Fig 7 Demographics & Price Bands"></div>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">收入分层消费梯度（均值为右偏，须同步看中位数）</h3>
      <ul>
        <li><strong>高收入家庭 ($100k+)</strong>：5 年人均累计支出均值与中位数均显著高于低收入组（&lt;$50k），呈现明显的购买频次与客单价双重溢价，是品质型家居收纳套装（$25–$35）的核心目标客群。</li>
        <li><strong>右偏特征提示</strong>：各收入档均值均明显高于中位数，反映存在高频家庭共用账号（如 3–4 人家庭共用同一 Prime 账号），因此在第 12 章实证回归中专门引入了活跃度控制变量。</li>
      </ul>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">价格带结构与 FBA 2026 费率甜蜜区</h3>
      <ul>
        <li><strong>$10–$35 为高频主战场</strong>：全站购买记录高度集中在 &lt;$10 与 $10–$35 区间，其中 $10–$35 既避开了 &lt;$10 超低价白牌的极致内卷，又无需消费者经历 &gt;$60 的长决策周期。</li>
        <li><strong>对接 2026 FBA 规则</strong>：Amazon 2026 年标准件履约费按 &lt;$10 / $10–$50 / &gt;$50 分档，$20–$35 多件套装精准落入标准费率带中上沿，能有效摊薄固定单件履约成本。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig07｜底表：evidence/mart_demographic_summary.csv &amp; mart_price_band_summary.csv</span><span>第 12 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 13: CATEGORY PARETO & 3-TRACK SELECTION ==================== -->
<section class="page" id="sec-track">
  <div class="pg-hdr"><span class="sec-pill">10 品类结构与赛道筛选</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">赛道优选：家居收纳以 68.3% 买家渗透率与 +150% 增速全面胜出三赛道初筛</div>
  <div class="pg-lead">
    <strong>方法论</strong>：先做全站已知品类 Pareto 集中度诊断，随后对预设三大低合规风险物理赛道（家居收纳、非电宠物用品、非电办公收纳）统一剔除 19 项儿童/食品/医疗/带电风险词后进行定量横向对比。
  </div>
  <div class="fig-wrap"><img src="{imgs['fig08']}" alt="Fig 8 Category Pareto & Track Selection"></div>
  <h3>三大低合规风险备选赛道定量对比表（2018–2022 历史样本实体商品）</h3>
  {track_tbl}
  <div class="cols-2">
    <div class="box" style="background:#F0FDF4; border-color:#BBF7D0;">
      <h3 style="margin-top:0; border-left-color:#15803D;">锁定“家居收纳”为主赛道的四大实证理由</h3>
      <ul>
        <li><strong>规模与渗透率双第一</strong>：支出 $563,770（领先宠物 +26%、办公 54 倍），覆盖 3,433 名买家（渗透率 68.3%），需求普适性强。</li>
        <li><strong>价格带与成长性最优</strong>：加权 ASP $22.54、72.54% 记录落入 $10–$50 核心价格带，且 2019→2022 增幅高达 <strong>+150.03%</strong>。</li>
      </ul>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">为何不优先非电宠物与非电办公收纳？</h3>
      <ul>
        <li><strong>非电宠物用品</strong>：虽买家覆盖尚可（54.3%），但中位单价仅 $12.99，低价带（&lt;$10）占比超 40%，在 2026 FBA 费率下极易被履约费吞噬毛利。</li>
        <li><strong>非电办公收纳</strong>：有效样本仅 683 行、435 名买家、中位价 $10.99，需求盘子偏小且受居家办公退潮影响。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig08｜底表：evidence/mart_category_summary.csv &amp; mart_track_comparison.csv</span><span>第 13 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 14: HOME STORAGE DEEP DIVE & MARKET GAP ==================== -->
<section class="page" id="sec-sub">
  <div class="pg-hdr"><span class="sec-pill">11 细分方向拆解与核验边界</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">家居收纳拆解为 5 个可落地候选方向，Top-10 ASIN 集中度均低于 10% 利于切入</div>
  <div class="pg-lead">
    <strong>细分子场景构建</strong>：在家居收纳赛道 22,849 条实体记录中，按官方类目与标题关键词规则划分出 5 个高可采购性的具体商品方向（均远超最低样本门槛：买家数 ≥ 40、购买行 ≥ 60），并计算各自的历史价格分位数与 ASIN 集中度。
  </div>
  <h3>家居收纳 5 个候选细分方向历史需求证据矩阵（observed_historical）</h3>
  {cand_tbl}
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">细分结构关键洞察</h3>
      <ul>
        <li><strong>极度分散的长尾格局</strong>：5 个方向内 Top-10 ASIN 支出占比仅 <strong>4.80%–9.40%</strong>（仅代表样本内购买分布，非平台市占率），说明家居收纳非强品牌垄断品类，消费者更看重尺寸匹配、外观质感与套装性价比。</li>
        <li><strong>多件套装定价锚点清晰</strong>：C3（抽屉收纳盒）与 C4（衣架）的 P75 价格分别为 <strong>$29.99</strong> 与 <strong>$27.49</strong>，C1（收纳袋）P75 为 <strong>$22.99</strong>（大容量 6 件装可锚定 $27.99），为第 15 章多件套装单品经济测算提供了真实历史支付意愿依据。</li>
        <li><strong>C2 挂钩的套装升级逻辑</strong>：历史单件挂钩中位价仅 $9.99，直接单卖会被 $3.85+ FBA 费击穿毛利，必须组合为高承重不锈钢 2 件/多件套装（$21.99）实现盈利。</li>
      </ul>
    </div>
    <div class="box warn">
      <h3 style="margin-top:0;">当前竞争快照与评论 NLP 缺口透明披露</h3>
      <ul>
        <li><strong>当前竞品快照（PENDING）</strong>：本机未连接授权 Amazon Seller API / Keepa / SellerSprite 商用导出；遵守反爬与合规底线，未抓取实时搜索结果，亦未编造当前 BSR、评分数或近月销量标签。</li>
        <li><strong>评论文本 NLP（PENDING）</strong>：公开语料 <code>McAuley-Lab/Amazon-Reviews-2023</code> 在当前网络直连出现 SSL 握手中断。依据“无评论不编造用户痛点”原则，未虚构差评词云或情感占比。</li>
        <li><strong>补齐工具已交付</strong>：已输出标准 24 列抽样表 <code>docs/market_snapshot_template.csv</code> 与 <code>docs/market_verification_checklist.md</code>，指导试销前完成 50–150 个真实 ASIN 现场抽样核验。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>底表：evidence/candidate_screening.csv｜缺口工具：docs/market_verification_checklist.md</span><span>第 14 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 15: STATISTICAL INFERENCE ==================== -->
<section class="page" id="sec-ols">
  <div class="pg-hdr"><span class="sec-pill">12 实证统计推断</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">聚类稳健回归证实：家居收纳在后疫情期保持结构韧性，高收入客群渗透优势显著</div>
  <div class="pg-lead">
    <strong>统计方法严谨性</strong>：针对单用户跨期重复观测的非独立性，构建 <strong>79,472 个买家-季度面板观测（4,950 个消费者聚类）</strong>，对偏态且含零支出（零占比 83.18%）的季度家居收纳支出取 <code>log1p(S)</code> 拟合用户聚类稳健标准误 OLS（最大 VIF=1.352，无共线性），并辅以 Kruskal-Wallis / Mann-Whitney U 及 <strong>Benjamini-Hochberg FDR</strong> 多重检验校正。
  </div>
  <div class="fig-wrap"><img src="{imgs['fig09']}" alt="Fig 9 Statistical & ML Validation"></div>
  <h3>非参数分组检验核心结果（2022 活跃买家截面，全部经 BH-FDR 多重检验校正）</h3>
  {html_table(
      ["检验编号", "检验内容（2022 家居收纳）", "方法", "样本 n", "效应量", "95% Bootstrap CI", "FDR p值", "结论"],
      [
          [
              r["test_id"],
              {
                  "KW_INCOME_SPEND_2022": "三收入档位支出整体分布差异",
                  "PROP_High_vs_Low_Income_2022": "高($100k+) vs 低(<$50k) 购买参与率差",
                  "MWU_High_vs_Low_Income_SPEND_2022": "高 vs 低收入支出秩分布差异",
                  "PROP_High_vs_Mid_Income_2022": "高($100k+) vs 中($50k-$99k) 参与率差",
                  "MWU_High_vs_Mid_Income_SPEND_2022": "高 vs 中收入支出秩分布差异",
                  "PROP_Mid_vs_Low_Income_2022": "中($50k-$99k) vs 低(<$50k) 参与率差",
              }.get(r["test_id"], r["test_id"]),
              r["method"], f"{int(r['sample_n']):,}",
              f"{r['effect_size']} ({r['effect_size_metric']})",
              "—" if pd.isna(r["ci95_low"]) else f"[{r['ci95_low']:.2f}, {r['ci95_high']:.2f}]",
              "&lt;1e-4" if r["p_value_bh_fdr"] < 1e-4 else f"{r['p_value_bh_fdr']:.4f}",
              '<span class="tag-pass">显著</span>' if r["significant_fdr_05"] else "不显著",
          ]
          for _, r in st.head(6).iterrows()
      ],
      {3},
  )}
  <div class="box">
    <strong>核心实证解读与非因果声明</strong>：① 2022 年高收入组（$100k+）家居收纳参与率达 53.0%，显著高于低收入组（34.5%）<strong>+18.45 pp</strong>（95% CI: 15.00–21.77 pp）；② 在控制季度总活跃度后，后疫情期系数（<strong>+0.140, z=12.15, p&lt;1e-33</strong>）高于疫情激增期（+0.070），证实家居收纳并非一次性疫情脉冲品；③ Q4 系数为 <strong>-0.042（p=2.3e-5）</strong>，表明在控制大促总频次后，家居收纳在 Q1–Q3 的钱包份额反而高于 Q4 礼品季——适合全年平稳推广，避免扎堆 Q4 高 CPC 血拼。<em>局限：观测数据回归仅反映统计关联，不可作因果推断。</em>
  </div>
  <div class="pg-ftr"><span>图表：fig09｜底表：evidence/clustered_ols_regression.csv &amp; statistical_tests.csv</span><span>第 15 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 16: ML PREDICTION & DEMAND BACKTEST ==================== -->
<section class="page" id="sec-ml">
  <div class="pg-hdr"><span class="sec-pill">13 无泄漏预测与滚动回测</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">严格防泄漏建模：简约 Logistic 回归稳健跑赢基线，历史回测揭示子赛道高噪声特征</div>
  <div class="pg-lead">
    <strong>零泄漏工程设计</strong>：所有特征仅来自历史 12 个月快照，缺失插补/编码/标准化严格只在训练集拟合；时间轴顺序切分 <code>Train (2022Q1截点) → Val (2022Q2截点，用于阈值选择) → Test (2022Q3截点预测2022Q4)</code>，并增设 <code>GroupShuffleSplit</code> 未见用户组外推测试。
  </div>
  <h3>1. 未来 90 天样本内观察购买预测评估（对照基线、校准度与未见用户泛化）</h3>
  {ml_tbl}
  <h3>2. 2022 年 12 个月滚动时间需求回测（严格限于 2018–2022 样本内，不外推 2026）</h3>
  {bt_tbl}
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">分类预测模型取舍与业务解读</h3>
      <ul>
        <li><strong>拒绝无意义复杂化</strong>：L2 Logistic 回归在时间测试集取得 <strong>ROC-AUC=0.8801、PR-AUC=0.9816</strong>，概率校准误差 Brier Score 从 Naive 基线的 0.6847 骤降至 <strong>0.0682</strong>；非线性 HistGBDT（ROC-AUC=0.8796）未带来显著增益，按奥卡姆剃刀原则优选 Logistic 回归。</li>
        <li><strong>未见用户稳健性</strong>：在完全隔离用户的 <code>GroupShuffleSplit</code> 测试集上，Logistic 保持 ROC-AUC=0.8945、F1=0.9524，无记忆用户 ID 过拟合。</li>
        <li><strong>标签界定</strong>：正例占比 ~90% 源于样本本身高粘性；预测标签为“样本内观察购买”，不可称“真实流失预警”。</li>
      </ul>
    </div>
    <div class="box warn">
      <h3 style="margin-top:0;">时间序列回测的诚实发现</h3>
      <ul>
        <li><strong>宏观总支出可预测性佳</strong>：全样本月度总支出上，Holt-Winters 加法 ETS（<strong>WAPE=9.20%</strong>，80% 预测区间覆盖 83.3%）显著优于季节性 Naive 基线（WAPE=12.52%）。</li>
        <li><strong>细分赛道复杂模型反被基线击败</strong>：在家居收纳单一细分月度序列上，受样本波动与促销脉冲影响，季节性 Naive（<strong>WAPE=12.35%</strong>）反而优于 ETS（WAPE=14.80%，区间覆盖仅 41.7%）。</li>
        <li><strong>经营启示</strong>：新品试销备货切忌迷信单点历史外推模型，必须依赖小批量 MOQ + 动态安全库存应对真实需求波动。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>底表：evidence/repeat_purchase_prediction.csv &amp; demand_backtest.csv</span><span>第 16 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 17: STAGE-1 SCREENING & SENSITIVITY ==================== -->
<section class="page" id="sec-score">
  <div class="pg-hdr"><span class="sec-pill">14 选品评分与权重稳健性</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">第一阶段选品排名在等权与 ±20% 权重扰动下 100% 稳健，C3/C4/C2 居历史前三</div>
  <div class="pg-lead">
    <strong>分阶段打分纪律</strong>：第一阶段仅依据历史真实需求（规模 35%、买家覆盖 25%、21–22 增速 20%、月度稳定性 20%）计算可追溯初筛分；因第二阶段实时竞品与评论尚未获授权，绝不静默重分配权重或用 0 冒充未知，待核验后方生成最终总分。
  </div>
  <div class="fig-wrap"><img src="{imgs['fig10']}" alt="Fig 10 Screening & Weight Perturbation"></div>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">10 组权重情景稳健性验证结果</h3>
      <ul>
        <li>测试涵盖：基准权重（35/25/20/20）、等权（25/25/25/25）及 4 个维度分别 ±20% 相对扰动后重归一化共 <strong>10 组情景</strong>。</li>
        <li><strong>零名次翻转</strong>：所有 5 个候选在 10 组情景中名次完全锁定：<strong>#1 C3（80.0 分）&gt; #2 C4（68.8 分）&gt; #3 C2（48.1 分）&gt; #4 C1（36.9 分）&gt; #5 C5（10.5 分）</strong>，证明初筛梯队不是人为调权重凑出来的脆弱结果。</li>
      </ul>
    </div>
    <div class="box warn">
      <h3 style="margin-top:0;">为什么“历史第 2 名 C4”不能直接进入首批次试销？</h3>
      <ul>
        <li>第一阶段只衡量<strong>需求侧吸引力</strong>（C4 衣架需求大且最稳，月度 CV 仅 0.432）。</li>
        <li>但跨境电商选品的核心陷阱恰恰在于<strong>“只看需求不看单位经济”</strong>——下一章财务模型将展示，C4 的 3 lb 体积重量如何被 2026 FBA 履约费与头程海运击穿利润红线，而历史第 4 的 C1 凭借布艺可折叠零抛重优势实现反超！</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig10｜底表：evidence/candidate_screening.csv &amp; candidate_weight_perturbation.csv</span><span>第 17 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 18: UNIT ECONOMICS & SCENARIOS ==================== -->
<section class="page" id="sec-ue">
  <div class="pg-hdr"><span class="sec-pill">15 单品单位经济与三情景</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">财务筛选：P75 多件套装使 C3/C1/C2 过 18% 红线，C4/C5 遭抛重拦截</div>
  <div class="pg-lead">
    <strong>财务口径（assumption）</strong>：基准 FX=6.66 CNY/USD（FRED 2026-11）、关税 25%、佣金 15%（$0.30 保底，退货留 20% 管理费）、FBA 费含 3.5% 燃油附加、TACOS 单一口径防双算、固定月费 $259.99（专业月租 $39.99 + 运营 $220）。<em>全部公式已在原生 Excel 16.0 COM 实测对账，偏差 $0.00000。</em>
  </div>
  <div class="fig-wrap"><img src="{imgs['fig11']}" alt="Fig 11 Unit Economics & 3 Scenarios"></div>
  <h3>5 个候选基准情景单件经济与硬门槛核查总表（美元/件；情景假设，非真实利润）</h3>
  {econ_tbl}
  <div class="box">
    <strong>核心金融与运营洞察</strong>：① <strong>多件套装的杠杆效应</strong>：若按历史单件中位价 $10–$18 销售，FBA 履约费占比高达 30%–40% 导致全线难盈利；升级为 P75 价格带嵌套/折叠套装（$21.99–$29.99）后，单件 FBA 占比降至 18%–19%，C3（贡献 $5.14 / 18.2%）、C1（$5.49 / 20.8%）、C2（$5.47 / 26.0%）月度仅需 <strong>48–51 件</strong>即可盈亏平衡；② <strong>悲观情景抗压测试</strong>（售价 -6%、采购 +8%、海运 +15%、TACOS +3pp、汇率 6.45）：C2（+$293/月）、C1（+$86/月）、C3（+$9/月）仍守住盈亏平衡线以上，而 C4（-$515）与 C5（-$699）大幅亏损，清晰验证了硬门槛过滤价值。
  </div>
  <div class="pg-ftr"><span>图表：fig11｜模型：models/Amazon_US_Product_Selection_Model.xlsx（标记：observed_snapshot / assumption）</span><span>第 18 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 19: WORKING CAPITAL & 2D SENSITIVITY ==================== -->
<section class="page" id="sec-wc">
  <div class="pg-hdr"><span class="sec-pill">16 营运资金峰值与敏感性</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">资金与抗压：C3/C1/C2 峰值仅 $3K–$3.9K，定价与广告为利润核心杠杆</div>
  <div class="pg-lead">
    <strong>现金流建模逻辑</strong>：模拟跨境首单完整资金占用链条——第 1 周支付 30% 供应商定金、第 4 周付清 70% 尾款及海运头程关税、第 8 周 FBA 上架开售、考虑亚马逊 14 天回款账期于第 10 周收到首笔回款、第 11 周支付第二批 50% MOQ 补货定金。
  </div>
  <div class="fig-wrap"><img src="{imgs['fig12']}" alt="Fig 12 13-Week Cash Flow & Sensitivity"></div>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">13 周营运资金峰值与组合预算测算</h3>
      <ul>
        <li><strong>峰值出现在第 9 周（首笔回款前夜）</strong>：单品峰值需求依次为 C2 <strong>$2,998</strong>（MOQ 500）、C1 <strong>$3,422</strong>（MOQ 400）、C3 <strong>$3,885</strong>（MOQ 400），单品均远低于 $12,000 红线。</li>
        <li><strong>三品组合试销可行性</strong>：即便同步启动 C3 + C1 + C2 三个 Tier 1 候选（总计 1,300 套首单库存），合并最大资金占用约为 <strong>$10,305</strong>，仍留出 ~$1,695 应急现金缓冲，符合中小卖家稳健风控纪律。</li>
      </ul>
    </div>
    <div class="box">
      <h3 style="margin-top:0;">C3 二维敏感性与盈亏临界红线</h3>
      <ul>
        <li><strong>售价弹性远高于采购价</strong>：在基准采购 ¥27 下，售价每降 $2（$29.99→$27.99）单件贡献骤降 ~$1.31；若价格跌破 $25.99 且采购涨至 ¥33，单件贡献收窄至不足 $1.40。</li>
        <li><strong>汇率与广告安全垫</strong>：C3 基准最大广告容忍上限 <strong>Max TACOS = 31.2%</strong>（基准 14%，缓冲 17.2 pp）；人民币若升值至 6.20 且 TACOS 飙升至 22%，单件贡献仍保持正值（~$2.3），抗压结构健康。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>图表：fig12｜底表：evidence/economics_cashflow_13w.csv &amp; economics_sensitivity.csv</span><span>第 19 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 20: PILOT LAUNCH DESIGN & RISK GATES ==================== -->
<section class="page" id="sec-pilot">
  <div class="pg-hdr"><span class="sec-pill">17 小批量试销方案与风控门禁</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">落地路线：采用“现场核验 → 双 SKU 小批试销 → 60 天止损/补货”三阶段风控闭环</div>
  <div class="pg-lead">
    <strong>执行原则</strong>：实际转化率（CVR）、ACOS、TACOS 与退货率仅能由未来卖家后台实测。以下试销方案明确定义进入前核验门槛、上线期监测 KPI 及量化止损/补货触发条件，绝不把假设目标写作项目已完成业绩。
  </div>
  <h3>Tier 1 优先候选试销规格与差异化假设设计（待竞品/评论核验确认）</h3>
  {html_table(
      ["候选", "试销首发规格建议", "目标价格带", "核心差异化假设（待评论验证）", "首单 MOQ / 资金上限", "试销前必做合规与费用核验"],
      [
          ["C3 抽屉收纳盒", "6 件多尺寸可叠放嵌套装（加厚透明 PET + 硅胶防滑垫）", "$28.99–$31.99", "解决单盒易滑动、尺寸不兼容美式标准抽屉痛点；嵌套装箱降海运抛重", "400 套 / ≤$4,200", "实测装箱体积重、Amazon Revenue Calculator 锁 FBA 档、3924.90 HTS 复核"],
          ["C2 门后挂钩", "2 件装 304 不锈钢哑光黑（附静音海绵垫适配 1.38–1.75 英寸美式门）", "$19.99–$22.99", "避免烤漆铁架刮门、晃动异响及美式厚门卡不进的高退货痛点", "500 套 / ≤$3,300", "核查美式住宅标准门厚、承重跌落测试、8302.50 HTS 复核"],
          ["C1 可折叠收纳袋", "6 件装 90L 加厚无纺布/牛津布（双金属拉链 + 加宽加固提手）", "$26.99–$29.99", "针对平价袋提手易撕裂、拉链卡顿与透明视窗易破损进行工艺加固", "400 套 / ≤$3,700", "拉链万次拉合与提手 15kg 承重抽检、6307.90/4202.92 HTS 复核"],
      ],
  )}
  <h3>上线后 60 天试销监测门禁（进入 / 观察 / 止损退出量化触发规则）</h3>
  {html_table(
      ["决策动作", "观察窗口", "核心后台实测判定条件（任一触发或组合判定）", "具体执行操作"],
      [
          ["放量补货 (Scale)", "上线第 30–60 天", "日均自然+广告单 ≥ 8 件（月销 ≥ 240）、真实 TACOS ≤ 16%、退货率 ≤ 7%、评分 ≥ 4.3★、实测单件贡献率 ≥ 18%", "触发 Batch 2 海运补货（600–800 套），拓展颜色/尺寸变体"],
          ["优化观察 (Optimize)", "上线第 15–45 天", "日均单 4–7 件，或 TACOS 16%–22%，或退货率 7%–10% 但可定位为 Listing 描述/尺寸误解", "优化主图尺寸标注、否定低效广撒网词、小幅微调价格带（±$1–$2）测试弹性"],
          ["果断止损 (Stop / Liquidate)", "上线第 30–60 天", "真实单件贡献连续 2 周 ≤ $0、或 TACOS 持续 &gt; 28%、或质量原因退货率 &gt; 12%、或评分跌破 3.8★", "立即停止补货与大额 PPC 投放，通过站内 Coupon / Outlet 清仓回收现金流，单 SKU 最大亏损锁死在首单投入的 25% 以内"],
      ],
  )}
  <div class="pg-ftr"><span>试销核验工具：docs/market_snapshot_template.csv &amp; docs/market_verification_checklist.md</span><span>第 20 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 21: TECHNICAL IMPLEMENTATION & VERIFICATION ==================== -->
<section class="page" id="sec-tech">
  <div class="pg-hdr"><span class="sec-pill">18 技术架构与实测验收</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">全链路工程交付：可一键复现的 SQL 数仓、原生 Excel 16.0 校验与离线交互看板</div>
  <div class="cols-2">
    <div>
      <h3>1. 核心 SQL 实现片段（DuckDB 窗口函数 + 右删失 Cohort）</h3>
      <pre>-- Cohort Retention with Explicit Right-Censoring Mask
WITH first_m AS (
  SELECT consumer_key, MIN(DATE_TRUNC('month', order_date)) AS cohort_month
  FROM fact_purchase_line GROUP BY 1
)
SELECT STRFTIME(cs.cohort_month,'%Y-%m') AS cohort_month,
  o.month_offset,
  CASE WHEN cs.cohort_month + (o.month_offset * INTERVAL 1 MONTH)
            &gt; DATE '2022-12-01' THEN NULL
       ELSE ROUND(COALESCE(a.retained_buyers,0)*100.0
                  / NULLIF(cs.cohort_buyers,0), 2)
  END AS retention_rate_pct
FROM cohort_sizes cs CROSS JOIN generate_series(0,12) o(month_offset)
LEFT JOIN activity a USING (cohort_month, month_offset)
WHERE cs.cohort_buyers &gt;= 30;</pre>
      <h3>2. 原生 Microsoft Excel 16.0 COM 实测验收</h3>
      <div class="box" style="background:#F0FDF4; border-color:#BBF7D0;">
        <ul>
          <li><strong>工作簿规模</strong>：10 张规范工作表、<strong>{xl_audit['formula_count']} 条动态公式</strong>、<strong>0 条公式错误</strong>（扫描全部单元格无 <code>#REF!/#DIV/0!/#VALUE!/#NAME?/#N/A</code>）。</li>
          <li><strong>5 项输入联动实测全通过</strong>：在 Excel 16.0 内存中依次修改 FX（6.66→7.00）、C1 售价、采购 CNY、TACOS 与 MOQ，下游单件贡献与资金峰值全部即时联动更新。</li>
          <li><strong>15 组情景与 Python 对账</strong>：单件贡献与月经营利润最大偏差均为 <strong>$0.0000</strong>。</li>
        </ul>
      </div>
    </div>
    <div>
      <h3>3. 离线 5 页交互 HTML 看板 &amp; Power BI 套件</h3>
      <div class="box">
        <ul>
          <li><strong>离线交互 HTML（<code>dashboard/html/index.html</code>）</strong>：本地打包 <code>plotly.min.js</code>（零外网 CDN），支持中英文切换、期间与 CPI 实际值切换、4 维选品权重滑块与 5 参数实时单品 What-If 模拟器。已通过无头 Chrome 桌面宽屏（1440px）与移动窄屏（430px）渲染实测。</li>
          <li><strong>Power BI 导入套件（<code>dashboard/powerbi/</code>）</strong>：因本机未安装 Power BI Desktop，遵循不伪造 PBIX 原则，完整交付 18 张匿名聚合 CSV 集市、参数化 Power Query M 脚本、14 项安全除法 DAX 度量库及星型模型装配说明。</li>
        </ul>
      </div>
      <h3>4. 统一命令行一键复现入口</h3>
      <pre># Windows PowerShell 一键从原始数据重跑全流程
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/run_all.py --stage all
.\.venv\Scripts\python.exe -m pytest -q</pre>
      <div class="box warn">
        <strong>仓库发布状态</strong>：本地 Git 仓库已完成分阶段提交与安全审计（<code>.gitignore</code> 严禁提交原始 CSV 与明细库）；公开 GitHub 远端地址待作者最终审阅授权后再行推送（当前不伪造外部 URL）。
      </div>
    </div>
  </div>
  <div class="pg-ftr"><span>自动化验收日志：logs/excel_com_audit.json, logs/progress.md, tests/</span><span>第 21 页 / 共 22 页</span></div>
</section>

<!-- ==================== PAGE 22: LIMITATIONS, REFERENCES & REVIEW ==================== -->
<section class="page" id="sec-limit">
  <div class="pg-hdr"><span class="sec-pill">19 局限、来源与复核声明</span><span>亚马逊美国站消费需求分析与跨境电商选品决策</span></div>
  <div class="pg-title">研究局限、第三方许可致谢与作者求职复核指引</div>
  <h3>一、项目核心局限与严谨边界（面试主动说明加分项）</h3>
  <ul>
    <li><strong>历史时间窗滞后性</strong>：核心消费交易覆盖 2018–2022 年，无法直接代表 2026 年亚马逊美国站实时竞争格局与站内广告竞价水平；历史筛选结果仅作候选方向初筛，试销前须按核验清单完成当前快照抽样。</li>
    <li><strong>志愿者抽样代表性</strong>：Open E-commerce 1.0 为自愿参与的美国消费者样本（N=5,027），未经人口加权不可外推为全美总体或亚马逊平台总 GMV；部分买家共用家庭账号导致支出右偏。</li>
    <li><strong>缺失订单号与交易净额细节</strong>：原始数据不含唯一 <code>Order ID</code>、实际退货记录、优惠折扣、州销售税及运费拆分，故所有金额口径严格界定为“按单价×数量计算的样本商品支出”。</li>
    <li><strong>评论与竞品数据缺口</strong>：受限于未获取授权卖家 API 及网络直连 Hugging Face 握手受阻，未执行评论 NLP 差评归因与实时 BSR 排名评分，已在全部交付物中诚实标注 <code>PENDING</code>。</li>
    <li><strong>财务与税率情景假设</strong>：单品采购、海运、TACOS、退货率及 25% 关税均为透明情景参数；月度经营利润未扣减企业所得税、国内人工及总部管理费用，不等于公司净利润。</li>
    <li><strong>BI 软件环境限制</strong>：本机未安装 Power BI Desktop 与 MySQL 8 Server，分别通过 5 页离线交互 HTML + Power BI 完整导入套件、DuckDB 引擎 + MySQL 8 适配脚本实现高保真替代。</li>
  </ul>
  <div class="cols-2">
    <div class="box">
      <h3 style="margin-top:0;">二、核心数据与行业参考来源</h3>
      <ul>
        <li>Berke, A. et al. (2024). <em>Open e-commerce 1.0</em>. Scientific Data 11, 491. <a href="https://doi.org/10.1038/s41597-024-03329-6">DOI: 10.1038/s41597-024-03329-6</a> (CC BY 4.0)</li>
        <li>Harvard Dataverse V1 Dataset: <a href="https://doi.org/10.7910/DVN/YGLYDY">DOI: 10.7910/DVN/YGLYDY</a> (CC0 1.0)</li>
        <li>U.S. Census Bureau (<code>ECOMNSA</code>, <code>SCPRC-EST2022-18+POP</code>) &amp; BLS (<code>CPIAUCNS</code>), Public Domain via <code>aberke/amazon-study</code> (MIT).</li>
        <li>Amazon US Selling Fees &amp; FBA 2026 Pricing: <a href="https://sell.amazon.com/pricing">sell.amazon.com/pricing</a></li>
        <li>FRED <code>DEXCHUS</code> Spot Exchange Rate: <a href="https://fred.stlouisfed.org/series/DEXCHUS">fred.stlouisfed.org/series/DEXCHUS</a></li>
        <li>开源架构参考（零代码复制，许可核验见 <code>THIRD_PARTY_NOTICES.md</code>）：<code>aberke/amazon-study</code> (MIT)、<code>kongzikun/Amazon-Consumer-Behavior-Analysis</code> (MIT) 等 6 个仓库。</li>
      </ul>
    </div>
    <div class="box warn">
      <h3 style="margin-top:0;">三、AI 辅助披露与作者面试前复核动作</h3>
      <p>本项目由作者陈凯迪主导业务命题、口径边界审查与求职展示规划，工程代码、统计脚本、动态 Excel、交互看板及报告排版在 AI 编程助手协作下完成，所有数字与测试均在本机真实运行核验。</p>
      <p><strong>建议面试前亲自完成 3 项验证</strong>（详见 <code>docs/author_review_checklist.md</code>）：</p>
      <ul>
        <li>在 DuckDB 中运行 <code>sql/03_qa_checks.sql</code> 并口述如何防止 1:N 关联金额膨胀；</li>
        <li>打开 Excel 修改汇率（6.66→6.20）与 TACOS（14%→22%），现场解释 C3 安全垫变化；</li>
        <li>打开离线看板切换名义/CPI 实际美元口径，解释 2022 年 -3.5% vs -10.7% 的通胀剪刀差。</li>
      </ul>
    </div>
  </div>
  <div class="pg-ftr"><span>完整作品包：dist/Amazon-US-Consumer-Analytics-Portfolio.zip｜本地源码路径详见 README.md</span><span>第 22 页 / 共 22 页</span></div>
</section>

</body>
</html>
"""

    html_path = reports_dir / "Amazon_US_Consumer_Analytics.html"
    pdf_path = reports_dir / "Amazon_US_Consumer_Analytics.pdf"
    html_path.write_text(html, encoding="utf-8")

    # Print to PDF via Headless Chrome / Edge
    browser = _find_browser()
    file_url = html_path.resolve().as_uri()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        file_url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if res.returncode != 0 or not pdf_path.exists():
        raise RuntimeError(f"PDF print failed (rc={res.returncode}): {res.stderr}")

    # Inspect PDF with PyMuPDF (page count, fonts, clickable links) & render every page to PNG
    doc = fitz.open(str(pdf_path))
    page_count = len(doc)
    fonts_set: set[str] = set()
    link_count = 0
    for old_png in pages_dir.glob("page_*.png"):
        old_png.unlink()
    for i, page in enumerate(doc):
        for f in page.get_fonts():
            if len(f) >= 4 and f[3]:
                fonts_set.add(str(f[3]))
        link_count += len(page.get_links())
        pix = page.get_pixmap(dpi=130)
        pix.save(str(pages_dir / f"page_{i+1:02d}.png"))
    doc.close()

    qa = {
        "pdf_path": "reports/Amazon_US_Consumer_Analytics.pdf",
        "html_source": "reports/Amazon_US_Consumer_Analytics.html",
        "page_count": page_count,
        "within_25_page_limit": page_count <= 25,
        "embedded_fonts": sorted(fonts_set),
        "clickable_links": link_count,
        "pdf_bytes": pdf_path.stat().st_size,
        "rendered_pages_png": page_count,
        "claims_mapped": len(claims_df),
    }
    (resolve_path(cfg, "docs_dir") / "pdf_qa_audit.json").write_text(json.dumps(qa, indent=2, ensure_ascii=False), encoding="utf-8")

    write_run_manifest(
        cfg,
        stage="p7_pdf_report",
        status="PASS" if page_count <= 25 else "WARN",
        started_at=started,
        metrics=qa,
        outputs=[
            "reports/Amazon_US_Consumer_Analytics.pdf",
            "reports/Amazon_US_Consumer_Analytics.html",
            "docs/claim_evidence_map.csv",
            "docs/pdf_qa_audit.json",
        ],
    )
    return pdf_path, html_path, qa
