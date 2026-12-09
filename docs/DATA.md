# Origem e significado dos dados

## Fonte conectada na fase 3: API Cost Analysis

O perfil `oci-usage-api-v1` usa snapshots JSON capturados pelo SDK OCI: query COST, DAILY, agrupada por serviço, região e compartmentId. É uma fonte diferente do CSV proprietário, e as bases não podem ser misturadas. Consulte OCI-ONBOARDING para escopo e permissões. São custos observados e agregados, tratados como parciais, sem previsão nem equivalência a fatura.

`computedAmount` é preservado diretamente do JSON bruto usando Decimal e DECIMAL(38,18), sem passar por float nem arredondar fatos. Uma consulta independente por serviço e a releitura do Parquet devem reconciliar exatamente por moeda. Moeda/custo ausentes, previsão, precisão excessiva, páginas repetidas ou agrupamentos duplicados recusam a captura, preservando a base anterior. Repetir fatos iguais não muda os valores; uma revisão do mesmo dia substitui logicamente a anterior, sem somar ambas. Arquivos históricos ficam imutáveis e inativos no manifesto.

O identificador usage-api é derivado do agrupamento; não é uma referência de linha Oracle. Não há resourceId individualizado. Nomes de compartimento vêm do IAM na coleta, sem presumir história de nomes ou acesso a todos os serviços. Campos ausentes permanecem nulos. A cobertura de regiões inscritas, IAM acessível e endpoints efetivos é registrada com falhas, separadamente da disponibilidade dos relatórios CSV. Todos os dados reais ficam em data/, ignorados pelo Git e recusados nos diretórios públicos. A demonstração no Pages é criada do zero com dados fictícios.

## Perfil suportado na fase 1

**oci-proprietary-v1** é um recorte restrito do formato proprietário dos relatórios de custos OCI. O esquema inicial foi definido a partir da [documentação oficial Oracle](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costusagereportsoverview.htm) e da inspeção do exemplo fictício gerado. A auditoria real posterior motivou o perfil opcional v2 descrito abaixo. Isso não representa suporte completo a qualquer relatório OCI.

Entrada: CSV separado por vírgulas, UTF-8 (BOM aceito), com cabeçalho; opcionalmente CSV.GZ. Limites: 32 MiB descompactados e 100.000 registros por arquivo. Cabeçalhos são sensíveis a maiúsculas/minúsculas. FOCUS é identificado pelos campos `BilledCost`, `BillingCurrency` e `ChargePeriodStart` e recusado. Formatos desconhecidos também são recusados. A inspeção do cabeçalho não substitui a validação das linhas.

| Coluna obrigatória | Uso e validação |
| --- | --- |
| lineItem/referenceNo | Identificador não vazio e único por tenancy; base da deduplicação |
| lineItem/TenantId | Tenancy não vazia; uma por arquivo/base |
| lineItem/intervalUsageStart | Início ISO 8601 com fuso explícito; normalizado para UTC |
| lineItem/intervalUsageEnd | Fim com fuso, posterior ao início |
| product/service | Serviço não vazio |
| product/compartmentId | Identificador de compartimento não vazio |
| product/compartmentName | Nome; vazio preservado como nulo |
| product/region | Região; vazio preservado como nulo |
| product/resourceId | Recurso; vazio preservado como nulo |
| cost/myCost | Custo decimal obrigatório, ponto decimal, até oito casas, sem notação científica |
| cost/currencyCode | Código estrutural de três letras maiúsculas; sem conversão cambial |
| lineItem/isCorrection | Nesta versão aceita somente false, sem diferenciar caixa |
| lineItem/backReferenceNo | Deve estar vazio neste perfil |

Colunas extras são aceitas e preservadas no CSV bruto local. Entram na assinatura da linha para detectar mudanças silenciosas de metadados. A extensão interna `x_cloudscope/dataKind=synthetic` identifica o exemplo fictício; não é uma coluna OCI oficial.

## Custo, precisão e ajustes

### Perfil adicional v2 e auditoria de CSV real

O perfil opcional `oci-proprietary-v2` preserva até 18 casas em DECIMAL(38,18), sem float, e aceita somente as variantes `lineItem/tenantId` e `lineItem/backreferenceNo`, mapeadas para os nomes canônicos em memória. Cabeçalhos ambíguos ou duplicados são recusados. O CSV bruto permanece intacto; bases v1/v2/API são separadas. V1 continua sendo o padrão de oito casas, inclusive para a demonstração fictícia.

A auditoria real confirmou que cabeçalho reconhecido não basta: os arquivos selecionados têm moedas ausentes e linhas de correção. As somas literais foram reconciliadas e todas as linhas foram preservadas em Parquet de auditoria, mas a importação financeira desses arquivos continua recusada. Veja [CSV-VALIDATION](CSV-VALIDATION.md) para o comando, o significado de `blocked` e os limites. O Parquet de auditoria contém linhas rejeitadas e não deve ser usado como base do painel. Uma moeda ausente não é preenchida nem mesmo quando o custo literal é zero.

As regras abaixo descrevem o perfil v1; no v2, somente a escala passa a 18 e são reconhecidos os dois aliases documentados. Validação de moeda, correções, referências, origem e tipo permanece igualmente restrita.

No perfil CSV, o único campo agregado é `cost/myCost`. Não somamos `cost/myCostOverage` nem `cost/attributedCost` novamente. Atribuição por banco/PDB fica para uma entrega própria. Não há reconciliação com fatura contratual: a reconciliação deste perfil é com as linhas e valores do arquivo importado.

O custo é convertido com Decimal e armazenado como DECIMAL(28,8), sem ponto flutuante. Valores com mais de oito casas são recusados, sem arredondamento silencioso. Totais são apresentados com oito casas; a fase visual poderá formatar a exibição sem alterar os dados. Valores negativos independentes são preservados, mas não são interpretados automaticamente como substituição de outro registro.

A fonte OCI tem campos para encadear correções. Enquanto a semântica financeira não estiver validada, **qualquer indicador de correção ou backReferenceNo preenchido recusa o arquivo inteiro** em ambos os perfis CSV. Referências já importadas com conteúdo diferente também são recusadas. Não se presume se a linha substitui, estorna ou complementa a anterior. A auditoria localiza referências e ramificações sem aplicar uma regra de faturamento. Essa validação é requisito antes de ampliar o tratamento de ajustes para uso operacional com cliente.

## Origem, tipo e cobertura

O operador informa `source-id` estável e tipo `synthetic`, `observed` ou `partial`. Não existe tipo padrão implícito. O manifesto vincula uma base a uma origem, tenancy e tipo, impedindo mistura acidental entre demonstração e cliente. Não importa dados projetados nem combina fontes diferentes.

Para `synthetic`, cada linha deve trazer a extensão de demonstração. Um arquivo marcado synthetic não pode ser importado como observed/partial. Em arquivos reais sem extensão, a classificação depende do operador; a ferramenta não consegue provar a proveniência por conteúdo.

Preservamos período UTC, moeda, origem, tipo, hash SHA-256 do CSV descompactado, nome original, instante de importação e data de modificação local do arquivo. Essa data local **não é** uma atualização confirmada pela Oracle. O conteúdo bruto descompactado fica em `raw/`.

A consulta retorna `coverage=only_imported_intervals` e `complete_through=null`. Mínimo e máximo de datas não provam cobertura contínua. Não se preenchem horas/dias ausentes com zero. Base inexistente retorna `status=no_data`, `rows=null`, `totals=null`; Parquet ativo ausente produz erro. Moedas diferentes ficam em chaves separadas, sem total global convertido.

## Duplicação e reconciliação

- O hash é calculado sobre os bytes descompactados: CSV e GZ equivalentes são a mesma importação, mesmo com nomes diferentes.
- Arquivos com outra serialização passam pela chave `(tenant_id, reference_no)` e assinatura normalizada da linha. Referência e conteúdo idênticos já ativos são descartados da parcela nova; conteúdo diferente é erro.
- Referências repetidas no próprio arquivo recusam o lote para não mascarar um problema da fonte.
- Cada relatório no manifesto registra contagens e totais por moeda: fonte, novos e repetidos. A fonte corresponde à soma dessas duas parcelas; repetir o mesmo conteúdo retorna `already_imported` sem regravar o manifesto.
- O Parquet novo é relido com DuckDB e comparado, em contagem e totais por moeda, aos registros novos validados antes da publicação do manifesto.
- Não há soma entre fontes OCI e FOCUS. FOCUS não é importado nesta versão.

## Fontes dos módulos futuros

API e painel usam os mesmos Parquets ativos. Os filtros são inclusivos por dia UTC, pelo início do intervalo. A média considera somente dias com registros. Indicadores, gráficos, busca e tabela usam o mesmo recorte e uma única moeda. O custo é texto decimal no JSON; o frontend usa BigInt em escala de até 18 casas, mantendo as oito casas do exemplo CSV. Number fica restrito à geometria dos gráficos. O CSV exportado preserva a escala do perfil; a tela arredonda apenas a exibição para duas casas.

Custos: API Cost Analysis ou CSV de relatórios, em bases separadas e identificadas. Inventário: APIs específicas dos serviços. CDB/PDB: metadados Database separados de eventuais consultas SQL, sem presumir acesso. Métricas: Monitoring. Auditoria: Audit. Segurança: Cloud Guard e APIs correspondentes. Redes: APIs de VCN/sub-redes. Backups e Announcements: serviços próprios. Créditos/contratos: fonte contratual validada ou configuração local identificada.

Rateios por PDB serão estimativas com fórmula, salvo atribuição explícita da fonte. Projeções documentarão saldo inicial, aportes, consumo, vencimentos, moeda e premissas.
