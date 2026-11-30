// ============================================================================
// Power Query (M) Parameterized Loader for Amazon US Consumer Analytics Marts
// Step 1: Create a Power BI Text Parameter named `MartsFolder` pointing to
//         `<project_root>\dashboard\powerbi\marts`
// ============================================================================

let
    LoadCsv = (fileName as text) =>
        let
            Source = Csv.Document(
                File.Contents(MartsFolder & "\" & fileName),
                [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
            ),
            Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
        in
            Promoted,

    dim_date = Table.TransformColumnTypes(
        LoadCsv("dim_date.csv"),
        {{"date_key", Int64.Type}, {"order_date", type date}, {"year", Int64.Type}, {"quarter", Int64.Type}, {"month", Int64.Type}}
    ),
    mart_monthly_trend = Table.TransformColumnTypes(
        LoadCsv("mart_monthly_trend.csv"),
        {{"year", Int64.Type}, {"month", Int64.Type}, {"purchase_lines", Int64.Type}, {"sample_spend_usd", type number}, {"real_spend_2018_usd", type number}, {"active_buyers", Int64.Type}}
    ),
    mart_category_summary = Table.TransformColumnTypes(
        LoadCsv("mart_category_summary.csv"),
        {{"spend_rank", Int64.Type}, {"sample_spend_usd", type number}, {"active_buyers", Int64.Type}, {"weighted_asp", type number}}
    ),
    economics_scenarios = Table.TransformColumnTypes(
        LoadCsv("economics_scenarios.csv"),
        {{"price_usd", type number}, {"unit_contribution_usd", type number}, {"contribution_margin_pct", type number}, {"monthly_operating_profit_usd", type number}, {"peak_working_capital_usd", type number}}
    )
in
    [
        dim_date = dim_date,
        mart_monthly_trend = mart_monthly_trend,
        mart_category_summary = mart_category_summary,
        economics_scenarios = economics_scenarios
    ]
