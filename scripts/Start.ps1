#requires -Version 5.1
param([string]$Store = 'data/demo/store', [ValidateRange(1024, 65535)][int]$Port = 8000)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    $python = Get-ProjectPython
    if (-not (Test-Path -LiteralPath 'frontend/dist/index.html')) { throw 'Frontend não preparado. Execute scripts/Setup.ps1.' }
    $storePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Store)
    if (-not $PSBoundParameters.ContainsKey('Store') -and (-not (Test-Path -LiteralPath (Join-Path $storePath 'manifest.json')) -or -not (Test-Path -LiteralPath (Join-Path (Split-Path $storePath -Parent) 'inventory/manifest.json')) -or -not (Test-Path -LiteralPath (Join-Path (Split-Path $storePath -Parent) 'databases/manifest.json')) -or -not (Test-Path -LiteralPath (Join-Path (Split-Path $storePath -Parent) 'backups/manifest.json')) -or -not (Test-Path -LiteralPath (Join-Path (Split-Path $storePath -Parent) 'finance/manifest.json')))) {
        & (Join-Path $PSScriptRoot 'Demo.ps1')
    }
    $runtime = Join-Path $root '.runtime'
    $null = New-Item -ItemType Directory -Path $runtime -Force
    $statePath = Join-Path $runtime 'server.json'
    if (Test-Path -LiteralPath $statePath) {
        $old = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
        $previous = Get-Process -Id $old.pid -ErrorAction SilentlyContinue
        if ($previous -and $previous.StartTime.ToUniversalTime().Ticks.ToString() -eq $old.start_ticks) {
            if ($old.port -ne $Port -or $old.store -ne $storePath) { throw 'CloudScope já está ativo com outra porta ou base. Execute Stop.ps1 antes de trocar.' }
            Write-Host "CloudScope já está ativo: http://127.0.0.1:$($old.port)"
            return
        }
    }
    $instance = [Guid]::NewGuid().ToString('N')
    $arguments = @(('"' + (Join-Path $root 'backend/run_server.py') + '"'), '--port', "$Port", '--store', ('"' + $storePath + '"'), '--instance-id', $instance)
    $options = @{ FilePath = $python; ArgumentList = $arguments; WorkingDirectory = $root; PassThru = $true;
        RedirectStandardOutput = (Join-Path $runtime 'server.stdout.log'); RedirectStandardError = (Join-Path $runtime 'server.stderr.log') }
    if ($env:OS -eq 'Windows_NT') { $options.WindowStyle = 'Hidden' }
    $server = Start-Process @options
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($server.HasExited) { throw 'O servidor encerrou ao iniciar. Confira .runtime/server.stderr.log; a porta pode estar em uso.' }
        try {
            $health = Get-CloudScopeHealth -Port $Port
            if ($health.instance_id -eq $instance) { $ready = $true; break }
        }
        catch { }
        Start-Sleep -Milliseconds 300
    }
    if (-not $ready) {
        if (-not $server.HasExited) { $server.Kill() }
        throw 'CloudScope não respondeu no prazo. Confira .runtime/server.stderr.log.'
    }
    @{ pid = $server.Id; port = $Port; store = $storePath; instance_id = $instance;
        start_ticks = $server.StartTime.ToUniversalTime().Ticks.ToString() } |
        ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding utf8
    Write-Host "CloudScope iniciado: http://127.0.0.1:$Port"
    Write-Host 'Abra o endereço no navegador. Para encerrar: .\scripts\Stop.ps1'
}
finally { Pop-Location }
