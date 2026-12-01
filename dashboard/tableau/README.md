# Tableau Public 2025.1 麦肯锡风格交互工作簿说明

本目录包含已在本地 **Tableau Public 2025.1 (`E:\tableau\bin\tabpublic.exe`)** 零报错实测通过的完整打包工作簿与全部隐私安全聚合底表。

## 核心交付文件

- **[Amazon_US_Consumer_Analytics_McKinsey.twbx](./Amazon_US_Consumer_Analytics_McKinsey.twbx)**：自包含打包工作簿，**已内嵌 17 个原生 Tableau 2025.1 `.hyper` 数据提取文件**，双击即可在 Tableau Public / Tableau Desktop 断网秒开（实测 1.16 秒零报错加载）。
- **[Amazon_US_Consumer_Analytics_McKinsey.twb](./Amazon_US_Consumer_Analytics_McKinsey.twb)**：可读 XML 源文件（指向 `extracts/*.hyper`）。
- **`data/t01_*.csv` – `t16_*.csv`**：17 张 100% 去敏聚合数据底表（零原始 `Survey ResponseID`、零敏感人口属性）。
- **`Preferences.tps`**：已自动安装麦肯锡官方三套配色板（`McKinsey Corporate` / `McKinsey Blue Sequential` / `McKinsey Diverging`）至 `文档\我的 Tableau 存储库\Preferences.tps`。

## 5 张大字号宽屏仪表板（1600×960 · 微软雅黑 11–20pt · Entire View）

| 仪表板 | 包含工作表 | 涵盖图表与表格类型 |
| :--- | :--- | :--- |
| `D01_宏观消费与增长总览` | `W01`–`W05` | 20pt 核心 KPI 看板、名义 vs CPI 实际双线图、季度堆叠面积图、LMDI 正负分色柱图、季节性对比折线 |
| `D02_消费者画像与双热力矩阵` | `W08`–`W11` | RFM 支出占比饼图、`$500` 宽分箱直方图、年龄×收入交叉热力图、Cohort 月度留存热力图 |
| `D03_品类竞争与家居收纳选品` | `W12`–`W13` | Top 10 品类五年倒序凹凸排名图（Bump Chart）、五候选战略气泡四象限 |
| `D04_单品盈利与13周营运资金` | `W14`–`W16` | 三情景月经营利润分组柱图、13 周累积现金流轨迹、C3 售价×采购成本二维敏感性热力矩阵 |
| `D05_全美区域分布与选品决策总表` | `W06`, `W07`, `W17` | 全美 50 州原生地理填色地图、Top 15 州域消费排行条形图、五候选 13pt 综合财务评分决策表 |

## 配套独立视觉作品集 PDF

因免费版 Tableau Public 本身移除了本地 `文件 -> 打印为 PDF` 菜单，项目同步输出了专门针对求职展示与打印优化的 **18 页 A4 横版大字号麦肯锡视觉作品集 PDF**：

- `../../reports/Amazon_US_Consumer_Analytics_Visual_Portfolio.pdf`

## 一键重建工作簿（含原生 `.hyper` 提取）

```powershell
.\.venv\Scripts\python.exe -c "from src.config import load_config; from src.tableau_builder import build_tableau_workbook; build_tableau_workbook(load_config())"
```
