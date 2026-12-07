Set-StrictMode -Version Latest

function Get-CloudScopeHealth {
    param([Parameter(Mandatory = $true)][int]$Port)
    # HttpClient funciona no Windows PowerShell 5.1 e no PowerShell 7.
    # A consulta de loopback não usa proxy, sem alterar a configuração do sistema.
    Add-Type -AssemblyName System.Net.Http
    $handler = New-Object System.Net.Http.HttpClientHandler
    $handler.UseProxy = $false
    $client = New-Object System.Net.Http.HttpClient($handler)
    $client.Timeout = [TimeSpan]::FromSeconds(2)
    try {
        $json = $client.GetStringAsync("http://127.0.0.1:$Port/api/health").GetAwaiter().GetResult()
        return ($json | ConvertFrom-Json)
    }
    finally { $client.Dispose() }
}

function Get-ProjectPython {
    $root = Split-Path $PSScriptRoot -Parent
    $relative = if ($env:OS -eq 'Windows_NT') { '.venv/Scripts/python.exe' } else { '.venv/bin/python' }
    $python = Join-Path $root $relative
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw 'Ambiente virtual ausente. Execute scripts/Setup.ps1 primeiro.'
    }
    return $python
}

function Get-CollectorPython {
    $root = Split-Path $PSScriptRoot -Parent
    $relative = if ($env:OS -eq 'Windows_NT') { '.venv-oci/Scripts/python.exe' } else { '.venv-oci/bin/python' }
    $python = Join-Path $root $relative
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw 'Coletor OCI ausente. Execute scripts/Setup-OCI.ps1 com Python 3.13 disponível.'
    }
    return $python
}

function Invoke-CloudScope {
    $python = Get-ProjectPython
    & $python (Join-Path (Split-Path $PSScriptRoot -Parent) 'backend/cloudscope_cli.py') @args
    if ($LASTEXITCODE -ne 0) { throw 'CloudScope encerrou com erro. Leia a mensagem acima.' }
}

function Invoke-ProjectGit {
    # Contorna somente configurações injetadas incompletas, sem alterar arquivos Git.
    $originalCount = [Environment]::GetEnvironmentVariable('GIT_CONFIG_COUNT', 'Process')
    $malformed = $false
    $count = 0
    if ([int]::TryParse($originalCount, [ref]$count) -and $count -gt 0) {
        for ($i = 0; $i -lt $count; $i++) {
            if ($null -eq [Environment]::GetEnvironmentVariable("GIT_CONFIG_KEY_$i", 'Process')) {
                $malformed = $true
                break
            }
        }
    }
    try {
        if ($malformed) { $env:GIT_CONFIG_COUNT = '0' }
        & git @args
    }
    finally {
        [Environment]::SetEnvironmentVariable('GIT_CONFIG_COUNT', $originalCount, 'Process')
    }
}
