#requires -Version 5.1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$statePath = Join-Path $root '.runtime/server.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Host 'Nenhuma instância registrada do CloudScope.'; return }
$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
$server = Get-Process -Id $state.pid -ErrorAction SilentlyContinue
if ($server) {
    if ($server.StartTime.ToUniversalTime().Ticks.ToString() -ne $state.start_ticks) {
        throw 'O identificador foi reutilizado por outro processo. Nenhum processo será encerrado.'
    }
    Stop-Process -Id $server.Id -ErrorAction Stop
    $server.WaitForExit(5000) | Out-Null
}
Remove-Item -LiteralPath $statePath
Write-Host 'CloudScope encerrado. Os dados locais foram preservados.'
