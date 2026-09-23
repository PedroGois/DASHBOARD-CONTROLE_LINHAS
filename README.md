# Controle de Linhas

Automação para conciliar a planilha corporativa de telefonia com a base de colaboradores do SIGO, apontar pendências e disponibilizar os dados em um dashboard.

## Visão geral

```text
Planilha de telefonia (OneDrive/SharePoint)
              ↓ cópia local
data/entrada/TELEFONIA.xlsx
              ↓ comparação com SIGO
data/saidas/telefonia-neo.xlsx
              ↓ geração de dados
dashboard/dados/ → dashboard/index.html
```

O processo preserva a planilha de origem. A exportação da base atualizada de volta à origem é uma ação separada e gera um backup antes de substituir o arquivo.

## O que a automação faz

1. Copia as planilhas de telefonia e contatos da origem corporativa para `data/entrada/`.
2. Consulta e salva a base de colaboradores do SIGO.
3. Compara as bases, priorizando chapa, CPF e nome normalizado.
4. Atualiza a cópia de trabalho com status e informações encontradas.
5. Gera dados para o dashboard, relatórios por centro de custo e rascunhos de cobrança quando solicitado.

Regras especiais para estoque, frota, família e registros fora do SIGO são mantidas no código de comparação. Casos sem conclusão segura devem continuar sujeitos à validação operacional.

## Uso diário

1. Feche a planilha de telefonia, se estiver aberta.
2. Execute `executar.bat`.
3. Escolha **1 — Atualizar dados e dashboard**.
4. Abra `dashboard/index.html` ao final da execução.

O menu também permite executar as etapas isoladamente, exportar a base atualizada, criar relatórios de pendências, gerar cobranças e configurar a atualização recorrente.

## Configuração inicial

1. Instale o Python 3.11 ou superior.
2. Instale as dependências:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Copie `config/.env.example` para `config/.env` e informe as credenciais do SIGO.
4. Confirme que as planilhas de origem estão disponíveis e sincronizadas no OneDrive.

## Estrutura do projeto

```text
├── config/              configuração local; credenciais não versionadas
├── dashboard/           interface HTML, CSS e JavaScript do painel
├── data/
│   ├── entrada/         cópias de trabalho das planilhas de origem
│   └── saidas/          base comparada, relatórios, logs e backups
├── scripts/             cópia, exportação e agendamento no Windows
├── src/                 processamento e regras de negócio em Python
├── executar.bat         ponto de entrada para uso diário
├── requirements.txt     dependências Python
└── MAPEAMENTO_ALTERACOES.md  direcionamento para evolução do app
```

## Arquivos principais

| Arquivo | Responsabilidade |
| --- | --- |
| `src/baixar_base_sigo.py` | Consulta a base do SIGO e salva a cópia local. |
| `src/comparar_telefonia_sigo.py` | Aplica as regras de conciliação e gera a base atualizada. |
| `src/gerar_dashboard.py` | Converte a planilha atualizada em JSON/JS para o dashboard. |
| `scripts/copiar_dados.ps1` | Copia as planilhas de origem sincronizadas pelo OneDrive. |
| `scripts/exportar_base_original.ps1` | Exporta a base atualizada e cria backup da origem. |
| `scripts/agendar_atualizacao.ps1` | Registra a atualização automática no Windows. |

## Dados e segurança

- `config/.env` contém credenciais e nunca deve ser enviado ao Git.
- As planilhas incluem dados corporativos e possivelmente pessoais. Mesmo em repositório privado, limite os acessos, habilite MFA e evite publicar logs, backups e credenciais.
- O repositório atual ignora por padrão os dados operacionais em `data/` e `dashboard/dados/`. A estratégia para guardar dados versionados está descrita em `MAPEAMENTO_ALTERACOES.md`.
- Antes de cancelar, transferir ou cobrar uma linha, valide o caso com a área responsável.

## Próxima evolução

O dashboard atual é estático e somente de consulta. A evolução desejada é uma aplicação web com acesso restrito, histórico de alterações e integração segura com uma planilha de trabalho no SharePoint. O escopo técnico e as prioridades estão em `MAPEAMENTO_ALTERACOES.md`.
