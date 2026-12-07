param([switch]$BackendOnly)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    & (Join-Path $PSScriptRoot 'Verify.ps1')
    $python = Get-ProjectPython
    & $python -m unittest discover -s backend/tests -t backend -v
    if ($LASTEXITCODE -ne 0) { throw 'Testes de ingestão e cálculos falharam.' }
    if (-not $BackendOnly) {
        & $python backend/export_demo.py
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar o conjunto fictício dos testes.' }
        Push-Location (Join-Path $root 'frontend')
        try {
            & npm run test
            if ($LASTEXITCODE -ne 0) { throw 'Testes dos filtros e cálculos do frontend falharam.' }
            & npm run build
            if ($LASTEXITCODE -ne 0) { throw 'Verificação TypeScript ou build falhou.' }
            & npm run build:demo
            if ($LASTEXITCODE -ne 0) { throw 'Build da demonstração estática falhou.' }
        }
        finally { Pop-Location }
    }
    Write-Host 'Verificações e testes do CloudScope concluídos.'
}
finally { Pop-Location }
