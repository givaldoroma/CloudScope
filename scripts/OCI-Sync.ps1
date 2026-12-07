#requires -Version 5.1
param(
    [ValidatePattern('^\d{4}-\d{2}-\d{2}$')][string]$Day,
    [Parameter(Mandatory = $true)][ValidateSet('Tenancy')][string]$Scope,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [string]$Store = 'data/oci-lab/store'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
$storePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
if (-not $Day) { $Day = [DateTime]::UtcNow.AddDays(-2).ToString('yyyy-MM-dd') }
$collector = Get-CollectorPython
$python = Get-ProjectPython
$arguments = @((Join-Path $root 'collector/cli.py'), '--profile', $Profile)
$manifestPath = Join-Path $storePath 'manifest.json'
if (Test-Path -LiteralPath $manifestPath) {
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    if ($manifest.profile -ne 'oci-usage-api-v1') { throw 'A base selecionada usa outra fonte. Use uma pasta separada para a API OCI.' }
    $arguments += @('--expected-account-hash', $manifest.account_hash)
}
$captureRoot = Join-Path (Split-Path $storePath -Parent) 'captures'
$arguments += @('costs', '--scope', 'tenancy', '--day', $Day, '--output', $captureRoot)
Push-Location $root
try {
    Write-Host "Consultando custos de toda a conta autorizada, dia UTC $Day. Dados tratados como parciais."
    $result = & $collector @arguments
    if ($LASTEXITCODE -ne 0) { $result | Write-Output; throw 'Coleta OCI não concluída. A base anterior foi preservada.' }
    $capture = ($result -join [Environment]::NewLine) | ConvertFrom-Json
    Write-Host "Captura recebida: $($capture.rows) agrupamentos. Validando contra a consulta de referência."
    & $python backend/cloudscope_cli.py import-usage-api $capture.capture --store $storePath
    if ($LASTEXITCODE -ne 0) { throw 'Captura recusada pela validação. Não foram somadas revisões ou fontes diferentes.' }
    & $python backend/cloudscope_cli.py summary --store $storePath
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao consultar a base publicada.' }
    Write-Host 'Consulta e importação concluídas. Para abrir esta base, encerre a instância atual e use Start.ps1 -Store data/oci-lab/store.'
}
finally { Pop-Location }
