# Revisar fatos de proteção antes de replicar

O relatório organiza fatos do snapshot de backups em um JSON privado. Não consulta OCI, não altera bancos/políticas e não define metas de proteção. O bloco inicial do módulo foi consolidado no PR #9; esta revisão complementa sua conferência antes de usar no cliente.

## Executar

1. Para dados atuais, autentique a mesma conta autorizada com `scripts/OCI-Login.ps1` e atualize com `scripts/OCI-Backups.ps1 -Scope Tenancy -BatchSize 2`. O login é necessário somente para essa atualização cloud.
2. Gere a revisão a partir da base local:

```powershell
.\scripts\Review-Backups.ps1
```

3. Confira `data/oci-lab/reviews/backups.review.json`. Comece por `source.collected_at`, pelas datas de cada região e por `summary.by_lifecycle.available`; depois examine os registros que contêm `findings`. Não publique esse arquivo.

Use `-Store data/<cliente>/store` e uma identidade própria para o cliente. O destino padrão acompanha a pasta da base. `-Output` aceita um arquivo JSON próprio; não substitui manifestos, checkpoints ou um arquivo existente que não seja uma revisão da mesma conta/tipo. Arquivos reais dentro do projeto devem ficar em `data/`. A publicação do relatório é atômica e limitada a 32 MiB.

## O que conferir

| Código | Fato observado | Conferência humana |
| --- | --- | --- |
| AUTOMATIC_BACKUP_DISABLED | Flag retornada como falsa | Verificar se a desativação é intencional e se há rotina alternativa |
| HISTORY_EMPTY | Listagem concluiu sem registros | Conferir no serviço e nas fontes de backup utilizadas pelo ambiente |
| LATEST_RECORD_FAILED | Registro com início mais recente está FAILED | Conferir sua data, o estado atual do banco e eventos posteriores |
| CONFIGURATION_UNAVAILABLE / HISTORY_UNAVAILABLE | Consulta não corroborada | Revisar cobertura e operação negada; não concluir ausência de proteção |
| HISTORY_SUMMARY_UNKNOWN | Há histórico, mas o último registro não pode ser identificado | Conferir os campos e horários retornados, sem inventar uma data |
| POLICY_UNAVAILABLE | Política vinculada sem consulta confirmada | Confirmar vínculo e leitura autorizada da política |
| PDB_PARENT_UNCONFIRMED | Referência do CDB não corroborada | Revisar o inventário e o vínculo antes de associar proteção ao PDB |

Cada entidade é contada uma vez em `entities_with_findings`. Uma entidade pode ter vários fatos; `finding_counts` não deve ser somado como quantidade de bancos. PDBs com referência herdada não duplicam achados do CDB. Flag automática nula em Autonomous Database não é tratada como desativação.

Os bancos consultados diretamente ficam separados em AVAILABLE, STOPPED, TERMINATED/TERMINATING e outros/desconhecidos. O grupo representa o estado do banco observado na API, sem inferir se o ambiente é de produção. AVAILABLE não confirma o estado dos nós nem a abertura dos PDBs. Falhas antigas de bancos encerrados não viram falhas atuais dos bancos AVAILABLE.

## Cobertura e datas

O relatório percorre todas as páginas do catálogo local. Se o snapshot mudar durante a leitura, a geração é recusada, preservando o relatório anterior. O JSON retém a versão e as datas da fonte, observações por entidade/região e a situação da última tentativa.

`generated_at` é o horário de geração, não uma nova observação OCI. `source.age_seconds` informa a diferença desde a data da fonte; não aplica um prazo de atualização nem presume RPO. Horário da fonte no futuro deixa a idade nula e solicita revisão de relógio. Regiões sem snapshot ou com snapshot anterior aparecem em `coverage_findings`.

Sem snapshot válido, contagens ficam nulas. Uma região sem alvos no inventário não comprova ausência de backups retidos ou externos. Backups de outros serviços, Recovery Service, RMAN e bancos excluídos continuam fora da garantia de completude, conforme [BACKUPS](BACKUPS.md).

## Critério para seguir

O responsável pelo ambiente precisa registrar se a desativação é esperada, quais fontes alternativas existem e quais metas de RPO/RTO/retenção foram acordadas. A aplicação não responde essas perguntas a partir de uma flag ou de um estado ACTIVE. A revisão permanece `not_evaluated` para conformidade e `restore_tested=false`.

Uma execução de restauração exige plano e autorização próprios, fora deste fluxo somente leitura. Para replicar o código, registre o commit aprovado, valide primeiro a demonstração e configure credenciais/dados exclusivos do cliente. Não copie relatórios ou sessões do laboratório.
