# 项目执行计划与阶段门禁 (Project Plan)

- **项目名称**：亚马逊美国站消费需求分析与跨境电商选品决策 (`Amazon-US-Consumer-Analytics`)
- **作者**：陈凯迪（扬州大学金融专业硕士在读）
- **环境核验（2026-12-01）**：
  - OS：Windows（64-bit），内存 15.64 GB，C 盘可用空间 56.74 GB
  - Python：3.11.9（项目独立虚拟环境 `.venv`）
  - Git：2.56.1.windows.1
  - Microsoft Excel：Office 16.0（**原生 COM 自动化可用**）
  - 浏览器：Microsoft Edge & Google Chrome（支持无头 HTML 看板测试与高精度 A4 PDF 打印）
  - Power BI Desktop：本机未安装（交付完整星型 CSV marts、Power Query M、DAX 度量库、ER 图与装配手册，并以 5 页离线交互 HTML 看板实现完整交互）
  - MySQL 8：本机未安装（采用 DuckDB 4GB 内存上限执行全部 SQL，并交付 `sql/mysql8_adapter.sql` 明确标注未在本地 MySQL 实例运行）

## 阶段里程碑与验收标准

| 阶段 | 核心交付 | 放行标准 |
| --- | --- | --- |
| P0 环境与参考核验 | `.venv`、Git、`project.yaml`、`reference_review.md`、`THIRD_PARTY_NOTICES.md` | 原始数据 SHA-256/MD5 复核一致；6 仓库许可边界清晰 |
| P1 数据获取与质量门禁 | `data_manifest.csv`、`data_dictionary.csv`、`data_quality_report.md` | 185 万行全量审计，缺失/0值/负值/异常/非实体商品逐项量化，排除影响可追溯 |
| P2 星型数仓与 SQL 流水线 | `sql/01_ods_dwd.sql`、`02_marts.sql`、`03_analysis_queries.sql`、`mysql8_adapter.sql`、`qa_reconciliation.csv` | DuckDB 实跑 + 独立 Pandas 复核，误差 ≤ $0.05，1:N 无连接膨胀 |
| P3 宏观、客群与深度统计 | 趋势+CPI 实际值+Census 对照、Shapley 增长分解、平衡面板、RFM+KMeans、Cohort、用户聚类稳健 SE 回归、时间顺序 90 天复购预测、季节性滚动回测 | 全部分析与统计检验有代码、结果表、效应量/CI/局限说明，零数据泄漏 |
| P4 赛道筛选与选品决策 | 3 备选赛道对比表、5 个家居收纳候选历史初筛、等权与 ±20% 权重扰动、试销设计、市场核验清单/模板 | 严格区分 `observed_historical`/`observed_snapshot`/`assumption`，缺当前快照与评论时诚实标注待核验（不编造痛点/当前销量） |
| P5 动态 Excel 盈利与现金流模型 | `models/Amazon_US_Product_Selection_Model.xlsx`（10 张工作表、纯动态公式、原生 Excel 16.0 COM 全量重算） | 0 公式错误，修改 5 项核心输入验证全表联动，Python 独立对账一致 |
| P6 5 页离线交互看板与 Power BI 套件 | `dashboard/html/index.html`（内置本地 Plotly.js，零 CDN）+ `dashboard/powerbi/` | Edge 桌面/窄屏无头实测通过，交互筛选/滑块可用，截图归档 |
| P7 中文商业分析 PDF 报告 | `reports/Amazon_US_Consumer_Analytics.pdf`（22–24 页，A4 竖向）+ HTML 源文件 + `claim_evidence_map.csv` | 中文字体嵌入、图表 300 DPI、逐页渲染 PNG 人工视觉审查无溢出/重叠/乱码 |
| P8 全量测试、面试资料与交付打包 | `pytest`、`README.md`、`interview_guide.md`、`author_review_checklist.md`、`deliverables_manifest.csv`、安全 ZIP | 干净重跑通过，零隐私/原始明细泄漏，Git 提交规范 |
