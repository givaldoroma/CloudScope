param(
    [Parameter(Mandatory = $true)][string]$File,
    [Parameter(Mandatory = $true)][string]$SourceId,
    [Parameter(Mandatory = $true)][ValidateSet('synthetic', 'observed', 'partial')][string]$Kind,
    [string]$Store = 'data/client/store',
    [ValidateSet('oci-proprietary-v1', 'oci-proprietary-v2')][string]$Profile = 'oci-proprietary-v1'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
# Resolve os caminhos antes de mudar de diretório: relativo à pasta de quem chamou.
$inputPath = (Resolve-Path -LiteralPath $File).Path
$storePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
Invoke-CloudScope inspect $inputPath --profile $Profile
Invoke-CloudScope import $inputPath --store $storePath --source-id $SourceId --kind $Kind --profile $Profile
Invoke-CloudScope summary --store $storePath
