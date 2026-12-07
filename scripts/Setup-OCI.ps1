#requires -Version 5.1
param([string]$Interpreter)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    $relative = if ($env:OS -eq 'Windows_NT') { '.venv-oci/Scripts/python.exe' } else { '.venv-oci/bin/python' }
    if (-not (Test-Path -LiteralPath $relative)) {
        if ($Interpreter) { & $Interpreter -m venv .venv-oci }
        elseif ($env:OS -eq 'Windows_NT' -and (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA 'Programs/Python/Python313/python.exe'))) {
            & (Join-Path $env:LOCALAPPDATA 'Programs/Python/Python313/python.exe') -m venv .venv-oci
        }
        elseif ($env:OS -eq 'Windows_NT' -and (Get-Command py -ErrorAction SilentlyContinue)) { & py -3.13 -m venv .venv-oci }
        elseif (Get-Command python3 -ErrorAction SilentlyContinue) { & python3 -m venv .venv-oci }
        else { throw 'Python 3.13 necessário para o coletor. Consulte docs/OCI-ONBOARDING.md.' }
        if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o ambiente isolado do coletor.' }
    }
    $python = Get-CollectorPython
    $version = & $python --version
    if ($LASTEXITCODE -ne 0 -or $version -notmatch '^Python 3\.13\.') { throw 'O coletor deve usar Python 3.13.' }
    & $python -m pip install --only-binary=:all: --disable-pip-version-check --no-cache-dir -r requirements-oci.lock.txt
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar SDK OCI isolado. A .venv da aplicação foi preservada.' }
    $sdkVersion = & $python -c 'import oci; print(oci.__version__)'
    if ($LASTEXITCODE -ne 0) { throw 'SDK OCI não pôde ser carregado.' }
    Write-Host "Coletor preparado: $version; SDK OCI $sdkVersion. Nenhuma consulta à conta foi feita."
}
finally { Pop-Location }
