Set-StrictMode -Version Latest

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
