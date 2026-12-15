# Bloco 6A — Backups e políticas dos bancos

Consulta somente leitura do plano de controle OCI. Não cria backups, não restaura bancos, não modifica retenção/IAM e não executa SQL remoto. O PR #8 de cobertura regional foi consolidado antes deste bloco. A pendência de importação financeira CSV continua independente.

## Interpretar os resultados

| Informação | O que demonstra | Limite |
| --- | --- | --- |
| Automático configurado | Flag explícita de GetDatabase | Não comprova execução nem restauração; nulo é desconhecido |
| Histórico retornado | Registros de ListBackups ou ListAutonomousDatabaseBackups | Pode não abranger todas as fontes, regiões ou bancos excluídos |
| Último registro | Backup com início mais recente da listagem concluída | Pode estar FAILED ou CREATING |
| Último ACTIVE | Maior horário de fim entre registros ACTIVE retornados | Estado da API, sem teste de integridade/restauração |
| is_restorable | Indicador informado para um backup autônomo | Não é um restore executado pelo CloudScope |
| Referência do CDB | Configuração e último ACTIVE do pai vinculado ao PDB confirmado | Não cria histórico ou quantidade de backups independentes do PDB |
| Pai não confirmado | Vínculo ou detalhe de PDB não corroborado | Não significa PDB sem backup |

O recorte inclui todos os estados retornados pelo inventário, inclusive TERMINATED; filtre pelo estado para avaliar os bancos de interesse. Registros FAILED históricos não são um diagnóstico de falha atual.

Não há meta de RPO/RTO nem retenção esperada cadastrada. O painel não classifica bancos como conformes, protegidos ou recuperáveis. `restore_tested` permanece falso; metas permanecem nulas. A configuração ADB não fornece a mesma flag automática do Database: o campo fica desconhecido. A propriedade de retenção ADB, agendamento de longo prazo, janela de recuperação e retenção da política DBRS são campos separados.

## Consultar em três passos

Dentro do projeto, no PowerShell:

1. Se a sessão expirou, execute `scripts/OCI-Login.ps1` e conclua login/MFA da conta autorizada.
2. Execute a coleta em lotes sequenciais de duas regiões:

```powershell
.\scripts\OCI-Backups.ps1 -Scope Tenancy -BatchSize 2
```

3. Inicie a base da mesma conta e abra **Backups e proteção**. Confira a matriz regional, filtre por base/tipo e abra um banco para comparar configuração e histórico. Atualizar na tela relê dados locais; não dispara consultas cloud.

O script atualiza primeiro o inventário de bancos de cada região e depois consulta seus alvos. Pode limitar com `-Regions sa-saopaulo-1,us-ashburn-1`. `-UseExistingInventory` reutiliza folhas de inventário cuja última descoberta concluiu, conservando a data de origem. Profile e Store devem ser próprios de cada cliente. Não reutilize credenciais, dados ou checkpoints do laboratório.

A base privada padrão é `data/oci-lab/store`. Se o painel já estava aberto durante atualização do código, execute Stop e Start com o mesmo Store. O processo de retomada por run.json está em [REGIONAL](REGIONAL.md#retomada-e-autenticação); os módulos de backup também usam esse checkpoint.

## Fontes e limites

Alvos vêm exclusivamente do snapshot validado de bancos da mesma conta/região. A coleta executa GetDatabase, GetAutonomousDatabase e GetAutonomousContainerDatabase; lista histórico para Database e AutonomousDatabase. O contêiner autônomo fornece contexto de configuração, sem inventar histórico próprio. GetProtectionPolicy é usado somente quando a configuração retorna um identificador explícito DBRS. Não são enumeradas políticas sem vínculo nem todo o Recovery Service.

Uma consulta vazia significa **sem alvos no inventário**. Não comprova inexistência de backups de bancos excluídos, RMAN, destinos externos, Recovery Service, outros serviços ou tipos não inventariados. Nesta entrega, o catálogo de Recovery Service não é exaustivo.

ListBackups não oferece ordenação temporal nesta interface do SDK. O coletor percorre toda a paginação limitada antes de calcular totais/último registro: até dez páginas de cem por banco, mil registros por banco, cinco mil históricos por região, mil entidades e 8 MiB por captura. Paginação repetida, proprietário divergente, duplicação ou limite excedido produz diagnóstico incompleto, sem transformar amostra em total ou zero.

Falha de configuração ou histórico impede substituir o snapshot regional válido anterior. Falha opcional de GetProtectionPolicy conserva configuração/histórico consultados, deixa a política desconhecida e aparece como pendência. HTTP 401 interrompe as próximas consultas; 403/404 não comprovam ausência de backup. PDBs só herdam referência quando o detalhe e o pai estão corroborados no inventário.

Os arquivos de entrada preservam a data e hash do inventário utilizado. Importação valida conta, origem, campos permitidos, proprietário de cada backup, resumo contra histórico e herança do CDB. Todos os valores são reconciliados após gravar Parquet. Manifestos são publicados atomicamente e regiões anteriores são preservadas. Histórico completo fica privado; o painel exibe até vinte registros por detalhe.

Credenciais ficam somente no processo SDK. A captura usa lista explícita de campos; não serializa o objeto inteiro de configuração/destino, que pode conter senhas, proxy ou parâmetros de wallet. Apenas tipos de destino, vínculo da política e indicador de bloqueio são preservados.

## Acessos no cliente

Valide primeiro as permissões já existentes e a autorização do escopo. O coletor não cria políticas. Um administrador deve conceder somente as operações necessárias, limitando compartimentos conforme o contrato.

Para o histórico clássico, `inspect db-backups` cobre ListBackups. GetProtectionPolicy requer `read recovery-service-policy`, apenas se existir vínculo DBRS e o acesso ainda faltar. Não conceda manage/use para executar este módulo. GetDatabase e APIs Autonomous continuam dependentes dos acessos de inventário; confirme o recurso e a operação negada antes de propor uma política. Não existe requisito de acesso SQL ou senha de banco para esta tela.

Referências Oracle: [políticas do Base Database](https://docs.oracle.com/en/cloud/paas/base-database/guide/policy-details.html), [permissões de protection policy](https://docs.oracle.com/en-us/iaas/recovery-service/doc/protection-recovery-service-policy.html), [API Python DatabaseClient](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/database/client/oci.database.DatabaseClient.html) e [modelo AutonomousDatabase](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/database/models/oci.database.models.AutonomousDatabase.html).

## Testar sem OCI e replicar

Para organizar os fatos já coletados, execute `scripts/Review-Backups.ps1`. O [roteiro de revisão](BACKUP-REVIEW.md) separa bancos AVAILABLE de encerrados, preserva datas e identifica informações não confirmadas em um relatório JSON privado, sem novas consultas OCI.

`scripts/Demo.ps1` gera seis entidades inteiramente fictícias de proteção, incluindo backup FAILED mais recente que ACTIVE, automático desativado, flag ADB desconhecida, política negada e PDB sem pai confirmado. O publicador cria esse conjunto em diretório temporário sem ler a base real. Testes cobrem paginação, dados sensíveis excluídos, erro sem zero, retenção do snapshot e herança sem duplicar contagens.

Antes de usar no cliente, valide o exemplo, selecione o commit aprovado, recrie as dependências fixadas e configure uma identidade própria com leitura autorizada. Registre a abrangência das fontes e as metas de negócio antes de propor avaliação de conformidade. Este bloco não autoriza nem realiza teste de restauração.
