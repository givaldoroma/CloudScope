#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)][ValidateSet('Tenancy')][string]$Scope,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [string]$Store = 'data/oci-lab/store',
    [ValidateRange(1, 4)][int]$MaxFiles = 2
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
$storePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
$collector = Get-CollectorPython
$python = Get-ProjectPython
$arguments = @((Join-Path $root 'collector/cli.py'), '--profile', $Profile)
$auditArguments = @((Join-Path $root 'backend/cloudscope_cli.py'), 'audit-csv-capture')
$manifestPath = Join-Path $storePath 'manifest.json'
if (Test-Path -LiteralPath $manifestPath) {
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $accountHash = if ($manifest.PSObject.Properties.Name -contains 'account_hash') {
        $manifest.account_hash
    } else {
        $algorithm = [Security.Cryptography.SHA256]::Create()
        try { ([BitConverter]::ToString($algorithm.ComputeHash([Text.Encoding]::UTF8.GetBytes($manifest.tenant_id)))).Replace('-', '').ToLowerInvariant() }
        finally { $algorithm.Dispose() }
    }
    $arguments += @('--expected-account-hash', $accountHash)
    $auditArguments += @('--expected-account-hash', $accountHash)
}
$captureRoot = Join-Path (Split-Path $storePath -Parent) 'csv-validation/captures'
$arguments += @('reports-download', '--scope', 'tenancy', '--max-files', $MaxFiles, '--output', $captureRoot)
Push-Location $root
try {
    Write-Host "Baixando até $MaxFiles relatórios completos mais recentes por data de criação do objeto, para auditoria privada."
    $response = & $collector @arguments
    if ($LASTEXITCODE -ne 0) { $response | Write-Output; throw 'Captura incompleta; nenhuma base financeira publicada.' }
    $capture = ($response -join [Environment]::NewLine) | ConvertFrom-Json
    Write-Host 'Conferindo todas as linhas, Decimal, soma inteira e Parquet. Arquivos com impedimentos devem ser recusados pelo importador.'
    & $python @auditArguments $capture.capture
    $validationExit = $LASTEXITCODE
    if ($validationExit -eq 2) {
        Write-Host 'Auditoria concluída com impedimentos. Consulte o relatório privado; os arquivos bloqueados não foram publicados como base financeira.'
    } elseif ($validationExit -ne 0) { throw 'A auditoria não foi concluída. Preserve a captura para diagnóstico.' }
    else { Write-Host 'Arquivos selecionados validados, com totais reconciliados e reimportação sem duplicação em bases de teste.' }
    exit $validationExit
}
finally { Pop-Location }
