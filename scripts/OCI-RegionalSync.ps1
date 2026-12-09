#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)][ValidateSet('Tenancy')][string]$Scope,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [string[]]$Regions = @('all'),
    [ValidateSet('inventory','databases','backups')][string[]]$Modules = @('inventory','databases'),
    [ValidateRange(1,3)][int]$BatchSize = 2,
    [string]$Store = 'data/oci-lab/store',
    [switch]$RefreshExisting,
    [string]$ResumeRun
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
$workspacePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
$python = Get-ProjectPython
$collector = Get-CollectorPython
$arguments = @((Join-Path $root 'collector/cli.py'),'--profile',$Profile)
$binding = & $python (Join-Path $root 'backend/cloudscope_cli.py') regional-account --workspace $workspacePath
if ($LASTEXITCODE -ne 0) { throw 'As bases locais não têm um vínculo de conta consistente.' }
$account = ($binding -join [Environment]::NewLine) | ConvertFrom-Json
if ($account.account_hash) { $arguments += @('--expected-account-hash',$account.account_hash) }
$arguments += @('regional','--scope','tenancy','--workspace',$workspacePath,'--app-python',$python,'--batch-size',"$BatchSize",'--regions') + $Regions + @('--modules') + $Modules
if ($RefreshExisting) { $arguments += '--refresh-existing' }
if ($ResumeRun) { $arguments += @('--resume',(Resolve-Path -LiteralPath $ResumeRun).Path) }
Push-Location $root
try {
    Write-Host "Inventário em lotes sequenciais de até $BatchSize regiões. Somente leitura; sem SQL remoto."
    Write-Host 'Regiões com snapshot válido são preservadas. Use RefreshExisting para consultá-las novamente.'
    & $collector @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Execução encerrada com pendências. Consulte run.json e a cobertura; snapshots anteriores foram preservados.' }
    Write-Host 'Execução concluída. Confira a matriz regional, datas e detalhes não confirmados no painel.'
}
finally { Pop-Location }
