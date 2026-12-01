param([switch]$Install)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
$RuntimeDir = Join-Path $ProjectRoot 'runtime'
$VenvDir = Join-Path $RuntimeDir '.venv'
$PythonExe = Join-Path $VenvDir 'Scripts\python.exe'
$InstallLog = Join-Path $RuntimeDir 'install.log'
$Requirements = Join-Path $ProjectRoot 'requirements.txt'
$MediaRequirements = Join-Path $ProjectRoot 'config\zhihu-media-requirements.txt'
$Stamp = Join-Path $RuntimeDir '.installed'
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

function Find-SystemPython {
    $Candidates = @(
        @{ Command = 'py'; Args = @('-3') },
        @{ Command = 'python'; Args = @() }
    )
    foreach ($Candidate in $Candidates) {
        $Launcher = Get-Command $Candidate.Command -ErrorAction SilentlyContinue
        if (-not $Launcher) { continue }
        try {
            $Output = & $Launcher.Source @($Candidate.Args) -c 'import sys; print(1 if sys.version_info >= (3,10) else 0)' 2>$null
            if ($LASTEXITCODE -eq 0 -and ($Output | Out-String).Trim() -eq '1') { return $Candidate }
        } catch { }
    }
    throw 'Python 3.10 or newer is required. Install it from python.org and rerun install.bat.'
}

function Test-KeyImports {
    foreach ($Module in @('fastapi', 'uvicorn', 'playwright', 'PIL', 'markdown')) {
        $Previous = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try { & $PythonExe -c "import $Module" *> $null } finally { $ErrorActionPreference = $Previous }
        if ($LASTEXITCODE -ne 0) { return $false }
    }
    return $true
}

function Get-Fingerprint {
    $HashRequirements = (Get-FileHash -LiteralPath $Requirements -Algorithm SHA256).Hash
    $HashMedia = ''
    if (Test-Path -LiteralPath $MediaRequirements) {
        $HashMedia = (Get-FileHash -LiteralPath $MediaRequirements -Algorithm SHA256).Hash
    }
    $PyVersion = (& $PythonExe -c 'import sys; print(sys.version.split()[0])').Trim()
    return ($HashRequirements + '|' + $HashMedia + '|' + $PyVersion)
}

Write-Banner 'Setup'

try {
    [IO.Directory]::CreateDirectory($RuntimeDir) | Out-Null

    if (-not (Test-Path -LiteralPath $PythonExe)) {
        Write-Step 'Creating Python environment...'
        $SystemPython = Find-SystemPython
        $PyExe = (Get-Command $SystemPython.Command).Source
        $PyArgs = @($SystemPython.Args)
        & $PyExe @PyArgs -m venv $VenvDir
        if (-not (Test-Path -LiteralPath $PythonExe)) {
            throw 'Python environment creation completed without a usable interpreter.'
        }
    }

    $Saved = if (Test-Path -LiteralPath $Stamp) { (Get-Content $Stamp -Raw).Trim() } else { '' }
    $Fingerprint = Get-Fingerprint
    if ($Saved -eq $Fingerprint -and (Test-KeyImports)) {
        Write-Step 'Dependencies already installed.'
        exit 0
    }

    Write-Step 'Installing Python dependencies...'
    & $PythonExe -m ensurepip --upgrade
    if ($LASTEXITCODE -ne 0) { throw 'Pip bootstrap failed.' }
    & $PythonExe -m pip install --disable-pip-version-check -r $Requirements
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
    & $PythonExe -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency verification failed.' }

    if (Test-Path -LiteralPath $MediaRequirements) {
        Write-Step 'Installing Zhihu image support...'
        try {
            & $PythonExe -m pip install --disable-pip-version-check -r $MediaRequirements
            if ($LASTEXITCODE -ne 0) { throw 'Zhihu media installation failed.' }
        } catch {
            Write-Host '  WARNING: Zhihu image support is unavailable.' -ForegroundColor Yellow
        }
    }

    [IO.File]::WriteAllText($Stamp, $Fingerprint)
    $Summary = '[' + (Get-Date -Format o) + '] Dependencies installed.'
    Add-Content -LiteralPath $InstallLog -Value $Summary
    Write-Ok 'Dependencies ready.'
    exit 0
} catch {
    Write-Err $_.Exception.Message
    exit 1
}
