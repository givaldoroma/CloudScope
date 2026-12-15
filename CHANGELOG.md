# Registro de mudanças

## 0.8.0 — Catálogo financeiro e cenários fictícios

- PR #10 consolidado; leitura OneSubscription de assinaturas e linhas com moeda, vigência e saldos reportados.
- JSON monetário preservado como Decimal e Parquet, com captura por campos permitidos e reconciliação integral.
- Tela de créditos/contratos e simulador fictício de consumo diário, aportes e vencimento, com fórmulas explícitas.
- Configuração local, testes de paridade Decimal/BigInt e bloqueio de uso de saldos reais nas projeções desta etapa.

## 0.7.1 — Revisão local de proteção

- PR #9 consolidado; relatório privado dos fatos de backup, sem consultas OCI ou correções automáticas.
- Bancos AVAILABLE, STOPPED e encerrados separados; referência herdada do CDB sem duplicar achados nos PDBs.
- Datas e lacunas de cobertura preservadas; valores desconhecidos não viram zero nem avaliação de SLA.
- Exportação JSON atômica com proteção de catálogos/destinos existentes, roteiro de reprodução e testes fictícios.

## 0.7.0 — Backups e políticas dos bancos

- Consulta somente leitura de configuração e histórico OCI, com política DBRS quando houver vínculo explícito.
- Referência de CDB para PDB sem duplicar quantidade de backups; campos desconhecidos e fontes não exaustivas explícitos.
- Catálogo regional separado, preservação de snapshots, rota local GET, filtros e detalhes de proteção.
- Exemplo público inteiramente fictício e testes de paginação, proveniência, falhas e exclusão de credenciais. Nenhum teste de restauração ou SLA presumido.


## 0.6.0 — Cobertura regional em lotes (fase 4C)

- Consolidação do PR #7 e ampliação regional somente leitura, com lotes sequenciais, checkpoint, retomada e interrupção por autenticação.
- Snapshots validados por região, migração preservando Parquets/manifestos anteriores e visão consolidada sem duplicação ou perda de outras regiões.
- Matriz regional de registros, confirmações, datas, tentativas e falhas; regiões indisponíveis ou não consultadas não viram zero.
- Datas de cada registro/folha e horário de publicação do conjunto separados. Falhas mantêm o snapshot regional anterior explicitamente identificado.
- Scripts legados encaminham atualizações para o fluxo regional quando necessário. Limites por captura permanecem preservados.
- Exemplo fictício com regiões com dados, consulta vazia e região não consultada, separado das evidências reais do laboratório.

## 0.5.0 — Bancos e CDB/PDB (fase 4B)

- Descoberta regional por Search e ListPluggableDatabases, com detalhes por APIs de Database e versões por Database Home, sem SQL remoto ou novas dependências.
- Snapshot próprio de bancos, validação de proveniência/vínculos/contagens, deduplicação de PDBs, reconciliação integral do Parquet e preservação da visão anterior em descoberta incompleta.
- Classificação CDB/não CDB somente com evidência explícita; campo ausente permanece desconhecido. Autônomos e contêineres autônomos mantêm tipos próprios.
- Tela Bancos e CDB/PDB com filtros, navegação por contêiner, detalhes, distinção estado OCI/abertura e acesso aos registros não confirmados.
- Dez registros fictícios independentes para a demonstração; dados reais e falhas permanecem em evidência privada e não entram na publicação.
- Testes de conta/hash/provas de consulta, vínculos inválidos, paginação, reimportação e publicação interrompida. A pendência financeira dos CSVs permanece registrada.

## 0.4.0 — Inventário inicial de Compute e volumes

- Descoberta regional por OCI Resource Search e detalhes por GetInstance, GetVolume e GetBootVolume, somente leitura, com metadados permitidos e cobertura parcial explícita.
- Snapshots de inventário isolados dos custos, reconciliação integral com Parquet, conta vinculada, histórico imutável e repetição sem duplicação.
- Falha de busca preserva a visão anterior e registra a tentativa; falha de detalhe mantém o item do índice como não confirmado, sem capacidade presumida.
- API local de inventário e tela React com filtros, busca, paginação, detalhes, data/escopo e acessos executados.
- Oito recursos fictícios no exemplo local/público, gerados independentemente das capturas reais. Bancos e CDB/PDB permanecem para o próximo bloco.
- Teste real inicial na home region do laboratório, com evidências privadas; novas verificações offline de coleta, publicação, filtros e privacidade.

### Acesso e auditoria dos relatórios CSV incorporados nesta entrega

- Auditoria de arquivos completos pelo novo OCI-ValidateCsv: limites de download/descompactação, tamanho/MD5/SHA-256, conferência de todas as linhas, somas Decimal/inteira/Parquet e testes de importação/repetição em bases isoladas.
- Perfil CSV v2 opcional com dois aliases de cabeçalho comprovados e DECIMAL(38,18); v1 preservado. Mistura de perfis e arredondamento silencioso recusados.
- Linhas rejeitadas preservadas em Parquet de auditoria separado do painel. Moeda ausente, inclusive em custo zero, e correções bloqueiam a publicação financeira do arquivo inteiro.
- Referências de correção localizadas e ramificações/ciclos reportados sem presumir regra de substituição ou estorno. A auditoria real reconciliou somas literais, mas não aprovou a ingestão financeira dos arquivos.

- Novo `OCI-TestReports.ps1 -Scope Tenancy` para verificar ListObjects e GetObject pelo SDK na home region, sem importar custos ou alterar IAM.
- Download limitado a 64 KiB, inspeção limitada do cabeçalho e diagnóstico privado fora do Git; falha de acesso e listagem vazia não são tratadas como sucesso ou consumo zero.
- Testes offline de acesso, erros, privacidade e limites, compatíveis com o ambiente isolado do coletor e Windows PowerShell 5.1.
- Roteiro para o administrador revisar grupo, destino Oracle e política no compartimento raiz antes de repetir a verificação no cliente.
- Acesso confirmado no laboratório após aplicação manual da política de leitura. Cabeçalho proprietário reconhecido, sem validação financeira ou importação de CSV real.

## 0.3.0 — Integração de custos OCI pelo SDK

- Coletor SDK OCI isolado em Python 3.13; aplicação mantida no Python 3.14.
- Descoberta de home region, regiões inscritas e compartimentos IAM acessíveis, com operações/endpoints/falhas registrados localmente.
- Fonte Cost Analysis: snapshots diários por serviço/região/compartimento, dados reais parciais, sem previsão e sem individualização de recursos.
- JSON bruto preservado antes de conversão em float; Decimal/DECIMAL(38,18), reconciliação exata por moeda e BigInt no frontend.
- Atualização de um dia substitui a revisão ativa sem duplicar custos; histórico imutável e bases CSV/API isoladas.
- Diagnóstico de cobertura no painel, status offline e scripts de preparação, renovação e sincronização. Limitação de acesso a relatórios CSV registrada sem presumir consumo zero.
- Teste real em laboratório autorizado; dados, nomes, valores e credenciais reais fora do Git e da demonstração pública. CI e exemplos continuam fictícios.

### Preparação e autenticação

- Diagnóstico local de perfis sem abrir chaves/tokens ou imprimir identificadores de credenciais.
- Login temporário pelo navegador em configuração separada fora do repositório, preservando o DEFAULT e copiando backup da configuração própria antes de reutilizá-la.
- Roteiro de laboratório, separação autenticação/IAM, fontes de custos e matriz inicial de consulta documentados.
- SDK mantido fora do Python 3.14 da aplicação; coleta real validada posteriormente pelo ambiente isolado e pela fonte Cost Analysis.

## 0.2.1 — Compatibilidade com Windows PowerShell nativo

- Corrigidos Start/Stop para aceitar Windows PowerShell 5.1, mantendo o suporte ao PowerShell 7.
- Consulta de saúde sem proxy e com timeout por HttpClient compatível; verificações de versões sem problemas de aspas em comandos nativos.
- Scripts salvos em UTF-8 com BOM para preservar acentos no 5.1, com verificação automática da codificação.
- Acrescentada preparação e ciclo iniciar/reutilizar/encerrar no Windows PowerShell 5.1 à CI.
- README e roteiro de reprodução atualizados; sem alterações nos dados importados.

## 2026-12-07 — 0.2.0: API e dashboard de custos

- API FastAPI somente leitura com filtros parametrizados, fotografia consistente, paginação e metadados de origem/cobertura.
- Dashboard React/TypeScript com indicadores, evolução, serviços, filtros, busca, detalhes e exportação CSV de todas as páginas filtradas.
- Precisão decimal preservada e moedas isoladas; modo estático usa BigInt para somas.
- Scripts para preparar, iniciar, verificar e encerrar a aplicação em loopback, com controle da instância.
- Build público separado da API, gerado exclusivamente do exemplo fictício interno.
- Dependências fixadas em locks; testes de ingestão/API e frontend, dois builds e ciclo de início/encerramento na CI Windows/Linux.
- Roteiro de reprodução pelo Git e documentação atualizados. Integração OCI real permanece na fase 3.

## 2026-12-03 — Fase 1: ingestão local de custos

- Exemplo fictício reproduzível com 84 registros, três serviços, duas regiões e dois compartimentos; total USD 1333.50000000.
- Inspeção CSV/CSV.GZ com identificação de formato proprietário OCI ou FOCUS.
- Perfil restrito `oci-proprietary-v1`: validação de esquema, períodos, moeda, decimais e referências.
- Parquet com valores DECIMAL(28,8), reconciliação por moeda e consulta DuckDB 2.0.1.
- Reimportação sem duplicação por conteúdo e referências, inclusive arquivos sobrepostos.
- Manifesto atômico e bloqueio de escritor; ausência de dados retorna nulo.
- Scripts de preparação, demonstração, importação e testes; roteiro para reproduzir pelo Git e fixar a revisão.
- Testes automatizados e workflow Windows/Linux, sem credenciais OCI.
- Correções da fonte recusadas com mensagem explícita; ainda sem teste com dados reais, API ou dashboard.

## 2026-12-03 — Base local da fase 0

- Diagnóstico das ferramentas existentes, Git e autenticação GitHub.
- README, roteiro de fases, arquitetura, regras dos dados e orientação de portfólio.
- Exclusões de credenciais, dados, bancos e arquivos gerados.
- Scripts PowerShell de diagnóstico e verificação, com contorno temporário da configuração Git incompleta.
- Workflow inicial para verificar a base documental e scripts.
- Licença MIT para o código original.
- Autoria configurada localmente com os valores confirmados pelo responsável.
- Repositório remoto conectado e histórico inicial preservado na branch `main`.
- Publicação pública autorizada; esta entrega envia a base documental e o workflow inicial. O status hospedado fica disponível na aba Actions.
- Commits enviados ao repositório público, preservando o histórico inicial.
- Corrigida a leitura de arquivos ocultos na verificação PowerShell executada no Linux do GitHub Actions.
