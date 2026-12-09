# Fase 4C — Cobertura regional em pequenos lotes

## O que muda

O inventário pode ser ampliado por região sem perder snapshots já coletados. Compute/volumes e bancos/CDB/PDB mantêm folhas regionais validadas e uma visão consolidada própria. O fluxo é somente leitura na OCI, sem SQL remoto, alteração de IAM, criação de recursos ou habilitação de regiões.

Cada lote tem no máximo três regiões; o padrão é duas, processadas sequencialmente. A descoberta IAM identifica as regiões READY antes de consultar os módulos. Perfis, custos e catálogos existentes devem pertencer à mesma conta. Credenciais ficam no coletor separado; a aplicação apenas valida capturas e consulta Parquet local.

## Executar em três passos

No PowerShell, dentro da pasta do projeto. Neste computador:

```powershell
Set-Location 'C:\Users\Givaldo\Documents\ChatGPT\CloudScope'
```

1. Execute OCI-Login e conclua login/MFA se a sessão estiver expirada. Uma sessão ainda renovável pode usar OCI-Refresh.
2. Consulte as regiões READY em lotes de duas:

```powershell
.\scripts\OCI-RegionalSync.ps1 -Scope Tenancy -BatchSize 2
```

3. Abra Inventário ou Bancos e CDB/PDB e confira Cobertura regional. Se necessário, recarregue a página com Ctrl+F5. O botão de região na matriz aplica o recorte correspondente.

Sem RefreshExisting, snapshots válidos e com última tentativa concluída são reutilizados; isso permite ampliar regiões ainda não coletadas. Para renovar também os já existentes:

```powershell
.\scripts\OCI-RegionalSync.ps1 -Scope Tenancy -BatchSize 2 -RefreshExisting
```

Use `-Regions sa-santiago-1,sa-vinhedo-1` para limitar o escopo e `-Modules inventory` ou `-Modules databases` para um módulo. Profile e Store devem ser próprios de cada cliente. O valor padrão all consulta somente as regiões READY já inscritas; não presume autorização de outra conta. O operador precisa confirmar a autorização da tenancy antes da primeira execução sem vínculo local.

## Retomada e autenticação

Cada execução guarda `plan.json`, `run.json`, capturas e `coverage-summary.txt` em `data/<conta>/regional-runs/<id>/`, ignorados pelo Git. O checkpoint é atualizado após cada combinação região/módulo. Regiões concluídas não precisam ser consultadas novamente ao retomar.

Se houver falha de autenticação, o coletor interrompe as consultas seguintes e preserva o progresso. Após login/MFA, informe o caminho run.json exibido pela execução:

```powershell
$regionalRun = Read-Host 'Caminho completo do run.json privado'
.\scripts\OCI-RegionalSync.ps1 -Scope Tenancy -ResumeRun $regionalRun
```

O checkpoint precisa ter a mesma conta, pasta e regiões atualmente READY. Não copie checkpoints ou sessões do laboratório para o cliente. Falha regional não relacionada à autenticação é registrada e as outras regiões continuam. Erros de validação/publicação ficam também em `regional-backend-error.local.json`, dentro da pasta privada da conta.

## Significado da cobertura

| Situação | Interpretação |
| --- | --- |
| Consultado com dados | Snapshot disponível para os tipos acessíveis naquele escopo |
| Consulta vazia | A busca concluiu e não retornou objetos; não comprova ausência de recursos na conta |
| Detalhes pendentes | Objetos observados no índice/listagem têm campos ou consultas de detalhe não corroborados |
| Snapshot anterior | Uma tentativa recente não concluiu; o último snapshot válido da região permanece visível |
| Acesso negado | Tentativa sem snapshot válido retornou HTTP 403; verificar operações/permissões |
| Consulta indisponível | Falha sem snapshot válido; 404 não distingue ausência de objeto de falta de autorização |
| Não consultado / em andamento | Ainda não existe resultado concluído para a região; contagens permanecem nulas |

Cada linha mostra registros, detalhes confirmados, data do snapshot e última tentativa. Uma região com acesso negado ou sem consulta não vira zero. Ao selecionar uma região sem snapshot, a API retorna contagens nulas; outras regiões continuam disponíveis. Um snapshot anterior conserva sua data original, sem parecer uma coleta recente.

O horário de atualização do conjunto é a publicação local da consolidação. As datas dos dados podem diferir entre regiões e ficam na matriz e no detalhe de cada registro. Contagens globais abrangem somente os snapshots observados, incluindo os explicitamente retidos. O produto continua sem garantia de completude da tenancy, por permissões, indexação, tipos e sincronização das APIs.

## Preservação e limites

Na primeira execução, snapshots legados são copiados/divididos por região e o manifesto anterior é arquivado. Os Parquets antigos não são movidos ou apagados. Folhas ficam em `<módulo>/regions/<região>/`, com manifesto e última tentativa próprios. Cada folha continua passando pelas validações existentes de hash, campos, provas de consulta, vínculos e reconciliação integral.

A consolidação lê somente folhas compatíveis com conta, tipo, perfil, contagem e região. Os valores relidos do Parquet consolidado devem coincidir com a união dos dados validados. O manifesto raiz é trocado atomicamente, com histórico imutável. Falha de publicação preserva a visão anterior. Publicar a mesma combinação de folhas reutiliza os dados, sem duplicar registros.

Limites de cada captura regional permanecem os anteriores: mil registros e limites de paginação, tamanho e campos. A consolidação aceita até 64 regiões e 64 mil registros validados, sem remover os limites do coletor. Não há cura automática de dados, limpeza de histórico ou soma de snapshots antigos. Mudanças no conjunto de resultados não comprovam exclusões na OCI.

Depois de convertido, o catálogo raiz usa um perfil regional próprio e não aceita importação legada que apagaria regiões. Os scripts OCI-Inventory e OCI-Databases detectam esse formato e encaminham a atualização ao fluxo regional, preservando as demais regiões. Código anterior rejeita o perfil novo em vez de tratá-lo como uma coleta comum; registre o commit validado e mantenha cópia privada da base antes de testar um downgrade.

## Teste sem OCI

O publicador gera cobertura fictícia com duas regiões com dados, uma consulta vazia e uma não consultada. Os exemplos continuam com oito recursos de Compute/volumes e dez registros de bancos. Nenhuma captura real ou configuração OCI é lida para gerar esses arquivos.

Uma demonstração local separada pode ser preparada assim:

```powershell
.\scripts\Demo-Regional.ps1
.\scripts\Stop.ps1
.\scripts\Start.ps1 -Store .\data\demo-regional\store
```

Os testes verificam migração, preservação de regiões, erro sem zerar dados, snapshot retido com data antiga, consulta vazia versus não consultada, conta/região inválidas, falha de publicação, interrupção por autenticação e retomada sem repetir regiões concluídas.

## Estado da validação

O PR #7 foi consolidado antes da ampliação. O laboratório executou os módulos nas regiões READY em lotes pequenos, com checkpoints, detalhes não confirmados e consultas vazias registrados. As contagens, identificadores, datas e evidências reais permanecem somente na pasta privada. Créditos, projeções, backups e a pendência financeira CSV não são alterados por este bloco.
