# Fase 2 — API e dashboard

Extensão da fase 3: além do CSV, o painel lê o perfil separado de snapshots Cost Analysis via SDK, identifica agrupamentos diários/parciais e suporta até 18 casas decimais. A origem, a cobertura e as falhas ficam em Sobre os dados. O catálogo completo de IAM está no relatório local, sem presumir inventário ou acesso a todos os serviços. A demonstração pública permanece fictícia e independente do SDK. Veja OCI-ONBOARDING.

## Funcionalidades implementadas

Painel React/TypeScript com custo total, média por dia com registros, serviços e contagem de registros. Evolução diária, distribuição por serviço, filtros de período UTC/serviço/região/compartimento/moeda, busca literal, paginação, detalhes de cada registro e exportação CSV dos dados filtrados.

A API FastAPI é somente leitura. O servidor local entrega a API e o frontend compilado pela mesma origem em `http://127.0.0.1:8000`. A ingestão continua pelo script `Import-Costs.ps1`; o painel não recebe credenciais nem faz consultas OCI.

## Contrato da consulta

`GET /api/health`: saúde do processo, versão e identificador da instância.

`GET /api/dashboard`: parâmetros opcionais `date_from`, `date_to`, `service`, `region`, `compartment`, `currency`, `q`, `page` e `page_size` (1–100). As datas são inclusivas por dia UTC, aplicadas ao **início** do intervalo de consumo. Não há rateio de uma linha que atravesse dois dias.

Cada resposta contém metadados, opções de filtros, indicadores, evolução, serviços e página de registros obtidos da mesma fotografia do manifesto. Todas as entradas SQL são parametrizadas. A busca é literal, sem curingas. A seleção de moeda é obrigatória na agregação: quando não informada, é escolhida a primeira moeda disponível e ela é retornada explicitamente. Nunca há soma entre moedas.

Os valores monetários trafegam como texto decimal, sem ponto flutuante. A média usa apenas dias com registros; não representa média por todos os dias do calendário nem projeção. Sem correspondências, o custo é nulo; sem base, a resposta tem `status=no_data`. Falha de leitura não se transforma em base vazia.

`metadata.version` identifica a fotografia. A exportação percorre as páginas com os mesmos filtros e recusa uma mudança de versão durante a operação. A exportação usa oito casas decimais e neutraliza fórmulas de planilha nos campos de texto. A tela arredonda apenas a exibição para duas casas; o detalhamento mostra a precisão preservada.

## Dois modos explícitos

- **Local:** build normal consulta a API Python. Não troca silenciosamente para dados fictícios se a API falhar. `Start.ps1` usa a base demo por padrão; a opção `-Store` seleciona explicitamente outra base local.
- **Público:** build `demo` lê apenas um snapshot fictício incluído nos arquivos estáticos. O gerador `backend/export_demo.py` não aceita caminho de dados como argumento: cria do zero o exemplo interno temporário, valida e exporta 84 registros. Não lê a base de um cliente.

No modo público os filtros usam aritmética BigInt em oito casas decimais. API e modo estático compartilham casos de teste com resultados esperados iguais. A conversão para Number aparece somente nas coordenadas dos gráficos; não é usada para somar custos. Os gráficos não preenchem dias ausentes com zero. Barras por serviço preservam o valor com sinal, usando magnitude apenas na largura.

## Execução e encerramento

`Setup.ps1` prepara a `.venv`, instala versões Python fixadas em `requirements.lock.txt`, instala o frontend por `npm ci` e o compila. `Start.ps1` inicia um único Uvicorn em loopback. Não abre acesso à rede. `Stop.ps1` só encerra o PID registrado se o instante de criação do processo corresponder à instância iniciada pelo projeto. Porta ocupada gera erro, sem encerrar o processo que já estava usando a porta. Desde a versão 0.2.1, os scripts funcionam tanto no Windows PowerShell 5.1 quanto no PowerShell 7. A saúde usa HttpClient sem proxy e com timeout local; os scripts têm UTF-8 com BOM para preservar acentos na versão nativa.

Os arquivos em `.runtime/` incluem estado e logs locais e ficam ignorados pelo Git. Não há autenticação de aplicação nesta versão; o serviço é para uso local e não deve ser exposto na rede ou publicado como API. A aplicação pública estática usa somente dados fictícios.

## Verificação

A fase 2 foi validada com 32 testes Python; a fase 3 amplia a suíte com perfis OCI e snapshots revisáveis, além dos testes separados do coletor. Os testes TypeScript cobrem precisão, arredondamento, filtros, paginação, isolamento de moedas e CSV. A CI executa também typecheck e os dois builds. A conferência visual inclui filtros combinados, busca sem resultado, detalhes, paginação e largura móvel.

Critério do exemplo: visão inicial com 84 registros, USD 1333.50000000; Compute + sa-saopaulo-1 + demo-laboratorio em 05–06/01/2026 resulta em 2 registros e USD 21.00000000.

Conferência visual local realizada: visão inicial, recorte combinado, detalhes com oito casas decimais, busca sem correspondências mostrando custo ausente, paginação para 11–20 de 84 e geração do CSV de 2 linhas filtradas. Largura móvel de 390 px verificada sem transbordamento horizontal da página; a tabela mantém sua rolagem interna. Capturas fictícias em `screenshots/`. O evento de download do navegador integrado perdeu conexão; a geração foi reconferida pelo aviso da interface e a precisão/formatação CSV pelos testes automatizados.

## Limitações mantidas

Sem coleta OCI, sem dados reais validados, sem projeções, sem suporte FOCUS e sem interpretação automática de correções. A importação mantém os limites da fase 1. Os itens futuros no menu são identificados como próximos módulos, sem funcionalidades simuladas.
