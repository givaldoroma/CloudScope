# CloudScope

Análise de custos, inventário e governança da Oracle Cloud Infrastructure (OCI), construída em fases como portfólio profissional. A versão 0.8.0 inicia créditos, contratos e projeções com catálogo OneSubscription somente leitura e cenários inteiramente fictícios. Mantém custos, inventários, backups e relatórios privados separados, com origem e limites explícitos.

## Primeira versão funcional — fase 2

Aplicação local com **React/TypeScript + FastAPI**, usando a ingestão CSV/CSV.GZ → validação → Parquet → DuckDB. Funciona sem credenciais OCI no modo demonstração.

Disponível: total do período, média por dia com registros, evolução dos custos, custos por serviço, filtros de período UTC/serviço/região/compartimento/moeda, busca literal, tabela paginada, detalhes dos registros e exportação CSV do recorte inteiro. Valores monetários mantêm precisão decimal; moedas nunca são somadas entre si.

O exemplo contém **84 registros inteiramente fictícios e USD 1.333,50**, de 05 a 11/01/2026. A ingestão é repetível sem duplicação. São apenas os intervalos presentes no arquivo, não uma declaração de cobertura contínua.

[Verificações automatizadas](https://github.com/givaldoroma/CloudScope/actions) · [Detalhes da fase 2](docs/PHASE2.md) · [Roteiro de evolução](docs/ROADMAP.md)

![Painel CloudScope com dados inteiramente fictícios](docs/screenshots/dashboard.jpg)

[Captura do layout móvel](docs/screenshots/mobile.jpg). As imagens representam somente o exemplo fictício interno.

## Aplicação completa local — Windows PowerShell 5.1 ou PowerShell 7

Pré-requisitos: Git, Python 3.14 de 64 bits com launcher `py`, Node.js 22.12 ou superior e npm. Os scripts funcionam no Windows PowerShell 5.1 nativo e no PowerShell 7; não é necessário trocar o terminal. Referências locais: Python 3.14.2, Node 22.13.1, Windows PowerShell 5.1.26100.9818 e PowerShell 7.6.9. A preparação usa internet, instala bibliotecas somente na `.venv`/`frontend/node_modules` e compila a interface. Não instala ferramentas globais, não exige administrador e não precisa de OCI.

Na primeira execução, três passos:

1. **Preparar**, na pasta do projeto. Neste computador:

```powershell
Set-Location 'C:\Users\Givaldo\Documents\ChatGPT\CloudScope'
.\scripts\Setup.ps1
```

Esperado: dependências instaladas conforme os arquivos de versões fixadas, build concluído e `Ambiente preparado`. Não é necessário ativar a `.venv` ou editar configurações.

2. **Iniciar** e abrir o endereço informado:

```powershell
.\scripts\Start.ps1
```

Esperado: `CloudScope iniciado: http://127.0.0.1:8000`. Abra esse endereço no navegador. Por padrão, o script prepara a base fictícia se ela ainda não existir. Iniciar novamente reutiliza a mesma instância. API e interface usam a mesma origem; o servidor aceita conexões somente do próprio computador.

3. **Encerrar**, quando terminar:

```powershell
.\scripts\Stop.ps1
```

Esperado: `CloudScope encerrado`. Os dados são preservados; executar novamente informa que não há instância registrada.

## Verificar o resultado

No painel inicial, confira **84 registros** e **US$ 1.333,50**. Selecione 05–06/01/2026, Compute, sa-saopaulo-1 e demo-laboratorio: todos os indicadores e a tabela devem mostrar **2 registros e US$ 21,00**. Limpar os filtros restaura a visão do período disponível. A busca também afeta os indicadores. Detalhes mostram a precisão original; o CSV exporta todas as páginas filtradas.

Para executar as verificações completas, no PowerShell dentro do projeto:

```powershell
.\scripts\Test.ps1
```

Esperado: testes Python e TypeScript aprovados, verificação de tipos e os dois builds concluídos. Os testes usam dados fictícios em diretórios temporários. O script pode rodar com o painel aberto. A demonstração de ingestão da fase 1 continua disponível por `scripts/Demo.ps1`.

## Demonstração pública estática

[Abrir demonstração fictícia](https://givaldoroma.github.io/CloudScope/). O site é atualizado automaticamente após as verificações da versão principal.

A publicação do portfólio usa um build separado (`npm run build:demo`) e um snapshot que o gerador cria do zero a partir do exemplo fictício. Funciona sem FastAPI e sem consultas OCI. O workflow de publicação é acionado somente depois da aprovação das verificações da `main`.

O modo local nunca troca silenciosamente para a demonstração quando a API falha. Dados reais não são usados no build público. Consulte [a arquitetura](docs/ARCHITECTURE.md) e [o contrato da API](docs/PHASE2.md).

## Reproduzir pelo Git no ambiente do cliente

**Fase 3 implementada:** diagnóstico local, login temporário e coleta de custos pela API Cost Analysis, com reconciliação e revisão de snapshots diários. Siga [OCI-ONBOARDING](docs/OCI-ONBOARDING.md). O coletor opcional usa Python 3.13/SDK OCI em `.venv-oci`; a aplicação permanece em Python 3.14. Configuração e tokens ficam fora do repositório. O coletor não é necessário para usar a demonstração fictícia.

O acesso aos relatórios CSV também pode ser testado por `scripts/OCI-TestReports.ps1 -Scope Tenancy`: listagem e download de uma amostra limitada, sem importação. As duas operações foram confirmadas no laboratório após uma política de leitura aplicada manualmente pelo responsável. Veja o [roteiro para replicar no cliente](docs/OCI-ONBOARDING.md#testar-acesso-aos-csvs-antes-de-replicar). Linhas e totais de CSV real ainda precisam de validação própria.

Para conferir arquivos completos, use `scripts/OCI-ValidateCsv.ps1 -Scope Tenancy` após login, dentro da pasta do projeto. A [auditoria CSV](docs/CSV-VALIDATION.md) preserva todas as linhas, confronta somas decimais/inteiras/Parquet e testa a importação em bases separadas. O perfil opcional `oci-proprietary-v2` aceita variantes conhecidas de cabeçalho e até 18 casas, sem arredondamento. Os arquivos reais auditados apresentaram moedas ausentes e correções e foram bloqueados para importação financeira; reconciliação das somas literais não é aprovação para uso no cliente.

**Fase 4A — inventário:** após autenticar a conta autorizada, execute `scripts/OCI-Inventory.ps1 -Scope Tenancy` para Compute, volumes de bloco e boot na home region. Abra a base da mesma conta e selecione Inventário no menu. A tela tem filtros, busca, paginação, detalhes e operações de acesso; distingue itens do índice Search e detalhes confirmados pelas APIs dos serviços. O exemplo tem oito recursos fictícios. Consulte [PHASE4](docs/PHASE4.md) para cobertura e reprodução. Bancos/CDB/PDB estão no bloco 4B abaixo; a pendência financeira CSV permanece registrada.

**Fase 4B — bancos, CDBs e PDBs:** `scripts/OCI-Databases.ps1 -Scope Tenancy` coleta metadados e vínculos pelo plano de controle, sem SQL nos bancos Oracle. A tela Bancos e CDB/PDB distingue classificação confirmada/desconhecida, estado OCI/modo de abertura e itens do índice/listagem com detalhe não corroborado. O exemplo traz dez registros fictícios. Veja [DATABASES](docs/DATABASES.md) para reprodução, fontes e limites. A fonte financeira CSV continua pendente e não é misturada com os inventários.

**Fase 4C — cobertura regional:** `scripts/OCI-RegionalSync.ps1 -Scope Tenancy -BatchSize 2` amplia as regiões sem perder snapshots anteriores. Use RefreshExisting para renovar as já coletadas. A matriz registra dados, consulta vazia, falha, acesso negado e snapshots retidos, com datas por região. Veja [REGIONAL](docs/REGIONAL.md) para retomada e exemplo fictício sem OCI.

Após preparar e autenticar a conta autorizada, `scripts/OCI-Sync.ps1 -Scope Tenancy` consulta um dia UTC (padrão: hoje menos dois dias). Use `-Day` para escolher outro dia passado. Repetir a coleta do mesmo dia não acumula revisões. Para abrir a base real, encerre a demo e use `scripts/Start.ps1 -Store .\data\oci-lab\store`. `scripts/OCI-Status.ps1` informa cobertura e falhas; `-Compartments` lista os compartimentos retornados pelo IAM.

Siga [REPLICATION](docs/REPLICATION.md): clone o código, registre a revisão usada, recrie as dependências e valide primeiro o exemplo fictício. Para repetir exatamente uma entrega, selecione o commit completo registrado ou a referência de versão publicada. **Código, dados locais e credenciais são tratados separadamente.**

Para usar uma base CSV já importada, encerre a instância demo e inicie com `scripts/Start.ps1 -Store .\data\client\store`. A importação CSV continua por `Import-Costs.ps1`, com inspeção e classificação explícitas. O teste real da fase 3 foi feito pelo SDK/Cost Analysis; nenhum CSV real de cliente foi validado. Não exponha a API local na rede: esta versão não tem autenticação de aplicação.

## Backups e políticas

`scripts/OCI-Backups.ps1 -Scope Tenancy -BatchSize 2` atualiza o inventário de bancos e consulta configuração/histórico, somente leitura. A tela **Backups e proteção** separa flag automática, último registro, último ACTIVE e referência herdada do CDB. Mantém estados do inventário e datas por região; não presume RPO nem comprova restauração. Veja [BACKUPS](docs/BACKUPS.md) para limites e reprodução. A pendência financeira CSV permanece independente.

## Fase 5 — créditos, contratos e projeções

`scripts/OCI-Finance.ps1 -Scope Tenancy` atualiza o catálogo financeiro da conta vinculada. A tela **Créditos e projeções** mostra assinaturas, linhas, moeda e valores reportados; as simulações usam apenas exemplos fictícios, conforme a opção do responsável. Veja [PHASE5](docs/PHASE5.md) para fontes, fórmulas, configuração local e reprodução.

## Limites e transparência

Após a coleta, `scripts/Review-Backups.ps1` gera um relatório privado para revisão, com bancos AVAILABLE, STOPPED e encerrados separados. O comando usa somente o snapshot local e mantém informações desconhecidas explícitas. Veja [revisão de proteção](docs/BACKUP-REVIEW.md).

- Perfis separados: `oci-proprietary-v1` para CSV manual (8 casas), `oci-proprietary-v2` opcional para variantes conhecidas de CSV (até 18 casas) e `oci-usage-api-v1` para snapshots da API (até 18 casas). FOCUS e correções marcadas em CSV são recusados. Bases existentes não são convertidas automaticamente.
- O coletor consulta custos da tenancy inteira, com escopo explicitamente autorizado. Não altera IAM ou recursos. O acesso ao bucket de relatórios CSV é verificado separadamente e pode estar indisponível mesmo quando Cost Analysis funciona.
- Uma origem/tenancy/tipo por base; moedas isoladas. Nenhuma projeção ou conversão cambial.
- Dados fictícios, observados e parciais têm identificação própria. Completude não é presumida. Sem registros, custo é nulo; falha de leitura produz erro, nunca consumo zero.
- No CSV, somente `cost/myCost` é agregado. Na API, somente `computedAmount`, query COST. Não somamos overage, attributedCost ou projeções novamente.
- Limites de ingestão: 32 MiB descompactados/100.000 registros por arquivo, um escritor por vez, armazenamento local.
- CSVs, Parquets, bases, dados reais, credenciais, logs e processos locais ficam fora do Git.

## Documentação e participação

[Arquitetura](docs/ARCHITECTURE.md) · [Dados](docs/DATA.md) · [API/dashboard](docs/PHASE2.md) · [Reprodução](docs/REPLICATION.md) · [Validação da ingestão](docs/PHASE1-VALIDATION.md) · [Versões](docs/DIAGNOSTICO.md) · [Git/GitHub](docs/GITHUB.md) · [Soluções de problemas](docs/TROUBLESHOOTING.md) · [Mudanças](CHANGELOG.md)

Git registra o histórico; GitHub hospeda o repositório; GitHub Actions executa testes e publicação. O responsável pelo projeto define os requisitos de infraestrutura/cloud, valida a interpretação dos custos e acompanha decisões técnicas; a implementação é assistida por IA. A conexão foi testada em laboratório autorizado, com dados reais apenas locais. Não há economia financeira medida nem validação em cliente nesta entrega. Os módulos entregues e os blocos pendentes estão identificados no roteiro de evolução.

Código original sob [MIT](LICENSE). Dados reais de clientes não fazem parte do portfólio.
