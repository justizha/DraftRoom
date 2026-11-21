param([switch]$WithPerHero)

$ErrorActionPreference = "Continue"
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONUTF8 = "1"

$backend = Split-Path -Parent $PSScriptRoot
Set-Location $backend

$logDir = Join-Path $backend "data\logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir ("daily_{0}.log" -f (Get-Date -Format "yyyyMMdd_HHmmss"))

$uvArgs = @("run", "mlbb-stats", "daily")
if ($WithPerHero) { $uvArgs += "--with-per-hero" }

& uv @uvArgs *>&1 | Tee-Object -FilePath $log
$code = $LASTEXITCODE

Get-ChildItem $logDir -Filter "daily_*.log" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -Skip 30 |
    Remove-Item -ErrorAction SilentlyContinue

exit $code