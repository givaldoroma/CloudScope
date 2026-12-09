# Fase 4A — Inventário inicial de Compute e volumes

## Entrega e alcance

Inventário somente leitura de instâncias Compute, volumes de bloco e volumes de boot, em snapshots locais separados dos custos. O primeiro teste usa a home region; outras regiões inscritas podem ser selecionadas explicitamente. A tela Inventário mostra nomes, tipos, estados, região, compartimento e capacidade disponível, com filtros, busca, paginação, detalhes e cobertura.

Bancos e CDB/PDB estão no bloco 4B, documentado em DATABASES.md; este roteiro trata de Compute e volumes. Não há conexão SQL, consulta a dados de aplicação ou coleta de anexos de discos neste bloco. A pendência financeira dos CSVs permanece conforme CSV-VALIDATION.md e não é tratada como consumo zero ou liberação de faturamento.

## Fontes e consistência

O SDK usa `SearchResources` com a consulta fixa `query instance, volume, bootvolume resources` para descobrir recursos indexados acessíveis. Para cada item, confirma os detalhes por `GetInstance`, `GetVolume` ou `GetBootVolume`. Isso evita consultar todos os compartimentos vazios, mantendo explícita a dependência do índice.

Search tem consistência eventual e pode omitir recursos recentes ou inacessíveis. Um item sem confirmação da API permanece identificado como "Somente índice de busca", sem capacidade presumida. As contagens são de recursos observados no recorte, não o total comprovado da conta. Um estado TERMINATED retornado pela fonte não é removido silenciosamente.

Capacidade é metadado: shape, OCPUs e memória para Compute; tamanho em GB para volumes, conforme retornado pelas APIs. Não são métricas de uso nem cálculos de custo. Metadados de inicialização, user_data, tags arbitrárias, endereços de rede e respostas integrais dos serviços não são gravados pelo coletor.

## Testar em três passos

Execute no PowerShell, na pasta do projeto. Neste computador, primeiro use:

```powershell
Set-Location 'C:\Users\Givaldo\Documents\ChatGPT\CloudScope'
```

1. Se a sessão estiver expirada, execute `scripts/OCI-Login.ps1` e conclua login/MFA. Uma sessão ainda renovável pode usar OCI-Refresh.
2. Consulte a conta autorizada, inicialmente somente na home region:

```powershell
.\scripts\OCI-Inventory.ps1 -Scope Tenancy
```

3. Abra a base da mesma conta e selecione Inventário no menu:

```powershell
.\scripts\Stop.ps1
.\scripts\Start.ps1 -Store .\data\oci-lab\store
```

O endereço padrão é `http://127.0.0.1:8000`. Confira a data UTC, as regiões e a seção Regiões, fontes e acessos. O botão Atualizar relê o snapshot local; uma nova consulta à OCI é feita pelo script. Não é necessário executar OCI-Sync ou importar CSV para coletar inventário.

Em outro ambiente, use `-Profile` e `-Store` próprios. O inventário fica na pasta `inventory` irmã da pasta de custos informada por Store. Se não houver custos nessa conta, a tela de inventário funciona de modo independente. Uma base de custos existente ou um inventário/tentativa anterior vinculam a conta antes de novas chamadas; conta diferente exige outra pasta. O escopo do módulo atual é a tenancy autorizada, com visibilidade limitada pela identidade e pelas regiões selecionadas.

Para consultar outras regiões READY já inscritas:

```powershell
.\scripts\OCI-Inventory.ps1 -Scope Tenancy -Regions sa-saopaulo-1,us-ashburn-1
```

`-Regions all` seleciona todas as regiões READY retornadas pelo IAM e aumenta o número de consultas. Cada captura tem limite de mil recursos e dez páginas Search por região. O produto não habilita regiões, altera IAM ou cria recursos para completar uma consulta.

## Snapshots, falhas e isolamento

Uma captura concluída contém somente `resources.json`, hash SHA-256 e descritor de escopo/operações. O importador confere hash, colunas permitidas, IDs repetidos, tipos, regiões, capacidades e evidência de cada chamada de detalhe. Todas as linhas/campos são relidos do Parquet e comparados antes de trocar o manifesto.

Um novo snapshot substitui a visão anterior, preservando os Parquets históricos. Reimportar a mesma captura não duplica recursos; capturas mais antigas não substituem snapshots mais recentes. Não se somam snapshots ou custos com recursos de inventário.

Falha ou paginação incompleta em Search não publica uma visão parcial como se fosse uma busca concluída. O snapshot anterior permanece ativo e a última tentativa fica registrada separadamente. Se não houver snapshot válido, a API retorna contagens nulas e a tela informa que a consulta não foi concluída. Uma busca concluída sem resultados informa apenas que o índice não retornou recursos acessíveis naquele escopo.

Falha em uma chamada Get mantém o item do índice com origem e status explícitos, sem afirmar confirmação do serviço. A interface distingue recursos identificados e detalhes confirmados. Uma falha na publicação do manifesto mantém a visão anterior e a tentativa incompleta visível.

Arquivos reais ficam em `data/<conta>/inventory/`, ignorados pelo Git. Capturas/snapshots reais são recusados em diretórios públicos. A API `/api/inventory` lê apenas Parquet local, sem credenciais e sem chamadas à OCI. Se houver custos e inventário na mesma pasta de conta, o backend confere a identidade antes de exibir os dados.

## Permissões

Primeiro valide o acesso existente. No laboratório, as operações deste bloco responderam sem nova alteração de IAM. Para outra conta, o administrador deve verificar as permissões efetivas por operação e o domínio/grupo autorizado.

Segundo a referência Oracle consultada, `GetInstance` exige INSTANCE_READ e `GetVolume`/`GetBootVolume` exigem VOLUME_INSPECT. A descoberta IAM também usa as permissões já documentadas em OCI-ONBOARDING. Search respeita os acessos aos recursos; resultado vazio não comprova permissão em todos os compartimentos. Nenhum script aplica políticas automaticamente.

## Demonstração e verificações

`scripts/Demo.ps1` gera também oito recursos inteiramente fictícios: três instâncias, três volumes de bloco e dois de boot, em duas regiões e dois compartimentos. Os filtros Compute + sa-saopaulo-1 retornam duas instâncias; STOPPED retorna uma. O publicador gera `inventory-demo.json` somente desse fixture interno em diretório temporário, sem ler a base real. O modo público recusa dados que não sejam synthetic.

`Test.ps1` verifica backend, frontend e builds; `Test-OCI.ps1` verifica o coletor offline. São testados falhas de Search/Get, paginação repetida, snapshots sem duplicação, publicação interrompida, hash/conta/colunas inválidos, busca literal e bloqueio de tipos não autorizados. As dependências e versões existentes foram mantidas: aplicação Python 3.14/DuckDB e coletor Python 3.13/SDK OCI 2.193.0; nenhuma instalação global foi necessária.

O teste real confirma somente as operações, regiões e recursos registrados na captura privada. Os valores, IDs e nomes reais não fazem parte deste documento nem da demonstração pública.

## Fontes oficiais

- [Search: tipos suportados, alcance e consistência](https://docs.oracle.com/en-us/iaas/Content/Search/Concepts/queryoverview.htm)
- [Consultas estruturadas de exemplo](https://docs.oracle.com/en-us/iaas/Content/Search/Concepts/samplequeries.htm)
- [SDK ComputeClient / GetInstance](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/core/client/oci.core.ComputeClient.html)
- [SDK BlockstorageClient / GetVolume e GetBootVolume](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/core/client/oci.core.BlockstorageClient.html)
- [Permissões por operação](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/corepolicyreference.htm)
