"""P3 & P4: Growth Decomposition, Statistical Inference, ML Models, Candidate Screening & Sensitivity."""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    adjusted_rand_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    silhouette_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.config import resolve_path, write_run_manifest


def _log_mean(a: float, b: float) -> float:
    if a <= 0 or b <= 0:
        return 0.0
    if abs(a - b) < 1e-12:
        return a
    return (b - a) / (math.log(b) - math.log(a))


def compute_lmdi_growth_decomposition(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Exact LMDI (Logarithmic Mean Divisia Index) additive decomposition of S = U * (L/U) * (S/L) and U * (Q/U) * (S/Q)."""
    ann = con.execute(
        """
        SELECT year, sample_spend_usd AS S, active_buyers AS U,
               purchase_lines AS L, total_units AS Q
        FROM mart_annual_summary
        ORDER BY year
        """
    ).fetchdf()

    rows = []
    for i in range(1, len(ann)):
        prev = ann.iloc[i - 1]
        curr = ann.iloc[i]
        s0, s1 = float(prev["S"]), float(curr["S"])
        u0, u1 = float(prev["U"]), float(curr["U"])
        l0, l1 = float(prev["L"]), float(curr["L"])
        q0, q1 = float(prev["Q"]), float(curr["Q"])

        lm = _log_mean(s0, s1)
        # Identity 1: S = U * (L/U) * (S/L)
        c_u = lm * math.log(u1 / u0)
        c_lpu = lm * math.log((l1 / u1) / (l0 / u0))
        c_spl = lm * math.log((s1 / l1) / (s0 / l0))
        delta_s = s1 - s0
        resid_1 = delta_s - (c_u + c_lpu + c_spl)

        # Identity 2: S = U * (Q/U) * (S/Q)
        c_qpu = lm * math.log((q1 / u1) / (q0 / u0))
        c_asp = lm * math.log((s1 / q1) / (s0 / q0))
        resid_2 = delta_s - (c_u + c_qpu + c_asp)

        rows.append(
            {
                "period": f"{int(prev['year'])}->{int(curr['year'])}",
                "from_year": int(prev["year"]),
                "to_year": int(curr["year"]),
                "spend_prev_usd": round(s0, 2),
                "spend_curr_usd": round(s1, 2),
                "delta_spend_usd": round(delta_s, 2),
                "yoy_pct": round(delta_s * 100.0 / s0, 2),
                "contrib_active_buyers_usd": round(c_u, 2),
                "contrib_lines_per_buyer_usd": round(c_lpu, 2),
                "contrib_spend_per_line_usd": round(c_spl, 2),
                "identity1_residual_usd": round(resid_1, 6),
                "contrib_units_per_buyer_usd": round(c_qpu, 2),
                "contrib_weighted_asp_usd": round(c_asp, 2),
                "identity2_residual_usd": round(resid_2, 6),
                "evidence_tag": "derived",
            }
        )
    return pd.DataFrame(rows)


def run_statistical_inference(con: duckdb.DuckDBPyConnection, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """
    Primary statistical module in target track (Home Storage & Organization):
    1) Non-parametric Kruskal-Wallis & pairwise Mann-Whitney U + BH-FDR + Bootstrap 95% CIs on 2022 active buyers.
    2) User-clustered robust SE OLS on log1p(quarterly_storage_spend) across buyer-quarters (2018-2022) + VIF checks.
    """
    rng = np.random.default_rng(seed)

    # 1. Buyer-level 2022 cross-section (all 2022 active buyers; 0 spend if no Home Storage purchase)
    buyer_2022 = con.execute(
        """
        WITH active_2022 AS (
            SELECT DISTINCT consumer_key
            FROM fact_purchase_line
            WHERE year = 2022
        ),
        storage_2022 AS (
            SELECT
                consumer_key,
                COUNT(*) AS storage_lines,
                SUM(line_amount_usd) AS storage_spend_usd,
                AVG(unit_price_usd) AS avg_storage_price
            FROM mart_track_lines
            WHERE candidate_track = 'Home Storage & Organization' AND year = 2022
            GROUP BY consumer_key
        )
        SELECT
            a.consumer_key,
            c.income_tier,
            c.age_group,
            c.household_size,
            COALESCE(s.storage_lines, 0) AS storage_lines,
            COALESCE(s.storage_spend_usd, 0.0) AS storage_spend_usd,
            CASE WHEN COALESCE(s.storage_spend_usd, 0.0) > 0 THEN 1 ELSE 0 END AS bought_storage_2022
        FROM active_2022 a
        JOIN dim_consumer c ON a.consumer_key = c.consumer_key
        LEFT JOIN storage_2022 s ON a.consumer_key = s.consumer_key
        """
    ).fetchdf()

    test_rows: list[dict[str, Any]] = []

    # Kruskal-Wallis across income_tier (excluding Unknown)
    inc_df = buyer_2022[buyer_2022["income_tier"] != "Unknown"].copy()
    groups = [g["storage_spend_usd"].values for _, g in inc_df.groupby("income_tier")]
    kw_stat, kw_p = stats.kruskal(*groups)
    n_inc = len(inc_df)
    k_inc = len(groups)
    eps_sq = max(0.0, (kw_stat - k_inc + 1) / (n_inc - k_inc))
    test_rows.append(
        {
            "test_id": "KW_INCOME_SPEND_2022",
            "hypothesis": "2022 Home Storage spend distribution differs across Income Tiers (Low/Mid/High)",
            "method": "Kruskal-Wallis H",
            "sample_n": int(n_inc),
            "statistic": round(float(kw_stat), 4),
            "p_value": float(kw_p),
            "effect_size_metric": "epsilon_squared",
            "effect_size": round(float(eps_sq), 5),
            "ci95_low": np.nan,
            "ci95_high": np.nan,
            "note": "Non-parametric test on right-skewed spend incl. zeros; association only",
        }
    )

    # Pairwise High ($100k+) vs Low (<$50k): participation rate diff (bootstrap 95% CI) + Mann-Whitney U on spend
    high_g = inc_df[inc_df["income_tier"] == "High ($100k+)"]
    low_g = inc_df[inc_df["income_tier"] == "Low (<$50k)"]
    mid_g = inc_df[inc_df["income_tier"] == "Mid ($50k-$99k)"]

    for label, g1, g2 in [
        ("High_vs_Low_Income", high_g, low_g),
        ("High_vs_Mid_Income", high_g, mid_g),
        ("Mid_vs_Low_Income", mid_g, low_g),
    ]:
        # Participation rate difference + bootstrap 95% CI (2000 resamples)
        p1 = g1["bought_storage_2022"].values
        p2 = g2["bought_storage_2022"].values
        diff_pp = (p1.mean() - p2.mean()) * 100.0
        b_diffs = np.empty(2000)
        for b in range(2000):
            s1 = rng.choice(p1, size=len(p1), replace=True).mean()
            s2 = rng.choice(p2, size=len(p2), replace=True).mean()
            b_diffs[b] = (s1 - s2) * 100.0
        ci_lo, ci_hi = np.percentile(b_diffs, [2.5, 97.5])
        # Two-proportion z-test via chi2 contingency
        ct = np.array([[p1.sum(), len(p1) - p1.sum()], [p2.sum(), len(p2) - p2.sum()]])
        chi2_val, p_val, _, _ = stats.chi2_contingency(ct, correction=False)
        test_rows.append(
            {
                "test_id": f"PROP_{label}_2022",
                "hypothesis": f"2022 Home Storage buyer participation diff ({label}, percentage points)",
                "method": "Chi-square + Bootstrap 95% CI",
                "sample_n": int(len(p1) + len(p2)),
                "statistic": round(float(chi2_val), 4),
                "p_value": float(p_val),
                "effect_size_metric": "participation_diff_pp",
                "effect_size": round(float(diff_pp), 2),
                "ci95_low": round(float(ci_lo), 2),
                "ci95_high": round(float(ci_hi), 2),
                "note": f"Rates: {p1.mean()*100:.1f}% vs {p2.mean()*100:.1f}%",
            }
        )

        # Mann-Whitney U on spend
        u_stat, u_p = stats.mannwhitneyu(g1["storage_spend_usd"], g2["storage_spend_usd"], alternative="two-sided")
        # Rank-biserial correlation r = 1 - 2U/(n1*n2)
        rbc = (2.0 * u_stat) / (len(g1) * len(g2)) - 1.0
        test_rows.append(
            {
                "test_id": f"MWU_{label}_SPEND_2022",
                "hypothesis": f"2022 Home Storage spend rank difference ({label})",
                "method": "Mann-Whitney U",
                "sample_n": int(len(g1) + len(g2)),
                "statistic": round(float(u_stat), 1),
                "p_value": float(u_p),
                "effect_size_metric": "rank_biserial_r",
                "effect_size": round(float(rbc), 4),
                "ci95_low": np.nan,
                "ci95_high": np.nan,
                "note": f"Means: ${g1['storage_spend_usd'].mean():.2f} vs ${g2['storage_spend_usd'].mean():.2f}",
            }
        )

    # Household size Kruskal-Wallis (excluding Unknown)
    hh_df = buyer_2022[buyer_2022["household_size"] != "Unknown"].copy()
    hh_groups = [g["storage_spend_usd"].values for _, g in hh_df.groupby("household_size") if len(g) >= 30]
    if len(hh_groups) >= 2:
        kw_hh, p_hh = stats.kruskal(*hh_groups)
        eps_hh = max(0.0, (kw_hh - len(hh_groups) + 1) / (len(hh_df) - len(hh_groups)))
        test_rows.append(
            {
                "test_id": "KW_HHSIZE_SPEND_2022",
                "hypothesis": "2022 Home Storage spend differs across Household Size groups",
                "method": "Kruskal-Wallis H",
                "sample_n": int(len(hh_df)),
                "statistic": round(float(kw_hh), 4),
                "p_value": float(p_hh),
                "effect_size_metric": "epsilon_squared",
                "effect_size": round(float(eps_hh), 5),
                "ci95_low": np.nan,
                "ci95_high": np.nan,
                "note": "Groups with n>=30 only",
            }
        )

    tests_df = pd.DataFrame(test_rows)
    _, p_adj, _, _ = multipletests(tests_df["p_value"].values, alpha=0.05, method="fdr_bh")
    tests_df["p_value_bh_fdr"] = p_adj
    tests_df["significant_fdr_05"] = tests_df["p_value_bh_fdr"] < 0.05

    # 2. User-Clustered Robust SE OLS on Home Storage buyer-quarter panel (2018-2022)
    panel = con.execute(
        """
        WITH active_bq AS (
            SELECT
                f.consumer_key,
                d.year,
                d.quarter,
                d.year_quarter,
                MAX(d.covid_period) AS covid_period,
                COUNT(*) AS total_q_lines,
                SUM(f.line_amount_usd) AS total_q_spend
            FROM fact_purchase_line f
            JOIN dim_date d ON f.date_key = d.date_key
            GROUP BY 1, 2, 3, 4
        ),
        st_bq AS (
            SELECT
                t.consumer_key,
                d.year_quarter,
                SUM(t.line_amount_usd) AS storage_q_spend
            FROM mart_track_lines t
            JOIN dim_date d ON t.date_key = d.date_key
            WHERE t.candidate_track = 'Home Storage & Organization'
            GROUP BY 1, 2
        )
        SELECT
            a.consumer_key,
            a.year,
            a.quarter,
            a.covid_period,
            a.total_q_lines,
            COALESCE(s.storage_q_spend, 0.0) AS storage_q_spend,
            c.income_tier,
            c.age_group,
            c.household_size
        FROM active_bq a
        JOIN dim_consumer c ON a.consumer_key = c.consumer_key
        LEFT JOIN st_bq s ON a.consumer_key = s.consumer_key AND a.year_quarter = s.year_quarter
        WHERE c.income_tier <> 'Unknown' AND c.age_group <> 'Unknown'
        """
    ).fetchdf()

    panel["y_log1p_spend"] = np.log1p(panel["storage_q_spend"])
    panel["is_q4"] = (panel["quarter"] == 4).astype(float)
    panel["is_q3"] = (panel["quarter"] == 3).astype(float)
    panel["is_covid_surge"] = (panel["covid_period"].str.startswith("COVID Surge")).astype(float)
    panel["is_post_surge"] = (panel["covid_period"].str.startswith("Post-Surge")).astype(float)
    panel["is_high_income"] = (panel["income_tier"] == "High ($100k+)").astype(float)
    panel["is_mid_income"] = (panel["income_tier"] == "Mid ($50k-$99k)").astype(float)
    panel["is_age_35_54"] = panel["age_group"].isin(["35 - 44 years", "45 - 54 years"]).astype(float)
    panel["is_age_55_plus"] = panel["age_group"].isin(["55 - 64 years", "65 and older"]).astype(float)
    panel["is_hh_3plus"] = panel["household_size"].isin(["3", "4 or more"]).astype(float)
    panel["log1p_total_q_lines"] = np.log1p(panel["total_q_lines"])

    feature_cols = [
        "is_high_income",
        "is_mid_income",
        "is_age_35_54",
        "is_age_55_plus",
        "is_hh_3plus",
        "is_q3",
        "is_q4",
        "is_covid_surge",
        "is_post_surge",
        "log1p_total_q_lines",
    ]
    X = sm.add_constant(panel[feature_cols])
    y = panel["y_log1p_spend"]

    ols_res = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": panel["consumer_key"]})

    # VIF check on design matrix
    vif_map = {}
    X_vals = X.values
    for idx, col in enumerate(X.columns):
        if col == "const":
            vif_map[col] = np.nan
        else:
            vif_map[col] = round(float(variance_inflation_factor(X_vals, idx)), 3)

    conf = ols_res.conf_int()
    reg_rows = []
    for col in X.columns:
        reg_rows.append(
            {
                "term": col,
                "coef": round(float(ols_res.params[col]), 5),
                "cluster_se": round(float(ols_res.bse[col]), 5),
                "z_stat": round(float(ols_res.tvalues[col]), 3),
                "p_value": float(ols_res.pvalues[col]),
                "ci95_low": round(float(conf.loc[col, 0]), 5),
                "ci95_high": round(float(conf.loc[col, 1]), 5),
                "vif": vif_map[col],
            }
        )
    reg_df = pd.DataFrame(reg_rows)
    reg_meta = {
        "model": "OLS on log1p(quarterly_storage_spend_usd) with consumer-clustered robust SE",
        "n_obs_buyer_quarters": int(ols_res.nobs),
        "n_clusters_consumers": int(panel["consumer_key"].nunique()),
        "r_squared": round(float(ols_res.rsquared), 4),
        "adj_r_squared": round(float(ols_res.rsquared_adj), 4),
        "zero_spend_share_pct": round(float((panel["storage_q_spend"] == 0).mean() * 100.0), 2),
        "max_vif": round(float(np.nanmax(list(vif_map.values()))), 3),
        "limitation": "Observational association only (non-causal); zero-inflated spend modeled on log1p scale.",
    }
    return tests_df, reg_df, reg_meta


def run_kmeans_rfm_comparison(con: duckdb.DuckDBPyConnection, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Standardized log1p RFM K-Means clustering (k=3..7 selection) compared with rule-based RFM."""
    rfm = con.execute("SELECT * FROM mart_rfm_12m_buyers").fetchdf()
    X_raw = np.column_stack(
        [
            np.log1p(rfm["recency_days"].values),
            np.log1p(rfm["frequency_days"].values),
            np.log1p(rfm["monetary_usd"].values),
        ]
    )
    X_scaled = StandardScaler().fit_transform(X_raw)

    eval_rows = []
    best_k = 4
    best_sil = -1.0
    for k in range(3, 8):
        km_a = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(X_scaled)
        km_b = KMeans(n_clusters=k, n_init=20, random_state=seed + 101).fit(X_scaled)
        sil = float(silhouette_score(X_scaled, km_a.labels_))
        ari = float(adjusted_rand_score(km_a.labels_, km_b.labels_))
        eval_rows.append({"k": k, "silhouette_score": round(sil, 4), "stability_ari_two_seeds": round(ari, 4), "inertia": round(float(km_a.inertia_), 1)})
        if k in (4, 5) and sil > best_sil:
            best_sil = sil
            best_k = k

    # Use k=4 for business interpretability & strong silhouette/stability
    km = KMeans(n_clusters=best_k, n_init=20, random_state=seed).fit(X_scaled)
    rfm["cluster_id"] = km.labels_
    # Rank clusters by median monetary descending so labels are deterministic
    order = rfm.groupby("cluster_id")["monetary_usd"].median().sort_values(ascending=False).index.tolist()
    label_names = ["Cluster 1: High-Freq Champions", "Cluster 2: Steady Core", "Cluster 3: Moderate / Periodic", "Cluster 4: Infrequent / Recent-Low", "Cluster 5: Tail"]
    cmap = {cid: label_names[idx] for idx, cid in enumerate(order)}
    rfm["cluster_label"] = rfm["cluster_id"].map(cmap)

    prof = (
        rfm.groupby("cluster_label", as_index=False)
        .agg(
            buyers=("consumer_key", "count"),
            total_spend_usd=("monetary_usd", "sum"),
            median_recency_days=("recency_days", "median"),
            median_active_days=("frequency_days", "median"),
            median_monetary_usd=("monetary_usd", "median"),
        )
        .sort_values("total_spend_usd", ascending=False)
    )
    prof["buyer_share_pct"] = (prof["buyers"] * 100.0 / prof["buyers"].sum()).round(2)
    prof["spend_share_pct"] = (prof["total_spend_usd"] * 100.0 / prof["total_spend_usd"].sum()).round(2)
    prof["total_spend_usd"] = prof["total_spend_usd"].round(2)
    prof["median_monetary_usd"] = prof["median_monetary_usd"].round(2)

    # Cross-tab agreement with rule-based RFM
    ari_vs_rule = round(float(adjusted_rand_score(rfm["rfm_segment"], rfm["cluster_label"])), 4)
    eval_df = pd.DataFrame(eval_rows)
    eval_df["selected_k"] = best_k
    eval_df["ari_vs_rule_rfm"] = ari_vs_rule
    return eval_df, prof


def run_repeat_purchase_prediction(con: duckdb.DuckDBPyConnection, seed: int = 42) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Strictly time-ordered Next-90-Day Observed Purchase Prediction (ZERO leakage):
      Train snapshot: 2022-03-31 (history 12m: 2021-04-01..2022-03-31 -> target: 2022-04-01..2022-06-29)
      Val   snapshot: 2022-06-30 (history 12m: 2021-07-01..2022-06-30 -> target: 2022-07-01..2022-09-28)
      Test  snapshot: 2022-09-30 (history 12m: 2021-10-01..2022-09-30 -> target: 2022-10-01..2022-12-29)
    Also evaluates unseen-user generalization via GroupShuffleSplit on consumer_key.
    """
    def build_snapshot(snap_date: str, hist_start: str, target_end: str) -> pd.DataFrame:
        return con.execute(
            f"""
            WITH hist AS (
                SELECT
                    f.consumer_key,
                    DATE_DIFF('day', MAX(f.order_date), DATE '{snap_date}') AS recency_days,
                    COUNT(DISTINCT f.order_date) AS active_days_12m,
                    COUNT(*) AS lines_12m,
                    SUM(f.line_amount_usd) AS spend_12m,
                    COUNT(DISTINCT f.clean_category) AS distinct_cats_12m,
                    SUM(CASE WHEN f.order_date > DATE '{snap_date}' - INTERVAL 90 DAY THEN 1 ELSE 0 END) AS lines_last_90d,
                    SUM(CASE WHEN f.order_date > DATE '{snap_date}' - INTERVAL 90 DAY THEN f.line_amount_usd ELSE 0 END) AS spend_last_90d,
                    COUNT(DISTINCT CASE WHEN f.order_date > DATE '{snap_date}' - INTERVAL 90 DAY THEN f.order_date END) AS days_last_90d
                FROM fact_purchase_line f
                WHERE f.order_date BETWEEN DATE '{hist_start}' AND DATE '{snap_date}'
                GROUP BY f.consumer_key
            ),
            tgt AS (
                SELECT DISTINCT consumer_key, 1 AS y_next_90d
                FROM fact_purchase_line
                WHERE order_date > DATE '{snap_date}' AND order_date <= DATE '{target_end}'
            )
            SELECT
                h.*,
                c.income_tier,
                c.age_group,
                c.household_size,
                COALESCE(t.y_next_90d, 0) AS y_next_90d
            FROM hist h
            JOIN dim_consumer c ON h.consumer_key = c.consumer_key
            LEFT JOIN tgt t ON h.consumer_key = t.consumer_key
            """
        ).fetchdf()

    df_tr = build_snapshot("2022-03-31", "2021-04-01", "2022-06-29")
    df_va = build_snapshot("2022-06-30", "2021-07-01", "2022-09-28")
    df_te = build_snapshot("2022-09-30", "2021-10-01", "2022-12-29")

    num_cols = ["recency_days", "active_days_12m", "lines_12m", "spend_12m", "distinct_cats_12m", "lines_last_90d", "spend_last_90d", "days_last_90d"]
    cat_cols = ["income_tier", "age_group", "household_size"]

    pre = ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num_cols),
            ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), cat_cols),
        ]
    )

    X_tr, y_tr = df_tr[num_cols + cat_cols], df_tr["y_next_90d"].values
    X_va, y_va = df_va[num_cols + cat_cols], df_va["y_next_90d"].values
    X_te, y_te = df_te[num_cols + cat_cols], df_te["y_next_90d"].values

    # 1) Naive baseline: normalized prior 90-day active days score
    naive_prob_te = np.clip(df_te["days_last_90d"].values / (df_te["days_last_90d"].max() + 1e-6), 0.01, 0.99)
    naive_pred_te = (df_te["days_last_90d"].values >= 1).astype(int)

    # 2) Logistic Regression (fit strictly on train)
    lr = Pipeline([("pre", pre), ("clf", LogisticRegression(max_iter=1000, C=0.5, random_state=seed))])
    lr.fit(X_tr, y_tr)
    lr_prob_va = lr.predict_proba(X_va)[:, 1]
    lr_prob_te = lr.predict_proba(X_te)[:, 1]

    # Pick optimal F1 threshold strictly on validation set (not test!)
    best_thr, best_f1 = 0.5, -1.0
    for thr in np.linspace(0.30, 0.85, 23):
        score = f1_score(y_va, (lr_prob_va >= thr).astype(int))
        if score > best_f1:
            best_f1 = score
            best_thr = float(thr)

    # 3) HistGradientBoosting (fit strictly on train)
    hgb = Pipeline(
        [
            ("pre", pre),
            ("clf", HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=120, min_samples_leaf=40, random_state=seed)),
        ]
    )
    hgb.fit(X_tr, y_tr)
    hgb_prob_va = hgb.predict_proba(X_va)[:, 1]
    hgb_prob_te = hgb.predict_proba(X_te)[:, 1]

    # Unseen-user generalization check (GroupShuffleSplit on consumer_key using train+val -> test users)
    gss = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=seed)
    tr_idx, te_idx = next(gss.split(X_te, y_te, groups=df_te["consumer_key"]))
    lr_unseen = Pipeline([("pre", pre), ("clf", LogisticRegression(max_iter=1000, C=0.5, random_state=seed))])
    lr_unseen.fit(X_tr[df_tr["consumer_key"].isin(df_te.iloc[tr_idx]["consumer_key"])], y_tr[df_tr["consumer_key"].isin(df_te.iloc[tr_idx]["consumer_key"])])
    unseen_prob = lr_unseen.predict_proba(X_te.iloc[te_idx])[:, 1]
    unseen_roc = float(roc_auc_score(y_te[te_idx], unseen_prob))
    unseen_pr = float(average_precision_score(y_te[te_idx], unseen_prob))

    def eval_row(name: str, split: str, y_true: np.ndarray, y_prob: np.ndarray, thr: float, pred_override: np.ndarray | None = None) -> dict[str, Any]:
        y_hat = pred_override if pred_override is not None else (y_prob >= thr).astype(int)
        return {
            "model": name,
            "split": split,
            "n_samples": int(len(y_true)),
            "positive_rate_pct": round(float(y_true.mean() * 100.0), 2),
            "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
            "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
            "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
            "threshold": round(float(thr), 3),
            "precision": round(float(precision_score(y_true, y_hat, zero_division=0)), 4),
            "recall": round(float(recall_score(y_true, y_hat, zero_division=0)), 4),
            "f1": round(float(f1_score(y_true, y_hat, zero_division=0)), 4),
        }

    metrics_df = pd.DataFrame(
        [
            eval_row("Naive Baseline (Active in Prior 90d)", "Temporal Test (2022Q4)", y_te, naive_prob_te, 0.5, naive_pred_te),
            eval_row("Logistic Regression (L2)", "Temporal Val (2022Q3)", y_va, lr_prob_va, best_thr),
            eval_row("Logistic Regression (L2)", "Temporal Test (2022Q4)", y_te, lr_prob_te, best_thr),
            eval_row("HistGradientBoosting", "Temporal Test (2022Q4)", y_te, hgb_prob_te, best_thr),
            eval_row("Logistic Regression (Unseen Users)", "User-Grouped Test (2022Q4)", y_te[te_idx], unseen_prob, best_thr),
        ]
    )
    meta = {
        "task": "Next-90-Day Observed Purchase Prediction (strict temporal split, zero future leakage)",
        "val_selected_threshold": round(best_thr, 3),
        "unseen_user_roc_auc": round(unseen_roc, 4),
        "unseen_user_pr_auc": round(unseen_pr, 4),
        "limitation": "Target represents observed purchase within the volunteer sample, NOT verified customer churn or platform-wide retention.",
    }
    return metrics_df, meta


def run_demand_rolling_backtest(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """
    Rolling-origin monthly demand backtest strictly within 2018-2022 (never extrapolated to 2026).
    Evaluates Seasonal Naive (t-12) vs Additive Holt-Winters ETS over 12 test months of 2022.
    """
    tot_m = con.execute("SELECT year_month, sample_spend_usd FROM mart_monthly_trend ORDER BY year_month").fetchdf()
    st_m = con.execute(
        """
        SELECT year_month, ROUND(SUM(line_amount_usd), 2) AS sample_spend_usd
        FROM mart_track_lines
        WHERE candidate_track = 'Home Storage & Organization'
        GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()

    rows = []
    for series_name, df in [("All Sample Monthly Spend", tot_m), ("Home Storage Monthly Spend", st_m)]:
        y = df["sample_spend_usd"].values.astype(float)
        # 60 months total; test horizon = last 12 months (2022-01..2022-12) via 1-step rolling origin
        y_test = y[48:60]
        snaive_preds = y[36:48]
        ets_preds = []
        ets_lo = []
        ets_hi = []
        for t in range(48, 60):
            train_y = y[:t]
            fit = ExponentialSmoothing(train_y, trend="add", seasonal="add", seasonal_periods=12, initialization_method="estimated").fit(optimized=True)
            pred = float(fit.forecast(1)[0])
            resid_sd = float(np.std(fit.resid, ddof=1))
            ets_preds.append(pred)
            ets_lo.append(pred - 1.2816 * resid_sd)
            ets_hi.append(pred + 1.2816 * resid_sd)
        ets_preds_arr = np.array(ets_preds)
        cov80 = float(np.mean((y_test >= np.array(ets_lo)) & (y_test <= np.array(ets_hi))) * 100.0)

        for m_name, preds, cov in [
            ("Seasonal Naive (y_{t-12})", snaive_preds, np.nan),
            ("Holt-Winters Additive ETS", ets_preds_arr, round(cov80, 1)),
        ]:
            mae = float(np.mean(np.abs(y_test - preds)))
            denom = float(np.sum(np.abs(y_test)))
            wape = (float(np.sum(np.abs(y_test - preds))) * 100.0 / denom) if denom > 0 else np.nan
            rows.append(
                {
                    "series": series_name,
                    "model": m_name,
                    "backtest_window": "2022-01 to 2022-12 (12-step rolling)",
                    "mae_usd": round(mae, 2),
                    "wape_pct": round(wape, 2),
                    "pi80_coverage_pct": cov,
                    "note": "In-sample historical backtest only; 2018-2022 volunteer panel NOT extrapolated to 2026.",
                }
            )
    return pd.DataFrame(rows)


def run_stage1_candidate_screening(cfg: dict[str, Any], con: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Stage-1 Historical Demand Screening for 5 Home Storage candidates (C1-C5):
    - Percentile/min-max transparent scoring on 4 dimensions
    - Equal-weight comparison + +-20% relative weight perturbation robustness
    - Strictly marks Stage-2 Live Competition & Reviews as PENDING_VERIFICATION (no silent weight reallocation!)
    """
    df = con.execute("SELECT * FROM mart_storage_candidates ORDER BY candidate_id").fetchdf()
    min_buyers = int(cfg["analysis"]["min_candidate_buyers"])
    min_lines = int(cfg["analysis"]["min_candidate_lines"])
    df["meets_sample_gate"] = (df["active_buyers"] >= min_buyers) & (df["purchase_lines"] >= min_lines)

    # Min-max scaling on [0, 100] with transparent positive/negative polarity
    def scale_pos(s: pd.Series) -> pd.Series:
        span = s.max() - s.min()
        return pd.Series(50.0, index=s.index) if span == 0 else ((s - s.min()) / span * 100.0)

    def scale_neg(s: pd.Series) -> pd.Series:
        span = s.max() - s.min()
        return pd.Series(50.0, index=s.index) if span == 0 else ((s.max() - s) / span * 100.0)

    df["score_demand_scale"] = scale_pos(df["sample_spend_usd"]).round(2)
    df["score_buyer_reach"] = scale_pos(df["active_buyers"]).round(2)
    df["score_hist_trend"] = scale_pos(df["growth_2122_vs_1819_pct"]).round(2)
    df["score_stability"] = scale_neg(df["monthly_spend_cv"]).round(2)

    w = cfg["screening"]["stage1_weights"]
    w_vec = {
        "demand_scale": float(w["demand_scale"]),
        "buyer_reach": float(w["buyer_reach"]),
        "historical_trend": float(w["historical_trend"]),
        "demand_stability": float(w["demand_stability"]),
    }

    def weighted_score(weights: dict[str, float]) -> pd.Series:
        return (
            df["score_demand_scale"] * weights["demand_scale"]
            + df["score_buyer_reach"] * weights["buyer_reach"]
            + df["score_hist_trend"] * weights["historical_trend"]
            + df["score_stability"] * weights["demand_stability"]
        ).round(2)

    df["stage1_base_score"] = weighted_score(w_vec)
    df["stage1_base_rank"] = df["stage1_base_score"].rank(ascending=False, method="min").astype(int)

    eq_w = {k: 0.25 for k in w_vec}
    df["stage1_equal_score"] = weighted_score(eq_w)
    df["stage1_equal_rank"] = df["stage1_equal_score"].rank(ascending=False, method="min").astype(int)

    # +-20% relative perturbation on each weight (re-normalized so sum = 1.0)
    p = float(cfg["screening"]["perturbation_pct"])
    pert_rows = []
    rank_matrix: dict[str, list[int]] = {cid: [] for cid in df["candidate_id"]}

    scenarios = [("Base (35/25/20/20)", w_vec), ("Equal (25/25/25/25)", eq_w)]
    for dim in w_vec:
        for sign, tag in [(+1, "+20%"), (-1, "-20%")]:
            mod = dict(w_vec)
            mod[dim] = w_vec[dim] * (1.0 + sign * p)
            tot = sum(mod.values())
            mod = {k: v / tot for k, v in mod.items()}
            scenarios.append((f"{dim} {tag}", mod))

    for sc_name, sc_w in scenarios:
        sc_scores = weighted_score(sc_w)
        sc_ranks = sc_scores.rank(ascending=False, method="min").astype(int)
        for idx, r in df.iterrows():
            cid = r["candidate_id"]
            rk = int(sc_ranks.loc[idx])
            rank_matrix[cid].append(rk)
            pert_rows.append(
                {
                    "scenario": sc_name,
                    "candidate_id": cid,
                    "name_zh": r["name_zh"],
                    "score": float(sc_scores.loc[idx]),
                    "rank": rk,
                }
            )

    df["rank_min_perturbed"] = df["candidate_id"].map(lambda c: min(rank_matrix[c]))
    df["rank_max_perturbed"] = df["candidate_id"].map(lambda c: max(rank_matrix[c]))
    df["stage2_live_market_status"] = "PENDING_LIVE_VERIFICATION"
    df["stage2_review_nlp_status"] = "PENDING_LICENSED_REVIEWS"
    df["evidence_tag"] = "observed_historical"

    df = df.sort_values("stage1_base_rank").reset_index(drop=True)
    return df, pd.DataFrame(pert_rows)


def write_market_verification_artifacts(cfg: dict[str, Any]) -> list[str]:
    """Write honest market_snapshot_template.csv & market_verification_checklist.md (no fabricated live data)."""
    docs_dir = resolve_path(cfg, "docs_dir")
    docs_dir.mkdir(parents=True, exist_ok=True)

    template_cols = [
        "snapshot_date_utc", "marketplace", "candidate_id", "search_keyword", "result_position",
        "is_sponsored_ad", "asin", "parent_asin", "brand", "title", "category_bsr_name",
        "bsr_rank", "price_usd", "coupon_or_promo_usd", "rating_avg", "ratings_count",
        "bought_past_month_badge", "package_dims_in", "shipping_weight_lb", "fulfillment_type_fba_fbm",
        "seller_count", "stock_status", "source_url", "verification_note"
    ]
    pd.DataFrame(columns=template_cols).to_csv(docs_dir / "market_snapshot_template.csv", index=False, encoding="utf-8-sig")

    checklist_md = """# 当前市场核验清单与评论数据补齐方案 (Market Verification Checklist)

## 1. 当前未获取数据与诚实边界声明

本环境未连接授权的 Amazon Seller Central API、Keepa / SellerSprite 商业导出，且公开 Hugging Face 端点（`McAuley-Lab/Amazon-Reviews-2023`）在直连网络下出现 SSL 握手中断。遵循**“无合法当前数据不编造、无评论不虚构用户痛点、不绕过站点反爬或登录限制”**原则：
- **历史阶段结论**：仅确认 2018–2022 年样本内消费需求规模、买家覆盖、价格带与稳定性（`observed_historical`）。
- **第二阶段（当前竞争与评论 NLP）**：显式标记为 `PENDING_LIVE_VERIFICATION` / `PENDING_LICENSED_REVIEWS`，未用 0 值冒充未知，未静默重分配评分权重。

## 2. 人工/授权抽样执行步骤（50–150 个候选 ASIN）

1. **统一采样框**：在相同日期（如 2026-12 某工作日美西时间）、Amazon.com 美国站、同一邮编（如 `10001`）下，按 C1–C5 对应核心关键词分别检索。
2. **字段填写**：按 `docs/market_snapshot_template.csv` 记录前 20–30 个自然位 + 广告位商品（明确区分 `is_sponsored_ad`、变体 `parent_asin`、缺货与促销优惠券）。
3. **口径边界**：
   - 仅在同类目下比较 `bsr_rank`，禁止跨类目直比 BSR；
   - `bought_past_month_badge`（如 “1K+ bought in past month”）为截断下限代理，不得直接乘单价冒充精确 GMV；
   - 缺失字段保持 `NA`，不得填 `0`。

## 3. 费用、关税与合规实测核验（试销放行前必做）

- [ ] **Amazon Revenue Calculator**：输入实测外箱尺寸与包装毛重，锁定 2026 年 1 月 15 日后标准件（<$10 / $10–$50 / >$50）对应基础履约费及 3.5% 燃油物流附加费。
- [ ] **USITC HTS 与报关行复核**：确认 C1（6307.90/4202.92）、C2（8302.50）、C3（3924.90）、C4（3924.90/7323.99）、C5（3924.10）具体 10 位 HTS 编码与最新 301/对等关税税率；C5 食品接触塑料需额外核验 FDA 21 CFR 合规证明。
- [ ] **1688 / 工厂实盘报价与样品测试**：按 MOQ 300–500 件锁定含彩盒、条码贴标、跌落/承重质检及头程双清包税（DDP）报价。
- [ ] **评论语料补齐**：在网络可访问 Hugging Face 或获授权导出工具后，加载 Home & Kitchen 子集执行 TF-IDF + 人工主题编码差评归因（剔除重复、核验 verified purchase、抽检分类准确率）。
"""
    (docs_dir / "market_verification_checklist.md").write_text(checklist_md, encoding="utf-8")
    return ["docs/market_snapshot_template.csv", "docs/market_verification_checklist.md"]


def run_p3_p4(cfg: dict[str, Any]) -> dict[str, Any]:
    started = dt.datetime.now(dt.timezone.utc)
    db_path = resolve_path(cfg, "duckdb_path")
    ev_dir = resolve_path(cfg, "evidence_dir")
    marts_dir = resolve_path(cfg, "marts_dir")
    pbi_dir = resolve_path(cfg, "powerbi_dir") / "marts"
    seed = int(cfg["project"]["random_seed"])

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        lmdi_df = compute_lmdi_growth_decomposition(con)
        tests_df, reg_df, reg_meta = run_statistical_inference(con, seed=seed)
        km_eval_df, km_prof_df = run_kmeans_rfm_comparison(con, seed=seed)
        pred_df, pred_meta = run_repeat_purchase_prediction(con, seed=seed)
        backtest_df = run_demand_rolling_backtest(con)
        cand_df, pert_df = run_stage1_candidate_screening(cfg, con)
    finally:
        con.close()

    tables = {
        "growth_decomposition": lmdi_df,
        "statistical_tests": tests_df,
        "clustered_ols_regression": reg_df,
        "kmeans_eval": km_eval_df,
        "kmeans_profiles": km_prof_df,
        "repeat_purchase_prediction": pred_df,
        "demand_backtest": backtest_df,
        "candidate_screening": cand_df,
        "candidate_weight_perturbation": pert_df,
    }
    outputs = []
    for name, df in tables.items():
        for d in (ev_dir, marts_dir, pbi_dir):
            df.to_csv(d / f"{name}.csv", index=False, encoding="utf-8-sig")
        outputs.append(f"evidence/{name}.csv")

    outputs.extend(write_market_verification_artifacts(cfg))

    model_meta = {
        "clustered_ols": reg_meta,
        "repeat_purchase_prediction": pred_meta,
    }
    (ev_dir / "model_metadata.json").write_text(json.dumps(model_meta, indent=2, ensure_ascii=False), encoding="utf-8")
    outputs.append("evidence/model_metadata.json")

    write_run_manifest(
        cfg,
        stage="p3_p4_analysis",
        status="PASS",
        started_at=started,
        metrics={
            "lmdi_periods": len(lmdi_df),
            "stat_tests": len(tests_df),
            "ols_buyer_quarters": reg_meta["n_obs_buyer_quarters"],
            "ols_r2": reg_meta["r_squared"],
            "ml_test_lr_roc_auc": float(pred_df[(pred_df["model"] == "Logistic Regression (L2)") & (pred_df["split"] == "Temporal Test (2022Q4)")]["roc_auc"].iloc[0]),
            "candidates_screened": len(cand_df),
        },
        outputs=outputs,
    )
    return model_meta
