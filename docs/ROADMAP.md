# Roteiro de evolução

Cada fase termina com documentação atualizada e uma entrega verificável. As fases 0–2 compõem a demonstração local; a fase 3 conecta custos reais por SDK com dados privados e cobertura identificada. Verificações e publicação fictícia estão no GitHub Actions.

| Fase | Objetivo e entrega concreta | Verificação de conclusão | Estado |
| --- | --- | --- | --- |
| 0 | Diagnosticar ambiente, proteger arquivos locais, documentar e conectar GitHub | Scripts locais aprovados, autor confirmado, commit e push conferidos | Concluída: base publicada; resultados das verificações disponíveis no Actions |
| 1 | Gerar exemplo reproduzível e importar CSV/CSV.GZ para Parquet | Totais reconciliados, repetição sem duplicação, erros de validação testados | Implementado e testado localmente; resultados hospedados no Actions |
| 2 | Consultar via DuckDB/FastAPI e exibir painel React | Total, evolução, serviços, filtros e tabela validados; preparar/iniciar/verificar/encerrar seguindo README | Implementado e testado; publicação estática automatizada |
| 3 | Coletar dados OCI com SDK Python e diagnóstico CLI | Consultas somente leitura com regiões, compartimentos e falhas de acesso identificados | Cost Analysis validado; acesso CSV corrigido e auditoria executada, com importação financeira bloqueada por moeda ausente/correções |
| 4 | Inventariar recursos e CDB/PDB | Origem dos metadados identificada; acesso SQL separado e nunca presumido | Blocos 4A e 4B: Compute/volumes e bancos/CDB/PDB por APIs, com coletores, Parquet, telas e exemplos fictícios; cobertura regional parcial |
| 5 | Créditos, contratos e projeções | Origens, fórmulas, moedas e premissas verificáveis | Bloco 5A implementado: catálogo OneSubscription e cenários fictícios; simulações reais e validação jurídica pendentes |
| 6 | Entregas independentes de backups, segurança, auditoria e redes | Critérios definidos antes de cada módulo | Bloco 6A implementado: configuração/histórico de backups somente leitura; restauração, metas e demais módulos pendentes |
| 7 | Consolidar portfólio e versões | Demo pública, capturas fictícias e instruções reproduzíveis | Planejado |

## Fase 0: concluída

- Objetivo: obter uma base organizada e verificável antes de escrever a aplicação.
- Entrega local: documentação, licença, `.gitignore`, diagnóstico e verificação PowerShell, workflow de verificação inicial.
- Depende do usuário: nenhuma ação adicional para publicar esta base. Autoria, repositório público e permissão `workflow` confirmados.
- Comandos atuais: os três passos do README.
- Verificação: `scripts/Verify.ps1`; após o envio, conferir histórico e execução no GitHub Actions.
- Documentação: todos os arquivos listados no README.
- Próximo passo: iniciar a fase 1 pela inspeção do esquema da fonte e definição do exemplo fictício reproduzível.

## Fase 1: concluída

- Objetivo: transformar um arquivo de custos validado em dados consultáveis, sem depender de OCI.
- Entrega: gerador fictício, identificação OCI/FOCUS, perfil restrito OCI, Parquet, manifesto e resumo DuckDB.
- Depende do usuário: reproduzir o teste seguindo os três comandos do README; nenhum dado ou credencial de cliente é necessário.
- Comandos atuais: `scripts/Setup.ps1`, `scripts/Demo.ps1`, `scripts/Test.ps1`.
- Verificação: 84 registros, USD 1333.50000000, repetição sem duplicação e testes aprovados; CI Windows/Linux.
- Documentação: README, DATA, ARCHITECTURE, REPLICATION, PHASE1-VALIDATION, DIAGNOSTICO, TROUBLESHOOTING e CHANGELOG atualizados.
- Limite explícito: correções sinalizadas pela fonte são recusadas; formato real do cliente ainda não foi validado.
- Próximo passo: fase 2, API FastAPI e dashboard React/TypeScript com filtros.

## Fase 2: concluída

- Objetivo: transformar os dados importados em um painel navegável e reproduzível pelo Git.
- Entrega: API somente leitura e painel com indicadores, gráficos, filtros, busca, paginação, detalhes e exportação.
- Depende do usuário: conferir a experiência no navegador; não precisa de credenciais ou dados de cliente.
- Comandos: `Setup.ps1` prepara; `Start.ps1` inicia; `Test.ps1` verifica; `Stop.ps1` encerra.
- Verificação: 84 registros/US$ 1.333,50 no exemplo; recorte de referência com 2 registros/US$ 21,00; testes Windows/Linux e builds normal/estático.
- Documentação: README, PHASE2, REPLICATION, arquitetura, dados, versões, problemas conhecidos e mudanças.
- Demonstração pública: build estático isolado da API, gerado apenas do exemplo fictício interno.
- Próximo passo: fase 3, configuração de consulta OCI, autenticação/IAM separados e cobertura de regiões/compartimentos.

## Fase 3: integração de custos

- Objetivo: habilitar consultas reais à conta de laboratório, com autenticação e IAM verificados separadamente.
- Entrega: perfis separados, autenticação temporária, SDK em Python 3.13 isolado, descoberta IAM, custos diários via Cost Analysis, reconciliação exata e revisão de snapshots em Parquet.
- Depende do usuário: login/MFA e confirmação do escopo; ambos foram feitos para o laboratório. Para outro ambiente, não reaproveitar as credenciais do laboratório.
- Comandos: `Setup-OCI.ps1` prepara; `OCI-Login.ps1` autentica; `OCI-Sync.ps1 -Scope Tenancy` coleta; `OCI-Status.ps1` mostra cobertura; `Test-OCI.ps1` testa sem OCI. `OCI-Refresh.ps1` renova uma sessão ainda renovável.
- Verificação: teste real de um dia no laboratório, totais exatos entre consulta detalhada/referência/Parquet e repetição sem duplicação; testes offline de revisões, precisão e isolamento de fontes.
- Limites: dados parciais, consulta da tenancy inteira explicitamente autorizada, sem inventário de recursos por região. O acesso a relatórios CSV é separado e sua falha não foi tratada como consumo zero.
- Documentação: OCI-ONBOARDING, arquitetura, dados, diagnóstico, reprodução, problemas conhecidos e mudanças atualizados.
- Próximo passo: fase 4, inventário de recursos e CDB/PDB em entrega própria, sem presumir acesso SQL.

## Fase 4A: Compute e volumes

- Entrega: descoberta regional por Search e detalhes por GetInstance/GetVolume/GetBootVolume, snapshots Parquet separados dos custos, tela Inventário e fixture público independente.
- Primeiro teste: home region do laboratório, sem alteração de IAM; demais regiões precisam de seleção explícita. Cobertura permanece parcial por índice, permissões, tipos e regiões.
- Comando: `scripts/OCI-Inventory.ps1 -Scope Tenancy`; consulte PHASE4.md para parâmetros, abertura do painel e conferência de acessos.
- Falha de Search preserva o snapshot anterior e registra a tentativa; falha de Get mantém o item como não confirmado, sem presumir capacidade ou ausência de recursos.
- Próximo bloco: metadados de bancos e CDB/PDB pelas APIs apropriadas; acesso SQL separado e nunca presumido.
- Pendência independente: CSVs reais da auditoria continuam bloqueados para uso financeiro, conforme CSV-VALIDATION.md.

## Fase 4B: bancos e vínculos CDB/PDB

- Entrega: descoberta por Search e listagens PDB, detalhes de Database/PDB/Autonomous e versões por Database Home, com classificação e vínculos explícitos, sem SQL remoto.
- Comando: `scripts/OCI-Databases.ps1 -Scope Tenancy`; abertura da tela e critérios em DATABASES.md.
- Falha de busca/listagem preserva o snapshot anterior; falha de Get mantém o item como não confirmado. Não se deduz não CDB de campo ausente nem de lista PDB vazia.
- Coleção, API, painel e fixture próprio ficam isolados dos custos e do inventário de Compute. O perfil de conta é conferido entre as bases.
- Próximas entregas: ampliar escopo/tipos conforme autorização e iniciar créditos/contratos/projeções como módulo próprio, com fontes e regras validadas. A pendência financeira CSV continua independente.

## Limite da primeira versão funcional

O bloco 4C amplia a cobertura em lotes regionais e mantém a preservação por região, com matriz de resultados e datas próprias. Veja REGIONAL.md. A execução regional do laboratório foi concluída sem alterações na OCI, mantendo detalhes não confirmados e limitações de completude explícitos. O bloco 6A de backups/proteção foi consolidado no PR #9; fontes e regras financeiras pendentes continuam separadas.

A primeira versão inclui as fases 1 e 2: exemplo pequeno e reproduzível, ingestão validada, consulta DuckDB, API e dashboard local com total, evolução, distribuição por serviço, filtros por período/serviço/região/compartimento e tabela dos registros filtrados. Funciona sem credenciais, impede duplicação e oferece scripts de preparação, início, verificação e encerramento. Limites do perfil de ingestão permanecem explícitos.

Ao iniciar cada fase, registrar versões compatíveis consultadas em documentação oficial, dependências do usuário, comandos completos e critérios de aceite. A publicação estática será preparada quando houver um painel demonstrável.

## Bloco 6A: proteção dos bancos

Antecipado por solicitação do responsável após a consolidação do PR #8. Veja [BACKUPS](BACKUPS.md): configuração, histórico e vínculos separados, sem SQL ou restauração. A fase 5 e a aprovação financeira CSV permanecem pendentes.

O bloco 6A.2 organiza fatos e lacunas por estado do banco para revisão humana, sem avaliar SLA ou executar correções. Veja [BACKUP-REVIEW](BACKUP-REVIEW.md). Após registrar a revisão do ambiente, o próximo bloco recomendado é especificar fontes e regras da fase 5; custos CSV continuam sujeitos à validação já documentada.

## Fase 5A: catálogo financeiro e cenários

PR #10 consolidado. Veja [PHASE5](PHASE5.md): assinaturas e linhas pela OCI, com dinheiro exato e origens identificadas. A opção do responsável é manter somente cenários fictícios nesta etapa. O próximo bloco depende de confirmar premissas e escopo para simulações reais; documentos jurídicos e CSV financeiro continuam independentes.
