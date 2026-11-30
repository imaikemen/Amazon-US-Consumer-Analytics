"""Independent Python Financial & Working Capital Engine (reconciles 100% with Excel formulas)."""
from __future__ import annotations

import math
from typing import Any

import pandas as pd

from src.config import resolve_path


SCENARIO_MODIFIERS = {
    "Optimistic": {"price_mult": 1.05, "cogs_mult": 0.92, "freight_mult": 0.90, "tacos_delta": -0.02, "return_delta": -0.01, "fx_key": "optimistic", "units_key": "monthly_units_opt"},
    "Base": {"price_mult": 1.00, "cogs_mult": 1.00, "freight_mult": 1.00, "tacos_delta": 0.00, "return_delta": 0.00, "fx_key": "base", "units_key": "monthly_units_base"},
    "Pessimistic": {"price_mult": 0.94, "cogs_mult": 1.08, "freight_mult": 1.15, "tacos_delta": 0.03, "return_delta": 0.02, "fx_key": "pessimistic", "units_key": "monthly_units_pess"},
}


def compute_unit_economics(
    price_usd: float,
    unit_cogs_cny: float,
    packaging_qc_cny: float,
    freight_usd: float,
    tariff_rate: float,
    fba_base_fee_usd: float,
    fba_fuel_rate: float,
    storage_inbound_usd: float,
    referral_rate: float,
    referral_min_usd: float,
    tacos_rate: float,
    return_rate: float,
    resellable_share: float,
    return_processing_usd: float,
    fx_cny_per_usd: float,
    fx_fee_rate: float,
    monthly_units: float,
    monthly_fixed_usd: float,
) -> dict[str, Any]:
    """Exact mirror of the Excel UnitEconomics & Scenarios formulas (single-source accounting logic)."""
    cogs_usd = unit_cogs_cny / fx_cny_per_usd
    pkg_qc_usd = packaging_qc_cny / fx_cny_per_usd
    customs_tariff_usd = (cogs_usd + pkg_qc_usd) * tariff_rate
    landed_unit_cost_usd = cogs_usd + pkg_qc_usd + freight_usd + customs_tariff_usd

    # Referral fee = MAX(price * referral_rate, referral_min_usd)
    referral_fee_gross = max(price_usd * referral_rate, referral_min_usd)
    # Amazon refunds 80% of referral fee on returned orders (keeps 20% refund admin fee, capped at $5)
    refund_admin_fee = min(referral_fee_gross * 0.20, 5.0)
    expected_referral_fee_usd = referral_fee_gross * (1.0 - return_rate) + refund_admin_fee * return_rate

    # FBA fulfillment fee applies on shipped unit (incl. 3.5% fuel & logistics surcharge)
    fba_total_fee_usd = fba_base_fee_usd * (1.0 + fba_fuel_rate)

    # Expected Net Revenue = Price * (1 - return_rate)
    expected_net_rev_usd = price_usd * (1.0 - return_rate)

    # Advertising spend modeled cleanly via TACOS * Gross Selling Price (no double counting)
    ad_spend_usd = price_usd * tacos_rate

    # Expected return cost: non-resellable portion loses landed cost + all returns incur return processing fee
    return_loss_and_proc_usd = return_rate * ((1.0 - resellable_share) * landed_unit_cost_usd + return_processing_usd)

    # FX payout conversion fee on net platform remittance
    fx_payout_fee_usd = expected_net_rev_usd * fx_fee_rate

    # Net COGS consumed on kept units (non-resellable returned COGS already in return_loss_and_proc_usd;
    # resellable returned units re-enter inventory without double COGS charge)
    kept_landed_cost_usd = landed_unit_cost_usd * (1.0 - return_rate)

    total_var_cost_usd = (
        kept_landed_cost_usd
        + expected_referral_fee_usd
        + fba_total_fee_usd
        + storage_inbound_usd
        + ad_spend_usd
        + return_loss_and_proc_usd
        + fx_payout_fee_usd
    )
    unit_contribution_usd = expected_net_rev_usd - total_var_cost_usd
    contribution_margin_pct = (unit_contribution_usd / expected_net_rev_usd) if expected_net_rev_usd > 0 else 0.0

    monthly_net_rev_usd = monthly_units * expected_net_rev_usd
    monthly_contribution_usd = monthly_units * unit_contribution_usd
    monthly_operating_profit_usd = monthly_contribution_usd - monthly_fixed_usd
    operating_margin_pct = (monthly_operating_profit_usd / monthly_net_rev_usd) if monthly_net_rev_usd > 0 else 0.0

    if unit_contribution_usd > 0:
        breakeven_units: int | str = int(math.ceil(monthly_fixed_usd / unit_contribution_usd))
    else:
        breakeven_units = "不可达"

    # Max allowable TACOS (keeping unit contribution = 0)
    max_tacos = (unit_contribution_usd / price_usd) + tacos_rate if price_usd > 0 else 0.0

    return {
        "price_usd": round(price_usd, 2),
        "fx_cny_per_usd": round(fx_cny_per_usd, 4),
        "cogs_usd": round(cogs_usd, 4),
        "pkg_qc_usd": round(pkg_qc_usd, 4),
        "freight_usd": round(freight_usd, 4),
        "customs_tariff_usd": round(customs_tariff_usd, 4),
        "landed_unit_cost_usd": round(landed_unit_cost_usd, 4),
        "expected_net_rev_usd": round(expected_net_rev_usd, 4),
        "kept_landed_cost_usd": round(kept_landed_cost_usd, 4),
        "expected_referral_fee_usd": round(expected_referral_fee_usd, 4),
        "fba_total_fee_usd": round(fba_total_fee_usd, 4),
        "storage_inbound_usd": round(storage_inbound_usd, 4),
        "ad_spend_usd": round(ad_spend_usd, 4),
        "return_loss_and_proc_usd": round(return_loss_and_proc_usd, 4),
        "fx_payout_fee_usd": round(fx_payout_fee_usd, 4),
        "total_var_cost_usd": round(total_var_cost_usd, 4),
        "unit_contribution_usd": round(unit_contribution_usd, 4),
        "contribution_margin_pct": round(contribution_margin_pct, 6),
        "monthly_units": int(monthly_units),
        "monthly_net_rev_usd": round(monthly_net_rev_usd, 2),
        "monthly_contribution_usd": round(monthly_contribution_usd, 2),
        "monthly_fixed_usd": round(monthly_fixed_usd, 2),
        "monthly_operating_profit_usd": round(monthly_operating_profit_usd, 2),
        "operating_margin_pct": round(operating_margin_pct, 6),
        "breakeven_units": breakeven_units,
        "max_allowable_tacos": round(max_tacos, 4),
    }


def compute_13week_cashflow(
    candidate_id: str,
    moq_units: int,
    landed_unit_cost_usd: float,
    monthly_units: float,
    expected_net_rev_usd: float,
    per_unit_platform_and_ad_usd: float,
    monthly_fixed_usd: float,
    deposit_pct: float = 0.30,
) -> tuple[pd.DataFrame, float]:
    """
    13-Week Trial Launch Working Capital Schedule (consistent with Excel WorkingCapital sheet):
      - Week 1: 30% supplier deposit on MOQ
      - Week 4: 70% balance + freight/tariff on shipment departure
      - Weeks 1-7: Production (3w) + Sea Freight/FBA receiving (4w) -> Sales start Week 8
      - Amazon Payout Lag: 2 weeks (14 days) -> First cash receipt in Week 10
      - Week 11: Reorder 30% deposit for Batch 2 (50% of MOQ) if selling steadily
    Returns weekly dataframe and Peak Working Capital Deficit (positive USD number).
    """
    weekly_units = monthly_units / 4.3333
    weekly_net_payout_per_unit = expected_net_rev_usd - per_unit_platform_and_ad_usd
    weekly_fixed = monthly_fixed_usd / 4.3333
    moq_total_landed = moq_units * landed_unit_cost_usd

    rows = []
    cum_cash = 0.0
    min_cum = 0.0
    for w in range(1, 14):
        units_sold = weekly_units if w >= 8 else 0.0
        # Payout arrives 2 weeks after sale
        units_settled = weekly_units if w >= 10 else 0.0
        cash_in = units_settled * weekly_net_payout_per_unit

        inv_out = 0.0
        if w == 1:
            inv_out = moq_total_landed * deposit_pct
        elif w == 4:
            inv_out = moq_total_landed * (1.0 - deposit_pct)
        elif w == 11:
            inv_out = moq_total_landed * 0.50 * deposit_pct

        fixed_out = weekly_fixed
        net_cf = cash_in - inv_out - fixed_out
        cum_cash += net_cf
        min_cum = min(min_cum, cum_cash)
        rows.append(
            {
                "candidate_id": candidate_id,
                "week": w,
                "units_sold": round(units_sold, 2),
                "cash_in_amazon_payout_usd": round(cash_in, 2),
                "cash_out_inventory_freight_usd": round(inv_out, 2),
                "cash_out_fixed_ops_usd": round(fixed_out, 2),
                "net_weekly_cashflow_usd": round(net_cf, 2),
                "cumulative_cash_usd": round(cum_cash, 2),
            }
        )
    peak_deficit_usd = round(-min_cum, 2)
    return pd.DataFrame(rows), peak_deficit_usd


def build_all_economics_tables(cfg: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    econ = cfg["economics"]
    monthly_fixed = float(econ["pro_seller_monthly_fee_usd"]) + float(econ["monthly_fixed_ops_usd"])
    ref_rate = float(econ["referral_fee_rate_home"])
    ref_min = float(econ["referral_fee_min_usd"])
    fuel_rate = float(econ["fba_fuel_surcharge_rate"])
    fx_fee = float(econ["fx_conversion_fee_rate"])
    budget_gate = float(econ["trial_capital_budget_usd"])
    cm_gate = float(econ["min_contribution_margin_gate"])

    scen_rows = []
    cf_frames = []
    peak_map: dict[tuple[str, str], float] = {}

    for cand in econ["candidates"]:
        for sc_name, mod in SCENARIO_MODIFIERS.items():
            fx = float(econ["fx_cny_per_usd"][mod["fx_key"]])
            res = compute_unit_economics(
                price_usd=float(cand["target_price_usd"]) * mod["price_mult"],
                unit_cogs_cny=float(cand["unit_cogs_cny"]) * mod["cogs_mult"],
                packaging_qc_cny=float(cand["packaging_qc_cny"]) * mod["cogs_mult"],
                freight_usd=float(cand["freight_usd"]) * mod["freight_mult"],
                tariff_rate=float(cand["tariff_rate"]),
                fba_base_fee_usd=float(cand["fba_base_fee_usd"]),
                fba_fuel_rate=fuel_rate,
                storage_inbound_usd=float(cand["storage_inbound_usd"]),
                referral_rate=ref_rate,
                referral_min_usd=ref_min,
                tacos_rate=max(0.02, float(cand["tacos_rate"]) + mod["tacos_delta"]),
                return_rate=max(0.01, float(cand["return_rate"]) + mod["return_delta"]),
                resellable_share=float(cand["resellable_share"]),
                return_processing_usd=float(cand["return_processing_usd"]),
                fx_cny_per_usd=fx,
                fx_fee_rate=fx_fee,
                monthly_units=float(cand[mod["units_key"]]),
                monthly_fixed_usd=monthly_fixed,
            )
            per_unit_plat_ad = (
                res["expected_referral_fee_usd"]
                + res["fba_total_fee_usd"]
                + res["storage_inbound_usd"]
                + res["ad_spend_usd"]
                + res["return_loss_and_proc_usd"]
                + res["fx_payout_fee_usd"]
            )
            cf_df, peak_wc = compute_13week_cashflow(
                candidate_id=cand["id"],
                moq_units=int(cand["moq_units"]),
                landed_unit_cost_usd=res["landed_unit_cost_usd"],
                monthly_units=res["monthly_units"],
                expected_net_rev_usd=res["expected_net_rev_usd"],
                per_unit_platform_and_ad_usd=per_unit_plat_ad,
                monthly_fixed_usd=monthly_fixed,
            )
            peak_map[(cand["id"], sc_name)] = peak_wc
            if sc_name == "Base":
                cf_frames.append(cf_df)

            passes_cm = res["contribution_margin_pct"] >= cm_gate
            passes_budget = peak_wc <= budget_gate
            scen_rows.append(
                {
                    "candidate_id": cand["id"],
                    "name_zh": cand["name_zh"],
                    "name_en": cand["name_en"],
                    "size_tier": cand["size_tier"],
                    "hts_reference": cand["hts_reference"],
                    "scenario": sc_name,
                    "moq_units": int(cand["moq_units"]),
                    "peak_working_capital_usd": peak_wc,
                    "passes_cm_gate_18pct": passes_cm,
                    "passes_budget_gate_12k": passes_budget,
                    "evidence_tag": "assumption",
                    **res,
                }
            )

    scen_df = pd.DataFrame(scen_rows)
    cf_all = pd.concat(cf_frames, ignore_index=True)

    # Two 2D Sensitivity Grids for #1 historically ranked candidate C3 (Base scenario):
    # Grid A: Price ($25.99..$33.99) x Unit COGS CNY (21..33)
    # Grid B: FX (6.20..7.20) x TACOS (10%..22%)
    c3 = next(c for c in econ["candidates"] if c["id"] == "C3")
    fx_base = float(econ["fx_cny_per_usd"]["base"])
    sens_a = []
    for p_val in [25.99, 27.99, 29.99, 31.99, 33.99]:
        for cogs_val in [21.0, 24.0, 27.0, 30.0, 33.0]:
            r = compute_unit_economics(
                price_usd=p_val,
                unit_cogs_cny=cogs_val,
                packaging_qc_cny=float(c3["packaging_qc_cny"]),
                freight_usd=float(c3["freight_usd"]),
                tariff_rate=float(c3["tariff_rate"]),
                fba_base_fee_usd=float(c3["fba_base_fee_usd"]),
                fba_fuel_rate=fuel_rate,
                storage_inbound_usd=float(c3["storage_inbound_usd"]),
                referral_rate=ref_rate,
                referral_min_usd=ref_min,
                tacos_rate=float(c3["tacos_rate"]),
                return_rate=float(c3["return_rate"]),
                resellable_share=float(c3["resellable_share"]),
                return_processing_usd=float(c3["return_processing_usd"]),
                fx_cny_per_usd=fx_base,
                fx_fee_rate=fx_fee,
                monthly_units=float(c3["monthly_units_base"]),
                monthly_fixed_usd=monthly_fixed,
            )
            sens_a.append(
                {
                    "grid": "Price_x_COGS_CNY",
                    "candidate_id": "C3",
                    "row_param": p_val,
                    "col_param": cogs_val,
                    "unit_contribution_usd": r["unit_contribution_usd"],
                    "contribution_margin_pct": round(r["contribution_margin_pct"] * 100.0, 2),
                }
            )

    sens_b = []
    for fx_val in [6.20, 6.45, 6.66, 6.90, 7.20]:
        for tacos_val in [0.10, 0.12, 0.14, 0.18, 0.22]:
            r = compute_unit_economics(
                price_usd=float(c3["target_price_usd"]),
                unit_cogs_cny=float(c3["unit_cogs_cny"]),
                packaging_qc_cny=float(c3["packaging_qc_cny"]),
                freight_usd=float(c3["freight_usd"]),
                tariff_rate=float(c3["tariff_rate"]),
                fba_base_fee_usd=float(c3["fba_base_fee_usd"]),
                fba_fuel_rate=fuel_rate,
                storage_inbound_usd=float(c3["storage_inbound_usd"]),
                referral_rate=ref_rate,
                referral_min_usd=ref_min,
                tacos_rate=tacos_val,
                return_rate=float(c3["return_rate"]),
                resellable_share=float(c3["resellable_share"]),
                return_processing_usd=float(c3["return_processing_usd"]),
                fx_cny_per_usd=fx_val,
                fx_fee_rate=fx_fee,
                monthly_units=float(c3["monthly_units_base"]),
                monthly_fixed_usd=monthly_fixed,
            )
            sens_b.append(
                {
                    "grid": "FX_x_TACOS",
                    "candidate_id": "C3",
                    "row_param": fx_val,
                    "col_param": round(tacos_val * 100.0, 1),
                    "unit_contribution_usd": r["unit_contribution_usd"],
                    "contribution_margin_pct": round(r["contribution_margin_pct"] * 100.0, 2),
                }
            )

    sens_df = pd.DataFrame(sens_a + sens_b)

    # Export to evidence, marts, and Power BI folders
    for d in (resolve_path(cfg, "evidence_dir"), resolve_path(cfg, "marts_dir"), resolve_path(cfg, "powerbi_dir") / "marts"):
        d.mkdir(parents=True, exist_ok=True)
        scen_df.to_csv(d / "economics_scenarios.csv", index=False, encoding="utf-8-sig")
        cf_all.to_csv(d / "economics_cashflow_13w.csv", index=False, encoding="utf-8-sig")
        sens_df.to_csv(d / "economics_sensitivity.csv", index=False, encoding="utf-8-sig")

    base_df = scen_df[scen_df["scenario"] == "Base"].copy()
    return scen_df, base_df, cf_all, sens_df
