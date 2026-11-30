-- ============================================================================
-- 03_qa_checks.sql : Automated SQL Integrity & Multi-Grain Reconciliation
-- Every check returns: check_name, expected_val, actual_val, diff_val, status
-- ============================================================================

CREATE OR REPLACE TABLE mart_sql_qa_checks AS
WITH
pk_consumer AS (
    SELECT 'pk_dim_consumer_unique' AS check_name,
           CAST(COUNT(*) AS DOUBLE) AS expected_val,
           CAST(COUNT(DISTINCT consumer_key) AS DOUBLE) AS actual_val
    FROM dim_consumer
),
pk_date AS (
    SELECT 'pk_dim_date_unique',
           CAST(COUNT(*) AS DOUBLE),
           CAST(COUNT(DISTINCT date_key) AS DOUBLE)
    FROM dim_date
),
pk_state AS (
    SELECT 'pk_dim_state_unique',
           CAST(COUNT(*) AS DOUBLE),
           CAST(COUNT(DISTINCT state_code) AS DOUBLE)
    FROM dim_state
),
pk_product AS (
    SELECT 'pk_dim_product_unique',
           CAST(COUNT(*) AS DOUBLE),
           CAST(COUNT(DISTINCT product_key) AS DOUBLE)
    FROM dim_product
),
fk_consumer AS (
    SELECT 'fk_fact_to_dim_consumer_zero_orphans',
           0.0,
           CAST(COUNT(*) AS DOUBLE)
    FROM fact_purchase_line f
    LEFT JOIN dim_consumer c ON f.consumer_key = c.consumer_key
    WHERE c.consumer_key IS NULL
),
fk_date AS (
    SELECT 'fk_fact_to_dim_date_zero_orphans',
           0.0,
           CAST(COUNT(*) AS DOUBLE)
    FROM fact_purchase_line f
    LEFT JOIN dim_date d ON f.date_key = d.date_key
    WHERE d.date_key IS NULL
),
fk_state AS (
    SELECT 'fk_fact_to_dim_state_zero_orphans',
           0.0,
           CAST(COUNT(*) AS DOUBLE)
    FROM fact_purchase_line f
    LEFT JOIN dim_state s ON f.state_code = s.state_code
    WHERE s.state_code IS NULL
),
fk_product AS (
    SELECT 'fk_fact_to_dim_product_zero_orphans',
           0.0,
           CAST(COUNT(*) AS DOUBLE)
    FROM fact_purchase_line f
    LEFT JOIN dim_product p ON f.product_key = p.product_key
    WHERE p.product_key IS NULL
),
join_no_inflation_rows AS (
    SELECT 'star_join_row_count_no_inflation',
           CAST((SELECT COUNT(*) FROM fact_purchase_line) AS DOUBLE),
           CAST(COUNT(*) AS DOUBLE)
    FROM fact_purchase_line f
    JOIN dim_consumer c ON f.consumer_key = c.consumer_key
    JOIN dim_date d ON f.date_key = d.date_key
    JOIN dim_state s ON f.state_code = s.state_code
    JOIN dim_product p ON f.product_key = p.product_key
),
join_no_inflation_spend AS (
    SELECT 'star_join_spend_usd_no_inflation',
           ROUND((SELECT SUM(line_amount_usd) FROM fact_purchase_line), 2),
           ROUND(SUM(f.line_amount_usd), 2)
    FROM fact_purchase_line f
    JOIN dim_consumer c ON f.consumer_key = c.consumer_key
    JOIN dim_date d ON f.date_key = d.date_key
    JOIN dim_state s ON f.state_code = s.state_code
    JOIN dim_product p ON f.product_key = p.product_key
),
domain_positive AS (
    SELECT 'domain_positive_price_qty_amount',
           0.0,
           CAST(COUNT(*) AS DOUBLE)
    FROM fact_purchase_line
    WHERE unit_price_usd <= 0 OR quantity <= 0 OR line_amount_usd <= 0
       OR order_date < DATE '2018-01-01' OR order_date > DATE '2022-12-31'
),
reconcile_annual_spend AS (
    SELECT 'reconcile_fact_vs_annual_spend',
           ROUND((SELECT SUM(line_amount_usd) FROM fact_purchase_line), 2),
           ROUND((SELECT SUM(sample_spend_usd) FROM mart_annual_summary), 2)
),
reconcile_monthly_spend AS (
    SELECT 'reconcile_fact_vs_monthly_spend',
           ROUND((SELECT SUM(line_amount_usd) FROM fact_purchase_line), 2),
           ROUND((SELECT SUM(sample_spend_usd) FROM mart_monthly_trend), 2)
),
reconcile_category_spend AS (
    SELECT 'reconcile_fact_vs_category_spend',
           ROUND((SELECT SUM(line_amount_usd) FROM fact_purchase_line), 2),
           ROUND((SELECT SUM(sample_spend_usd) FROM mart_category_summary), 2)
),
reconcile_state_spend AS (
    SELECT 'reconcile_fact_vs_state_spend',
           ROUND((SELECT SUM(line_amount_usd) FROM fact_purchase_line), 2),
           ROUND((SELECT SUM(sample_spend_usd) FROM mart_state_summary), 2)
),
reconcile_price_band_spend AS (
    SELECT 'reconcile_fact_vs_price_band_spend',
           ROUND((SELECT SUM(line_amount_usd) FROM fact_purchase_line), 2),
           ROUND((SELECT SUM(sample_spend_usd) FROM mart_price_band_summary), 2)
),
reconcile_audit_rows AS (
    SELECT 'reconcile_ods_vs_audit_row_count',
           CAST((SELECT COUNT(*) FROM ods_amazon_purchases) AS DOUBLE),
           CAST((SELECT SUM(line_count) FROM mart_quality_summary) AS DOUBLE)
),
all_checks AS (
    SELECT * FROM pk_consumer
    UNION ALL SELECT * FROM pk_date
    UNION ALL SELECT * FROM pk_state
    UNION ALL SELECT * FROM pk_product
    UNION ALL SELECT * FROM fk_consumer
    UNION ALL SELECT * FROM fk_date
    UNION ALL SELECT * FROM fk_state
    UNION ALL SELECT * FROM fk_product
    UNION ALL SELECT * FROM join_no_inflation_rows
    UNION ALL SELECT * FROM join_no_inflation_spend
    UNION ALL SELECT * FROM domain_positive
    UNION ALL SELECT * FROM reconcile_annual_spend
    UNION ALL SELECT * FROM reconcile_monthly_spend
    UNION ALL SELECT * FROM reconcile_category_spend
    UNION ALL SELECT * FROM reconcile_state_spend
    UNION ALL SELECT * FROM reconcile_price_band_spend
    UNION ALL SELECT * FROM reconcile_audit_rows
)
SELECT
    check_name,
    expected_val,
    actual_val,
    ROUND(actual_val - expected_val, 4) AS diff_val,
    CASE WHEN ABS(actual_val - expected_val) <= 0.05 THEN 'PASS' ELSE 'FAIL' END AS status
FROM all_checks;
