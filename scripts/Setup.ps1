param([string]$Interpreter, [switch]$BackendOnly)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    $relative = if ($env:OS -eq 'Windows_NT') { '.venv/Scripts/python.exe' } else { '.venv/bin/python' }
    if (-not (Test-Path -LiteralPath $relative)) {
        if ($Interpreter) {
            & $Interpreter -m venv .venv
        }
        elseif ($env:OS -eq 'Windows_NT' -and (Get-Command py -ErrorAction SilentlyContinue)) {
            & py -3.14 -m venv .venv
        }
        elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
            & python3 -m venv .venv
        }
        else { throw 'Instale Python 3.14 (64 bits) antes de preparar o projeto. Veja README.' }
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar .venv. Consulte docs/TROUBLESHOOTING.md.' }
    }
    $python = Get-ProjectPython
    $pythonVersion = & $python --version
    if ($LASTEXITCODE -ne 0 -or $pythonVersion -notmatch '^Python 3\.14\.') { throw 'Esta entrega foi preparada para Python 3.14.' }
    & $python -m pip --version
    if ($LASTEXITCODE -ne 0) {
        & $python -m ensurepip --upgrade
        if ($LASTEXITCODE -ne 0) { throw 'Não foi possível preparar pip na .venv.' }
    }
    & $python -m pip install --only-binary=:all: --disable-pip-version-check --no-cache-dir -r requirements.lock.txt
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências fixadas em requirements.txt.' }
    $duckdbVersion = & $python -c 'import duckdb; print(duckdb.__version__)'
    if ($LASTEXITCODE -ne 0) { throw 'DuckDB não pôde ser carregado.' }
    Write-Host "DuckDB: $duckdbVersion"
    if (-not $BackendOnly) {
        if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm -ErrorAction SilentlyContinue)) {
            throw 'Node.js e npm ausentes. Instale uma versão LTS compatível (Node 22.12 ou superior) antes de preparar o painel.'
        }
        $nodeVersion = & node --version
        if ($LASTEXITCODE -ne 0 -or $nodeVersion -notmatch '^v(\d+)\.(\d+)\.') { throw 'Não foi possível identificar a versão do Node.js.' }
        if ([int]$Matches[1] -lt 22 -or ([int]$Matches[1] -eq 22 -and [int]$Matches[2] -lt 12)) { throw 'Use Node.js 22.12 ou superior.' }
        Push-Location (Join-Path $root 'frontend')
        try {
            & npm ci --ignore-scripts --no-fund
            if ($LASTEXITCODE -ne 0) { throw 'Falha no npm ci. Confira docs/TROUBLESHOOTING.md; não desative a validação TLS.' }
            & npm run build
            if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar o frontend.' }
        }
        finally { Pop-Location }
        & $python backend/export_demo.py
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar o snapshot fictício público.' }
    }
    Write-Host 'Ambiente preparado. Para abrir o painel: .\scripts\Start.ps1'
}
finally { Pop-Location }
