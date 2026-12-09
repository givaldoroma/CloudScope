# Problemas conhecidos

## IAM funciona, mas o bucket de relatórios retorna 404 BucketNotFound

Os relatórios CSV ficam em um namespace/bucket Oracle e exigem acesso específico. A falha não comprova sozinha ausência de relatórios nem uma causa IAM específica. Na validação do laboratório, Cost Analysis respondeu e foi usada como fonte separada, sem alterar políticas. Veja OCI-Status para os endpoints/resultados registrados. Não some o CSV e a API na mesma base.

Atualização de 09/12/2026: após o responsável aplicar uma política de leitura no compartimento raiz para um grupo efetivo da identidade e o destino Oracle correto, ListObjects e GetObject de uma amostra passaram. O cabeçalho proprietário foi reconhecido; nenhuma linha ou total do CSV foi importado. O código não criou nem alterou políticas.

Use `scripts/OCI-TestReports.ps1 -Scope Tenancy` para uma verificação atual de ListObjects e GetObject com amostra limitada; o diagnóstico fica em `.runtime/oci/cost-reports/`. O painel e OCI-Status mostram o diagnóstico da captura importada, que pode ser anterior à correção de acesso. Confira com o administrador o destino Oracle exato da definição de tenancy e o grupo efetivo do usuário, além do compartimento raiz e da home region. Veja o roteiro em [OCI-ONBOARDING.md](OCI-ONBOARDING.md#testar-acesso-aos-csvs-antes-de-replicar).

## SDK OCI e Python 3.14 da aplicação

O SDK consultado não declara suporte à versão 3.14. Por isso o coletor usa Python 3.13 em `.venv-oci`, separado da `.venv` da aplicação. Execute Setup-OCI depois de instalar Python 3.13 de 64 bits se ele estiver ausente. O script não substitui o Python da aplicação.

## Sessão expirada durante a coleta

A base local permanece disponível e não vira zero. Renove uma sessão ainda renovável com OCI-Refresh; se falhar, execute OCI-Login e conclua o MFA. A próxima execução do coletor relê a sessão. Não copie tokens para arquivos do projeto ou para o frontend.

## Totais da API divergentes ou captura recusada

O snapshot só é publicado se a consulta detalhada, a referência por serviço e o Parquet coincidirem exatamente por moeda. Se a fonte mudar entre as consultas ou retornar um esquema/precisão diferente, o manifesto anterior é preservado. Registre o erro sem credenciais e investigue a causa antes de repetir; não edite os custos recebidos para forçar a importação.

## `python` abre a Microsoft Store ou informa que Python não existe

Neste computador o launcher encontra Python 3.14.2. Use `py -3.14 --version` no PowerShell para conferir. Não é necessário reinstalar Python nesta fase. Os scripts futuros deverão usar explicitamente o interpretador do ambiente virtual do projeto.

## Git: `missing config key GIT_CONFIG_KEY_0`

A sessão pode ter recebido variáveis temporárias incompletas. Os scripts usam um helper que detecta essa condição, contorna somente durante o comando e restaura o valor anterior. Uma nova janela do PowerShell pode não apresentar o problema. Não apague configurações globais ou arquivos de credenciais para resolver esse erro.

## Falta nome ou e-mail nos commits

Escolha o nome que deseja tornar público e, se preferir, o endereço noreply exibido em GitHub → Settings → Emails. A configuração será feita apenas neste repositório. Não use um e-mail corporativo automaticamente.

## Ainda não consigo abrir o dashboard

Execute `scripts/Setup.ps1` e depois `scripts/Start.ps1`. A partir da versão 0.2.1, Windows PowerShell 5.1 e PowerShell 7 são suportados. Abra o endereço informado (padrão 127.0.0.1:8000). O modo local depende da API e não muda silenciosamente para dados fictícios em caso de erro. Verifique `.runtime/server.stderr.log` para falhas; os logs ficam fora do Git. Não exponha esse servidor em uma interface de rede.

## Stop.ps1 exige PowerShell 7 ao executar no Windows PowerShell 5.1

A versão 0.2.0 tinha uma exigência desnecessária de PowerShell 7 nos scripts de início e encerramento. A correção 0.2.1 suporta 5.1, substitui a consulta que usava `-NoProxy` por HttpClient compatível e preserva acentos com UTF-8 com BOM. Atualize o código e repita o mesmo comando; não é necessário instalar um terminal novo ou alterar a política de execução. A CI inclui preparação e ciclo de execução no Windows PowerShell 5.1, além das verificações com PowerShell 7.

## npm: UNABLE_TO_VERIFY_LEAF_SIGNATURE

O cliente npm precisa confiar na cadeia TLS da rede. Não use `strict-ssl=false` nem troque o registro para HTTP. Em rede corporativa, a equipe de TI deve orientar a cadeia de certificados aprovada. Uma tentativa temporária com os certificados públicos já confiados pelo Windows não resolveu a cadeia deste ambiente de desenvolvimento. A implementação foi concluída com pacotes oficiais baixados pela CI e instalados localmente de um cache com verificação de integridade; nenhuma configuração global foi alterada. O fluxo normal do projeto permanece `npm ci` por HTTPS.

## Porta ocupada ou instância já iniciada

Repetir Start com a mesma base e porta reutiliza a instância registrada. Para trocar base/porta, encerre com Stop. Se outra aplicação estiver usando a porta, escolha uma porta livre com `Start.ps1 -Port 8010`; não encerre o outro programa automaticamente. Stop compara PID e instante de criação para evitar encerrar um processo que reutilizou o identificador.

## Aviso de depreciação do TestClient

Starlette 1.10 emite aviso sobre a futura transição de httpx para httpx2 no cliente de testes. A versão httpx 0.29.0 está fixada e os testes passam; isso não é uma falha da API em execução. A migração deve ser avaliada junto a uma atualização controlada das dependências, sem esconder falhas de teste.

## Preparação ou testes sem acesso à pasta temporária

Durante a implementação assistida, o ambiente restrito bloqueou diretórios temporários do Python, afetando `ensurepip` e os testes. A execução foi feita com autorização fora dessa restrição, sem instalar ferramentas globais. No computador do usuário, execute os scripts normalmente, sem administrador; se uma política corporativa bloquear a pasta temporária, siga as orientações de TI, sem desativar a política.

## Importação recusada por formato ou correção

Consulte `docs/DATA.md`: o perfil exige nomes exatos de cabeçalho, UTF-8, ponto decimal, datas com fuso e indicadores explícitos. FOCUS é detectado, mas não importado. Correções e referências divergentes recusam o lote inteiro, preservando o manifesto anterior. Não remova o indicador ou troque referências para forçar a importação; valide a regra da fonte antes de ampliar o perfil.

## Arquivo maior que o limite inicial

Esta versão carrega um arquivo por vez e limita a entrada a 32 MiB descompactados/100.000 registros. Não foi dimensionada para relatórios grandes. Planeje uma evolução com processamento em lotes antes de usar fontes maiores; não remova o limite sem revisar o uso de memória e os testes.

## CI não encontra Python 3.14.2 em Ubuntu 26.04

O alias ubuntu-latest pode mudar de sistema. O Python fixado nesta entrega não estava disponível para Ubuntu 26.04 na primeira execução da fase 1. A matriz passou a usar explicitamente Ubuntu 24.04 e Windows Server 2025, mantendo a versão do interpretador definida para o teste.

## Bloqueio `.write.lock` após interrupção

Primeiro confirme que nenhuma importação está em execução. O bloqueio impede dois escritores de publicarem ao mesmo tempo; não o remova enquanto outro processo estiver ativo. Após confirmar uma interrupção, remova somente o arquivo `.write.lock` da base afetada pelo Explorador e repita a importação. Não apague `manifest.json` ou Parquets para tentar destravar. Arquivos não referenciados pelo manifesto ficam fora das consultas.

## Scripts bloqueados por política da organização

Não desative políticas corporativas. Registre a mensagem de erro sem incluir credenciais. A política observada no diagnóstico permitiu executar os scripts locais.

## Verificação no Linux não encontra `.gitignore`

Arquivos que começam com ponto são ocultos no Linux. Na primeira execução do Actions, `Get-Item` não os leu sem `-Force`, embora o caminho existisse. A leitura do tamanho dos arquivos agora usa `Get-Item -LiteralPath ... -Force`, mantendo a verificação dos documentos também no Linux.

## Push recusado por falta de permissão `workflow`

O GitHub CLI pode estar autenticado com acesso ao repositório, mas sem permissão para enviar `.github/workflows/checks.yml`. O commit local fica preservado e o envio é recusado. Renovar a autorização com `gh auth refresh --hostname github.com --scopes workflow` e concluir a confirmação no navegador. Depois, revisar o estado local e repetir somente o push; não criar outro commit idêntico nem remover a verificação para contornar a permissão. A primeira tentativa de envio desta base encontrou essa condição.

Nesta execução, o ambiente restrito também bloqueou a gravação da autorização na pasta de configuração do GitHub CLI. A autenticação foi concluída fora dessa restrição, com autorização do responsável. A permissão `workflow` foi confirmada pela API sem expor tokens. Um erro posterior ao login sobre `GIT_CONFIG_KEY_0` não desfez a autenticação; aplicar o helper de configuração Git descrito acima aos comandos seguintes.
