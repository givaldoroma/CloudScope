# Reproduzir a fase 1 pelo Git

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

Não há integração OCI nesta fase. Use somente um arquivo cujo acesso já tenha sido autorizado. Antes de importar, confira [o perfil suportado](DATA.md). No PowerShell, dentro do projeto:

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

Ainda não foi feito teste com CSV real. A primeira validação do cliente deve revisar especialmente os campos de custo e as regras de correção. Entradas que não possam ser interpretadas são recusadas sem publicar parcialmente o lote.

## Arquivos locais e backup

- `data/demo/input/`: CSV/CSV.GZ fictícios gerados.
- `data/demo/store/`: manifesto, dados brutos e Parquet da demonstração.
- `data/client/store/`: eventual base real separada.

Todos ficam fora do Git. A data de modificação local registrada não é a data de atualização confirmada pela Oracle. Para backup privado, aguarde o fim da importação e copie a pasta completa da base, incluindo `manifest.json`, `raw/` e `parquet/`. Não envie a cópia ao GitHub.
