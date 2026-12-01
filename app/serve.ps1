$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
$RuntimeDir = Join-Path $ProjectRoot 'runtime'
$VenvDir = Join-Path $RuntimeDir '.venv'
$PythonExe = Join-Path $VenvDir 'Scripts\python.exe'
$Stamp = Join-Path $RuntimeDir '.installed'
$ServiceName = 'BlogNotes'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

function Write-Banner([string]$Subtitle) {
    $Line = '=' * 48
    Write-Host ''
    Write-Host $Line -ForegroundColor Cyan
    Write-Host ('  BlogNotes  |  ' + $Subtitle) -ForegroundColor Cyan
    Write-Host $Line -ForegroundColor Cyan
    Write-Host ''
}
function Write-Step([string]$Text) { Write-Host ('  - ' + $Text) -ForegroundColor Gray }
function Write-Ok([string]$Text) { Write-Host ('  ' + $Text) -ForegroundColor Green }
function Write-Err([string]$Text) { Write-Host ('  ' + $Text) -ForegroundColor Red }

function Get-ConfiguredPort {
    $ConfigPath = Join-Path $ProjectRoot 'config\config.json'
    if (Test-Path -LiteralPath $ConfigPath) {
        try {
            $ConfigObject = Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($ConfigObject.port -and [int]$ConfigObject.port -gt 0 -and [int]$ConfigObject.port -lt 65536) {
                return [int]$ConfigObject.port
            }
        } catch { throw 'Invalid config/config.json. Check the JSON syntax and port.' }
    }
    return 8767
}

function Stop-OwnListener([int]$Port) {
    $Health = $null
    try { $Health = Invoke-RestMethod -Uri ("http://127.0.0.1:$Port/api/health") -TimeoutSec 2 } catch { }
    if ($null -ne $Health) {
        $RootMatches = [string]::Equals(
            ([string]$Health.root).TrimEnd('\'),
            ([IO.Path]::GetFullPath($ProjectRoot)).TrimEnd('\'),
            [StringComparison]::OrdinalIgnoreCase)
        if ($Health.service -ne $ServiceName -or -not $RootMatches) { return $false }
    }
    $Listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $Listener) { return $true }
    $Proc = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $Listener.OwningProcess) -ErrorAction SilentlyContinue
    if ($Proc -and -not [string]$Proc.CommandLine.Contains($ProjectRoot)) { return $false }
    Stop-Process -Id $Listener.OwningProcess -Force -ErrorAction SilentlyContinue
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 250
        if (-not (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)) { break }
    }
    return $true
}

Write-Banner 'Local server'

if (-not (Test-Path -LiteralPath $Stamp)) {
    Write-Err 'Dependencies are not installed. Run install.bat first.'
    exit 1
}

$Port = Get-ConfiguredPort
[void](Stop-OwnListener $Port)
$Still = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($Still) {
    Write-Err ("Port " + $Port + " is occupied by another service. Close the process using port " + $Port + " before rerunning start.bat.")
    exit 1
}

Write-Step 'Starting local server...'
Write-Host '  - Local:  ' -ForegroundColor Gray -NoNewline
Write-Host ('http://127.0.0.1:' + $Port + '/') -ForegroundColor White
Write-Host '  - Stop:   Ctrl+C or close this window' -ForegroundColor Gray

& $PythonExe -m app.launch
$Code = $LASTEXITCODE
exit $Code
