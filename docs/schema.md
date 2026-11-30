# 星型数据仓库架构与 ER 模型 (Star Schema & ER Diagram)

本项目采用企业级 **ODS → DWD（星型模型）→ DWS/ADS（集市）** 三层数仓架构。所有维表主键经 SQL 唯一性校验，事实表与维表严格保持 **N:1** 关系，防止多对多关联导致金额膨胀。

```mermaid
erDiagram
    dim_consumer ||--o{ fact_purchase_line : "consumer_key (1:N)"
    dim_date ||--o{ fact_purchase_line : "date_key (1:N)"
    dim_state ||--o{ fact_purchase_line : "state_code (1:N)"
    dim_product ||--o{ fact_purchase_line : "product_key (1:N)"

    fact_purchase_line {
        BIGINT source_row_id PK
        VARCHAR consumer_key FK
        INT date_key FK
        VARCHAR product_key FK
        VARCHAR state_code FK
        VARCHAR clean_category
        DOUBLE unit_price_usd
        DOUBLE quantity
        DOUBLE line_amount_usd
        VARCHAR price_band
        BOOLEAN is_physical_good
        BOOLEAN is_exact_dup_copy
        BOOLEAN is_high_value_outlier
        BOOLEAN in_balanced_panel
    }

    dim_consumer {
        VARCHAR consumer_key PK
        VARCHAR age_group
        VARCHAR income_group
        VARCHAR income_tier
        VARCHAR education_group
        VARCHAR household_size
        VARCHAR account_users
        DATE first_observed_date
        BOOLEAN in_balanced_panel
    }

    dim_date {
        INT date_key PK
        DATE order_date
        INT year
        INT quarter
        INT month
        VARCHAR year_month
        VARCHAR covid_period
        VARCHAR shopping_event
    }

    dim_state {
        VARCHAR state_code PK
        VARCHAR state_name
        VARCHAR census_region
        VARCHAR census_division
        BIGINT adult_pop_2022
    }

    dim_product {
        VARCHAR product_key PK
        VARCHAR asin_isbn
        BOOLEAN has_asin
        VARCHAR primary_category
        VARCHAR canonical_title
        BOOLEAN category_conflict_flag
        BOOLEAN is_physical_product
    }
```

> **模型边界说明**：
> - 外部宏观表（`ods_bls_cpi`、`ods_census_ecomnsa`）按 `year_month` / `year_quarter` 在集市层关联，不侵入交易明细事实表。
> - 选品经济模型表（`fact_candidate_economics`）独立于历史交易事实表存储，严格隔离历史观察数据与前瞻情景假设。
