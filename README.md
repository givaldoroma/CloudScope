# CloudScope

Projeto de análise de custos, inventário e governança da Oracle Cloud Infrastructure (OCI), desenvolvido também como portfólio profissional.

O objetivo inicial é transformar relatórios de custos em informações que possam ser filtradas e conferidas com a fonte. A primeira aplicação funcionará localmente, com dados inteiramente fictícios e sem credenciais OCI.

## Estado da entrega

**Implementado:** base documental, exclusões de arquivos privados, scripts de diagnóstico e verificação e definição da automação inicial.

**Testado:** consulte [diagnóstico da fase 0](docs/DIAGNOSTICO.md). As verificações locais não representam execução no GitHub Actions.

**Versionamento:** autoria configurada como Givaldo Neto e repositório conectado a [givaldoroma/CloudScope](https://github.com/givaldoroma/CloudScope), preservando o commit inicial existente. A base da fase 0 é a entrega desta publicação; a situação das verificações hospedadas aparece na aba Actions.

**Fase 0:** ambiente diagnosticado, documentação e scripts verificados e publicação autorizada. A autenticação GitHub já inclui a permissão `workflow`; acompanhe os envios e resultados na aba Actions.

**Planejado:** geração dos exemplos, importador, API, dashboard e demonstração pública. Ainda não há aplicação para iniciar, screenshot de dashboard ou link de demonstração.

## Como verificar esta entrega

No PowerShell, execute os blocos abaixo. Não é necessário instalar dependências nesta fase.

1. Entre na pasta do projeto:

```powershell
Set-Location 'C:\Users\Givaldo\Documents\ChatGPT\CloudScope'
```

Resultado esperado: os próximos comandos serão executados na pasta CloudScope.

2. Execute o diagnóstico, que informa versões e pré-requisitos sem instalar ferramentas:

```powershell
.\scripts\Diagnose.ps1
```

Resultado esperado: versões das ferramentas, situação da identidade Git e avisos sobre pendências. Nenhum token, chave ou conteúdo de credencial é exibido.

3. Verifique os arquivos e as exclusões de dados privados:

```powershell
.\scripts\Verify.ps1
```

Resultado esperado: `Verificações da fase 0 concluídas.` Falhas encerram o script com erro.

## Git e GitHub

Git registra o histórico do projeto no computador. GitHub hospeda o repositório e oferece ferramentas de colaboração. GitHub Actions executa verificações e, futuramente, a publicação automática.

Veja o [guia Git/GitHub](docs/GITHUB.md), que separa a configuração inicial do ciclo cotidiano. Não cole tokens ou chaves privadas no chat.

## Arquitetura prevista

CSV ou CSV.GZ → validação → Parquet → consultas DuckDB → API FastAPI → painel React/TypeScript.

Parquet é um formato de arquivo adequado à análise de colunas. DuckDB é o mecanismo que consultará esses arquivos. A demonstração no GitHub Pages será estática, com dados fictícios, e funcionará sem a API Python.

## Documentação

- [Fases e critérios de conclusão](docs/ROADMAP.md)
- [Arquitetura e decisões](docs/ARCHITECTURE.md)
- [Origem e regras dos dados](docs/DATA.md)
- [Ambiente e versões observadas](docs/DIAGNOSTICO.md)
- [Git, publicação e portfólio](docs/GITHUB.md)
- [Problemas conhecidos](docs/TROUBLESHOOTING.md)
- [Registro das mudanças](CHANGELOG.md)

## Participação e resultados

O responsável pelo projeto define os requisitos de infraestrutura e cloud, valida a interpretação dos custos e acompanha as decisões técnicas. A implementação é assistida por IA e deve ser revisada e verificada a cada fase. Não há resultados de economia medidos nesta entrega.

## Licença

O código original deste projeto usa a [licença MIT](LICENSE). Dependências futuras terão suas próprias licenças. Dados reais de clientes ou organizações não fazem parte do portfólio.
