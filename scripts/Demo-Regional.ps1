#requires -Version 5.1
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    Invoke-CloudScope regional-demo --output data/demo-regional
    Write-Host 'Exemplo regional fictício: duas regiões com dados, uma consulta vazia e uma não consultada.'
    Write-Host 'Para abrir, encerre a instância atual e use Start.ps1 -Store data/demo-regional/store.'
}
finally { Pop-Location }
