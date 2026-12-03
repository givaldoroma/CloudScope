# Arquitetura e decisões

## Decisões iniciais

- Windows e PowerShell nativos; sem Docker, WSL, Redis ou Kubernetes.
- Reaproveitar ferramentas instaladas. Não instalar bibliotecas antes de selecionar e testar versões na fase correspondente.
- React e TypeScript para interface; Python/FastAPI para API; DuckDB para análise.
- OCI CLI para configuração e diagnóstico; SDK Python para coletas futuras.
- GitHub Pages para uma interface estática independente; aplicação completa executada localmente.

## Fluxo planejado dos dados

1. Receber CSV/CSV.GZ e inspecionar cabeçalhos, formato, moeda e períodos.
2. Validar esquema, tipos e totais; rejeitar entrada inválida com mensagem clara.
3. Produzir Parquet normalizado, com rastreabilidade e manifesto da importação.
4. Consultar os arquivos pelo DuckDB e entregar agregações pela API.
5. Aplicar os mesmos filtros a indicadores, gráficos e tabela.

## Parquet e DuckDB

Inicialmente, os fatos de custo ficarão em Parquet; o DuckDB consultará diretamente uma lista explícita de arquivos ativos. Isso evita manter duas cópias dos fatos sincronizadas. Tabelas persistentes no DuckDB só serão necessárias quando houver motivo concreto, como metadados transacionais ou agregações caras reutilizáveis. Essa escolha ainda será implementada e testada.

A primeira versão terá um único processo de API. Importação e consulta usarão coordenação no processo: o escritor valida um arquivo temporário, finaliza o Parquet e publica o manifesto por substituição atômica; leitores usam uma fotografia consistente do manifesto. A chave de origem e a versão do relatório definirão substituição e correções após a inspeção do formato. A assinatura do conteúdo impedirá reimportação idêntica. Não consultar pastas por curinga que incluam arquivos substituídos. Múltiplos processos escritores ficam fora do escopo inicial.

## Integração OCI futura

Separar autenticação (identidade usada para entrar) de autorização IAM (permissões dessa identidade). Antes de configurar, verificar perfis existentes sem divulgar valores sensíveis. Credenciais ficam fora do Git e exclusivamente no backend/coletor.

Para cada módulo, documentar API/fonte, políticas de consulta, regiões e compartimentos autorizados, incluindo acesso específico aos relatórios de custos. Exibir a cobertura e falhas; ausência de permissão não equivale a ausência de recursos. Somente operações de leitura na OCI monitorada. Não foi feita consulta ao ambiente OCI nesta fase.

## Publicação e verificações

O workflow inicial verifica documentação, sintaxe PowerShell e regras de exclusão. Testes de ingestão e cálculos, checagens TypeScript e build entrarão com o código correspondente. A demo pública usará somente dados fictícios gerados de modo reproduzível; nenhuma credencial será necessária.
