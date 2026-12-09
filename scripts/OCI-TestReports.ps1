#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)][ValidateSet('Tenancy')][string]$Scope,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [string]$Store = 'data/oci-lab/store'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
$storePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
$arguments = @((Join-Path $root 'collector/cli.py'), '--profile', $Profile)
$manifestPath = Join-Path $storePath 'manifest.json'
if (Test-Path -LiteralPath $manifestPath) {
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    if (-not $manifest.account_hash) { throw 'A base não identifica a conta. Use outra pasta para o diagnóstico.' }
    $arguments += @('--expected-account-hash', $manifest.account_hash)
}
$arguments += @('reports', '--scope', 'tenancy')
$python = Get-CollectorPython
Push-Location $root
try {
    Write-Host 'Testando ListObjects e GetObject na home region. Amostra de até 64 KiB; nenhuma importação ou alteração na OCI.'
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Acesso completo aos CSVs não confirmado. Veja o diagnóstico acima; a base de custos foi preservada.' }
    Write-Host 'Listagem e download da amostra confirmados. Isso não valida completude, linhas ou totais do relatório.'
}
finally { Pop-Location }
