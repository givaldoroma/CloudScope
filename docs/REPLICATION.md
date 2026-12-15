# Reproduzir o CloudScope pelo Git

## Cobertura regional — 0.6.0 / fase 4C

Siga [REGIONAL](REGIONAL.md) para consultar em lotes, preservar regiões anteriores, retomar pelo checkpoint e interpretar consulta vazia versus indisponibilidade. O script padrão usa duas regiões por lote e a identidade própria do cliente. Capturas e relatórios são privados; o publicador gera somente a cobertura fictícia interna. Registre o commit e confira datas por região antes de interpretar contagens como atuais.

## Bancos, CDBs e PDBs — 0.5.0 / fase 4B

Depois de validar o exemplo, siga [DATABASES](DATABASES.md). O comando OCI-Databases usa a sessão do próprio cliente e APIs do plano de controle, sem credenciais SQL. O padrão é a home region e a autorização da tenancy deve ser confirmada antes da primeira coleta. Vínculos/classificação/desconhecimento e falhas ficam explícitos; não copie capturas ou sessões do laboratório. O fixture público tem dez registros gerados do zero, separados dos dados reais e dos custos. A versão 0.5.0 corresponde à extensão de inventário, mantendo a fase de créditos/projeções no roteiro.

## Inventário opcional — 0.4.0

Siga [PHASE4](PHASE4.md) depois de validar o exemplo fictício. O comando OCI-Inventory consulta os tipos e regiões selecionados, publica snapshots separados dos custos e mantém diagnóstico das falhas. A primeira coleta usa a home region; não presume inventário completo da conta. Login, perfil e pasta devem pertencer ao cliente, sem copiar a sessão do laboratório. Para testar sem OCI, Demo.ps1 gera também oito recursos fictícios, visíveis no menu Inventário. A auditoria CSV bloqueada permanece uma pendência financeira independente.

## Extensão opcional para custos reais — 0.3.0

Valide primeiro o exemplo fictício abaixo. Depois, para a conexão real, siga OCI-ONBOARDING: Python 3.13 de 64 bits para o coletor separado, Setup-OCI, login/MFA da identidade autorizada e OCI-Sync com escopo explícito da tenancy inteira. A aplicação continua em Python 3.14. As versões 0.2.0/0.2.1 preservam o dashboard anterior; 0.3.0 acrescenta a fonte Cost Analysis pelo SDK.

Use uma pasta de base por conta e fonte. Não copie a sessão do laboratório para o cliente. Se a autorização do cliente for só de parte da conta, não execute o coletor atual de custos da tenancy inteira; será preciso adequar escopo e IAM primeiro. Registre o commit, versões, período UTC, origem, totais por moeda e resultado da reconciliação em evidência privada. Não publique capturas reais nem bases no GitHub.

O teste do coletor é `scripts/Test-OCI.ps1`, offline e com dados fictícios. A CI nunca precisa de tokens ou chaves. O acesso ao CSV de relatórios é independente de Cost Analysis; HTTP 404 não é interpretado como consumo zero.

Para validar o acesso aos relatórios CSV com a sessão do próprio cliente, execute `scripts/OCI-TestReports.ps1 -Scope Tenancy -Profile <PERFIL_DO_CLIENTE> -Store .\data\client\store`. O comando confirma ListObjects e GetObject de uma amostra de até 64 KiB na home region, sem importar custos. Aplique o [roteiro IAM](OCI-ONBOARDING.md#testar-acesso-aos-csvs-antes-de-replicar) somente se necessário, pelo administrador do cliente; não copie o identificador do grupo do laboratório. Guarde o diagnóstico de `.runtime/oci/cost-reports/` como evidência privada junto do commit usado. Acesso e cabeçalho reconhecido não validam linhas, correções ou totais do CSV.

A etapa seguinte é `scripts/OCI-ValidateCsv.ps1 -Scope Tenancy -Profile <PERFIL_DO_CLIENTE> -Store .\data\client\store`, que confere arquivos completos em bases de teste próprias. Leia [CSV-VALIDATION](CSV-VALIDATION.md). No laboratório, a auditoria preservou as linhas e reconciliou as somas literais, mas recusou a publicação financeira por moeda ausente e correções. Esse resultado não libera o CSV para o cliente. O perfil opcional v2 corrige as diferenças comprovadas de cabeçalho/precisão; ele não presume regras para os dados incompletos.

## Atualização da fase 2

Além do Python, o dashboard precisa de **Node.js 22.12 ou superior, npm e Windows PowerShell 5.1 ou PowerShell 7** no Windows. Referência local/CI: Node 22.13.1. A versão 0.2.1 corrige a execução no terminal nativo 5.1, sem exigir a instalação de outro PowerShell. Em cópia limpa do Git, `Setup.ps1` prepara também o frontend e usa as versões fixadas em `requirements.lock.txt` e `frontend/package-lock.json`.

Para o teste visual, execute na pasta clonada `scripts/Start.ps1` e abra `http://127.0.0.1:8000`; finalize com `scripts/Stop.ps1`. `scripts/Test.ps1` verifica backend, cálculos do frontend, TypeScript e builds. O critério permanece 84 registros e USD 1333.50000000. O recorte Compute/sa-saopaulo-1/demo-laboratorio em 05–06/01/2026 deve retornar 2 registros e USD 21.00000000.

Para a reprodução de uma entrega, registre o commit completo e as versões locais; não copie `node_modules`, `.venv` ou dados de cliente para o Git. A versão 0.1.0 preserva a fase 1 de linha de comando; a versão 0.2.0 acrescenta o dashboard. Uma base real já importada é selecionada explicitamente com `Start.ps1 -Store .\data\client\store`, após encerrar a demo. O servidor é local e não tem autenticação para exposição em rede.

Os passos abaixo continuam válidos para baixar e testar a ingestão; para o ciclo visual completo, siga os três passos do README atualizado.

O Git distribui código e scripts; não distribui credenciais nem bases locais. Primeiro reproduza o teste fictício em uma cópia limpa. Não copie `.venv` entre computadores: recrie-a.

## Pré-requisitos

Windows de 64 bits, Git, PowerShell e Python 3.14 de 64 bits com launcher `py`. Referência testada: Python 3.14.2. O script valida a série 3.14; DuckDB está fixado em 2.0.1. Internet é necessária na preparação inicial. Não é necessário login GitHub para clonar este repositório público.

Inspecione ferramentas antes de instalar e use os canais oficiais/políticas do cliente. Instalação de ferramentas do sistema não está automatizada. Atualizações de segurança do interpretador devem ser avaliadas antes de uso com dados do cliente.

## Primeira reprodução: três passos

Abra o PowerShell na pasta onde deseja criar o projeto. Se a subpasta `CloudScope` já existir, confira a cópia existente ou escolha outro destino; não apague arquivos automaticamente.

1. Baixar o código, registrar a revisão e preparar:

```powershell
git clone https://github.com/givaldoroma/CloudScope.git
Set-Location .\CloudScope
git rev-parse HEAD
.\scripts\Setup.ps1
```

Esperado: código local, identificador do commit e DuckDB 2.0.1 instalado na `.venv`. Guarde o hash do commit no registro privado do teste. Este bloco usa a versão atual de `main`, que pode avançar.

2. Executar o exemplo:

```powershell
.\scripts\Demo.ps1
```

Esperado: 84 registros, USD 1333.50000000, origem `demo-v1`, tipo `synthetic`; CSV.GZ reconhecido como repetição. Não há credenciais ou consultas OCI.

3. Conferir as regras:

```powershell
.\scripts\Test.ps1
```

Esperado: todos os testes com `OK`. Nenhum processo de servidor permanece ativo ao terminar.

## Fixar a revisão de um teste anterior

Para repetir exatamente o código de uma execução anterior, use o hash completo registrado. Execute na cópia do projeto; o PowerShell pedirá o identificador:

```powershell
$cloudScopeRevision = Read-Host 'Cole o hash completo do commit validado'
if ($cloudScopeRevision -notmatch '^[0-9a-fA-F]{40}$') { throw 'Informe um hash Git completo de 40 caracteres.' }
git fetch origin
if ($LASTEXITCODE -ne 0) { throw 'Falha ao consultar o remoto.' }
git switch --detach $cloudScopeRevision
if ($LASTEXITCODE -ne 0) { throw 'Confira alterações locais e o hash; não use --force.' }
.\scripts\Setup.ps1
```

Esperado: código posicionado na revisão escolhida e dependências dessa revisão instaladas. `detach` permite testar o commit sem criar uma branch. Para voltar depois, execute `git switch main` na mesma pasta. Registre também a versão exata de Python; o script aceita a série 3.14, mas o interpretador do sistema não é instalado pelo projeto.

## Evidências do teste do cliente

Guardar fora do repositório público: commit, data, sistema operacional, versões de Python/DuckDB, saída de `Test.ps1` e resumo do exemplo. Para dados reais, acrescentar origem autorizada, tipo, moeda, período, hash, totais da fonte, totais importados e cobertura conhecida. O total fictício não é consumo nem economia do cliente.

## CSV real: etapa separada

O teste de acesso pelo SDK baixa somente uma amostra e não faz ingestão automática dos relatórios. Para importar manualmente, use um arquivo completo cujo acesso já tenha sido autorizado. Antes de importar, confira [o perfil suportado](DATA.md). No PowerShell, dentro do projeto:

```powershell
$cloudScopeCsv = Read-Host 'Caminho completo do CSV ou CSV.GZ autorizado'
& .\.venv\Scripts\python.exe .\backend\cloudscope_cli.py inspect $cloudScopeCsv
```

Esperado: formato detectado, colunas e `supported`. Isso verifica o cabeçalho; as linhas ainda serão validadas na importação. FOCUS e correções não são suportados. Não publique saídas com nomes/valores reais.

Após confirmar o perfil, na mesma janela, solicite uma origem local estável e importe em base separada, classificando conservadoramente como parcial:

```powershell
$cloudScopeSource = Read-Host 'Identificador local e estável desta origem'
.\scripts\Import-Costs.ps1 -File $cloudScopeCsv -SourceId $cloudScopeSource -Kind partial -Store .\data\client\store
```

Esperado: validação, linhas novas/repetidas e totais por moeda. Confira os totais da fonte com o relatório original. `partial` não declara completude. Cada base aceita apenas uma origem, tenancy e tipo; mantenha cada cliente em sua própria pasta.

O laboratório confirmou listagem, download de amostra e reconhecimento de cabeçalho; a ingestão financeira de um CSV real ainda não foi validada. A primeira validação deve revisar especialmente os campos de custo e as regras de correção. Entradas que não possam ser interpretadas são recusadas sem publicar parcialmente o lote.

## Arquivos locais e backup

- `data/demo/input/`: CSV/CSV.GZ fictícios gerados.
- `data/demo/store/`: manifesto, dados brutos e Parquet da demonstração.
- `data/client/store/`: eventual base real separada.

Todos ficam fora do Git. A data de modificação local registrada não é a data de atualização confirmada pela Oracle. Para backup privado, aguarde o fim da importação e copie a pasta completa da base, incluindo `manifest.json`, `raw/` e `parquet/`. Não envie a cópia ao GitHub.

## Backups e políticas

Após bancos e cobertura regional, siga [BACKUPS](BACKUPS.md) com identidade própria e apenas leitura. Compare configuração, histórico e herança CDB/PDB; registre lacunas de fonte e não classifique conformidade sem metas aprovadas. Não copie capturas ou sessões do laboratório.

## Créditos, contratos e projeções

Siga [PHASE5](PHASE5.md) com uma identidade própria do cliente. Primeiro valide o catálogo sintético e os cenários; depois consulte somente as fontes financeiras autorizadas. Moedas, assinaturas, linhas e cenários permanecem separados. A versão atual bloqueia cenários vinculados a saldos reais.
