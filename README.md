# 亚马逊美国站消费需求分析与跨境电商选品决策
**Amazon US Consumer Analytics & Cross-border Product Selection**

> 作者：**陈凯迪**（扬州大学金融专业硕士在读）｜版本：`v2.1.0`｜报告截点：`2026-12-01`  
> **非官方作品集声明**：本项目为个人求职商业分析作品集，非亚马逊官方研究报告、非真实企业委托项目。所有单品盈利、盈亏平衡与营运资金测算均基于透明情景假设（`assumption`），不代表真实卖家经营利润承诺。

![麦肯锡风格交互看板首页截图](assets/screenshots/dashboard_p1_demand.png)

## 麦肯锡视觉体系与多图种 Exhibit 精华预览 (McKinsey Visual Gallery)

本项目全面采用麦肯锡经典官方色板（`#051c2c` 深墨蓝 / `#153ded` 电光蓝 / `#00a8ed` 天青蓝 / `#3abcf0` 浅空蓝 / `#6395a5` 灰青 / `#ee884c` 暖橙强调）与无竖线咨询三线表，构建 13 张 300-DPI 多图种咨询 Exhibit（覆盖 **折线面积+胶囊趋势箭头、堆叠面积+末端圆标、多段瀑布桥、阴影高光垂直哑铃、三联环形占比图、双直方图+密度轮廓、年龄×收入交叉热力图+Cohort热力图、Top 10 品类平行凹凸排名图、差值箭头柱状图、四象限气泡+趋势散点混合图、聚类回归森林图、100% 成本结构堆叠图、13 周现金轨迹+双二维敏感性热力矩阵**）：

| 麦肯锡招牌瀑布图 (Exhibit 3) | 品类位次平行凹凸图 (Exhibit 8) |
| :---: | :---: |
| ![Exhibit 3 Waterfall](assets/charts/fig03_lmdi_growth_decomposition.png) | ![Exhibit 8 Bump Chart](assets/charts/fig08_category_bump_chart.png) |

| 三联环形占比图 (Exhibit 5) | 差值箭头柱状图 (Exhibit 9) |
| :---: | :---: |
| ![Exhibit 5 Triple Donuts](assets/charts/fig05_triple_donut_composition.png) | ![Exhibit 9 Diff Arrow Bars](assets/charts/fig09_difference_arrow_tracks.png) |

| 交叉热力矩阵与 Cohort (Exhibit 7) | 单品瀑布与成本结构堆叠 (Exhibit 12) |
| :---: | :---: |
| ![Exhibit 7 Dual Heatmaps](assets/charts/fig07_dual_heatmaps.png) | ![Exhibit 12 Unit Economics](assets/charts/fig12_unit_economics_structure.png) |

---

## 核心交付物导航 (Key Deliverables)

| 交付文件 | 核心内容 | 验证状态 |
| --- | --- | --- |
| [独立横向视觉作品集 (PDF)](reports/Amazon_US_Consumer_Analytics_Visual_Portfolio.pdf) | **17 页 A4 横版大字号麦肯锡图表与决策评分表独立作品集（作者精修版）**（13 张 Exhibit + 3 大底表 + Go/No-Go 评分卡） | 17 页横向 `842×595pt`、微软雅黑大字号、全中文精修版验收通过 |
| [Tableau Public 2025.1 交互工作簿 (.twbx)](dashboard/tableau/Amazon_US_Consumer_Analytics_McKinsey.twbx) | **17 个原生 `.hyper` 提取 + 17 张大字号工作表 + 5 张 `1600×960` 麦肯锡宽屏仪表板**（附 [使用说明](dashboard/tableau/README.md)） | **本机 Tableau Public 2025.1 实测 1.16 秒零报错打开、17/17 Hyper 查询 `rk=ok`** |
| [中文商业分析报告 (PDF)](reports/Amazon_US_Consumer_Analytics.pdf) | 22 页企业咨询风 A4 报告（附 [HTML 源文件](reports/Amazon_US_Consumer_Analytics.html)） | 22 页、微软雅黑嵌入、26 个可点击链接、逐页视觉验收通过 |
| [动态 Excel 选品盈利模型](models/Amazon_US_Product_Selection_Model.xlsx) | 10 张工作表、894 条动态公式、三情景、二维敏感性与 13 周现金流峰值 | **原生 Excel 16.0 COM 实测 0 错误、5 项输入联动、15 组情景与 Python 偏差 $0.0000** |
| [5 页离线交互 HTML 看板](dashboard/html/index.html) | 本地打包 `plotly.min.js`（零 CDN）、中英切换、选品权重与 What-If 模拟器 | Chrome 无头桌面（1440px）与窄屏（430px）实测通过 |
| [Power BI 导入套件](dashboard/powerbi/README.md) | 18 张匿名聚合 CSV 集市、参数化 Power Query M 脚本与 14 项 DAX 度量 | 本机未装 Power BI Desktop，不伪造 PBIX，素材开箱即用 |
| [DuckDB SQL 流水线](sql/01_ods_dwd.sql) | ODS→DWD 星型建模、DWS 集市、17 项质量门禁 + [MySQL 8 适配](sql/mysql8_adapter.sql) | 17/17 SQL 门禁 PASS，95/95 DuckDB vs Pandas 对账最大偏差 $0.0000 |
| [结论证据映射表](docs/claim_evidence_map.csv) | 报告 10 条核心定量发现与底表/脚本/图表逐条溯源 | 全链路可审计 |
| [数据质量报告](docs/data_quality_report.md) | 185 万行原始记录 100% 审计、缺失治理与 5 种口径敏感性 | 完整闭环 |
| [面试指南与复核清单](docs/interview_guide.md) | 30/90 秒话术、5 分钟演示、30 道实战技术题、简历素材与 [作者清单](docs/author_review_checklist.md) | 全部绑定真实数字与文件 |

---

## 核心实证发现 (Verified Quantitative Findings)

核心历史数据采用 Berke 等 (2024, *Scientific Data*) 发布的 **Open E-commerce 1.0 V1**（Harvard Dataverse DOI: `10.7910/DVN/YGLYDY`），三个官方文件均完成 MD5 与 SHA-256 核验。2018–2022 有效窗口涵盖 **1,810,793 条购买记录（非唯一订单号）、1,971,309 件、5,026 名活跃买家、806,643 个活跃购买日、名义商品总支出 $43,125,629.76**。

1. **通胀剥离与增长拆解（`observed_historical` / `derived`）**：2022 年样本名义支出同比回落 **-3.54%**（$11.12M → $10.73M），但经 BLS CPI（`CPIAUCNS`, 2018-01=100）校准后实际购买力收缩 **-10.68%**；5 年平衡面板固定买家（3,962 人）同步回落 **-3.93%**。LMDI 精确分解（残差=$0.00）证实 2022 年主要拖累项为人均购买记录数下降（**-$629,053**）。
2. **高集中度客群与队列粘性（`observed_historical`）**：2022 年 12 个月 RFM 显示，占 **20.52%** 的 High-Value Core 买家贡献 **46.46%** 支出（中位年支出 $4,009），K-Means（k=5, 双种子 ARI=0.998）交叉印证该结构；2018-01 首批队列（n=2,632）M+12 样本内再次出现率达 **79%**（右删失格显式置空）。
3. **赛道筛选与聚类稳健回归（`observed_historical`）**：排除儿童/食品/医疗/带电 19 项风险词后，**家居收纳**以 **$563,770** 支出、**3,433 名买家（渗透率 68.30%）**、**+150.03%**（19→22）增速及 **72.54%** 落入 $10–$50 黄金带胜出三赛道初筛。79,472 个买家-季度用户聚类稳健 SE 回归（max VIF=1.352）表明：2022 年高收入组（$100k+）参与率高于低收入组 **+18.45 pp**（95% CI: 15.00–21.77 pp），且后疫情期家居收纳需求（+0.140, p<1e-33）较疫情期更具持续性。
4. **无泄漏建模与诚实回测（`derived`）**：严格时间切分 90 天复购预测中，L2 Logistic 回归测试集 **ROC-AUC=0.8801、PR-AUC=0.9816、Brier=0.0682**（未见用户泛化 0.8945），与 HistGBDT（0.8796）持平故优选简约线性模型；2022 滚动需求回测中，全站总支出 ETS（WAPE 9.20%）优于 Seasonal Naive（12.52%），但家居收纳细分序列上 Seasonal Naive（12.35%）反胜 ETS（14.80%）。
5. **选品评分与多件套装盈利破局（`assumption`）**：第一阶段 10 组权重扰动（含等权与 ±20%）下 **C3（80.0 分）> C4（68.8）> C2（48.1）> C1（36.9）> C5（10.5）** 排名 100% 稳健。在 2026 FBA + 25% 关税情景下，锚定 P75 价格带多件套装后，**C3（抽屉收纳盒 6 件嵌套装，CM 18.2%，资金峰值 $3,885）、C1（折叠收纳袋 6 件装，CM 20.8%，$3,422）、C2（不锈钢门后挂钩 2 件装，CM 26.0%，$2,998）**通过双红线，建议作为首批现场核验与小批量试销候选；C4（抛重衣架，CM 4.4%）与 C5（易碎食品罐，CM -1.8%，盈亏不可达）被财务硬门槛拦截。

![选品与盈利模拟看板截图](assets/screenshots/dashboard_p5_selection.png)

---

## 技术栈与项目目录 (Architecture & File Tree)

```text
Amazon-US-Consumer-Analytics/
├── configs/project.yaml              # 全局路径、窗口、阈值、随机种子与透明假设
├── sql/                              # DuckDB ODS/DWD/Marts/QA SQL + MySQL 8 适配
├── src/                              # config, etl, analysis, economics, excel_model, charts, dashboard, report
├── scripts/                          # run_all.py, verify_excel_com.ps1, package_portfolio.py
├── tests/                            # pytest 全链路数据质量、对账、隐私、Excel/PDF 测试
├── notebooks/                        # 已实跑含输出的核心分析 Notebook
├── evidence/                         # 经隐私审查的匿名聚合 CSV 证据表（可公开发布）
├── dashboard/{tableau,html,powerbi}/ # Tableau 2025.1 .twbx（17 .hyper/5 仪表板）+ 离线 HTML 看板 + Power BI 套件
├── models/                           # 原生 Excel 16.0 验证通过的 10 表动态盈利模型 (.xlsx)
├── reports/                          # 22 页中文报告 PDF + 18 页 A4 横版大字号视觉作品集 PDF
├── assets/{charts,screenshots}/      # 13 张 300-DPI 麦肯锡静态图 + 看板桌面/窄屏实测截图
├── docs/                             # 数据清单、字典、质量报告、证据映射、市场核验清单、面试指南
└── logs/                             # 阶段进度日志、Excel COM 审计与结构化运行清单
```

---

## Windows 一键复现步骤 (Reproducibility)

> 原始 CSV (`data/raw/`) 遵循隐私与文件体积规范不提交至 Git；复现前请从 [Harvard Dataverse V1](https://doi.org/10.7910/DVN/YGLYDY) 下载 `amazon-purchases.csv`、`survey.csv`、`fields.csv` 放置于 `data/raw/`。

```powershell
# 1. 创建独立 Python 3.11 虚拟环境并安装锁定依赖
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. 运行完整流水线（ETL -> 统计建模 -> Excel 构建与原生 COM 校验 -> 图表 -> 看板 -> PDF -> 打包）
.\.venv\Scripts\python.exe scripts/run_all.py --config configs/project.yaml --stage all --offline

# 3. 执行全量自动化测试（含 TEST_ONLY 合成夹具与隐私防泄漏检查）
.\.venv\Scripts\python.exe -m pytest -q
```

---

## 证据边界、数据限制与许可说明 (Boundaries & License)

- **未获取数据声明**：本环境未获授权的 Amazon Seller Central API / Keepa 商业导出，且直连 Hugging Face `Amazon-Reviews-2023` 出现 SSL 握手中断。依据“不伪造竞品快照、无评论不做假 NLP 痛点”原则，当前市场竞争与评论归因均显式标注 `PENDING`，已交付标准抽样模板 [`docs/market_snapshot_template.csv`](docs/market_snapshot_template.csv) 与 [`docs/market_verification_checklist.md`](docs/market_verification_checklist.md)。
- **隐私与发布隔离**：原始参与者记录与明细数据库均在 `.gitignore` 与安全打包白名单中严格排除，经正则扫描确认公开仓库与作品集压缩包零原始 `Survey ResponseID` 泄漏。
- **许可与 AI 协作声明**：自有代码与模板采用 [MIT License](LICENSE)；第三方数据集（Open E-commerce 1.0 CC0 1.0、US Census/BLS Public Domain）及 6 个参考仓库的许可核验详列于 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 与 [docs/reference_review.md](docs/reference_review.md)。项目工程实现与排版由作者主导并结合 AI 编程助手协作完成。

---

## English Executive Summary

**Amazon US Consumer Analytics & Cross-border Product Selection** is an end-to-end commercial analytics & financial modeling portfolio project authored by **Chen Kaidi** (M.Fin Candidate, Yangzhou University). Built on **1.81 million valid U.S. purchase lines** (5,026 shoppers, **$43.13M** nominal spend, 2018–2022) from Harvard Dataverse *Open E-commerce 1.0*, supplemented with U.S. Census (`ECOMNSA`) and BLS (`CPIAUCNS`) macro benchmarks, the pipeline reconciles DuckDB star-schema SQL against independent chunked Pandas streams across 95 checks ($0.00 max variance).

Key findings reveal a sharp nominal-vs-real divergence in 2022 (**-3.54%** nominal vs **-10.68%** CPI-deflated real spend, driven by **-$629K** purchase-frequency contraction via exact LMDI decomposition), identify **Home Storage & Organization** (68.3% buyer penetration, +150.0% 2019–2022 growth) as the highest-potential low-compliance track, and validate durable demand via user-clustered robust SE regression (79,472 buyer-quarters) and leakage-free 90-day repeat-purchase modeling (Logistic ROC-AUC **0.8801**, PR-AUC **0.9816**). Under 2026 Amazon US fee structures and a 25% tariff scenario modeled in a **10-sheet, 894-formula native Excel 16.0 workbook** ($0.0000 variance vs Python), P75-anchored multi-pack bundles (**C3 Modular Drawer Bins**, **C1 Foldable Storage Bags**, **C2 Over-the-Door Stainless Hooks**) pass both the 18% contribution margin and $12,000 13-week working capital gates, pending live marketplace snapshot and supplier quote verification.
