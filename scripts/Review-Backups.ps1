#requires -Version 5.1
param(
    [string]$Store = 'data/oci-lab/store',
    [string]$Output
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    $workspace = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
    if (-not $Output) { $Output = Join-Path (Split-Path $workspace -Parent) 'reviews/backups.review.json' }
    Invoke-CloudScope backup-review --workspace $workspace --output $Output
    Write-Host 'Revisão local gerada. Confira source.collected_at e observed_at de cada registro.'
    Write-Host 'As contagens de AVAILABLE, STOPPED e encerrados ficam separadas em summary.by_lifecycle.'
    Write-Host 'Não há avaliação de conformidade ou teste de restauração. Este comando não consulta a OCI.'
}
finally { Pop-Location }
