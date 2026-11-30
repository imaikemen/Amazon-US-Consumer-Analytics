"""P5: Dynamic 10-Sheet Excel Product Selection, Unit Economics & 13-Week Working Capital Model (openpyxl)."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd

from src.config import resolve_path, write_run_manifest
from src.economics import SCENARIO_MODIFIERS


# Corporate color palette (Navy / Slate / Soft Blue / Accent Orange / Alert Red)
NAVY = "1B365D"
SLATE = "334E68"
LIGHT_BG = "F0F4F8"
INPUT_BG = "E8F1FA"
ACCENT_BG = "FFF4E5"
PASS_BG = "E6F4EA"
FAIL_BG = "FCE8E6"
WHITE = "FFFFFF"
BORDER_GRAY = "CBD5E1"

FONT_FAMILY = "Microsoft YaHei"
F_TITLE = Font(name=FONT_FAMILY, size=14, bold=True, color=WHITE)
F_SUBTITLE = Font(name=FONT_FAMILY, size=10, italic=True, color="E2E8F0")
F_SEC = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY)
F_HDR = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE)
F_INPUT = Font(name=FONT_FAMILY, size=10, bold=False, color="0000CC")
F_FORMULA = Font(name=FONT_FAMILY, size=10, bold=False, color="111827")
F_FORMULA_BOLD = Font(name=FONT_FAMILY, size=10, bold=True, color="111827")
F_LINK = Font(name=FONT_FAMILY, size=10, bold=False, color="006633")
F_ALERT = Font(name=FONT_FAMILY, size=10, bold=True, color="B91C1C")
F_NOTE = Font(name=FONT_FAMILY, size=9, italic=True, color="475569")

FILL_NAVY = PatternFill("solid", fgColor=NAVY)
FILL_SLATE = PatternFill("solid", fgColor=SLATE)
FILL_LIGHT = PatternFill("solid", fgColor=LIGHT_BG)
FILL_INPUT = PatternFill("solid", fgColor=INPUT_BG)
FILL_ACCENT = PatternFill("solid", fgColor=ACCENT_BG)
FILL_PASS = PatternFill("solid", fgColor=PASS_BG)
FILL_FAIL = PatternFill("solid", fgColor=FAIL_BG)

THIN = Side(border_style="thin", color=BORDER_GRAY)
MED_NAVY = Side(border_style="medium", color=NAVY)
BORDER_CELL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BORDER_TOTAL = Border(top=THIN, bottom=MED_NAVY, left=THIN, right=THIN)

FMT_USD = "$#,##0.00;($#,##0.00);\"-\""
FMT_USD4 = "$#,##0.000;($#,##0.000);\"-\""
FMT_CNY = "¥#,##0.00"
FMT_PCT = "0.0%"
FMT_INT = "#,##0"
FMT_DEC2 = "0.00"


def _style_banner(ws, title: str, subtitle: str, max_col: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c2 = ws.cell(2, 1, subtitle)
    c1.font = F_TITLE
    c2.font = F_SUBTITLE
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for col in range(1, max_col + 1):
        ws.cell(1, col).fill = FILL_NAVY
        ws.cell(2, col).fill = FILL_SLATE
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 20
    ws.views.sheetView[0].showGridLines = True


def _style_header_row(ws, row: int, headers: list[str], start_col: int = 1) -> None:
    ws.row_dimensions[row].height = 24
    for idx, text in enumerate(headers):
        c = ws.cell(row, start_col + idx, text)
        c.font = F_HDR
        c.fill = FILL_SLATE
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER_CELL


def _auto_fit_columns(ws, min_w: int = 12, max_w: int = 38) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        max_len = min_w
        for cell in col_cells[2:]:
            val = cell.value
            if val is None:
                continue
            s = str(val)
            if s.startswith("="):
                s = "123,456.78"
            # Count CJK chars as ~1.8 width
            width = sum(1.8 if ord(ch) > 127 else 1.0 for ch in s) + 3
            if width > max_len:
                max_len = width
        ws.column_dimensions[col_letter].width = min(max_len, max_w)


def build_excel_workbook(cfg: dict[str, Any]) -> Path:
    started = dt.datetime.now(dt.timezone.utc)
    econ = cfg["economics"]
    cands = econ["candidates"]
    ev_dir = resolve_path(cfg, "evidence_dir")
    models_dir = resolve_path(cfg, "models_dir")
    models_dir.mkdir(parents=True, exist_ok=True)
    out_path = models_dir / "Amazon_US_Product_Selection_Model.xlsx"

    cand_hist_df = pd.read_csv(ev_dir / "candidate_screening.csv")
    hist_by_id = {row["candidate_id"]: row for _, row in cand_hist_df.iterrows()}

    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # =========================================================================
    # 1. Readme
    # =========================================================================
    ws_rm = wb.create_sheet("Readme")
    _style_banner(
        ws_rm,
        "亚马逊美国站跨境选品动态盈利与营运资金模型 (Amazon US Product Selection Model)",
        "作者：陈凯迪（扬州大学金融专硕个人作品集）｜口径版本 v2.0｜非亚马逊官方或真实企业经营业绩",
        6,
    )
    rm_rows = [
        ("模块定位", "本模型衔接历史消费需求初筛（Open E-commerce 1.0, 2018–2022），对家居收纳赛道 5 个候选方向执行单品单位经济、三情景对比、二维敏感性与 13 周营运资金现金流测算。"),
        ("颜色与字体规范", "蓝色字体 + 浅蓝底色 = 可编辑核心假设输入；黑色字体 = 同表公式；绿色字体 = 跨表引用公式；红色加粗 = 风险警示或未过门槛。"),
        ("汇率与币种口径", "FX = CNY per USD（基准 6.66，参考 FRED DEXCHUS 2026-11）。人民币采购与包装质检成本 ÷ FX 折算为美元；国际头程、关税、佣金、FBA 费、广告与售价统一以美元计价。"),
        ("佣金与退货口径", "Home & Kitchen 标准佣金 15%、最低 $0.30；退货按亚马逊规则退还 80% 佣金（扣留 20% 退款管理费，上限 $5）。单件期望净收入 = 售价 × (1 - 退货率)，广告采用 TACOS × 售价单一法避免双算。"),
        ("利润口径边界", "月度经营利润情景 = 月度边际贡献 - 可归属月固定运营费（$39.99 专业月租 + $220 运营杂费）。未扣减企业所得税、国内人工及总部管理费用，不等于企业净利润。"),
        ("证据边界声明", "历史需求指标标记为 observed_historical；费率框架参考 2026 公开文档（observed_snapshot）；单品采购/头程/销量/退货/广告为情景假设（assumption），试销前须按市场核验清单实测替换。"),
        ("工作表导航", "Sources（来源清单）→ Assumptions（全局与候选输入）→ Candidates（历史初筛与硬门槛）→ UnitEconomics（基准单品经济）→ Scenarios（15组三情景）→ Sensitivity（两组二维敏感性）→ WorkingCapital（13周现金峰值）→ Decision（综合试销决策）→ Checks（自动化校验）。"),
    ]
    _style_header_row(ws_rm, 4, ["说明项", "口径与使用指引（请优先在 Assumptions 与 Candidates 蓝色单元格调参）"])
    ws_rm.merge_cells("B4:F4")
    for idx, (k, v) in enumerate(rm_rows, start=5):
        ws_rm.cell(idx, 1, k).font = F_FORMULA_BOLD
        ws_rm.cell(idx, 1).fill = FILL_LIGHT
        ws_rm.cell(idx, 1).border = BORDER_CELL
        ws_rm.merge_cells(start_row=idx, start_column=2, end_row=idx, end_column=6)
        c = ws_rm.cell(idx, 2, v)
        c.font = F_FORMULA
        c.alignment = Alignment(wrap_text=True, vertical="center")
        for col in range(2, 7):
            ws_rm.cell(idx, col).border = BORDER_CELL
        ws_rm.row_dimensions[idx].height = 34
    ws_rm.column_dimensions["A"].width = 20
    for col in range(2, 7):
        ws_rm.column_dimensions[get_column_letter(col)].width = 22

    # =========================================================================
    # 2. Sources
    # =========================================================================
    ws_src = wb.create_sheet("Sources")
    _style_banner(ws_src, "费用、汇率、关税与数据来源登记表 (Sources & Evidence Grading)", "逐项区分真实历史观察值、公开费率文档快照与透明财务假设", 7)
    _style_header_row(ws_src, 4, ["参数/数据项", "参考来源", "有效/核验日期", "适用口径", "证据等级", "模型引用表", "核验备注"])
    src_data = [
        ("历史消费需求与价格带", "Open E-commerce 1.0 (Harvard Dataverse V1, Berke et al. 2024)", "2018-01 至 2022-12", "1,810,793 条有效购买记录、5,026 名美国买家", "observed_historical", "Candidates", "MD5 & SHA-256 核验通过"),
        ("美元兑人民币汇率 (FX)", "FRED DEXCHUS / Federal Reserve H.10", "2026-11 核验", "2026 区间 6.65–6.78，基准取 6.66 CNY/USD", "observed_snapshot", "Assumptions", "乐观 6.90 / 悲观 6.45；另计 0.8% 结汇费"),
        ("亚马逊类目销售佣金", "Amazon US Selling Fees (sell.amazon.com/pricing)", "2026-12-01 核验", "Home & Kitchen 15%，最低 $0.30/件", "observed_snapshot", "Assumptions", "退款扣留 20% 佣金管理费（上限 $5）"),
        ("亚马逊专业卖家月租", "Amazon US Selling Plan", "2026-12-01 核验", "$39.99 / 月", "observed_snapshot", "Assumptions", "计入月度可归属固定成本"),
        ("FBA 标准件履约费结构", "Amazon US FBA 2026 Fee Schedule (2026-01-15 生效)", "2026-12-01 核验", "$10–$50 价格带标准件 + 3.5% 燃油物流附加费", "observed_snapshot / assumption", "Assumptions", "单品实重/抛重须用 Amazon Revenue Calculator 复核"),
        ("美国进口关税 (HTS)", "USITC HTS (hts.usitc.gov) & CBP", "待报关行确认", "情景统一按 25% 测算（含 301 关税风险缓冲）", "assumption", "Assumptions", "实际 10 位 HTS 归类及原产地税率试销前必核"),
        ("1688 采购、包装质检与海运头程", "跨境家居收纳行业常规区间假设", "2026-12-01 假设", "CNY 采购/包装质检 + USD 头程分摊", "assumption", "Assumptions", "无真实供应商实盘报价，已设 ±8%~15% 情景扰动"),
        ("月度销量、TACOS 与退货率", "小批量新品试销情景设定", "2026-12-01 假设", "TACOS 14%–16%，退货率 5%–8.5%，MOQ 300–500", "assumption", "Assumptions / WorkingCapital", "真实转化率与 ACOS 仅卖家后台实测可得"),
    ]
    for r_idx, row_vals in enumerate(src_data, start=5):
        ws_src.row_dimensions[r_idx].height = 28
        for c_idx, val in enumerate(row_vals, start=1):
            c = ws_src.cell(r_idx, c_idx, val)
            c.font = F_FORMULA
            c.alignment = Alignment(wrap_text=True, vertical="center")
            c.border = BORDER_CELL
            if c_idx == 5:
                c.fill = FILL_PASS if "observed_historical" in val else (FILL_ACCENT if "snapshot" in val else FILL_LIGHT)
    _auto_fit_columns(ws_src, 16, 40)

    # =========================================================================
    # 3. Assumptions
    # =========================================================================
    ws_a = wb.create_sheet("Assumptions")
    _style_banner(ws_a, "全局模型参数与候选商品基础假设 (Model Assumptions)", "蓝色单元格为可编辑输入项：修改任意参数后全簿公式自动联动重算", 16)

    # Section A: Global Parameters (Rows 4-16, Cols A-D) & Scenario Modifiers (Rows 4-9, Cols F-M)
    ws_a.cell(4, 1, "一、全局费率、汇率与财务门槛参数").font = F_SEC
    _style_header_row(ws_a, 5, ["参数名称", "数值（可编辑）", "单位/格式", "说明与来源"])
    global_params = [
        ("基准汇率 (FX Base)", float(econ["fx_cny_per_usd"]["base"]), "CNY/USD", "FRED DEXCHUS 2026-11 参考", FMT_DEC2),
        ("乐观汇率 (FX Optimistic)", float(econ["fx_cny_per_usd"]["optimistic"]), "CNY/USD", "人民币贬值情景（利好出口）", FMT_DEC2),
        ("悲观汇率 (FX Pessimistic)", float(econ["fx_cny_per_usd"]["pessimistic"]), "CNY/USD", "人民币升值情景（压低毛利）", FMT_DEC2),
        ("结汇与提现手续费率", float(econ["fx_conversion_fee_rate"]), "%", "按期望净回款计提", FMT_PCT),
        ("亚马逊类目佣金率 (Home)", float(econ["referral_fee_rate_home"]), "%", "Amazon US 2026 公开费率", FMT_PCT),
        ("亚马逊单件最低佣金", float(econ["referral_fee_min_usd"]), "USD", "MAX(售价×15%, $0.30)", FMT_USD),
        ("FBA 燃油与物流附加费率", float(econ["fba_fuel_surcharge_rate"]), "%", "2026 美国站 FBA 附加费", FMT_PCT),
        ("专业卖家固定月租", float(econ["pro_seller_monthly_fee_usd"]), "USD/月", "Amazon Professional Plan", FMT_USD),
        ("其他可归属月固定运营费", float(econ["monthly_fixed_ops_usd"]), "USD/月", "工具/商标摊销/客服外包情景", FMT_USD),
        ("合计月度固定成本（公式）", "=B13+B14", "USD/月", "用于盈亏平衡与月经营利润", FMT_USD),
        ("试销营运资金预算红线", float(econ["trial_capital_budget_usd"]), "USD", "硬门槛：13周峰值现金缺口上限", FMT_USD),
        ("最低单件贡献利润率红线", float(econ["min_contribution_margin_gate"]), "%", "硬门槛：基准贡献率下限", FMT_PCT),
        ("首单采购预付定金比例", 0.30, "%", "第1周付30%，第4周出货付70%", FMT_PCT),
    ]
    # Note cell map on Assumptions:
    # B6 = FX Base, B7 = FX Opt, B8 = FX Pess, B9 = FX Fee, B10 = Ref Rate, B11 = Ref Min
    # B12 = FBA Fuel, B13 = Pro Fee, B14 = Ops Fixed, B15 = Total Fixed (=B13+B14)
    # B16 = Budget Gate, B17 = CM Gate, B18 = Deposit Pct
    for idx, (name, val, unit, note, num_fmt) in enumerate(global_params, start=6):
        ws_a.row_dimensions[idx].height = 21
        ws_a.cell(idx, 1, name).font = F_FORMULA
        ws_a.cell(idx, 1).border = BORDER_CELL
        c_val = ws_a.cell(idx, 2, val)
        is_f = isinstance(val, str) and val.startswith("=")
        c_val.font = F_FORMULA_BOLD if is_f else F_INPUT
        c_val.fill = FILL_LIGHT if is_f else FILL_INPUT
        c_val.number_format = num_fmt
        c_val.alignment = Alignment(horizontal="right", vertical="center")
        c_val.border = BORDER_CELL
        ws_a.cell(idx, 3, unit).font = F_NOTE
        ws_a.cell(idx, 3).alignment = Alignment(horizontal="center", vertical="center")
        ws_a.cell(idx, 3).border = BORDER_CELL
        ws_a.cell(idx, 4, note).font = F_NOTE
        ws_a.cell(idx, 4).border = BORDER_CELL

    # Section B: Scenario Modifiers Table (Cols F-L, Rows 5-8)
    ws_a.cell(4, 6, "二、三情景扰动乘数表（供 Scenarios 表动态调用）").font = F_SEC
    _style_header_row(ws_a, 5, ["情景", "售价乘数", "采购包装乘数", "头程运费乘数", "TACOS 变动", "退货率变动", "适用汇率 (CNY/USD)"], start_col=6)
    scen_order = [
        ("Optimistic", 1.05, 0.92, 0.90, -0.02, -0.01, "=B7"),
        ("Base", 1.00, 1.00, 1.00, 0.00, 0.00, "=B6"),
        ("Pessimistic", 0.94, 1.08, 1.15, 0.03, 0.02, "=B8"),
    ]
    # Rows 6=Optimistic, 7=Base, 8=Pessimistic (Cols F..L)
    for idx, (sn, pm, cm, fm, td, rd, fxref) in enumerate(scen_order, start=6):
        ws_a.cell(idx, 6, sn).font = F_FORMULA_BOLD
        ws_a.cell(idx, 6).border = BORDER_CELL
        for off, (v, nf) in enumerate([(pm, FMT_DEC2), (cm, FMT_DEC2), (fm, FMT_DEC2), (td, FMT_PCT), (rd, FMT_PCT)]):
            c = ws_a.cell(idx, 7 + off, v)
            c.font = F_INPUT
            c.fill = FILL_INPUT
            c.number_format = nf
            c.border = BORDER_CELL
        cfx = ws_a.cell(idx, 12, fxref)
        cfx.font = F_FORMULA
        cfx.fill = FILL_LIGHT
        cfx.number_format = FMT_DEC2
        cfx.border = BORDER_CELL

    # Section C: Candidate Product Inputs Table (Rows 20-26, Cols A-P)
    # Row 22..26 = C1..C5
    ws_a.cell(20, 1, "三、家居收纳 5 个候选方向单品假设参数（蓝色输入项，驱动 UnitEconomics / Scenarios / WorkingCapital）").font = F_SEC
    cand_headers = [
        "候选ID", "候选方向名称", "目标售价(USD)", "采购成本(CNY)", "包装质检(CNY)",
        "头程海运(USD)", "关税税率", "FBA基础费(USD)", "仓储入库(USD)",
        "TACOS广告率", "退货率", "退货可售比", "退货处理费(USD)",
        "首单MOQ(件)", "月销量-基准", "月销量-乐观"
    ]
    _style_header_row(ws_a, 21, cand_headers, start_col=1)
    # Add col Q (17) for Monthly Units Pessimistic
    c_q = ws_a.cell(21, 17, "月销量-悲观")
    c_q.font = F_HDR
    c_q.fill = FILL_SLATE
    c_q.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    c_q.border = BORDER_CELL

    for idx, cand in enumerate(cands, start=22):
        ws_a.row_dimensions[idx].height = 22
        vals = [
            (cand["id"], None, False),
            (cand["name_zh"], None, False),
            (float(cand["target_price_usd"]), FMT_USD, True),
            (float(cand["unit_cogs_cny"]), FMT_CNY, True),
            (float(cand["packaging_qc_cny"]), FMT_CNY, True),
            (float(cand["freight_usd"]), FMT_USD, True),
            (float(cand["tariff_rate"]), FMT_PCT, True),
            (float(cand["fba_base_fee_usd"]), FMT_USD, True),
            (float(cand["storage_inbound_usd"]), FMT_USD, True),
            (float(cand["tacos_rate"]), FMT_PCT, True),
            (float(cand["return_rate"]), FMT_PCT, True),
            (float(cand["resellable_share"]), FMT_PCT, True),
            (float(cand["return_processing_usd"]), FMT_USD, True),
            (int(cand["moq_units"]), FMT_INT, True),
            (int(cand["monthly_units_base"]), FMT_INT, True),
            (int(cand["monthly_units_opt"]), FMT_INT, True),
            (int(cand["monthly_units_pess"]), FMT_INT, True),
        ]
        for col_i, (v, nf, is_inp) in enumerate(vals, start=1):
            c = ws_a.cell(idx, col_i, v)
            c.font = F_INPUT if is_inp else (F_FORMULA_BOLD if col_i == 1 else F_FORMULA)
            if is_inp:
                c.fill = FILL_INPUT
            if nf:
                c.number_format = nf
            c.border = BORDER_CELL
    _auto_fit_columns(ws_a, 12, 34)
    ws_a.column_dimensions["B"].width = 32

    # =========================================================================
    # 4. Candidates (Stage-1 Historical Screening + Editable Weights + Gates)
    # =========================================================================
    ws_c = wb.create_sheet("Candidates")
    _style_banner(ws_c, "候选方向第一阶段历史需求评分与硬门槛核查 (Stage-1 Screening & Gates)", "历史数据来自 Open E-commerce 1.0 (2018–2022)；第二阶段当前竞争与评论明确标记待核验", 15)

    ws_c.cell(4, 1, "一、第一阶段管理权重设定（蓝色可调，合计须=100%）").font = F_SEC
    _style_header_row(ws_c, 5, ["评分维度", "权重", "极性", "指标说明"])
    w_cfg = cfg["screening"]["stage1_weights"]
    w_rows = [
        ("需求规模 (Sample Spend)", float(w_cfg["demand_scale"]), "正向", "2018–2022 样本商品总支出百分位/极差归一"),
        ("买家覆盖 (Active Buyers)", float(w_cfg["buyer_reach"]), "正向", "独立活跃购买买家数归一"),
        ("历史趋势 (21-22 vs 18-19)", float(w_cfg["historical_trend"]), "正向", "2021–2022 较 2018–2019 支出增幅归一"),
        ("需求稳定性 (Monthly CV)", float(w_cfg["demand_stability"]), "负向", "月度支出变异系数越低得分越高"),
        ("权重合计校验", "=SUM(B6:B9)", "须=100%", "=IF(ABS(B10-1)<0.0001,\"PASS\",\"WEIGHT ERROR\")"),
    ]
    for idx, (dname, wv, pol, desc) in enumerate(w_rows, start=6):
        ws_c.cell(idx, 1, dname).font = F_FORMULA_BOLD if idx == 10 else F_FORMULA
        ws_c.cell(idx, 1).border = BORDER_CELL
        cw = ws_c.cell(idx, 2, wv)
        cw.font = F_FORMULA_BOLD if idx == 10 else F_INPUT
        cw.fill = FILL_LIGHT if idx == 10 else FILL_INPUT
        cw.number_format = FMT_PCT
        cw.border = BORDER_CELL
        ws_c.cell(idx, 3, pol).font = F_NOTE
        ws_c.cell(idx, 3).alignment = Alignment(horizontal="center")
        ws_c.cell(idx, 3).border = BORDER_CELL
        cd = ws_c.cell(idx, 4, desc)
        cd.font = F_FORMULA_BOLD if idx == 10 else F_NOTE
        cd.border = BORDER_CELL

    ws_c.cell(12, 1, "二、家居收纳 5 个候选历史证据与综合硬门槛矩阵").font = F_SEC
    c_hdrs = [
        "候选ID", "候选方向名称", "历史支出(USD)", "历史买家数", "历史购买行",
        "21-22增速(%)", "月度CV", "规模得分", "覆盖得分", "趋势得分", "稳定得分",
        "第一阶段加权分", "历史排名", "单品CM>=18%门槛", "资金<=1.2万门槛"
    ]
    _style_header_row(ws_c, 13, c_hdrs)

    # Rows 14..18 correspond strictly to C1..C5 (matching Assumptions rows 22..26 & UnitEconomics cols B..F!)
    for i, cand in enumerate(cands):
        r = 14 + i
        cid = cand["id"]
        h = hist_by_id[cid]
        ue_col = get_column_letter(2 + i)  # UnitEconomics col B..F
        wc_row = 6 + i  # WorkingCapital summary row 6..10
        ws_c.row_dimensions[r].height = 22
        vals = [
            (cid, None, F_FORMULA_BOLD),
            (cand["name_zh"], None, F_FORMULA),
            (float(h["sample_spend_usd"]), FMT_USD, F_FORMULA),
            (int(h["active_buyers"]), FMT_INT, F_FORMULA),
            (int(h["purchase_lines"]), FMT_INT, F_FORMULA),
            (float(h["growth_2122_vs_1819_pct"]) / 100.0, FMT_PCT, F_FORMULA),
            (float(h["monthly_spend_cv"]), FMT_DEC2, F_FORMULA),
            (f"=IF(MAX($C$14:$C$18)=MIN($C$14:$C$18),50,(C{r}-MIN($C$14:$C$18))/(MAX($C$14:$C$18)-MIN($C$14:$C$18))*100)", FMT_DEC2, F_FORMULA),
            (f"=IF(MAX($D$14:$D$18)=MIN($D$14:$D$18),50,(D{r}-MIN($D$14:$D$18))/(MAX($D$14:$D$18)-MIN($D$14:$D$18))*100)", FMT_DEC2, F_FORMULA),
            (f"=IF(MAX($F$14:$F$18)=MIN($F$14:$F$18),50,(F{r}-MIN($F$14:$F$18))/(MAX($F$14:$F$18)-MIN($F$14:$F$18))*100)", FMT_DEC2, F_FORMULA),
            (f"=IF(MAX($G$14:$G$18)=MIN($G$14:$G$18),50,(MAX($G$14:$G$18)-G{r})/(MAX($G$14:$G$18)-MIN($G$14:$G$18))*100)", FMT_DEC2, F_FORMULA),
            (f"=H{r}*$B$6+I{r}*$B$7+J{r}*$B$8+K{r}*$B$9", FMT_DEC2, F_FORMULA_BOLD),
            (f"=RANK(L{r},$L$14:$L$18,0)", FMT_INT, F_FORMULA_BOLD),
            (f"=IF(UnitEconomics!{ue_col}24>=Assumptions!$B$17,\"PASS\",\"FAIL\")", None, F_LINK),
            (f"=IF(WorkingCapital!G{wc_row}<=Assumptions!$B$16,\"PASS\",\"FAIL\")", None, F_LINK),
        ]
        for col_i, (val, nf, font) in enumerate(vals, start=1):
            c = ws_c.cell(r, col_i, val)
            c.font = font
            if nf:
                c.number_format = nf
            c.border = BORDER_CELL
            if col_i in (13, 14, 15):
                c.alignment = Alignment(horizontal="center")
    _auto_fit_columns(ws_c, 12, 32)

    # =========================================================================
    # 5. UnitEconomics (Base Scenario, 5 Candidates as Columns B..F)
    # =========================================================================
    ws_ue = wb.create_sheet("UnitEconomics")
    _style_banner(ws_ue, "单品单位经济模型 (Unit Economics - Base Scenario)", "全公式联动 Assumptions，绿色字体为跨表链接，单位/币种严格统一为 USD", 7)
    _style_header_row(ws_ue, 4, ["科目 / 指标 (USD 除非注明)", "C1 收纳袋", "C2 壁挂挂钩", "C3 抽屉收纳盒", "C4 衣柜衣架", "C5 厨房密封罐", "口径与公式说明"])

    ue_specs = [
        # (row, label, formula_builder(a_row, col_let), fmt, style_type, note)
        (5, "目标售价 (Gross Price)", lambda ar, cl: f"=Assumptions!C{ar}", FMT_USD, "link", "基准定价假设"),
        (6, "适用汇率 (CNY / USD)", lambda ar, cl: "=Assumptions!$B$6", FMT_DEC2, "link", "FRED DEXCHUS 2026-11 基准"),
        (7, "采购成本 (COGS USD)", lambda ar, cl: f"=Assumptions!D{ar}/{cl}6", FMT_USD4, "formula", "采购CNY ÷ FX"),
        (8, "包装与质检 (Pkg/QC USD)", lambda ar, cl: f"=Assumptions!E{ar}/{cl}6", FMT_USD4, "formula", "包装质检CNY ÷ FX"),
        (9, "头程海运分摊 (Freight USD)", lambda ar, cl: f"=Assumptions!F{ar}", FMT_USD4, "link", "DDP海运头程单件分摊"),
        (10, "美国进口关税 (Tariff USD)", lambda ar, cl: f"=({cl}7+{cl}8)*Assumptions!G{ar}", FMT_USD4, "formula", "(采购+包装) × 关税率"),
        (11, "单件到岸总成本 (Landed Cost)", lambda ar, cl: f"=SUM({cl}7:{cl}10)", FMT_USD4, "total", "采购+包装+头程+关税"),
        (12, "退货率 (Return Rate)", lambda ar, cl: f"=Assumptions!K{ar}", FMT_PCT, "link", "退货率情景"),
        (13, "单件期望净收入 (Expected Net Rev)", lambda ar, cl: f"={cl}5*(1-{cl}12)", FMT_USD4, "total", "售价 × (1 - 退货率)"),
        (14, "计入销货到岸成本 (Kept Landed)", lambda ar, cl: f"={cl}11*(1-{cl}12)", FMT_USD4, "formula", "未退货部分到岸成本（防双算）"),
        (15, "期望平台佣金 (Expected Referral)", lambda ar, cl: f"=MAX({cl}5*Assumptions!$B$10,Assumptions!$B$11)*(1-{cl}12)+MIN(MAX({cl}5*Assumptions!$B$10,Assumptions!$B$11)*0.2,5)*{cl}12", FMT_USD4, "formula", "15%($0.30保底)，退货留20%管理费"),
        (16, "FBA 履约费 (含3.5%燃油附加)", lambda ar, cl: f"=Assumptions!H{ar}*(1+Assumptions!$B$12)", FMT_USD4, "formula", "2026标准件基础费 × 1.035"),
        (17, "月度仓储与入库配置分摊", lambda ar, cl: f"=Assumptions!I{ar}", FMT_USD4, "link", "FBA仓储及入库分摊"),
        (18, "站内广告支出 (TACOS 口径)", lambda ar, cl: f"={cl}5*Assumptions!J{ar}", FMT_USD4, "formula", "售价 × TACOS（单一法不双算）"),
        (19, "退货损耗与逆向处理费", lambda ar, cl: f"={cl}12*((1-Assumptions!L{ar})*{cl}11+Assumptions!M{ar})", FMT_USD4, "formula", "不可售货损 + 退货处理费"),
        (20, "结汇与回款手续费", lambda ar, cl: f"={cl}13*Assumptions!$B$9", FMT_USD4, "formula", "期望净收入 × 0.8%"),
        (21, "单件变动成本合计 (Total Var Cost)", lambda ar, cl: f"=SUM({cl}14:{cl}20)", FMT_USD4, "total", "所有单件变动成本之和"),
        (22, "单件边际贡献 (Unit Contribution)", lambda ar, cl: f"={cl}13-{cl}21", FMT_USD4, "highlight", "期望净收入 - 变动成本合计"),
        (23, "单件贡献率 / 售价 (CM % of Gross)", lambda ar, cl: f"=IF({cl}5>0,{cl}22/{cl}5,0)", FMT_PCT, "formula", "参考口径：贡献 ÷ 售价"),
        (24, "单件贡献利润率 (CM % of Net Rev)", lambda ar, cl: f"=IF({cl}13>0,{cl}22/{cl}13,0)", FMT_PCT, "highlight", "主门槛口径：贡献 ÷ 期望净收入"),
        (25, "基准月销量假设 (Units/Mo)", lambda ar, cl: f"=Assumptions!O{ar}", FMT_INT, "link", "新品试销月销假设"),
        (26, "月度期望净收入 (Monthly Net Rev)", lambda ar, cl: f"={cl}25*{cl}13", FMT_USD, "formula", "月销量 × 单件期望净收入"),
        (27, "月度总边际贡献 (Monthly Contrib)", lambda ar, cl: f"={cl}25*{cl}22", FMT_USD, "formula", "月销量 × 单件边际贡献"),
        (28, "可归属月固定运营费 (Fixed Ops)", lambda ar, cl: "=Assumptions!$B$15", FMT_USD, "link", "专业月租$39.99 + 运营$220"),
        (29, "月度经营利润情景 (Operating Profit)", lambda ar, cl: f"={cl}27-{cl}28", FMT_USD, "highlight", "月贡献 - 月固定（非税后净利）"),
        (30, "月度经营利润率 (Op Margin %)", lambda ar, cl: f"=IF({cl}26>0,{cl}29/{cl}26,0)", FMT_PCT, "formula", "月经营利润 ÷ 月净收入"),
        (31, "月度盈亏平衡销量 (Break-Even Units)", lambda ar, cl: f"=IF({cl}22>0,ROUNDUP({cl}28/{cl}22,0),\"不可达\")", FMT_INT, "total", "固定成本 ÷ 正单位贡献向上取整"),
        (32, "广告容忍上限 (Max Allowable TACOS)", lambda ar, cl: f"=IF({cl}5>0,{cl}22/{cl}5+Assumptions!J{ar},0)", FMT_PCT, "formula", "单件贡献降为0时的临界TACOS"),
    ]
    for r, label, fbuild, nf, stype, note in ue_specs:
        ws_ue.row_dimensions[r].height = 21
        c_lbl = ws_ue.cell(r, 1, label)
        c_lbl.font = F_FORMULA_BOLD if stype in ("total", "highlight") else F_FORMULA
        c_lbl.border = BORDER_TOTAL if stype == "total" else BORDER_CELL
        if stype == "highlight":
            c_lbl.fill = FILL_ACCENT
        elif stype == "total":
            c_lbl.fill = FILL_LIGHT

        for i in range(len(cands)):
            ar = 22 + i
            cl = get_column_letter(2 + i)
            c = ws_ue.cell(r, 2 + i, fbuild(ar, cl))
            c.number_format = nf
            c.border = BORDER_TOTAL if stype == "total" else BORDER_CELL
            if stype == "link":
                c.font = F_LINK
            elif stype == "highlight":
                c.font = F_FORMULA_BOLD
                c.fill = FILL_ACCENT
            elif stype == "total":
                c.font = F_FORMULA_BOLD
                c.fill = FILL_LIGHT
            else:
                c.font = F_FORMULA

        c_n = ws_ue.cell(r, 7, note)
        c_n.font = F_NOTE
        c_n.border = BORDER_CELL

    ws_ue.conditional_formatting.add("B22:F22", CellIsRule(operator="lessThanOrEqual", formula=["0"], fill=FILL_FAIL, font=F_ALERT))
    ws_ue.conditional_formatting.add("B24:F24", CellIsRule(operator="greaterThanOrEqual", formula=["0.18"], fill=FILL_PASS))
    ws_ue.conditional_formatting.add("B24:F24", CellIsRule(operator="lessThan", formula=["0.18"], fill=FILL_FAIL, font=F_ALERT))
    _auto_fit_columns(ws_ue, 14, 34)
    ws_ue.column_dimensions["A"].width = 34

    # =========================================================================
    # 6. Scenarios (15 rows = 5 Candidates x 3 Scenarios, 100% live formulas!)
    # =========================================================================
    ws_sc = wb.create_sheet("Scenarios")
    _style_banner(ws_sc, "三情景经营测算表 (Optimistic / Base / Pessimistic - 15 Scenarios)", "全部 15 组情景由 Assumptions 动态乘数公式驱动，无写死结果", 15)
    sc_hdrs = [
        "候选ID", "候选方向", "情景", "售价(USD)", "汇率(FX)", "到岸成本(USD)",
        "期望净收入(USD)", "单件变动成本(USD)", "单件贡献(USD)", "贡献率(%)",
        "月销量(件)", "月净收入(USD)", "月总贡献(USD)", "月经营利润(USD)", "盈亏平衡销量"
    ]
    _style_header_row(ws_sc, 4, sc_hdrs)

    # Assumptions scenario modifier rows: Optimistic=6, Base=7, Pessimistic=8
    sc_mod_row = {"Optimistic": 6, "Base": 7, "Pessimistic": 8}
    sc_units_col = {"Optimistic": "P", "Base": "O", "Pessimistic": "Q"}
    row_cursor = 5
    for i, cand in enumerate(cands):
        ar = 22 + i
        for sc_name in ["Optimistic", "Base", "Pessimistic"]:
            mr = sc_mod_row[sc_name]
            ucol = sc_units_col[sc_name]
            r = row_cursor
            ws_sc.row_dimensions[r].height = 20
            # Effective parameters inline via Excel formulas:
            # D=Price, E=FX, F=Landed, G=NetRev, H=TotalVar, I=UnitContrib, J=CM%, K=Units, L=MoNetRev, M=MoContrib, N=MoOpProfit, O=BEP
            f_price = f"=Assumptions!C{ar}*Assumptions!$G${mr}"
            f_fx = f"=Assumptions!$L${mr}"
            f_cogs_pkg = f"((Assumptions!D{ar}+Assumptions!E{ar})*Assumptions!$H${mr}/E{r})"
            f_freight = f"(Assumptions!F{ar}*Assumptions!$I${mr})"
            f_landed = f"={f_cogs_pkg}*(1+Assumptions!G{ar})+{f_freight}"
            f_ret = f"MAX(0.01,Assumptions!K{ar}+Assumptions!$K${mr})"
            f_tacos = f"MAX(0.02,Assumptions!J{ar}+Assumptions!$J${mr})"
            f_netrev = f"=D{r}*(1-{f_ret})"
            f_ref_gross = f"MAX(D{r}*Assumptions!$B$10,Assumptions!$B$11)"
            f_exp_ref = f"({f_ref_gross}*(1-{f_ret})+MIN({f_ref_gross}*0.2,5)*{f_ret})"
            f_fba = f"(Assumptions!H{ar}*(1+Assumptions!$B$12))"
            f_ret_cost = f"({f_ret}*((1-Assumptions!L{ar})*F{r}+Assumptions!M{ar}))"
            f_var = f"=F{r}*(1-{f_ret})+{f_exp_ref}+{f_fba}+Assumptions!I{ar}+D{r}*{f_tacos}+{f_ret_cost}+G{r}*Assumptions!$B$9"

            row_entries = [
                (cand["id"], None, F_FORMULA_BOLD),
                (cand["name_zh"], None, F_FORMULA),
                (sc_name, None, F_FORMULA_BOLD),
                (f_price, FMT_USD, F_FORMULA),
                (f_fx, FMT_DEC2, F_LINK),
                (f_landed, FMT_USD4, F_FORMULA),
                (f_netrev, FMT_USD4, F_FORMULA),
                (f_var, FMT_USD4, F_FORMULA),
                (f"=G{r}-H{r}", FMT_USD4, F_FORMULA_BOLD),
                (f"=IF(G{r}>0,I{r}/G{r},0)", FMT_PCT, F_FORMULA_BOLD),
                (f"=Assumptions!{ucol}{ar}", FMT_INT, F_LINK),
                (f"=K{r}*G{r}", FMT_USD, F_FORMULA),
                (f"=K{r}*I{r}", FMT_USD, F_FORMULA),
                (f"=M{r}-Assumptions!$B$15", FMT_USD, F_FORMULA_BOLD),
                (f"=IF(I{r}>0,ROUNDUP(Assumptions!$B$15/I{r},0),\"不可达\")", FMT_INT, F_FORMULA),
            ]
            for c_i, (val, nf, ft) in enumerate(row_entries, start=1):
                c = ws_sc.cell(r, c_i, val)
                c.font = ft
                if nf:
                    c.number_format = nf
                c.border = BORDER_CELL
                if sc_name == "Base":
                    c.fill = FILL_LIGHT
            row_cursor += 1
    ws_sc.conditional_formatting.add("I5:I19", CellIsRule(operator="lessThanOrEqual", formula=["0"], fill=FILL_FAIL, font=F_ALERT))
    ws_sc.conditional_formatting.add("N5:N19", CellIsRule(operator="lessThanOrEqual", formula=["0"], fill=FILL_FAIL, font=F_ALERT))
    _auto_fit_columns(ws_sc, 12, 30)

    # =========================================================================
    # 7. Sensitivity (Two 5x5 Live Formula 2D Grids for #1 Candidate C3)
    # =========================================================================
    ws_se = wb.create_sheet("Sensitivity")
    _style_banner(ws_se, "二维参数敏感性分析 (2D Sensitivity Analysis - #1 Candidate C3 Base)", "展示第一阶段排名第 1 候选 C3（模块化抽屉收纳盒6件嵌套装）在售价×采购成本与汇率×TACOS下的单件边际贡献(USD)", 8)

    # Grid A: Price (rows 6..10) x COGS CNY (cols B..F) for C3 (Assumptions row 24)
    ws_se.cell(4, 1, "表一：售价 (USD, 行) × 采购成本 (CNY, 列) → C3 单件边际贡献 (USD)").font = F_SEC
    _style_header_row(ws_se, 5, ["售价 \\ 采购CNY", "¥21.00", "¥24.00", "¥27.00 (基准)", "¥30.00", "¥33.00"])
    cogs_grid = [21.0, 24.0, 27.0, 30.0, 33.0]
    price_grid = [25.99, 27.99, 29.99, 31.99, 33.99]
    for idx_c, cv in enumerate(cogs_grid, start=2):
        hc = ws_se.cell(5, idx_c, cv)
        hc.number_format = FMT_CNY
        hc.font = F_HDR
        hc.fill = FILL_SLATE
        hc.alignment = Alignment(horizontal="center")

    for r_off, pv in enumerate(price_grid):
        r = 6 + r_off
        ws_se.row_dimensions[r].height = 22
        rc = ws_se.cell(r, 1, pv)
        rc.number_format = FMT_USD
        rc.font = F_INPUT
        rc.fill = FILL_INPUT
        rc.border = BORDER_CELL
        for c_off in range(len(cogs_grid)):
            col_let = get_column_letter(2 + c_off)
            # C3 is Assumptions row 24
            landed_expr = f"(({col_let}$5+Assumptions!$E$24)/Assumptions!$B$6*(1+Assumptions!$G$24)+Assumptions!$F$24)"
            netrev_expr = f"($A{r}*(1-Assumptions!$K$24))"
            ref_g = f"MAX($A{r}*Assumptions!$B$10,Assumptions!$B$11)"
            ref_e = f"({ref_g}*(1-Assumptions!$K$24)+MIN({ref_g}*0.2,5)*Assumptions!$K$24)"
            var_e = (
                f"{landed_expr}*(1-Assumptions!$K$24)+{ref_e}+Assumptions!$H$24*(1+Assumptions!$B$12)"
                f"+Assumptions!$I$24+$A{r}*Assumptions!$J$24"
                f"+Assumptions!$K$24*((1-Assumptions!$L$24)*{landed_expr}+Assumptions!$M$24)"
                f"+{netrev_expr}*Assumptions!$B$9"
            )
            c = ws_se.cell(r, 2 + c_off, f"={netrev_expr}-({var_e})")
            c.number_format = FMT_USD
            c.font = F_FORMULA_BOLD if (pv == 29.99 and cogs_grid[c_off] == 27.0) else F_FORMULA
            c.border = BORDER_CELL

    # Grid B: FX (rows 15..19) x TACOS (cols B..F) for C3 (Assumptions row 24)
    ws_se.cell(13, 1, "表二：汇率 FX (CNY/USD, 行) × 广告费率 TACOS (列) → C3 单件边际贡献 (USD)").font = F_SEC
    ws_se.cell(14, 1, "汇率 \\ TACOS").font = F_HDR
    ws_se.cell(14, 1).fill = FILL_SLATE
    ws_se.cell(14, 1).alignment = Alignment(horizontal="center")
    ws_se.cell(14, 1).border = BORDER_CELL
    tacos_grid = [0.10, 0.12, 0.14, 0.18, 0.22]
    fx_grid = [6.20, 6.45, 6.66, 6.90, 7.20]
    for idx_c, tv in enumerate(tacos_grid, start=2):
        hc = ws_se.cell(14, idx_c, tv)
        hc.number_format = FMT_PCT
        hc.font = F_HDR
        hc.fill = FILL_SLATE
        hc.alignment = Alignment(horizontal="center")
        hc.border = BORDER_CELL

    for r_off, fxv in enumerate(fx_grid):
        r = 15 + r_off
        ws_se.row_dimensions[r].height = 22
        rc = ws_se.cell(r, 1, fxv)
        rc.number_format = FMT_DEC2
        rc.font = F_INPUT
        rc.fill = FILL_INPUT
        rc.border = BORDER_CELL
        for c_off in range(len(tacos_grid)):
            col_let = get_column_letter(2 + c_off)
            landed_expr = f"((Assumptions!$D$24+Assumptions!$E$24)/$A{r}*(1+Assumptions!$G$24)+Assumptions!$F$24)"
            netrev_expr = f"(Assumptions!$C$24*(1-Assumptions!$K$24))"
            ref_g = f"MAX(Assumptions!$C$24*Assumptions!$B$10,Assumptions!$B$11)"
            ref_e = f"({ref_g}*(1-Assumptions!$K$24)+MIN({ref_g}*0.2,5)*Assumptions!$K$24)"
            var_e = (
                f"{landed_expr}*(1-Assumptions!$K$24)+{ref_e}+Assumptions!$H$24*(1+Assumptions!$B$12)"
                f"+Assumptions!$I$24+Assumptions!$C$24*{col_let}$14"
                f"+Assumptions!$K$24*((1-Assumptions!$L$24)*{landed_expr}+Assumptions!$M$24)"
                f"+{netrev_expr}*Assumptions!$B$9"
            )
            c = ws_se.cell(r, 2 + c_off, f"={netrev_expr}-({var_e})")
            c.number_format = FMT_USD
            c.font = F_FORMULA_BOLD if (fxv == 6.66 and tacos_grid[c_off] == 0.14) else F_FORMULA
            c.border = BORDER_CELL

    for rng_str in ("B6:F10", "B15:F19"):
        ws_se.conditional_formatting.add(rng_str, CellIsRule(operator="greaterThanOrEqual", formula=["4"], fill=FILL_PASS))
        ws_se.conditional_formatting.add(rng_str, CellIsRule(operator="between", formula=["0", "3.9999"], fill=FILL_ACCENT))
        ws_se.conditional_formatting.add(rng_str, CellIsRule(operator="lessThan", formula=["0"], fill=FILL_FAIL, font=F_ALERT))
    _auto_fit_columns(ws_se, 16, 28)

    # =========================================================================
    # 8. WorkingCapital (Summary + Full 13-Week Cash Flow Tables for C1..C5)
    # =========================================================================
    ws_wc = wb.create_sheet("WorkingCapital")
    _style_banner(ws_wc, "试销期 13 周营运资金与现金峰值模型 (13-Week Working Capital Schedule)", "模拟 MOQ 首单（第1周30%定金、第4周70%尾款与头程）、第8周上架开售、14天回款账期（第10周首笔回款）及第11周补货定金", 9)

    ws_wc.cell(4, 1, "一、5 个候选试销期资金峰值汇总（基准情景，预算红线 = $12,000）").font = F_SEC
    _style_header_row(ws_wc, 5, ["候选ID", "候选方向", "首单MOQ(件)", "到岸总投入(USD)", "第13周期末现金(USD)", "最大累积净缺口(负)", "营运资金峰值需求(USD)", "预算红线核查", "回本趋势备注"])

    # Detailed 13-week tables start at Row 14, each candidate takes 16 rows (title + header + 13 weeks + blank)
    # Block start rows: i=0 -> header 15, data 16..28; i=1 -> data 32..44; i=2 -> data 48..60; i=3 -> data 64..76; i=4 -> data 80..92
    for i, cand in enumerate(cands):
        sr = 6 + i
        ar = 22 + i
        ue_col = get_column_letter(2 + i)
        blk_title_row = 13 + i * 16
        blk_hdr_row = blk_title_row + 1
        d_start = blk_hdr_row + 1
        d_end = d_start + 12

        # Summary row (Rows 6..10)
        ws_wc.row_dimensions[sr].height = 21
        sum_vals = [
            (cand["id"], None, F_FORMULA_BOLD),
            (cand["name_zh"], None, F_FORMULA),
            (f"=Assumptions!N{ar}", FMT_INT, F_LINK),
            (f"=C{sr}*UnitEconomics!{ue_col}11", FMT_USD, F_LINK),
            (f"=H{d_end}", FMT_USD, F_FORMULA),
            (f"=MIN(H{d_start}:H{d_end})", FMT_USD, F_FORMULA),
            (f"=-F{sr}", FMT_USD, F_FORMULA_BOLD),
            (f"=IF(G{sr}<=Assumptions!$B$16,\"PASS\",\"EXCEED\")", None, F_FORMULA_BOLD),
            ("资金峰值出现在第9周（回款启动前）", None, F_NOTE),
        ]
        for ci, (val, nf, ft) in enumerate(sum_vals, start=1):
            c = ws_wc.cell(sr, ci, val)
            c.font = ft
            if nf:
                c.number_format = nf
            c.border = BORDER_CELL

        # Detailed 13-week block for candidate i
        ws_wc.cell(blk_title_row, 1, f"明细表 {cand['id']}：{cand['name_zh']} — 13 周现金流预测").font = F_SEC
        _style_header_row(ws_wc, blk_hdr_row, ["周次", "状态阶段", "周销量(件)", "亚马逊净回款(USD)", "采购头程支出(USD)", "固定运营支出(USD)", "当周净现金流(USD)", "累积现金余额(USD)", "说明"])
        for w in range(1, 14):
            wr = d_start + w - 1
            ws_wc.row_dimensions[wr].height = 19
            stage_txt = "生产备货" if w <= 3 else ("海运与FBA上架" if w <= 7 else ("开售(账期等待)" if w <= 9 else "正常回款"))
            u_sold_f = f"=IF(A{wr}>=8,UnitEconomics!{ue_col}$25/4.3333,0)"
            # Net payout per unit = ExpectedNetRev - (ExpRef + FBA + Storage + Ad + RetCost + FXFee)
            net_payout_u = f"(UnitEconomics!{ue_col}$13-SUM(UnitEconomics!{ue_col}$15:{ue_col}$20))"
            cash_in_f = f"=IF(A{wr}>=10,(UnitEconomics!{ue_col}$25/4.3333)*{net_payout_u},0)"
            inv_out_f = (
                f"=IF(A{wr}=1,$D${sr}*Assumptions!$B$18,"
                f"IF(A{wr}=4,$D${sr}*(1-Assumptions!$B$18),"
                f"IF(A{wr}=11,$D${sr}*0.5*Assumptions!$B$18,0)))"
            )
            fixed_out_f = f"=Assumptions!$B$15/4.3333"
            net_cf_f = f"=D{wr}-E{wr}-F{wr}"
            cum_f = f"=G{wr}" if w == 1 else f"=H{wr-1}+G{wr}"
            note_w = "首单30%定金" if w == 1 else ("70%尾款+头程关税" if w == 4 else ("FBA上架开售" if w == 8 else ("首笔14天回款到账" if w == 10 else ("补货Batch2定金" if w == 11 else ""))))

            w_vals = [
                (w, FMT_INT, F_FORMULA),
                (stage_txt, None, F_NOTE),
                (u_sold_f, FMT_DEC2, F_FORMULA),
                (cash_in_f, FMT_USD, F_FORMULA),
                (inv_out_f, FMT_USD, F_FORMULA),
                (fixed_out_f, FMT_USD, F_FORMULA),
                (net_cf_f, FMT_USD, F_FORMULA),
                (cum_f, FMT_USD, F_FORMULA_BOLD),
                (note_w, None, F_NOTE),
            ]
            for ci, (val, nf, ft) in enumerate(w_vals, start=1):
                c = ws_wc.cell(wr, ci, val)
                c.font = ft
                if nf:
                    c.number_format = nf
                c.border = BORDER_CELL
    ws_wc.conditional_formatting.add("H6:H10", CellIsRule(operator="equal", formula=['"PASS"'], fill=FILL_PASS))
    ws_wc.conditional_formatting.add("H6:H10", CellIsRule(operator="equal", formula=['"EXCEED"'], fill=FILL_FAIL, font=F_ALERT))
    _auto_fit_columns(ws_wc, 13, 30)

    # =========================================================================
    # 9. Decision (Executive Summary Linked Across All Sheets)
    # =========================================================================
    ws_d = wb.create_sheet("Decision")
    _style_banner(ws_d, "小批量试销综合决策矩阵 (Executive Product Selection Decision)", "结合历史需求初筛、基准与悲观情景财务表现、资金红线与当前证据缺口给出分级行动建议", 12)
    d_hdrs = [
        "候选ID", "候选方向名称", "历史排名", "历史加权分", "基准贡献率",
        "基准月经营利润", "悲观月经营利润", "资金峰值(USD)", "硬门槛综合",
        "当前市场/评论状态", "建议决策状态", "核心理由与试销前必核项"
    ]
    _style_header_row(ws_d, 4, d_hdrs)
    rationales = {
        "C1": "历史规模与买家覆盖居前，布艺可折叠特性使头程抛重可控、资金占用低于预算红线；优先进入样品报价与竞品快照核验。",
        "C2": "小轻件 FBA 与头程成本优势突出、资金峰值最低、贡献率健康；需重点核验当前 Amazon 搜索首页低价竞争与承重差评痛点。",
        "C3": "历史需求规模最大且客单价理想，但塑料盒抛重推高头程与 FBA 费用，须通过可叠放嵌套结构压缩外箱体积后再核验。",
        "C4": "历史稳定度佳但单件较重（2–3 lb）、广告与履约占比高，悲观情景抗压较弱；建议暂作观察备选。",
        "C5": "虽客单价最高，但大件运费高、退货破损损耗偏高且涉及食品接触（FDA 21 CFR）额外合规要求，暂缓作为首批次试销。",
    }
    for i, cand in enumerate(cands):
        r = 5 + i
        cr = 14 + i  # Candidates row
        ue_col = get_column_letter(2 + i)
        sc_pess_row = 5 + i * 3 + 2  # Pessimistic row on Scenarios
        wc_row = 6 + i
        ws_d.row_dimensions[r].height = 38
        d_vals = [
            (cand["id"], None, F_FORMULA_BOLD),
            (cand["name_zh"], None, F_FORMULA),
            (f"=Candidates!M{cr}", FMT_INT, F_LINK),
            (f"=Candidates!L{cr}", FMT_DEC2, F_LINK),
            (f"=UnitEconomics!{ue_col}24", FMT_PCT, F_LINK),
            (f"=UnitEconomics!{ue_col}29", FMT_USD, F_LINK),
            (f"=Scenarios!N{sc_pess_row}", FMT_USD, F_LINK),
            (f"=WorkingCapital!G{wc_row}", FMT_USD, F_LINK),
            (f"=IF(AND(Candidates!N{cr}=\"PASS\",Candidates!O{cr}=\"PASS\"),\"PASS\",\"CHECK\")", None, F_FORMULA_BOLD),
            ("待现场核验 (PENDING)", None, F_ALERT),
            (f"=IF(AND(I{r}=\"PASS\",C{r}<=3),\"优先核验(备选试销)\",IF(I{r}=\"PASS\",\"次优观察\",\"暂缓/合规复核\"))", None, F_FORMULA_BOLD),
            (rationales[cand["id"]], None, F_NOTE),
        ]
        for ci, (val, nf, ft) in enumerate(d_vals, start=1):
            c = ws_d.cell(r, ci, val)
            c.font = ft
            if nf:
                c.number_format = nf
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center" if ci in (1, 3, 9, 10, 11) else "left")
            c.border = BORDER_CELL
    _auto_fit_columns(ws_d, 13, 38)
    ws_d.column_dimensions["L"].width = 44

    # =========================================================================
    # 10. Checks (Automated Formula Integrity & Reconciliation Audit)
    # =========================================================================
    ws_ck = wb.create_sheet("Checks")
    _style_banner(ws_ck, "模型公式完整性与勾稽校验表 (Automated Model Audit Checks)", "所有校验均由实时 Excel 公式自动执行，确保权重、汇兑、成本符号与跨表勾稽零误差", 5)
    _style_header_row(ws_ck, 4, ["校验项编号", "校验规则描述", "当前校验值", "允许阈值", "状态"])
    checks_rows = [
        ("CHK-01", "第一阶段选品权重合计 = 100%", "=Candidates!B10", "1.0000 (±0.0001)", "=IF(ABS(C5-1)<0.0001,\"PASS\",\"FAIL\")"),
        ("CHK-02", "汇率换算方向正确性（C1采购USD < 采购CNY）", "=Assumptions!D22-UnitEconomics!B7", "> 0", "=IF(C6>0,\"PASS\",\"FAIL\")"),
        ("CHK-03", "所有基准情景单件售价与到岸成本为正", "=MIN(UnitEconomics!B5:F5,UnitEconomics!B11:F11)", "> 0", "=IF(C7>0,\"PASS\",\"FAIL\")"),
        ("CHK-04", "UnitEconomics 与 Scenarios 基准单件贡献最大绝对偏差", "=MAX(ABS(UnitEconomics!B22-Scenarios!I6),ABS(UnitEconomics!C22-Scenarios!I9),ABS(UnitEconomics!D22-Scenarios!I12),ABS(UnitEconomics!E22-Scenarios!I15),ABS(UnitEconomics!F22-Scenarios!I18))", "<= 0.001", "=IF(C8<=0.001,\"PASS\",\"FAIL\")"),
        ("CHK-05", "UnitEconomics 与 Scenarios 基准月经营利润最大绝对偏差", "=MAX(ABS(UnitEconomics!B29-Scenarios!N6),ABS(UnitEconomics!C29-Scenarios!N9),ABS(UnitEconomics!D29-Scenarios!N12),ABS(UnitEconomics!E29-Scenarios!N15),ABS(UnitEconomics!F29-Scenarios!N18))", "<= 0.01", "=IF(C9<=0.01,\"PASS\",\"FAIL\")"),
        ("CHK-06", "敏感性表一中心格(D8)与C3基准单件贡献一致", "=ABS(Sensitivity!D8-UnitEconomics!D22)", "<= 0.001", "=IF(C10<=0.001,\"PASS\",\"FAIL\")"),
        ("CHK-07", "敏感性表二中心格(D17)与C3基准单件贡献一致", "=ABS(Sensitivity!D17-UnitEconomics!D22)", "<= 0.001", "=IF(C11<=0.001,\"PASS\",\"FAIL\")"),
        ("CHK-08", "13周营运资金峰值全部为正值（存在合理垫资周期）", "=MIN(WorkingCapital!G6:G10)", "> 0", "=IF(C12>0,\"PASS\",\"FAIL\")"),
        ("MASTER", "全工作簿综合校验结果", "=COUNTIF(E5:E12,\"FAIL\")", "0 FAIL", "=IF(C13=0,\"ALL PASS\",\"FAIL\")"),
    ]
    for idx, (cid, desc, fval, tol, fst) in enumerate(checks_rows, start=5):
        ws_ck.row_dimensions[idx].height = 22
        is_m = cid == "MASTER"
        for ci, v in enumerate([cid, desc, fval, tol, fst], start=1):
            c = ws_ck.cell(idx, ci, v)
            c.font = F_FORMULA_BOLD if (is_m or ci in (1, 5)) else F_FORMULA
            if is_m:
                c.fill = FILL_LIGHT
            c.border = BORDER_TOTAL if is_m else BORDER_CELL
            if ci == 3 and idx in (5, 8, 9, 10, 11):
                c.number_format = "0.0000"
            elif ci == 3:
                c.number_format = FMT_DEC2
            if ci in (1, 4, 5):
                c.alignment = Alignment(horizontal="center")
    ws_ck.conditional_formatting.add("E5:E13", CellIsRule(operator="equal", formula=['"PASS"'], fill=FILL_PASS))
    ws_ck.conditional_formatting.add("E5:E13", CellIsRule(operator="equal", formula=['"ALL PASS"'], fill=FILL_PASS))
    ws_ck.conditional_formatting.add("E5:E13", CellIsRule(operator="equal", formula=['"FAIL"'], fill=FILL_FAIL, font=F_ALERT))
    _auto_fit_columns(ws_ck, 14, 48)

    # Set workbook calculation property so Excel recalculates on open
    wb.calculation.calcMode = "auto"
    wb.calculation.fullCalcOnLoad = True
    wb.save(out_path)

    # Count formulas
    formula_cnt = 0
    for s in wb.worksheets:
        for row in s.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    formula_cnt += 1

    write_run_manifest(
        cfg,
        stage="p5_excel_build",
        status="PASS",
        started_at=started,
        metrics={"sheets": len(wb.sheetnames), "formula_count": formula_cnt},
        outputs=["models/Amazon_US_Product_Selection_Model.xlsx"],
    )
    return out_path
