# 当前市场核验清单与评论数据补齐方案 (Market Verification Checklist)

## 1. 当前未获取数据与诚实边界声明

本环境未连接授权的 Amazon Seller Central API、Keepa / SellerSprite 商业导出，且公开 Hugging Face 端点（`McAuley-Lab/Amazon-Reviews-2023`）在直连网络下出现 SSL 握手中断。遵循**“无合法当前数据不编造、无评论不虚构用户痛点、不绕过站点反爬或登录限制”**原则：
- **历史阶段结论**：仅确认 2018–2022 年样本内消费需求规模、买家覆盖、价格带与稳定性（`observed_historical`）。
- **第二阶段（当前竞争与评论 NLP）**：显式标记为 `PENDING_LIVE_VERIFICATION` / `PENDING_LICENSED_REVIEWS`，未用 0 值冒充未知，未静默重分配评分权重。

## 2. 人工/授权抽样执行步骤（50–150 个候选 ASIN）

1. **统一采样框**：在相同日期（如 2026-12 某工作日美西时间）、Amazon.com 美国站、同一邮编（如 `10001`）下，按 C1–C5 对应核心关键词分别检索。
2. **字段填写**：按 `docs/market_snapshot_template.csv` 记录前 20–30 个自然位 + 广告位商品（明确区分 `is_sponsored_ad`、变体 `parent_asin`、缺货与促销优惠券）。
3. **口径边界**：
   - 仅在同类目下比较 `bsr_rank`，禁止跨类目直比 BSR；
   - `bought_past_month_badge`（如 “1K+ bought in past month”）为截断下限代理，不得直接乘单价冒充精确 GMV；
   - 缺失字段保持 `NA`，不得填 `0`。

## 3. 费用、关税与合规实测核验（试销放行前必做）

- [ ] **Amazon Revenue Calculator**：输入实测外箱尺寸与包装毛重，锁定 2026 年 1 月 15 日后标准件（<$10 / $10–$50 / >$50）对应基础履约费及 3.5% 燃油物流附加费。
- [ ] **USITC HTS 与报关行复核**：确认 C1（6307.90/4202.92）、C2（8302.50）、C3（3924.90）、C4（3924.90/7323.99）、C5（3924.10）具体 10 位 HTS 编码与最新 301/对等关税税率；C5 食品接触塑料需额外核验 FDA 21 CFR 合规证明。
- [ ] **1688 / 工厂实盘报价与样品测试**：按 MOQ 300–500 件锁定含彩盒、条码贴标、跌落/承重质检及头程双清包税（DDP）报价。
- [ ] **评论语料补齐**：在网络可访问 Hugging Face 或获授权导出工具后，加载 Home & Kitchen 子集执行 TF-IDF + 人工主题编码差评归因（剔除重复、核验 verified purchase、抽检分类准确率）。
