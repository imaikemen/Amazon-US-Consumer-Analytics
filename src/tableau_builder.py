"""Build McKinsey-style Large-Font Tableau Public 2025.1 Packaged Workbook (.twbx) with native .hyper extracts."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import socket
import struct
import subprocess
import time
from typing import Any
from xml.sax.saxutils import escape
import zipfile

import pandas as pd

from src.config import resolve_path, write_run_manifest


# Official McKinsey Color Palette
MCK_INK = "#051c2c"
MCK_BLUE = "#153ded"
MCK_CYAN = "#00a8ed"
MCK_SKY = "#3abcf0"
MCK_NAVY = "#2d4f9f"
MCK_SLATE = "#6395a5"
MCK_ORANGE = "#ee884c"
MCK_GRAY = "#94a3b8"


def _find_hyperd() -> Path | None:
    candidates = [
        Path(r"E:\tableau\bin\hyper\hyperd.exe"),
        Path(r"C:\Program Files\Tableau\Tableau Public 2025.1\bin\hyper\hyperd.exe"),
        Path(r"C:\Program Files\Tableau\Tableau 2025.1\bin\hyper\hyperd.exe"),
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def _pg_read_until_ready(sock: socket.socket) -> list[tuple[str, bytes]]:
    msgs: list[tuple[str, bytes]] = []
    while True:
        hdr = b""
        while len(hdr) < 5:
            chunk = sock.recv(5 - len(hdr))
            if not chunk:
                raise RuntimeError("Unexpected EOF from local hyperd")
            hdr += chunk
        mtype = chr(hdr[0])
        mlen = struct.unpack("!I", hdr[1:5])[0] - 4
        payload = b""
        while len(payload) < mlen:
            chunk = sock.recv(mlen - len(payload))
            if not chunk:
                raise RuntimeError("Unexpected EOF reading hyperd payload")
            payload += chunk
        msgs.append((mtype, payload))
        if mtype == "E":
            raise RuntimeError("Hyper SQL Error: " + payload.decode("utf-8", errors="replace"))
        if mtype == "Z":
            break
    return msgs


def _pg_startup(sock: socket.socket, user: str = "tableau_internal_user", database: str = "") -> None:
    params = f"user\x00{user}\x00"
    if database:
        params += f"database\x00{database}\x00"
    params += "\x00"
    body = struct.pack("!I", 196608) + params.encode("utf-8")
    sock.sendall(struct.pack("!I", len(body) + 4) + body)
    _pg_read_until_ready(sock)


def _pg_query(sock: socket.socket, sql: str) -> list[tuple[str, bytes]]:
    data = sql.encode("utf-8") + b"\x00"
    sock.sendall(b"Q" + struct.pack("!I", len(data) + 4) + data)
    return _pg_read_until_ready(sock)


def _sql_type_for_hyper(dt_t: str) -> str:
    return {
        "integer": "BIGINT",
        "real": "DOUBLE PRECISION",
        "boolean": "BOOLEAN",
        "date": "DATE",
        "string": "TEXT",
    }.get(dt_t, "TEXT")


def build_hyper_extracts(
    ds_specs: list[tuple[str, str, Path, dict[str, str] | None, dict[str, str] | None]],
    extracts_dir: Path,
) -> dict[str, Path]:
    """Compile all CSV tables into native Tableau 2025.1 .hyper files using local hyperd.exe."""
    hyperd = _find_hyperd()
    if hyperd is None:
        raise FileNotFoundError("Local hyperd.exe not found under E:\\tableau\\bin\\hyper\\hyperd.exe")

    extracts_dir.mkdir(parents=True, exist_ok=True)
    port = 17485
    proc = subprocess.Popen(
        [
            str(hyperd),
            "--skip-license",
            "--no-password",
            "--init-user=tableau_internal_user",
            f"--listen-connection=tab.tcp://127.0.0.1:{port}",
            "--log-config=file,json,all,hyperd,0",
            "--log-dir=",
            "run",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    time.sleep(1.0)
    out_map: dict[str, Path] = {}
    try:
        for ds_id, _cap, csv_path, _geo, _fmts in ds_specs:
            df = pd.read_csv(csv_path)
            cols = _infer_col_meta(df)
            hyper_path = extracts_dir / f"{csv_path.stem}.hyper"
            hyper_path.unlink(missing_ok=True)
            h_sql = str(hyper_path).replace("\\", "/")
            c_sql = str(csv_path).replace("\\", "/")

            with socket.create_connection(("127.0.0.1", port), timeout=15) as s:
                _pg_startup(s)
                _pg_query(s, f'CREATE DATABASE "{h_sql}"')

            col_ddl = ", ".join(f'"{c}" {_sql_type_for_hyper(dt_t)}' for c, dt_t, _, _ in cols)
            with socket.create_connection(("127.0.0.1", port), timeout=15) as s:
                _pg_startup(s, database=h_sql)
                _pg_query(s, 'CREATE SCHEMA "Extract"')
                _pg_query(s, f'CREATE TABLE "Extract"."Extract" ({col_ddl})')
                _pg_query(s, f"COPY \"Extract\".\"Extract\" FROM '{c_sql}' WITH (FORMAT csv, HEADER true, NULL '')")
                _pg_query(s, 'SELECT COUNT(*) FROM "Extract"."Extract"')
                # Send clean PostgreSQL Terminate message 'X' so Hyper commits & flushes WAL
                s.sendall(b"X" + struct.pack("!I", 4))
            out_map[ds_id] = hyper_path
        # Explicitly detach / wait briefly so Hyper flushes every .hyper database to disk cleanly
        time.sleep(0.8)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    return out_map


def install_mckinsey_preferences() -> Path:
    """Install McKinsey Corporate, Sequential & Diverging palettes into English & Chinese Tableau Repositories."""
    xml = """<?xml version='1.0'?>
<workbook>
  <preferences>
    <color-palette name="McKinsey Corporate" type="regular">
      <color>#051c2c</color>
      <color>#153ded</color>
      <color>#00a8ed</color>
      <color>#3abcf0</color>
      <color>#2d4f9f</color>
      <color>#6395a5</color>
      <color>#ee884c</color>
      <color>#94a3b8</color>
    </color-palette>
    <color-palette name="McKinsey Blue Sequential" type="ordered-sequential">
      <color>#e0f2fe</color>
      <color>#7dd3fc</color>
      <color>#00a8ed</color>
      <color>#153ded</color>
      <color>#051c2c</color>
    </color-palette>
    <color-palette name="McKinsey Diverging" type="ordered-diverging">
      <color>#ee884c</color>
      <color>#f8fafc</color>
      <color>#00a8ed</color>
      <color>#051c2c</color>
    </color-palette>
  </preferences>
</workbook>
"""
    last_tps = Path.home() / "Documents" / "我的 Tableau 存储库" / "Preferences.tps"
    for folder_name in ("My Tableau Repository", "我的 Tableau 存储库"):
        repo = Path.home() / "Documents" / folder_name
        repo.mkdir(parents=True, exist_ok=True)
        tps = repo / "Preferences.tps"
        tps.write_text(xml, encoding="utf-8")
        last_tps = tps
    return last_tps


def prepare_tableau_datasets(cfg: dict[str, Any]) -> Path:
    """Export 16 clean, privacy-safe Tableau-ready CSVs into dashboard/tableau/data/."""
    root = Path(cfg["_root"])
    ev = resolve_path(cfg, "evidence_dir")
    td = root / "dashboard" / "tableau" / "data"
    td.mkdir(parents=True, exist_ok=True)

    etl = json.loads((ev / "etl_summary.json").read_text(encoding="utf-8"))
    short_c = {
        "C1": "C1 可折叠收纳袋",
        "C2": "C2 不锈钢挂钩",
        "C3": "C3 抽屉收纳盒",
        "C4": "C4 防滑衣架",
        "C5": "C5 厨房密封罐",
    }

    # 1. KPI Summary
    pd.DataFrame(
        [
            {"KPI_Order": 1, "KPI_Name": "01. 样本总支出 (名义)", "KPI_Value": round(etl["valid_spend_usd"], 2), "KPI_Text": f"${etl['valid_spend_usd']/1e6:.2f}M", "KPI_Sub": "2018-2022 有效窗口"},
            {"KPI_Order": 2, "KPI_Name": "02. 有效购买记录行", "KPI_Value": int(etl["valid_lines"]), "KPI_Text": f"{int(etl['valid_lines']):,}", "KPI_Sub": "185万原表清洗后"},
            {"KPI_Order": 3, "KPI_Name": "03. 活跃买家规模", "KPI_Value": int(etl["active_buyers"]), "KPI_Text": f"{int(etl['active_buyers']):,} 人", "KPI_Sub": "平衡面板 3,962 人"},
            {"KPI_Order": 4, "KPI_Name": "04. 加权平均单价", "KPI_Value": round(etl["valid_spend_usd"] / etl["valid_units"], 2), "KPI_Text": f"${etl['valid_spend_usd']/etl['valid_units']:.2f}", "KPI_Sub": "总件数 1,971,309"},
            {"KPI_Order": 5, "KPI_Name": "05. 家居收纳渗透率", "KPI_Value": 68.3, "KPI_Text": "68.3%", "KPI_Sub": "3,433买家 / +150%"},
        ]
    ).to_csv(td / "t01_kpi_summary.csv", index=False, encoding="utf-8")

    # 2. Monthly Long (Nominal vs CPI Real)
    mon = pd.read_csv(ev / "mart_monthly_trend.csv")
    mon["Month_Date"] = mon["year_month"] + "-01"
    m_long = pd.concat(
        [
            mon[["Month_Date", "year_month", "year", "month", "covid_period", "active_buyers"]].assign(
                Series="1. 名义样本支出 (Nominal USD)", Spend_USD=mon["sample_spend_usd"].round(0)
            ),
            mon[["Month_Date", "year_month", "year", "month", "covid_period", "active_buyers"]].assign(
                Series="2. BLS CPI 实际支出 (2018 USD)", Spend_USD=mon["real_spend_2018_usd"].round(0)
            ),
        ],
        ignore_index=True,
    )
    m_long.to_csv(td / "t02_monthly_trend_long.csv", index=False, encoding="utf-8")

    # 3. Quarterly Stacked Area
    qm = pd.read_csv(ev / "mart_quarterly_macro_compare.csv")
    qm["Quarter_Date"] = qm["year"].astype(str) + "-" + ((qm["quarter"] - 1) * 3 + 1).astype(str).str.zfill(2) + "-01"
    q_long = pd.concat(
        [
            qm[["Quarter_Date", "year_quarter", "census_ecom_index_2018q1"]].assign(
                Buyer_Group="1. 5年平衡面板固定买家 (n=3,962)", Spend_USD=qm["balanced_spend_usd"].round(0)
            ),
            qm[["Quarter_Date", "year_quarter", "census_ecom_index_2018q1"]].assign(
                Buyer_Group="2. 非平衡面板增量买家 (n=1,064)",
                Spend_USD=(qm["sample_spend_usd"] - qm["balanced_spend_usd"]).round(0),
            ),
        ],
        ignore_index=True,
    )
    q_long.to_csv(td / "t03_quarterly_stacked.csv", index=False, encoding="utf-8")

    # 4. LMDI Growth Drivers
    lmdi = pd.read_csv(ev / "growth_decomposition.csv")
    l_rows = []
    for _, r in lmdi.iterrows():
        for col, lbl in [
            ("contrib_active_buyers_usd", "1. 买家数(U)"),
            ("contrib_lines_per_buyer_usd", "2. 频次(L/U)"),
            ("contrib_spend_per_line_usd", "3. 行均额(S/L)"),
        ]:
            val = float(r[col])
            l_rows.append(
                {
                    "Period": r["period"],
                    "Driver": lbl,
                    "Contribution_USD": round(val, 0),
                    "Direction": "正向拉动" if val >= 0 else "负向拖累",
                }
            )
    pd.DataFrame(l_rows).to_csv(td / "t04_lmdi_drivers.csv", index=False, encoding="utf-8")

    # 5. Seasonality Pre vs Post COVID
    sea = pd.read_csv(ev / "seasonality_pre_post_covid.csv")
    s_long = pd.concat(
        [
            sea[["month"]].assign(Era="1. 疫情前 Pre-COVID (2018-19)", Seasonality_Index=sea["pre_covid_index"].round(1)),
            sea[["month"]].assign(Era="2. 后疫情 Post-COVID (2021-22)", Seasonality_Index=sea["post_covid_index"].round(1)),
        ],
        ignore_index=True,
    )
    s_long["Month_Label"] = s_long["month"].astype(int).astype(str).str.zfill(2) + "月"
    s_long.to_csv(td / "t05_seasonality_long.csv", index=False, encoding="utf-8")

    # 6. US States Geographic Map & Top 15 Ranked Bar
    st = pd.read_csv(ev / "mart_state_summary.csv")
    st_geo = st[(st["state_code"] != "UNKNOWN") & (~st["census_region"].str.contains("Unknown", na=False))].copy()
    st_geo["Country"] = "United States"
    st_geo["Spend_Per_Buyer"] = (st_geo["sample_spend_usd"] / st_geo["active_buyers"]).round(0)
    st_geo["sample_spend_usd"] = st_geo["sample_spend_usd"].round(0)
    st_geo = st_geo.sort_values("sample_spend_usd", ascending=False).reset_index(drop=True)
    st_geo[
        [
            "Country",
            "state_code",
            "state_name",
            "census_region",
            "active_buyers",
            "sample_spend_usd",
            "Spend_Per_Buyer",
            "sample_buyer_share_pct",
            "us_adult_pop_share_pct",
        ]
    ].to_csv(td / "t06_us_states_geo.csv", index=False, encoding="utf-8")

    # Top 15 States subset (so horizontal bar is super clean & huge font!)
    st_top15 = st_geo.head(15).copy()
    st_top15["Rank_State"] = [f"{i+1:02d}. {r['state_name']} ({r['state_code']})" for i, (_, r) in enumerate(st_top15.iterrows())]
    st_top15[["Rank_State", "state_code", "census_region", "sample_spend_usd", "active_buyers", "Spend_Per_Buyer"]].to_csv(
        td / "t06b_top15_states.csv", index=False, encoding="utf-8"
    )

    # 7. RFM 2022
    rfm = pd.read_csv(ev / "mart_rfm_summary.csv")
    rfm["total_spend_usd"] = rfm["total_spend_usd"].round(0)
    rfm["spend_share_pct"] = rfm["spend_share_pct"].round(1)
    rfm["buyer_share_pct"] = rfm["buyer_share_pct"].round(1)
    rfm.to_csv(td / "t07_rfm_2022.csv", index=False, encoding="utf-8")

    # 8. Buyer Spend 2022 Histogram (re-binned into 16 wide $500 bins so X-axis labels are huge & crisp!)
    hb = pd.read_csv(ev / "hist_buyer_spend_2022.csv")
    hb["bin_500"] = (hb["bin_left"] // 500) * 500
    hb_wide = hb.groupby("bin_500", as_index=False)["buyer_count"].sum()
    hb_wide["Bin_Label"] = hb_wide["bin_500"].map(lambda x: ">$8k" if x >= 8000 else f"${int(x):,}")
    hb_wide["Bin_Order"] = [f"{i+1:02d}. {lbl}" for i, lbl in enumerate(hb_wide["Bin_Label"])]
    hb_wide.to_csv(td / "t08_hist_buyer_spend.csv", index=False, encoding="utf-8")

    # 9. Age x Income Heatmap
    hm = pd.read_csv(ev / "heatmap_age_income.csv")
    age_ord = {
        "18 - 24 years": "1. 18-24岁",
        "25 - 34 years": "2. 25-34岁",
        "35 - 44 years": "3. 35-44岁",
        "45 - 54 years": "4. 45-54岁",
        "55 - 64 years": "5. 55-64岁",
        "65 and older": "6. 65岁+",
    }
    inc_ord = {
        "Low (<$50k)": "1. 低收入 (<$50k)",
        "Mid ($50k-$99k)": "2. 中收入 ($50k-$99k)",
        "High ($100k+)": "3. 高收入 ($100k+)",
    }
    hm["Age_CN"] = hm["age_group"].map(age_ord)
    hm["Income_CN"] = hm["income_tier"].map(inc_ord)
    hm["mean_spend_5yr"] = hm["mean_spend_5yr"].round(0)
    hm.to_csv(td / "t09_heatmap_age_income.csv", index=False, encoding="utf-8")

    # 10. Cohort Retention Heatmap (First 10 cohorts × M+0..M+12 for huge readable cells)
    coh = pd.read_csv(ev / "mart_cohort_retention.csv")
    keep_c = sorted(coh["cohort_month"].unique())[:10]
    coh_sub = coh[coh["cohort_month"].isin(keep_c)].copy()
    coh_sub["Offset_Label"] = "M+" + coh_sub["month_offset"].astype(int).astype(str).str.zfill(2)
    coh_sub["retention_rate_pct"] = coh_sub["retention_rate_pct"].round(1)
    coh_sub.to_csv(td / "t10_cohort_heatmap.csv", index=False, encoding="utf-8")

    # 11. Top 10 Categories Bump Chart
    cat_rk = pd.read_csv(ev / "category_annual_ranks.csv")
    cat_rk["Category_Clean"] = cat_rk["clean_category"].str.replace("_", " ").str.title()
    cat_rk["Year_Str"] = cat_rk["year"].astype(int).astype(str)
    cat_rk.to_csv(td / "t11_category_bump_ranks.csv", index=False, encoding="utf-8")

    # 12. Candidate Screening Bubble Quadrant
    cand = pd.read_csv(ev / "candidate_screening.csv")
    cand["Stability_Index"] = (1.0 / cand["monthly_spend_cv"]).round(2)
    cand["Candidate_Short"] = cand["candidate_id"].map(short_c)
    cand["growth_2122_vs_1819_pct"] = cand["growth_2122_vs_1819_pct"].round(1)
    cand["sample_spend_usd"] = cand["sample_spend_usd"].round(0)
    cand.to_csv(td / "t12_candidates_bubble.csv", index=False, encoding="utf-8")

    # 13. Economics 3 Scenarios
    sc = pd.read_csv(ev / "economics_scenarios.csv")
    sc["Candidate_Short"] = sc["candidate_id"].map(short_c)
    sc["Contribution_Margin_100"] = (sc["contribution_margin_pct"] * 100.0).round(1)
    sc["monthly_operating_profit_usd"] = sc["monthly_operating_profit_usd"].round(0)
    sc["Scenario_CN"] = sc["scenario"].map({"Optimistic": "1. 乐观", "Base": "2. 基准", "Pessimistic": "3. 悲观"})
    sc.to_csv(td / "t13_economics_scenarios.csv", index=False, encoding="utf-8")

    # 14. 13-Week Working Capital
    cf = pd.read_csv(ev / "economics_cashflow_13w.csv")
    cf["Candidate_Short"] = cf["candidate_id"].map(short_c)
    cf["Week_Label"] = "W" + cf["week"].astype(int).astype(str).str.zfill(2)
    cf["cumulative_cash_usd"] = cf["cumulative_cash_usd"].round(0)
    cf.to_csv(td / "t14_cashflow_13w.csv", index=False, encoding="utf-8")

    # 15. C3 2D Sensitivity Price x COGS CNY
    se = pd.read_csv(ev / "economics_sensitivity.csv")
    se_a = se[se["grid"] == "Price_x_COGS_CNY"].copy()
    se_a["Price_Label"] = "$" + se_a["row_param"].map(lambda x: f"{x:.2f}")
    se_a["COGS_Label"] = "¥" + se_a["col_param"].astype(int).astype(str)
    se_a["unit_contribution_usd"] = se_a["unit_contribution_usd"].round(2)
    se_a.to_csv(td / "t15_sensitivity_price_cogs.csv", index=False, encoding="utf-8")

    # 16. Executive Decision Matrix Cross-Tab (Long format for clean Tableau scorecard table!)
    base_sc = sc[sc["scenario"] == "Base"].set_index("candidate_id")
    pess_sc = sc[sc["scenario"] == "Pessimistic"].set_index("candidate_id")
    peaks = cf.groupby("candidate_id")["cumulative_cash_usd"].min().abs()
    cand_idx = cand.set_index("candidate_id")
    dec_map = {"C3": "首推测款 GO", "C1": "次推测款 GO", "C2": "备选测款 GO", "C4": "抛重淘汰 NO", "C5": "抛重淘汰 NO"}
    m_rows = []
    for cid in ["C3", "C1", "C2", "C4", "C5"]:
        cname = short_c[cid]
        b = base_sc.loc[cid]
        p = pess_sc.loc[cid]
        c_row = cand_idx.loc[cid]
        metrics = [
            ("1. 历史支出规模", f"${c_row['sample_spend_usd']:,.0f}", float(c_row["sample_spend_usd"])),
            ("2. 21-22增速", f"+{c_row['growth_2122_vs_1819_pct']:.0f}%", float(c_row["growth_2122_vs_1819_pct"])),
            ("3. 建议套装售价", f"${b['price_usd']:.2f}", float(b["price_usd"])),
            ("4. 基准单件贡献", f"${b['unit_contribution_usd']:.2f} ({b['Contribution_Margin_100']:.1f}%)", float(b["Contribution_Margin_100"])),
            ("5. 基准月经营利润", f"${b['monthly_operating_profit_usd']:,.0f}", float(b["monthly_operating_profit_usd"])),
            ("6. 悲观月经营利润", f"${p['monthly_operating_profit_usd']:,.0f}", float(p["monthly_operating_profit_usd"])),
            ("7. 13周峰值资金", f"${peaks.loc[cid]:,.0f}", float(peaks.loc[cid])),
            ("8. 选品决策结论", dec_map[cid], 100.0 if "GO" in dec_map[cid] else -100.0),
        ]
        for k_lbl, disp, num_v in metrics:
            m_rows.append(
                {
                    "Candidate_Rank": f"{['C3','C1','C2','C4','C5'].index(cid)+1}. {cname}",
                    "Metric_Name": k_lbl,
                    "Display_Text": disp,
                    "Pass_Flag": "达标 GO" if "GO" in dec_map[cid] else "淘汰 NO-GO",
                    "Sort_Value": num_v,
                }
            )
    pd.DataFrame(m_rows).to_csv(td / "t16_decision_scorecard.csv", index=False, encoding="utf-8")

    return td


def _infer_col_meta(df: pd.DataFrame) -> list[tuple[str, str, str, str]]:
    """Return list of (col_name, datatype, role, type) for Tableau XML & Hyper DDL."""
    out = []
    for col in df.columns:
        s = df[col]
        if col in ("Month_Date", "Quarter_Date"):
            out.append((col, "date", "dimension", "ordinal"))
        elif pd.api.types.is_integer_dtype(s):
            if col in ("year", "month", "week", "KPI_Order", "month_offset", "bin_500"):
                out.append((col, "integer", "dimension", "ordinal"))
            else:
                out.append((col, "integer", "measure", "quantitative"))
        elif pd.api.types.is_float_dtype(s):
            out.append((col, "real", "measure", "quantitative"))
        elif pd.api.types.is_bool_dtype(s):
            out.append((col, "boolean", "dimension", "nominal"))
        else:
            out.append((col, "string", "dimension", "nominal"))
    return out


def _ds_hyper_xml(
    ds_id: str,
    caption: str,
    csv_path: Path,
    hyper_rel_path: str,
    geo_cols: dict[str, str] | None = None,
    num_fmts: dict[str, str] | None = None,
) -> str:
    df = pd.read_csv(csv_path)
    cols = _infer_col_meta(df)
    geo_cols = geo_cols or {}
    num_fmts = num_fmts or {}

    col_defs = []
    for col, dt_t, role, qtype in cols:
        sem = f" semantic-role='{geo_cols[col]}'" if col in geo_cols else ""
        fmt = f" default-format='{escape(num_fmts[col])}'" if col in num_fmts else ""
        col_defs.append(
            f"      <column datatype='{dt_t}'{fmt} name='[{escape(col)}]' role='{role}'{sem} type='{qtype}' />"
        )

    return f"""    <datasource caption='{escape(caption)}' inline='true' name='{escape(ds_id)}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='{escape(csv_path.stem)}' name='hyper.{escape(ds_id)}'>
            <connection authentication='auth-none' class='hyper' dbname='{escape(hyper_rel_path)}' default-settings='yes' schema='Extract' sslmode='' tablename='Extract' username='tableau_internal_user' />
          </named-connection>
        </named-connections>
        <relation connection='hyper.{escape(ds_id)}' name='Extract' table='[Extract].[Extract]' type='table' />
      </connection>
      <aliases enabled='yes' />
{chr(10).join(col_defs)}
      <layout dim-ordering='alphabetic' dim-percentage='0.5' measure-ordering='alphabetic' measure-percentage='0.4' show-structure='true' />
    </datasource>"""


def _col_inst(col: str, dt_t: str, role: str, qtype: str, deriv: str = "None", agg_prefix: str = "none") -> str:
    inst_name = f"[{agg_prefix}:{col}:{'qk' if qtype == 'quantitative' else 'nk'}]"
    return f"            <column-instance column='[{escape(col)}]' derivation='{deriv}' name='{escape(inst_name)}' pivot='key' type='{qtype}' />"


def _ws_xml(
    name: str,
    title_zh: str,
    subtitle_zh: str,
    ds_id: str,
    ds_caption: str,
    dep_cols: list[tuple[str, str, str, str]],
    col_insts: list[str],
    mark_class: str,
    rows_expr: str,
    cols_expr: str,
    encodings_xml: str = "",
    style_extra_xml: str = "",
    axis_opts_xml: str = "",
    mark_labels_show: bool = True,
    base_font_size: int = 12,
    extra_pane_style: str = "",
) -> str:
    cols_xml = "\n".join(
        f"            <column datatype='{dt_t}' name='[{escape(c)}]' role='{role}' type='{qt}' />"
        for c, dt_t, role, qt in dep_cols
    )
    insts_xml = "\n".join(col_insts)
    lbl_val = "true" if mark_labels_show else "false"
    return f"""    <worksheet name='{escape(name)}'>
      <layout-options>
        <title>
          <formatted-text>
            <run bold='true' fontcolor='{MCK_INK}' fontname='Microsoft YaHei' fontsize='15'>{escape(title_zh)}</run>
            <run>&#10;</run>
            <run fontcolor='#475569' fontname='Microsoft YaHei' fontsize='10'>{escape(subtitle_zh)}</run>
          </formatted-text>
        </title>
      </layout-options>
      <table>
        <view>
          <datasources>
            <datasource caption='{escape(ds_caption)}' name='{escape(ds_id)}' />
          </datasources>
          <datasource-dependencies datasource='{escape(ds_id)}'>
{cols_xml}
{insts_xml}
          </datasource-dependencies>
          <aggregation value='true' />
        </view>
        <style>
          <style-rule element='table'>
            <format attr='font-family' value='Microsoft YaHei' />
            <format attr='font-size' value='{base_font_size}' />
          </style-rule>
          <style-rule element='worksheet'>
            <format attr='font-family' value='Microsoft YaHei' />
            <format attr='font-size' value='{base_font_size}' />
          </style-rule>
          <style-rule element='header'>
            <format attr='font-family' value='Microsoft YaHei' />
            <format attr='font-size' value='{base_font_size}' />
            <format attr='font-weight' value='bold' />
            <format attr='color' value='{MCK_INK}' />
          </style-rule>
          <style-rule element='label'>
            <format attr='font-family' value='Microsoft YaHei' />
            <format attr='font-size' value='{base_font_size}' />
            <format attr='color' value='{MCK_INK}' />
          </style-rule>
          <style-rule element='cell'>
            <format attr='font-family' value='Microsoft YaHei' />
            <format attr='font-size' value='{base_font_size}' />
            <format attr='font-weight' value='bold' />
          </style-rule>
          <style-rule element='gridline'>
            <format attr='stroke-color' value='#e2e8f0' />
          </style-rule>
{axis_opts_xml}
{style_extra_xml}
        </style>
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='{mark_class}' />
            <encodings>
{encodings_xml}
            </encodings>
            <style>
              <style-rule element='mark'>
                <format attr='mark-labels-show' value='{lbl_val}' />
                <format attr='mark-labels-cull' value='true' />
              </style-rule>
{extra_pane_style}
            </style>
          </pane>
        </panes>
        <rows>{escape(rows_expr)}</rows>
        <cols>{escape(cols_expr)}</cols>
      </table>
    </worksheet>"""


def _dash_xml(name: str, title_zh: str, subtitle_zh: str, zones_xml: str, w: int = 1600, h: int = 960) -> str:
    return f"""    <dashboard name='{escape(name)}'>
      <style>
        <style-rule element='dash-title'>
          <format attr='font-family' value='Microsoft YaHei' />
          <format attr='font-size' value='20' />
          <format attr='font-weight' value='bold' />
          <format attr='color' value='{MCK_INK}' />
        </style-rule>
      </style>
      <size maxheight='{h}' maxwidth='{w}' minheight='{h}' minwidth='{w}' sizing-mode='fixed' />
      <zones>
        <zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
          <zone h='98000' id='2' param='vert' type-v2='layout-flow' w='98400' x='800' y='1000'>
            <zone fixed-size='82' h='8600' id='3' is-fixed='true' type-v2='text' w='98400' x='800' y='1000'>
              <formatted-text>
                <run bold='true' fontcolor='{MCK_INK}' fontname='Microsoft YaHei' fontsize='20'>{escape(title_zh)}</run>
                <run>&#10;</run>
                <run bold='true' fontcolor='{MCK_BLUE}' fontname='Microsoft YaHei' fontsize='11'>{escape(subtitle_zh)}</run>
              </formatted-text>
            </zone>
{zones_xml}
          </zone>
        </zone>
      </zones>
    </dashboard>"""


def build_tableau_workbook(cfg: dict[str, Any]) -> tuple[Path, Path]:
    started = dt.datetime.now(dt.timezone.utc)
    install_mckinsey_preferences()
    td = prepare_tableau_datasets(cfg)
    root = Path(cfg["_root"])
    tb_dir = root / "dashboard" / "tableau"
    ext_dir = tb_dir / "extracts"
    tb_dir.mkdir(parents=True, exist_ok=True)

    # Register all 17 CSV datasources + geo roles + clean financial number formats
    ds_specs: list[tuple[str, str, Path, dict[str, str] | None, dict[str, str] | None]] = [
        ("ds_kpi", "01_KPI总览", td / "t01_kpi_summary.csv", None, None),
        ("ds_mon", "02_月度名义vs实际趋势", td / "t02_monthly_trend_long.csv", None, {"Spend_USD": "$#,##0"}),
        ("ds_qtr", "03_季度堆叠面积", td / "t03_quarterly_stacked.csv", None, {"Spend_USD": "$#,##0"}),
        ("ds_lmdi", "04_LMDI增长拆解", td / "t04_lmdi_drivers.csv", None, {"Contribution_USD": "+$#,##0;-$#,##0;$0"}),
        ("ds_sea", "05_月度季节性对比", td / "t05_seasonality_long.csv", None, {"Seasonality_Index": "0.0"}),
        ("ds_geo", "06_全美各州地理分布", td / "t06_us_states_geo.csv", {"Country": "[Country].[Name]", "state_name": "[State].[Name]"}, {"sample_spend_usd": "$#,##0", "Spend_Per_Buyer": "$#,##0"}),
        ("ds_top15", "06B_Top15州消费排行", td / "t06b_top15_states.csv", None, {"sample_spend_usd": "$#,##0"}),
        ("ds_rfm", "07_RFM客群结构", td / "t07_rfm_2022.csv", None, {"total_spend_usd": "$#,##0", "spend_share_pct": '0.0"%"'}),
        ("ds_hist", "08_买家支出直方图", td / "t08_hist_buyer_spend.csv", None, {"buyer_count": "#,##0"}),
        ("ds_hm_ai", "09_年龄收入交叉热力图", td / "t09_heatmap_age_income.csv", None, {"mean_spend_5yr": "$#,##0"}),
        ("ds_coh", "10_Cohort留存热力图", td / "t10_cohort_heatmap.csv", None, {"retention_rate_pct": '0.0"%"'}),
        ("ds_bump", "11_Top10品类凹凸排名", td / "t11_category_bump_ranks.csv", None, {"annual_rank": '"#"0'}),
        ("ds_bub", "12_家居收纳候选气泡", td / "t12_candidates_bubble.csv", None, {"growth_2122_vs_1819_pct": '+0.0"%"', "sample_spend_usd": "$#,##0", "Stability_Index": "0.00"}),
        ("ds_scen", "13_三情景月经营利润", td / "t13_economics_scenarios.csv", None, {"monthly_operating_profit_usd": "$#,##0"}),
        ("ds_cf", "14_13周营运资金轨迹", td / "t14_cashflow_13w.csv", None, {"cumulative_cash_usd": "$#,##0"}),
        ("ds_sens", "15_C3二维敏感性矩阵", td / "t15_sensitivity_price_cogs.csv", None, {"unit_contribution_usd": "$#,##0.00"}),
        ("ds_score", "16_五候选综合财务评分表", td / "t16_decision_scorecard.csv", None, None),
    ]

    # Compile real Tableau 2025.1 .hyper extracts via local hyperd.exe!
    hyper_map = build_hyper_extracts(ds_specs, ext_dir)

    ds_xml_twbx = "\n".join(
        _ds_hyper_xml(did, cap, path, f"Data/Extracts/{hyper_map[did].name}", geo, fmts)
        for did, cap, path, geo, fmts in ds_specs
    )
    ds_xml_loose = "\n".join(
        _ds_hyper_xml(did, cap, path, f"extracts/{hyper_map[did].name}", geo, fmts)
        for did, cap, path, geo, fmts in ds_specs
    )

    # 17 Rich, Large-Font McKinsey Worksheets
    ws_list: list[str] = []

    # W01: KPI Banner Strip (20pt Bold!)
    ws_list.append(
        _ws_xml(
            "W01_核心KPI总览",
            "核心经营指标总览 (2018–2022 Open E-commerce 1.0)",
            "1,810,793 条有效购买记录 ｜ 5,026 名美国活跃买家 ｜ 名义美元口径",
            "ds_kpi", "01_KPI总览",
            [("KPI_Name", "string", "dimension", "nominal"), ("KPI_Text", "string", "dimension", "nominal"), ("KPI_Sub", "string", "dimension", "nominal")],
            [
                _col_inst("KPI_Name", "string", "dimension", "nominal"),
                _col_inst("KPI_Text", "string", "dimension", "nominal"),
                _col_inst("KPI_Sub", "string", "dimension", "nominal"),
            ],
            "Text",
            "",
            "[ds_kpi].[none:KPI_Name:nk]",
            encodings_xml="              <text column='[ds_kpi].[none:KPI_Text:nk]' />\n              <text column='[ds_kpi].[none:KPI_Sub:nk]' />",
            style_extra_xml=f"          <style-rule element='cell'>\n            <format attr='font-size' value='18' />\n            <format attr='color' value='{MCK_BLUE}' />\n          </style-rule>",
            base_font_size=13,
        )
    )

    # W02: Monthly Nominal vs CPI Real Dual Line
    ws_list.append(
        _ws_xml(
            "W02_月度名义vs实际趋势",
            "Exhibit 1｜2018–2022 月度支出：名义美元 vs BLS CPI 实际购买力",
            "2022 年名义仅降 3.5%，扣除通胀后实际购买力收缩 10.7%",
            "ds_mon", "02_月度名义vs实际趋势",
            [("year_month", "string", "dimension", "nominal"), ("Series", "string", "dimension", "nominal"), ("Spend_USD", "real", "measure", "quantitative")],
            [
                _col_inst("year_month", "string", "dimension", "nominal"),
                _col_inst("Series", "string", "dimension", "nominal"),
                _col_inst("Spend_USD", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Line",
            "[ds_mon].[sum:Spend_USD:qk]",
            "[ds_mon].[none:year_month:nk]",
            encodings_xml="              <color column='[ds_mon].[none:Series:nk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_mon].[none:Series:nk]' type='palette'>
              <map to='{MCK_INK}'><bucket>&quot;1. 名义样本支出 (Nominal USD)&quot;</bucket></map>
              <map to='{MCK_CYAN}'><bucket>&quot;2. BLS CPI 实际支出 (2018 USD)&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            mark_labels_show=False,
            base_font_size=11,
        )
    )

    # W03: Quarterly Stacked Area
    ws_list.append(
        _ws_xml(
            "W03_季度堆叠面积结构",
            "Exhibit 2｜季度支出堆叠面积（5 年平衡面板贡献超 90%）",
            "3,962 名五年固定活跃买家构成消费绝对底盘，排除样本漂移假增长",
            "ds_qtr", "03_季度堆叠面积",
            [("year_quarter", "string", "dimension", "nominal"), ("Buyer_Group", "string", "dimension", "nominal"), ("Spend_USD", "real", "measure", "quantitative")],
            [
                _col_inst("year_quarter", "string", "dimension", "nominal"),
                _col_inst("Buyer_Group", "string", "dimension", "nominal"),
                _col_inst("Spend_USD", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Area",
            "[ds_qtr].[sum:Spend_USD:qk]",
            "[ds_qtr].[none:year_quarter:nk]",
            encodings_xml="              <color column='[ds_qtr].[none:Buyer_Group:nk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_qtr].[none:Buyer_Group:nk]' type='palette'>
              <map to='{MCK_INK}'><bucket>&quot;1. 5年平衡面板固定买家 (n=3,962)&quot;</bucket></map>
              <map to='{MCK_CYAN}'><bucket>&quot;2. 非平衡面板增量买家 (n=1,064)&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            mark_labels_show=False,
            base_font_size=11,
        )
    )

    # W04: LMDI Growth Drivers Diverging Bar
    ws_list.append(
        _ws_xml(
            "W04_LMDI增长驱动拆解",
            "Exhibit 3｜年度增长 LMDI 精确拆解（2022 频次收缩拖累 -$629K）",
            "精确乘法恒等式 S = U × (L/U) × (S/L)，残差 = $0.00",
            "ds_lmdi", "04_LMDI增长拆解",
            [("Period", "string", "dimension", "nominal"), ("Driver", "string", "dimension", "nominal"), ("Direction", "string", "dimension", "nominal"), ("Contribution_USD", "real", "measure", "quantitative")],
            [
                _col_inst("Period", "string", "dimension", "nominal"),
                _col_inst("Driver", "string", "dimension", "nominal"),
                _col_inst("Direction", "string", "dimension", "nominal"),
                _col_inst("Contribution_USD", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Bar",
            "[ds_lmdi].[sum:Contribution_USD:qk]",
            "([ds_lmdi].[none:Period:nk] / [ds_lmdi].[none:Driver:nk])",
            encodings_xml="              <color column='[ds_lmdi].[none:Direction:nk]' />\n              <text column='[ds_lmdi].[sum:Contribution_USD:qk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_lmdi].[none:Direction:nk]' type='palette'>
              <map to='{MCK_BLUE}'><bucket>&quot;正向拉动&quot;</bucket></map>
              <map to='{MCK_ORANGE}'><bucket>&quot;负向拖累&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            base_font_size=11,
        )
    )

    # W05: Seasonality Pre vs Post COVID
    ws_list.append(
        _ws_xml(
            "W05_疫情前后季节性对比",
            "Exhibit 4｜月度季节性指数：疫情前 vs 后疫情（7月与Q4双峰）",
            "各年度月均标准化=100；1-2月淡季适合家居收纳新品冷启动测款",
            "ds_sea", "05_月度季节性对比",
            [("Month_Label", "string", "dimension", "nominal"), ("Era", "string", "dimension", "nominal"), ("Seasonality_Index", "real", "measure", "quantitative")],
            [
                _col_inst("Month_Label", "string", "dimension", "nominal"),
                _col_inst("Era", "string", "dimension", "nominal"),
                _col_inst("Seasonality_Index", "real", "measure", "quantitative", "Avg", "avg"),
            ],
            "Line",
            "[ds_sea].[avg:Seasonality_Index:qk]",
            "[ds_sea].[none:Month_Label:nk]",
            encodings_xml="              <color column='[ds_sea].[none:Era:nk]' />\n              <text column='[ds_sea].[avg:Seasonality_Index:qk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_sea].[none:Era:nk]' type='palette'>
              <map to='{MCK_SLATE}'><bucket>&quot;1. 疫情前 Pre-COVID (2018-19)&quot;</bucket></map>
              <map to='{MCK_BLUE}'><bucket>&quot;2. 后疫情 Post-COVID (2021-22)&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            base_font_size=12,
        )
    )

    # W06: US States Geographic Filled Map (Native Tableau Choropleth Map!)
    ws_list.append(
        _ws_xml(
            "W06_全美各州地理热力地图",
            "Exhibit 5A｜全美 50 州样本消费地理填色地图 (Choropleth Map)",
            "深蓝高消费带集中在加州 CA、德州 TX、佛州 FL 与纽约州 NY",
            "ds_geo", "06_全美各州地理分布",
            [
                ("Country", "string", "dimension", "nominal"),
                ("state_name", "string", "dimension", "nominal"),
                ("state_code", "string", "dimension", "nominal"),
                ("sample_spend_usd", "real", "measure", "quantitative"),
            ],
            [
                _col_inst("Country", "string", "dimension", "nominal"),
                _col_inst("state_name", "string", "dimension", "nominal"),
                _col_inst("state_code", "string", "dimension", "nominal"),
                _col_inst("sample_spend_usd", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Multipolygon",
            "[ds_geo].[avg:Latitude (generated):qk]",
            "[ds_geo].[avg:Longitude (generated):qk]",
            encodings_xml="              <lod column='[ds_geo].[none:Country:nk]' />\n              <lod column='[ds_geo].[none:state_name:nk]' />\n              <color column='[ds_geo].[sum:sample_spend_usd:qk]' />\n              <text column='[ds_geo].[none:state_code:nk]' />",
            style_extra_xml="          <style-rule element='mark'>\n            <encoding attr='color' field='[ds_geo].[sum:sample_spend_usd:qk]' palette='blue_10_0' type='interpolated' />\n          </style-rule>",
            base_font_size=11,
        )
    )

    # W07: Top 15 US States Ranked Horizontal Bar (Huge legible labels!)
    ws_list.append(
        _ws_xml(
            "W07_Top15州域消费排行",
            "Exhibit 5B｜全美 Top 15 州样本支出与四大 Census 区域对比",
            "颜色区分四大 Census 区域（CA/TX/FL/NY/PA 居前，贴合全美人口）",
            "ds_top15", "06B_Top15州消费排行",
            [("Rank_State", "string", "dimension", "nominal"), ("census_region", "string", "dimension", "nominal"), ("sample_spend_usd", "real", "measure", "quantitative")],
            [
                _col_inst("Rank_State", "string", "dimension", "nominal"),
                _col_inst("census_region", "string", "dimension", "nominal"),
                _col_inst("sample_spend_usd", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Bar",
            "[ds_top15].[none:Rank_State:nk]",
            "[ds_top15].[sum:sample_spend_usd:qk]",
            encodings_xml="              <color column='[ds_top15].[none:census_region:nk]' />\n              <text column='[ds_top15].[sum:sample_spend_usd:qk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_top15].[none:census_region:nk]' type='palette'>
              <map to='{MCK_INK}'><bucket>&quot;South&quot;</bucket></map>
              <map to='{MCK_BLUE}'><bucket>&quot;West&quot;</bucket></map>
              <map to='{MCK_CYAN}'><bucket>&quot;Northeast&quot;</bucket></map>
              <map to='{MCK_SLATE}'><bucket>&quot;Midwest&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            base_font_size=12,
        )
    )

    # W08: RFM 2022 Pie Chart
    ws_list.append(
        _ws_xml(
            "W08_RFM客群支出占比饼图",
            "Exhibit 6｜2022 RFM 客群支出贡献占比饼图",
            "仅占 20.5% 的 High-Value Core 买家贡献 46.5% 年度总支出",
            "ds_rfm", "07_RFM客群结构",
            [("rfm_segment", "string", "dimension", "nominal"), ("total_spend_usd", "real", "measure", "quantitative"), ("spend_share_pct", "real", "measure", "quantitative")],
            [
                _col_inst("rfm_segment", "string", "dimension", "nominal"),
                _col_inst("total_spend_usd", "real", "measure", "quantitative", "Sum", "sum"),
                _col_inst("spend_share_pct", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Pie",
            "",
            "",
            encodings_xml="              <color column='[ds_rfm].[none:rfm_segment:nk]' />\n              <wedge-size column='[ds_rfm].[sum:total_spend_usd:qk]' />\n              <text column='[ds_rfm].[none:rfm_segment:nk]' />\n              <text column='[ds_rfm].[sum:spend_share_pct:qk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_rfm].[none:rfm_segment:nk]' type='palette'>
              <map to='{MCK_INK}'><bucket>&quot;High-Value Core&quot;</bucket></map>
              <map to='{MCK_BLUE}'><bucket>&quot;High-Spend Cooling&quot;</bucket></map>
              <map to='{MCK_CYAN}'><bucket>&quot;Active Loyal&quot;</bucket></map>
              <map to='{MCK_SKY}'><bucket>&quot;Moderate Activity&quot;</bucket></map>
              <map to='{MCK_SLATE}'><bucket>&quot;Recent Light&quot;</bucket></map>
              <map to='#cbd5e1'><bucket>&quot;Low-Activity / Dormant-in-Sample&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            base_font_size=12,
        )
    )

    # W09: Buyer Annual Spend 2022 Histogram (Wide $500 bins for large clear text)
    ws_list.append(
        _ws_xml(
            "W09_买家年度支出直方图",
            "Exhibit 7｜2022 买家年度支出直方分布（中位 $1,344 vs 均值 $2,204）",
            "右偏长尾分布（$500 宽分箱，>$8,000 归入右尾）",
            "ds_hist", "08_买家支出直方图",
            [("Bin_Order", "string", "dimension", "nominal"), ("buyer_count", "integer", "measure", "quantitative")],
            [
                _col_inst("Bin_Order", "string", "dimension", "nominal"),
                _col_inst("buyer_count", "integer", "measure", "quantitative", "Sum", "sum"),
            ],
            "Bar",
            "[ds_hist].[sum:buyer_count:qk]",
            "[ds_hist].[none:Bin_Order:nk]",
            encodings_xml="              <text column='[ds_hist].[sum:buyer_count:qk]' />",
            style_extra_xml=f"          <style-rule element='mark'>\n            <format attr='mark-color' value='{MCK_CYAN}' />\n          </style-rule>",
            base_font_size=11,
        )
    )

    # W10: Age x Income Cross Heatmap
    ws_list.append(
        _ws_xml(
            "W10_年龄收入交叉热力图",
            "Exhibit 8A｜年龄 × 家庭收入 5 年人均支出热力矩阵（n≥30）",
            "35–54 岁高收入家庭人均 5 年支出超 $15,000，居全场峰值",
            "ds_hm_ai", "09_年龄收入交叉热力图",
            [("Age_CN", "string", "dimension", "nominal"), ("Income_CN", "string", "dimension", "nominal"), ("mean_spend_5yr", "real", "measure", "quantitative")],
            [
                _col_inst("Age_CN", "string", "dimension", "nominal"),
                _col_inst("Income_CN", "string", "dimension", "nominal"),
                _col_inst("mean_spend_5yr", "real", "measure", "quantitative", "Avg", "avg"),
            ],
            "Square",
            "[ds_hm_ai].[none:Age_CN:nk]",
            "[ds_hm_ai].[none:Income_CN:nk]",
            encodings_xml="              <color column='[ds_hm_ai].[avg:mean_spend_5yr:qk]' />\n              <text column='[ds_hm_ai].[avg:mean_spend_5yr:qk]' />",
            style_extra_xml="          <style-rule element='mark'>\n            <encoding attr='color' field='[ds_hm_ai].[avg:mean_spend_5yr:qk]' palette='blue_10_0' type='interpolated' />\n          </style-rule>",
            base_font_size=13,
        )
    )

    # W11: Cohort Retention Heatmap
    ws_list.append(
        _ws_xml(
            "W11_Cohort留存热力图",
            "Exhibit 8B｜首次观察月份 Cohort 留存热力矩阵（M+0 至 M+12）",
            "2018-01 首批大队列（n=2,632）M+12 样本内再次出现率稳居 79%",
            "ds_coh", "10_Cohort留存热力图",
            [("cohort_month", "string", "dimension", "nominal"), ("Offset_Label", "string", "dimension", "nominal"), ("retention_rate_pct", "real", "measure", "quantitative")],
            [
                _col_inst("cohort_month", "string", "dimension", "nominal"),
                _col_inst("Offset_Label", "string", "dimension", "nominal"),
                _col_inst("retention_rate_pct", "real", "measure", "quantitative", "Avg", "avg"),
            ],
            "Square",
            "[ds_coh].[none:cohort_month:nk]",
            "[ds_coh].[none:Offset_Label:nk]",
            encodings_xml="              <color column='[ds_coh].[avg:retention_rate_pct:qk]' />\n              <text column='[ds_coh].[avg:retention_rate_pct:qk]' />",
            style_extra_xml="          <style-rule element='mark'>\n            <encoding attr='color' field='[ds_coh].[avg:retention_rate_pct:qk]' palette='blue_teal_10_0' type='interpolated' />\n          </style-rule>",
            base_font_size=11,
        )
    )

    # W12: Top 10 Categories Bump Ranking Chart
    ws_list.append(
        _ws_xml(
            "W12_Top10品类凹凸排名图",
            "Exhibit 9｜Top 10 已知品类五年位次凹凸排名图 (2018–2022)",
            "纵轴排名由上至下（#1 在顶），居家与日常高频品类稳步领跑",
            "ds_bump", "11_Top10品类凹凸排名",
            [("Year_Str", "string", "dimension", "nominal"), ("Category_Clean", "string", "dimension", "nominal"), ("annual_rank", "integer", "measure", "quantitative")],
            [
                _col_inst("Year_Str", "string", "dimension", "nominal"),
                _col_inst("Category_Clean", "string", "dimension", "nominal"),
                _col_inst("annual_rank", "integer", "measure", "quantitative", "Avg", "avg"),
            ],
            "Line",
            "[ds_bump].[avg:annual_rank:qk]",
            "[ds_bump].[none:Year_Str:nk]",
            encodings_xml="              <color column='[ds_bump].[none:Category_Clean:nk]' />\n              <text column='[ds_bump].[none:Category_Clean:nk]' />",
            axis_opts_xml="          <style-rule element='axis'>\n            <encoding attr='space' class='0' field='[ds_bump].[avg:annual_rank:qk]' field-type='quantitative' reverse='true' scope='rows' type='space' />\n          </style-rule>",
            base_font_size=12,
        )
    )

    # W13: Home Storage Candidates Strategic Bubble Quadrant
    ws_list.append(
        _ws_xml(
            "W13_家居收纳候选气泡四象限",
            "Exhibit 10｜家居收纳 5 候选战略气泡图（稳定度 × 增速 × 规模）",
            "气泡大小=历史总支出：C3 抽屉收纳盒规模 ($102K) 与增速 (+190%) 双冠",
            "ds_bub", "12_家居收纳候选气泡",
            [
                ("Candidate_Short", "string", "dimension", "nominal"),
                ("Stability_Index", "real", "measure", "quantitative"),
                ("growth_2122_vs_1819_pct", "real", "measure", "quantitative"),
                ("sample_spend_usd", "real", "measure", "quantitative"),
            ],
            [
                _col_inst("Candidate_Short", "string", "dimension", "nominal"),
                _col_inst("Stability_Index", "real", "measure", "quantitative", "Avg", "avg"),
                _col_inst("growth_2122_vs_1819_pct", "real", "measure", "quantitative", "Avg", "avg"),
                _col_inst("sample_spend_usd", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Circle",
            "[ds_bub].[avg:growth_2122_vs_1819_pct:qk]",
            "[ds_bub].[avg:Stability_Index:qk]",
            encodings_xml="              <color column='[ds_bub].[none:Candidate_Short:nk]' />\n              <size column='[ds_bub].[sum:sample_spend_usd:qk]' />\n              <text column='[ds_bub].[none:Candidate_Short:nk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_bub].[none:Candidate_Short:nk]' type='palette'>
              <map to='{MCK_BLUE}'><bucket>&quot;C3 抽屉收纳盒&quot;</bucket></map>
              <map to='{MCK_CYAN}'><bucket>&quot;C1 可折叠收纳袋&quot;</bucket></map>
              <map to='{MCK_SKY}'><bucket>&quot;C2 不锈钢挂钩&quot;</bucket></map>
              <map to='{MCK_SLATE}'><bucket>&quot;C4 防滑衣架&quot;</bucket></map>
              <map to='{MCK_ORANGE}'><bucket>&quot;C5 厨房密封罐&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            base_font_size=12,
        )
    )

    # W14: 3-Scenario Monthly Operating Profit Bar
    ws_list.append(
        _ws_xml(
            "W14_三情景月经营利润对比",
            "Exhibit 11｜五候选乐观 / 基准 / 悲观三情景月度经营利润 (USD)",
            "P75 多件套装下 C3/C1/C2 悲观情景仍守盈亏平衡，C4/C5 受抛重压制亏损",
            "ds_scen", "13_三情景月经营利润",
            [("Candidate_Short", "string", "dimension", "nominal"), ("Scenario_CN", "string", "dimension", "nominal"), ("monthly_operating_profit_usd", "real", "measure", "quantitative")],
            [
                _col_inst("Candidate_Short", "string", "dimension", "nominal"),
                _col_inst("Scenario_CN", "string", "dimension", "nominal"),
                _col_inst("monthly_operating_profit_usd", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Bar",
            "[ds_scen].[sum:monthly_operating_profit_usd:qk]",
            "([ds_scen].[none:Candidate_Short:nk] / [ds_scen].[none:Scenario_CN:nk])",
            encodings_xml="              <color column='[ds_scen].[none:Scenario_CN:nk]' />\n              <text column='[ds_scen].[sum:monthly_operating_profit_usd:qk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_scen].[none:Scenario_CN:nk]' type='palette'>
              <map to='{MCK_CYAN}'><bucket>&quot;1. 乐观&quot;</bucket></map>
              <map to='{MCK_INK}'><bucket>&quot;2. 基准&quot;</bucket></map>
              <map to='{MCK_ORANGE}'><bucket>&quot;3. 悲观&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            base_font_size=12,
        )
    )

    # W15: 13-Week Working Capital Cash Flow Trajectories
    ws_list.append(
        _ws_xml(
            "W15_13周营运资金轨迹",
            "Exhibit 12｜试销期 13 周累积现金流与第 9 周资金峰值 (USD)",
            "C3 ($3,885) / C1 ($3,422) / C2 ($2,998) 远低于 $12,000 预算红线",
            "ds_cf", "14_13周营运资金轨迹",
            [("Week_Label", "string", "dimension", "nominal"), ("Candidate_Short", "string", "dimension", "nominal"), ("cumulative_cash_usd", "real", "measure", "quantitative")],
            [
                _col_inst("Week_Label", "string", "dimension", "nominal"),
                _col_inst("Candidate_Short", "string", "dimension", "nominal"),
                _col_inst("cumulative_cash_usd", "real", "measure", "quantitative", "Sum", "sum"),
            ],
            "Line",
            "[ds_cf].[sum:cumulative_cash_usd:qk]",
            "[ds_cf].[none:Week_Label:nk]",
            encodings_xml="              <color column='[ds_cf].[none:Candidate_Short:nk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_cf].[none:Candidate_Short:nk]' type='palette'>
              <map to='{MCK_INK}'><bucket>&quot;C3 抽屉收纳盒&quot;</bucket></map>
              <map to='{MCK_CYAN}'><bucket>&quot;C1 可折叠收纳袋&quot;</bucket></map>
              <map to='{MCK_BLUE}'><bucket>&quot;C2 不锈钢挂钩&quot;</bucket></map>
              <map to='{MCK_SLATE}'><bucket>&quot;C4 防滑衣架&quot;</bucket></map>
              <map to='{MCK_ORANGE}'><bucket>&quot;C5 厨房密封罐&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            mark_labels_show=False,
            base_font_size=12,
        )
    )

    # W16: C3 2D Sensitivity Price x COGS CNY Heatmap
    ws_list.append(
        _ws_xml(
            "W16_C3二维敏感性热力矩阵",
            "Exhibit 13｜C3 售价 (USD) × 采购成本 (CNY) → 单件边际贡献热力矩阵",
            "基准点 ($29.99 × ¥27) 单件贡献 $5.14；售价降 $2 弹性远高于采购波动",
            "ds_sens", "15_C3二维敏感性矩阵",
            [("Price_Label", "string", "dimension", "nominal"), ("COGS_Label", "string", "dimension", "nominal"), ("unit_contribution_usd", "real", "measure", "quantitative")],
            [
                _col_inst("Price_Label", "string", "dimension", "nominal"),
                _col_inst("COGS_Label", "string", "dimension", "nominal"),
                _col_inst("unit_contribution_usd", "real", "measure", "quantitative", "Avg", "avg"),
            ],
            "Square",
            "[ds_sens].[none:Price_Label:nk]",
            "[ds_sens].[none:COGS_Label:nk]",
            encodings_xml="              <color column='[ds_sens].[avg:unit_contribution_usd:qk]' />\n              <text column='[ds_sens].[avg:unit_contribution_usd:qk]' />",
            style_extra_xml="          <style-rule element='mark'>\n            <encoding attr='color' field='[ds_sens].[avg:unit_contribution_usd:qk]' palette='blue_teal_10_0' type='interpolated' />\n          </style-rule>",
            base_font_size=13,
        )
    )

    # W17: McKinsey Executive Decision Matrix Scorecard Table (13pt Bold Cross-Tab!)
    ws_list.append(
        _ws_xml(
            "W17_五候选综合财务评分表",
            "Exhibit 14｜五候选综合选品与财务抗压决策评分表 (Go / No-Go)",
            "综合需求规模、增速、基准利润、悲观盈亏平衡与 13 周资金峰值的量化决策总表",
            "ds_score", "16_五候选综合财务评分表",
            [("Candidate_Rank", "string", "dimension", "nominal"), ("Metric_Name", "string", "dimension", "nominal"), ("Display_Text", "string", "dimension", "nominal"), ("Pass_Flag", "string", "dimension", "nominal")],
            [
                _col_inst("Candidate_Rank", "string", "dimension", "nominal"),
                _col_inst("Metric_Name", "string", "dimension", "nominal"),
                _col_inst("Display_Text", "string", "dimension", "nominal"),
                _col_inst("Pass_Flag", "string", "dimension", "nominal"),
            ],
            "Text",
            "[ds_score].[none:Candidate_Rank:nk]",
            "[ds_score].[none:Metric_Name:nk]",
            encodings_xml="              <text column='[ds_score].[none:Display_Text:nk]' />\n              <color column='[ds_score].[none:Pass_Flag:nk]' />",
            style_extra_xml=f"""          <style-rule element='mark'>
            <encoding attr='color' field='[ds_score].[none:Pass_Flag:nk]' type='palette'>
              <map to='{MCK_INK}'><bucket>&quot;达标 GO&quot;</bucket></map>
              <map to='{MCK_ORANGE}'><bucket>&quot;淘汰 NO-GO&quot;</bucket></map>
            </encoding>
          </style-rule>""",
            base_font_size=13,
        )
    )

    # 5 Spacious Executive Landscape Widescreen Dashboards (1600 x 960 — Huge Crisp Typography!)
    dash_list = [
        _dash_xml(
            "D01_宏观消费与增长总览",
            "01 亚马逊美国站消费需求总览与 LMDI 增长拆解｜McKinsey Executive View",
            "Open E-commerce 1.0 (2018–2022, n=1,810,793 行) ｜ 作者：陈凯迪（扬州大学金融专硕个人作品集）",
            """            <zone h='14500' id='10' name='W01_核心KPI总览' w='98400' x='800' y='9600' />
            <zone h='38000' id='11' param='horz' type-v2='layout-flow' w='98400' x='800' y='24100'>
              <zone h='38000' id='12' name='W02_月度名义vs实际趋势' w='56000' x='800' y='24100' />
              <zone h='38000' id='13' name='W03_季度堆叠面积结构' w='42400' x='56800' y='24100' />
            </zone>
            <zone h='36900' id='14' param='horz' type-v2='layout-flow' w='98400' x='800' y='62100'>
              <zone h='36900' id='15' name='W04_LMDI增长驱动拆解' w='56000' x='800' y='62100' />
              <zone h='36900' id='16' name='W05_疫情前后季节性对比' w='42400' x='56800' y='62100' />
            </zone>""",
        ),
        _dash_xml(
            "D02_消费者画像与双热力矩阵",
            "02 消费者价值分层、支出直方分布与双热力矩阵",
            "头部 20.5% 买家贡献 46.5% 支出 ｜ 35–54 岁高收入家庭人均消费超 $15K ｜ 首批队列 M+12 留存 79%",
            """            <zone h='44000' id='20' param='horz' type-v2='layout-flow' w='98400' x='800' y='9600'>
              <zone h='44000' id='21' name='W08_RFM客群支出占比饼图' w='45000' x='800' y='9600' />
              <zone h='44000' id='22' name='W09_买家年度支出直方图' w='53400' x='45800' y='9600' />
            </zone>
            <zone h='45400' id='23' param='horz' type-v2='layout-flow' w='98400' x='800' y='53600'>
              <zone h='45400' id='24' name='W10_年龄收入交叉热力图' w='43000' x='800' y='53600' />
              <zone h='45400' id='25' name='W11_Cohort留存热力图' w='55400' x='43800' y='53600' />
            </zone>""",
        ),
        _dash_xml(
            "D03_品类竞争与家居收纳选品",
            "03 全站品类位次凹凸演变与家居收纳候选气泡矩阵",
            "家居收纳 68.3% 买家渗透率、+150% 增速胜出 ｜ C3 抽屉收纳盒以 $102K 规模与 +190% 增速双冠",
            """            <zone h='46000' id='30' name='W12_Top10品类凹凸排名图' w='98400' x='800' y='9600' />
            <zone h='43400' id='31' name='W13_家居收纳候选气泡四象限' w='98400' x='800' y='55600' />""",
        ),
        _dash_xml(
            "D04_单品盈利与13周营运资金",
            "04 跨境单品三情景盈利、13 周资金峰值与二维敏感性抗压测试",
            "情景假设（FX=6.66 / 关税 25% / Amazon 2026 FBA）：C3/C1/C2 过 18% 贡献率与 $12K 资金双红线",
            """            <zone h='45000' id='40' name='W14_三情景月经营利润对比' w='98400' x='800' y='9600' />
            <zone h='44400' id='41' param='horz' type-v2='layout-flow' w='98400' x='800' y='54600'>
              <zone h='44400' id='42' name='W15_13周营运资金轨迹' w='53000' x='800' y='54600' />
              <zone h='44400' id='43' name='W16_C3二维敏感性热力矩阵' w='45400' x='53800' y='54600' />
            </zone>""",
        ),
        _dash_xml(
            "D05_全美区域分布与选品决策总表",
            "05 全美 50 州消费分布与五候选综合财务评分总表",
            "全美州域样本结构与 US Census 人口基本一致 ｜ 量化评分表锁定 C3 首推 / C1 次推 / C2 备选",
            """            <zone h='49000' id='50' param='horz' type-v2='layout-flow' w='98400' x='800' y='9600'>
              <zone h='49000' id='51' name='W06_全美各州地理热力地图' w='52000' x='800' y='9600' />
              <zone h='49000' id='52' name='W07_Top15州域消费排行' w='46400' x='52800' y='9600' />
            </zone>
            <zone h='40400' id='53' name='W17_五候选综合财务评分表' w='98400' x='800' y='58600' />""",
        ),
    ]

    dash_sheets = {
        "D01_宏观消费与增长总览": ["W01_核心KPI总览", "W02_月度名义vs实际趋势", "W03_季度堆叠面积结构", "W04_LMDI增长驱动拆解", "W05_疫情前后季节性对比"],
        "D02_消费者画像与双热力矩阵": ["W08_RFM客群支出占比饼图", "W09_买家年度支出直方图", "W10_年龄收入交叉热力图", "W11_Cohort留存热力图"],
        "D03_品类竞争与家居收纳选品": ["W12_Top10品类凹凸排名图", "W13_家居收纳候选气泡四象限"],
        "D04_单品盈利与13周营运资金": ["W14_三情景月经营利润对比", "W15_13周营运资金轨迹", "W16_C3二维敏感性热力矩阵"],
        "D05_全美区域分布与选品决策总表": ["W06_全美各州地理热力地图", "W07_Top15州域消费排行", "W17_五候选综合财务评分表"],
    }

    all_tab_names = [
        ("D01_宏观消费与增长总览", "dashboard"),
        ("D02_消费者画像与双热力矩阵", "dashboard"),
        ("D03_品类竞争与家居收纳选品", "dashboard"),
        ("D04_单品盈利与13周营运资金", "dashboard"),
        ("D05_全美区域分布与选品决策总表", "dashboard"),
        ("W01_核心KPI总览", "worksheet"),
        ("W02_月度名义vs实际趋势", "worksheet"),
        ("W03_季度堆叠面积结构", "worksheet"),
        ("W04_LMDI增长驱动拆解", "worksheet"),
        ("W05_疫情前后季节性对比", "worksheet"),
        ("W06_全美各州地理热力地图", "worksheet"),
        ("W07_Top15州域消费排行", "worksheet"),
        ("W08_RFM客群支出占比饼图", "worksheet"),
        ("W09_买家年度支出直方图", "worksheet"),
        ("W10_年龄收入交叉热力图", "worksheet"),
        ("W11_Cohort留存热力图", "worksheet"),
        ("W12_Top10品类凹凸排名图", "worksheet"),
        ("W13_家居收纳候选气泡四象限", "worksheet"),
        ("W14_三情景月经营利润对比", "worksheet"),
        ("W15_13周营运资金轨迹", "worksheet"),
        ("W16_C3二维敏感性热力矩阵", "worksheet"),
        ("W17_五候选综合财务评分表", "worksheet"),
    ]

    win_blocks: list[str] = []
    for i, (wname, wcls) in enumerate(all_tab_names):
        max_attr = " maximized='true'" if i == 0 else ""
        if wcls == "dashboard":
            vp_items = "\n".join(
                f"""        <viewpoint name='{escape(sn)}'>
          <zoom type='entire-view' />
        </viewpoint>"""
                for sn in dash_sheets[wname]
            )
            win_blocks.append(
                f"""    <window class='dashboard'{max_attr} name='{escape(wname)}'>
      <viewpoints>
{vp_items}
      </viewpoints>
      <active id='-1' />
    </window>"""
            )
        else:
            win_blocks.append(
                f"""    <window class='worksheet' name='{escape(wname)}'>
      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='31'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
    </window>"""
            )
    win_xml = "\n".join(win_blocks)

    def compose_twb(datasources_block: str) -> str:
        return f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2025.1.0 (20251.25.0313.2002)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <preferences>
    <preference name='ui.encoding.shelf.height' value='24' />
    <preference name='ui.shelf.height' value='26' />
  </preferences>
  <datasources>
{datasources_block}
  </datasources>
  <worksheets>
{chr(10).join(ws_list)}
  </worksheets>
  <dashboards>
{chr(10).join(dash_list)}
  </dashboards>
  <windows source-height='30'>
{win_xml}
  </windows>
</workbook>
"""

    twb_path = tb_dir / "Amazon_US_Consumer_Analytics_McKinsey.twb"
    twb_path.write_text(compose_twb(ds_xml_loose), encoding="utf-8")

    twbx_path = tb_dir / "Amazon_US_Consumer_Analytics_McKinsey.twbx"
    twb_inside = compose_twb(ds_xml_twbx)
    with zipfile.ZipFile(twbx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Amazon_US_Consumer_Analytics_McKinsey.twb", twb_inside.encode("utf-8"))
        for hf in sorted(ext_dir.glob("*.hyper")):
            zf.write(hf, arcname=f"Data/Extracts/{hf.name}")

    write_run_manifest(
        cfg,
        stage="tableau_workbook",
        status="PASS",
        started_at=started,
        metrics={"worksheets": 17, "dashboards": 5, "hyper_extracts": len(hyper_map), "twbx_bytes": twbx_path.stat().st_size},
        outputs=[
            "dashboard/tableau/Amazon_US_Consumer_Analytics_McKinsey.twbx",
            "dashboard/tableau/Amazon_US_Consumer_Analytics_McKinsey.twb",
        ],
    )
    return twbx_path, twb_path
