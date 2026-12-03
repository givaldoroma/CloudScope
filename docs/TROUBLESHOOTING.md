# Problemas conhecidos

## `python` abre a Microsoft Store ou informa que Python não existe

Neste computador o launcher encontra Python 3.14.2. Use `py -3.14 --version` no PowerShell para conferir. Não é necessário reinstalar Python nesta fase. Os scripts futuros deverão usar explicitamente o interpretador do ambiente virtual do projeto.

## Git: `missing config key GIT_CONFIG_KEY_0`

A sessão pode ter recebido variáveis temporárias incompletas. Os scripts usam um helper que detecta essa condição, contorna somente durante o comando e restaura o valor anterior. Uma nova janela do PowerShell pode não apresentar o problema. Não apague configurações globais ou arquivos de credenciais para resolver esse erro.

## Falta nome ou e-mail nos commits

Escolha o nome que deseja tornar público e, se preferir, o endereço noreply exibido em GitHub → Settings → Emails. A configuração será feita apenas neste repositório. Não use um e-mail corporativo automaticamente.

## Ainda não consigo abrir o dashboard

O dashboard é a entrega da fase 2. A fase 0 prepara ambiente, documentação e versionamento; não oferece aplicação executável nem demonstração publicada.

## Scripts bloqueados por política da organização

Não desative políticas corporativas. Registre a mensagem de erro sem incluir credenciais. A política observada no diagnóstico permitiu executar os scripts locais.

## Verificação no Linux não encontra `.gitignore`

Arquivos que começam com ponto são ocultos no Linux. Na primeira execução do Actions, `Get-Item` não os leu sem `-Force`, embora o caminho existisse. A leitura do tamanho dos arquivos agora usa `Get-Item -LiteralPath ... -Force`, mantendo a verificação dos documentos também no Linux.

## Push recusado por falta de permissão `workflow`

O GitHub CLI pode estar autenticado com acesso ao repositório, mas sem permissão para enviar `.github/workflows/checks.yml`. O commit local fica preservado e o envio é recusado. Renovar a autorização com `gh auth refresh --hostname github.com --scopes workflow` e concluir a confirmação no navegador. Depois, revisar o estado local e repetir somente o push; não criar outro commit idêntico nem remover a verificação para contornar a permissão. A primeira tentativa de envio desta base encontrou essa condição.

Nesta execução, o ambiente restrito também bloqueou a gravação da autorização na pasta de configuração do GitHub CLI. A autenticação foi concluída fora dessa restrição, com autorização do responsável. A permissão `workflow` foi confirmada pela API sem expor tokens. Um erro posterior ao login sobre `GIT_CONFIG_KEY_0` não desfez a autenticação; aplicar o helper de configuração Git descrito acima aos comandos seguintes.
