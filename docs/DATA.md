# Origem e significado dos dados

## Perfil suportado na fase 1

**oci-proprietary-v1** é um recorte restrito do formato proprietário dos relatórios de custos OCI. O esquema foi definido a partir da [documentação oficial Oracle](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costusagereportsoverview.htm) e da inspeção do exemplo fictício gerado. Nenhum arquivo real foi fornecido. Isso não representa suporte completo a qualquer relatório OCI.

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

O único campo agregado é `cost/myCost`. Não somamos `cost/myCostOverage` nem `cost/attributedCost` novamente. Atribuição por banco/PDB fica para uma entrega própria. Não há reconciliação com fatura contratual: a reconciliação desta fase é com as linhas e valores do arquivo importado.

O custo é convertido com Decimal e armazenado como DECIMAL(28,8), sem ponto flutuante. Valores com mais de oito casas são recusados, sem arredondamento silencioso. Totais são apresentados com oito casas; a fase visual poderá formatar a exibição sem alterar os dados. Valores negativos independentes são preservados, mas não são interpretados automaticamente como substituição de outro registro.

A fonte OCI tem campos para encadear correções. Sem um arquivo real e uma semântica validada, **qualquer indicador de correção ou backReferenceNo preenchido recusa o arquivo inteiro**. Referências já importadas com conteúdo diferente também são recusadas. Não se presume se a linha substitui, estorna ou complementa a anterior. A validação dessas regras e variantes históricas de nomes de coluna é requisito para ampliar o perfil antes de uso operacional com cliente.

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

Na fase 2, API e painel usam os mesmos Parquets ativos. Os filtros de datas são inclusivos por dia UTC, pelo início de cada intervalo. A média considera somente dias com registros. Todos os indicadores, gráficos, busca e tabela usam o mesmo recorte e uma única moeda. O custo é texto decimal no JSON; o frontend estático calcula com BigInt em oito casas. A conversão em número comum fica restrita à geometria dos gráficos. O CSV exportado preserva oito casas; a tela arredonda apenas a exibição para duas.

Custos: relatórios de custos OCI. Inventário: APIs específicas dos serviços. CDB/PDB: metadados Database separados de eventuais consultas SQL, sem presumir acesso. Métricas: Monitoring. Auditoria: Audit. Segurança: Cloud Guard e APIs correspondentes. Redes: APIs de VCN/sub-redes. Backups e Announcements: serviços próprios. Créditos/contratos: fonte contratual validada ou configuração local identificada.

Rateios por PDB serão estimativas com fórmula, salvo atribuição explícita da fonte. Projeções documentarão saldo inicial, aportes, consumo, vencimentos, moeda e premissas.
