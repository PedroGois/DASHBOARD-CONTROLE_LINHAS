# Evolução do Controle de Linhas

## Contexto atual

O processamento está em Python e já executa bem a cópia local das planilhas, a consulta ao SIGO, a comparação e a geração dos dados do painel. O dashboard é um HTML estático que consome arquivos JSON/JS gerados em `dashboard/dados/`.

A origem da planilha de telefonia fica sincronizada localmente pelo OneDrive. Os scripts descobrem esse caminho a partir da posição da pasta do projeto, o que funciona na máquina atual, mas não é portável para outra máquina ou servidor.

## Objetivo da evolução

Construir uma aplicação web em JavaScript/Node.js que mantenha as regras de conciliação existentes, permita consulta e edição por usuários autorizados e use uma base de trabalho no SharePoint sem alterar diretamente a planilha original.

## Fluxo proposto

```text
Planilha ORIGINAL no SharePoint (somente referência/contingência)
                         ↓ leitura programada
Planilha de TRABALHO no SharePoint (leitura e escrita pelo app)
                         ↓
API Node.js  ← autenticação e autorização → usuários restritos
                         ↓
Banco de histórico/auditoria
                         ↓
Dashboard web e tela de edição
```

### Regra principal

O app nunca edita a planilha original. Ele lê a original para atualizar ou reconciliar a cópia de trabalho. Edições feitas no painel são gravadas na cópia de trabalho e também registradas no histórico. A promoção de mudanças para a planilha original pode começar manual e ser automatizada apenas após validação do processo.

## Prioridades para implementação

### 1. Fundamentos — antes de migrar a tela

- Substituir caminhos calculados do OneDrive por variáveis de ambiente, por exemplo `SHAREPOINT_SITE_ID`, `SHAREPOINT_DRIVE_ID`, `ARQUIVO_ORIGINAL_ID` e `ARQUIVO_TRABALHO_ID`.
- Criar uma credencial de aplicação no Microsoft Entra ID com menor privilégio possível e armazenar os segredos fora do código e do Git.
- Usar Microsoft Graph para ler e gravar os arquivos no SharePoint.
- Criar identificador imutável para cada linha de telefonia. Não usar nome, telefone ou posição da planilha como chave; preferir um ID de linha/ativo já existente ou criar uma coluna `ID_REGISTRO`.
- Definir quem pode visualizar, editar e aprovar alterações.

### 2. API e regras de negócio

- Extrair as regras de `src/comparar_telefonia_sigo.py` em funções testáveis e documentar suas entradas, saídas e exceções.
- Inicialmente, manter o Python como serviço/rotina de comparação e deixar Node.js responsável pela API e interface. Reescrever as regras em JavaScript somente depois de criar testes que comprovem o mesmo resultado.
- Expor endpoints para listar linhas, filtrar pendências, consultar detalhe, solicitar atualização, editar campos autorizados e consultar histórico.
- Validar os campos editáveis no servidor; o navegador não é a fonte de verdade.
- Controlar concorrência: ao salvar, comparar versão/data de atualização para impedir que uma edição sobrescreva outra silenciosamente.

### 3. Auditoria e operação

Para cada edição, registrar: `id_registro`, campo alterado, valor anterior, valor novo, usuário, data/hora, origem da alteração e motivo opcional. O histórico deve ficar fora da planilha; um banco simples já atende bem no início.

Adicionar também logs de execução, resultado da importação, quantidade de registros alterados, falhas e identificador da execução. Não guardar senha, token, CPF completo ou conteúdo integral de planilhas nos logs.

### 4. Interface

- Manter o dashboard atual como referência visual, mas consumir a API em vez de arquivos JSON estáticos.
- Incluir filtros, busca, detalhes da linha, edição apenas dos campos permitidos e histórico por linha.
- Mostrar claramente a origem e a data da última atualização.
- Separar perfis: visualizador, operador e administrador/aprovador.

## Alterações simples e de alto retorno no projeto atual

| Prioridade | Alteração | Benefício |
| --- | --- | --- |
| Alta | Configurar os caminhos de origem por `.env`, sem deduzir a pasta do OneDrive. | Execução reproduzível em outra máquina. |
| Alta | Criar testes com planilhas pequenas e anonimizadas para as regras de comparação. | Segurança ao migrar Python para JavaScript. |
| Alta | Tratar `dashboard/` como pasta comum, não como submódulo Git. | O projeto passa a conter efetivamente o código do painel. |
| Alta | Versionar apenas dados controlados e anonimizados usados em testes. | Evita mistura de código, dados pessoais e backups. |
| Média | Acrescentar `pyproject.toml` ou fixar versões no `requirements.txt`. | Instalações consistentes. |
| Média | Criar `data/amostras/` com planilhas fictícias e um comando de demonstração. | Onboarding fácil para o dev. |
| Média | Emitir resumo estruturado de cada execução em JSON. | Integração mais fácil com o app futuro. |

## Ajuste mapeado — alerta de competências entre Planos e Parcelamentos

### Diagnóstico

O alerta atual mostra:

```text
Competências somente em Planos: 2026-08
Competências somente em Parcelamentos: 2026-11
```

Não há evidência de ausência de dados. A base gerada contém Planos em `2026-08`, `2026-09` e `2026-10`, enquanto Parcelamentos contém `2026-09`, `2026-10` e `2026-11`. O deslocamento é sistemático de um mês.

A causa está em `src/gerar_dashboard.py`: a função `carregar_parcelamentos` grava a competência exibida com um mês a mais que o campo `PERIODO` da planilha. A função usada para isso se chama `avancar_competencia`; o próprio comentário do código informa que o fechamento de Parcelamentos é tratado no mês seguinte.

### Decisão necessária

Antes de alterar o código, confirmar com Financeiro/Telefonia qual regra é correta:

| Se a regra de negócio for… | Ajuste correto |
| --- | --- |
| A parcela de um período deve compor o fechamento do **mês seguinte**. | Manter o deslocamento; ajustar somente a validação para não sinalizar esse efeito esperado como falha. **Recomendado conforme o código atual.** |
| A parcela deve aparecer no **mesmo mês** informado em `PERIODO`. | Remover o deslocamento de um mês na geração dos Parcelamentos. Isso muda os totais por competência e precisa de validação financeira. |

### Implementação manual recomendada: manter o mês seguinte e corrigir o alerta

Arquivo: `src/gerar_dashboard.py`.

1. Localizar a função `validar_dados`.
2. Localizar estas linhas no início da função:

   ```python
   competencias_linhas = {str(item["competencia"]) for item in dados}
   competencias_parcelas = {str(item["competencia"]) for item in parcelamentos}
   somente_linhas = sorted(competencias_linhas - competencias_parcelas)
   somente_parcelas = sorted(competencias_parcelas - competencias_linhas)
   ```

3. Substituir pelo bloco abaixo. Ele compara Planos com o `PERIODO` original de Parcelamentos, preservando a competência deslocada que o dashboard exibe e calcula:

   ```python
   competencias_linhas = {str(item["competencia"]) for item in dados}
   competencias_parcelas_origem = {
       str(item.get("periodoOrigem") or item["competencia"])
       for item in parcelamentos
   }
   somente_linhas = sorted(competencias_linhas - competencias_parcelas_origem)
   somente_parcelas = sorted(competencias_parcelas_origem - competencias_linhas)
   ```

4. Não é necessário alterar as mensagens: elas usam `somente_linhas` e `somente_parcelas`, que já foram recalculadas pelo bloco novo. Se desejar, altere apenas o texto para explicitar “competência de origem”.
5. Gerar novamente o dashboard pelo menu, opção **1 — Atualizar dados e dashboard**.
6. Confirmar no arquivo `dashboard/dados/dados_dashboard.json` que `competencias_linhas` e os `periodoOrigem` de Parcelamentos têm o mesmo intervalo. O alerta de agosto/novembro não deve mais aparecer.

### Alternativa: exibir Parcelamentos no mesmo mês de origem

Arquivo: `src/gerar_dashboard.py`, função `carregar_parcelamentos`.

Localizar:

```python
"competencia": avancar_competencia(periodo_origem),
```

Trocar por:

```python
"competencia": periodo_origem,
```

Depois, gerar o dashboard e validar os valores de agosto, setembro e outubro com o responsável financeiro. Não aplicar esta alternativa apenas para “sumir com o alerta”: ela altera a competência financeira apresentada no painel.

### Critérios de aceite

- O alerta não aparece quando a única diferença é o deslocamento mensal esperado.
- As competências selecionáveis continuam mostrando o período financeiro definido pela regra aprovada.
- A comparação de custo mensal é feita somente quando há base equivalente para os dois componentes.
- Uma falta real de mês em Planos ou no `PERIODO` de origem de Parcelamentos continua sendo alertada.

## Estratégia para Git privado e dados

O repositório privado protege o acesso, mas não transforma dados pessoais em dados seguros: qualquer pessoa com acesso pode clonar todo o histórico, inclusive versões apagadas depois. Por isso, a opção recomendada é manter no Git apenas código, documentação e amostras anonimizadas.

Se houver necessidade real de versionar planilhas operacionais no repositório privado:

1. Definir responsáveis e acesso mínimo ao repositório; ativar MFA e revisão de acesso periódica.
2. Nunca enviar `config/.env`, tokens, senhas, backups ou logs.
3. Usar Git LFS para arquivos `.xlsx` grandes; Git comum cresce rapidamente e fica lento com planilhas atualizadas.
4. Criar uma pasta exclusiva, como `data/versionada/`, e permitir somente ela no `.gitignore`; não liberar `data/` inteiro.
5. Fazer uma revisão inicial dos arquivos antes do primeiro envio e considerar CPF, telefone, e-mail e dados sensíveis como escopo restrito.

## Decisão pendente

Confirmar se a planilha de trabalho será a fonte operacional definitiva ou apenas uma etapa intermediária. A proposta acima assume que ela é a fonte usada pelo aplicativo e que a planilha original permanece como referência e contingência.
