# Origem e significado dos dados

## Estado atual

Nenhum arquivo de custos foi fornecido ou importado. Não há esquema de origem inspecionado nem formato OCI/FOCUS declarado como suportado. A fase 1 começará pela inspeção dos cabeçalhos e amostras antes de implementar o importador. Será escolhido um único formato documentado; um exemplo interno não será apresentado como compatibilidade completa com OCI ou FOCUS.

## Contrato de qualidade planejado

- Preservar moeda, período de consumo, origem, identificador da importação e data de atualização.
- Identificar dados fictícios, observados, parciais e projetados separadamente.
- Nunca interpretar ausência de dados como custo zero.
- Não somar moedas diferentes; filtrar ou agrupar por moeda até existir conversão explícita.
- Usar representação decimal de dinheiro e regra de arredondamento documentada.
- Reconciliar contagens e valores com o arquivo de origem.
- Importar novamente o mesmo conteúdo sem duplicar consumo, mesmo com outro nome de arquivo.
- Tratar correções, ajustes e substituições conforme as chaves e regras da fonte escolhida. Valores negativos podem representar ajustes e não devem ser descartados automaticamente.
- Não misturar relatórios sobrepostos de fontes diferentes como fatos adicionais.
- Publicar somente arquivos gerados com dados fictícios, identificados como demonstração.

## Fontes futuras por módulo

| Informação | Fonte a verificar na implementação |
| --- | --- |
| Custos e consumo | Relatórios de custos OCI; formato e acesso específicos a confirmar |
| Inventário | APIs dos serviços OCI, com cobertura de regiões/compartimentos |
| CDB/PDB | Metadados das APIs Database; informações internas dependentes de SQL serão separadas |
| Métricas | OCI Monitoring e métricas disponíveis por serviço |
| Segurança | Cloud Guard e serviços correspondentes, conforme permissões |
| Auditoria | OCI Audit, com período de retenção identificado |
| Redes | APIs de VCN, sub-redes e recursos relacionados |
| Backups | APIs dos serviços responsáveis por cada backup |
| Announcements | API específica de Announcements |
| Créditos e contratos | Fonte contratual/saldo validada ou configuração local identificada |

Custos por banco/PDB só serão observados quando houver atribuição fornecida pela fonte. Rateios serão estimativas com fórmula explícita. Projeções documentarão saldo inicial, aportes, consumo, vencimentos, moeda e premissas.
