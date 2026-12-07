#requires -Version 5.1
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    $python = Get-CollectorPython
    & $python -c 'import oci; print(oci.__version__)'
    if ($LASTEXITCODE -ne 0) { throw 'Falha no import do SDK.' }
    & $python -m unittest discover -s collector/tests -t collector -v
    if ($LASTEXITCODE -ne 0) { throw 'Testes offline do coletor falharam.' }
    Write-Host 'Coletor verificado sem acesso à OCI e sem credenciais reais.'
}
finally { Pop-Location }
