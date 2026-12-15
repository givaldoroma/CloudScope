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
        'scripts/Diagnose.ps1', 'scripts/Common.ps1', '.github/workflows/checks.yml',
        'scripts/Setup.ps1', 'scripts/Demo.ps1', 'scripts/Import-Costs.ps1', 'scripts/Test.ps1',
        'requirements.txt', 'backend/cloudscope_cli.py', 'backend/cloudscope/ingest.py',
        'backend/cloudscope/demo.py', 'backend/cloudscope/formats.py',
        'backend/tests/test_ingest.py', 'docs/REPLICATION.md', 'docs/PHASE1-VALIDATION.md',
        'requirements.lock.txt', 'requirements-dev.txt', 'backend/cloudscope/analytics.py',
        'backend/cloudscope/api.py', 'backend/run_server.py', 'backend/export_demo.py',
        'backend/tests/test_api.py', 'frontend/package.json', 'frontend/package-lock.json',
        'frontend/src/App.tsx', 'frontend/src/analytics.ts', 'frontend/src/styles.css',
        'frontend/tests/analytics.test.ts', 'scripts/Start.ps1', 'scripts/Stop.ps1', 'docs/PHASE2.md',
        '.github/workflows/pages.yml', 'backend/cloudscope/oci_profiles.py',
        'backend/tests/test_oci_profiles.py', 'scripts/OCI-Check.ps1', 'scripts/OCI-Login.ps1',
        'docs/OCI-ONBOARDING.md', 'scripts/Setup-OCI.ps1', 'scripts/OCI-Sync.ps1',
        'scripts/OCI-Status.ps1', 'scripts/OCI-Refresh.ps1', 'scripts/Test-OCI.ps1',
        'collector/oci_reader.py', 'collector/cli.py', 'collector/tests/test_reader.py',
        'requirements-oci.txt', 'requirements-oci.lock.txt', 'backend/cloudscope/usage_api.py',
        'backend/tests/test_usage_api.py', 'scripts/OCI-TestReports.ps1',
        'collector/cost_reports.py', 'collector/tests/test_cost_reports.py',
        'collector/csv_download.py', 'collector/tests/test_csv_download.py',
        'backend/cloudscope/csv_audit.py', 'backend/tests/test_csv_v2.py', 'scripts/OCI-ValidateCsv.ps1',
        'docs/CSV-VALIDATION.md', 'docs/PHASE4.md', 'collector/inventory_reader.py',
        'collector/tests/test_inventory_reader.py', 'backend/cloudscope/inventory.py',
        'backend/cloudscope/inventory_demo.py', 'backend/tests/test_inventory.py',
        'frontend/src/inventory.ts', 'frontend/src/InventoryPanel.tsx',
        'frontend/tests/inventory.test.ts', 'scripts/OCI-Inventory.ps1',
        'docs/DATABASES.md', 'collector/database_reader.py', 'collector/tests/test_database_reader.py',
        'backend/cloudscope/databases.py', 'backend/cloudscope/database_demo.py', 'backend/tests/test_databases.py',
        'frontend/src/databases.ts', 'frontend/src/DatabasePanel.tsx', 'frontend/tests/databases.test.ts', 'scripts/OCI-Databases.ps1',
        'docs/REGIONAL.md', 'backend/cloudscope/regional.py', 'backend/cloudscope/regional_demo.py', 'backend/tests/test_regional.py',
        'collector/regional_runner.py', 'collector/tests/test_regional_runner.py', 'frontend/src/regional.ts', 'frontend/src/RegionalCoverage.tsx',
        'frontend/tests/regional.test.ts', 'scripts/OCI-RegionalSync.ps1', 'scripts/Demo-Regional.ps1',
        'docs/BACKUPS.md', 'backend/cloudscope/backups.py', 'backend/cloudscope/backup_contract.py', 'backend/cloudscope/backup_demo.py',
        'backend/tests/test_backups.py', 'collector/backup_reader.py', 'collector/tests/test_backup_reader.py',
        'frontend/src/backups.ts', 'frontend/src/BackupPanel.tsx', 'frontend/tests/backups.test.ts', 'scripts/OCI-Backups.ps1',
        'backend/cloudscope/backup_review.py', 'backend/tests/test_backup_review.py',
        'scripts/Review-Backups.ps1', 'docs/BACKUP-REVIEW.md',
        'docs/PHASE5.md', 'collector/finance_reader.py', 'collector/tests/test_finance_reader.py',
        'backend/cloudscope/finance.py', 'backend/cloudscope/projections.py', 'backend/cloudscope/finance_demo.py', 'backend/cloudscope/finance_scenario.py',
        'backend/tests/test_finance.py', 'backend/tests/test_projections.py', 'frontend/src/finance.ts', 'frontend/src/FinancePanel.tsx',
        'frontend/tests/finance.test.ts', 'scripts/OCI-Finance.ps1'
    )
    foreach ($path in $required) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Arquivo ausente: $path" }
        if ((Get-Item -LiteralPath $path -Force).Length -eq 0) { throw "Arquivo vazio: $path" }
    }
    foreach ($script in (Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.ps1')) {
        $bytes = [System.IO.File]::ReadAllBytes($script.FullName)
        if ($bytes.Length -lt 3 -or $bytes[0] -ne 239 -or $bytes[1] -ne 187 -or $bytes[2] -ne 191) {
            throw "Salve $($script.Name) em UTF-8 com BOM para preservar os acentos no Windows PowerShell 5.1."
        }
        $tokens = $null
        $parseErrors = $null
        $null = [System.Management.Automation.Language.Parser]::ParseFile($script.FullName, [ref]$tokens, [ref]$parseErrors)
        if ($parseErrors.Count -gt 0) { throw "Sintaxe inválida em $($script.Name): $parseErrors" }
    }
    $privatePaths = @('.oci/config', '.aws/credentials', '.env', '.env.local',
        'private.pem', 'private.key', 'data/raw/source.csv.gz', 'export.csv',
        'costs.parquet', 'local.duckdb', 'local.duckdb.wal', 'logs/app.log', '.venv/pyvenv.cfg',
        'private-store/manifest.json', 'private-store/.write.lock', 'frontend/public/demo.json', 'frontend/public/inventory-demo.json', 'frontend/public/database-demo.json', 'frontend/public/backup-demo.json', 'frontend/public/finance-demo.json',
        'frontend/dist/index.html', 'frontend/dist-demo/index.html', '.runtime/server.json',
        'security_token', 'private/session.token', '.venv-oci/pyvenv.cfg')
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
    Write-Host 'Verificações dos arquivos e scripts concluídas.'
}
finally { Pop-Location }
