# Validação da fase 1

## Critérios e evidências

| Critério | Verificação | Referência |
| --- | --- | --- |
| Exemplo reproduzível | Gerador e teste do conteúdo | 84 linhas; CSV e GZ estáveis |
| Inspecionar antes de importar | Comando inspect | OCI proprietário reconhecido; FOCUS identificado e recusado |
| Validar entrada | Testes de esquema, valores e períodos | Inválidos recusados antes de publicar |
| Converter e reconciliar | Releitura do Parquet | Contagem e totais iguais aos registros novos da fonte |
| Consultar com DuckDB | Demo.ps1 | 84 linhas, USD 1333.50000000, tipo synthetic |
| Não duplicar conteúdo | CSV, cópia renomeada e GZ | Reimportação não altera valores |
| Sobreposição | Arquivos com referências comuns | Idênticas descontadas; divergentes recusadas |
| Moedas e negativos | Decimais com oito casas | Moedas separadas; sinal preservado |
| Publicação atômica | Falha simulada no manifesto | Fotografia anterior preservada; retry publica uma vez |
| Ausência e cobertura | Base inexistente e tipo partial | Nulos para ausência; completude desconhecida |
| Reprodução pelo Git | REPLICATION e CI | Mesmos scripts em cópia limpa |

## Ambiente

Referência local: Windows, PowerShell 7.6.9, Python 3.14.2 x64 e DuckDB 2.0.1. Dependência instalada somente na `.venv`. Os 22 testes de ingestão e cálculos passaram localmente. A CI usa Windows Server 2025 e Ubuntu 24.04 com Python 3.14.2, sem credenciais OCI; consulte o resultado da revisão em Actions. As imagens do sistema têm versão fixada porque Ubuntu 26.04, selecionado por ubuntu-latest na primeira execução, não oferece esse patch do Python.

O esquema foi definido após consulta à documentação oficial OCI e inspeção do cabeçalho e primeiras linhas do exemplo fictício. Nenhum CSV real foi fornecido. O perfil restrito não representa certificação para qualquer relatório Oracle.

## Limites

Correções marcadas pela fonte são recusadas. Não há coleta OCI, API, interface gráfica, projeções ou validação com cliente. Limite de 32 MiB descompactados e 100.000 registros por arquivo. Nenhum zero é criado para intervalos ausentes; mínimo/máximo não provam cobertura contínua.

O contrato reproduzível é o conteúdo CSV, esquema e resultados dos cálculos. Hash de Parquet e metadados de importação podem variar entre versões/plataformas e execuções.
