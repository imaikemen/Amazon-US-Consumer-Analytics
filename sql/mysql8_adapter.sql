-- ============================================================================
-- mysql8_adapter.sql : MySQL 8.0 Schema & Core Analytical Queries Adapter
-- NOTE: Local Windows environment has no MySQL Server installed; core analytics
-- execute on DuckDB (sql/01_ods_dwd.sql ~ 03_qa_checks.sql). This adapter
-- provides portable MySQL 8.0 DDL, window-function RFM & Cohort queries for
-- enterprise deployment. Marked as syntax-reviewed, not executed locally.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS amazon_us_consumer_analytics
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE amazon_us_consumer_analytics;

CREATE TABLE IF NOT EXISTS dim_date (
    date_key INT PRIMARY KEY,
    order_date DATE NOT NULL UNIQUE,
    year SMALLINT NOT NULL,
    quarter TINYINT NOT NULL,
    month TINYINT NOT NULL,
    year_month CHAR(7) NOT NULL,
    year_quarter CHAR(7) NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    covid_period VARCHAR(32) NOT NULL,
    shopping_event VARCHAR(32) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_consumer (
    consumer_key VARCHAR(20) PRIMARY KEY,
    age_group VARCHAR(40) NOT NULL,
    income_group VARCHAR(50) NOT NULL,
    income_tier VARCHAR(24) NOT NULL,
    education_group VARCHAR(80) NOT NULL,
    household_size VARCHAR(32) NOT NULL,
    account_users VARCHAR(32) NOT NULL,
    survey_state VARCHAR(60) NOT NULL,
    first_observed_date DATE NOT NULL,
    last_observed_date DATE NOT NULL,
    in_balanced_panel BOOLEAN NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_state (
    state_code VARCHAR(16) PRIMARY KEY,
    state_name VARCHAR(64) NOT NULL,
    census_region VARCHAR(32) NOT NULL,
    census_division VARCHAR(32) NOT NULL,
    adult_pop_2022 BIGINT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_product (
    product_key VARCHAR(32) PRIMARY KEY,
    asin_isbn VARCHAR(32) NULL,
    has_asin BOOLEAN NOT NULL,
    primary_category VARCHAR(100) NOT NULL,
    canonical_title TEXT NOT NULL,
    category_conflict_flag BOOLEAN NOT NULL,
    is_physical_product BOOLEAN NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fact_purchase_line (
    source_row_id BIGINT PRIMARY KEY,
    consumer_key VARCHAR(20) NOT NULL,
    date_key INT NOT NULL,
    order_date DATE NOT NULL,
    product_key VARCHAR(32) NOT NULL,
    state_code VARCHAR(16) NOT NULL,
    clean_category VARCHAR(100) NOT NULL,
    unit_price_usd DECIMAL(12, 2) NOT NULL,
    quantity DECIMAL(10, 2) NOT NULL,
    line_amount_usd DECIMAL(14, 2) NOT NULL,
    price_band VARCHAR(16) NOT NULL,
    is_physical_good BOOLEAN NOT NULL,
    is_exact_dup_copy BOOLEAN NOT NULL,
    is_high_value_outlier BOOLEAN NOT NULL,
    in_balanced_panel BOOLEAN NOT NULL,
    INDEX idx_fact_date (order_date),
    INDEX idx_fact_consumer (consumer_key),
    INDEX idx_fact_category (clean_category),
    CONSTRAINT fk_fact_consumer FOREIGN KEY (consumer_key) REFERENCES dim_consumer(consumer_key),
    CONSTRAINT fk_fact_date FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    CONSTRAINT fk_fact_state FOREIGN KEY (state_code) REFERENCES dim_state(state_code),
    CONSTRAINT fk_fact_product FOREIGN KEY (product_key) REFERENCES dim_product(product_key)
) ENGINE=InnoDB;

-- Example MySQL 8.0 Analytical Query: Annual YoY & Per-Buyer KPIs
WITH annual AS (
    SELECT
        d.year,
        COUNT(*) AS purchase_lines,
        SUM(f.quantity) AS total_units,
        ROUND(SUM(f.line_amount_usd), 2) AS sample_spend_usd,
        COUNT(DISTINCT f.consumer_key) AS active_buyers
    FROM fact_purchase_line f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.year
)
SELECT
    year,
    purchase_lines,
    total_units,
    sample_spend_usd,
    active_buyers,
    ROUND(sample_spend_usd / NULLIF(active_buyers, 0), 2) AS spend_per_buyer,
    ROUND((sample_spend_usd - LAG(sample_spend_usd) OVER (ORDER BY year)) * 100.0 /
          NULLIF(LAG(sample_spend_usd) OVER (ORDER BY year), 0), 2) AS spend_yoy_pct
FROM annual
ORDER BY year;

-- Example MySQL 8.0 Analytical Query: 12-Month RFM Segmentation (2022)
WITH rfm_base AS (
    SELECT
        consumer_key,
        DATEDIFF('2022-12-31', MAX(order_date)) AS recency_days,
        COUNT(DISTINCT order_date) AS frequency_days,
        ROUND(SUM(line_amount_usd), 2) AS monetary_usd
    FROM fact_purchase_line
    WHERE order_date BETWEEN '2022-01-01' AND '2022-12-31'
    GROUP BY consumer_key
),
scored AS (
    SELECT
        consumer_key, recency_days, frequency_days, monetary_usd,
        NTILE(5) OVER (ORDER BY recency_days DESC, consumer_key) AS r_score,
        NTILE(5) OVER (ORDER BY frequency_days ASC, consumer_key) AS f_score,
        NTILE(5) OVER (ORDER BY monetary_usd ASC, consumer_key) AS m_score
    FROM rfm_base
)
SELECT
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'High-Value Core'
        WHEN r_score >= 4 AND f_score >= 3 THEN 'Active Loyal'
        WHEN m_score >= 4 AND r_score <= 3 THEN 'High-Spend Cooling'
        WHEN r_score >= 4 AND f_score <= 2 THEN 'Recent Light'
        WHEN r_score = 3 THEN 'Moderate Activity'
        ELSE 'Low-Activity / Dormant-in-Sample'
    END AS rfm_segment,
    COUNT(*) AS buyers,
    ROUND(SUM(monetary_usd), 2) AS total_spend_usd
FROM scored
GROUP BY 1
ORDER BY total_spend_usd DESC;
