$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    Write-Host "PowerShell: $($PSVersionTable.PSVersion)"
    foreach ($name in @('git', 'gh', 'py', 'node', 'npm', 'oci')) {
        if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
            Write-Warning "$name ausente. Nenhuma instalação foi feita."
            continue
        }
        switch ($name) {
            'git' {
                Invoke-ProjectGit --version
                $author = Invoke-ProjectGit config --get user.name
                $email = Invoke-ProjectGit config --get user.email
                Write-Host "Nome para commits configurado: $([bool]$author)"
                Write-Host "E-mail para commits configurado: $([bool]$email)"
                $remote = Invoke-ProjectGit remote
                Write-Host "Remoto configurado: $([bool]$remote)"
            }
            'gh' {
                (& gh --version | Select-Object -First 1) | Write-Host
                & gh auth status *> $null
                Write-Host "Autenticação GitHub válida: $($LASTEXITCODE -eq 0)"
            }
            'py' { & py -3.14 --version }
            default { & $name --version }
        }
    }
    Write-Host 'Diagnóstico concluído. Nenhuma ferramenta instalada ou credencial exibida.'
}
finally { Pop-Location }
