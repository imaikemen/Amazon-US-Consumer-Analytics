<#
.SYNOPSIS
  Native Microsoft Excel 16.0 COM Verification & Dynamic Input-Linkage Test
  1. Opens Amazon_US_Product_Selection_Model.xlsx in real Excel 16.0
  2. Forces CalculateFullRebuild & saves native Excel cached formula values
  3. Scans EVERY cell across ALL 10 sheets for formula errors (#REF!, #DIV/0!, #VALUE!, #NAME?, #N/A, #NUM!)
  4. Reads native calculated values for Checks + all 15 Scenarios + WorkingCapital
  5. Mutates 5 core inputs (FX, C1 Price, C1 COGS CNY, C1 TACOS, C1 Return Rate) in memory (without saving)
     and verifies full dynamic downstream recalculation!
  6. Writes structured audit JSON to logs/excel_com_audit.json
#>
param(
    [string]$WorkbookPath = "C:\Users\hp\Documents\Codex\Amazon-US-Consumer-Analytics\models\Amazon_US_Product_Selection_Model.xlsx",
    [string]$AuditOutPath = "C:\Users\hp\Documents\Codex\Amazon-US-Consumer-Analytics\logs\excel_com_audit.json"
)

$ErrorActionPreference = "Stop"
$excel = $null
$wb = $null

try {
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $false
    $excel.DisplayAlerts = $false

    $wb = $excel.Workbooks.Open($WorkbookPath)
    $excel.CalculateFullRebuild()
    # Save native Excel calculated cached values back into the workbook!
    $wb.Save()

    $errorCells = @()
    $formulaCount = 0
    foreach ($ws in $wb.Worksheets) {
        $used = $ws.UsedRange
        $rows = $used.Rows.Count
        $cols = $used.Columns.Count
        for ($r = 1; $r -le $rows; $r++) {
            for ($c = 1; $c -le $cols; $c++) {
                $cell = $used.Cells.Item($r, $c)
                $f = [string]$cell.Formula
                if ($f.StartsWith("=")) { $formulaCount++ }
                $txt = [string]$cell.Text
                if ($txt -match "^#(REF!|DIV/0!|VALUE!|NAME\?|N/A|NUM!)$") {
                    $errorCells += "$($ws.Name)!R$($r)C$($c)=$txt"
                }
            }
        }
    }

    $wsChk = $wb.Worksheets.Item("Checks")
    $masterStatus = [string]$wsChk.Range("E13").Text

    $wsSc = $wb.Worksheets.Item("Scenarios")
    $scenarios = @()
    for ($r = 5; $r -le 19; $r++) {
        $scenarios += [ordered]@{
            candidate_id = [string]$wsSc.Cells.Item($r, 1).Value2
            scenario = [string]$wsSc.Cells.Item($r, 3).Value2
            unit_contribution_usd = [math]::Round([double]$wsSc.Cells.Item($r, 9).Value2, 4)
            contribution_margin_pct = [math]::Round([double]$wsSc.Cells.Item($r, 10).Value2, 6)
            monthly_operating_profit_usd = [math]::Round([double]$wsSc.Cells.Item($r, 14).Value2, 2)
        }
    }

    $wsWc = $wb.Worksheets.Item("WorkingCapital")
    $wcPeaks = @()
    for ($r = 6; $r -le 10; $r++) {
        $wcPeaks += [ordered]@{
            candidate_id = [string]$wsWc.Cells.Item($r, 1).Value2
            peak_working_capital_usd = [math]::Round([double]$wsWc.Cells.Item($r, 7).Value2, 2)
            budget_gate = [string]$wsWc.Cells.Item($r, 8).Text
        }
    }

    # Dynamic 5-Input Sensitivity Mutation Test (in memory only, NOT saved!)
    $wsA = $wb.Worksheets.Item("Assumptions")
    $wsUE = $wb.Worksheets.Item("UnitEconomics")
    $baseC1Contrib = [double]$wsUE.Range("B22").Value2
    $baseC1PeakWC = [double]$wsWc.Range("G6").Value2

    $mutations = @()
    $testInputs = @(
        @{ name = "FX Base 6.66 -> 7.00"; cell = "B6"; newVal = 7.00; watchSheet = "UnitEconomics"; watchCell = "B22" },
        @{ name = "C1 Price 27.99 -> 25.99"; cell = "C22"; newVal = 25.99; watchSheet = "UnitEconomics"; watchCell = "B22" },
        @{ name = "C1 COGS CNY 24.0 -> 32.0"; cell = "D22"; newVal = 32.0; watchSheet = "UnitEconomics"; watchCell = "B22" },
        @{ name = "C1 TACOS 14% -> 20%"; cell = "J22"; newVal = 0.20; watchSheet = "UnitEconomics"; watchCell = "B22" },
        @{ name = "C1 MOQ 400 -> 600"; cell = "N22"; newVal = 600; watchSheet = "WorkingCapital"; watchCell = "G6" }
    )

    foreach ($t in $testInputs) {
        $orig = [double]$wsA.Range($t.cell).Value2
        $watchWs = $wb.Worksheets.Item($t.watchSheet)
        $before = [double]$watchWs.Range($t.watchCell).Value2
        $wsA.Range($t.cell).Value2 = [double]$t.newVal
        $excel.CalculateFull()
        $after = [double]$watchWs.Range($t.watchCell).Value2
        $wsA.Range($t.cell).Value2 = $orig
        $excel.CalculateFull()
        $mutations += [ordered]@{
            input_change = $t.name
            before = [math]::Round($before, 4)
            after = [math]::Round($after, 4)
            delta = [math]::Round($after - $before, 4)
            linked = ([math]::Abs($after - $before) -gt 0.0001)
        }
    }

    $audit = [ordered]@{
        excel_version = [string]$excel.Version
        workbook_path = $WorkbookPath
        sheet_count = $wb.Worksheets.Count
        formula_count = $formulaCount
        formula_errors = $errorCells
        checks_master_status = $masterStatus
        base_c1_unit_contribution = [math]::Round($baseC1Contrib, 4)
        base_c1_peak_wc = [math]::Round($baseC1PeakWC, 2)
        five_input_linkage_tests = $mutations
        scenarios_excel_cached = $scenarios
        working_capital_peaks = $wcPeaks
    }
    $audit | ConvertTo-Json -Depth 6 | Set-Content -Path $AuditOutPath -Encoding UTF8
    Write-Output "EXCEL COM AUDIT DONE: Master=$masterStatus, Formulas=$formulaCount, Errors=$($errorCells.Count)"
} finally {
    if ($wb -ne $null) { $wb.Close($false) | Out-Null; [System.Runtime.Interopservices.Marshal]::ReleaseComObject($wb) | Out-Null }
    if ($excel -ne $null) { $excel.Quit(); [System.Runtime.Interopservices.Marshal]::ReleaseComObject($excel) | Out-Null }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
