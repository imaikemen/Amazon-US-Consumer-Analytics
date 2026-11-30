# Third-Party Notices & Attributions

本项目坚持严格的知识产权与数据许可边界：自有分析代码、SQL、文档、图表及模型模板采用 MIT License；所有第三方数据、库与参考仓库均单独归属其原许可。

## 1. Datasets

1. **Open E-commerce 1.0 (V1, 2023/2024)**
   - Authors: Alex Berke, Dan Calacci, Robert Mahari, Takahiro Yabe, Kent Larson, Sandy Pentland
   - Publication: *Scientific Data* 11, 491 (2024). DOI: `10.1038/s41597-024-03329-6`
   - Data Repository: Harvard Dataverse, DOI: `10.7910/DVN/YGLYDY`
   - License: **CC0 1.0 Universal (Public Domain Dedication)** for dataset; article under CC BY 4.0.
   - Privacy & Distribution Boundary: Raw purchase lines (`amazon-purchases.csv`) and raw survey responses (`survey.csv`) are stored locally only and excluded from public Git commits and portfolio ZIP exports. Only anonymized aggregate tables (`evidence/`) are published.

2. **U.S. Census Bureau & Bureau of Labor Statistics (BLS) Macro Reference Series**
   - `ECOMNSA`: U.S. Census Bureau Quarterly E-Commerce Retail Sales (Not Seasonally Adjusted, 2018Q1–2024Q3), via FRED / `aberke/amazon-study`.
   - `CPIAUCNS`: U.S. Bureau of Labor Statistics Consumer Price Index for All Urban Consumers (All Items, rebased 2018-01 = 100), via `aberke/amazon-study`.
   - `SCPRC-EST2022-18+POP` & Census Regions/Divisions: U.S. Census Bureau Population Division (2022 18+ resident population & official region/division mapping).
   - License: U.S. Federal Government Work (**Public Domain**); compilation repo `aberke/amazon-study` licensed under **MIT License**.

3. **Amazon Seller Pricing & FBA Fulfillment Fee Documentation**
   - Source: Amazon Seller Central public pricing pages (`https://sell.amazon.com/pricing`, `https://sell.amazon.com/fulfillment-by-amazon`).
   - Usage: Publicly published category referral fee percentages (Home & Kitchen 15%, $0.30 min), standard-size tier structure, 2026 price-band & 3.5% fuel surcharge disclosures referenced solely as transparent modeling parameters.

4. **Federal Reserve Bank of St. Louis (FRED) `DEXCHUS` Reference**
   - Source: Federal Reserve H.10 Release (`https://fred.stlouisfed.org/series/DEXCHUS`).
   - Usage: Late-November 2026 USD/CNY reference range (~6.65–6.78, base 6.66 CNY/USD) used for FX assumption grounding.

## 2. Software Libraries

- **Plotly.js** (bundled locally from Python `plotly` package for offline interactive HTML dashboard): MIT License, Copyright (c) Plotly, Inc.
- **DuckDB**, **Pandas**, **PyArrow**, **NumPy**, **SciPy**, **statsmodels**, **scikit-learn**, **Matplotlib**, **Seaborn**, **openpyxl**, **PyYAML**, **Jinja2**, **pytest**, **PyMuPDF (fitz)**: Used under their respective open-source licenses (MIT / BSD-3 / Apache-2.0 / AGPL-3.0 for PyMuPDF used solely as local QA rendering tool and not redistributed).

## 3. Referenced Open-Source Repositories (Ideas Only, Zero Code Copied)

Reviewed under read-only archival snapshots in `references/` (excluded from Git):
- `aberke/amazon-study` (MIT License, commit `da55dc9386aa9bdb5564167ade3159dcbe89e972`)
- `kongzikun/Amazon-Consumer-Behavior-Analysis` (MIT License, commit `e25649857e0cae174e597ae7d0baa5aa70d2dba0`)
- `lans-ai/amazon-ecommerce-data-analysis` (No LICENSE file detected, commit `80bd956615943c511f15a23fb7815c8a2e170696` — methodology reference only)
- `je295/amazon_analytics` (No LICENSE file detected, commit `3b20a31f34970d43de67df6be752608c1f7a56e8` — architecture reference only)
- `AlyAsaad2003/Amazon-Sales-Analysis` (No LICENSE file detected, commit `7b29daffe8a2a5328df5c0f98282e40851e223b9` — dashboard layout reference only)
- `ngocha-ng/amazon-trust-signals-analysis` (No LICENSE file detected, commit `2ebe23980b8409a9cf86914d35a2396065be3e4b` — hypothesis framing reference only)
