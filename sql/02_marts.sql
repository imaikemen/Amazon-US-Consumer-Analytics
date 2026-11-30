-- ============================================================================
-- 02_marts.sql : Analytical Data Marts (DWS / ADS) in DuckDB
-- Covers: Annual/Monthly/Quarterly Macro, Category Pareto, Price Bands,
-- Seasonality, Regional, Demographics, RFM (6/12/24m), Cohort (right-censored),
-- 3-Track Selection & Home Storage Candidate Sub-directions
-- ============================================================================

-- 1. Quality Summary Mart (exact accounting of every raw row)
CREATE OR REPLACE TABLE mart_quality_summary AS
SELECT
    qa_status,
    COUNT(*) AS line_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 4) AS line_share_pct,
    ROUND(SUM(CASE WHEN unit_price_usd > 0 AND quantity > 0 THEN unit_price_usd * quantity ELSE 0 END), 2) AS gross_amount_usd
FROM dwd_purchase_audit
GROUP BY qa_status
ORDER BY line_count DESC;

CREATE OR REPLACE TABLE mart_sensitivity_scopes AS
SELECT 'Full Valid Sample (2018-2022)' AS scope_name,
       COUNT(*) AS lines,
       ROUND(SUM(quantity), 2) AS units,
       ROUND(SUM(line_amount_usd), 2) AS spend_usd,
       COUNT(DISTINCT consumer_key) AS buyers
FROM fact_purchase_line
UNION ALL
SELECT 'Physical Goods Subset (Excl. Digital/Gift Cards)',
       COUNT(*), ROUND(SUM(quantity), 2), ROUND(SUM(line_amount_usd), 2), COUNT(DISTINCT consumer_key)
FROM fact_purchase_line WHERE is_physical_good
UNION ALL
SELECT 'Conservative Dedup (Excl. Exact-Tuple Copies)',
       COUNT(*), ROUND(SUM(quantity), 2), ROUND(SUM(line_amount_usd), 2), COUNT(DISTINCT consumer_key)
FROM fact_purchase_line WHERE NOT is_exact_dup_copy
UNION ALL
SELECT 'Excl. High-Value Lines (>$2,500)',
       COUNT(*), ROUND(SUM(quantity), 2), ROUND(SUM(line_amount_usd), 2), COUNT(DISTINCT consumer_key)
FROM fact_purchase_line WHERE NOT is_high_value_outlier
UNION ALL
SELECT 'Balanced 5-Year Panel (Active All 5 Years)',
       COUNT(*), ROUND(SUM(quantity), 2), ROUND(SUM(line_amount_usd), 2), COUNT(DISTINCT consumer_key)
FROM fact_purchase_line WHERE in_balanced_panel;

-- 2. Annual Summary Mart (with Nominal & CPI-Real 2018 USD + YoY)
CREATE OR REPLACE TABLE mart_annual_summary AS
WITH yearly_cpi AS (
    SELECT EXTRACT(YEAR FROM cpi_month) AS year, AVG(cpi_all_2018_base) AS avg_cpi_2018
    FROM ods_bls_cpi
    WHERE EXTRACT(YEAR FROM cpi_month) BETWEEN 2018 AND 2022
    GROUP BY 1
),
agg AS (
    SELECT
        f.year,
        COUNT(*) AS purchase_lines,
        ROUND(SUM(f.quantity), 2) AS total_units,
        ROUND(SUM(f.line_amount_usd), 2) AS sample_spend_usd,
        COUNT(DISTINCT f.consumer_key) AS active_buyers,
        COUNT(DISTINCT f.consumer_key || '|' || CAST(f.order_date AS VARCHAR)) AS active_purchase_days,
        ROUND(SUM(CASE WHEN f.in_balanced_panel THEN f.line_amount_usd ELSE 0 END), 2) AS balanced_spend_usd,
        COUNT(DISTINCT CASE WHEN f.in_balanced_panel THEN f.consumer_key END) AS balanced_buyers,
        ROUND(SUM(CASE WHEN f.is_physical_good THEN f.line_amount_usd ELSE 0 END), 2) AS physical_spend_usd
    FROM fact_purchase_line f
    GROUP BY f.year
)
SELECT
    a.year,
    a.purchase_lines,
    a.total_units,
    a.sample_spend_usd,
    ROUND(a.sample_spend_usd / (c.avg_cpi_2018 / 100.0), 2) AS real_spend_2018_usd,
    ROUND(c.avg_cpi_2018, 2) AS bls_cpi_2018_base,
    a.active_buyers,
    a.active_purchase_days,
    ROUND(a.sample_spend_usd / NULLIF(a.active_buyers, 0), 2) AS spend_per_buyer,
    ROUND(a.sample_spend_usd / NULLIF(a.purchase_lines, 0), 2) AS spend_per_line,
    ROUND(a.sample_spend_usd / NULLIF(a.total_units, 0), 2) AS weighted_asp,
    ROUND(a.purchase_lines * 1.0 / NULLIF(a.active_buyers, 0), 2) AS lines_per_buyer,
    ROUND(a.active_purchase_days * 1.0 / NULLIF(a.active_buyers, 0), 2) AS active_days_per_buyer,
    ROUND((a.sample_spend_usd - LAG(a.sample_spend_usd) OVER (ORDER BY a.year)) * 100.0 /
          NULLIF(LAG(a.sample_spend_usd) OVER (ORDER BY a.year), 0), 2) AS spend_yoy_pct,
    ROUND(((a.sample_spend_usd / (c.avg_cpi_2018 / 100.0)) -
           LAG(a.sample_spend_usd / (c.avg_cpi_2018 / 100.0)) OVER (ORDER BY a.year)) * 100.0 /
          NULLIF(LAG(a.sample_spend_usd / (c.avg_cpi_2018 / 100.0)) OVER (ORDER BY a.year), 0), 2) AS real_spend_yoy_pct,
    a.balanced_spend_usd,
    a.balanced_buyers,
    ROUND(a.balanced_spend_usd / NULLIF(a.balanced_buyers, 0), 2) AS balanced_spend_per_buyer,
    ROUND((a.balanced_spend_usd - LAG(a.balanced_spend_usd) OVER (ORDER BY a.year)) * 100.0 /
          NULLIF(LAG(a.balanced_spend_usd) OVER (ORDER BY a.year), 0), 2) AS balanced_yoy_pct,
    a.physical_spend_usd
FROM agg a
LEFT JOIN yearly_cpi c ON a.year = c.year
ORDER BY a.year;

-- 3. Monthly Trend Mart (60 complete months 2018-01 to 2022-12)
CREATE OR REPLACE TABLE mart_monthly_trend AS
WITH agg AS (
    SELECT
        d.year_month,
        d.year,
        d.month,
        d.quarter,
        d.covid_period,
        COUNT(*) AS purchase_lines,
        ROUND(SUM(f.quantity), 2) AS total_units,
        ROUND(SUM(f.line_amount_usd), 2) AS sample_spend_usd,
        COUNT(DISTINCT f.consumer_key) AS active_buyers,
        COUNT(DISTINCT f.consumer_key || '|' || CAST(f.order_date AS VARCHAR)) AS active_purchase_days,
        ROUND(SUM(CASE WHEN f.in_balanced_panel THEN f.line_amount_usd ELSE 0 END), 2) AS balanced_spend_usd,
        COUNT(DISTINCT CASE WHEN f.in_balanced_panel THEN f.consumer_key END) AS balanced_buyers
    FROM fact_purchase_line f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY 1, 2, 3, 4, 5
)
SELECT
    a.*,
    ROUND(c.cpi_all_2018_base, 2) AS bls_cpi_2018_base,
    ROUND(a.sample_spend_usd / NULLIF(c.cpi_all_2018_base / 100.0, 0), 2) AS real_spend_2018_usd,
    ROUND(a.sample_spend_usd / NULLIF(a.active_buyers, 0), 2) AS spend_per_buyer,
    ROUND(a.sample_spend_usd / NULLIF(a.purchase_lines, 0), 2) AS spend_per_line,
    ROUND(a.sample_spend_usd / NULLIF(a.total_units, 0), 2) AS weighted_asp,
    ROUND((a.sample_spend_usd - LAG(a.sample_spend_usd, 1) OVER (ORDER BY a.year_month)) * 100.0 /
          NULLIF(LAG(a.sample_spend_usd, 1) OVER (ORDER BY a.year_month), 0), 2) AS spend_mom_pct,
    ROUND((a.sample_spend_usd - LAG(a.sample_spend_usd, 12) OVER (ORDER BY a.year_month)) * 100.0 /
          NULLIF(LAG(a.sample_spend_usd, 12) OVER (ORDER BY a.year_month), 0), 2) AS spend_yoy_pct
FROM agg a
LEFT JOIN ods_bls_cpi c ON a.year_month = c.year_month
ORDER BY a.year_month;

-- 4. Quarterly Macro Comparison (Sample vs US Census ECOMNSA, indexed 2018-Q1 = 100)
CREATE OR REPLACE TABLE mart_quarterly_macro_compare AS
WITH q_sample AS (
    SELECT
        d.year_quarter,
        d.year,
        d.quarter,
        ROUND(SUM(f.line_amount_usd), 2) AS sample_spend_usd,
        COUNT(DISTINCT f.consumer_key) AS active_buyers,
        ROUND(SUM(CASE WHEN f.in_balanced_panel THEN f.line_amount_usd ELSE 0 END), 2) AS balanced_spend_usd
    FROM fact_purchase_line f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY 1, 2, 3
),
base AS (
    SELECT
        q.year_quarter, q.year, q.quarter,
        q.sample_spend_usd, q.active_buyers, q.balanced_spend_usd,
        e.us_ecom_sales_musd
    FROM q_sample q
    LEFT JOIN ods_census_ecomnsa e ON q.year_quarter = e.year_quarter
)
SELECT
    b.*,
    ROUND(b.sample_spend_usd * 100.0 / FIRST_VALUE(b.sample_spend_usd) OVER (ORDER BY b.year, b.quarter), 2) AS sample_index_2018q1,
    ROUND(b.balanced_spend_usd * 100.0 / FIRST_VALUE(b.balanced_spend_usd) OVER (ORDER BY b.year, b.quarter), 2) AS balanced_index_2018q1,
    ROUND(b.us_ecom_sales_musd * 100.0 / FIRST_VALUE(b.us_ecom_sales_musd) OVER (ORDER BY b.year, b.quarter), 2) AS census_ecom_index_2018q1
FROM base b
ORDER BY b.year, b.quarter;

-- 5. Seasonality Mart (Month-of-Year Index & Active-Buyer-Normalized Index)
CREATE OR REPLACE TABLE mart_seasonality AS
WITH monthly AS (
    SELECT year, month, sample_spend_usd, active_buyers, spend_per_buyer
    FROM mart_monthly_trend
),
norm AS (
    SELECT
        m.year,
        m.month,
        m.sample_spend_usd,
        m.spend_per_buyer,
        m.sample_spend_usd / AVG(m.sample_spend_usd) OVER (PARTITION BY m.year) AS raw_season_ratio,
        m.spend_per_buyer / AVG(m.spend_per_buyer) OVER (PARTITION BY m.year) AS per_buyer_season_ratio
    FROM monthly m
)
SELECT
    month,
    ROUND(AVG(raw_season_ratio) * 100.0, 2) AS spend_seasonality_index,
    ROUND(AVG(per_buyer_season_ratio) * 100.0, 2) AS per_buyer_seasonality_index,
    ROUND(STDDEV_SAMP(raw_season_ratio) * 100.0, 2) AS cross_year_sd_pts,
    ROUND(SUM(sample_spend_usd), 2) AS total_5yr_spend_usd
FROM norm
GROUP BY month
ORDER BY month;

-- 6. Category Summary & Pareto Mart
CREATE OR REPLACE TABLE mart_category_summary AS
WITH total_buyers AS (
    SELECT COUNT(DISTINCT consumer_key) AS all_buyers FROM fact_purchase_line
),
cat_monthly AS (
    SELECT
        clean_category,
        year_month,
        SUM(line_amount_usd) AS m_spend
    FROM fact_purchase_line
    GROUP BY 1, 2
),
cat_stab AS (
    SELECT
        clean_category,
        COUNT(*) AS active_months,
        ROUND(STDDEV_SAMP(m_spend) / NULLIF(AVG(m_spend), 0), 4) AS monthly_spend_cv
    FROM cat_monthly
    GROUP BY 1
),
cat_agg AS (
    SELECT
        f.clean_category,
        COUNT(*) AS purchase_lines,
        ROUND(SUM(f.quantity), 2) AS total_units,
        ROUND(SUM(f.line_amount_usd), 2) AS sample_spend_usd,
        COUNT(DISTINCT f.consumer_key) AS active_buyers,
        COUNT(DISTINCT CASE WHEN f.asin_isbn IS NOT NULL THEN f.asin_isbn END) AS distinct_asins,
        ROUND(SUM(CASE WHEN f.asin_isbn IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS asin_coverage_pct,
        ROUND(SUM(CASE WHEN f.is_physical_good THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS physical_line_pct,
        ROUND(SUM(f.line_amount_usd) / NULLIF(SUM(f.quantity), 0), 2) AS weighted_asp,
        ROUND(MEDIAN(f.unit_price_usd), 2) AS median_unit_price,
        ROUND(SUM(CASE WHEN f.year = 2018 THEN f.line_amount_usd ELSE 0 END), 2) AS spend_2018,
        ROUND(SUM(CASE WHEN f.year = 2019 THEN f.line_amount_usd ELSE 0 END), 2) AS spend_2019,
        ROUND(SUM(CASE WHEN f.year = 2021 THEN f.line_amount_usd ELSE 0 END), 2) AS spend_2021,
        ROUND(SUM(CASE WHEN f.year = 2022 THEN f.line_amount_usd ELSE 0 END), 2) AS spend_2022
    FROM fact_purchase_line f
    GROUP BY f.clean_category
)
SELECT
    DENSE_RANK() OVER (ORDER BY a.sample_spend_usd DESC) AS spend_rank,
    a.*,
    ROUND(a.sample_spend_usd * 100.0 / SUM(a.sample_spend_usd) OVER (), 4) AS spend_share_pct,
    ROUND(SUM(a.sample_spend_usd) OVER (ORDER BY a.sample_spend_usd DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) * 100.0 /
          SUM(a.sample_spend_usd) OVER (), 4) AS cum_spend_share_pct,
    ROUND(a.active_buyers * 100.0 / tb.all_buyers, 2) AS buyer_penetration_pct,
    ROUND((a.spend_2022 - a.spend_2019) * 100.0 / NULLIF(a.spend_2019, 0), 2) AS growth_2019_to_2022_pct,
    s.active_months,
    s.monthly_spend_cv
FROM cat_agg a
CROSS JOIN total_buyers tb
LEFT JOIN cat_stab s ON a.clean_category = s.clean_category
ORDER BY a.sample_spend_usd DESC;

-- 7. Price Band Summary Mart
CREATE OR REPLACE TABLE mart_price_band_summary AS
SELECT
    price_band,
    CASE price_band
        WHEN '<$10' THEN 1
        WHEN '$10-$20' THEN 2
        WHEN '$20-$35' THEN 3
        WHEN '$35-$60' THEN 4
        WHEN '$60-$100' THEN 5
        ELSE 6
    END AS band_order,
    COUNT(*) AS purchase_lines,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS line_share_pct,
    ROUND(SUM(quantity), 2) AS total_units,
    ROUND(SUM(line_amount_usd), 2) AS sample_spend_usd,
    ROUND(SUM(line_amount_usd) * 100.0 / SUM(SUM(line_amount_usd)) OVER (), 2) AS spend_share_pct,
    COUNT(DISTINCT consumer_key) AS active_buyers,
    ROUND(AVG(unit_price_usd), 2) AS mean_unit_price
FROM fact_purchase_line
GROUP BY 1, 2
ORDER BY band_order;

-- 8. State & Regional Summary Mart (with US 18+ Population Representativeness Check)
CREATE OR REPLACE TABLE mart_state_summary AS
WITH total_pop AS (
    SELECT SUM(adult_pop_2022) AS us_adult_pop FROM dim_state WHERE adult_pop_2022 IS NOT NULL
),
agg AS (
    SELECT
        f.state_code,
        s.state_name,
        s.census_region,
        s.census_division,
        s.adult_pop_2022,
        COUNT(*) AS purchase_lines,
        ROUND(SUM(f.quantity), 2) AS total_units,
        ROUND(SUM(f.line_amount_usd), 2) AS sample_spend_usd,
        COUNT(DISTINCT f.consumer_key) AS active_buyers
    FROM fact_purchase_line f
    JOIN dim_state s ON f.state_code = s.state_code
    GROUP BY 1, 2, 3, 4, 5
)
SELECT
    a.*,
    CASE WHEN a.active_buyers >= 30 THEN ROUND(a.sample_spend_usd / a.active_buyers, 2) ELSE NULL END AS spend_per_buyer_n30,
    ROUND(a.active_buyers * 100.0 / SUM(a.active_buyers) OVER (), 2) AS sample_buyer_share_pct,
    ROUND(a.adult_pop_2022 * 100.0 / tp.us_adult_pop, 2) AS us_adult_pop_share_pct,
    CASE WHEN a.active_buyers >= 30 THEN TRUE ELSE FALSE END AS meets_n30_privacy_gate
FROM agg a
CROSS JOIN total_pop tp
ORDER BY a.sample_spend_usd DESC;

-- 9. Demographic Spend Mart (Age & Income with strict n>=30 suppression)
CREATE OR REPLACE TABLE mart_demographic_summary AS
WITH buyer_totals AS (
    SELECT
        f.consumer_key,
        c.age_group,
        c.income_group,
        c.income_tier,
        c.household_size,
        COUNT(*) AS lines,
        COUNT(DISTINCT f.order_date) AS active_days,
        SUM(f.quantity) AS units,
        SUM(f.line_amount_usd) AS spend_usd,
        SUM(f.line_amount_usd) / NULLIF(SUM(f.quantity), 0) AS buyer_asp
    FROM fact_purchase_line f
    JOIN dim_consumer c ON f.consumer_key = c.consumer_key
    GROUP BY 1, 2, 3, 4, 5
)
SELECT
    'age_group' AS dimension,
    age_group AS segment,
    COUNT(*) AS buyers,
    ROUND(SUM(spend_usd), 2) AS total_spend_usd,
    ROUND(AVG(spend_usd), 2) AS mean_spend_per_buyer,
    ROUND(MEDIAN(spend_usd), 2) AS median_spend_per_buyer,
    ROUND(AVG(active_days), 2) AS mean_active_days,
    ROUND(AVG(buyer_asp), 2) AS mean_buyer_asp
FROM buyer_totals
GROUP BY 1, 2
HAVING COUNT(*) >= 30
UNION ALL
SELECT
    'income_group' AS dimension,
    income_group AS segment,
    COUNT(*) AS buyers,
    ROUND(SUM(spend_usd), 2) AS total_spend_usd,
    ROUND(AVG(spend_usd), 2) AS mean_spend_per_buyer,
    ROUND(MEDIAN(spend_usd), 2) AS median_spend_per_buyer,
    ROUND(AVG(active_days), 2) AS mean_active_days,
    ROUND(AVG(buyer_asp), 2) AS mean_buyer_asp
FROM buyer_totals
GROUP BY 1, 2
HAVING COUNT(*) >= 30
UNION ALL
SELECT
    'income_tier' AS dimension,
    income_tier AS segment,
    COUNT(*) AS buyers,
    ROUND(SUM(spend_usd), 2) AS total_spend_usd,
    ROUND(AVG(spend_usd), 2) AS mean_spend_per_buyer,
    ROUND(MEDIAN(spend_usd), 2) AS median_spend_per_buyer,
    ROUND(AVG(active_days), 2) AS mean_active_days,
    ROUND(AVG(buyer_asp), 2) AS mean_buyer_asp
FROM buyer_totals
GROUP BY 1, 2
HAVING COUNT(*) >= 30;

-- 10. RFM Customer Table (12-Month Primary Window: 2022-01-01 to 2022-12-31; F = active purchase days)
CREATE OR REPLACE TABLE mart_rfm_12m_buyers AS
WITH base AS (
    SELECT
        f.consumer_key,
        DATE_DIFF('day', MAX(f.order_date), DATE '2022-12-31') AS recency_days,
        COUNT(DISTINCT f.order_date) AS frequency_days,
        COUNT(*) AS purchase_lines,
        ROUND(SUM(f.line_amount_usd), 2) AS monetary_usd
    FROM fact_purchase_line f
    WHERE f.order_date BETWEEN DATE '2022-01-01' AND DATE '2022-12-31'
    GROUP BY f.consumer_key
),
scored AS (
    SELECT
        b.*,
        NTILE(5) OVER (ORDER BY b.recency_days DESC, b.consumer_key) AS r_score,
        NTILE(5) OVER (ORDER BY b.frequency_days ASC, b.consumer_key) AS f_score,
        NTILE(5) OVER (ORDER BY b.monetary_usd ASC, b.consumer_key) AS m_score
    FROM base b
)
SELECT
    s.*,
    CASE
        WHEN s.r_score >= 4 AND s.f_score >= 4 AND s.m_score >= 4 THEN 'High-Value Core'
        WHEN s.r_score >= 4 AND s.f_score >= 3 THEN 'Active Loyal'
        WHEN s.m_score >= 4 AND s.r_score <= 3 THEN 'High-Spend Cooling'
        WHEN s.r_score >= 4 AND s.f_score <= 2 THEN 'Recent Light'
        WHEN s.r_score = 3 THEN 'Moderate Activity'
        ELSE 'Low-Activity / Dormant-in-Sample'
    END AS rfm_segment
FROM scored s;

CREATE OR REPLACE TABLE mart_rfm_summary AS
SELECT
    '12m (2022)' AS window_label,
    rfm_segment,
    COUNT(*) AS buyers,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS buyer_share_pct,
    ROUND(SUM(monetary_usd), 2) AS total_spend_usd,
    ROUND(SUM(monetary_usd) * 100.0 / SUM(SUM(monetary_usd)) OVER (), 2) AS spend_share_pct,
    ROUND(MEDIAN(recency_days), 1) AS median_recency_days,
    ROUND(MEDIAN(frequency_days), 1) AS median_active_days,
    ROUND(MEDIAN(monetary_usd), 2) AS median_monetary_usd
FROM mart_rfm_12m_buyers
GROUP BY rfm_segment
ORDER BY total_spend_usd DESC;

-- RFM Window Sensitivity (6m vs 12m vs 24m)
CREATE OR REPLACE TABLE mart_rfm_window_sensitivity AS
WITH w6 AS (
    SELECT '6m (2022H2)' AS window_label, COUNT(DISTINCT consumer_key) AS buyers,
           ROUND(SUM(spend_c), 2) AS spend_usd,
           ROUND(MEDIAN(days_cnt), 1) AS median_active_days,
           ROUND(MEDIAN(spend_c), 2) AS median_spend
    FROM (
        SELECT consumer_key, COUNT(DISTINCT order_date) AS days_cnt, SUM(line_amount_usd) AS spend_c
        FROM fact_purchase_line WHERE order_date BETWEEN DATE '2022-07-01' AND DATE '2022-12-31'
        GROUP BY 1
    )
),
w12 AS (
    SELECT '12m (2022)' AS window_label, COUNT(*) AS buyers,
           ROUND(SUM(monetary_usd), 2) AS spend_usd,
           ROUND(MEDIAN(frequency_days), 1) AS median_active_days,
           ROUND(MEDIAN(monetary_usd), 2) AS median_spend
    FROM mart_rfm_12m_buyers
),
w24 AS (
    SELECT '24m (2021-2022)' AS window_label, COUNT(DISTINCT consumer_key) AS buyers,
           ROUND(SUM(spend_c), 2) AS spend_usd,
           ROUND(MEDIAN(days_cnt), 1) AS median_active_days,
           ROUND(MEDIAN(spend_c), 2) AS median_spend
    FROM (
        SELECT consumer_key, COUNT(DISTINCT order_date) AS days_cnt, SUM(line_amount_usd) AS spend_c
        FROM fact_purchase_line WHERE order_date BETWEEN DATE '2021-01-01' AND DATE '2022-12-31'
        GROUP BY 1
    )
)
SELECT * FROM w6 UNION ALL SELECT * FROM w12 UNION ALL SELECT * FROM w24;

-- 11. Cohort Retention Matrix (First-Observed Purchase Month; Right-Censored Cells Masked as NULL)
CREATE OR REPLACE TABLE mart_cohort_retention AS
WITH buyer_months AS (
    SELECT DISTINCT
        consumer_key,
        DATE_TRUNC('month', order_date) AS purchase_month
    FROM fact_purchase_line
),
first_m AS (
    SELECT
        consumer_key,
        MIN(purchase_month) AS cohort_month
    FROM buyer_months
    GROUP BY consumer_key
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*) AS cohort_buyers
    FROM first_m
    GROUP BY cohort_month
),
offsets AS (
    SELECT CAST(k AS INTEGER) AS month_offset
    FROM generate_series(0, 12) AS t(k)
),
activity AS (
    SELECT
        f.cohort_month,
        CAST(DATE_DIFF('month', f.cohort_month, b.purchase_month) AS INTEGER) AS month_offset,
        COUNT(DISTINCT b.consumer_key) AS retained_buyers
    FROM first_m f
    JOIN buyer_months b ON f.consumer_key = b.consumer_key
    WHERE DATE_DIFF('month', f.cohort_month, b.purchase_month) BETWEEN 0 AND 12
    GROUP BY 1, 2
)
SELECT
    STRFTIME(cs.cohort_month, '%Y-%m') AS cohort_month,
    cs.cohort_buyers,
    o.month_offset,
    CASE
        WHEN cs.cohort_month + (o.month_offset * INTERVAL 1 MONTH) > DATE '2022-12-01' THEN TRUE
        ELSE FALSE
    END AS is_right_censored,
    CASE
        WHEN cs.cohort_month + (o.month_offset * INTERVAL 1 MONTH) > DATE '2022-12-01' THEN NULL
        ELSE COALESCE(a.retained_buyers, 0)
    END AS retained_buyers,
    CASE
        WHEN cs.cohort_month + (o.month_offset * INTERVAL 1 MONTH) > DATE '2022-12-01' THEN NULL
        ELSE ROUND(COALESCE(a.retained_buyers, 0) * 100.0 / NULLIF(cs.cohort_buyers, 0), 2)
    END AS retention_rate_pct
FROM cohort_sizes cs
CROSS JOIN offsets o
LEFT JOIN activity a ON cs.cohort_month = a.cohort_month AND o.month_offset = a.month_offset
WHERE cs.cohort_buyers >= 30
ORDER BY cohort_month, month_offset;

-- 12. Candidate Track Comparison (Home Storage vs Non-Electric Pet vs Non-Electric Office Organization)
CREATE OR REPLACE TABLE mart_track_lines AS
WITH tagged AS (
    SELECT
        f.*,
        CASE
            WHEN REGEXP_MATCHES(
                LOWER(f.title),
                '(baby|infant|toddler|child|kid|supplement|vitamin|medicine|medical|battery|lithium|electric|cordless|rechargeable|food|snack|treat|edible|kibble|chew)'
            ) THEN TRUE
            ELSE FALSE
        END AS has_excluded_risk_kw,
        CASE
            WHEN f.is_physical_good AND (
                f.clean_category IN (
                    'STORAGE_BOX', 'STORAGE_BAG', 'STORAGE_DRAWER', 'STORAGE_HOOK',
                    'STORAGE_RACK', 'STORAGE_BINDER', 'HOME_ORGANIZER', 'CLOTHES_HANGER',
                    'CLOTHES_RACK', 'LAUNDRY_HAMPER', 'BASKET', 'FOOD_STORAGE_CONTAINER',
                    'CONTAINER', 'SHELF', 'CADDY', 'HANGING_ROD', 'SHOE_RACK'
                )
                OR (
                    f.clean_category IN ('HOME', 'KITCHEN', 'HOME_BED_AND_BATH', 'FURNITURE', 'UNKNOWN')
                    AND REGEXP_MATCHES(
                        LOWER(f.title),
                        '(storage bag|storage bin|storage box|closet organizer|drawer organizer|over the door hook|wall hook|clothes hanger|velvet hanger|pantry container|food storage container|shoe rack|laundry hamper|stackable bin|under bed storage|vacuum storage bag)'
                    )
                )
            ) THEN 'Home Storage & Organization'
            WHEN f.is_physical_good AND (
                f.clean_category IN (
                    'PET_TOY', 'PET_APPAREL', 'PET_BED_MAT', 'LEASH', 'ANIMAL_COLLAR',
                    'ANIMAL_HARNESS', 'PET_FEEDER', 'LITTER_BOX', 'ANIMAL_CAGE', 'PET_SUPPLIES'
                )
                OR REGEXP_MATCHES(
                    LOWER(f.title),
                    '(dog leash|dog collar|cat toy|dog toy|pet bed|cat tree|litter mat|dog harness|pet grooming brush|dog bowl|cat scratching)'
                )
            ) THEN 'Non-Electric Pet Supplies'
            WHEN f.is_physical_good AND (
                f.clean_category IN (
                    'OFFICE_PRODUCTS', 'DESK_ORGANIZER', 'FILE_FOLDER', 'BINDER',
                    'PAPER_CLIP', 'STORAGE_BINDER', 'DESK_ACCESSORY', 'PENCIL_CASE'
                )
                AND REGEXP_MATCHES(
                    LOWER(f.title),
                    '(desk organizer|file organizer|magazine holder|pen holder|drawer tray|desktop organizer|cable management box|file folder|storage clipboard|bookend)'
                )
            ) THEN 'Non-Electric Office Organization'
            ELSE NULL
        END AS candidate_track
    FROM fact_purchase_line f
)
SELECT *
FROM tagged
WHERE candidate_track IS NOT NULL
  AND NOT has_excluded_risk_kw;

CREATE OR REPLACE TABLE mart_track_comparison AS
WITH total_buyers AS (
    SELECT COUNT(DISTINCT consumer_key) AS all_buyers FROM fact_purchase_line
),
m_cv AS (
    SELECT
        candidate_track,
        ROUND(STDDEV_SAMP(m_spend) / NULLIF(AVG(m_spend), 0), 4) AS monthly_spend_cv
    FROM (
        SELECT candidate_track, year_month, SUM(line_amount_usd) AS m_spend
        FROM mart_track_lines
        GROUP BY 1, 2
    )
    GROUP BY 1
)
SELECT
    t.candidate_track,
    COUNT(*) AS purchase_lines,
    ROUND(SUM(t.quantity), 2) AS total_units,
    ROUND(SUM(t.line_amount_usd), 2) AS sample_spend_usd,
    COUNT(DISTINCT t.consumer_key) AS active_buyers,
    ROUND(COUNT(DISTINCT t.consumer_key) * 100.0 / tb.all_buyers, 2) AS buyer_penetration_pct,
    COUNT(DISTINCT CASE WHEN t.asin_isbn IS NOT NULL THEN t.asin_isbn END) AS distinct_asins,
    ROUND(SUM(CASE WHEN t.asin_isbn IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS asin_coverage_pct,
    ROUND(SUM(t.line_amount_usd) / NULLIF(SUM(t.quantity), 0), 2) AS weighted_asp,
    ROUND(MEDIAN(t.unit_price_usd), 2) AS median_unit_price,
    ROUND(SUM(CASE WHEN t.unit_price_usd BETWEEN 10.0 AND 50.0 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS target_band_10_50_pct,
    ROUND(SUM(CASE WHEN t.year = 2019 THEN t.line_amount_usd ELSE 0 END), 2) AS spend_2019,
    ROUND(SUM(CASE WHEN t.year = 2022 THEN t.line_amount_usd ELSE 0 END), 2) AS spend_2022,
    ROUND((SUM(CASE WHEN t.year = 2022 THEN t.line_amount_usd ELSE 0 END) -
           SUM(CASE WHEN t.year = 2019 THEN t.line_amount_usd ELSE 0 END)) * 100.0 /
          NULLIF(SUM(CASE WHEN t.year = 2019 THEN t.line_amount_usd ELSE 0 END), 0), 2) AS growth_2019_2022_pct,
    mc.monthly_spend_cv
FROM mart_track_lines t
CROSS JOIN total_buyers tb
LEFT JOIN m_cv mc ON t.candidate_track = mc.candidate_track
GROUP BY t.candidate_track, tb.all_buyers, mc.monthly_spend_cv
ORDER BY sample_spend_usd DESC;

-- 13. Selected Track Deep-Dive: Home Storage & Organization -> 5 Concrete Candidate Sub-Directions
CREATE OR REPLACE TABLE mart_storage_candidate_lines AS
WITH base AS (
    SELECT
        t.*,
        CASE
            WHEN t.clean_category = 'STORAGE_BAG'
              OR REGEXP_MATCHES(LOWER(t.title), '(storage bag|vacuum storage|under bed storage|garment bag|blanket storage|comforter storage|closet bag)')
            THEN 'C1'
            WHEN t.clean_category = 'STORAGE_HOOK'
              OR REGEXP_MATCHES(LOWER(t.title), '(over the door hook|wall hook|adhesive hook|coat hook|utility hook|wreath hanger|towel hook|robe hook)')
            THEN 'C2'
            WHEN t.clean_category IN ('STORAGE_BOX', 'STORAGE_DRAWER', 'HOME_ORGANIZER')
              OR REGEXP_MATCHES(LOWER(t.title), '(drawer organizer|storage bin|storage box|stackable bin|cube storage|desk organizer|makeup organizer|closet bin)')
            THEN 'C3'
            WHEN t.clean_category IN ('CLOTHES_HANGER', 'CLOTHES_RACK', 'HANGING_ROD')
              OR REGEXP_MATCHES(LOWER(t.title), '(clothes hanger|velvet hanger|coat hanger|pants hanger|closet rod|skirt hanger|space saving hanger)')
            THEN 'C4'
            WHEN t.clean_category IN ('FOOD_STORAGE_CONTAINER', 'CONTAINER')
              OR REGEXP_MATCHES(LOWER(t.title), '(food storage container|pantry container|airtight container|cereal container|meal prep container|canister set)')
            THEN 'C5'
            ELSE 'OTHER_STORAGE'
        END AS candidate_id
    FROM mart_track_lines t
    WHERE t.candidate_track = 'Home Storage & Organization'
)
SELECT * FROM base;

CREATE OR REPLACE TABLE mart_storage_candidates AS
WITH labels(candidate_id, name_zh, name_en) AS (
    VALUES
        ('C1', '可折叠衣物棉被收纳袋（无纺布/牛津布套装）', 'Foldable Clothes & Bedding Storage Bags'),
        ('C2', '免打孔壁挂/门后收纳挂钩（金属/不锈钢款）', 'Wall & Over-the-Door Storage Hooks'),
        ('C3', '模块化抽屉分隔/可叠放桌面收纳盒（PP/PET）', 'Modular Drawer Organizers & Stackable Bins'),
        ('C4', '防滑植绒/多层省空间衣柜衣架套装', 'Space-Saving Closet Hangers & Organizers'),
        ('C5', '厨房食品级干货密封收纳罐套装（非电）', 'Kitchen Pantry Airtight Containers')
),
m_cv AS (
    SELECT
        candidate_id,
        ROUND(STDDEV_SAMP(m_spend) / NULLIF(AVG(m_spend), 0), 4) AS monthly_spend_cv
    FROM (
        SELECT candidate_id, year_month, SUM(line_amount_usd) AS m_spend
        FROM mart_storage_candidate_lines
        WHERE candidate_id <> 'OTHER_STORAGE'
        GROUP BY 1, 2
    )
    GROUP BY 1
),
asin_top10 AS (
    SELECT
        candidate_id,
        ROUND(SUM(CASE WHEN rn <= 10 THEN asin_spend ELSE 0 END) * 100.0 / NULLIF(SUM(asin_spend), 0), 2) AS top10_asin_spend_share_pct
    FROM (
        SELECT
            candidate_id,
            asin_isbn,
            SUM(line_amount_usd) AS asin_spend,
            ROW_NUMBER() OVER (PARTITION BY candidate_id ORDER BY SUM(line_amount_usd) DESC) AS rn
        FROM mart_storage_candidate_lines
        WHERE candidate_id <> 'OTHER_STORAGE' AND asin_isbn IS NOT NULL
        GROUP BY 1, 2
    )
    GROUP BY 1
)
SELECT
    l.candidate_id,
    l.name_zh,
    l.name_en,
    COUNT(*) AS purchase_lines,
    ROUND(SUM(s.quantity), 2) AS total_units,
    ROUND(SUM(s.line_amount_usd), 2) AS sample_spend_usd,
    COUNT(DISTINCT s.consumer_key) AS active_buyers,
    COUNT(DISTINCT CASE WHEN s.asin_isbn IS NOT NULL THEN s.asin_isbn END) AS distinct_asins,
    ROUND(SUM(s.line_amount_usd) / NULLIF(SUM(s.quantity), 0), 2) AS weighted_asp,
    ROUND(MEDIAN(s.unit_price_usd), 2) AS median_unit_price,
    ROUND(QUANTILE_CONT(s.unit_price_usd, 0.25), 2) AS p25_price,
    ROUND(QUANTILE_CONT(s.unit_price_usd, 0.75), 2) AS p75_price,
    ROUND(SUM(CASE WHEN s.year IN (2018, 2019) THEN s.line_amount_usd ELSE 0 END), 2) AS spend_2018_2019,
    ROUND(SUM(CASE WHEN s.year IN (2021, 2022) THEN s.line_amount_usd ELSE 0 END), 2) AS spend_2021_2022,
    ROUND((SUM(CASE WHEN s.year IN (2021, 2022) THEN s.line_amount_usd ELSE 0 END) -
           SUM(CASE WHEN s.year IN (2018, 2019) THEN s.line_amount_usd ELSE 0 END)) * 100.0 /
          NULLIF(SUM(CASE WHEN s.year IN (2018, 2019) THEN s.line_amount_usd ELSE 0 END), 0), 2) AS growth_2122_vs_1819_pct,
    mc.monthly_spend_cv,
    at10.top10_asin_spend_share_pct
FROM labels l
JOIN mart_storage_candidate_lines s ON l.candidate_id = s.candidate_id
LEFT JOIN m_cv mc ON l.candidate_id = mc.candidate_id
LEFT JOIN asin_top10 at10 ON l.candidate_id = at10.candidate_id
GROUP BY l.candidate_id, l.name_zh, l.name_en, mc.monthly_spend_cv, at10.top10_asin_spend_share_pct
ORDER BY sample_spend_usd DESC;
