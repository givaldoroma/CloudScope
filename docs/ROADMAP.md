# Roteiro de evolução

Cada fase termina com documentação atualizada e uma entrega verificável. Somente a fase 0 foi iniciada. Nenhum módulo OCI foi implementado.

| Fase | Objetivo e entrega concreta | Verificação de conclusão | Estado |
| --- | --- | --- | --- |
| 0 | Diagnosticar ambiente, proteger arquivos locais, documentar e conectar GitHub | Scripts locais aprovados, autor confirmado, commit e push conferidos | Base local verificada, autoria e remoto configurados; autorização `workflow` concluída |
| 1 | Gerar exemplo reproduzível e importar CSV/CSV.GZ para Parquet | Totais reconciliados, repetição sem duplicação, erros de validação testados | Planejado |
| 2 | Consultar via DuckDB/FastAPI e exibir painel React | Total, evolução, serviços, filtros e tabela validados; preparar/iniciar/verificar/encerrar seguindo README | Planejado |
| 3 | Coletar dados OCI com SDK Python e diagnóstico CLI | Consultas somente leitura com regiões, compartimentos e falhas de acesso identificados | Planejado |
| 4 | Inventariar recursos e CDB/PDB | Origem dos metadados identificada; acesso SQL separado e nunca presumido | Planejado |
| 5 | Créditos, contratos e projeções | Origens, fórmulas, moedas e premissas verificáveis | Planejado |
| 6 | Entregas independentes de backups, segurança, auditoria e redes | Critérios definidos antes de cada módulo | Planejado |
| 7 | Consolidar portfólio e versões | Demo pública, capturas fictícias e instruções reproduzíveis | Planejado |

## Fase atual: 0

- Objetivo: obter uma base organizada e verificável antes de escrever a aplicação.
- Entrega local: documentação, licença, `.gitignore`, diagnóstico e verificação PowerShell, workflow de verificação inicial.
- Depende do usuário: nenhuma ação adicional para publicar esta base. Autoria, repositório público e permissão `workflow` confirmados.
- Comandos atuais: os três passos do README.
- Verificação: `scripts/Verify.ps1`; após o envio, conferir histórico e execução no GitHub Actions.
- Documentação: todos os arquivos listados no README.
- Próximo passo: conferir o envio e o workflow no GitHub; depois inspecionar o esquema da fonte para a fase 1.

## Limite da primeira versão funcional

A primeira versão inclui as fases 1 e 2: exemplo pequeno e reproduzível, ingestão validada, consulta DuckDB, API e dashboard local com total, evolução, distribuição por serviço, filtros por período/serviço/região/compartimento e tabela dos registros filtrados. Deve funcionar sem credenciais, impedir duplicação e oferecer scripts de preparação, início, verificação e encerramento. Esses scripts serão criados quando houver aplicação executável.

Ao iniciar cada fase, registrar versões compatíveis consultadas em documentação oficial, dependências do usuário, comandos completos e critérios de aceite. A publicação estática será preparada quando houver um painel demonstrável.
