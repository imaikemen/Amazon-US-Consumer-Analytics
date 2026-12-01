"""McKinsey-style 300 DPI Consulting Exhibits (Official Palette + 13 Diverse High-Impact Chart Types)."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

from src.config import resolve_path, write_run_manifest


# Official McKinsey Palette from user reference (05.webp)
MCK_INK = "#051c2c"       # Deep Midnight Ink
MCK_BLUE = "#153ded"      # McKinsey Electric Blue
MCK_CYAN = "#00a8ed"      # Vivid Cyan Blue
MCK_SKY = "#3abcf0"       # Sky Blue
MCK_NAVY = "#2d4f9f"      # Royal Navy
MCK_SLATE = "#6395a5"     # Slate Teal
MCK_ORANGE = "#ee884c"    # Warm Accent Orange
MCK_GRAY = "#94a3b8"      # Muted Neutral Gray
MCK_LIGHT = "#e2e8f0"     # Hairline Gray
MCK_BAND = "#e0f2fe"      # Soft Blue Highlight Band
MCK_TEXT = "#1e293b"


def _init_mckinsey_style() -> None:
    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "text.parse_math": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#cbd5e1",
            "axes.linewidth": 0.7,
            "grid.color": "#e2e8f0",
            "grid.linestyle": "-",
            "grid.linewidth": 0.55,
            "axes.titlesize": 11.2,
            "axes.titleweight": "bold",
            "axes.titlecolor": MCK_INK,
            "axes.labelsize": 9.0,
            "axes.labelcolor": "#334155",
            "xtick.labelsize": 8.2,
            "ytick.labelsize": 8.2,
            "xtick.color": "#475569",
            "ytick.color": "#475569",
            "legend.fontsize": 8.2,
            "legend.frameon": False,
        }
    )


def _mck_header(fig: plt.Figure, exhibit_no: str, title: str, subtitle: str) -> None:
    fig.text(0.015, 0.975, exhibit_no, fontsize=8.5, fontweight="bold", color=MCK_BLUE, va="top")
    fig.text(0.015, 0.942, title, fontsize=12.5, fontweight="bold", color=MCK_INK, va="top")
    fig.text(0.015, 0.896, subtitle, fontsize=8.5, color="#64748b", va="top")


def _mck_footer(fig: plt.Figure, source_text: str) -> None:
    fig.text(0.015, 0.012, source_text, fontsize=7.3, color="#64748b", ha="left", va="bottom")


def _clean_axes(ax: plt.Axes, grid_axis: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#cbd5e1")
    ax.spines["bottom"].set_color("#94a3b8")
    if grid_axis:
        ax.grid(True, axis=grid_axis, zorder=0)
        ax.set_axisbelow(True)
    else:
        ax.grid(False)


def _save(fig: plt.Figure, path: Path) -> str:
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white", pad_inches=0.14)
    plt.close(fig)
    return path.name


def generate_all_charts(cfg: dict[str, Any]) -> list[str]:
    started = dt.datetime.now(dt.timezone.utc)
    _init_mckinsey_style()
    ev = resolve_path(cfg, "evidence_dir")
    out_dir = resolve_path(cfg, "charts_dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove old chart files so directory stays strictly aligned with Exhibit 01..13
    for old_f in out_dir.glob("*.png"):
        old_f.unlink()
    generated: list[str] = []

    # Load all evidence tables
    etl = json.loads((ev / "etl_summary.json").read_text(encoding="utf-8"))
    monthly = pd.read_csv(ev / "mart_monthly_trend.csv")
    annual = pd.read_csv(ev / "mart_annual_summary.csv")
    q_macro = pd.read_csv(ev / "mart_quarterly_macro_compare.csv")
    lmdi = pd.read_csv(ev / "growth_decomposition.csv")
    sea_pp = pd.read_csv(ev / "seasonality_pre_post_covid.csv")
    rfm_df = pd.read_csv(ev / "mart_rfm_summary.csv")
    pband = pd.read_csv(ev / "mart_price_band_summary.csv")
    hist_b = pd.read_csv(ev / "hist_buyer_spend_2022.csv")
    hist_p = pd.read_csv(ev / "hist_storage_price.csv")
    hm_ai = pd.read_csv(ev / "heatmap_age_income.csv")
    cohort = pd.read_csv(ev / "mart_cohort_retention.csv")
    cat_rk = pd.read_csv(ev / "category_annual_ranks.csv")
    tracks = pd.read_csv(ev / "mart_track_comparison.csv")
    cand_df = pd.read_csv(ev / "candidate_screening.csv")
    sc_agg = pd.read_csv(ev / "scatter_active_days_spend_2022.csv")
    ols_df = pd.read_csv(ev / "clustered_ols_regression.csv")
    ml_df = pd.read_csv(ev / "repeat_purchase_prediction.csv")
    scen_df = pd.read_csv(ev / "economics_scenarios.csv")
    cf_df = pd.read_csv(ev / "economics_cashflow_13w.csv")
    sens_df = pd.read_csv(ev / "economics_sensitivity.csv")

    # =========================================================================
    # Exhibit 01: Line + Shaded Inflation Gap + McKinsey Pill Trend Arrow + Bottom Metric Capsules
    # =========================================================================
    fig = plt.figure(figsize=(11.0, 5.1))
    gs = fig.add_gridspec(2, 1, height_ratios=[4.0, 1.05], hspace=0.22)
    ax = fig.add_subplot(gs[0])
    ax_pill = fig.add_subplot(gs[1])

    x = np.arange(len(monthly))
    ax.axvspan(26, 41, color=MCK_BAND, alpha=0.55, zorder=0, label="COVID 激增期 (2020-03~2021-06)")
    ax.fill_between(x, monthly["real_spend_2018_usd"] / 1e6, monthly["sample_spend_usd"] / 1e6,
                    color=MCK_ORANGE, alpha=0.22, zorder=2, label="2021–2022 通胀名义溢价差")
    ax.plot(x, monthly["sample_spend_usd"] / 1e6, color=MCK_INK, lw=2.3, zorder=4, label="名义样本支出 (Nominal USD)")
    ax.plot(x, monthly["real_spend_2018_usd"] / 1e6, color=MCK_CYAN, lw=2.0, ls="--", zorder=4, label="BLS CPI 实际支出 (2018-01 不变美元)")

    # McKinsey diagonal trend arrow + dark capsule badge (06.webp style!)
    ax.annotate("", xy=(47, 1.21), xytext=(4, 0.56),
                arrowprops=dict(arrowstyle="-|>", color=MCK_BLUE, lw=1.6, mutation_scale=13))
    ax.text(25.5, 0.93, "2018→2021 名义 +102.0%  |  2022 实际 -10.7%",
            ha="center", va="center", fontsize=8.3, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.8", fc=MCK_INK, ec="none"), zorder=6)

    pk_i = int(monthly["sample_spend_usd"].idxmax())
    pk_v = monthly["sample_spend_usd"].iloc[pk_i] / 1e6
    ax.scatter([pk_i], [pk_v], color=MCK_ORANGE, s=46, zorder=6)
    ax.annotate(f"历史峰值 2021-12\n${pk_v:.2f}M", xy=(pk_i, pk_v), xytext=(pk_i + 1.8, pk_v + 0.04),
                fontsize=8.0, fontweight="bold", color=MCK_ORANGE)

    ticks = list(range(0, len(monthly), 6))
    ax.set_xticks(ticks)
    ax.set_xticklabels([monthly["year_month"].iloc[i] for i in ticks])
    ax.set_xlim(-1, 63)
    ax.set_ylim(0.28, 1.32)
    ax.yaxis.set_major_formatter(mtick.FormatStrFormatter("$%.2fM"))
    ax.set_ylabel("月度样本支出（百万美元）")
    _clean_axes(ax, "y")
    ax.legend(loc="upper left", ncol=2, bbox_to_anchor=(0.0, 1.02))

    # Bottom McKinsey Pill-Circle Summary Strip (06.webp style!)
    ax_pill.axis("off")
    ax_pill.set_xlim(0, 10)
    ax_pill.set_ylim(0, 2.2)
    ax_pill.text(0.05, 1.55, "年度活跃买家数 (人)", fontsize=8.0, fontweight="bold", color=MCK_INK, va="center")
    ax_pill.text(0.05, 0.55, "BLS CPI 指数 (2018=100)", fontsize=8.0, fontweight="bold", color=MCK_SLATE, va="center")
    xs_p = np.linspace(2.6, 9.2, 5)
    for xi, (_, r) in zip(xs_p, annual.iterrows()):
        yr = int(r["year"])
        ax_pill.text(xi, 2.08, str(yr), ha="center", va="center", fontsize=8.2, fontweight="bold", color=MCK_NAVY)
        ax_pill.text(xi, 1.55, f"{int(r['active_buyers']):,}", ha="center", va="center", fontsize=8.2, fontweight="bold", color=MCK_INK,
                     bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.9", fc="#f1f5f9", ec=MCK_BLUE, lw=0.9))
        cpi_col = MCK_ORANGE if yr == 2022 else MCK_SLATE
        ax_pill.text(xi, 0.55, f"{r['bls_cpi_2018_base']:.1f}", ha="center", va="center", fontsize=8.2, fontweight="bold", color=cpi_col,
                     bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.9", fc="#fff7ed" if yr == 2022 else "#f8fafc", ec=cpi_col, lw=0.9))

    fig.subplots_adjust(top=0.84, bottom=0.07)
    _mck_header(fig, "Exhibit 1｜折线与面积组合图 + 麦肯锡胶囊趋势标注",
                "2022 年名义支出仅微降 3.5%，扣除美国高通胀后实际购买力收缩 10.7%",
                "月度样本商品支出（百万美元，2018-01 至 2022-12）｜名义美元 vs BLS CPIAUCNS 2018-01 不变美元")
    _mck_footer(fig, "Source: Open E-commerce 1.0 (n=1,810,793 valid lines) & U.S. BLS CPIAUCNS (2018-01=100)｜Evidence: observed_historical / derived")
    generated.append(_save(fig, out_dir / "fig01_monthly_nominal_real_trend.png"))

    # =========================================================================
    # Exhibit 02: Stacked Area (Balanced vs Incremental) + US Census ECOMNSA Index Combo + Right Circle Badges
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.6), gridspec_kw={"width_ratios": [1.05, 1.0]})
    xq = np.arange(len(q_macro))
    bal_m = q_macro["balanced_spend_usd"].values / 1e6
    inc_m = (q_macro["sample_spend_usd"].values - q_macro["balanced_spend_usd"].values) / 1e6
    ax1.stackplot(xq, bal_m, inc_m, labels=["5年平衡面板固定买家 (n=3,962)", "非平衡面板增量买家 (n=1,064)"],
                  colors=[MCK_INK, MCK_CYAN], alpha=0.92)
    # Right-side circular percentage callouts (06.webp style!)
    tot_last = q_macro["sample_spend_usd"].iloc[-1]
    bal_pct = q_macro["balanced_spend_usd"].iloc[-1] * 100.0 / tot_last
    inc_pct = 100.0 - bal_pct
    ax1.text(len(xq) - 0.5, bal_m[-1] * 0.52, f"{bal_pct:.0f}%", fontsize=8.2, fontweight="bold", color=MCK_INK,
             ha="left", va="center", bbox=dict(boxstyle="circle,pad=0.28", fc="white", ec=MCK_INK, lw=1.0))
    ax1.text(len(xq) - 0.5, bal_m[-1] + inc_m[-1] * 0.55, f"{inc_pct:.0f}%", fontsize=8.2, fontweight="bold", color=MCK_CYAN,
             ha="left", va="center", bbox=dict(boxstyle="circle,pad=0.28", fc="white", ec=MCK_CYAN, lw=1.0))
    ax1.set_xticks(xq[::3])
    ax1.set_xticklabels(q_macro["year_quarter"].iloc[::3], rotation=22)
    ax1.set_xlim(0, len(xq) + 1.4)
    ax1.yaxis.set_major_formatter(mtick.FormatStrFormatter("$%.1fM"))
    ax1.set_ylabel("季度样本支出（百万美元）")
    ax1.set_title("A. 季度支出堆叠面积结构（固定核心贡献超九成）", loc="left", pad=8)
    _clean_axes(ax1, "y")
    ax1.legend(loc="upper left")

    ax2.plot(xq, q_macro["sample_index_2018q1"], color=MCK_INK, lw=2.3, marker="o", ms=3.8, label="全样本指数")
    ax2.plot(xq, q_macro["balanced_index_2018q1"], color=MCK_CYAN, lw=1.9, ls="--", marker="s", ms=3.3, label="平衡面板指数")
    ax2.plot(xq, q_macro["census_ecom_index_2018q1"], color=MCK_ORANGE, lw=2.3, marker="^", ms=4.0, label="US Census ECOMNSA")
    ax2.axhline(100, color=MCK_GRAY, ls=":", lw=0.9)
    # Direct end labels
    for col, lbl, c_col, dy in [
        ("census_ecom_index_2018q1", f"{q_macro['census_ecom_index_2018q1'].iloc[-1]:.0f}", MCK_ORANGE, 4),
        ("sample_index_2018q1", f"{q_macro['sample_index_2018q1'].iloc[-1]:.0f}", MCK_INK, 0),
        ("balanced_index_2018q1", f"{q_macro['balanced_index_2018q1'].iloc[-1]:.0f}", MCK_CYAN, -6),
    ]:
        ax2.text(len(xq) - 0.65, q_macro[col].iloc[-1] + dy, lbl, fontsize=8.2, fontweight="bold", color=c_col, va="center")
    ax2.set_xticks(xq[::3])
    ax2.set_xticklabels(q_macro["year_quarter"].iloc[::3], rotation=22)
    ax2.set_xlim(0, len(xq) + 1.1)
    ax2.set_ylabel("季度指数 (2018-Q1 = 100)")
    ax2.set_title("B. 样本走势 vs 美国宏观电商 ECOMNSA 同频校验", loc="left", pad=8)
    _clean_axes(ax2, "y")
    ax2.legend(loc="upper left")

    fig.subplots_adjust(top=0.79, bottom=0.16, wspace=0.22)
    _mck_header(fig, "Exhibit 2｜堆叠面积图 + 宏观指数对照混合图",
                "5 年平衡面板贡献超 90% 支出且与 US Census 宏观电商同频，排除样本漂移伪增长",
                "左：季度支出堆叠面积与 2022Q4 占比圆标；右：2018-Q1=100 季度指数走势对比")
    _mck_footer(fig, "Source: Open E-commerce 1.0 & U.S. Census Bureau Quarterly E-Commerce Retail Sales (ECOMNSA)｜宏观指标仅作趋势对照")
    generated.append(_save(fig, out_dir / "fig02_macro_census_comparison.png"))

    # =========================================================================
    # Exhibit 03: McKinsey Signature Waterfall Bridges (2018->2022 & 2021->2022 LMDI)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.7), gridspec_kw={"width_ratios": [1.05, 1.0]})

    # Left: 2018 -> 2022 Annual Spend Waterfall Bridge
    a_s = annual.set_index("year")["sample_spend_usd"] / 1e6
    wf1_labels = ["2018\n基准", "2019\n增量", "2020\n疫情跃升", "2021\n续涨", "2022\n回调", "2022\n最终"]
    d19, d20, d21, d22 = a_s[2019]-a_s[2018], a_s[2020]-a_s[2019], a_s[2021]-a_s[2020], a_s[2022]-a_s[2021]
    wf1_vals = [a_s[2018], d19, d20, d21, d22, a_s[2022]]
    wf1_bot = [0, a_s[2018], a_s[2019], a_s[2020], a_s[2022], 0]
    wf1_h = [a_s[2018], abs(d19), abs(d20), abs(d21), abs(d22), a_s[2022]]
    wf1_col = [MCK_INK, MCK_SKY, MCK_BLUE, MCK_CYAN, MCK_ORANGE, MCK_INK]
    x1 = np.arange(len(wf1_labels))
    ax1.bar(x1, wf1_h, bottom=wf1_bot, color=wf1_col, width=0.56, zorder=3)
    # Dotted connector lines (McKinsey signature!)
    tops_conn = [a_s[2018], a_s[2019], a_s[2020], a_s[2021], a_s[2022]]
    for i in range(5):
        ax1.plot([i + 0.28, i + 0.72], [tops_conn[i], tops_conn[i]], color="#64748b", ls=":", lw=1.0, zorder=2)
    for i, (b, h, v) in enumerate(zip(wf1_bot, wf1_h, wf1_vals)):
        lbl = f"${v:.2f}M" if i in (0, 5) else f"{v:+.2f}M"
        ax1.text(i, b + h + 0.22, lbl, ha="center", va="bottom", fontsize=8.3,
                 fontweight="bold" if i in (0, 2, 4, 5) else "normal",
                 color=MCK_ORANGE if v < 0 else MCK_INK)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(wf1_labels)
    ax1.set_ylim(0, 12.6)
    ax1.yaxis.set_major_formatter(mtick.FormatStrFormatter("$%.0fM"))
    ax1.set_ylabel("年度名义样本支出（百万美元）")
    ax1.set_title("A. 2018→2022 五年样本支出演进瀑布桥", loc="left", pad=8)
    _clean_axes(ax1, "y")

    # Right: 2021 -> 2022 LMDI Exact Driver Waterfall (zoomed y-axis for crystal clarity!)
    r22 = lmdi[lmdi["period"] == "2021->2022"].iloc[0]
    s21, s22 = r22["spend_prev_usd"] / 1e6, r22["spend_curr_usd"] / 1e6
    cu, cl, cs = r22["contrib_active_buyers_usd"] / 1e6, r22["contrib_lines_per_buyer_usd"] / 1e6, r22["contrib_spend_per_line_usd"] / 1e6
    wf2_labels = ["2021\n总支出", "活跃买家\n(U)", "人均频次\n(L/U)", "行均支出\n(S/L)", "2022\n总支出"]
    c1_top = s21 + cu
    c2_top = c1_top + cl
    wf2_bot = [0, s21, c2_top, c2_top, 0]
    wf2_h = [s21, abs(cu), abs(cl), abs(cs), s22]
    wf2_vals = [s21, cu, cl, cs, s22]
    wf2_col = [MCK_INK, MCK_SKY, MCK_ORANGE, MCK_BLUE, MCK_INK]
    x2 = np.arange(len(wf2_labels))
    ax2.bar(x2, wf2_h, bottom=wf2_bot, color=wf2_col, width=0.52, zorder=3)
    conn2 = [s21, c1_top, c2_top, s22]
    for i in range(4):
        ax2.plot([i + 0.26, i + 0.74], [conn2[i], conn2[i]], color="#64748b", ls=":", lw=1.0, zorder=2)
    for i, (b, h, v) in enumerate(zip(wf2_bot, wf2_h, wf2_vals)):
        lbl = f"${v:.2f}M" if i in (0, 4) else f"{v*1000:+.0f}K"
        y_t = b + h + 0.06 if v >= 0 else b - 0.09
        va = "bottom" if v >= 0 else "top"
        ax2.text(i, y_t, lbl, ha="center", va=va, fontsize=8.4, fontweight="bold",
                 color=MCK_ORANGE if v < 0 else MCK_INK)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(wf2_labels)
    ax2.set_ylim(9.6, 11.65)
    ax2.yaxis.set_major_formatter(mtick.FormatStrFormatter("$%.1fM"))
    ax2.set_title("B. 2021→2022 回调归因 LMDI 精确瀑布（残差=$0.00）", loc="left", pad=8)
    _clean_axes(ax2, "y")

    fig.subplots_adjust(top=0.79, bottom=0.14, wspace=0.22)
    _mck_header(fig, "Exhibit 3｜麦肯锡经典多段瀑布图 (McKinsey Signature Waterfall)",
                "2022 年支出回落 -$393K 几乎完全由人均购买频次收缩（-$629K）驱动",
                "左：2018–2022 年度支出阶梯演进；右：精确乘法恒等式 S = U × (L/U) × (S/L) 因子桥接（纵轴截断放大）")
    _mck_footer(fig, "Source: Open E-commerce 1.0 (2018–2022)｜Note: LMDI 对数均值分解为算术结构贡献，非因果归因")
    generated.append(_save(fig, out_dir / "fig03_lmdi_growth_decomposition.png"))

    # =========================================================================
    # Exhibit 04: McKinsey Shaded Highlight Band + Vertical Dumbbell Chart (07.webp style!)
    # =========================================================================
    fig, ax = plt.subplots(figsize=(10.8, 4.5))
    m_x = sea_pp["month"].values
    # McKinsey signature vertical highlight bands on peak months (July Prime Day & Nov-Dec Q4!)
    ax.axvspan(6.6, 7.4, color=MCK_BAND, alpha=0.85, zorder=0)
    ax.axvspan(10.6, 12.4, color="#ffedd5", alpha=0.75, zorder=0)
    ax.text(7.0, 166, "Prime Day\n年中脉冲", ha="center", va="top", fontsize=7.9, fontweight="bold", color=MCK_BLUE)
    ax.text(11.3, 171, "BFCM & 圣诞\n全年绝对旺季", ha="center", va="top", fontsize=7.9, fontweight="bold", color=MCK_ORANGE)

    ax.axhline(100, color=MCK_GRAY, ls="--", lw=1.0, zorder=1)
    ax.text(1.05, 102.0, "年均基准线 = 100", fontsize=7.8, color="#64748b")

    # Vertical lollipop / dumbbell connectors
    for _, r in sea_pp.iterrows():
        mx = r["month"]
        y0, y1 = r["pre_covid_index"], r["post_covid_index"]
        ax.plot([mx, mx], [y0, y1], color="#64748b", lw=1.6, zorder=2)
    ax.scatter(m_x, sea_pp["pre_covid_index"], s=68, facecolors="white", edgecolors=MCK_INK, lw=1.8, zorder=4, label="疫情前 Pre-COVID (2018–2019 均值)")
    ax.scatter(m_x, sea_pp["post_covid_index"], s=74, color=MCK_BLUE, zorder=5, label="后疫情 Post-COVID (2021–2022 均值)")

    # Direct delta annotations on key months (non-overlapping)
    for m_hi in [2, 7, 11, 12]:
        r = sea_pp[sea_pp["month"] == m_hi].iloc[0]
        top_y = max(r["pre_covid_index"], r["post_covid_index"])
        diff_pt = r["post_covid_index"] - r["pre_covid_index"]
        if m_hi == 12:
            ax.text(11.88, 134, f"{diff_pt:+.1f}pt", ha="right", va="center", fontsize=8.0, fontweight="bold", color=MCK_ORANGE)
        else:
            ax.text(m_hi, top_y + 3.2, f"{diff_pt:+.1f}pt", ha="center", fontsize=7.8, fontweight="bold",
                    color=MCK_BLUE if diff_pt >= 0 else MCK_ORANGE)

    ax.set_xticks(m_x)
    ax.set_xticklabels([f"{int(m)}月" for m in m_x])
    ax.set_xlim(0.4, 12.6)
    ax.set_ylim(68, 176)
    ax.set_ylabel("月度支出季节性指数（当年月均 = 100）")
    _clean_axes(ax, "y")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 1.13), ncol=2)

    fig.subplots_adjust(top=0.76, bottom=0.14)
    _mck_header(fig, "Exhibit 4｜麦肯锡阴影高光 + 垂直哑铃对比图 (Shaded Dumbbell)",
                "后疫情期 7 月大促与 11 月黑五季节性趋稳，1–2 月淡季适合家居收纳冷启动测款",
                "对比 2018–2019（空心圈）与 2021–2022（实心蓝点）月度季节指数，浅蓝/浅橙阴影突出全年两大促销窗口")
    _mck_footer(fig, "Source: Open E-commerce 1.0 (2018–2022)｜按各年度月均支出标准化为 100，消除年度体量扩张干扰")
    generated.append(_save(fig, out_dir / "fig04_seasonality_dumbbell.png"))

    # =========================================================================
    # Exhibit 05: Triple McKinsey Donut Ring Composition Panel (01.png + 02.webp style!)
    # =========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 4.3))

    def draw_mck_donut(ax_d: plt.Axes, sizes: list[float], labels: list[str], colors: list[str], center_top: str, center_sub: str, panel_title: str) -> None:
        wedges, _ = ax_d.pie(
            sizes, startangle=90, counterclock=False, colors=colors,
            wedgeprops=dict(width=0.34, edgecolor="white", linewidth=1.8),
        )
        ax_d.text(0, 0.08, center_top, ha="center", va="center", fontsize=13.5, fontweight="bold", color=MCK_INK)
        ax_d.text(0, -0.17, center_sub, ha="center", va="center", fontsize=8.0, color="#64748b")
        ax_d.set_title(panel_title, fontsize=9.8, fontweight="bold", color=MCK_INK, pad=10)
        tot = sum(sizes)
        # Clean legend below each donut with exact percentages
        leg_labels = [f"{lbl}: {v*100/tot:.1f}%" for lbl, v in zip(labels, sizes)]
        ax_d.legend(wedges, leg_labels, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=1, fontsize=8.3, handlelength=1.1)

    # Ring A: Physical vs Non-Physical Spend
    phys_s = etl["physical_spend_usd"]
    dig_s = etl["valid_spend_usd"] - phys_s
    draw_mck_donut(
        axes[0], [phys_s, dig_s],
        ["实体物理商品（选品范围）", "礼品卡/电子书/服务（排除）"],
        [MCK_INK, MCK_SKY],
        f"{phys_s*100/etl['valid_spend_usd']:.1f}%", "实体商品支出占比", "A. 实体商品与数字服务结构"
    )

    # Ring B: 2022 RFM Value Concentration (grouped cleanly into 4 rings, 100% Chinese labels)
    rfm_top = rfm_df.set_index("rfm_segment")["total_spend_usd"]
    rfm_vals = [
        rfm_top.get("High-Value Core", 0),
        rfm_top.get("High-Spend Cooling", 0),
        rfm_top.get("Active Loyal", 0) + rfm_top.get("Moderate Activity", 0),
        rfm_top.get("Low-Activity / Dormant-in-Sample", 0) + rfm_top.get("Recent Light", 0),
    ]
    draw_mck_donut(
        axes[1], rfm_vals,
        [
            "高价值核心客群（占20.5%买家）",
            "高消费降温客群（占16.8%买家）",
            "活跃与中等客群（占24.7%买家）",
            "低活跃与轻度客群（占38.0%买家）",
        ],
        [MCK_INK, MCK_BLUE, MCK_CYAN, "#cbd5e1"],
        "46.5%", "头部 20.5% 买家贡献", "B. 2022 RFM 支出集中度"
    )

    # Ring C: Price Band Spend Share
    pb_map = pband.set_index("price_band")["sample_spend_usd"]
    pb_vals = [pb_map["<$10"], pb_map["$10-$20"], pb_map["$20-$35"], pb_map["$35-$60"], pb_map["$60-$100"] + pb_map[">$100"]]
    sweet_pct = (pb_map["$10-$20"] + pb_map["$20-$35"] + pb_map["$35-$60"]) * 100 / pb_map.sum()
    draw_mck_donut(
        axes[2], pb_vals,
        ["<$10 低价冲量带", "$10–$20 日常高频带", "$20–$35 套装黄金带", "$35–$60 中高端带", ">$60 高客单大件"],
        ["#cbd5e1", MCK_SKY, MCK_BLUE, MCK_NAVY, MCK_ORANGE],
        f"{sweet_pct:.1f}%", "$10–$60 支出占比", "C. 全站单价带支出占比"
    )

    fig.subplots_adjust(top=0.78, bottom=0.22, wspace=0.20)
    _mck_header(fig, "图表 5｜三联麦肯锡环形占比图",
                "96.8% 为实体商品，头部 20.5% 买家贡献近半支出，$10–$60 价格带为核心主战场",
                "从商品形态、客群价值集中度与价格带三个维度解剖 $43.13M 样本总支出结构")
    generated.append(_save(fig, out_dir / "fig05_triple_donut_composition.png"))

    # =========================================================================
    # Exhibit 06: Dual Histograms + Smooth Density Overlay + Percentile Reference Lines (User asked for 直方图!)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.3, 4.5))

    # Left: 2022 Buyer Annual Spend Histogram ($0..$8000)
    bw1 = float(hist_b["bin_right"].iloc[0] - hist_b["bin_left"].iloc[0])
    ax1.bar(hist_b["bin_mid"], hist_b["buyer_count"], width=bw1 * 0.86, color=MCK_CYAN, alpha=0.82, edgecolor="white", lw=0.6, zorder=3, label="买家数直方分布")
    # Smooth rolling curve overlay
    smooth1 = pd.Series(hist_b["buyer_count"]).rolling(3, center=True, min_periods=1).mean()
    ax1.plot(hist_b["bin_mid"], smooth1, color=MCK_INK, lw=2.0, zorder=4, label="平滑密度轮廓")
    med_b, mean_b, p90_b = hist_b["median_all"].iloc[0], hist_b["mean_all"].iloc[0], hist_b["p90_all"].iloc[0]
    for xv, txt, col, y_r in [(med_b, f"中位数\n${med_b:,.0f}", MCK_BLUE, 0.88), (mean_b, f"均值\n${mean_b:,.0f}", MCK_ORANGE, 0.72), (p90_b, f"P90\n${p90_b:,.0f}", MCK_INK, 0.54)]:
        ax1.axvline(xv, color=col, ls="--", lw=1.4, zorder=5)
        ax1.text(xv + 140, ax1.get_ylim()[1] * y_r, txt, fontsize=8.0, fontweight="bold", color=col, va="top")
    ax1.xaxis.set_major_formatter(mtick.FormatStrFormatter("$%.0f"))
    ax1.set_xlabel("2022 年单买家年度支出（美元，>$8,000 归入右尾）")
    ax1.set_ylabel("买家人数")
    ax1.set_title("A. 2022 活跃买家年度支出直方图（典型右偏长尾）", loc="left", pad=8)
    _clean_axes(ax1, "y")
    ax1.legend(loc="upper right")

    # Right: Home Storage Unit Price Histogram ($0..$70) with $10-$50 FBA Sweet Spot Band
    bw2 = float(hist_p["bin_right"].iloc[0] - hist_p["bin_left"].iloc[0])
    ax2.axvspan(10, 50, color=MCK_BAND, alpha=0.65, zorder=0, label="Amazon 2026 标准件 FBA $10–$50 费率带")
    bar_cols_p = [MCK_BLUE if (10 <= m <= 50) else MCK_GRAY for m in hist_p["bin_mid"]]
    ax2.bar(hist_p["bin_mid"], hist_p["line_count"], width=bw2 * 0.85, color=bar_cols_p, alpha=0.88, edgecolor="white", lw=0.5, zorder=3)
    smooth2 = pd.Series(hist_p["line_count"]).rolling(3, center=True, min_periods=1).mean()
    ax2.plot(hist_p["bin_mid"], smooth2, color=MCK_INK, lw=1.8, zorder=4)
    p25, p50, p75 = hist_p["p25"].iloc[0], hist_p["median"].iloc[0], hist_p["p75"].iloc[0]
    for xv, txt, col, y_r in [(p25, f"P25 ${p25:.0f}", MCK_SLATE, 0.94), (p50, f"中位 ${p50:.0f}", MCK_INK, 0.82), (p75, f"P75 ${p75:.0f}\n(套装锚点)", MCK_ORANGE, 0.68)]:
        ax2.axvline(xv, color=col, ls="--", lw=1.4, zorder=5)
        ax2.text(xv + 1.2, ax2.get_ylim()[1] * y_r, txt, fontsize=8.0, fontweight="bold", color=col, va="top")
    ax2.xaxis.set_major_formatter(mtick.FormatStrFormatter("$%.0f"))
    ax2.set_xlabel("家居收纳单件购买价格（美元，≤$70 区间）")
    ax2.set_ylabel("购买记录数 (Lines)")
    ax2.set_title("B. 家居收纳单价分布直方图与 P75 套装定价锚点", loc="left", pad=8)
    _clean_axes(ax2, "y")
    ax2.legend(loc="upper right")

    fig.subplots_adjust(top=0.79, bottom=0.15, wspace=0.22)
    _mck_header(fig, "Exhibit 6｜直方图 + 密度轮廓 + 分位基准线混合图 (Distribution Histograms)",
                "买家支出呈显著右偏（均值高出中位数 65%），家居收纳 72.5% 记录落在 $10–$50 区间",
                "左：2022 活跃买家年度支出分布（n=4,868）；右：家居收纳赛道单价分布与 P25/P50/P75 关键定价锚点")
    _mck_footer(fig, "Source: Open E-commerce 1.0 (2022 Buyer Panel & 2018–2022 Home Storage Track)｜Evidence: observed_historical")
    generated.append(_save(fig, out_dir / "fig06_distribution_histograms.png"))

    # =========================================================================
    # Exhibit 07: Dual McKinsey Heatmaps (Age x Income Cross-Matrix + Cohort Retention)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 5.0), gridspec_kw={"width_ratios": [1.0, 1.38]})

    # Left: Age x Income Spend Intensity Matrix Heatmap (10.jpg + McKinsey blue sequential!)
    age_order = ["18 - 24 years", "25 - 34 years", "35 - 44 years", "45 - 54 years", "55 - 64 years", "65 and older"]
    age_short = ["18–24岁", "25–34岁", "35–44岁", "45–54岁", "55–64岁", "65岁+"]
    inc_order = ["Low (<$50k)", "Mid ($50k-$99k)", "High ($100k+)"]
    inc_short = ["低收入\n(<$50k)", "中等收入\n($50k-$99k)", "高收入\n($100k+)"]
    piv_ai = hm_ai.pivot(index="age_group", columns="income_tier", values="mean_spend_5yr").reindex(index=age_order, columns=inc_order)
    piv_ai_n = hm_ai.pivot(index="age_group", columns="income_tier", values="buyers").reindex(index=age_order, columns=inc_order)

    im1 = ax1.imshow(piv_ai.values, cmap="Blues", aspect="auto", vmin=3500, vmax=14000)
    ax1.set_xticks(np.arange(len(inc_short)))
    ax1.set_xticklabels(inc_short, fontsize=8.3, fontweight="bold")
    ax1.set_yticks(np.arange(len(age_short)))
    ax1.set_yticklabels(age_short, fontsize=8.3)
    for i in range(piv_ai.shape[0]):
        for j in range(piv_ai.shape[1]):
            v = piv_ai.values[i, j]
            nv = piv_ai_n.values[i, j]
            if np.isnan(v):
                ax1.text(j, i, "n<30", ha="center", va="center", fontsize=7.5, color=MCK_GRAY)
            else:
                tc = "white" if v >= 9500 else MCK_INK
                ax1.text(j, i, f"${v:,.0f}\n(n={int(nv)})", ha="center", va="center", fontsize=7.7, fontweight="bold", color=tc)
    ax1.set_title("A. 年龄 × 收入交叉热力矩阵（5年人均支出）", loc="left", pad=8)

    # Right: Cohort Retention Heatmap (Right-censored masked cleanly)
    piv_c = cohort.pivot(index="cohort_month", columns="month_offset", values="retention_rate_pct")
    c_sizes = cohort.drop_duplicates("cohort_month").set_index("cohort_month")["cohort_buyers"]
    keep_c = piv_c.index[:14]
    piv_sub = piv_c.loc[keep_c]
    mat_c = piv_sub.values.astype(float)
    masked_c = np.ma.masked_invalid(mat_c)
    cmap_c = plt.cm.GnBu.copy()
    cmap_c.set_bad(color="#e2e8f0")
    im2 = ax2.imshow(masked_c, cmap=cmap_c, aspect="auto", vmin=20, vmax=95)
    ax2.set_xticks(np.arange(piv_sub.shape[1]))
    ax2.set_xticklabels([f"M+{c}" for c in piv_sub.columns], fontsize=7.5)
    ax2.set_yticks(np.arange(len(piv_sub)))
    ax2.set_yticklabels([f"{cm} (n={int(c_sizes[cm])})" for cm in piv_sub.index], fontsize=7.6)
    for i in range(mat_c.shape[0]):
        for j in range(mat_c.shape[1]):
            v = mat_c[i, j]
            if np.isnan(v):
                ax2.text(j, i, "NA", ha="center", va="center", fontsize=6.6, color="#94a3b8")
            else:
                tc = "white" if v >= 65 else MCK_INK
                ax2.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=6.9, color=tc)
    cbar2 = fig.colorbar(im2, ax=ax2, fraction=0.03, pad=0.02)
    cbar2.set_label("月度再次出现率 (%)", fontsize=7.8)
    ax2.set_title("B. 首次观察月份 Cohort 留存热力图（右删失遮蔽）", loc="left", pad=8)

    fig.subplots_adjust(top=0.80, bottom=0.12, wspace=0.30)
    _mck_header(fig, "Exhibit 7｜双热力图矩阵 (Cross-Matrix & Cohort Retention Heatmaps)",
                "35–64 岁高收入家庭人均消费居全场峰值，首批观察队列 M+12 留存率稳居 79%",
                "左：年龄×家庭收入 5 年人均累计支出（严格满足 n≥30 隐私门禁）；右：首次观察月份 M+0~M+12 再次出现率 (%)")
    _mck_footer(fig, "Source: Open E-commerce 1.0 (Purchases & Anonymized Coarse Survey)｜仅用粗粒度业务字段，隐去全部敏感属性")
    generated.append(_save(fig, out_dir / "fig07_dual_heatmaps.png"))

    # =========================================================================
    # Exhibit 08: McKinsey Signature Bump / Parallel Ranking Chart (100% Chinese labels!)
    # =========================================================================
    fig, ax = plt.subplots(figsize=(11.0, 5.2))
    years = [2018, 2019, 2020, 2021, 2022]
    piv_rk = cat_rk.pivot(index="clean_category", columns="year", values="annual_rank")[years]
    piv_sp = cat_rk.pivot(index="clean_category", columns="year", values="spend_usd")[years]

    cat_zh_map = {
        "ABIS_BOOK": "纸质图书",
        "GIFT_CARD": "礼品卡",
        "PET_FOOD": "宠物食品",
        "SHOES": "鞋靴服饰",
        "NOTEBOOK_COMPUTER": "笔记本电脑",
        "NUTRITIONAL_SUPPLEMENT": "营养保健品",
        "HEADPHONES": "耳机音频",
        "SHIRT": "上衣衬衫",
        "HEALTH_PERSONAL_CARE": "个护健康",
        "PANTS": "裤装服饰",
    }

    # Classify Stalwarts / Gainers / Decliners by 2018 -> 2022 rank change
    for cat in piv_rk.index:
        ranks = piv_rk.loc[cat].values
        delta = int(ranks[0] - ranks[-1])  # positive = improved rank (moved up)
        if delta >= 2:
            col, lw, ms, alpha, fw, z = MCK_CYAN, 2.7, 8.8, 1.0, "bold", 5
        elif ranks[-1] <= 2:
            col, lw, ms, alpha, fw, z = MCK_BLUE, 2.7, 8.8, 1.0, "bold", 5
        elif delta <= -2:
            col, lw, ms, alpha, fw, z = MCK_ORANGE, 2.4, 8.2, 0.95, "bold", 4
        else:
            col, lw, ms, alpha, fw, z = "#cbd5e1", 1.6, 6.8, 0.88, "normal", 2
        ax.plot(years, ranks, color=col, lw=lw, marker="o", ms=ms, alpha=alpha, zorder=z)
        short_cat = cat_zh_map.get(cat, cat.replace("_", " "))
        # Left & Right direct Chinese labels
        ax.text(2017.88, ranks[0], f"#{int(ranks[0])} {short_cat}", ha="right", va="center",
                fontsize=9.2, fontweight=fw, color=MCK_INK if z >= 4 else "#64748b")
        sp22 = piv_sp.loc[cat, 2022] / 1e3
        arrow_sym = f"▲+{delta}" if delta > 0 else (f"▼{delta}" if delta < 0 else "持平")
        ax.text(2022.12, ranks[-1], f"#{int(ranks[-1])} {short_cat}（${sp22:,.0f}K，{arrow_sym}）", ha="left", va="center",
                fontsize=9.2, fontweight=fw, color=col if z >= 4 else "#64748b")

    ax.invert_yaxis()
    ax.set_xticks(years)
    ax.set_xticklabels([f"{y}年" for y in years], fontsize=10.0, fontweight="bold", color=MCK_INK)
    ax.xaxis.tick_top()
    ax.set_xlim(2016.65, 2023.95)
    ax.set_ylim(10.6, 0.4)
    ax.set_yticks([])
    for sp in ("top", "right", "bottom", "left"):
        ax.spines[sp].set_visible(False)
    for y_v in years:
        ax.axvline(y_v, color="#f1f5f9", lw=1.2, zorder=0)

    # Custom McKinsey legend at bottom center (100% Chinese)
    h_leg = [
        plt.Line2D([0], [0], color=MCK_BLUE, marker="o", lw=2.6, label="头部稳固品类（前2名）"),
        plt.Line2D([0], [0], color=MCK_CYAN, marker="o", lw=2.6, label="排名跃升品类（上升 ≥2 位）"),
        plt.Line2D([0], [0], color=MCK_ORANGE, marker="o", lw=2.4, label="排名回落品类（下降 ≥2 位）"),
        plt.Line2D([0], [0], color="#cbd5e1", marker="o", lw=1.6, label="位次平稳品类"),
    ]
    ax.legend(handles=h_leg, loc="lower center", bbox_to_anchor=(0.5, -0.09), ncol=4, fontsize=8.6)

    fig.subplots_adjust(top=0.80, bottom=0.14)
    _mck_header(fig, "图表 8｜麦肯锡平行线 / 凹凸排名图",
                "前 10 大已知品类五年位次演变：居家消费与个人日常类目排名持续上行",
                "按年度样本商品支出对前 10 大已知品类排名（2018–2022）；右侧标注 2022 年支出与五年位次净变动")
    _mck_footer(fig, "数据来源：Open E-commerce 1.0（剔除未知类目）｜证据口径：历史实证")
    generated.append(_save(fig, out_dir / "fig08_category_bump_chart.png"))

    # =========================================================================
    # Exhibit 09: McKinsey Signature Difference-Arrow Bar Chart (03.webp style!!)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.7), gridspec_kw={"width_ratios": [1.0, 1.35]})

    def draw_diff_arrow_bars(ax_b: plt.Axes, labels: list[str], v_before: list[float], v_after: list[float], pct_chg: list[float], title_str: str, ylabel_str: str) -> None:
        n = len(labels)
        centers = np.arange(n) * 1.35
        bw = 0.34
        ax_b.bar(centers - bw * 0.58, v_before, width=bw, color=MCK_INK, zorder=3, label="前期 (2019 / 18-19)")
        ax_b.bar(centers + bw * 0.58, v_after, width=bw, color=MCK_BLUE, zorder=3, label="后期 (2022 / 21-22)")
        ymax = max(max(v_before), max(v_after)) * 1.24
        for c, b0, b1, pct in zip(centers, v_before, v_after, pct_chg):
            ax_b.text(c - bw * 0.58, b0 + ymax * 0.015, f"${b0:,.0f}K", ha="center", va="bottom", fontsize=7.5, color=MCK_INK)
            ax_b.text(c + bw * 0.58, b1 + ymax * 0.015, f"${b1:,.0f}K", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=MCK_BLUE)
            # McKinsey horizontal leader & vertical percentage arrow (03.webp!)
            x_arr = c - bw * 0.58
            if (b1 - b0) > ymax * 0.08:
                ax_b.plot([x_arr, c + bw * 0.58], [b1, b1], color="#94a3b8", lw=0.75, ls="--", zorder=2)
                ax_b.annotate("", xy=(x_arr, b1), xytext=(x_arr, b0 + ymax * 0.055),
                              arrowprops=dict(arrowstyle="-|>", color=MCK_CYAN, lw=1.4, mutation_scale=10))
                ax_b.text(x_arr - 0.05, (b0 + b1) * 0.54, f"{pct:+.0f}%", ha="right", va="center",
                          fontsize=7.8, fontweight="bold", color=MCK_BLUE)
            else:
                ax_b.text(c, max(b0, b1) + ymax * 0.09, f"({pct:+.0f}%)", ha="center", va="bottom",
                          fontsize=7.6, fontweight="bold", color=MCK_BLUE)
        ax_b.set_xticks(centers)
        ax_b.set_xticklabels(labels, fontsize=8.2)
        ax_b.set_xlim(-0.85, centers[-1] + 0.72)
        ax_b.set_ylim(0, ymax)
        ax_b.set_ylabel(ylabel_str)
        ax_b.set_title(title_str, loc="left", pad=8)
        _clean_axes(ax_b, "y")

    # Left: 3 Tracks (2019 vs 2022)
    t_lbls = ["家居收纳\n(主赛道)", "非电宠物\n用品", "非电办公\n收纳"]
    draw_diff_arrow_bars(
        ax1, t_lbls,
        (tracks["spend_2019"] / 1e3).tolist(),
        (tracks["spend_2022"] / 1e3).tolist(),
        tracks["growth_2019_2022_pct"].tolist(),
        "A. 三大低风险赛道 2019 vs 2022 增幅",
        "年度样本支出（千美元）",
    )
    ax1.legend(handles=[mpatches.Patch(color=MCK_INK, label="2019 年支出"), mpatches.Patch(color=MCK_BLUE, label="2022 年支出")], loc="upper right")

    # Right: 5 Home Storage Candidates (2018-19 vs 2021-22)
    c_ord = cand_df.sort_values("stage1_base_rank")
    c_short = {"C3": "C3\n抽屉盒", "C4": "C4\n衣柜衣架", "C2": "C2\n壁挂挂钩", "C1": "C1\n收纳袋", "C5": "C5\n密封罐"}
    draw_diff_arrow_bars(
        ax2, [c_short[cid] for cid in c_ord["candidate_id"]],
        (c_ord["spend_2018_2019"] / 1e3).tolist(),
        (c_ord["spend_2021_2022"] / 1e3).tolist(),
        c_ord["growth_2122_vs_1819_pct"].tolist(),
        "B. 家居收纳 5 候选 18–19 vs 21–22 两年增幅",
        "两年累计支出（千美元）",
    )
    ax2.legend(handles=[mpatches.Patch(color=MCK_INK, label="2018–2019 累计"), mpatches.Patch(color=MCK_BLUE, label="2021–2022 累计")], loc="upper right")

    fig.subplots_adjust(top=0.79, bottom=0.15, wspace=0.22)
    _mck_header(fig, "Exhibit 9｜麦肯锡差值箭头柱状图 (Difference-Arrow Bar Chart)",
                "家居收纳 2019→2022 暴增 +150% 领跑三赛道，C3 抽屉收纳盒以 +190% 增速居首",
                "对比跨周期前后支出规模与百分比跃升箭头（已排除儿童、食品、医疗及带电高风险商品）")
    _mck_footer(fig, "Source: Open E-commerce 1.0 (Physical Goods Subset)｜Evidence: observed_historical")
    generated.append(_save(fig, out_dir / "fig09_difference_arrow_tracks.png"))

    # =========================================================================
    # Exhibit 10: Bubble Quadrant Matrix (with Reference Crosshairs) + Scatter with Regression Trendlines (01.png + 08.webp!)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.6))

    # Left: 5 Candidates Strategic Bubble Quadrant (X = Stability 1/CV, Y = Growth %, Size = Spend)
    stab_idx = 1.0 / cand_df["monthly_spend_cv"]
    avg_x, avg_y = float(stab_idx.mean()), float(cand_df["growth_2122_vs_1819_pct"].mean())
    ax1.axvline(avg_x, color=MCK_GRAY, ls="--", lw=1.0, zorder=1)
    ax1.axhline(avg_y, color=MCK_GRAY, ls="--", lw=1.0, zorder=1)
    ax1.text(avg_x + 0.02, 200, f"均值稳定度 {avg_x:.2f}", fontsize=7.5, color="#64748b")
    ax1.text(2.36, avg_y + 2.2, f"均值增速 +{avg_y:.0f}%", ha="right", fontsize=7.5, color="#64748b")
    # Quadrant corner tags
    ax1.text(2.36, 200, "明星高增稳健区", ha="right", fontsize=7.8, fontweight="bold", color=MCK_BLUE, alpha=0.85)
    ax1.text(1.90, 202, "高增爆发区", ha="left", fontsize=7.8, fontweight="bold", color=MCK_CYAN, alpha=0.9)

    b_colors = {"C3": MCK_BLUE, "C1": MCK_CYAN, "C2": MCK_SKY, "C4": MCK_SLATE, "C5": MCK_ORANGE}
    b_names = {"C3": "C3 抽屉盒 ($102K)", "C4": "C4 衣架 ($86K)", "C2": "C2 挂钩 ($42K)", "C1": "C1 收纳袋 ($47K)", "C5": "C5 密封罐 ($29K)"}
    offsets_b = {"C3": (0.032, -3.5), "C4": (-0.09, 7.5), "C2": (0.018, 4.5), "C1": (0.022, -7.5), "C5": (-0.015, 6.2)}
    for _, r in cand_df.iterrows():
        cid = r["candidate_id"]
        xv = 1.0 / r["monthly_spend_cv"]
        yv = r["growth_2122_vs_1819_pct"]
        sz = r["sample_spend_usd"] / 110.0
        ax1.scatter([xv], [yv], s=sz, color=b_colors[cid], alpha=0.84, edgecolors=MCK_INK, lw=1.2, zorder=4)
        dx, dy = offsets_b[cid]
        ax1.text(xv + dx, yv + dy, b_names[cid], fontsize=8.0, fontweight="bold", color=MCK_INK)
    ax1.set_xlim(1.89, 2.38)
    ax1.set_ylim(112, 208)
    ax1.set_xlabel("月度需求稳定度（1 / 月度支出 CV，越右越稳）")
    ax1.set_ylabel("2021–22 vs 2018–19 支出增速 (%)")
    ax1.set_title("A. 家居收纳 5 候选四象限气泡图（气泡=支出规模）", loc="left", pad=8)
    _clean_axes(ax1, "both")

    # Right: Scatter + Linear Regression Trendlines by Income Tier (01.png bottom-right style!)
    tier_styles = [
        ("High ($100k+)", MCK_BLUE, "o", "高收入 ($100k+)", 180),
        ("Mid ($50k-$99k)", MCK_CYAN, "s", "中等收入 ($50k-$99k)", -320),
        ("Low (<$50k)", MCK_ORANGE, "^", "低收入 (<$50k)", 240),
    ]
    for tier, col, mk, lbl, dy_lbl in tier_styles:
        sub = sc_agg[sc_agg["income_tier"] == tier]
        ax2.scatter(sub["avg_active_days"], sub["avg_spend_2022"], s=np.clip(sub["buyers_in_bin"] * 1.8, 18, 120),
                    facecolors="none", edgecolors=col, lw=1.4, marker=mk, alpha=0.88, zorder=4, label=lbl)
        if len(sub) >= 3:
            slope, intercept = np.polyfit(sub["avg_active_days"], sub["avg_spend_2022"], 1)
            x_line = np.linspace(sub["avg_active_days"].min(), sub["avg_active_days"].max(), 50)
            ax2.plot(x_line, slope * x_line + intercept, color=col, lw=2.0, zorder=5)
            ax2.text(x_line[-1] + 1.5, slope * x_line[-1] + intercept + dy_lbl, f"${slope:.0f}/天", fontsize=7.8, fontweight="bold", color=col, va="center")
    ax2.set_xlim(0, 148)
    ax2.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax2.set_xlabel("2022 年活跃购买日数分桶均值（天/年）")
    ax2.set_ylabel("分桶买家年度平均支出（美元）")
    ax2.set_title("B. 活跃频次 vs 年度支出散点与收入分档斜率拟合", loc="left", pad=8)
    _clean_axes(ax2, "y")
    ax2.legend(loc="upper left")

    fig.subplots_adjust(top=0.79, bottom=0.15, wspace=0.24)
    _mck_header(fig, "Exhibit 10｜四象限气泡图 + 趋势拟合散点混合图 (Bubble Quadrant & Scatter)",
                "C3 居规模与增速双顶位，且高收入客群每增加 1 个活跃购买日带来更高边际支出",
                "左：家居收纳候选需求稳定度×增速气泡象限；右：2022 脱敏分桶（n≥5/桶）活跃购买日数与支出回归拟合")
    _mck_footer(fig, "Source: Open E-commerce 1.0 (2018–2022 & 2022 Binned Buyer Aggregates)｜Evidence: observed_historical / derived")
    generated.append(_save(fig, out_dir / "fig10_bubble_scatter_combo.png"))

    # =========================================================================
    # Exhibit 11: Clustered Robust OLS Forest Plot + ML Lollipop/Bar Benchmark (Zero-overlap layout!)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.9), gridspec_kw={"width_ratios": [1.12, 1.0]})

    ols_p = ols_df[ols_df["term"] != "const"].copy()
    name_map = {
        "is_high_income": "高收入 ($100k+ vs 低)",
        "is_mid_income": "中等收入 ($50k-$99k)",
        "is_age_35_54": "年龄 35–54 岁",
        "is_age_55_plus": "年龄 55 岁以上",
        "is_hh_3plus": "家庭规模 ≥ 3 人",
        "is_q3": "Q3 返校/Prime 季",
        "is_q4": "Q4 假日大促季",
        "is_covid_surge": "COVID 激增期",
        "is_post_surge": "后疫情常态期",
        "log1p_total_q_lines": "当季活跃度 log1p(行)",
    }
    ols_p["label"] = ols_p["term"].map(lambda t: name_map.get(t, t))
    ols_p = ols_p.iloc[::-1]
    yo = np.arange(len(ols_p))
    ax1.axvline(0, color=MCK_INK, ls="--", lw=1.0, zorder=1)
    for idx_i, (_, r) in enumerate(ols_p.iterrows()):
        col = MCK_BLUE if (r["p_value"] < 0.05 and r["coef"] > 0) else (MCK_ORANGE if r["p_value"] < 0.05 else MCK_GRAY)
        ax1.errorbar(r["coef"], idx_i, xerr=[[r["coef"] - r["ci95_low"]], [r["ci95_high"] - r["coef"]]],
                     fmt="o", color=col, ecolor=col, capsize=3, lw=1.8, ms=6.0, zorder=4)
        if r["coef"] < 0 and r["ci95_high"] < 0.015:
            ax1.text(r["ci95_low"] - 0.014, idx_i, f"{r['coef']:+.3f}", ha="right", va="center",
                     fontsize=7.8, fontweight="bold" if r["p_value"] < 0.05 else "normal", color=col)
        else:
            ax1.text(r["ci95_high"] + 0.014, idx_i, f"{r['coef']:+.3f}", ha="left", va="center",
                     fontsize=7.8, fontweight="bold" if r["p_value"] < 0.05 else "normal", color=col)
    ax1.set_yticks(yo)
    ax1.set_yticklabels(ols_p["label"], fontsize=8.3)
    ax1.set_xlim(-0.24, 0.58)
    ax1.set_xlabel("回归系数与 95% 用户聚类稳健置信区间（零线为基准）")
    ax1.set_title("A. 家居收纳季度支出 log1p(S) 聚类稳健回归", loc="left", pad=22)
    _clean_axes(ax1, "x")

    ml_test = ml_df[ml_df["split"].str.contains("Test")].copy()
    xm = np.arange(len(ml_test))
    ax2.bar(xm - 0.18, ml_test["roc_auc"], width=0.32, color=MCK_INK, zorder=3, label="ROC-AUC")
    ax2.bar(xm + 0.18, ml_test["pr_auc"], width=0.32, color=MCK_CYAN, zorder=3, label="PR-AUC")
    ax2_r = ax2.twinx()
    ax2_r.plot(xm, ml_test["brier_score"], color=MCK_ORANGE, marker="D", ms=6.5, lw=2.2, zorder=5, label="Brier 校准误差（越低越佳）")
    ax2_r.set_ylim(0, 0.85)
    ax2_r.set_ylabel("Brier Score（概率校准误差）", color=MCK_ORANGE)
    ax2_r.spines["top"].set_visible(False)
    for idx_i, (_, r) in enumerate(ml_test.iterrows()):
        ax2.text(idx_i - 0.18, r["roc_auc"] + 0.012, f"{r['roc_auc']:.3f}", ha="center", fontsize=7.9, fontweight="bold", color=MCK_INK)
        ax2.text(idx_i + 0.18, r["pr_auc"] + 0.012, f"{r['pr_auc']:.3f}", ha="center", fontsize=7.9, fontweight="bold", color=MCK_BLUE)
        if idx_i > 0:
            ax2_r.text(
                idx_i, r["brier_score"] + 0.032, f"{r['brier_score']:.3f}",
                ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=MCK_ORANGE,
                bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.88),
                zorder=6,
            )
    ax2.set_xticks(xm)
    ax2.set_xticklabels(["Naive基线", "Logistic\n(时间测试)", "HistGBDT\n(时间测试)", "Logistic\n(未见用户)"], fontsize=8.2)
    ax2.set_ylim(0.50, 1.08)
    ax2.set_ylabel("AUC 分类评估指标")
    ax2.set_title("B. 未来 90 天复购预测：AUC 柱图 + Brier 折线混合", loc="left", pad=22)
    _clean_axes(ax2, "y")
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(
        h1 + h2, l1 + l2,
        loc="upper center", bbox_to_anchor=(0.48, 1.09),
        ncol=3, fontsize=7.8, frameon=False, columnspacing=1.0, handletextpad=0.45,
    )

    fig.subplots_adjust(top=0.76, bottom=0.16, wspace=0.30)
    _mck_header(fig, "Exhibit 11｜基准线森林图 + 双轴柱折混合验证图 (Inference & ML Benchmark)",
                "高收入与后疫情期对家居收纳支出呈显著正向关联；简约 Logistic 校准误差直降 90%",
                "左：79,472 买家-季度聚类稳健 OLS（Max VIF=1.35）；右：严格时间切分 90 天复购模型对比（零泄漏）")
    _mck_footer(fig, "Source: Open E-commerce 1.0｜Note: OLS 反映样本内关联非因果；ML 标签为观察购买非真实流失")
    generated.append(_save(fig, out_dir / "fig11_statistical_ml_validation.png"))

    # =========================================================================
    # Exhibit 12: McKinsey Unit Economics Waterfall (C3) + 100% Stacked Cost Structure Bars (C1-C5) (05.webp bottom-right!)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.7), gridspec_kw={"width_ratios": [1.08, 1.0]})

    # Left: McKinsey Signature Waterfall for #1 Candidate C3
    c3_b = scen_df[(scen_df["candidate_id"] == "C3") & (scen_df["scenario"] == "Base")].iloc[0]
    wf_labels = ["目标售价", "退货折让", "期望净收", "到岸成本", "平台佣金", "FBA履约", "广告TACOS", "退损/仓/汇", "单件贡献"]
    wf_vals = [
        c3_b["price_usd"],
        -(c3_b["price_usd"] - c3_b["expected_net_rev_usd"]),
        c3_b["expected_net_rev_usd"],
        -c3_b["kept_landed_cost_usd"],
        -c3_b["expected_referral_fee_usd"],
        -c3_b["fba_total_fee_usd"],
        -c3_b["ad_spend_usd"],
        -(c3_b["return_loss_and_proc_usd"] + c3_b["storage_inbound_usd"] + c3_b["fx_payout_fee_usd"]),
        c3_b["unit_contribution_usd"],
    ]
    bots = [0.0]
    run = c3_b["price_usd"]
    for i in range(1, len(wf_vals)):
        if i in (2, 8):
            bots.append(0.0)
            run = wf_vals[i]
        else:
            run += wf_vals[i]
            bots.append(run)
    w_cols = [MCK_INK, MCK_ORANGE, MCK_NAVY, MCK_SLATE, MCK_CYAN, MCK_SKY, MCK_ORANGE, "#cbd5e1", MCK_BLUE]
    xwf = np.arange(len(wf_labels))
    heights = [abs(v) for v in wf_vals]
    ax1.bar(xwf, heights, bottom=bots, color=w_cols, width=0.58, zorder=3)
    for i, (b, h, v) in enumerate(zip(bots, heights, wf_vals)):
        lbl = f"${v:.2f}" if i in (0, 2, 8) else f"-${abs(v):.2f}"
        ax1.text(i, b + h + 0.55, lbl, ha="center", va="bottom", fontsize=7.6,
                 fontweight="bold" if i in (0, 2, 8) else "normal",
                 color=MCK_BLUE if i == 8 else MCK_INK)
    ax1.set_xticks(xwf)
    ax1.set_xticklabels(wf_labels, rotation=28, ha="right", fontsize=7.9)
    ax1.set_ylim(0, 35.5)
    ax1.set_ylabel("美元 / 件 (USD)")
    ax1.set_title(f"A. C3 抽屉盒 6 件嵌套装单件经济瀑布（贡献率 {c3_b['contribution_margin_pct']*100:.1f}%）", loc="left", pad=8)
    _clean_axes(ax1, "y")

    # Right: 100% Stacked Horizontal Bar of Net Revenue Allocation across C2, C1, C3, C4, C5
    b_df = scen_df[scen_df["scenario"] == "Base"].set_index("candidate_id").loc[["C5", "C4", "C3", "C1", "C2"]]
    yc = np.arange(len(b_df))
    lbl_c = {"C2": "C2 挂钩 ($21.99)", "C1": "C1 收纳袋 ($27.99)", "C3": "C3 抽屉盒 ($29.99)", "C4": "C4 衣架 ($27.49)", "C5": "C5 密封罐 ($29.99)"}
    nr = b_df["expected_net_rev_usd"]
    p_landed = b_df["kept_landed_cost_usd"] * 100 / nr
    p_plat = (b_df["expected_referral_fee_usd"] + b_df["fba_total_fee_usd"] + b_df["storage_inbound_usd"]) * 100 / nr
    p_ads = b_df["ad_spend_usd"] * 100 / nr
    p_ret = (b_df["return_loss_and_proc_usd"] + b_df["fx_payout_fee_usd"]) * 100 / nr
    p_cm = np.maximum(b_df["contribution_margin_pct"] * 100, 0)

    ax2.barh(yc, p_cm, color=MCK_BLUE, height=0.52, label="单件边际贡献率 (%)")
    ax2.barh(yc, p_landed, left=p_cm, color=MCK_INK, height=0.52, label="到岸采购+头程关税")
    ax2.barh(yc, p_plat, left=p_cm + p_landed, color=MCK_CYAN, height=0.52, label="佣金+FBA+仓储")
    ax2.barh(yc, p_ads, left=p_cm + p_landed + p_plat, color=MCK_ORANGE, height=0.52, label="广告 TACOS")
    ax2.barh(yc, p_ret, left=p_cm + p_landed + p_plat + p_ads, color="#cbd5e1", height=0.52, label="退损+结汇")
    ax2.axvline(18.0, color=MCK_ORANGE, ls="--", lw=1.6, zorder=6)
    ax2.text(18.8, 4.42, "18% 贡献率红线", fontsize=7.8, fontweight="bold", color=MCK_ORANGE)
    for idx_i, (cid, r) in enumerate(b_df.iterrows()):
        cm_real = r["contribution_margin_pct"] * 100
        if cm_real >= 12:
            ax2.text(cm_real * 0.5, idx_i, f"{cm_real:.1f}%", ha="center", va="center", fontsize=8.0, fontweight="bold", color="white")
        else:
            ax2.text(1.5, idx_i, f"{cm_real:.1f}%", ha="left", va="center", fontsize=7.8, fontweight="bold", color=MCK_ORANGE if cm_real < 0 else "white")
    ax2.set_yticks(yc)
    ax2.set_yticklabels([lbl_c[cid] for cid in b_df.index], fontsize=8.3, fontweight="bold")
    ax2.set_xlim(0, 108)
    ax2.set_xlabel("占单件期望净收入比例 (%)")
    ax2.set_title("B. 五候选净收入成本结构堆叠与 18% 红线对比", loc="left", pad=8)
    _clean_axes(ax2, "x")
    ax2.legend(loc="lower center", bbox_to_anchor=(0.48, -0.36), ncol=3, fontsize=7.5)

    fig.subplots_adjust(top=0.79, bottom=0.27, wspace=0.34)
    _mck_header(fig, "Exhibit 12｜麦肯锡单品经济瀑布图 + 100% 成本结构堆叠图",
                "锚定 P75 多件套装后 C2/C1/C3 稳过 18% 贡献率红线，C4/C5 被 FBA 抛重与成本击穿",
                "基准情景：FX=6.66、关税 25%、佣金 15%($0.30保底)、FBA 含 3.5% 燃油附加（情景假设，非真实经营业绩）")
    _mck_footer(fig, "Source: Native Excel 16.0 Model (894 formulas, $0.0000 diff vs Python)｜Evidence: observed_snapshot / assumption")
    generated.append(_save(fig, out_dir / "fig12_unit_economics_structure.png"))

    # =========================================================================
    # Exhibit 13: 13-Week Working Capital Area/Line + Dual 2D Sensitivity Heatmaps (Price×COGS & FX×TACOS)
    # =========================================================================
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(11.8, 4.3), gridspec_kw={"width_ratios": [1.28, 1.0, 1.0]})

    pal_wc = {"C1": MCK_CYAN, "C2": MCK_BLUE, "C3": MCK_INK, "C4": MCK_SLATE, "C5": MCK_ORANGE}
    for cid in ["C3", "C1", "C2", "C4", "C5"]:
        sub = cf_df[cf_df["candidate_id"] == cid]
        ax1.plot(sub["week"], sub["cumulative_cash_usd"] / 1e3, lw=2.0 if cid in ("C3", "C1", "C2") else 1.4,
                 ls="-" if cid in ("C3", "C1", "C2") else "--", marker="o", ms=3.0, color=pal_wc[cid],
                 label=f"{cid} (${-sub['cumulative_cash_usd'].min()/1e3:.1f}K)")
    ax1.axhline(-12.0, color=MCK_ORANGE, ls="--", lw=1.4)
    ax1.text(1.3, -11.3, "预算红线 -$12K", fontsize=7.6, fontweight="bold", color=MCK_ORANGE)
    ax1.axvspan(1, 7.5, color="#f1f5f9", alpha=0.85, zorder=0)
    ax1.text(4.2, -9.2, "生产+海运\n(W1–W7 无回款)", ha="center", fontsize=7.3, color="#64748b")
    ax1.set_xticks(range(1, 14, 2))
    ax1.set_xticklabels([f"W{w}" for w in range(1, 14, 2)])
    ax1.set_ylim(-13.0, 0.8)
    ax1.yaxis.set_major_formatter(mtick.FormatStrFormatter("$%.0fK"))
    ax1.set_ylabel("累积净现金流（千美元）")
    ax1.set_title("A. 13 周现金轨迹与峰值", loc="left", pad=8)
    _clean_axes(ax1, "y")
    ax1.legend(loc="lower right", fontsize=7.1, ncol=2)

    # Heatmap B: Price x COGS CNY
    sa = sens_df[sens_df["grid"] == "Price_x_COGS_CNY"].pivot(index="row_param", columns="col_param", values="unit_contribution_usd")
    ax2.imshow(sa.values, cmap="YlGnBu", aspect="auto", vmin=0.5, vmax=9.0)
    ax2.set_xticks(np.arange(sa.shape[1]))
    ax2.set_xticklabels([f"¥{int(c)}" for c in sa.columns], fontsize=7.6)
    ax2.set_yticks(np.arange(sa.shape[0]))
    ax2.set_yticklabels([f"${p:.0f}" for p in sa.index], fontsize=7.6)
    ax2.set_xlabel("采购成本 (CNY)")
    ax2.set_ylabel("目标售价 (USD)")
    for i in range(sa.shape[0]):
        for j in range(sa.shape[1]):
            v = sa.values[i, j]
            tc = "white" if v >= 5.5 else MCK_INK
            ax2.text(j, i, f"${v:.1f}", ha="center", va="center", fontsize=7.6, fontweight="bold" if (i == 2 and j == 2) else "normal", color=tc)
    ax2.add_patch(mpatches.Rectangle((1.5, 1.5), 1, 1, fill=False, edgecolor=MCK_ORANGE, lw=2.0))
    ax2.set_title("B. C3 售价 × 采购成本", loc="left", pad=8)

    # Heatmap C: FX x TACOS
    sb = sens_df[sens_df["grid"] == "FX_x_TACOS"].pivot(index="row_param", columns="col_param", values="unit_contribution_usd")
    ax3.imshow(sb.values, cmap="YlGnBu", aspect="auto", vmin=0.5, vmax=7.5)
    ax3.set_xticks(np.arange(sb.shape[1]))
    ax3.set_xticklabels([f"{int(c)}%" for c in sb.columns], fontsize=7.6)
    ax3.set_yticks(np.arange(sb.shape[0]))
    ax3.set_yticklabels([f"{fx:.2f}" for fx in sb.index], fontsize=7.6)
    ax3.set_xlabel("广告费率 TACOS")
    ax3.set_ylabel("汇率 FX (CNY/USD)")
    for i in range(sb.shape[0]):
        for j in range(sb.shape[1]):
            v = sb.values[i, j]
            tc = "white" if v >= 4.8 else MCK_INK
            ax3.text(j, i, f"${v:.1f}", ha="center", va="center", fontsize=7.6, fontweight="bold" if (i == 2 and j == 2) else "normal", color=tc)
    ax3.add_patch(mpatches.Rectangle((1.5, 1.5), 1, 1, fill=False, edgecolor=MCK_ORANGE, lw=2.0))
    ax3.set_title("C. C3 汇率 × TACOS", loc="left", pad=8)

    fig.subplots_adjust(top=0.79, bottom=0.16, wspace=0.30)
    _mck_header(fig, "Exhibit 13｜13 周营运资金轨迹 + 双二维敏感性热力图 (Working Capital & Sensitivity)",
                "C3/C1/C2 合并资金峰值 $10.3K 低于预算红线；橙框基准点在汇率 6.20 + TACOS 22% 下仍守正贡献",
                "左：13 周累积现金流（第 9 周达峰值）；中/右：C3 单件边际贡献 ($) 二维敏感性热力矩阵（橙框为基准情景）")
    _mck_footer(fig, "Source: Excel WorkingCapital & Sensitivity Sheets (Native COM Verified)｜Evidence: assumption")
    generated.append(_save(fig, out_dir / "fig13_working_capital_sensitivity.png"))

    write_run_manifest(
        cfg,
        stage="charts_mckinsey",
        status="PASS",
        started_at=started,
        metrics={"chart_count": len(generated)},
        outputs=[f"assets/charts/{g}" for g in generated],
    )
    return generated
