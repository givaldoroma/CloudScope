param([string]$Interpreter)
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
    & $python -c 'import sys; assert sys.version_info[:2] == (3, 14), "Use Python 3.14 nesta entrega"'
    if ($LASTEXITCODE -ne 0) { throw 'Esta entrega foi preparada para Python 3.14.' }
    & $python -m pip --version
    if ($LASTEXITCODE -ne 0) {
        & $python -m ensurepip --upgrade
        if ($LASTEXITCODE -ne 0) { throw 'Não foi possível preparar pip na .venv.' }
    }
    & $python -m pip install --only-binary=:all: --disable-pip-version-check --no-cache-dir -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências fixadas em requirements.txt.' }
    & $python -c 'import duckdb; print("DuckDB:", duckdb.__version__)'
    if ($LASTEXITCODE -ne 0) { throw 'DuckDB não pôde ser carregado.' }
    Write-Host 'Ambiente da fase 1 preparado. Próximo comando: .\scripts\Demo.ps1'
}
finally { Pop-Location }
