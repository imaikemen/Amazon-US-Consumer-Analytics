"""Build and execute the reproducible exploratory & modeling Jupyter notebook."""
from __future__ import annotations

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    nb = nbf.v4.new_notebook()
    nb.cells = [
        nbf.v4.new_markdown_cell(
            "# Amazon US Consumer Analytics — Reproducible Exploratory & Modeling Notebook\n\n"
            "本 Notebook 演示如何从经隐私审查的 `evidence/` 聚合集市复现核心消费指标、LMDI 精确增长分解、"
            "三赛道对比、用户聚类稳健 SE 回归、无泄漏 90 天复购预测及 P75 多件套装单品经济核验。"
        ),
        nbf.v4.new_code_cell(
            "from pathlib import Path\n"
            "import json\n"
            "import pandas as pd\n\n"
            "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
            "ev = ROOT / 'evidence'\n"
            "etl = json.loads((ev / 'etl_summary.json').read_text(encoding='utf-8'))\n"
            "print(f\"Valid Lines (2018-2022): {etl['valid_lines']:,.0f}\")\n"
            "print(f\"Active Buyers: {etl['active_buyers']:,.0f} (5-Yr Balanced Panel: {etl['balanced_panel_buyers']:,.0f})\")\n"
            "print(f\"Total Nominal Sample Spend: ${etl['valid_spend_usd']:,.2f}\")\n"
            "pd.read_csv(ev / 'mart_annual_summary.csv')[[\n"
            "    'year', 'purchase_lines', 'sample_spend_usd', 'real_spend_2018_usd',\n"
            "    'spend_yoy_pct', 'real_spend_yoy_pct', 'balanced_yoy_pct'\n"
            "]]"
        ),
        nbf.v4.new_markdown_cell("## 1. LMDI 精确增长分解与三赛道筛选证据"),
        nbf.v4.new_code_cell(
            "lmdi = pd.read_csv(ev / 'growth_decomposition.csv')\n"
            "print('--- LMDI Decomposition (Zero Residual) ---')\n"
            "display(lmdi[['period', 'delta_spend_usd', 'contrib_active_buyers_usd', 'contrib_lines_per_buyer_usd', 'contrib_spend_per_line_usd', 'identity1_residual_usd']])\n"
            "tracks = pd.read_csv(ev / 'mart_track_comparison.csv')\n"
            "print('--- 3-Track Selection Comparison ---')\n"
            "display(tracks[['candidate_track', 'sample_spend_usd', 'active_buyers', 'buyer_penetration_pct', 'weighted_asp', 'growth_2019_2022_pct']])"
        ),
        nbf.v4.new_markdown_cell("## 2. 聚类稳健回归、无泄漏 90 天复购预测与多件套装单品经济"),
        nbf.v4.new_code_cell(
            "print('--- Clustered Robust SE OLS (log1p Quarterly Home Storage Spend) ---')\n"
            "display(pd.read_csv(ev / 'clustered_ols_regression.csv')[['term', 'coef', 'cluster_se', 'p_value', 'vif']])\n"
            "print('--- Time-Ordered Next-90-Day Repeat Purchase Prediction ---')\n"
            "display(pd.read_csv(ev / 'repeat_purchase_prediction.csv')[['model', 'split', 'roc_auc', 'pr_auc', 'brier_score', 'f1']])\n"
            "scen = pd.read_csv(ev / 'economics_scenarios.csv')\n"
            "print('--- Base Unit Economics & Hard Gates (Scenario Assumptions) ---')\n"
            "display(scen[scen['scenario'] == 'Base'][['candidate_id', 'price_usd', 'landed_unit_cost_usd', 'unit_contribution_usd', 'contribution_margin_pct', 'breakeven_units', 'peak_working_capital_usd', 'passes_cm_gate_18pct']])"
        ),
    ]

    nb_path = ROOT / "notebooks" / "01_exploratory_and_modeling.ipynb"
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    client = NotebookClient(nb, timeout=60, kernel_name="python3")
    client.execute(cwd=str(ROOT))
    nbf.write(nb, str(nb_path))
    print(f"Executed notebook saved: {nb_path} ({nb_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
