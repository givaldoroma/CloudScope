#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)][ValidateSet('Tenancy')][string]$Scope,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [string[]]$Regions = @('home'),
    [string]$Store = 'data/oci-lab/store'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
$costStore = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
$inventoryStore = Join-Path (Split-Path $costStore -Parent) 'inventory'
$regionalManifest = Join-Path $inventoryStore 'manifest.json'
if ((Test-Path -LiteralPath $regionalManifest) -and ((Get-Content -LiteralPath $regionalManifest -Raw | ConvertFrom-Json).PSObject.Properties.Name -contains 'regional_mode')) {
    & (Join-Path $PSScriptRoot 'OCI-RegionalSync.ps1') -Scope $Scope -Profile $Profile -Regions $Regions -Modules inventory -Store $costStore -RefreshExisting
    return
}
$collector = Get-CollectorPython
$python = Get-ProjectPython
$arguments = @((Join-Path $root 'collector/cli.py'), '--profile', $Profile)
$importArguments = @((Join-Path $root 'backend/cloudscope_cli.py'), 'import-inventory', '--store', $inventoryStore)
$boundAccount = $null
foreach ($manifestPath in @((Join-Path $costStore 'manifest.json'), (Join-Path $inventoryStore 'manifest.json'), (Join-Path $inventoryStore 'last-attempt.json'))) {
    if (-not (Test-Path -LiteralPath $manifestPath)) { continue }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $account = if ($manifest.PSObject.Properties.Name -contains 'account_hash') { $manifest.account_hash } else {
        $algorithm = [Security.Cryptography.SHA256]::Create()
        try { ([BitConverter]::ToString($algorithm.ComputeHash([Text.Encoding]::UTF8.GetBytes($manifest.tenant_id)))).Replace('-', '').ToLowerInvariant() }
        finally { $algorithm.Dispose() }
    }
    if ($boundAccount -and $boundAccount -ne $account) { throw 'Custos e inventário pertencem a contas diferentes. Use outra pasta.' }
    $boundAccount = $account
}
if ($boundAccount) {
    $arguments += @('--expected-account-hash', $boundAccount)
    $importArguments += @('--expected-account-hash', $boundAccount)
}
$arguments += @('inventory', '--scope', 'tenancy', '--output', (Join-Path $inventoryStore 'captures'), '--regions') + $Regions
Push-Location $root
try {
    Write-Host 'Consultando Compute, volumes de bloco e de boot. Padrão: home region; somente leitura.'
    $response = & $collector @arguments
    if ($LASTEXITCODE -ne 0) { $response | Write-Output; throw 'Coleta não concluída. O inventário anterior foi preservado.' }
    $capture = ($response -join [Environment]::NewLine) | ConvertFrom-Json
    & $python @importArguments $capture.capture
    if ($LASTEXITCODE -ne 0) { throw 'A tentativa não publicou um snapshot completo da busca. Veja o diagnóstico; a base anterior foi preservada.' }
    Write-Host 'Inventário local atualizado. No painel, selecione Inventário e confira a data, as regiões e a cobertura.'
}
finally { Pop-Location }
