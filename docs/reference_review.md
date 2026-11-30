# 参考项目与实务来源二次核验报告 (Reference & Source Review)

- **核验日期**：2026-12-01
- **核验方式**：对本地 `references/` 下 6 个固定提交快照压缩包逐一检查文件树、许可证文件、README 及核心脚本；通过公开网页检索核验 4 项 Amazon 行业实务与费率说明。本项目**未复制任何第三方源码或视觉资产**，对无明确许可证的仓库严格仅做分析思路与架构借鉴。

## 1. 开源参考仓库核验汇总

| 仓库 | Commit SHA | 许可证核验 | 关键查阅文件 | 可复用方法/思想 | 局限与禁止照搬项 |
| --- | --- | --- | --- | --- | --- |
| [aberke/amazon-study](https://github.com/aberke/amazon-study) | `da55dc9386aa9bdb5564167ade3159dcbe89e972` | **MIT License**（Dataverse 数据另为 CC0 1.0） | `README.md`、`data/README.md`、`data/census/README.md`、`data-analysis/descriptive-statistics-and-validation.ipynb` | 原始研究抽样框、隐私去敏边界、与 US Census `ECOMNSA` 及 BLS `CPIAUCNS` 对照验证思路 | 原始数据系美国志愿者样本，不代表亚马逊官方全量或全国总体；研究结论不直接作为本作品成果 |
| [kongzikun/Amazon-Consumer-Behavior-Analysis](https://github.com/kongzikun/Amazon-Consumer-Behavior-Analysis) | `e25649857e0cae174e597ae7d0baa5aa70d2dba0` | **MIT License** | `README.md`、`src/amazon_consumer_analysis.py`、`src/generate_static_visuals.py` | 同一 Open E-commerce 1.0 数据集的时间趋势、RFM 与 K-Means 客群分段、静态高清图+交互 HTML 双交付思路 | 不复用源码与分层结果；本项目严格区分“购买记录行”与“订单”，并增加平衡面板、Shapley 增长分解、选品与单品经济模型 |
| [lans-ai/amazon-ecommerce-data-analysis](https://github.com/lans-ai/amazon-ecommerce-data-analysis) | `80bd956615943c511f15a23fb7815c8a2e170696` | **无 LICENSE 文件**（仅思路参考） | `README.md`、`01_data_engineering/`、`03_modeling/`、`04_business_analysis/` | 四阶段流水线（数据工程→EDA→建模→商业建议）与数据字典组织规范 | 其使用 Kaggle 评论/商品样本而非交易明细，严禁将评分数等同购买量或评论量当 GMV |
| [je295/amazon_analytics](https://github.com/je295/amazon_analytics) | `3b20a31f34970d43de67df6be752608c1f7a56e8` | **无 LICENSE 文件**（仅架构参考） | `README.md`、`amazon_analytics_ods_amazon_orders.sql`、`amazon_analytics_dwd_amazon_orders.sql`、`etl_clean.py` | ODS→DWD 分层数仓建模、SQL 与 Python 协同及 BI 交付组织 | 采用人工生成数据，无法证明真实消费行为；本项目基于 185 万行真实历史样本并附 MySQL 8 适配脚本 |
| [AlyAsaad2003/Amazon-Sales-Analysis](https://github.com/AlyAsaad2003/Amazon-Sales-Analysis) | `7b29daffe8a2a5328df5c0f98282e40851e223b9` | **无 LICENSE 文件**（仅布局参考） | `README.md`、`Amazon_Sales.pbix` 目录结构 | KPI 卡片首页、时间趋势+品类+Top 商品联动及 README 作品集视觉呈现 | 数据口径与样本来源不可移植，结论不引用 |
| [ngocha-ng/amazon-trust-signals-analysis](https://github.com/ngocha-ng/amazon-trust-signals-analysis) | `2ebe23980b8409a9cf86914d35a2396065be3e4b` | **无 LICENSE 文件**（仅假设参考） | `README.md`、`notebooks/01_eda.ipynb`、`notebooks/02_analysis.ipynb` | 商业假设驱动的回归与分组检验、价格/评价信任信号可视化叙事 | 欧洲站畅销榜样本存在严重选择偏差，月销量标签仅区间下限，不复用爬虫脚本与因果推断 |

## 2. 行业实务与公开费率核验

1. **Amazon Selling Fees (`https://sell.amazon.com/pricing`)**（2026-12-01 核验，HTTP 200）：
   - Home & Kitchen、Office Products、一般 Pet Supplies 标准类目销售佣金均为 **15%**，单件最低佣金 **$0.30**（Pet Supplies 兽医处方粮为 22%）。
   - Professional 专业卖家月租固定为 **$39.99/月**。
2. **Amazon FBA Fulfillment Fees (`https://sell.amazon.com/fulfillment-by-amazon`)**（2026-12-01 检索核验）：
   - 2026 年 1 月 15 日起美国站标准件履约费按 **尺寸分段（Small Standard / Large Standard）× 计费重 × 商品售价区间（<$10、$10–$50、>$50）** 三维定价；$10–$50 核心价格带标准件基础履约费约 **$3.32–$6.67**；另加 **3.5% 燃油与物流附加费**，旺季（10 月 15 日–次年 1 月 14 日）执行旺季附加费率。
   - 具体 SKU 尺寸与包装重尚未有实测样品，故单品模型中的基础 FBA 费率按标准件重量档做透明假设并标记待 `Amazon Revenue Calculator` 复核。
3. **Amazon Product Opportunity Explorer (`https://sell.amazon.com/tools/product-opportunity-explorer/`)**：
   - 参考其需求规模、点击/购买集中度、退货率与价格带框架设计选品矩阵；因无卖家后台授权，未采集任何后台专有数据。
4. **FRED `DEXCHUS` 汇率基准 (`https://fred.stlouisfed.org/series/DEXCHUS`)**：
   - 2026 年全年美元兑人民币即期汇率处于约 **6.65–6.78 CNY/USD** 区间，2026 年 11 月下旬约 **6.66 CNY/USD**；作为单品财务模型基准汇率（乐观 6.90 / 基准 6.66 / 悲观 6.45）。
