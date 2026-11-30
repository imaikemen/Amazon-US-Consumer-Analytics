# 作者面试前亲自复核与实操清单 (Author Review Checklist)

请在将本项目写入简历、投递作品集或推送至公开 GitHub 仓库前，由作者本人亲自完成以下复核步骤，确保能从容应对技术深挖与现场演示：

## 一、面试前必做的 3 项核心实操验证

- [ ] **动作 1｜亲跑核心 SQL 与三方对账**
  - 在项目根目录运行 `.\.venv\Scripts\python.exe -m pytest -q`；
  - 用 Python 打开 `data/processed/amazon_analytics.duckdb` 执行 `SELECT * FROM mart_sql_qa_checks;` 与 `SELECT * FROM mart_annual_summary;`，确认自己能讲清“为什么无 `Order ID` 不能算真实订单客单价”以及“星型模型如何校验 1:N 零膨胀”。
- [ ] **动作 2｜亲手调整 Excel 动态参数并观察联动**
  - 用 Microsoft Excel 打开 `models/Amazon_US_Product_Selection_Model.xlsx`；
  - 在 `Assumptions` 表蓝色单元格分别将 **基准汇率 `B6` 由 6.66 改为 6.20**、将 **C3 广告率 `J24` 由 14% 改为 22%**，切到 `UnitEconomics`、`Scenarios`、`WorkingCapital` 与 `Checks` 观察 C3 单件贡献、盈亏平衡销量与资金峰值的即时变化（关闭时不保存或还原）。
- [ ] **动作 3｜亲自操作离线看板并口述 1 个核心商业结论**
  - 断网环境下双击打开 `dashboard/html/index.html`；
  - 在 Page 01 切换“名义美元 ↔ BLS CPI 实际美元”，用 60 秒向面试官解释“为什么 2022 年名义仅降 3.54%，实际购买力却收缩 10.68%”；
  - 在 Page 05 拖动权重滑块与售价/关税滑块，展示排名稳健性与多件套装盈亏临界点。

## 二、报告与数据合规终审

- [ ] 通读 `reports/Amazon_US_Consumer_Analytics.pdf`（22 页），对照 `docs/claim_evidence_map.csv` 抽查至少 5 处数字溯源；
- [ ] 确认作者署名、学校专业准确，未包含手机号、私人邮箱等敏感信息；
- [ ] 核对 `docs/market_verification_checklist.md`，面试时若被问到“为什么没做实时竞品和评论情感分析”，能坦诚且专业地说明合法授权与网络边界，并展示已准备好的 24 列抽样模板与试销监测方案。

## 三、公开 GitHub 发布前授权检查（未批准前勿推送）

- [ ] 确认 GitHub 账户名、目标仓库名（建议 `Amazon-US-Consumer-Analytics`）与公开范围（Public / Private）；
- [ ] 核查 `git status` 与 `.gitignore`，确保 `data/raw/`、`data/processed/`、`*.duckdb`、`references/` 与 `.venv/` **绝对未被追踪**；
- [ ] 确认 `LICENSE`（MIT 仅限自有代码）与 `THIRD_PARTY_NOTICES.md`（Open E-commerce 1.0 CC0 1.0 等归属声明）无误；
- [ ] 如确认发布，执行：
  ```powershell
  git remote add origin https://github.com/<YOUR_USERNAME>/Amazon-US-Consumer-Analytics.git
  git push -u origin main
  ```
  （如需启用 GitHub Pages 在线预览看板，可在仓库 Settings → Pages 中发布静态 HTML 或将 `dashboard/html/` 拷贝至 `docs/` 分支）。
