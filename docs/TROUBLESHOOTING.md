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
