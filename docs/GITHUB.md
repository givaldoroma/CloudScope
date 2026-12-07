# GitHub e portfólio

## Configuração inicial

O GitHub CLI já está autenticado. Não é preciso repetir login. Se a autenticação expirar, usar `gh auth login` no PowerShell e concluir o fluxo no navegador; nunca enviar tokens ao chat.

Configuração confirmada pelo responsável em 03/12/2026:

1. Nome: Givaldo Neto. O endereço escolhido foi configurado apenas neste repositório. Trata-se de Gmail, não noreply; o endereço de autoria fica visível no histórico público.
2. Destino: `givaldoroma/CloudScope`, com publicação pública autorizada. O commit inicial remoto foi preservado.
3. Arquivos da base documental revisados e verificações locais aprovadas antes do envio.

O remoto `origin` está conectado por HTTPS e a branch de trabalho é `main`. Para usar um endereço noreply em commits futuros, copiar o endereço exato de [Settings → Emails](https://github.com/settings/emails) e alterar a configuração local; isso não remove o endereço de commits anteriores. A licença inicial escolhida é MIT, permissiva e apropriada para compartilhar código original de portfólio.

## Rotina após concluir a configuração

Executar no PowerShell, na pasta CloudScope. `git status` mostra alterações; `git diff` permite ler o conteúdo antes de adicioná-lo ao histórico.

```powershell
.\scripts\Verify.ps1
git status --short
git diff
```

Depois da revisão, adicionar arquivos explícitos. Exemplo para uma alteração somente no README, quando já houver branch e remoto configurados:

```powershell
git add -- README.md
git diff --cached
git commit -m "docs: atualiza instruções de uso"
git push
```

Resultado esperado: um novo commit contendo só a alteração revisada e o envio para a branch remota configurada. Nunca usar `git add .` sem revisar todos os arquivos. `.gitignore` reduz inclusões acidentais, mas não substitui a revisão do conteúdo.

## Branch e pull request: exemplo futuro

Uma branch é uma linha de trabalho separada. Um pull request apresenta a mudança para revisão antes de integrá-la. Após o primeiro envio, um exemplo simples será corrigir a documentação em uma branch:

```powershell
git switch -c codex/ajuste-readme
```

Após editar e verificar o README, usar os comandos de revisão e commit acima, substituindo o primeiro push por:

```powershell
git push -u origin codex/ajuste-readme
gh pr create --title "docs: melhora o README" --body "Atualiza as instruções do README. Verificação local: scripts/Verify.ps1."
```

Resultado esperado: branch enviada e link do pedido de revisão. Só executar quando existir uma alteração real. Não há branch de exemplo ou PR criado nesta fase.

## Conferência no site e apresentação

Após o envio, abrir a aba Code para os arquivos e o histórico de commits; Actions para as verificações; Pull requests para revisões. O workflow verifica arquivos, scripts, ingestão/snapshots, API, cálculos do frontend, TypeScript, builds e início/encerramento em Windows/Linux, incluindo PowerShell 5.1. O coletor tem jobs Python 3.13 com respostas fictícias, sem credenciais. Executa em pull requests e envios para main. A demonstração no Pages só publica após sucesso da main e usa exclusivamente dados fictícios.

A fase 1 usou a branch `codex/phase-1-ingestion` e o pull request #1. A fase 2 usa `codex/phase-2-dashboard` e o pull request #2. O roteiro REPLICATION ensina a registrar e selecionar o commit exato para repetir um teste com cliente; as referências v0.1.0 e v0.2.0 identificam as entregas.

Em About, adicionar uma descrição como “Análise de custos, inventário e governança OCI com Python e React” e tópicos `oci`, `finops`, `python`, `react`, `duckdb`. Quando a demonstração existir, adicionar seu endereço. No perfil, usar Customize your pins para destacar o projeto. Não apresentar recursos planejados como concluídos.

A publicação futura no GitHub Pages conterá apenas interface e dados fictícios. Pages hospeda arquivos estáticos, sem executar FastAPI. O README manterá instruções separadas para a aplicação completa local. A publicação terá workflow próprio quando o painel estiver pronto; não há site publicado agora.
