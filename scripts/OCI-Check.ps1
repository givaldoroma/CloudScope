#requires -Version 5.1
param([string]$ConfigFile)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
$python = Get-ProjectPython
$userDirectory = [Environment]::GetFolderPath('UserProfile')
if (Get-Command oci -ErrorAction SilentlyContinue) {
    $cliVersion = & oci --version
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível consultar a versão da OCI CLI.' }
    Write-Host "OCI CLI: $cliVersion"
}
else { Write-Warning 'OCI CLI não encontrada. O diagnóstico dos arquivos continuará sem instalar ferramentas.' }
$arguments = @('-m', 'cloudscope.oci_profiles', 'inspect')
if ($ConfigFile) { $arguments += @('--config', $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ConfigFile)) }
else {
    $arguments += @('--config', (Join-Path $userDirectory '.oci/config'))
    $arguments += @('--config', (Join-Path $userDirectory '.oci/cloudscope/config'))
}
Push-Location (Join-Path $root 'backend')
try {
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Falha na inspeção local dos perfis.' }
}
finally { Pop-Location }
Write-Host 'Nenhuma chave ou token foi lido. Autenticação e permissões IAM ainda não foram verificadas.'
