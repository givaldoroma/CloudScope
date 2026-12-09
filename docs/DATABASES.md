# Fase 4B — Bancos, CDBs e PDBs pelas APIs OCI

## Entrega

A tela Bancos e CDB/PDB mostra metadados de Oracle Database gerenciados pelas APIs de Database: bancos Base Database/Exadata, PDBs, Autonomous Databases e Autonomous Container Databases. A coleta padrão usa a home region, com regiões adicionais selecionadas explicitamente. O escopo continua parcial por índice, permissões, tipos suportados e sincronização do plano de controle.

Não há conexão SQL com os bancos, uso de SYS/SYSTEM, download de wallet ou consulta a dados de aplicação. O SDK pode receber campos adicionais nas respostas, mas somente o contrato de metadados permitido é gravado. Senhas, carteiras, strings de conexão e tags arbitrárias não são persistidas nem enviadas ao frontend.

## Consultar e testar em três passos

No PowerShell, dentro da pasta clonada do CloudScope. Neste computador, use primeiro:

```powershell
Set-Location 'C:\Users\Givaldo\Documents\ChatGPT\CloudScope'
```

1. Se a sessão estiver expirada, execute `scripts/OCI-Login.ps1` e conclua login/MFA. Se ainda for renovável, OCI-Refresh pode manter a mesma identidade/permissões.
2. Consulte a conta autorizada pela API, inicialmente na home region:

```powershell
.\scripts\OCI-Databases.ps1 -Scope Tenancy
```

3. Inicie o painel na base da mesma conta e selecione Bancos e CDB/PDB:

```powershell
.\scripts\Stop.ps1
.\scripts\Start.ps1 -Store .\data\oci-lab\store
```

O endereço padrão é `http://127.0.0.1:8000`. Se o navegador estiver com uma versão anterior, recarregue com Ctrl+F5. No painel, filtre CDB ou PDB, selecione um contêiner para ver seus vínculos e abra um registro. Ver não confirmados limita a visão aos detalhes não corroborados; Mostrar todos restaura o recorte geral. Atualizar relê o snapshot local, sem fazer nova chamada à OCI.

No cliente, use `-Profile` e `-Store` próprios. Bancos ficam em `databases`, irmã da pasta financeira passada por Store. O script confere o vínculo de conta das bases existentes de custos, inventário e bancos antes de novas consultas. Na primeira execução sem bases, a identidade e a autorização para consultar a tenancy precisam ser confirmadas pelo operador. Não copie credenciais do laboratório.

`-Regions sa-saopaulo-1,us-ashburn-1` consulta regiões específicas READY inscritas; `-Regions all` seleciona todas as READY, aumentando o número de consultas. O comando não habilita regiões nem altera IAM.

## Descoberta e proveniência

SearchResources usa uma consulta fixa para `database`, `pluggabledatabase`, `autonomousdatabase` e `autonomouscontainerdatabase`. Cada item é confirmado pela operação Get correspondente. Para bancos do tipo Database, a versão vem de GetDbHome quando disponível, com status independente. O patch informado pelo recurso permanece em campo separado.

Os PDBs também são descobertos por ListPluggableDatabases, com database_id do banco pai e paginação controlada. Itens encontrados nessa listagem e na busca são deduplicados por região/identificador. Uma referência não é vinculada a um CDB apenas porque os nomes se parecem.

As regras são:

| Dado | Interpretação |
| --- | --- |
| Database.is_cdb = true | CDB confirmado pelo metadado explícito da API |
| Database.is_cdb = false | Não CDB confirmado; não é feita listagem PDB para esse banco |
| Database.is_cdb ausente | Classificação desconhecida, mesmo quando a listagem PDB veio vazia |
| AutonomousContainerDatabase com Get concluído | Tipo explícito de CDB autônomo |
| AutonomousDatabase | Tipo próprio; não é marcado automaticamente como não CDB ou PDB |
| PluggableDatabase.container_database_id | Vínculo fornecido pela API; pai pode não ter sido retornado no escopo |
| Estado OCI | lifecycle_state do plano de controle; AVAILABLE não é traduzido como banco aberto |
| Modo de abertura | open_mode informado pela API, quando presente; não é resultado de verificação SQL |
| Listagem PDB negada/incompleta | Quantidade permanece nula, nunca vira zero |

O indicador Bancos/contêineres exclui os registros PDB e inclui contêineres autônomos. CDBs confirmados são um subconjunto desse indicador; não se somam ambos para obter um total. A tela distingue PDBs observados e PDBs com detalhe confirmado. A contagem por CDB corresponde apenas à listagem OCI concluída para aquele banco, não a uma consulta interna de todos os contêineres Oracle.

O plano de controle e o índice têm atraso e visibilidade própria. A documentação Oracle descreve sincronização de PDBs criados manualmente por SQL e restrições de gerenciamento por versão. Isso não é resolvido por inferir dados nem por abrir uma conexão SQL automaticamente. Bancos externos registrados por outras famílias de APIs, bancos autogerenciados sem registro e CDB/PDB fora dessa visibilidade não são inventariados por este bloco.

## Falhas e preservação

Falha em Search ou paginação de PDBs impede trocar o snapshot ativo; a última tentativa fica registrada e os dados anteriores permanecem visíveis com a data original. Sem snapshot válido, a API retorna contagens nulas. Busca concluída sem resultados informa apenas que não foram retornados objetos acessíveis naquele escopo.

Uma falha de Get mantém o item observado no índice ou na listagem, com fonte explícita e detalhe não confirmado. HTTP 404 NotAuthorizedOrNotFound não distingue, sozinho, objeto inexistente de falta de autorização. O módulo não apaga, recria, abre ou fecha bancos/PDBs para resolver a falha. Se for necessário investigar um item, use o identificador e a operação exibidos nos detalhes/cobertura para conferir com o administrador na Console; não amplie permissões sem diagnóstico.

GetDbHome é contexto opcional: sua falha mantém a versão desconhecida e o diagnóstico visível, sem inventar versão com base no nome/patch de outro recurso. Vínculos e contagens não são completados com dados fictícios.

## Armazenamento e limites

Capturas completas ficam em `data/<conta>/databases/captures/<id>/`, com recursos, raízes Search, listas de filhos, operações e SHA-256. O importador valida colunas, tipos, provas das consultas, vínculos, contagens e hash. As linhas/campos relidos do Parquet devem coincidir integralmente antes da troca atômica do manifesto. Cada snapshot substitui a visão, sem somar histórico; repetição da mesma captura não duplica objetos e capturas antigas não substituem as mais recentes.

Limites: mil registros únicos por captura, dez páginas Search por região e dez páginas de cem PDBs por banco; descritor de até 2 MiB e recursos de até 8 MiB. Captura interrompida não tem descritor final. Falhas não são convertidas em inventário vazio.

`/api/databases` é uma rota GET local e paginada; lê apenas Parquet, sem credenciais ou chamadas à OCI. Filtros são parametrizados e incluem classificação, região, compartimento, contêiner, estado, confirmação e busca literal. Custos e inventário de Compute/volumes permanecem em bases próprias. As bases da mesma pasta de conta devem ter identidade compatível. Arquivos reais são recusados em diretórios públicos e permanecem ignorados pelo Git.

## IAM e validação

Primeiro teste as permissões existentes. Para Base Database, a referência Oracle consultada relaciona GetDatabase a DATABASE_INSPECT, GetDbHome a DB_HOME_INSPECT e List/GetPluggableDatabase a PLUGGABLE_DATABASE_INSPECT. Tipos autônomos têm famílias próprias. O administrador do cliente deve avaliar as operações efetivamente necessárias, o grupo/domínio e o escopo autorizado; nenhum script aplica políticas.

O laboratório confirmou consultas de bancos, versões e vínculos por API; um detalhe não confirmado permaneceu sinalizado sem ser tratado como exclusão. Nomes, identificadores, períodos e contagens reais permanecem nas evidências privadas.

O exemplo público/local gera dez registros inteiramente fictícios: dois CDBs clássicos, um banco não CDB, um banco de classificação desconhecida, três PDBs, dois autônomos e um CDB autônomo. São sete bancos/contêineres e três PDBs, com nove detalhes simulados como confirmados. O filtro CDB retorna três; demo-cdb-a reúne o CDB e dois PDBs. A publicação gera esse fixture do zero, sem ler capturas reais. Bancos reais não podem ser usados no modo estático.

Testes offline cobrem classificação desconhecida, vínculos inválidos, deduplicação, consultas sem confirmação, paginação incompleta, conta/hash/campos inválidos, isolamento, reimportação e publicação interrompida. As dependências existentes foram mantidas; aplicação e coletor continuam em ambientes Python separados. A versão 0.5.0 corresponde ao bloco 4B, não à fase de créditos/projeções.

## Referências

- [SDK DatabaseClient](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/database/client/oci.database.DatabaseClient.html)
- [Modelo Database e is_cdb](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/database/models/oci.database.models.Database.html)
- [PDBs e limites do plano de controle](https://docs.oracle.com/en/cloud/paas/base-database/guide/pdb-about.html)
- [Permissões Base Database](https://docs.oracle.com/en/cloud/paas/base-database/guide/policy-details.html)
