# Integração OCI — versão 0.3.0

## O que foi entregue

Login temporário pelo navegador, diagnóstico local de perfis e coletor Python pelo **SDK OCI 2.193.0**. O coletor identifica a home region, lista regiões inscritas e compartimentos IAM acessíveis e consulta custos reais pela **API Cost Analysis / Usage API**. As operações são de leitura; não há criação de recursos, alteração de IAM, consultas SQL ou gravação de relatórios salvos na OCI.

O primeiro teste real foi executado em conta de laboratório com escopo da tenancy inteira confirmado pelo responsável. Os valores e identificadores reais ficam apenas na máquina. A demonstração pública e os testes usam dados inteiramente fictícios.

## Duas fontes que não devem ser confundidas

| Fonte | Estado e interpretação |
| --- | --- |
| CSV/CSV.GZ de relatório proprietário OCI | Acesso confirmado após política manual. O importador padrão v1 mantém oito casas; o opcional v2 aceita variantes conhecidas e até 18 casas. Arquivos completos tiveram suas linhas e somas literais conferidas em auditoria, mas moedas ausentes e correções bloquearam sua importação financeira. Veja CSV-VALIDATION. |
| API Cost Analysis pelo SDK | Fonte conectada nesta entrega. Query COST, agregação DAILY, agrupamento por serviço, região e compartmentId. Perfil oci-usage-api-v1, precisão de até 18 casas, snapshots diários revisáveis. |

Uma base local aceita somente uma fonte, conta e tipo. O importador impede misturar CSV com API, e uma mudança de conta exige outra pasta. O coletor consulta **custos da tenancy inteira**: `-Scope Tenancy` é explícito. Filtros no painel não restringem a permissão IAM nem autorizam coletar uma conta para a qual só se tem autorização parcial.

## Ambientes e credenciais

- Aplicação/API/Parquet: Python 3.14.2, ambiente `.venv`, dependências em requirements.lock.txt.
- Coletor: Python 3.13.17, ambiente `.venv-oci`, SDK e dependências fixados em requirements-oci.lock.txt. O SDK consultado declara suporte até a série 3.13; ele não foi instalado no ambiente 3.14 da aplicação.
- OCI CLI existente: usada para autenticação, renovação e diagnóstico. O download dos dados da aplicação é feito pelo SDK.
- Configuração separada: `.oci/cloudscope/config`, sessões em `.oci/cloudscope/sessions`, dentro da pasta de usuário e fora do Git. O DEFAULT anterior é preservado. O login guarda backup da configuração própria antes de reutilizá-la.

No laboratório foi instalado CPython 3.13.17 por usuário, sem alterar PATH, atalhos ou o Python 3.14 existente. O instalador oficial teve SHA-256 do arquivo de distribuição e assinatura digital da Python Software Foundation verificados. Na reprodução em outra máquina, instale Python 3.13 de 64 bits pelo canal oficial se estiver ausente; o script Setup-OCI prepara apenas a `.venv-oci`.

## Primeira configuração: três passos

Execute no Windows PowerShell 5.1 ou PowerShell 7, sem administrador, dentro da pasta clonada do projeto. Neste computador: `C:\Users\Givaldo\Documents\ChatGPT\CloudScope`.

1. Preparar o ambiente opcional do coletor (Python 3.13 de 64 bits necessário):

```powershell
.\scripts\Setup-OCI.ps1
```

Esperado: ambiente isolado e SDK 2.193.0 carregado. Nenhuma chamada à conta é feita. A aplicação normal e a demonstração pública não exigem esse ambiente. `-Interpreter` permite indicar um Python 3.13 específico.

2. Autenticar a própria identidade:

```powershell
.\scripts\OCI-Login.ps1
```

Esperado: navegador Oracle para login/MFA e perfil CLOUDSCOPE_LAB. A região inicial de autenticação é us-ashburn-1, reaproveitando a referência inicial; ela **não é presumida como home region**. O SDK descobre a home region antes das consultas. O script aceita `-Region` e `-Profile`; use um perfil separado, nunca DEFAULT.

3. Confirmar o escopo autorizado e coletar um dia UTC:

```powershell
.\scripts\OCI-Sync.ps1 -Scope Tenancy
```

Esperado: captura JSON bruta pelo SDK, consulta de referência, validação, Parquet e resumo local por moeda. Sem `-Day`, consulta o dia UTC atual menos dois dias. Esse atraso não garante completude: os dados são sempre marcados como **parciais**, sem projeções. Use `-Day` com uma data anterior ao dia UTC atual para atualizar outro dia. `-Profile` seleciona outro perfil da configuração separada; `-Store` seleciona outra pasta de base, mantendo a captura junto dela.

## Abrir, atualizar e encerrar o painel real

No PowerShell, dentro do projeto, encerre a instância anterior antes de selecionar a base real:

```powershell
.\scripts\Stop.ps1
.\scripts\Start.ps1 -Store .\data\oci-lab\store
```

Esperado: endereço local `http://127.0.0.1:8000`. A interface identifica **Dados parciais**, fonte **OCI Cost Analysis**, agrupamentos diários e precisão da base. Não são linhas individuais de recursos nem uma fatura. Nomes de compartimentos são obtidos do catálogo IAM no momento da coleta e não são uma reconstrução histórica de nomes.

Repetir OCI-Sync para o mesmo dia não acumula valores. Depois de uma importação nova, o botão Atualizar relê os Parquets. Após atualizar o código pelo Git, use Stop/Start para carregar a nova versão. Para voltar ao exemplo fictício, encerre e execute Start sem `-Store`. Stop encerra a instância e mantém os dados.

## Sessão temporária

A autenticação deve ser feita pela pessoa responsável pela identidade. Não envie arquivos de configuração, chaves, tokens ou passphrases no chat. A sessão expira; os dados já baixados continuam consultáveis localmente sem credenciais.

Enquanto a sessão ainda for renovável, `scripts/OCI-Refresh.ps1` usa a CLI para renová-la com a mesma identidade e permissões. Se expirar ou a renovação falhar, execute OCI-Login e conclua novamente login/MFA. Não há agendamento ou renovação de credenciais em segundo plano.

## Origem, precisão e revisões

O SDK assina a operação de consulta RequestSummarizedUsages. O coletor usa a resposta em fluxo da base do SDK, preservando o JSON bruto antes de qualquer desserialização monetária em float. Datas UTC, moeda, origem, hashes de páginas, versão do SDK e instante de coleta ficam na captura local.

O normalizador usa Decimal e Parquet DECIMAL(38,18). Valores que não possam ser representados sem arredondamento são recusados. Há duas reconciliações exatas por moeda: agrupamentos detalhados versus uma segunda consulta independente por serviço, e conteúdo validado versus releitura do Parquet. Divergência recusa a publicação; não é mascarada com tolerância.

Cada dia possui um único snapshot ativo. Se os fatos forem iguais, o resultado é already_current. Se a fonte revisar o dia, um novo Parquet imutável substitui logicamente o snapshot anterior por troca atômica do manifesto. O histórico fica preservado e inativo. Datas diferentes podem coexistir; revisões não são somadas. O filtro por data considera o início dos intervalos UTC.

O identificador usage-api derivado do agrupamento **não é** lineItem/referenceNo de um CSV Oracle. resourceId fica nulo porque a consulta não individualiza recursos. Informações ausentes não viram zero ou um compartimento fictício. Os valores chegam à interface como texto decimal e são somados com BigInt; Number é usado apenas para geometria dos gráficos. A exibição arredonda para duas casas, mas o detalhe e o CSV preservam a escala da base.

## Cobertura e falhas

`OCI-Status.ps1` lê o diagnóstico vinculado à revisão importada: regiões inscritas, endpoints efetivamente consultados e resultado de cada operação. Não faz novas chamadas à OCI. `-Compartments` mostra a lista privada de compartimentos retornados pelo IAM.

A listagem IAM usa ACCESSIBLE. Ela não comprova acesso a todos os serviços nem que todos os compartimentos possíveis da tenancy foram retornados. As regiões inscritas não são apresentadas como inventário consultado em cada região. A consulta de custos é global ao escopo autorizado e usa o endpoint da home region; a região de cada custo é a dimensão devolvida pela API.

O diagnóstico fica visível também em Sobre os dados → Cobertura e acessos da conexão OCI. Falhas como HTTP 404 BucketNotFound são exibidas sem concluir que consumo ou recursos inexistam. Completude permanece desconhecida (`complete_through=null`). Resposta vazia, custo ausente, previsão, página repetida, hash divergente ou falha na reconciliação não substituem uma base válida por zero.

## IAM: acesso existente antes de novas políticas

Autenticação identifica quem entrou; IAM define quais operações a identidade pode executar. Primeiro teste o acesso já existente. Nenhum script cria usuários, grupos, políticas ou permissões. O produto não exige manage all-resources.

| Consulta | Acesso a validar |
| --- | --- |
| GetTenancy/ListRegionSubscriptions | TENANCY_INSPECT; inspect tenancies |
| ListCompartments/GetCompartment | COMPARTMENT_INSPECT; inspect compartments |
| Cost Analysis / RequestSummarizedUsages | read usage-report in tenancy |
| Relatórios CSV, namespace bling, bucket da tenancy na home region | Política específica de leitura de objetos na tenancy Oracle que hospeda os relatórios |

Modelo de leitura de Cost Analysis, apenas para revisão do administrador se estiver ausente:

```text
Allow group <GRUPO_AUTORIZADO> to read usage-report in tenancy
```

Para os relatórios CSV, a Oracle documenta a referência pública abaixo. O OCID é da tenancy da Oracle que hospeda os relatórios, não da conta do cliente:

```text
define tenancy usage-report as ocid1.tenancy.oc1..aaaaaaaaned4fkpkisbwjlr56u7cj63lf3wffbilvqknstgtvzub7vhqkggq
endorse group <GRUPO_AUTORIZADO> to read objects in tenancy usage-report
```

Adapte grupo/domínio ao ambiente antes de qualquer aplicação manual. O acesso aos relatórios pode abranger a tenancy inteira. Políticas de Compute/Database, métricas, backups, Cloud Guard, Audit e redes serão verificadas por módulo nas fases próprias. Não há conexão SQL presumida para CDB/PDB.

## Testar acesso aos CSVs antes de replicar

Após o login, execute no PowerShell:

```powershell
.\scripts\OCI-TestReports.ps1 -Scope Tenancy
```

O teste usa o SDK, descobre a home region e executa ListObjects no namespace Oracle `bling`, bucket igual ao OCID da conta e prefixo `reports/cost-csv`. Havendo um objeto, executa GetObject com Range para os primeiros 64 KiB. O resultado `passed` confirma as duas operações; `empty` confirma apenas a listagem sem objetos, e `failed` registra a operação que falhou. O processo retorna erro se as duas operações não forem confirmadas.

A amostra e o diagnóstico ficam em `.runtime/oci/cost-reports/<id>/`, fora do Git. O console omite nomes dos objetos e linhas de consumo. O cabeçalho pode ser reconhecido sem validar o arquivo inteiro: o teste não importa registros, reconcilia totais ou muda a fonte do painel. O diagnóstico do painel continua sendo o da coleta importada, com a data original; este teste gera um diagnóstico separado e atual.

`-Store` seleciona a base cuja conta deve coincidir com o perfil antes de qualquer consulta. Se a base ainda não existir, confira a identidade e o escopo autorizados antes da execução. Para um cliente novo, use uma configuração/sessão e uma pasta próprias.

Se houver `404 BucketNotFound`, o administrador deve conferir a política no compartimento raiz, o OCID público Oracle exatamente como documentado, e a participação da identidade atual no grupo contemplado. Uma regra para outra tenancy ou outro grupo não comprova acesso aos relatórios. As instruções Define e Endorse devem estar na mesma política. É possível usar `endorse group id <OCID_DO_GRUPO> to read objects in tenancy usage-report`, evitando ambiguidade de nomes/domínios. A aplicação manual da política altera IAM e cabe ao administrador; o script permanece somente leitura. Repita o teste após a propagação da alteração. Se continuar falhando, investigue a disponibilidade de relatórios para o tipo de tenancy com a Oracle; o 404 sozinho não confirma a causa.

Para reproduzir a correção no cliente, primeiro teste as permissões existentes. Se for necessário acrescentar a política, o administrador deve:

1. Confirmar o grupo autorizado e a participação da identidade usada pelo coletor. Selecionar a home region e abrir Identidade e Segurança → Políticas no compartimento raiz.
2. Criar uma política de leitura, por exemplo `CloudScope-CostReports-ReadOnly`, usando o editor manual e as duas instruções do modelo acima, com o grupo próprio do cliente. Manter Define e Endorse na mesma política; o OCID da tenancy Oracle permanece o público documentado, e o OCID/nome do grupo pertence ao cliente.
3. Salvar, aguardar a propagação e executar `OCI-TestReports.ps1 -Scope Tenancy` com o perfil/base corretos. Exigir `passed` para ListObjects e GetObject antes de registrar o acesso como confirmado. Se a sessão tiver expirado, repetir OCI-Login com login/MFA da identidade autorizada.

No laboratório, a listagem inicialmente retornava 404. Uma política que atendia a um dos grupos da sessão tinha outro destino, e as regras com o destino Oracle correto não atendiam aos grupos atuais da identidade. Após o responsável criar a política adicional no compartimento raiz para um grupo de custos existente, a verificação confirmou as duas operações e reconheceu o cabeçalho proprietário. Esse resultado valida o acesso no laboratório; cada cliente precisa da própria verificação, e o teste não substitui a validação financeira do CSV.

## Arquivos locais, limites e reprodução

Antes da liberação de CSV no cliente, execute `scripts/OCI-ValidateCsv.ps1 -Scope Tenancy`. O teste completo e o resultado bloqueado da auditoria real estão descritos em [CSV-VALIDATION](CSV-VALIDATION.md). `passed` no teste de acesso não é aprovação financeira do conteúdo. Não reutilize Parquet de auditoria como base de custos nem combine seus totais com os de Cost Analysis.

`data/oci-lab/captures/` guarda respostas e diagnóstico; `data/oci-lab/store/` guarda Parquets, cópias brutas e manifesto. Todo esse conteúdo é ignorado pelo Git. Capturas/snapshots reais são recusados dentro de diretórios públicos do repositório. O publicador do Pages cria o exemplo fictício do zero e não lê essa base.

Limites iniciais: um dia por comando, até 100 páginas de mil itens, 100.000 agrupamentos e 32 MiB por consulta. Captura interrompida não recebe descritor final e não é importada. Erros preservam o manifesto anterior; arquivos órfãos não entram nas consultas. Não há limpeza automática do histórico. Para backup privado, copie a base inteira depois de encerrar a coleta.

Na máquina do cliente, clone a revisão validada, prepare a aplicação e o coletor, faça login na identidade autorizada e confirme o alcance da tenancy antes de executar Sync. Não copie a sessão do laboratório. Mantenha uma base separada por conta e não use capturas reais no portfólio. Se o cliente só autorizar parte da conta, este coletor de custos da tenancy inteira não deve ser executado: será necessário adequar escopo e permissões.

## Verificações sem OCI

`Test.ps1` verifica ingestão, snapshots, API e frontend com dados fictícios. `Test-OCI.ps1` verifica o SDK e respostas simuladas, sem ler credenciais. A CI executa os dois ambientes Python no Windows e Linux; o Windows PowerShell 5.1 também é testado. Não configure credenciais OCI no GitHub Actions.

## Fontes oficiais

- [Configuração de SDK/CLI](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/sdkconfig.htm)
- [Sessões temporárias, validação e renovação](https://docs.oracle.com/en-us/iaas/Content/API/SDKDocs/clitoken.htm)
- [SDK OCI e requisitos publicados](https://pypi.org/project/oci/)
- [Cost Analysis, permissões e limitações da fonte](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costanalysisoverview.htm)
- [Relatórios de custos e acesso específico](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costusagereportsoverview.htm)
- [Permissões IAM por operação](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/iampolicyreference.htm)
