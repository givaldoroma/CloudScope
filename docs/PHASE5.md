# Fase 5A — Catálogo financeiro e cenários fictícios

Primeiro bloco da fase 5, após consolidar o PR #10. A aplicação lê assinaturas e resumos de linhas financeiras da mesma conta OCI autorizada. As simulações desta entrega são **somente fictícias**, conforme a opção do responsável. Nenhuma operação altera contratos, créditos, políticas ou recursos cloud.

## O que está disponível

| Informação | Fonte e significado | Limite |
| --- | --- | --- |
| Assinaturas | OneSubscription ListOrganizationSubscriptions | Índice administrativo, não documento jurídico |
| Vigência, moeda, valores por linha | OneSubscription ListSubscriptions | Resumo da linha, com abrangência e atualização próprias da fonte |
| Total reportado | totalValue no nível retornado | Não somar a assinatura novamente com suas linhas |
| Utilizado reportado | usedAmount da linha | Não substituir por Cost Analysis ou consumo de outro escopo |
| Disponível reportado | availableAmount da linha | Não deduzir como total menos custos; desconhecido permanece nulo |
| Alocação financiada | fundedAllocationValue, quando informado | Campo separado, sem adicioná-lo novamente ao saldo |
| Projeções | Cenários internos inteiramente fictícios | Não usam os saldos reais, não são previsão Oracle, fatura ou compromisso comercial |

O catálogo não soma valores monetários entre linhas, assinaturas ou moedas. A tela mostra contagens, filtros e valores reportados por registro. Todos os valores monetários atravessam JSON/Decimal/Parquet sem passar por float, com até 18 casas decimais. A exibição arredonda somente a apresentação para duas casas; o valor exato fica preservado.

## Executar em três passos

1. Se a sessão expirou, execute `scripts/OCI-Login.ps1` e conclua login/MFA da conta autorizada. A conta deve estar vinculada à base por custos ou inventário.
2. Atualize somente as fontes financeiras:

```powershell
.\scripts\OCI-Finance.ps1 -Scope Tenancy
```

3. Abra **Créditos e projeções** no painel da mesma base. Confira moeda, vigência, nível e data de coleta. No bloco **Laboratório de cenários**, altere consumo diário e horizonte e clique em **Simular cenário fictício**. Para um aporte, informe valor e data, ambos fictícios.

Profile e Store devem ser próprios de cada cliente. O padrão local é `data/oci-lab/store`; o catálogo irmão fica em `data/oci-lab/finance`. Atualizar na tela relê a base local. Para carregar código novo, encerre/inicie o servidor com Stop e Start mantendo o mesmo Store.

## Fontes, autorização e precisão

O bloco reutiliza os ambientes e locks existentes: aplicação Python 3.14, SDK OCI 2.193.0 em Python 3.13 separado e frontend React/TypeScript já instalado. Não exige dependências novas nem atualização do SDK para funcionar. Os exemplos públicos são gerados sem credenciais.

O coletor usa a home region confirmada pelo IAM e consulta a raiz autorizada com ListOrganizationSubscriptions e ListSubscriptions, incluindo os resumos de compromissos. Aceita até cem assinaturas, dez páginas de cem por listagem, mil registros no catálogo e 8 MiB por captura, com limite de 2 MiB por página. IDs repetidos, token repetido ou limite excedido impedem uma publicação incompleta.

Os números são lidos do JSON bruto por meio do cliente autenticado do SDK existente. `parse_float=Decimal` evita perda de precisão mesmo quando a fonte envia números JSON em vez de strings. A captura preserva somente campos permitidos; contatos, e-mails, endereços, dados de pagamento e credenciais não são serializados no catálogo.

A validação confere conta, hashes, contagens por assinatura, unicidade, moeda, vigência e provas das consultas. Depois da gravação, todos os valores são confrontados com o Parquet relido. Snapshot e manifesto são publicados atomicamente. Falha de coleta preserva a versão anterior, com a data e a tentativa registradas. Uma listagem vazia não comprova ausência de contratos ou créditos fora dessa fonte.

GetSubscriptionDetails e GetSubscribedService são fontes adicionais possíveis, com disponibilidade/permissões próprias; esta entrega não depende deles. Um 404 não distingue falta de autorização de ausência de objeto. Nenhuma política IAM é criada automaticamente. Consulte a operação negada antes de pedir acessos adicionais ao administrador, evitando permissões de alteração.

A data de coleta informa quando o CloudScope leu a API, não comprova o fechamento financeiro da Oracle. IDs jurídicos, documentos comerciais, regras de elegibilidade e data de atualização contábil que não forem retornados permanecem desconhecidos. Uma linha PAYG ou de outro modelo não deve ser reinterpretada como uma conta bancária ou garantia de créditos pré-pagos.

O catálogo pode incluir linhas históricas ou vencidas mesmo quando o índice da assinatura ainda aparece ACTIVE. A tela mantém os dois níveis e suas vigências, sem concluir que exista um contrato comercial atual a partir do índice. Se a sessão expirar, a última tentativa fica identificada e o snapshot anterior não é apagado.

Referências Oracle: [OrganizationSubscriptionClient](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/onesubscription/client/oci.onesubscription.OrganizationSubscriptionClient.html), [SubscriptionClient](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/onesubscription/client/oci.onesubscription.SubscriptionClient.html), [SubscribedService](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/onesubscription/models/oci.onesubscription.models.SubscribedService.html) e [SubscriptionDetails](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/onesubscription/models/oci.onesubscription.models.SubscriptionDetails.html). Os tipos CREDIT/EXPIREDCREDIT/ALLCREDIT do [Usage API](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/usage_api/models/oci.usage_api.models.RequestSummarizedUsagesDetails.html) representam ajustes/expiração; não são substitutos do saldo contratado.

## Fórmulas dos cenários fictícios

Datas de referência e vencimento são fixas e fictícias. O primeiro dia modelado é o dia UTC seguinte à referência. O saldo inicial não é atualizado por Cost Analysis nem por custos de outras telas.

Para cada dia, nesta ordem:

1. Se a data de vencimento modelada chegou, o saldo remanescente expira.
2. Soma-se o aporte hipotético daquele dia.
3. Consumo coberto = menor entre saldo disponível e consumo diário informado.
4. Saldo final = saldo após expiração + aporte − consumo coberto.
5. Consumo sem saldo = consumo diário − consumo coberto.

O consumo diário é constante. Aportes entram no início do dia, têm uma referência de premissa e compartilham o vencimento do fundo modelado. Aportes na data de vencimento ou depois dela são recusados; renovação não é presumida. O modelo expira fundos no início da data UTC escolhida, sem pretender reproduzir todas as regras horárias ou comerciais de um contrato.

O saldo não fica negativo; consumo sem saldo é uma medida do cenário, não uma cobrança confirmada. Expiração não é classificada como consumo. Não há soma duplicada entre consumo total e sua parte coberta, nem impostos, câmbio, reajustes de preços ou renovação automática. Os motores Decimal e BigInt são comparados integralmente contra a mesma referência fictícia.

## Configuração local reproduzível

Demo.ps1 também gera `data/demo/finance/scenario-demo.input.json`, sem sobrescrever uma configuração existente. Ela contém referência das premissas, conta fictícia, moeda, saldo inicial fictício, vencimento, taxa diária, horizonte e lista de aportes. Para executar o mesmo exemplo pela linha de comando:

```powershell
.\.venv\Scripts\python.exe backend/cloudscope_cli.py finance-project data/demo/finance/scenario-demo.input.json --workspace data/demo/store --output data/demo/finance/scenario-demo.output.json
```

O arquivo precisa declarar `scenario_kind: synthetic`; valores monetários são strings decimais. O resultado fica separado dos fatos observados e usa `source.kind: synthetic_local_assumptions`. A conta deve coincidir, os destinos precisam ser privados e o comando não substitui manifestos ou arquivos de outra conta. Essa configuração não autoriza usar saldos reais em projeções nesta entrega.

## Validação e próximos blocos

A demonstração pública é gerada em diretório temporário, com seis registros fictícios, duas moedas e saldo desconhecido em uma linha. Nenhuma base ou credencial real é lida para gerar o exemplo. Os testes cobrem precisão, moeda ausente, repetição, falhas, preservação, aportes, vencimentos, datas e bloqueio de projeções vinculadas a saldos reais.

Para avançar para cenários reais, o responsável deverá confirmar escopo e elegibilidade dos saldos, contratos/vencimentos, fonte de consumo, taxa ou método aprovado e eventuais aportes. Esse modo permanece desativado. Documentos comerciais adicionais e validação contratual são etapas próprias. A pendência de importação financeira CSV continua registrada e não é resolvida por este catálogo.
