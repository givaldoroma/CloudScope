# Validar CSV real antes de replicar

## O que este teste comprova

`OCI-TestReports` confirma acesso por listagem e download de amostra. `OCI-ValidateCsv` baixa arquivos completos e verifica todas as linhas dos arquivos selecionados. Nenhum deles comprova, sozinho, completude da tenancy, equivalência com fatura ou equivalência com Cost Analysis.

O laboratório confirmou acesso e reconhecimento de cabeçalho. Na auditoria dos arquivos completos, o perfil inicial encontrou variantes de capitalização e precisão superiores às do exemplo. O perfil opcional `oci-proprietary-v2` trata as variantes conhecidas e preserva até 18 casas. A validação real também identificou moedas ausentes e linhas de correção; esses arquivos foram recusados pela importação financeira e preservados integralmente para auditoria. Não estão aprovados para uso financeiro no cliente.

## Executar no Windows PowerShell 5.1 ou 7

Na pasta clonada do CloudScope, com os ambientes já preparados:

1. Autentique a identidade autorizada com `scripts/OCI-Login.ps1`. Conclua login/MFA. Não copie a sessão do laboratório para o cliente.
2. Confirme autorização para consultar a tenancy inteira e execute o comando abaixo, escolhendo o perfil e a pasta próprios da conta.
3. Abra o relatório privado indicado. `passed` exige a conferência das linhas, dos totais e da reimportação dos arquivos aprovados. `blocked` significa que a auditoria foi concluída, mas há impedimentos; não remova campos/linhas para forçar a importação.

```powershell
.\scripts\OCI-ValidateCsv.ps1 -Scope Tenancy -Profile CLOUDSCOPE_CLIENT -Store .\data\client\store -MaxFiles 2
```

No laboratório, o perfil padrão é CLOUDSCOPE_LAB e a pasta padrão é data/oci-lab/store. Se a base indicada já existir, o comando confere a conta do perfil antes de qualquer chamada à OCI. Uma base CSV existente fornece seu tenant_id para essa comparação; uma base Cost Analysis fornece account_hash. Na primeira execução sem base, a confirmação da identidade e do escopo pelo operador continua necessária.

## Coleta e limites

O SDK consulta o namespace `bling`, bucket com o OCID da conta, na home region. A listagem tem limite de vinte páginas de mil objetos. O comando seleciona de um a quatro arquivos mais recentes pela data de criação do objeto; isso não presume que os intervalos de uso sejam recentes. Não há seleção silenciosa de um arquivo mais antigo quando o arquivo escolhido é grande ou inválido.

Cada download tem limite de 8 MiB comprimidos e deve coincidir em tamanho e MD5 com a listagem. SHA-256 é registrado no descritor, publicado somente ao concluir todos os downloads. Antes da auditoria, os caminhos e hashes comprimidos são conferidos novamente. Cada CSV aceita até 32 MiB descompactados e 100.000 registros; a leitura completa do GZIP verifica também sua integridade. Uma captura interrompida não é auditável como captura concluída.

Credenciais permanecem no coletor. Captura, auditoria e bases de teste ficam em data/ ou fora do repositório, nunca em frontend/public. O console apresenta status, contagens e caminho da evidência, sem valores, nomes de objetos ou identificadores de conta. Não use essas evidências em capturas públicas ou no GitHub.

## Perfil CSV v2

O perfil v1 e o exemplo fictício mantêm a escala de oito casas. V2 deve ser escolhido explicitamente na importação manual e usa DECIMAL(38,18). Bases de perfis diferentes não são misturadas ou convertidas automaticamente. O frontend já preserva até 18 casas e recebe a escala no metadado da base.

Somente estas variantes adicionais são mapeadas em memória:

| Cabeçalho observado | Nome canônico |
| --- | --- |
| lineItem/tenantId | lineItem/TenantId |
| lineItem/backreferenceNo | lineItem/backReferenceNo |

Outras diferenças de nomes não são presumidas. Colunas duplicadas, inclusive uma variante junto do nome canônico, são recusadas. O CSV original permanece intacto. Não se aceitam notação científica, custo ausente, moeda ausente, excesso de precisão ou escala com arredondamento. Os demais campos e intervalos continuam sujeitos às regras de DATA.md.

Para um arquivo completo aprovado, a importação manual é:

```powershell
.\scripts\Import-Costs.ps1 -File 'C:\caminho\autorizado\relatorio.csv.gz' -SourceId 'origem-estavel-do-cliente' -Kind partial -Profile oci-proprietary-v2 -Store .\data\client-csv\store
```

O importador continua recusando o arquivo inteiro quando houver moeda ausente ou correções/backreferences. Não troque o indicador de correção, não preencha uma moeda por suposição e não corte linhas para contornar a recusa.

## Conferências e evidência privada

Cada arquivo gera um Parquet de auditoria, que preserva todas as linhas, inclusive rejeitadas, seus campos de origem, códigos de problema e referências. Esse Parquet não tem manifesto financeiro e não é conectado ao painel.

As conferências independentes são:

- Identidade da conta, campos obrigatórios, referências repetidas, períodos UTC, moeda, formato monetário e indicadores de correção.
- Soma de cost/myCost com Decimal e uma segunda soma em unidades inteiras de 10^-18, sem float. Moedas ficam separadas e moeda ausente tem grupo explícito próprio.
- Releitura de cada linha/campo do Parquet e comparação exata de contagens e somas por grupo.
- Localização das backreferences nos arquivos selecionados, referências com mais de uma correção e ciclos, sem aplicar uma regra financeira presumida.
- Para arquivo bloqueado: confirmação de que o importador o recusa sem publicar manifesto. Para arquivo aprovado: confronto da base financeira com a auditoria e reimportação idempotente, em base de teste própria por arquivo.

O relatório não soma arquivos como uma base consolidada. Intervalos podem se sobrepor, dados podem chegar atrasados e correções podem referenciar outros arquivos. Mesmo somas literais exatas não confirmam o total financeiro correto de um conjunto com ajustes.

Os arquivos ficam em `<pasta da conta>/csv-validation/captures/<id>/`. O relatório principal é `validation/validation.local.json`; cada `file-XX/` contém o JSON e Parquet detalhados e, somente quando aprovado, a base financeira de teste. O backend retorna código 2 para `blocked`; o script encerra com resultado diferente de zero nesse caso esperado.

## O que depende da fonte

Antes de liberar arquivos bloqueados, o responsável pelo faturamento ou suporte Oracle deve confirmar como obter moeda válida para as linhas incompletas e a regra financeira de correções, especialmente quando mais de uma linha referencia a mesma origem. Não aplique automaticamente "somar todas" ou "ficar com a última". Referência encontrada não prova a semântica de substituição ou estorno.

Compare períodos da mesma fonte e registre a cobertura. Um relatório histórico não pode validar os totais de uma consulta Cost Analysis de outro período. Se só houver arquivos antigos no endpoint documentado, solicite à Oracle a confirmação da geração/disponibilidade para o tipo de conta. Nenhum script faz alteração de faturamento, IAM ou recursos na OCI.

Fonte: [esquema e correções dos relatórios OCI](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costusagereportsoverview.htm).
