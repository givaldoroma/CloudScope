# Registro de mudanças

## Em desenvolvimento — Fase 3.1: preparação OCI

- Diagnóstico local de perfis sem abrir chaves/tokens ou imprimir identificadores de credenciais.
- Login temporário pelo navegador em configuração separada fora do repositório, preservando o DEFAULT e copiando backup da configuração própria antes de reutilizá-la.
- Roteiro de laboratório, separação autenticação/IAM, fontes de custos e matriz inicial de consulta documentados.
- Sem SDK instalado no Python 3.14 da aplicação e sem coleta real concluída nesta etapa; integração permanece em andamento.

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
