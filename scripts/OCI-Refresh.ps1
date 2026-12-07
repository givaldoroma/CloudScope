#requires -Version 5.1
param([ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$Profile = 'CLOUDSCOPE_LAB')
$ErrorActionPreference = 'Stop'
$userDirectory = [Environment]::GetFolderPath('UserProfile')
$configFile = Join-Path $userDirectory '.oci/cloudscope/config'
if (-not (Test-Path -LiteralPath $configFile)) { throw 'Sessão não configurada. Execute scripts/OCI-Login.ps1.' }
if (-not (Get-Command oci -ErrorAction SilentlyContinue)) { throw 'OCI CLI não encontrada.' }
& oci --config-file $configFile --profile $Profile --auth security_token session refresh
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível renovar. Se a sessão expirou, execute OCI-Login.ps1 e conclua o MFA.' }
Write-Host 'Sessão temporária renovada com a mesma identidade. Nenhuma permissão IAM foi ampliada.'
