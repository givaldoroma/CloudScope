# Arquitetura e decisões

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

GitHub Actions usa Python 3.14.2 e executa Setup, Test e Demo duas vezes em Windows e Linux. Não depende de segredos ou credenciais OCI. O frontend ainda não existe: suas verificações/build serão adicionados na fase 2.

## Evolução prevista

React/TypeScript já consome FastAPI na fase 2, com filtros, indicadores, gráficos, tabela, detalhes e exportação. Veja PHASE2 para o contrato. O frontend compilado é servido pela própria API, sem um segundo servidor Node na execução normal. Uvicorn usa processo único e loopback. Os scripts Start/Stop registram a instância e conferem a criação do processo antes de encerrar.

A demonstração no Pages usa um build separado, com snapshot exclusivamente fictício criado do zero. Não depende da API, não recebe caminhos de base real e faz filtros/somas em oito casas decimais com BigInt. A publicação só ocorre após aprovação das verificações da main, usando exatamente o commit aprovado. A API usa parâmetros SQL e uma fotografia do manifesto por resposta. A tabela é paginada; a exportação de todas as páginas recusa mudança de fotografia durante a operação.

A integração real usará OCI CLI para configuração/diagnóstico e SDK Python para coleta, somente leitura.

Autenticação (quem entra) e IAM (o que essa identidade pode consultar) serão tratados separadamente. Antes de configurar, verificar perfis existentes sem expor valores sensíveis. Credenciais ficam fora do repositório e somente no backend/coletor. Cada módulo documentará fonte/API, políticas, regiões, compartimentos, cobertura e falhas; sem acesso não significa ausência de recursos.
