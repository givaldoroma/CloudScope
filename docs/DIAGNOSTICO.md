# Diagnóstico da fase 0

Atualização 0.8.0, bloco 5A: PR #10 consolidado; catálogo financeiro OneSubscription somente leitura e cenários fictícios, com precisão decimal e fontes separadas. Nenhuma projeção sobre saldo real está habilitada. Evidências financeiras do laboratório ficam em data/.

Atualização 0.7.1, bloco 6A.2: PR #9 consolidado; revisão local de fatos de proteção, com estados e datas separados, relatório privado e sem avaliação de conformidade. Resultados e mensagens reais do laboratório permanecem somente em data/.

Validação anterior 0.7.0, bloco 6A: PR #8 consolidado; configuração e histórico de backups consultados somente leitura, com fontes não exaustivas e sem teste de restauração. As evidências do laboratório permanecem privadas.

Validação anterior 0.6.0, fase 4C: PR #7 consolidado e inventário ampliado em lotes regionais somente leitura. Snapshots anteriores foram preservados e os módulos executados nas regiões READY, com consultas vazias e detalhes não confirmados registrados. A consolidação reconciliou os valores do Parquet e manteve datas por região. Nenhum dado real integra a demonstração ou o Git; a evidência detalhada fica no relatório privado da execução.

Atualização 0.5.0, fase 4B: metadados de bancos, CDBs, PDBs e autônomos foram consultados no laboratório pelas APIs de Database, com versões por Database Home e vínculos preservados. A busca e a listagem PDB foram cruzadas e reconciliadas com Parquet, sem SQL remoto. Detalhes não confirmados permaneceram sinalizados, sem interpretar 404 como exclusão. O script nativo PowerShell 5.1 foi exercitado, sem novas políticas ou instalação global. Identificadores, nomes, períodos e contagens reais ficam apenas nas evidências privadas.

Atualização 0.4.0, fase 4A: inventário inicial de Compute, volumes de bloco e boot por Search e APIs de serviço. A coleta regional do laboratório confirmou os detalhes dos itens encontrados, com reconciliação integral do Parquet e repetição sem duplicação. O painel foi conferido no navegador com filtro de tipo, detalhes, cobertura e retorno aos custos. As evidências reais ficam somente na base privada. Nenhuma nova permissão IAM ou instalação global foi necessária para este bloco; SDK e dependências fixadas foram mantidos. Bancos/CDB/PDB permanecem no próximo bloco e a pendência financeira CSV continua registrada.

Fase 3 / 0.3.0: SDK OCI 2.193.0 preparado em `.venv-oci`, usando Python 3.13.17 de 64 bits. Python 3.14.2 e `.venv` da aplicação foram mantidos. O instalador oficial 3.13 foi obtido pelo repositório oficial de builds usado por setup-python, teve SHA-256 de distribuição e assinatura Python Software Foundation válidos e foi instalado por usuário sem alterar PATH/atalhos. Dependências do coletor estão fixadas em requirements-oci.lock.txt.

O login temporário do laboratório foi validado e consultas IAM de leitura foram executadas. A fonte Cost Analysis respondeu, foi coletada pelo SDK, reconciliada exatamente com uma consulta independente e importada para Parquet. Uma repetição não alterou os totais. A listagem do bucket de relatórios retornou HTTP 404 BucketNotFound; o diagnóstico registra essa falha sem concluir ausência de consumo ou causa IAM específica. Valores, nomes e identificadores reais não integram este documento ou os exemplos públicos.

Atualização de 09/12/2026: o acesso aos relatórios CSV foi confirmado após a aplicação manual, pelo responsável, de uma política de leitura no compartimento raiz para um grupo efetivo da identidade e o destino Oracle documentado. O SDK confirmou a política esperada na raiz, ListObjects e GetObject de uma amostra na home region. O cabeçalho proprietário foi reconhecido. O teste reutilizável `scripts/OCI-TestReports.ps1 -Scope Tenancy` limita o download a 64 KiB e a inspeção do cabeçalho a 1 MiB descompactado; diagnóstico e amostra ficam ignorados pelo Git. Não houve importação, validação de linhas/totais, alteração da fonte do painel ou gravação na OCI pelo código. O diagnóstico ligado à captura antiga permanece histórico.

Validação posterior dos CSVs completos: downloads conferidos por tamanho/MD5/SHA-256 e GZIP íntegro; linhas preservadas integralmente e somas literais confrontadas entre Decimal, unidades inteiras e Parquet. Foram comprovadas variantes de cabeçalho e precisão superiores ao perfil inicial, tratadas pelo novo perfil opcional v2. Moedas ausentes e correções mantiveram os arquivos reais bloqueados para importação financeira. A análise das backreferences não aplica uma regra financeira por suposição. Evidências, períodos e valores reais ficam somente no relatório privado; o procedimento público está em CSV-VALIDATION.md.

Correção 0.2.1: o terminal usado pelo responsável foi confirmado como Windows PowerShell 5.1.26100.9818, enquanto o diagnóstico inicial pelo agente usava PowerShell 7.6.9. Os scripts passaram a suportar ambas as versões; a exigência de 7 em Start/Stop foi removida e a consulta HTTP de saúde ficou compatível com 5.1. Nenhuma ferramenta global ou política de execução foi alterada.

Data de referência: 03/12/2026. Consulta local sem instalação de ferramentas ou coleta de dados OCI.

Atualização da fase 1: criada `.venv` local e instalado **DuckDB 2.0.1** (única dependência). Python e demais ferramentas do sistema foram reaproveitados, sem atualização global. A versão de referência Python 3.14.2 está em `.python-version`; a CI usa essa versão explicitamente. O script de preparação aceita a série 3.14.

Atualização de 07/12/2026, fase 2: Python 3.14.2, DuckDB 2.0.1, FastAPI 0.165.2, Uvicorn 0.56.0 e httpx 0.29.0 (testes); todas as dependências Python resolvidas estão fixadas em `requirements.lock.txt`. Frontend: React/ReactDOM 19.3.1, TypeScript 7.0.2, Vite 8.4.1 e Node.js existente 22.13.1. `frontend/package-lock.json` registra versões e integridades, e o manifesto fixa também os tipos. Sem instalação global de ferramentas.

Referências consultadas: [React](https://react.dev/learn/installation), [Vite](https://vite.dev/guide/), [FastAPI](https://fastapi.tiangolo.com/tutorial/) e os registros oficiais npm/PyPI. O cache npm local retornava metadados antigos ao falhar TLS; as versões atuais foram conferidas no registro oficial e resolvidas pela CI. Os pacotes oficiais verificados foram trazidos em artefato temporário para uma instalação local offline com as integridades do lockfile. Nenhuma validação TLS ou política de segurança foi desativada; o workflow final usa `npm ci` normal.

Fontes oficiais verificadas em 03/12/2026: [Python API DuckDB 2.0](https://duckdb.org/docs/2.0/clients/python/overview), que declara 2.0.1 estável e Python 3.11+, [metadados do pacote](https://pypi.org/project/duckdb/2.0.1/) e [esquema de custos OCI](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costusagereportsoverview.htm). A instalação utilizou pacote binário compatível com Windows x64/Python 3.14, sem compilador e sem PyArrow/Pandas.

| Item | Observado |
| --- | --- |
| Pasta inicial | Repositório Git vazio; apenas `.git` presente |
| Git | 2.51.0.windows.1 |
| Branch inicial | `master`, sem commits |
| Nome/e-mail de autoria | Inicialmente ausentes; configurados localmente com os valores escolhidos pelo responsável |
| Remoto | Conectado a `https://github.com/givaldoroma/CloudScope.git` |
| GitHub CLI | 2.101.0; autenticação ativa no GitHub |
| Repositório de destino | Na segunda consulta, encontrado privado com commit inicial `53e6a13`; responsável confirmou publicação pública |
| PowerShell | 7.6.9 |
| Política de execução | RemoteSigned em LocalMachine; sem alteração |
| Python | 3.14.2, executável pelo launcher `py -3.14` |
| pip | 25.3 associado ao Python 3.14 |
| Comando `python` | Atalho WindowsApps sem interpretador funcional por esse comando |
| Node.js | 22.13.1 |
| npm | 10.9.2 |
| OCI CLI | 3.65.0; somente versão consultada |

## Compatibilidade e seleção de versões

As versões acima foram observadas, não escolhidas como uma matriz já testada da aplicação. A documentação oficial consultada indica linhas LTS de Node.js e manutenção da linha Python 3.14. A seleção e fixação de React, TypeScript, FastAPI, DuckDB e bibliotecas de Parquet ocorrerão na implementação, após verificar compatibilidade com o ambiente. Nenhuma dessas bibliotecas foi instalada nesta fase. Não é necessário atualizar ferramentas para verificar a documentação.

- [Ciclo de versões Node.js](https://nodejs.org/en/about/previous-releases)
- [Versões Python](https://www.python.org/downloads/)
- [GitHub Pages e hospedagem estática](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)

## Problema do Git nesta sessão

O processo recebeu `GIT_CONFIG_COUNT` e valores de configuração sem as chaves `GIT_CONFIG_KEY_n`. Git retorna `missing config key GIT_CONFIG_KEY_0`. A consulta funcionou com o contador temporariamente desativado no processo filho. Configurações globais, registro do Windows e credenciais não foram alterados. O helper dos scripts aplica esse contorno somente quando detecta a configuração incompleta e restaura o ambiente ao terminar.

## Verificação desta entrega

Os scripts de diagnóstico e verificação foram executados localmente. A verificação cobre os documentos obrigatórios, sintaxe PowerShell e amostras de caminhos que devem ser ignorados pelo Git. Não há testes de ingestão/API/interface porque esses componentes ainda não existem. A execução hospedada pode ser acompanhada na aba Actions após o envio desta base.

O acesso Git HTTPS falhou dentro do processo restrito ao tentar iniciar o helper de autenticação. A consulta funcionou em execução autorizada fora dessa restrição, usando o helper do GitHub CLI sem expor tokens. O histórico remoto foi incorporado como base, preservando o commit inicial. A branch local passa a ser `main`.

Os commits foram enviados ao repositório público. A primeira execução do Actions encontrou uma diferença do PowerShell no Linux: `Get-Item` precisa de `-Force` para ler arquivos ocultos como `.gitignore`. O script foi corrigido para funcionar nesse ambiente; o histórico das execuções fica preservado no Actions.
