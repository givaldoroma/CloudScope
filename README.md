# CloudScope

Análise de custos, inventário e governança da Oracle Cloud Infrastructure (OCI). Portfólio desenvolvido em fases, com conhecimento de infraestrutura/cloud e implementação assistida por IA.

## Estado real da entrega

**Fase 0 concluída:** ambiente diagnosticado, Git/GitHub configurados, documentação e exclusões de arquivos privados.

**Fase 1 implementada e testada localmente:** geração de dados fictícios reproduzíveis, inspeção de CSV/CSV.GZ, validação de um perfil restrito do formato proprietário OCI, conversão para Parquet e consulta de totais com DuckDB. Reimportar o mesmo conteúdo não duplica consumo. Valores são reconciliados por moeda e preservados como decimais.

O exemplo contém **84 registros e USD 1.333,50**, de 05 a 11/01/2026. São apenas os intervalos presentes no arquivo; não representa cobertura horária completa. As execuções hospedadas ficam em [GitHub Actions](https://github.com/givaldoroma/CloudScope/actions).

**Planejado:** API FastAPI e dashboard React/TypeScript (fase 2), coleta OCI (fase 3) e demais módulos. Não há dashboard, servidor ou site no GitHub Pages nesta entrega.

## Executar o teste local no PowerShell

Pré-requisitos: Git, PowerShell e Python **3.14 de 64 bits** com launcher `py` (referência testada: 3.14.2). A primeira preparação precisa de internet para instalar somente **DuckDB 2.0.1**, fixado em `requirements.txt`. Não precisa de Node.js, credenciais nem acesso OCI nesta fase. Não execute como administrador.

Na pasta do projeto, execute um passo por vez. Neste computador:

1. **Preparar** — cria/reutiliza a `.venv`, um ambiente Python isolado:

```powershell
Set-Location 'C:\Users\Givaldo\Documents\ChatGPT\CloudScope'
.\scripts\Setup.ps1
```

Resultado esperado: `DuckDB: 2.0.1` e `Ambiente da fase 1 preparado`. Não precisa ativar a `.venv` nem editar arquivos.

2. **Executar a demonstração** — gera CSV/CSV.GZ fictícios, inspeciona, importa ambos e consulta os resultados:

```powershell
.\scripts\Demo.ps1
```

Resultado esperado no resumo: `rows: 84`, `totals: {"USD": "1333.50000000"}` e `kind: "synthetic"`. O segundo arquivo retorna `already_imported`. Repetir o script mantém 84 registros.

3. **Verificar** — confere arquivos, sintaxe dos scripts e testes de ingestão/cálculos:

```powershell
.\scripts\Test.ps1
```

Resultado esperado: testes com `OK` e `Verificações e testes da fase 1 concluídos`. Os testes usam diretórios temporários e não alteram a base da demonstração.

**Encerrar:** não há serviço em segundo plano. Todos os processos terminam ao concluir cada comando; nenhuma porta fica aberta.

## Repetir no ambiente do cliente

Siga o [roteiro de reprodução pelo Git](docs/REPLICATION.md), que começa em uma cópia limpa e ensina a registrar o commit exato do teste. Código, dados locais e credenciais têm ciclos separados. Primeiro reproduza o exemplo fictício; um CSV real depende de inspeção do relatório e das limitações do perfil suportado.

CSV/CSV.GZ, Parquet, bancos, exportações, credenciais e `data/` ficam fora do Git. Publicamos somente o gerador, código e testes.

## Formato e limites

- Suportado: **oci-proprietary-v1**, perfil restrito descrito em [DATA](docs/DATA.md). FOCUS é identificado e recusado. Relatórios reais ainda exigem validação específica.
- Apenas `cost/myCost` é agregado; custo atribuído de PDB e overage não são somados novamente.
- Uma origem, tenancy e tipo por base local. Moedas diferentes têm totais separados.
- Correções marcadas pela fonte e referências conflitantes recusam o arquivo inteiro; não se presume substituição ou soma.
- Sem dados retorna `no_data` e valores nulos. Não há completude presumida nem projeções.
- Limite: 32 MiB descompactados e 100.000 registros por arquivo; armazenamento local, um escritor por vez.

## Arquitetura

CSV/CSV.GZ → validação Python → Parquet imutável + manifesto → consultas DuckDB em memória.

O manifesto lista os arquivos ativos. DuckDB consulta Parquet diretamente: não existe uma segunda cópia persistente dos fatos em banco. A API e o painel usarão essa base na fase 2.

## Documentação

- [Reprodução em outro computador e teste com cliente](docs/REPLICATION.md)
- [Evidências da fase 1](docs/PHASE1-VALIDATION.md)
- [Roteiro das fases](docs/ROADMAP.md)
- [Arquitetura e decisões](docs/ARCHITECTURE.md)
- [Esquema, origem e significado dos dados](docs/DATA.md)
- [Ambiente e versões](docs/DIAGNOSTICO.md)
- [Git/GitHub e pull requests](docs/GITHUB.md)
- [Problemas conhecidos](docs/TROUBLESHOOTING.md)
- [Mudanças](CHANGELOG.md)

Git registra o histórico local; GitHub hospeda o repositório; GitHub Actions executa testes sem credenciais OCI no Windows e Linux. A futura demonstração no Pages será estática e independente da API Python.

O responsável pelo projeto define requisitos de infraestrutura/cloud, valida a interpretação dos custos e acompanha decisões técnicas. Não há economia financeira medida nem validação em cliente nesta entrega. Capturas do dashboard e link de demonstração serão adicionados quando existirem.

## Licença

Código original sob [MIT](LICENSE). Dados reais de clientes não fazem parte do portfólio.
