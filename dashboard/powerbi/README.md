# Power BI 语义模型与导入套件说明

> **本机状态披露**：当前 Windows 环境未安装 Microsoft Power BI Desktop（已核查标准安装路径及 WindowsApps Store 包），因此遵循**严禁改后缀伪造 PBIX**原则，交付完整的 Power BI 聚合集市（`marts/`，零个人隐私明细）、Power Query M 参数化脚本（`PowerQuery_AllTables.pq`）、DAX 度量库（`Measures.dax`）及 5 页交互设计规范；本机可运行的完整交互看板由 `dashboard/html/index.html`（离线 Plotly.js，零 CDN）实现。

## 快速在 Power BI Desktop 中装配（约 5 分钟）

1. 打开 Power BI Desktop → `Transform Data` → 新建文本参数 `MartsFolder`，填写本地 `dashboard\powerbi\marts` 绝对路径。
2. 新建空白查询并粘贴 `PowerQuery_AllTables.pq`（或直接通过 `Get Data -> Folder` 批量导入 `marts/*.csv`）。
3. 在 **Model View** 中建立单向 1:N 关系（严禁双向多对多过滤）：
   - `dim_date[year_month]` (1) → `mart_monthly_trend[year_month]` (*)
   - `dim_state[state_code]` (1) → `mart_state_summary[state_code]` (*)
   - `candidate_screening[candidate_id]` (1) → `economics_scenarios[candidate_id]` (*) & `economics_cashflow_13w[candidate_id]` (*)
4. 在度量表中粘贴 `Measures.dax`，与 `docs/qa_reconciliation.csv` 核对总支出 `$43,125,629.76`（1,810,793 条有效记录）。
5. 按 5 页蓝图排布：
   - **Page 01 消费需求总览**：KPI 卡片、月度名义/实际双线图、LMDI 拆解柱图、季节性指数、年份切片器。
   - **Page 02 消费者画像**：RFM 分层对比、Cohort 矩阵条件格式热力图、收入/年龄分层条形图（仅 `n>=30`）。
   - **Page 03 商品与市场**：Top 品类 Pareto、价格带分布、三赛道对比与当前核验状态提示卡。
   - **Page 04 统计与质量证据**：聚类回归森林图、90 天复购模型对比、数据质量与三方对账状态表。
   - **Page 05 选品与盈利情景**：候选矩阵、单件成本瀑布、三情景月经营利润、13 周资金曲线与预算红线参考线。
