$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    Invoke-CloudScope generate --output data/demo/input
    Invoke-CloudScope inspect data/demo/input/oci-demo-v1.csv
    Invoke-CloudScope import data/demo/input/oci-demo-v1.csv --store data/demo/store --source-id demo-v1 --kind synthetic
    # O conteúdo descompactado é o mesmo: esta importação deve ser um no-op.
    Invoke-CloudScope import data/demo/input/oci-demo-v1.csv.gz --store data/demo/store --source-id demo-v1 --kind synthetic
    Invoke-CloudScope summary --store data/demo/store
    Write-Host 'Demonstração concluída. Esperado: 84 registros, USD 1333.50000000, tipo synthetic.'
    Write-Host 'Não há servidor nesta fase. Todos os processos terminam ao concluir os comandos.'
}
finally { Pop-Location }
