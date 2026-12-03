Set-StrictMode -Version Latest

function Get-ProjectPython {
    $root = Split-Path $PSScriptRoot -Parent
    $relative = if ($env:OS -eq 'Windows_NT') { '.venv/Scripts/python.exe' } else { '.venv/bin/python' }
    $python = Join-Path $root $relative
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw 'Ambiente virtual ausente. Execute scripts/Setup.ps1 primeiro.'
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
