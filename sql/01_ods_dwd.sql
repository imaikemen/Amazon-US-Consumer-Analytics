-- ============================================================================
-- 01_ods_dwd.sql : ODS Ingestion, Data Quality Audit & Star Schema DWD (DuckDB)
-- Project: Amazon US Consumer Analytics & Cross-border Product Selection
-- ============================================================================

-- 1. ODS: Read raw CSVs verbatim with deterministic row numbering
CREATE OR REPLACE TABLE ods_amazon_purchases AS
SELECT
    ROW_NUMBER() OVER () AS source_row_id,
    'data/raw/amazon-purchases.csv' AS source_file,
    TRY_CAST("Order Date" AS DATE) AS order_date,
    "Order Date" AS raw_order_date,
    TRY_CAST("Purchase Price Per Unit" AS DOUBLE) AS unit_price_usd,
    TRY_CAST("Quantity" AS DOUBLE) AS quantity,
    NULLIF(TRIM(UPPER(CAST("Shipping Address State" AS VARCHAR))), '') AS raw_state,
    NULLIF(TRIM(CAST("Title" AS VARCHAR)), '') AS raw_title,
    NULLIF(TRIM(CAST("ASIN/ISBN (Product Code)" AS VARCHAR)), '') AS raw_asin,
    NULLIF(TRIM(UPPER(CAST("Category" AS VARCHAR))), '') AS raw_category,
    NULLIF(TRIM(CAST("Survey ResponseID" AS VARCHAR)), '') AS raw_response_id
FROM read_csv_auto('data/raw/amazon-purchases.csv', all_varchar=TRUE, header=TRUE);

CREATE OR REPLACE TABLE ods_survey AS
SELECT
    ROW_NUMBER() OVER () AS survey_row_id,
    NULLIF(TRIM(CAST("Survey ResponseID" AS VARCHAR)), '') AS raw_response_id,
    COALESCE(NULLIF(TRIM(CAST("Q-demos-age" AS VARCHAR)), ''), 'Unknown') AS age_group,
    COALESCE(NULLIF(TRIM(CAST("Q-demos-income" AS VARCHAR)), ''), 'Unknown') AS income_group,
    COALESCE(NULLIF(TRIM(CAST("Q-demos-education" AS VARCHAR)), ''), 'Unknown') AS education_group,
    COALESCE(NULLIF(TRIM(CAST("Q-amazon-use-hh-size" AS VARCHAR)), ''), 'Unknown') AS household_size,
    COALESCE(NULLIF(TRIM(CAST("Q-amazon-use-howmany" AS VARCHAR)), ''), 'Unknown') AS account_users,
    COALESCE(NULLIF(TRIM(CAST("Q-demos-state" AS VARCHAR)), ''), 'Unknown') AS survey_state
FROM read_csv_auto('data/raw/survey.csv', all_varchar=TRUE, header=TRUE);
-- Privacy note: Sensitive survey columns (race, ethnicity, gender, sexual orientation,
-- substance use, health/medical status, life changes) are intentionally NOT loaded.

-- External public-domain US Census & BLS CPI reference series (macro context only)
CREATE OR REPLACE TABLE ods_bls_cpi AS
SELECT
    TRY_CAST("DATE" AS DATE) AS cpi_month,
    STRFTIME(TRY_CAST("DATE" AS DATE), '%Y-%m') AS year_month,
    TRY_CAST("ALL" AS DOUBLE) AS cpi_all_2018_base
FROM read_csv_auto('data/raw/external/CPI_base_2018_multiple_categories.csv', header=TRUE)
WHERE TRY_CAST("DATE" AS DATE) IS NOT NULL
  AND TRY_CAST("ALL" AS DOUBLE) IS NOT NULL;

CREATE OR REPLACE TABLE ods_census_ecomnsa AS
SELECT
    TRY_CAST("date" AS DATE) AS quarter_start,
    EXTRACT(YEAR FROM TRY_CAST("date" AS DATE)) AS year,
    EXTRACT(QUARTER FROM TRY_CAST("date" AS DATE)) AS quarter,
    CAST(EXTRACT(YEAR FROM TRY_CAST("date" AS DATE)) AS VARCHAR) || '-Q' ||
        CAST(EXTRACT(QUARTER FROM TRY_CAST("date" AS DATE)) AS VARCHAR) AS year_quarter,
    TRY_CAST("ECOMNSA" AS DOUBLE) AS us_ecom_sales_musd
FROM read_csv_auto('data/raw/external/ecommerce-retail-sales-quarterly-not-seasonally-adjusted-ECOMNSA.csv', header=TRUE)
WHERE TRY_CAST("date" AS DATE) IS NOT NULL;

CREATE OR REPLACE TABLE ods_state_region AS
SELECT
    TRIM(UPPER(CAST("State Code" AS VARCHAR))) AS state_code,
    TRIM(CAST("State" AS VARCHAR)) AS state_name,
    TRIM(CAST("Region" AS VARCHAR)) AS census_region,
    TRIM(CAST("Division" AS VARCHAR)) AS census_division
FROM read_csv_auto('data/raw/external/us-census-bureau-regions-and-divisions.csv', header=TRUE);

CREATE OR REPLACE TABLE ods_state_pop AS
SELECT
    TRIM(CAST("state" AS VARCHAR)) AS state_name,
    TRY_CAST(REPLACE(CAST("population" AS VARCHAR), ',', '') AS BIGINT) AS adult_pop_2022
FROM read_csv_auto('data/raw/external/population-by-state.csv', header=TRUE)
WHERE "state" IS NOT NULL;

-- 2. Data Quality Audit Table (every raw row classified with transparent exclusion/flag rules)
CREATE OR REPLACE TABLE dwd_purchase_audit AS
WITH base AS (
    SELECT
        p.*,
        ROUND(COALESCE(p.unit_price_usd, 0.0) * COALESCE(p.quantity, 0.0), 2) AS raw_line_amount_usd,
        CASE
            WHEN p.raw_response_id IS NULL THEN 'missing_consumer_id'
            WHEN p.order_date IS NULL THEN 'invalid_date'
            WHEN p.order_date < DATE '2018-01-01' THEN 'before_2018_window'
            WHEN p.order_date > DATE '2022-12-31' THEN 'after_2022_window'
            WHEN p.unit_price_usd IS NULL OR p.unit_price_usd <= 0 THEN 'non_positive_or_null_price'
            WHEN p.quantity IS NULL OR p.quantity <= 0 THEN 'non_positive_or_null_qty'
            ELSE 'valid_in_window'
        END AS qa_status,
        CASE
            WHEN COALESCE(p.raw_category, '') IN (
                'ABIS_EBOOKS', 'DIGITAL_TEXT', 'DIGITAL_AUDIO', 'DIGITAL_VIDEO',
                'GIFT_CARD', 'GC_GIFT_CARD', 'APP', 'MOBILE_APPLICATION',
                'SUBSCRIPTION', 'WARRANTY', 'DOWNLOADABLE_SOFTWARE', 'VIRTUAL_PRODUCT',
                'MUSIC_DOWNLOAD', 'MOVIE_DOWNLOAD'
            )
            OR REGEXP_MATCHES(
                LOWER(COALESCE(p.raw_title, '')),
                '(gift card|egift|kindle edition|audible|digital code|online game code|protection plan|extended warranty|subscription|membership)'
            )
            THEN FALSE
            ELSE TRUE
        END AS is_physical_good
    FROM ods_amazon_purchases p
),
dedup_flag AS (
    SELECT
        b.*,
        CASE
            WHEN b.qa_status = 'valid_in_window' AND ROW_NUMBER() OVER (
                PARTITION BY b.raw_response_id, b.order_date,
                             COALESCE(b.raw_asin, 'NO_ASIN'),
                             b.unit_price_usd, b.quantity,
                             COALESCE(b.raw_state, 'UNK'),
                             COALESCE(b.raw_title, 'NO_TITLE')
                ORDER BY b.source_row_id
            ) > 1 THEN TRUE
            ELSE FALSE
        END AS is_exact_dup_copy,
        CASE
            WHEN b.qa_status = 'valid_in_window' AND b.raw_line_amount_usd > 2500.0 THEN TRUE
            ELSE FALSE
        END AS is_high_value_outlier
    FROM base b
)
SELECT * FROM dedup_flag;

-- 3. Star Schema Dimensions (Strict 1:N primary keys)

-- 3.1 dim_date (full continuous calendar 2018-01-01 to 2022-12-31)
CREATE OR REPLACE TABLE dim_date AS
WITH dates AS (
    SELECT CAST(gs AS DATE) AS order_date
    FROM generate_series(DATE '2018-01-01', DATE '2022-12-31', INTERVAL 1 DAY) AS t(gs)
)
SELECT
    CAST(STRFTIME(order_date, '%Y%m%d') AS INTEGER) AS date_key,
    order_date,
    EXTRACT(YEAR FROM order_date) AS year,
    EXTRACT(QUARTER FROM order_date) AS quarter,
    EXTRACT(MONTH FROM order_date) AS month,
    EXTRACT(DAY FROM order_date) AS day_of_month,
    EXTRACT(ISODOW FROM order_date) AS iso_dow,
    STRFTIME(order_date, '%Y-%m') AS year_month,
    CAST(EXTRACT(YEAR FROM order_date) AS VARCHAR) || '-Q' || CAST(EXTRACT(QUARTER FROM order_date) AS VARCHAR) AS year_quarter,
    CASE WHEN EXTRACT(ISODOW FROM order_date) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend,
    CASE
        WHEN order_date < DATE '2020-03-01' THEN 'Pre-COVID (2018-01~2020-02)'
        WHEN order_date <= DATE '2021-06-30' THEN 'COVID Surge (2020-03~2021-06)'
        ELSE 'Post-Surge (2021-07~2022-12)'
    END AS covid_period,
    CASE
        -- Historical Amazon Prime Day dates (2018-07-16..17, 2019-07-15..16, 2020-10-13..14, 2021-06-21..22, 2022-07-12..13 & 10-11..12)
        WHEN order_date BETWEEN DATE '2018-07-16' AND DATE '2018-07-17'
          OR order_date BETWEEN DATE '2019-07-15' AND DATE '2019-07-16'
          OR order_date BETWEEN DATE '2020-10-13' AND DATE '2020-10-14'
          OR order_date BETWEEN DATE '2021-06-21' AND DATE '2021-06-22'
          OR order_date BETWEEN DATE '2022-07-12' AND DATE '2022-07-13'
          OR order_date BETWEEN DATE '2022-10-11' AND DATE '2022-10-12'
        THEN 'Prime Day'
        WHEN EXTRACT(MONTH FROM order_date) = 11 AND EXTRACT(DAY FROM order_date) BETWEEN 22 AND 30
        THEN 'BFCM'
        WHEN EXTRACT(MONTH FROM order_date) = 12 AND EXTRACT(DAY FROM order_date) <= 24
        THEN 'Holiday Q4'
        WHEN EXTRACT(MONTH FROM order_date) = 8
        THEN 'Back to School'
        ELSE 'Regular'
    END AS shopping_event
FROM dates;

-- 3.2 dim_state (US Census Regions/Divisions + 2022 Adult 18+ Population)
CREATE OR REPLACE TABLE dim_state AS
WITH joined AS (
    SELECT
        r.state_code,
        r.state_name,
        r.census_region,
        r.census_division,
        p.adult_pop_2022
    FROM ods_state_region r
    LEFT JOIN ods_state_pop p ON LOWER(r.state_name) = LOWER(p.state_name)
),
extra_codes AS (
    SELECT DISTINCT
        COALESCE(raw_state, 'UNKNOWN') AS state_code
    FROM dwd_purchase_audit
    WHERE qa_status = 'valid_in_window'
)
SELECT
    e.state_code,
    COALESCE(j.state_name, CASE WHEN e.state_code = 'UNKNOWN' THEN 'Unknown' ELSE 'Other / Territory (' || e.state_code || ')' END) AS state_name,
    COALESCE(j.census_region, 'Unknown / Territory') AS census_region,
    COALESCE(j.census_division, 'Unknown / Territory') AS census_division,
    j.adult_pop_2022
FROM extra_codes e
LEFT JOIN joined j ON e.state_code = j.state_code;

-- 3.3 dim_consumer (Strict 1 row per anonymized consumer_key; no raw Survey ResponseID in marts)
CREATE OR REPLACE TABLE dim_consumer AS
WITH survey_dedup AS (
    SELECT
        raw_response_id,
        age_group,
        income_group,
        education_group,
        household_size,
        account_users,
        survey_state,
        ROW_NUMBER() OVER (PARTITION BY raw_response_id ORDER BY survey_row_id) AS rn
    FROM ods_survey
    WHERE raw_response_id IS NOT NULL
),
all_buyers AS (
    SELECT
        raw_response_id,
        MIN(order_date) AS first_observed_date,
        MAX(order_date) AS last_observed_date,
        COUNT(DISTINCT EXTRACT(YEAR FROM order_date)) AS active_years_cnt,
        COUNT(*) AS lifetime_valid_lines
    FROM dwd_purchase_audit
    WHERE qa_status = 'valid_in_window'
    GROUP BY raw_response_id
)
SELECT
    'C_' || SUBSTR(SHA256(b.raw_response_id), 1, 12) AS consumer_key,
    b.raw_response_id AS _internal_response_id,
    COALESCE(s.age_group, 'Unknown') AS age_group,
    COALESCE(s.income_group, 'Unknown') AS income_group,
    CASE
        WHEN s.income_group IN ('Less than $25,000', '$25,000 - $49,999') THEN 'Low (<$50k)'
        WHEN s.income_group IN ('$50,000 - $74,999', '$75,000 - $99,999') THEN 'Mid ($50k-$99k)'
        WHEN s.income_group IN ('$100,000 - $149,999', '$150,000 or more') THEN 'High ($100k+)'
        ELSE 'Unknown'
    END AS income_tier,
    COALESCE(s.education_group, 'Unknown') AS education_group,
    COALESCE(s.household_size, 'Unknown') AS household_size,
    COALESCE(s.account_users, 'Unknown') AS account_users,
    COALESCE(s.survey_state, 'Unknown') AS survey_state,
    CASE WHEN s.raw_response_id IS NOT NULL THEN TRUE ELSE FALSE END AS has_survey_match,
    b.first_observed_date,
    b.last_observed_date,
    STRFTIME(b.first_observed_date, '%Y-%m') AS first_observed_month,
    b.active_years_cnt,
    -- Balanced panel: consumers observed with >=1 purchase in EVERY year from 2018 through 2022
    CASE WHEN b.active_years_cnt = 5 THEN TRUE ELSE FALSE END AS in_balanced_panel
FROM all_buyers b
LEFT JOIN survey_dedup s ON b.raw_response_id = s.raw_response_id AND s.rn = 1;

-- 3.4 dim_product (ASIN-level canonical mapping with explicit conflict tracking; no forced matching)
CREATE OR REPLACE TABLE dim_product AS
WITH valid_lines AS (
    SELECT
        COALESCE(raw_asin, 'NO_ASIN') AS product_key,
        raw_asin AS asin_isbn,
        COALESCE(raw_category, 'UNKNOWN') AS raw_category,
        COALESCE(raw_title, 'Unknown Title') AS raw_title,
        is_physical_good
    FROM dwd_purchase_audit
    WHERE qa_status = 'valid_in_window'
),
cat_counts AS (
    SELECT
        product_key,
        raw_category,
        COUNT(*) AS cnt,
        ROW_NUMBER() OVER (PARTITION BY product_key ORDER BY CASE WHEN raw_category = 'UNKNOWN' THEN 1 ELSE 0 END, COUNT(*) DESC, raw_category) AS rn
    FROM valid_lines
    GROUP BY product_key, raw_category
),
title_counts AS (
    SELECT
        product_key,
        raw_title,
        COUNT(*) AS cnt,
        ROW_NUMBER() OVER (PARTITION BY product_key ORDER BY CASE WHEN raw_title = 'Unknown Title' THEN 1 ELSE 0 END, COUNT(*) DESC, LENGTH(raw_title) DESC) AS rn
    FROM valid_lines
    GROUP BY product_key, raw_title
),
stats AS (
    SELECT
        product_key,
        MAX(asin_isbn) AS asin_isbn,
        COUNT(DISTINCT CASE WHEN raw_category <> 'UNKNOWN' THEN raw_category END) AS distinct_nonnull_categories,
        COUNT(DISTINCT CASE WHEN raw_title <> 'Unknown Title' THEN raw_title END) AS distinct_titles,
        BOOL_AND(is_physical_good) AS is_physical_product
    FROM valid_lines
    GROUP BY product_key
)
SELECT
    s.product_key,
    s.asin_isbn,
    CASE WHEN s.product_key = 'NO_ASIN' THEN FALSE ELSE TRUE END AS has_asin,
    c.raw_category AS primary_category,
    t.raw_title AS canonical_title,
    s.distinct_nonnull_categories,
    CASE WHEN s.distinct_nonnull_categories > 1 THEN TRUE ELSE FALSE END AS category_conflict_flag,
    s.distinct_titles,
    s.is_physical_product
FROM stats s
JOIN cat_counts c ON s.product_key = c.product_key AND c.rn = 1
JOIN title_counts t ON s.product_key = t.product_key AND t.rn = 1;

-- 4. Core Fact Table: fact_purchase_line (grain = 1 valid purchase line in 2018-2022)
CREATE OR REPLACE TABLE fact_purchase_line AS
SELECT
    a.source_row_id,
    c.consumer_key,
    CAST(STRFTIME(a.order_date, '%Y%m%d') AS INTEGER) AS date_key,
    a.order_date,
    EXTRACT(YEAR FROM a.order_date) AS year,
    EXTRACT(MONTH FROM a.order_date) AS month,
    STRFTIME(a.order_date, '%Y-%m') AS year_month,
    COALESCE(a.raw_asin, 'NO_ASIN') AS product_key,
    a.raw_asin AS asin_isbn,
    COALESCE(a.raw_state, 'UNKNOWN') AS state_code,
    COALESCE(a.raw_category, 'UNKNOWN') AS clean_category,
    COALESCE(a.raw_title, '') AS title,
    a.unit_price_usd,
    a.quantity,
    ROUND(a.unit_price_usd * a.quantity, 2) AS line_amount_usd,
    CASE
        WHEN a.unit_price_usd < 10.0 THEN '<$10'
        WHEN a.unit_price_usd < 20.0 THEN '$10-$20'
        WHEN a.unit_price_usd < 35.0 THEN '$20-$35'
        WHEN a.unit_price_usd < 60.0 THEN '$35-$60'
        WHEN a.unit_price_usd < 100.0 THEN '$60-$100'
        ELSE '>$100'
    END AS price_band,
    a.is_physical_good,
    a.is_exact_dup_copy,
    a.is_high_value_outlier,
    c.in_balanced_panel
FROM dwd_purchase_audit a
JOIN dim_consumer c ON a.raw_response_id = c._internal_response_id
WHERE a.qa_status = 'valid_in_window';
