# 阶段执行与验收日志 (Project Progress Log)

- **项目路径**：`C:\Users\hp\Documents\Codex\Amazon-US-Consumer-Analytics`
- **最后更新**：2026-12-01

| 阶段 | 状态 | 实测验收依据与未完成边界 |
| --- | --- | --- |
| P0 环境与参考核验 | **PASS** | Windows 64-bit / 15.6GB RAM / 56.7GB 空闲盘；Python 3.11.9 独立 `.venv`；Git 2.56.1；Microsoft Excel 16.0 COM 可用；6 个参考仓库 Commit SHA 与许可证逐一核查并写入 `docs/reference_review.md` 与 `THIRD_PARTY_NOTICES.md` |
| P1 获取与质量门禁 | **PASS** | 3 份 Harvard Dataverse Open E-commerce 1.0 官方原始 CSV 复核 MD5 与 SHA-256 完全一致；提取 4 份官方 US Census/BLS 宏观与州人口基准；1,850,717 原始行 100% 闭环审计，2018–2022 有效窗口 1,810,793 行、5,026 买家、$43,125,629.76 |
| P2 SQL 与星型数仓 | **PASS** | DuckDB 4GB 内存上限执行 `01_ods_dwd.sql`~`03_qa_checks.sql`，17/17 完整性门禁全 PASS；95 项 DuckDB vs 独立分块 Pandas 对账最大偏差 **$0.0000**；另交付 `sql/mysql8_adapter.sql`（本机无 MySQL 实例，已标注语法核查） |
| P3 宏观、客群与深度统计 | **PASS** | 名义/CPI 实际趋势、5 年平衡面板 (n=3,962)、US Census `ECOMNSA` 对照、零残差 LMDI 分解、RFM (6/12/24m) + K-Means (ARI=0.998)、右删失遮蔽 Cohort、79,472 买家-季度聚类稳健 OLS + BH-FDR、无泄漏 90 天复购预测 (ROC-AUC 0.8801)、2022 滚动需求回测全部完成并输出 12 张 300-DPI 高清图 |
| P4 市场核验与选品决策 | **PARTIAL** | 三赛道横向对比锁定家居收纳；C1–C5 第一阶段加权评分及等权/±20% 10 组权重扰动 100% 稳健；已核验 Amazon 2026 公开佣金/FBA 框架与 FRED `DEXCHUS` (6.66)。**未获取项**：授权实时竞品快照、Amazon Reviews 2023（直连 SSL 中断）、工厂实盘报价与 10 位 HTS 归类，已诚实标 `PENDING` 并输出抽样模板与核验清单 |
| P5 动态 Excel 盈利模型 | **PASS** | `models/Amazon_US_Product_Selection_Model.xlsx`（10 张工作表、894 条公式）经 **本机原生 Microsoft Excel 16.0 COM 全量重算并保存缓存值**：0 条公式错误、`Checks` 全项 ALL PASS、5 项核心输入动态联动全部通过、15 组情景与独立 Python 引擎最大偏差 **$0.00000** |
| P6 BI 与离线交互看板 | **PARTIAL** | 5 页离线交互 HTML 看板（本地 `plotly.min.js`，零 CDN，含中英切换、选品权重与 5 参数 What-If 模拟器）通过 Chrome 桌面（1440px）与窄屏（430px）实测截图；**本机未安装 Power BI Desktop**，交付完整 18 张聚合 CSV 集市 + Power Query M + `Measures.dax` 套件，严禁伪造 PBIX |
| P7 中文商业分析 PDF 报告 | **PASS** | `reports/Amazon_US_Consumer_Analytics.pdf`（精确 22 页 ≤25 页上限，5.14 MB）+ HTML 源文件 + `docs/claim_evidence_map.csv`；嵌入微软雅黑与 Consolas 字体、26 个可点击链接；经 PyMuPDF 逐页渲染 PNG 并完成人工视觉复核与 4 处细节精修 |
| P8 测试、文档与交付打包 | **PASS** | `pytest` 全量通过（含 `TEST_ONLY` 合成夹具与隐私零泄漏检查）、可执行 Notebook 实跑保存输出、面试指南与作者复核清单完备、安全作品包 `dist/Amazon-US-Consumer-Analytics-Portfolio.zip` 及 `deliverables_manifest.csv` 生成；本地 Git 已规范提交，待作者授权后再推送公网 |
