#requires -Version 5.1
param(
    [ValidatePattern('^[a-z][a-z0-9]*(?:-[a-z0-9]+)+-\d+$')][string]$Region = 'us-ashburn-1',
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB',
    [switch]$Preview
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
if ($Profile -eq 'DEFAULT') { throw 'Escolha um perfil separado; DEFAULT não será alterado.' }
$root = Split-Path $PSScriptRoot -Parent
$userDirectory = [Environment]::GetFolderPath('UserProfile')
$configFile = Join-Path $userDirectory '.oci/cloudscope/config'
$tokenDir = Join-Path $userDirectory '.oci/cloudscope/sessions'
if ($Preview) {
    Write-Host "Prévia: login temporário no perfil $Profile, região de autenticação $Region."
    Write-Host 'Configuração e tokens ficarão em .oci/cloudscope na sua pasta de usuário, fora do Git.'
    Write-Host 'O perfil DEFAULT não será alterado. Nenhum login foi iniciado.'
    return
}
if (-not (Get-Command oci -ErrorAction SilentlyContinue)) { throw 'OCI CLI ausente. Execute OCI-Check.ps1 para conferir os pré-requisitos.' }
$python = Get-ProjectPython
Push-Location (Join-Path $root 'backend')
try {
    & $python -m cloudscope.oci_profiles prepare-session --config $configFile --tokens $tokenDir
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar os arquivos privados da sessão.' }
}
finally { Pop-Location }
Write-Host "Confirme sua conta de laboratório no navegador. Perfil: $Profile."
Write-Host 'O login e o MFA devem ser concluídos por você diretamente com a Oracle.'
# O config-file explícito também evita carregar um DEFAULT antigo com chave ausente.
& oci --config-file $configFile session authenticate --config-location $configFile --token-location $tokenDir --profile-name $Profile --region $Region
if ($LASTEXITCODE -ne 0) { throw 'O login não foi concluído. Não houve confirmação de acesso à OCI.' }
Write-Host 'Login concluído. O próximo passo é validar a sessão e as permissões de consulta.'
Write-Host 'Não compartilhe o conteúdo dos arquivos de chave, configuração ou token.'
