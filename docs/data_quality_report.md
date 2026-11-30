# 数据质量审计与清洗对账报告 (Data Quality Report)

- **审计时间**：2026-12-01 00:56
- **原始购买明细**：`data/raw/amazon-purchases.csv`，总计 **1,850,717.0** 行（官方 MD5 校验通过）
- **原始问卷数据**：`data/raw/survey.csv`，总计 **5,027.0** 名参与者（已剔除健康/医疗/种族/性取向等敏感字段）
- **核心分析窗口（2018-01-01 至 2022-12-31）有效记录**：**1,810,793.0** 行、**1,971,309** 件、**$43,125,629.76**、**5,026.0** 名活跃买家、**806,643.0** 个活跃购买日。

## 1. 原始行状态与排除明细（100% 闭环）

| qa_status         |   line_count |   line_share_pct |   gross_amount_usd |
|:------------------|-------------:|-----------------:|-------------------:|
| valid_in_window   |      1810793 |          97.8428 |        4.31256e+07 |
| after_2022_window |        39924 |           2.1572 |   928003           |

## 2. 关键字段原始缺失率与治理策略

- `Order Date` 缺失：0 行（0.000%）
- `Purchase Price Per Unit` 缺失：0 行（0.000%）
- `Quantity` 缺失：0 行（0.000%）
- `Shipping Address State` 缺失：87,812 行（4.745%）→ 保留 `UNKNOWN`，不虚构州属
- `Title` 缺失：89,740 行（4.849%）
- `ASIN/ISBN` 缺失：973 行（0.053%）→ 映射至 `NO_ASIN`，不做伪关联
- `Category` 缺失：89,458 行（4.834%）→ 保留 `UNKNOWN`；另有 **16,826.0** 个 ASIN 存在跨行多类目冲突，在 `dim_product` 按众数建立主类目并保留冲突标记 `category_conflict_flag`。

## 3. 口径敏感性对比（不盲目删重、不删真实大额消费）

由于原始数据不含唯一 `Order ID`，完全相同的 `(用户, 日期, ASIN, 单价, 数量, 州, 标题)` 记录既可能是同日多笔独立购买，也可能是重复导出行；同样，>$2,500 的大额记录代表真实家电/电子消费。因此主口径保留全部有效记录，并同步披露不同清洗边界的影响：

| scope_name                                       |   lines |       units |   spend_usd |   buyers |
|:-------------------------------------------------|--------:|------------:|------------:|---------:|
| Full Valid Sample (2018-2022)                    | 1810793 | 1.97131e+06 | 4.31256e+07 |     5026 |
| Physical Goods Subset (Excl. Digital/Gift Cards) | 1769451 | 1.92767e+06 | 4.17596e+07 |     5023 |
| Conservative Dedup (Excl. Exact-Tuple Copies)    | 1799431 | 1.95935e+06 | 4.29485e+07 |     5026 |
| Excl. High-Value Lines (>$2,500)                 | 1810753 | 1.97111e+06 | 4.29797e+07 |     5026 |
| Balanced 5-Year Panel (Active All 5 Years)       | 1684165 | 1.83337e+06 | 4.01972e+07 |     3962 |

## 4. SQL 星型模型完整性校验与 DuckDB vs Pandas 独立对账

- **SQL 内部完整性测试**：共 **17** 项（主外键唯一性、零孤儿键、4 维关联零膨胀、多粒度金额聚合闭环），全部 **PASS**。
- **DuckDB SQL vs 独立分块 Pandas 对账**：共 **95** 项（全局 5 项 + 年度 5 项 + 60 个月度 + Top 25 品类），最大绝对误差 **$0.0000**，全部 **PASS**。

| check_name                           |     expected_val |       actual_val |   diff_val | status   |
|:-------------------------------------|-----------------:|-----------------:|-----------:|:---------|
| pk_dim_consumer_unique               |   5026           |   5026           |          0 | PASS     |
| pk_dim_date_unique                   |   1826           |   1826           |          0 | PASS     |
| pk_dim_state_unique                  |     53           |     53           |          0 | PASS     |
| pk_dim_product_unique                | 922100           | 922100           |          0 | PASS     |
| fk_fact_to_dim_consumer_zero_orphans |      0           |      0           |          0 | PASS     |
| fk_fact_to_dim_date_zero_orphans     |      0           |      0           |          0 | PASS     |
| fk_fact_to_dim_state_zero_orphans    |      0           |      0           |          0 | PASS     |
| fk_fact_to_dim_product_zero_orphans  |      0           |      0           |          0 | PASS     |
| star_join_row_count_no_inflation     |      1.81079e+06 |      1.81079e+06 |          0 | PASS     |
| star_join_spend_usd_no_inflation     |      4.31256e+07 |      4.31256e+07 |          0 | PASS     |
| domain_positive_price_qty_amount     |      0           |      0           |          0 | PASS     |
| reconcile_fact_vs_annual_spend       |      4.31256e+07 |      4.31256e+07 |          0 | PASS     |
| reconcile_fact_vs_monthly_spend      |      4.31256e+07 |      4.31256e+07 |          0 | PASS     |
| reconcile_fact_vs_category_spend     |      4.31256e+07 |      4.31256e+07 |          0 | PASS     |
| reconcile_fact_vs_state_spend        |      4.31256e+07 |      4.31256e+07 |          0 | PASS     |
| reconcile_fact_vs_price_band_spend   |      4.31256e+07 |      4.31256e+07 |          0 | PASS     |
| reconcile_ods_vs_audit_row_count     |      1.85072e+06 |      1.85072e+06 |          0 | PASS     |