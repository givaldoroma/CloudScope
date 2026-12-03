$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    & (Join-Path $PSScriptRoot 'Verify.ps1')
    $python = Get-ProjectPython
    & $python -m unittest discover -s backend/tests -t backend -v
    if ($LASTEXITCODE -ne 0) { throw 'Testes de ingestão e cálculos falharam.' }
    Write-Host 'Verificações e testes da fase 1 concluídos.'
}
finally { Pop-Location }
