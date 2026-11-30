<#
.SYNOPSIS
  One-click PowerShell runner for Amazon US Consumer Analytics
.EXAMPLE
  .\run.ps1 -Stage all
  .\run.ps1 -Stage test
#>
param(
    [ValidateSet("all", "etl", "analysis", "excel", "charts", "dashboard", "report", "package", "test")]
    [string]$Stage = "all"
)

$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    throw "Virtual environment not found. Run: py -3.11 -m venv .venv ; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

if ($Stage -eq "test") {
    & $py -m pytest -q
} else {
    & $py scripts\run_all.py --config configs\project.yaml --stage $Stage --offline
}
