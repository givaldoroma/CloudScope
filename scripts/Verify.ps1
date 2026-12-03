$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git não encontrado.' }
    $required = @(
        'README.md', 'LICENSE', 'CHANGELOG.md', '.gitignore', '.gitattributes',
        'docs/ROADMAP.md', 'docs/ARCHITECTURE.md', 'docs/DATA.md',
        'docs/DIAGNOSTICO.md', 'docs/GITHUB.md', 'docs/TROUBLESHOOTING.md',
        'scripts/Diagnose.ps1', 'scripts/Common.ps1', '.github/workflows/checks.yml'
    )
    foreach ($path in $required) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Arquivo ausente: $path" }
        if ((Get-Item -LiteralPath $path -Force).Length -eq 0) { throw "Arquivo vazio: $path" }
    }
    foreach ($script in (Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.ps1')) {
        $tokens = $null
        $parseErrors = $null
        $null = [System.Management.Automation.Language.Parser]::ParseFile($script.FullName, [ref]$tokens, [ref]$parseErrors)
        if ($parseErrors.Count -gt 0) { throw "Sintaxe inválida em $($script.Name): $parseErrors" }
    }
    $privatePaths = @('.oci/config', '.aws/credentials', '.env', '.env.local',
        'private.pem', 'private.key', 'data/raw/source.csv.gz', 'export.csv',
        'costs.parquet', 'local.duckdb', 'local.duckdb.wal', 'logs/app.log', '.venv/pyvenv.cfg')
    foreach ($path in $privatePaths) {
        Invoke-ProjectGit check-ignore --no-index --quiet -- $path
        if ($LASTEXITCODE -ne 0) { throw "Caminho privado sem exclusão: $path" }
    }
    foreach ($path in $required) {
        Invoke-ProjectGit check-ignore --no-index --quiet -- $path
        if ($LASTEXITCODE -eq 0) { throw "Arquivo do projeto indevidamente ignorado: $path" }
        if ($LASTEXITCODE -gt 1) { throw "Falha ao conferir exclusão: $path" }
    }
    Invoke-ProjectGit diff --check
    if ($LASTEXITCODE -ne 0) { throw 'Git encontrou problemas no diff.' }
    Write-Host 'Verificações da fase 0 concluídas.'
}
finally { Pop-Location }
