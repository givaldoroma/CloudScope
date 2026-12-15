# Arquitetura e decisões

## Consolidação regional — fase 4C

Folhas regionais usam os contratos e importadores existentes, com limites por captura preservados. Um catálogo por módulo une apenas Parquets de folhas compatíveis e reconciliadas; o manifesto consolidado é trocado atomicamente. Snapshots legados são divididos ou copiados sem apagar os arquivos antigos. Datas dos registros vêm da folha regional, enquanto a publicação do conjunto tem horário próprio.

O executor fica no ambiente do coletor e chama o CLI da aplicação por argumentos estruturados, sem shell, para validar/publicar. O plano, os checkpoints e a evidência de cobertura ficam na pasta privada da conta. Uma falha regional não apaga outras folhas, e falha de autenticação interrompe as próximas consultas. Os endpoints e filtros distinguem ausência de snapshot de consulta concluída vazia. O exemplo regional é gerado de constantes internas, sem OCI.

## Bancos e vínculos — fase 4B

Um coletor próprio consulta Database, PluggableDatabase, AutonomousDatabase e AutonomousContainerDatabase. Search é cruzado com ListPluggableDatabases e os identificadores são deduplicados. GetDatabase fornece is_cdb; ausência não vira false. Versão do Database Home e patch permanecem campos separados. O modo de abertura retornado pela API não é confundido com lifecycle_state nem com verificação SQL interna.

O perfil `oci-databases-v1` usa a pasta databases irmã das demais bases da conta, com Parquet/manifesto/última tentativa próprios. O importador valida provas Get/List/Search, campos e vínculos permitidos e todos os valores relidos antes da publicação. Descoberta incompleta não substitui um snapshot válido. A rota `/api/databases` usa apenas DuckDB local; não abre conexões Oracle. O fixture público de dez registros é gerado de constantes internas. Veja DATABASES.md.

## Inventário regional — fase 4A

O coletor separado usa SearchResources para localizar instâncias, volumes de bloco e boot nas regiões selecionadas e GetInstance/GetVolume/GetBootVolume para confirmar metadados permitidos. Não serializa respostas completas, tags ou dados de inicialização. O índice é eventualmente consistente e limitado pela identidade; o produto não presume completude. Detalhe não confirmado mantém o item do índice com origem explícita e capacidade ausente.

Capturas JSON com hash são publicadas em `data/<conta>/inventory/captures/`. A aplicação confere escopo, colunas, contagens, provas de chamadas e SHA-256, compara todos os campos relidos do Parquet e troca atomicamente um manifesto próprio de inventário. Snapshots anteriores permanecem imutáveis, mas não são somados. Timestamps de recurso são preservados como texto com fuso validado; capacidades são metadados, sem cálculos monetários.

O inventário fica separado da base financeira, com vínculo de conta conferido antes da coleta e da exibição conjunta. Falha de Search preserva o snapshot ativo e registra a última tentativa; falhas de Get ficam no próprio recurso. A rota `/api/inventory` é somente leitura local e a tela usa filtros/paginação independentes dos custos. O fixture público tem oito recursos gerados de constantes internas, sem leitura de inventário real. Veja PHASE4.md.

## Implementado na fase 1

Windows/PowerShell nativos, Python 3.14 e uma biblioteca: DuckDB 2.0.1. CSV, gzip, validação, decimais, hashes, JSON e testes usam a biblioteca padrão Python. Não há Pandas, PyArrow, Docker, WSL, Redis ou Kubernetes.

Fluxo: CSV/CSV.GZ → inspeção de cabeçalho → validação de todas as linhas → deduplicação → Parquet temporário → reconciliação DuckDB → arquivo imutável → manifesto publicado atomicamente.

A entrada CLI está em `backend/cloudscope_cli.py`; gerador, inspeção e ingestão ficam no pacote `backend/cloudscope/`. Os scripts PowerShell chamam diretamente o Python da `.venv`, sem depender da ativação do ambiente.

## Parquet e DuckDB

Parquet armazena os fatos normalizados. DuckDB abre uma conexão em memória por operação e consulta uma lista explícita de arquivos ativos do manifesto. Não usamos curingas sobre a pasta, pois um arquivo órfão de uma tentativa incompleta não deve entrar nos totais.

Não há arquivo de banco DuckDB persistente: isso evita manter duas cópias dos fatos sincronizadas. Tabelas persistentes poderão ser consideradas para metadados transacionais ou agregações caras, quando houver necessidade demonstrada. Uma tabela temporária em memória apenas prepara a escrita do Parquet validado.

Datas são armazenadas como TIMESTAMPTZ e normalizadas para UTC; para produzir o resumo, a conversão a UTC acontece no DuckDB antes de levar o resultado ao Python. Isso evita depender de uma base IANA adicional no Windows para o fuso local. Valores monetários usam DECIMAL(28,8), sem conversão cambial.

## Coordenação de consultas e atualizações

Uma base local aceita uma origem, tenancy e tipo. Um bloqueio `.write.lock`, criado com exclusividade pelo sistema de arquivos, permite um escritor por vez, inclusive entre processos CLI. Um segundo escritor recebe um erro claro. Não é um protocolo para armazenamento em rede ou múltiplas máquinas.

O escritor só publica o novo manifesto depois de validar e reconciliar os Parquets novos. O arquivo `manifest.json` é trocado com `os.replace` no mesmo volume. Cada consulta lê uma fotografia do manifesto uma vez, fecha esse arquivo e usa somente os Parquets imutáveis referenciados. O escritor não modifica nem exclui arquivos já ativos, permitindo a leitura da fotografia anterior.

Se a publicação falhar, o manifesto anterior permanece válido. Arquivos não referenciados podem ficar órfãos; são ignorados e não somados. Não há limpeza automática de arquivos órfãos. O teste de falha verifica que uma nova tentativa publica a parcela apenas uma vez. Falhas abruptas podem deixar o bloqueio; a recuperação exige verificar antes que nenhum escritor esteja ativo.

O SHA-256 do CSV descompactado garante reimportação idêntica sem duplicação. A chave por tenancy/referência protege arquivos sobrepostos. Uma referência divergente ou correção marcada recusa todo o lote. A ampliação de correções depende da semântica da fonte real, documentada em DATA.

## Reprodução e versionamento

Código, scripts, dependência fixada e testes são distribuídos pelo Git. Bases, dados reais, logs e credenciais ficam ignorados. Uma reprodução registra o hash do commit e as versões, recria a `.venv` e gera o exemplo localmente. Consulte REPLICATION.

GitHub Actions usa Python 3.14.2 para aplicação, testes de ingestão/snapshots/API e builds do frontend; o coletor SDK tem ambiente separado Python 3.13.17. Windows e Linux são verificados; o terminal nativo Windows PowerShell 5.1 também é exercitado. Nenhum job usa credenciais OCI ou uma conta real.

## Evolução prevista

React/TypeScript já consome FastAPI na fase 2, com filtros, indicadores, gráficos, tabela, detalhes e exportação. Veja PHASE2 para o contrato. O frontend compilado é servido pela própria API, sem um segundo servidor Node na execução normal. Uvicorn usa processo único e loopback. Os scripts Start/Stop registram a instância e conferem a criação do processo antes de encerrar.

A demonstração no Pages usa um build separado, com snapshot exclusivamente fictício criado do zero. Não depende da API, não recebe caminhos de base real e faz filtros/somas em oito casas decimais com BigInt. A publicação só ocorre após aprovação das verificações da main, usando exatamente o commit aprovado. A API usa parâmetros SQL e uma fotografia do manifesto por resposta. A tabela é paginada; a exportação de todas as páginas recusa mudança de fotografia durante a operação.

A fase 3 usa a OCI CLI para configuração/diagnóstico e o SDK Python para coleta, somente leitura. Veja OCI-ONBOARDING para autenticação, escopo e comandos. O SDK não foi instalado na aplicação Python 3.14: `.venv-oci` usa Python 3.13 compatível e escreve capturas JSON privadas. A aplicação valida e normaliza essas capturas para Parquet e consulta os mesmos arquivos locais, sem manter chaves ou tokens no processo frontend.

O perfil `oci-usage-api-v1` usa JSON bruto da resposta em fluxo do SDK, Decimal e Parquet DECIMAL(38,18). Uma segunda consulta por serviço reconcilia exatamente cada moeda. Há uma revisão ativa por dia; entradas antigas do manifesto ficam inativas e seus arquivos imutáveis permanecem disponíveis para auditoria. O publicador só enxerga os caminhos ativos, nunca curingas. A coleta repetida com fatos iguais não muda o manifesto financeiro.

Os perfis CSV e API ficam em bases separadas. A API Cost Analysis retorna agrupamentos diários, não linhas individuais de recurso. resourceId fica nulo; nomes de compartimentos vêm do IAM no momento da coleta. A interface suporta até 18 casas com BigInt e identifica dados parciais e agregados. A demonstração pública continua sendo gerada somente do exemplo fictício de oito casas. Capturas e destino de snapshots reais são recusados nos diretórios públicos do repositório.

Autenticação (quem entra) e IAM (o que essa identidade pode consultar) são tratados separadamente. Perfis são inspecionados sem exibir valores de credenciais. Credenciais ficam fora do repositório e somente no coletor. A descoberta identifica regiões inscritas, compartimentos IAM acessíveis e operações/endpoints efetivos; isso não comprova inventário ou permissões de todos os serviços. Falhas de relatórios CSV são registradas separadamente do acesso à API Cost Analysis.

## Proteção de bancos

`backup-review` percorre um snapshot local consistente, produz fatos por entidade e separa estados do inventário. A exportação JSON privada mantém datas e lacunas, não consulta a OCI, recusa mudança de versão durante a leitura e não substitui catálogos ou arquivos de outra conta. O script `Review-Backups.ps1` usa somente o ambiente da aplicação.

O coletor `backup_reader` recebe alvos do inventário validado da mesma conta/região. O contrato `oci-backups-v1` usa campos permitidos e histórico limitado, validado integralmente antes do Parquet. O catálogo `oci-backups-regional-v1` reutiliza a publicação regional, independente de custos. `/api/backups` expõe somente GET e carrega histórico no detalhe; o frontend mantém configuração, execução e evidência de restauração separadas. Consulte [BACKUPS](BACKUPS.md).

## Catálogo financeiro e cenários

`finance_reader` usa somente GET no OneSubscription e lê valores brutos com Decimal antes de selecionar os campos permitidos. `oci-finance-v1` mantém catálogo próprio, ligado à conta e separado dos custos. `/api/finance` consulta o Parquet; `/api/finance/project` aceita somente modelos fictícios versionados. O motor diário Decimal possui referência idêntica em BigInt para a demonstração estática. Dados observados não são alterados ou enviados à simulação. Veja [PHASE5](PHASE5.md).
