#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)][ValidateSet('Tenancy')][string]$Scope,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [string]$Store = 'data/oci-lab/store'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    $workspace = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
    $bound = Invoke-CloudScope regional-account --workspace $workspace | ConvertFrom-Json
    if (-not $bound.account_hash) { throw 'Vincule primeiro a conta por custos ou inventário; não reutilize dados de outro cliente.' }
    $config = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.oci/cloudscope/config'
    $collector = Get-CollectorPython
    $output = Join-Path (Split-Path $workspace -Parent) 'finance/captures'
    $json = & $collector collector/cli.py --config-file $config --profile $Profile --expected-account-hash $bound.account_hash finance --scope tenancy --output $output
    if ($LASTEXITCODE -ne 0) {
        try {
            $failure = $json | ConvertFrom-Json
            if (-not $failure -or $failure.status -ne 'failed' -or -not $failure.code) { throw 'Diagnóstico inválido.' }
        }
        catch { $failure = @{ status = 'failed'; code = 'CollectorUnavailable'; http_status = $null } }
        $failurePath = Join-Path (Split-Path $workspace -Parent) 'finance/collector-error.local.json'
        $null = New-Item -ItemType Directory -Path (Split-Path $failurePath -Parent) -Force
        [System.IO.File]::WriteAllText($failurePath, ($failure | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding($false)))
        Invoke-CloudScope finance-failure $failurePath --workspace $workspace
        throw 'Consulta financeira não concluída. Snapshot anterior preservado; confira sessão e diagnóstico privado.'
    }
    $capture = $json | ConvertFrom-Json
    Invoke-CloudScope import-finance $capture.capture --workspace $workspace
    Write-Host 'Catálogo financeiro local atualizado. Valores por linha, moedas separadas; documento jurídico não verificado.'
}
finally { Pop-Location }
