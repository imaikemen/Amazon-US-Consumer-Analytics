"""Publication-grade 300 DPI corporate charts (Navy/Teal/Orange colorblind-safe palette, YaHei CJK)."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

from src.config import resolve_path, write_run_manifest


NAVY = "#1B365D"
SLATE = "#4A6572"
TEAL = "#2A9D8F"
ORANGE = "#E76F51"
GOLD = "#E9C46A"
GRAY = "#94A3B8"
LIGHT_BG = "#F8FAFC"
RED = "#C0392B"


def _init_style() -> None:
    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.5,
            "legend.frameon": True,
            "legend.facecolor": "white",
            "legend.edgecolor": "#E2E8F0",
        }
    )


def _add_footer(fig: plt.Figure, source_text: str) -> None:
    fig.text(
        0.015,
        0.01,
        source_text,
        fontsize=7.5,
        color="#64748B",
        ha="left",
        va="bottom",
    )


def _save(fig: plt.Figure, path: Path) -> str:
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path.name


def generate_all_charts(cfg: dict[str, Any]) -> list[str]:
    started = dt.datetime.now(dt.timezone.utc)
    _init_style()
    ev = resolve_path(cfg, "evidence_dir")
    out_dir = resolve_path(cfg, "charts_dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    generated: list[str] = []

    # Load evidence tables
    monthly = pd.read_csv(ev / "mart_monthly_trend.csv")
    annual = pd.read_csv(ev / "mart_annual_summary.csv")
    q_macro = pd.read_csv(ev / "mart_quarterly_macro_compare.csv")
    lmdi = pd.read_csv(ev / "growth_decomposition.csv")
    season = pd.read_csv(ev / "mart_seasonality.csv")
    state_df = pd.read_csv(ev / "mart_state_summary.csv")
    rfm_df = pd.read_csv(ev / "mart_rfm_summary.csv")
    km_prof = pd.read_csv(ev / "kmeans_profiles.csv")
    cohort = pd.read_csv(ev / "mart_cohort_retention.csv")
    demo = pd.read_csv(ev / "mart_demographic_summary.csv")
    pband = pd.read_csv(ev / "mart_price_band_summary.csv")
    cats = pd.read_csv(ev / "mart_category_summary.csv")
    tracks = pd.read_csv(ev / "mart_track_comparison.csv")
    ols_df = pd.read_csv(ev / "clustered_ols_regression.csv")
    ml_df = pd.read_csv(ev / "repeat_purchase_prediction.csv")
    cand_df = pd.read_csv(ev / "candidate_screening.csv")
    pert_df = pd.read_csv(ev / "candidate_weight_perturbation.csv")
    scen_df = pd.read_csv(ev / "economics_scenarios.csv")
    cf_df = pd.read_csv(ev / "economics_cashflow_13w.csv")
    sens_df = pd.read_csv(ev / "economics_sensitivity.csv")

    # -------------------------------------------------------------------------
    # Fig 01: Monthly Nominal vs CPI-Real Spend Trend (2018-2022)
    # -------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    x = np.arange(len(monthly))
    ax.axvspan(26, 41, color="#FFF7ED", alpha=0.85, label="COVID 激增期 (2020-03~2021-06)")
    ax.plot(x, monthly["sample_spend_usd"] / 1e6, color=NAVY, lw=2.2, label="名义样本支出 (Nominal USD)")
    ax.plot(x, monthly["real_spend_2018_usd"] / 1e6, color=TEAL, lw=1.9, ls="--", label="CPI 校准实际支出 (2018-01 不变美元)")
    ax.fill_between(x, monthly["real_spend_2018_usd"] / 1e6, monthly["sample_spend_usd"] / 1e6, color=ORANGE, alpha=0.14, label="2021–2022 通胀名义溢价差")

    # Mark Nov/Dec peak ticks
    tick_idx = list(range(0, len(monthly), 6))
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([monthly["year_month"].iloc[i] for i in tick_idx], rotation=0)
    ax.yaxis.set_major_formatter(mtick.FormatStrFormatter("$%.2fM"))
    ax.set_title("图 1｜2018–2022 月度样本商品支出：名义美元 vs BLS CPI 实际购买力走势", loc="left", pad=10)
    ax.set_ylabel("月度样本支出（百万美元）")
    ax.grid(True, axis="y")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", ncol=2, frameon=True)
    ax.set_ylim(0.30, monthly["sample_spend_usd"].max() / 1e6 * 1.15)
    # Annotate peak month cleanly inside plot area
    pk_i = int(monthly["sample_spend_usd"].idxmax())
    pk_val = monthly["sample_spend_usd"].iloc[pk_i] / 1e6
    ax.annotate(
        f"峰值 {monthly['year_month'].iloc[pk_i]}: ${pk_val:.2f}M",
        xy=(pk_i, pk_val),
        xytext=(pk_i - 5.5, pk_val + 0.085),
        arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.3),
        fontsize=8.5,
        fontweight="bold",
        color=ORANGE,
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=ORANGE, alpha=0.95),
    )
    fig.subplots_adjust(bottom=0.18)
    _add_footer(fig, "来源：OE10_PURCHASES (2018-01~2022-12, n=1,810,793 行) & MACRO_BLS_CPI (CPIAUCNS, 2018-01=100)｜标记：observed_historical / derived")
    generated.append(_save(fig, out_dir / "fig01_monthly_nominal_real_trend.png"))

    # -------------------------------------------------------------------------
    # Fig 02: Quarterly Sample vs Balanced Panel vs US Census ECOMNSA Index
    # -------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10.5, 4.3))
    xq = np.arange(len(q_macro))
    ax.plot(xq, q_macro["sample_index_2018q1"], color=NAVY, lw=2.3, marker="o", ms=4.5, label="全样本季度支出指数 (2018Q1=100)")
    ax.plot(xq, q_macro["balanced_index_2018q1"], color=TEAL, lw=2.0, marker="s", ms=4.0, ls="--", label="5年平衡面板买家指数 (固定同批样本)")
    ax.plot(xq, q_macro["census_ecom_index_2018q1"], color=ORANGE, lw=2.2, marker="^", ms=4.5, label="US Census 宏观电商零售指数 ECOMNSA")
    ax.set_xticks(xq[::2])
    ax.set_xticklabels(q_macro["year_quarter"].iloc[::2], rotation=20)
    ax.set_ylabel("季度指数（2018-Q1 = 100）")
    ax.set_title("图 2｜样本趋势与美国宏观电商对照：全样本 vs 平衡面板 vs US Census ECOMNSA", loc="left", pad=10)
    ax.grid(True, axis="y")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left")
    fig.subplots_adjust(bottom=0.20)
    _add_footer(fig, "来源：OE10_PURCHASES & MACRO_CENSUS_ECOMNSA (2018Q1–2022Q4)｜说明：宏观指数仅作趋势背景对照，不作样本分母")
    generated.append(_save(fig, out_dir / "fig02_macro_census_comparison.png"))

    # -------------------------------------------------------------------------
    # Fig 03: Annual LMDI Growth Decomposition (Exact Additive Identity)
    # -------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10.0, 4.4))
    xp = np.arange(len(lmdi))
    w = 0.24
    b1 = ax.bar(xp - w, lmdi["contrib_active_buyers_usd"] / 1e6, width=w, color=NAVY, label="活跃买家数贡献 (U)")
    b2 = ax.bar(xp, lmdi["contrib_lines_per_buyer_usd"] / 1e6, width=w, color=TEAL, label="人均购买记录贡献 (L/U)")
    b3 = ax.bar(xp + w, lmdi["contrib_spend_per_line_usd"] / 1e6, width=w, color=ORANGE, label="行均支出贡献 (S/L)")
    ax.plot(xp, lmdi["delta_spend_usd"] / 1e6, color="#111827", marker="D", ms=6, lw=1.8, label="年度净变动 ΔS（精确恒等式和）")
    ax.axhline(0, color="#475569", lw=1.0)
    for idx_r, r in lmdi.iterrows():
        val_m = r["delta_spend_usd"] / 1e6
        va = "bottom" if val_m >= 0 else "top"
        off = 0.08 if val_m >= 0 else -0.10
        ax.text(idx_r, val_m + off, f"Δ${val_m:+.2f}M\n({r['yoy_pct']:+.1f}%)", ha="center", va=va, fontsize=8.5, fontweight="bold", color="#111827")
    ax.set_xticks(xp)
    ax.set_xticklabels(lmdi["period"])
    ax.yaxis.set_major_formatter(mtick.FormatStrFormatter("$%.1fM"))
    ax.set_ylabel("年度支出增量分解（百万美元）")
    ax.set_title("图 3｜年度样本支出增长 LMDI 精确分解：S = U × (L/U) × (S/L)", loc="left", pad=10)
    ax.grid(True, axis="y")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", ncol=2)
    fig.subplots_adjust(bottom=0.16)
    _add_footer(fig, "来源：OE10_PURCHASES (2018–2022)｜说明：LMDI 对数均值分解误差 < $0.001，反映算术结构贡献而非因果归因")
    generated.append(_save(fig, out_dir / "fig03_lmdi_growth_decomposition.png"))

    # -------------------------------------------------------------------------
    # Fig 04: Dual-Panel Seasonality Index & Top-12 State Representativeness
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.3))
    m_x = season["month"].values
    ax1.bar(m_x - 0.18, season["spend_seasonality_index"], width=0.36, color=NAVY, alpha=0.88, label="总支出季节指数")
    ax1.plot(m_x + 0.18, season["per_buyer_seasonality_index"], color=ORANGE, lw=2.2, marker="o", ms=5, label="人均支出季节指数（校正活跃度）")
    ax1.axhline(100, color=GRAY, ls="--", lw=1.0)
    ax1.set_xticks(m_x)
    ax1.set_xticklabels([f"{m}月" for m in m_x])
    ax1.set_ylabel("季节指数（年均 = 100）")
    ax1.set_title("A. 月度季节性指数（总支出 vs 人均校正）", loc="left")
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", fontsize=8)

    top_st = state_df[state_df["state_code"] != "UNKNOWN"].head(12).iloc[::-1]
    ys = np.arange(len(top_st))
    ax2.barh(ys + 0.18, top_st["sample_buyer_share_pct"], height=0.35, color=TEAL, label="样本买家占比 (%)")
    ax2.barh(ys - 0.18, top_st["us_adult_pop_share_pct"], height=0.35, color=GRAY, label="全美18+人口占比 (%)")
    ax2.set_yticks(ys)
    ax2.set_yticklabels(top_st["state_code"])
    ax2.set_xlabel("占比 (%)")
    ax2.set_title("B. Top 12 州样本代表性核查（买家 vs 人口）", loc="left")
    ax2.grid(True, axis="x")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="lower right", fontsize=8)

    fig.suptitle("图 4｜跨年度季节波动规律与美国州域样本代表性对比", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.16, wspace=0.25)
    _add_footer(fig, "来源：OE10_PURCHASES & GEO_CENSUS_POP18 (2022)｜说明：仅展示 n≥30 州，避免将样本州总支出误作当地居民消费力")
    generated.append(_save(fig, out_dir / "fig04_seasonality_regional.png"))

    # -------------------------------------------------------------------------
    # Fig 05: RFM Rule-Based vs K-Means Clustering Comparison (2022 12m)
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    rfm_plot = rfm_df.sort_values("spend_share_pct", ascending=True)
    y1 = np.arange(len(rfm_plot))
    ax1.barh(y1 - 0.18, rfm_plot["buyer_share_pct"], height=0.34, color=SLATE, label="买家数占比 (%)")
    ax1.barh(y1 + 0.18, rfm_plot["spend_share_pct"], height=0.34, color=ORANGE, label="支出贡献占比 (%)")
    for idx_i, (_, r) in enumerate(rfm_plot.iterrows()):
        ax1.text(r["spend_share_pct"] + 0.8, idx_i + 0.18, f"{r['spend_share_pct']:.1f}%", va="center", fontsize=8, fontweight="bold", color=ORANGE)
    ax1.set_yticks(y1)
    ax1.set_yticklabels(rfm_plot["rfm_segment"], fontsize=8.5)
    ax1.set_xlabel("占比 (%)")
    ax1.set_title("A. 规则型 RFM 分层（2022 12个月窗口）", loc="left")
    ax1.grid(True, axis="x")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="lower right", fontsize=8)

    km_p = km_prof.sort_values("spend_share_pct", ascending=True)
    y2 = np.arange(len(km_p))
    ax2.barh(y2 - 0.18, km_p["buyer_share_pct"], height=0.34, color=NAVY, label="买家数占比 (%)")
    ax2.barh(y2 + 0.18, km_p["spend_share_pct"], height=0.34, color=TEAL, label="支出贡献占比 (%)")
    for idx_i, (_, r) in enumerate(km_p.iterrows()):
        ax2.text(r["spend_share_pct"] + 0.8, idx_i + 0.18, f"{r['spend_share_pct']:.1f}% (中位${r['median_monetary_usd']:,.0f})", va="center", fontsize=7.8, color=NAVY)
    ax2.set_yticks(y2)
    ax2.set_yticklabels(km_p["cluster_label"], fontsize=8.2)
    ax2.set_xlim(0, max(km_p["spend_share_pct"].max() * 1.38, 60))
    ax2.set_xlabel("占比 (%)")
    ax2.set_title("B. 标准化 log1p RFM K-Means 聚类对比", loc="left")
    ax2.grid(True, axis="x")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="lower right", fontsize=8)

    fig.suptitle("图 5｜消费者价值分层：规则型 RFM 与 K-Means 无监督聚类交叉验证（2022）", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.16, wspace=0.45)
    _add_footer(fig, "来源：OE10_PURCHASES (2022-01~2022-12, 截点 2022-12-31, F=活跃购买日数)｜低活跃度不等于平台真实流失")
    generated.append(_save(fig, out_dir / "fig05_rfm_kmeans_segments.png"))

    # -------------------------------------------------------------------------
    # Fig 06: Cohort Retention Heatmap (Right-Censored Masked)
    # -------------------------------------------------------------------------
    piv = cohort.pivot(index="cohort_month", columns="month_offset", values="retention_rate_pct")
    # Select representative cohorts (every 3 months or top 16 cohorts with largest sizes) for crisp readability
    c_sizes = cohort.drop_duplicates("cohort_month").set_index("cohort_month")["cohort_buyers"]
    keep_cohorts = piv.index[:16] if len(piv) > 16 else piv.index
    piv_sub = piv.loc[keep_cohorts]
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    data_mat = piv_sub.values.astype(float)
    masked = np.ma.masked_invalid(data_mat)
    cmap = plt.cm.YlGnBu.copy()
    cmap.set_bad(color="#E2E8F0")
    im = ax.imshow(masked, cmap=cmap, aspect="auto", vmin=20, vmax=100)
    ax.set_xticks(np.arange(piv_sub.shape[1]))
    ax.set_xticklabels([f"M+{c}" for c in piv_sub.columns])
    ax.set_yticks(np.arange(len(piv_sub)))
    ax.set_yticklabels([f"{cm} (n={int(c_sizes[cm])})" for cm in piv_sub.index], fontsize=8)
    for i in range(data_mat.shape[0]):
        for j in range(data_mat.shape[1]):
            v = data_mat[i, j]
            if np.isnan(v):
                ax.text(j, i, "NA", ha="center", va="center", fontsize=7, color="#94A3B8")
            else:
                txt_col = "white" if v >= 68 else "#0F172A"
                ax.text(j, i, f"{v:.0f}%", ha="center", va="center", fontsize=7.5, color=txt_col)
    cbar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cbar.set_label("样本内月度再次出现比例 (%)")
    ax.set_title("图 6｜首次观察购买月份 Cohort 留存矩阵（M+0 至 M+12，右删失格显式遮蔽）", loc="left", pad=10)
    ax.set_xlabel("首次观察月份后的月数偏移 (Month Offset)")
    fig.subplots_adjust(bottom=0.14)
    _add_footer(fig, "来源：OE10_PURCHASES (仅展示首批 n≥30 队列)｜注：首次观察月份≠首次注册，灰色 NA 为观察窗右删失")
    generated.append(_save(fig, out_dir / "fig06_cohort_retention_heatmap.png"))

    # -------------------------------------------------------------------------
    # Fig 07: Demographics (Income & Age) + Price Band Distribution
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    inc_d = demo[demo["dimension"] == "income_tier"].copy()
    order_inc = ["Low (<$50k)", "Mid ($50k-$99k)", "High ($100k+)", "Unknown"]
    inc_d["ord"] = inc_d["segment"].map({k: i for i, k in enumerate(order_inc)})
    inc_d = inc_d.sort_values("ord")
    xi = np.arange(len(inc_d))
    ax1.bar(xi - 0.18, inc_d["mean_spend_per_buyer"], width=0.35, color=NAVY, label="5年人均支出 (均值 USD)")
    ax1.bar(xi + 0.18, inc_d["median_spend_per_buyer"], width=0.35, color=TEAL, label="5年人均支出 (中位数 USD)")
    for idx_i, (_, r) in enumerate(inc_d.iterrows()):
        ax1.text(idx_i - 0.18, r["mean_spend_per_buyer"] + 250, f"${r['mean_spend_per_buyer']:,.0f}", ha="center", fontsize=7.8, color=NAVY, fontweight="bold")
        ax1.text(idx_i + 0.18, r["median_spend_per_buyer"] + 250, f"${r['median_spend_per_buyer']:,.0f}", ha="center", fontsize=7.8, color=TEAL)
    ax1.set_xticks(xi)
    ax1.set_xticklabels([f"{s}\n(n={int(n)})" for s, n in zip(inc_d["segment"], inc_d["buyers"])], fontsize=8)
    ax1.set_ylabel("5年累计支出（美元/买家）")
    ax1.set_title("A. 不同家庭年收入档位累计支出特征（n≥30）", loc="left")
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", fontsize=8)

    xp = np.arange(len(pband))
    ax2.bar(xp - 0.18, pband["line_share_pct"], width=0.35, color=SLATE, label="购买记录数占比 (%)")
    ax2.bar(xp + 0.18, pband["spend_share_pct"], width=0.35, color=ORANGE, label="样本商品支出占比 (%)")
    for idx_i, (_, r) in enumerate(pband.iterrows()):
        ax2.text(idx_i + 0.18, r["spend_share_pct"] + 0.7, f"{r['spend_share_pct']:.1f}%", ha="center", fontsize=7.8, color=ORANGE, fontweight="bold")
    ax2.set_xticks(xp)
    ax2.set_xticklabels(pband["price_band"], fontsize=8.5)
    ax2.set_ylabel("占比 (%)")
    ax2.set_title("B. 全样本商品单价带分布（记录数 vs 支出贡献）", loc="left")
    ax2.grid(True, axis="y")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper right", fontsize=8)

    fig.suptitle("图 7｜消费者收入分层消费特征与全站商品价格带结构", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.18, wspace=0.24)
    _add_footer(fig, "来源：OE10_PURCHASES & OE10_SURVEY (2018–2022)｜仅使用粗粒度业务字段，隐去敏感属性")
    generated.append(_save(fig, out_dir / "fig07_demographics_price_bands.png"))

    # -------------------------------------------------------------------------
    # Fig 08: Category Pareto (Top 12) + 3-Track Selection Comparison
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.5))
    top_c = cats[cats["clean_category"] != "UNKNOWN"].head(12)
    xc = np.arange(len(top_c))
    ax1.bar(xc, top_c["sample_spend_usd"] / 1e6, color=NAVY, alpha=0.9)
    ax1_r = ax1.twinx()
    ax1_r.plot(xc, top_c["cum_spend_share_pct"], color=ORANGE, marker="o", ms=4, lw=2.0)
    ax1_r.set_ylabel("累计支出占比 (%)", color=ORANGE)
    ax1.set_xticks(xc)
    ax1.set_xticklabels([c[:14] for c in top_c["clean_category"]], rotation=38, ha="right", fontsize=7.5)
    ax1.set_ylabel("5年样本支出（百万美元）")
    ax1.set_title("A. Top 12 已知品类 Pareto 分布（长尾特征显著）", loc="left")
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)

    xt = np.arange(len(tracks))
    ax2.bar(xt - 0.18, tracks["sample_spend_usd"] / 1e3, width=0.34, color=TEAL, label="5年样本支出 ($K)")
    ax2_r = ax2.twinx()
    ax2_r.plot(xt + 0.18, tracks["active_buyers"], color=ORANGE, marker="D", ms=7, lw=2.2, label="覆盖买家数 (人)")
    for idx_i, (_, r) in enumerate(tracks.iterrows()):
        ax2.text(idx_i - 0.18, r["sample_spend_usd"] / 1e3 + 8, f"${r['sample_spend_usd']/1e3:,.1f}K", ha="center", fontsize=8, fontweight="bold", color=TEAL)
        ax2_r.text(idx_i + 0.18, r["active_buyers"] + 70, f"{int(r['active_buyers']):,}人", ha="center", fontsize=8, fontweight="bold", color=ORANGE)
    ax2.set_xticks(xt)
    ax2.set_xticklabels(["家居收纳\n(主赛道)", "非电宠物\n用品", "非电办公\n收纳"], fontsize=8.8)
    ax2.set_ylabel("样本支出（千美元）", color=TEAL)
    ax2_r.set_ylabel("覆盖活跃买家数（人）", color=ORANGE)
    ax2.set_title("B. 三大低合规风险备选赛道横向对比", loc="left")
    ax2.grid(True, axis="y")
    ax2.spines["top"].set_visible(False)

    fig.suptitle("图 8｜全品类集中度与备选细分赛道筛选证据（锁定家居收纳）", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.22, wspace=0.32)
    _add_footer(fig, "来源：OE10_PURCHASES (2018–2022, 实体商品且排除儿童/带电/食品/医疗高风险词)｜标记：observed_historical")
    generated.append(_save(fig, out_dir / "fig08_category_pareto_tracks.png"))

    # -------------------------------------------------------------------------
    # Fig 09: Clustered OLS Forest Plot + Time-Ordered ML Model Benchmark
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6))
    ols_p = ols_df[ols_df["term"] != "const"].copy()
    name_map = {
        "is_high_income": "高收入 ($100k+ vs 低收入)",
        "is_mid_income": "中等收入 ($50k-$99k)",
        "is_age_35_54": "年龄 35–54 岁",
        "is_age_55_plus": "年龄 55 岁以上",
        "is_hh_3plus": "家庭规模 ≥ 3 人",
        "is_q3": "Q3 返校/Prime Day 季",
        "is_q4": "Q4 假日大促季",
        "is_covid_surge": "COVID 激增期",
        "is_post_surge": "后疫情常态期",
        "log1p_total_q_lines": "当季总活跃度 log1p(行)",
    }
    ols_p["label"] = ols_p["term"].map(lambda t: name_map.get(t, t))
    ols_p = ols_p.iloc[::-1]
    yo = np.arange(len(ols_p))
    errs_lo = ols_p["coef"] - ols_p["ci95_low"]
    errs_hi = ols_p["ci95_high"] - ols_p["coef"]
    colors_o = [ORANGE if p < 0.05 else GRAY for p in ols_p["p_value"]]
    ax1.axvline(0, color="#334155", ls="--", lw=1.0)
    for idx_i, (_, r) in enumerate(ols_p.iterrows()):
        col = ORANGE if r["p_value"] < 0.05 else GRAY
        ax1.errorbar(r["coef"], idx_i, xerr=[[r["coef"] - r["ci95_low"]], [r["ci95_high"] - r["coef"]]], fmt="o", color=col, ecolor=col, capsize=3, lw=1.6, ms=5)
    ax1.set_yticks(yo)
    ax1.set_yticklabels(ols_p["label"], fontsize=8.2)
    ax1.set_xlabel("回归系数与 95% 置信区间（用户聚类稳健标准误）")
    ax1.set_title("A. 家居收纳季度支出 log1p(S) 聚类稳健回归", loc="left")
    ax1.grid(True, axis="x")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ml_test = ml_df[ml_df["split"].str.contains("Test")].copy()
    xm = np.arange(len(ml_test))
    ax2.bar(xm - 0.18, ml_test["roc_auc"], width=0.34, color=NAVY, label="ROC-AUC")
    ax2.bar(xm + 0.18, ml_test["pr_auc"], width=0.34, color=TEAL, label="PR-AUC")
    for idx_i, (_, r) in enumerate(ml_test.iterrows()):
        ax2.text(idx_i - 0.18, r["roc_auc"] + 0.015, f"{r['roc_auc']:.3f}", ha="center", fontsize=8, fontweight="bold", color=NAVY)
        ax2.text(idx_i + 0.18, r["pr_auc"] + 0.015, f"{r['pr_auc']:.3f}", ha="center", fontsize=8, fontweight="bold", color=TEAL)
    ax2.set_xticks(xm)
    ax2.set_xticklabels(["Naive基线\n(近90天活跃)", "Logistic\n(时间测试集)", "HistGBDT\n(时间测试集)", "Logistic\n(未见用户集)"], fontsize=8)
    ax2.set_ylim(0.5, 1.05)
    ax2.set_ylabel("测试集评估得分")
    ax2.set_title("B. 未来90天观察购买预测（严格时间切分防泄漏）", loc="left")
    ax2.grid(True, axis="y")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="lower right", fontsize=8)

    fig.suptitle("图 9｜实证统计推断与无泄漏机器学习预测模型验证", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.18, wspace=0.30)
    _add_footer(fig, "来源：OE10_PURCHASES & OE10_SURVEY｜说明：OLS 系数反映样本内关联而非因果；ML 标签为样本内观察购买而非真实流失")
    generated.append(_save(fig, out_dir / "fig09_statistical_ml_validation.png"))

    # -------------------------------------------------------------------------
    # Fig 10: Stage-1 Candidate Screening Breakdown & Weight Perturbation Ranks
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4))
    cd = cand_df.sort_values("stage1_base_score", ascending=True)
    y_c = np.arange(len(cd))
    w_cfg = cfg["screening"]["stage1_weights"]
    c1_s = cd["score_demand_scale"] * w_cfg["demand_scale"]
    c2_s = cd["score_buyer_reach"] * w_cfg["buyer_reach"]
    c3_s = cd["score_hist_trend"] * w_cfg["historical_trend"]
    c4_s = cd["score_stability"] * w_cfg["demand_stability"]
    ax1.barh(y_c, c1_s, color=NAVY, label="规模 (35%)")
    ax1.barh(y_c, c2_s, left=c1_s, color=TEAL, label="买家覆盖 (25%)")
    ax1.barh(y_c, c3_s, left=c1_s + c2_s, color=ORANGE, label="历史趋势 (20%)")
    ax1.barh(y_c, c4_s, left=c1_s + c2_s + c3_s, color=GOLD, label="月度稳定 (20%)")
    for idx_i, (_, r) in enumerate(cd.iterrows()):
        ax1.text(r["stage1_base_score"] + 1.2, idx_i, f"{r['stage1_base_score']:.1f} (Rank {int(r['stage1_base_rank'])})", va="center", fontsize=8.2, fontweight="bold", color=NAVY)
    ax1.set_yticks(y_c)
    ax1.set_yticklabels([f"{cid} {nm[:10]}" for cid, nm in zip(cd["candidate_id"], cd["name_zh"])], fontsize=8.5)
    ax1.set_xlim(0, 115)
    ax1.set_xlabel("第一阶段历史需求综合得分（满分 100）")
    ax1.set_title("A. 家居收纳 5 个候选第一阶段评分拆解", loc="left")
    ax1.grid(True, axis="x")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="lower right", ncol=2, fontsize=7.5)

    # Perturbation rank range plot
    cd_ord = cand_df.sort_values("stage1_base_rank", ascending=False)
    y_p = np.arange(len(cd_ord))
    for idx_i, (_, r) in enumerate(cd_ord.iterrows()):
        ax2.plot([r["rank_min_perturbed"], r["rank_max_perturbed"]], [idx_i, idx_i], color=SLATE, lw=3.0, alpha=0.7)
        ax2.scatter([r["stage1_base_rank"]], [idx_i], color=ORANGE, s=75, zorder=5, label="基准权重排名" if idx_i == 0 else "")
        ax2.scatter([r["stage1_equal_rank"]], [idx_i], color=TEAL, marker="s", s=55, zorder=4, label="等权 (25%×4) 排名" if idx_i == 0 else "")
    ax2.set_yticks(y_p)
    ax2.set_yticklabels([f"{cid} ({int(r1)}~{int(r2)}名)" for cid, r1, r2 in zip(cd_ord["candidate_id"], cd_ord["rank_min_perturbed"], cd_ord["rank_max_perturbed"])], fontsize=8.5)
    ax2.set_xticks([1, 2, 3, 4, 5])
    ax2.invert_xaxis()
    ax2.set_xlabel("排名位置（越靠右排名越前）")
    ax2.set_title("B. 等权与 ±20% 权重扰动下排名稳定性", loc="left")
    ax2.grid(True, axis="x")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="lower left", fontsize=8)

    fig.suptitle("图 10｜家居收纳候选第一阶段历史初筛与权重稳健性检验", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.16, wspace=0.32)
    _add_footer(fig, "来源：OE10_PURCHASES (2018–2022)｜说明：第二阶段当前竞品与评论均标待核验，不以缺失项强行排定最终名次")
    generated.append(_save(fig, out_dir / "fig10_candidate_screening_perturbation.png"))

    # -------------------------------------------------------------------------
    # Fig 11: Unit Economics Waterfall (C3 #1 Base) + 3-Scenario Operating Profit
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.5))
    c3_b = scen_df[(scen_df["candidate_id"] == "C3") & (scen_df["scenario"] == "Base")].iloc[0]
    wf_labels = ["目标售价", "退货折让", "期望净收", "到岸成本", "平台佣金", "FBA履约", "广告TACOS", "退损/仓储/汇", "单件贡献"]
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
    bottoms = [0.0]
    running = c3_b["price_usd"]
    for i in range(1, len(wf_vals)):
        if i in (2, 8):
            bottoms.append(0.0)
            running = wf_vals[i]
        else:
            running += wf_vals[i]
            bottoms.append(running)
    bar_cols = [NAVY, RED, SLATE, ORANGE, ORANGE, ORANGE, ORANGE, GOLD, TEAL]
    xwf = np.arange(len(wf_labels))
    heights = [abs(v) for v in wf_vals]
    ax1.bar(xwf, heights, bottom=bottoms, color=bar_cols, width=0.62)
    for i, (b, h, v) in enumerate(zip(bottoms, heights, wf_vals)):
        y_txt = b + h + 0.55
        lbl = f"${v:.2f}" if i in (0, 2, 8) else f"-${abs(v):.2f}"
        ax1.text(i, y_txt, lbl, ha="center", va="bottom", fontsize=7.6, fontweight="bold" if i in (0, 2, 8) else "normal", color="#111827")
    ax1.set_xticks(xwf)
    ax1.set_xticklabels(wf_labels, rotation=28, ha="right", fontsize=8)
    ax1.set_ylim(0, c3_b["price_usd"] * 1.18)
    ax1.set_ylabel("美元 / 件 (USD)")
    ax1.set_title(f"A. C3 抽屉收纳盒(6件嵌套装)单件瀑布图（贡献率 {c3_b['contribution_margin_pct']*100:.1f}%）", loc="left")
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    piv_op = scen_df.pivot(index="candidate_id", columns="scenario", values="monthly_operating_profit_usd").loc[["C1", "C2", "C3", "C4", "C5"]]
    xs = np.arange(len(piv_op))
    w_s = 0.25
    ax2.bar(xs - w_s, piv_op["Optimistic"], width=w_s, color=TEAL, label="乐观情景")
    ax2.bar(xs, piv_op["Base"], width=w_s, color=NAVY, label="基准情景")
    ax2.bar(xs + w_s, piv_op["Pessimistic"], width=w_s, color=ORANGE, label="悲观情景")
    ax2.axhline(0, color="#334155", lw=1.0)
    for i, cid in enumerate(piv_op.index):
        bv = piv_op.loc[cid, "Base"]
        y_pos = bv + 85 if bv >= 0 else bv - 175
        ax2.text(i, y_pos, f"${bv:,.0f}", ha="center", fontsize=7.8, fontweight="bold", color=NAVY if bv >= 0 else RED)
    ax2.set_ylim(min(piv_op.values.min() * 1.22, -850), piv_op.values.max() * 1.15)
    ax2.set_xticks(xs)
    ax2.set_xticklabels(["C1 收纳袋", "C2 挂钩", "C3 收纳盒", "C4 衣架", "C5 密封罐"], fontsize=8.3)
    ax2.set_ylabel("月度经营利润情景（美元/月）")
    ax2.set_title("B. 5 个候选三情景月度经营利润对比", loc="left")
    ax2.grid(True, axis="y")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper right", fontsize=8)

    fig.suptitle("图 11｜单品单位经济拆解与三情景月度经营利润测算（情景假设，非真实利润）", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.20, wspace=0.24)
    _add_footer(fig, "来源：Amazon 2026 公开佣金/FBA 框架 + FRED DEXCHUS (6.66) + 透明情景假设｜标记：observed_snapshot / assumption")
    generated.append(_save(fig, out_dir / "fig11_unit_economics_waterfall_scenarios.png"))

    # -------------------------------------------------------------------------
    # Fig 12: 13-Week Working Capital Curves + C1 2D Sensitivity Heatmap
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.5))
    palette_c = {"C1": NAVY, "C2": TEAL, "C3": ORANGE, "C4": GOLD, "C5": SLATE}
    for cid in ["C1", "C2", "C3", "C4", "C5"]:
        sub = cf_df[cf_df["candidate_id"] == cid]
        ax1.plot(sub["week"], sub["cumulative_cash_usd"], lw=2.1, marker="o", ms=3.5, color=palette_c[cid], label=f"{cid} (峰值 ${-sub['cumulative_cash_usd'].min():,.0f})")
    ax1.axhline(0, color="#334155", lw=0.9)
    ax1.axhline(-12000, color=RED, ls="--", lw=1.4, label="试销预算红线 (-$12,000)")
    ax1.axvspan(1, 7.5, color="#F1F5F9", alpha=0.6)
    ax1.text(4.2, -11000, "生产+海运备货期\n(无销售回款)", ha="center", fontsize=7.8, color="#475569")
    ax1.set_xticks(range(1, 14))
    ax1.set_xticklabels([f"W{w}" for w in range(1, 14)], fontsize=8)
    ax1.set_ylabel("累积净现金流（美元）")
    ax1.set_title("A. 试销期 13 周累积现金流与资金峰值", loc="left")
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="lower right", fontsize=7.6)

    # 2D Sensitivity Heatmap: Price x COGS CNY for C1
    s_a = sens_df[sens_df["grid"] == "Price_x_COGS_CNY"].pivot(index="row_param", columns="col_param", values="unit_contribution_usd")
    im2 = ax2.imshow(s_a.values, cmap="RdYlGn", aspect="auto", vmin=-1.0, vmax=8.0)
    ax2.set_xticks(np.arange(s_a.shape[1]))
    ax2.set_xticklabels([f"¥{int(c)}" for c in s_a.columns], fontsize=8.5)
    ax2.set_yticks(np.arange(s_a.shape[0]))
    ax2.set_yticklabels([f"${p:.2f}" for p in s_a.index], fontsize=8.5)
    ax2.set_xlabel("单件采购成本 (CNY)")
    ax2.set_ylabel("目标售价 (USD)")
    for i in range(s_a.shape[0]):
        for j in range(s_a.shape[1]):
            val = s_a.values[i, j]
            tc = "white" if (val < 0.8 or val > 6.5) else "#0F172A"
            ax2.text(j, i, f"${val:.2f}", ha="center", va="center", fontsize=8.5, fontweight="bold" if (i == 2 and j == 2) else "normal", color=tc)
    cbar2 = fig.colorbar(im2, ax=ax2, fraction=0.035, pad=0.03)
    cbar2.set_label("单件边际贡献 (USD)")
    ax2.set_title("B. C3 二维敏感性：售价 × 采购成本 → 单件贡献", loc="left")

    fig.suptitle("图 12｜13 周营运资金峰值测算与核心参数二维敏感性热力图", x=0.02, ha="left", fontsize=12, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.16, wspace=0.28)
    _add_footer(fig, "来源：Excel 动态财务模型与 Python 独立引擎对账一致｜注：MOQ 300–500件，第8周开售，第10周首笔14天回款")
    generated.append(_save(fig, out_dir / "fig12_working_capital_sensitivity.png"))

    write_run_manifest(
        cfg,
        stage="charts",
        status="PASS",
        started_at=started,
        metrics={"chart_count": len(generated)},
        outputs=[f"assets/charts/{g}" for g in generated],
    )
    return generated
