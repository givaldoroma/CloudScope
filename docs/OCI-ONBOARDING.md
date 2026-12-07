# Fase 3 — Conexão OCI por etapas

## Estado real

**Implementado nesta etapa 3.1:** diagnóstico local de perfis sem ler chaves/tokens, prévia e roteiro de login temporário pelo navegador, configuração separada fora do Git e backup antes de reutilizá-la. Compatível com Windows PowerShell 5.1 e PowerShell 7. Testes usam somente arquivos fictícios e não precisam de acesso à OCI.

**Depende do responsável:** concluir o login/MFA na própria conta de laboratório. A existência de arquivos não comprova autenticação nem permissões; o diagnóstico mantém ambos como não verificados.

**Ainda não implementado/concluído:** coleta de dados reais pelo SDK, descoberta de cobertura autorizada, download de relatórios, validação do esquema real e alimentação do painel real. A fase 3 permanece em andamento. A aplicação e a demonstração pública continuam funcionando com o exemplo fictício das fases 1–2.

## Por que a configuração é separada

O diagnóstico encontrou um perfil antigo cuja chave referenciada não estava disponível. A OCI CLI 3.65.0 tentava consultar essa chave até durante o comando de ajuda de autenticação. Foi verificado que um `--config-file` explícito, separado e vazio permite consultar a ajuda normalmente. O login do CloudScope usa esse caminho separado tanto para leitura quanto para gravação e não altera o DEFAULT anterior.

Local padrão: `.oci/cloudscope/config` dentro da pasta de usuário do Windows. Os arquivos de sessão ficam em `.oci/cloudscope/sessions`; backups da configuração separada ficam em `.oci/cloudscope/backups`. Tudo está fora do repositório. O preparador recusa caminhos de credenciais dentro do projeto e recusa usar a configuração DEFAULT original como destino.

## Primeiros três passos — laboratório pessoal

Execute no PowerShell nativo, sem administrador. A OCI CLI deve estar instalada; neste computador ela já estava disponível, versão 3.65.0.

1. Entrar na pasta do projeto. Neste computador:

```powershell
Set-Location 'C:\Users\Givaldo\Documents\ChatGPT\CloudScope'
```

2. Iniciar o login interativo:

```powershell
.\scripts\OCI-Login.ps1
```

Resultado esperado: navegador aberto para autenticação Oracle, perfil `CLOUDSCOPE_LAB` e região inicial de autenticação `us-ashburn-1`. Essa região inicial reaproveita a referência existente; **não comprova a home region nem a cobertura de coleta**. Se precisar de outra região comercial para autenticar, o script aceita `-Region` com o identificador OCI. A home region será consultada antes de acessar os relatórios.

3. No navegador, confirmar a própria conta de laboratório e concluir login/MFA. Voltar ao terminal e seguir eventuais perguntas da CLI até aparecer `Login concluído`. Se precisar informar um perfil, usar `CLOUDSCOPE_LAB`. Não colar chaves, tokens, passphrases ou o arquivo de configuração no chat.

O comando cria uma sessão temporária, sem criar recursos de infraestrutura ou alterar políticas IAM. A sessão normalmente expira; ela não é uma configuração de coleta agendada permanente. A renovação será orientada após o primeiro teste. O login deve ser executado pelo responsável pela identidade.

## Diagnóstico seguro e prévia

Na mesma pasta, `scripts/OCI-Check.ps1` informa versão da CLI, nomes de perfis, região válida, presença de arquivos e campos ausentes. Não abre o conteúdo de chave/token e não faz chamadas de rede. `files_present` significa somente que os arquivos existem; não significa autenticação válida.

`scripts/OCI-Login.ps1 -Preview` mostra o plano sem criar arquivos nem iniciar login. Os diagnósticos reais são locais; não devem ser copiados para documentação pública ou capturas do portfólio.

## Autenticação e IAM são verificações distintas

Autenticação responde **quem está acessando**. O login/MFA produz uma sessão vinculada à identidade usada no navegador. IAM responde **o que essa identidade pode consultar**. Uma sessão válida não garante acesso a custos ou a todos os compartimentos. A aplicação continuará restrita a operações de leitura; permissões de administrador não são requisito do produto.

Não criar políticas preventivamente. Primeiro verificar o acesso existente no laboratório. Se uma operação for negada, registrar operação, região e compartimento e revisar a permissão correspondente. Não transformar erro de acesso em lista vazia ou consumo zero.

## Matriz inicial de consulta a validar após o login

| Fonte/operação | Finalidade | Permissão ou acesso necessário |
| --- | --- | --- |
| IAM GetTenancy/ListRegionSubscriptions | Home region e regiões inscritas | TENANCY_INSPECT; modelo de política: inspect tenancies |
| IAM ListCompartments/GetCompartment | Compartimentos visíveis e hierarquia autorizada | COMPARTMENT_INSPECT; modelo: inspect compartments |
| Object Storage ListObjects/GetObject no namespace de relatórios | Listar/baixar relatórios proprietários de custos | Acesso específico de leitura aos objetos dos relatórios na tenancy Oracle que os hospeda |

Os relatórios de custos são armazenados no namespace `bling`, em um bucket identificado pela tenancy do cliente, na home region. O acesso aos relatórios é distinto do acesso a buckets comuns do cliente e de serviços como Monitoring/Audit. Eles podem conter custos da tenancy inteira; filtrar o painel por compartimento **não reduz o alcance da credencial nem autoriza acessar custos fora do escopo acordado**.

Modelos para revisão por quem administra IAM, somente se o acesso necessário estiver ausente. O grupo e seu domínio devem ser adaptados à conta antes de qualquer uso:

```text
Allow group <GRUPO_AUTORIZADO> to inspect tenancies in tenancy
Allow group <GRUPO_AUTORIZADO> to inspect compartments in tenancy
```

Para relatórios de custos, a Oracle documenta a referência pública abaixo; esse OCID identifica a tenancy da Oracle que hospeda os relatórios, não a conta do laboratório:

```text
define tenancy usage-report as ocid1.tenancy.oc1..aaaaaaaaned4fkpkisbwjlr56u7cj63lf3wffbilvqknstgtvzub7vhqkggq
endorse group <GRUPO_AUTORIZADO> to read objects in tenancy usage-report
```

Nenhum script deste projeto cria ou modifica essas políticas. Acesso a inventário de Compute/Database, CDB/PDB, métricas, backups, Cloud Guard, Audit e redes será definido por API e módulo em suas entregas próprias; não se concede `manage all-resources` para habilitar o CloudScope.

## Próximas etapas, ainda pendentes

**3.2 — Sessão e cobertura:** validar a sessão, identificar home region, regiões inscritas e compartimentos acessíveis, distinguir falhas de rede/autenticação/IAM e registrar a cobertura local. Identificar os relatórios disponíveis sem presumir completude ou consumo zero.

**3.3 — SDK e dados reais:** preparar o SDK em runtime Python oficialmente compatível, implementar as consultas somente leitura e baixar um conjunto pequeno e delimitado de relatórios. O aplicativo atual usa Python 3.14; a documentação/metadados consultados do SDK não declaram essa versão como suportada. O SDK ainda não foi instalado na `.venv` da aplicação. A escolha prevista é um coletor separado em Python 3.13, a confirmar pelos requisitos oficiais e testes, preservando a aplicação existente.

Depois, inspecionar o formato e as colunas reais antes de importar. O perfil inicial recusa FOCUS e correções marcadas e limita cada arquivo a 32 MiB descompactados/100.000 registros. Se o relatório não atender a esse contrato, ampliar o importador com testes antes de publicar valores no painel. Conservar origem, moeda, período, hash, atualização e condição parcial; não misturar relatórios sobrepostos ou fontes diferentes.

## Fontes oficiais consultadas

- [Configuração de SDK e CLI](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/sdkconfig.htm)
- [Autenticação temporária da CLI e uso no SDK Python](https://docs.oracle.com/en-us/iaas/Content/API/SDKDocs/clitoken.htm)
- [Parâmetros de session authenticate](https://docs.oracle.com/en-us/iaas/tools/oci-cli/latest/oci_cli_docs/cmdref/session/authenticate.html)
- [Permissões IAM por operação](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/iampolicyreference.htm)
- [Relatórios de custos e política específica](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costusagereportsoverview.htm)
- [Localização/listagem de relatórios](https://docs.oracle.com/en-us/iaas/Content/Billing/Tasks/list-cost-usage-report.htm)
- [Metadados oficiais do SDK Python](https://pypi.org/project/oci/)
