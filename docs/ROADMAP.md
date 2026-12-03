# Roteiro de evolução

Cada fase termina com documentação atualizada e uma entrega verificável. Fase 0 concluída; fase 1 implementada e testada localmente, com revisão e testes hospedados no GitHub. Nenhuma coleta OCI foi implementada.

| Fase | Objetivo e entrega concreta | Verificação de conclusão | Estado |
| --- | --- | --- | --- |
| 0 | Diagnosticar ambiente, proteger arquivos locais, documentar e conectar GitHub | Scripts locais aprovados, autor confirmado, commit e push conferidos | Concluída: base publicada; resultados das verificações disponíveis no Actions |
| 1 | Gerar exemplo reproduzível e importar CSV/CSV.GZ para Parquet | Totais reconciliados, repetição sem duplicação, erros de validação testados | Implementado e testado localmente; resultados hospedados no Actions |
| 2 | Consultar via DuckDB/FastAPI e exibir painel React | Total, evolução, serviços, filtros e tabela validados; preparar/iniciar/verificar/encerrar seguindo README | Planejado |
| 3 | Coletar dados OCI com SDK Python e diagnóstico CLI | Consultas somente leitura com regiões, compartimentos e falhas de acesso identificados | Planejado |
| 4 | Inventariar recursos e CDB/PDB | Origem dos metadados identificada; acesso SQL separado e nunca presumido | Planejado |
| 5 | Créditos, contratos e projeções | Origens, fórmulas, moedas e premissas verificáveis | Planejado |
| 6 | Entregas independentes de backups, segurança, auditoria e redes | Critérios definidos antes de cada módulo | Planejado |
| 7 | Consolidar portfólio e versões | Demo pública, capturas fictícias e instruções reproduzíveis | Planejado |

## Fase 0: concluída

- Objetivo: obter uma base organizada e verificável antes de escrever a aplicação.
- Entrega local: documentação, licença, `.gitignore`, diagnóstico e verificação PowerShell, workflow de verificação inicial.
- Depende do usuário: nenhuma ação adicional para publicar esta base. Autoria, repositório público e permissão `workflow` confirmados.
- Comandos atuais: os três passos do README.
- Verificação: `scripts/Verify.ps1`; após o envio, conferir histórico e execução no GitHub Actions.
- Documentação: todos os arquivos listados no README.
- Próximo passo: iniciar a fase 1 pela inspeção do esquema da fonte e definição do exemplo fictício reproduzível.

## Fase atual: 1

- Objetivo: transformar um arquivo de custos validado em dados consultáveis, sem depender de OCI.
- Entrega: gerador fictício, identificação OCI/FOCUS, perfil restrito OCI, Parquet, manifesto e resumo DuckDB.
- Depende do usuário: reproduzir o teste seguindo os três comandos do README; nenhum dado ou credencial de cliente é necessário.
- Comandos atuais: `scripts/Setup.ps1`, `scripts/Demo.ps1`, `scripts/Test.ps1`.
- Verificação: 84 registros, USD 1333.50000000, repetição sem duplicação e testes aprovados; CI Windows/Linux.
- Documentação: README, DATA, ARCHITECTURE, REPLICATION, PHASE1-VALIDATION, DIAGNOSTICO, TROUBLESHOOTING e CHANGELOG atualizados.
- Limite explícito: correções sinalizadas pela fonte são recusadas; formato real do cliente ainda não foi validado.
- Próximo passo: fase 2, API FastAPI e dashboard React/TypeScript com filtros.

## Limite da primeira versão funcional

A primeira versão inclui as fases 1 e 2: exemplo pequeno e reproduzível, ingestão validada, consulta DuckDB, API e dashboard local com total, evolução, distribuição por serviço, filtros por período/serviço/região/compartimento e tabela dos registros filtrados. Deve funcionar sem credenciais, impedir duplicação e oferecer scripts de preparação, início, verificação e encerramento. Esses scripts serão criados quando houver aplicação executável.

Ao iniciar cada fase, registrar versões compatíveis consultadas em documentação oficial, dependências do usuário, comandos completos e critérios de aceite. A publicação estática será preparada quando houver um painel demonstrável.
