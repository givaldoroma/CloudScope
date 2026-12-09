#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)][ValidateSet('Tenancy')][string]$Scope,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [string[]]$Regions = @('all'),
    [ValidateRange(1,3)][int]$BatchSize = 2,
    [string]$Store = 'data/oci-lab/store',
    [switch]$UseExistingInventory
)
$ErrorActionPreference = 'Stop'
$modules = if ($UseExistingInventory) { @('backups') } else { @('databases','backups') }
& (Join-Path $PSScriptRoot 'OCI-RegionalSync.ps1') -Scope $Scope -Profile $Profile -Regions $Regions -Modules $modules -BatchSize $BatchSize -Store $Store -RefreshExisting
