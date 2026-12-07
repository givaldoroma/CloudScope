#requires -Version 5.1
param([string]$Store = 'data/oci-lab/store', [switch]$Compartments)
$ErrorActionPreference = 'Stop'
$storePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
$path = Join-Path $storePath 'manifest.json'
if (-not (Test-Path -LiteralPath $path)) { Write-Host 'Nenhuma coleta SDK publicada nesta base. Isso não representa custo zero.'; return }
$manifest = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
if ($manifest.profile -ne 'oci-usage-api-v1') { throw 'Esta base não pertence ao coletor de custos OCI.' }
$connection = $manifest.connection
Write-Host "Fonte: OCI Cost Analysis. Região principal: $($connection.home_region). Dados parciais."
Write-Host 'Regiões inscritas (não equivalem a inventário consultado em cada região):'
$connection.subscribed_regions | Select-Object region,home,status | Format-Table -AutoSize
Write-Host 'Operações efetivamente executadas e respectivos endpoints:'
$connection.operations | Select-Object operation,region,status,http_status,code | Format-Table -AutoSize
if ($Compartments) {
    $latest = $manifest.imports | Where-Object { $_.active -ne $false } | Sort-Object imported_at -Descending | Select-Object -First 1
    $coveragePath = [System.IO.Path]::GetFullPath((Join-Path $storePath ($latest.raw + '/coverage.json')))
    $prefix = $storePath.TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
    if (-not $coveragePath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'Caminho de cobertura fora da base.' }
    $coverage = Get-Content -LiteralPath $coveragePath -Raw | ConvertFrom-Json
    Write-Host 'Compartimentos retornados pelo IAM com ACCESSIBLE; permissões por serviço não foram presumidas:'
    $coverage.compartments | Select-Object name,state,id | Sort-Object name | Format-Table -AutoSize
}
