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
$bankStore = Join-Path (Split-Path $costStore -Parent) 'databases'
$regionalManifest = Join-Path $bankStore 'manifest.json'
if ((Test-Path -LiteralPath $regionalManifest) -and ((Get-Content -LiteralPath $regionalManifest -Raw | ConvertFrom-Json).PSObject.Properties.Name -contains 'regional_mode')) {
    & (Join-Path $PSScriptRoot 'OCI-RegionalSync.ps1') -Scope $Scope -Profile $Profile -Regions $Regions -Modules databases -Store $costStore -RefreshExisting
    return
}
$collector = Get-CollectorPython
$python = Get-ProjectPython
$arguments = @((Join-Path $root 'collector/cli.py'), '--profile', $Profile)
$importArguments = @((Join-Path $root 'backend/cloudscope_cli.py'), 'import-databases', '--store', $bankStore)
$bound = $null
$paths = @((Join-Path $costStore 'manifest.json'))
foreach ($name in @('inventory','databases')) {
    $folder = Join-Path (Split-Path $costStore -Parent) $name
    $paths += @((Join-Path $folder 'manifest.json'),(Join-Path $folder 'last-attempt.json'))
}
foreach ($path in $paths) {
    if (-not (Test-Path -LiteralPath $path)) { continue }
    $manifest = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    $account = if ($manifest.PSObject.Properties.Name -contains 'account_hash') { $manifest.account_hash } else {
        $algorithm = [Security.Cryptography.SHA256]::Create()
        try { ([BitConverter]::ToString($algorithm.ComputeHash([Text.Encoding]::UTF8.GetBytes($manifest.tenant_id)))).Replace('-', '').ToLowerInvariant() }
        finally { $algorithm.Dispose() }
    }
    if ($bound -and $bound -ne $account) { throw 'As bases locais pertencem a contas diferentes. Use outra pasta.' }
    $bound = $account
}
if ($bound) {
    $arguments += @('--expected-account-hash', $bound)
    $importArguments += @('--expected-account-hash', $bound)
}
$arguments += @('databases','--scope','tenancy','--output',(Join-Path $bankStore 'captures'),'--regions') + $Regions
Push-Location $root
try {
    Write-Host 'Consultando bancos, CDBs e PDBs pelas APIs OCI. Padrão: home region; sem SQL.'
    $result = & $collector @arguments
    if ($LASTEXITCODE -ne 0) { $result | Write-Output; throw 'Coleta de bancos não concluída. A base anterior foi preservada.' }
    $capture = ($result -join [Environment]::NewLine) | ConvertFrom-Json
    & $python @importArguments $capture.capture
    if ($LASTEXITCODE -ne 0) { throw 'Publicação de bancos não concluída. Veja o diagnóstico; o snapshot anterior foi preservado.' }
    Write-Host 'Inventário de bancos atualizado. Confira Bancos e CDB/PDB, vínculos e cobertura no painel.'
}
finally { Pop-Location }
