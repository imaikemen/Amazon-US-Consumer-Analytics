# 核心指标口径词典 (Metric Dictionary)

所有指标严格区分真实历史样本观察值 (`observed_historical`)、公开参考快照 (`observed_snapshot`)、代理变量 (`proxy`)、透明财务假设 (`assumption`) 与衍生计算 (`derived`)。

| 指标名称 | 英文标准名 | 计算公式 / 口径 | 证据标识 | 口径边界与禁止误用 |
| --- | --- | --- | --- | --- |
| 样本商品支出 | Sample Spend (`S`) | `SUM(unit_price_usd * quantity)`（2018–2022 有效行） | `observed_historical` | 名义美元；不含未披露税费/运费/折扣/退货；不等于平台 GMV |
| CPI 调整实际支出 | Real Spend (2018 USD) | `S / (BLS_CPIAUCNS_2018Base / 100)` | `derived` | 基期 `2018-01 = 100`，用于剔除 2021–2022 美国高通胀影响 |
| 购买记录数 | Purchase Lines (`L`) | `COUNT(*)` 有效明细行 | `observed_historical` | **严禁称为订单数 (Orders)**，因数据无唯一 Order ID |
| 购买件数 | Units (`Q`) | `SUM(quantity)` | `observed_historical` | 实体商品选品时使用 `is_physical_good = TRUE` 子集 |
| 活跃购买消费者 | Active Buyers (`U`) | `COUNT(DISTINCT consumer_key)` | `observed_historical` | 仅代表样本内当期有购买记录的参与者，无记录不等于未消费 |
| 活跃购买日 | Active Purchase Days (`A`) | `COUNT(DISTINCT consumer_key || '|' || order_date)` | `observed_historical` | 替代订单频次的可审计代理指标 |
| 每活跃用户支出 | Spend per Buyer (`S/U`) | `S / NULLIF(U, 0)` | `derived` | 零分母返回 `NULL`/`NA`，不填 0 |
| 加权平均单价 | Weighted ASP (`S/Q`) | `S / NULLIF(Q, 0)` | `derived` | 非等权商品均价，避免低频高价商品扭曲 |
| 增长恒等式分解 | Shapley / LMDI Decomposition | `S = U × (L/U) × (S/L)` 精确对数均值分解 | `derived` | 算术贡献恒等式（误差=0），非因果归因 |
| 首次观察留存率 | Observed Cohort Retention | 第 `k` 月仍出现购买的该批买家数 ÷ 首批买家数 | `observed_historical` | 首次观察月份 ≠ 首次注册/首购；右删失单元格显式置 `NULL` |
| 单件期望净收入 | Expected Net Revenue | `Price × (1 - return_rate)`（计退货与手续费规则） | `assumption` | 仅情景测算，非真实卖家经营业绩 |
| 单件贡献利润 | Unit Contribution | `Expected Net Revenue - Total Variable Costs` | `assumption` | 未扣减企业所得税、人工及总部管理费用，不等于净利润 |
| 盈亏平衡销量 | Break-Even Units | `CEIL(Fixed Costs / Unit Contribution)` | `derived` | 单位贡献 ≤ 0 时返回 `"不可达"`，严禁输出负数 |
| 营运资金峰值 | Peak Working Capital | 13 周现金流预测中最大累积资金净缺口 | `assumption` | 基于 MOQ、生产/海运周期、安全库存与 14 天回款账期测算 |
