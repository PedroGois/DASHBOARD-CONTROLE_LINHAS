# Controle de Linhas

Automação para conciliar a planilha corporativa de telefonia com a base de colaboradores do SIGO, apontar pendências e publicar um dashboard self-contained (HTML único) pronto para o Fluig.

## Visão geral

```text
OneDrive: Telefonia e Internet\TELEFONIA\telefonia.xlsx (+ CONTATO CDC.xlsx)
              │  cópia validada (OneDrive sincronizado)
              ▼
data/entrada/TELEFONIA.xlsx
              │  base SIGO (API)
data/saidas/BASE_SIGO.xlsx
              │  cruzamento direto em memória (sem cópia intermediária)
data/saidas/telefonia-neo.xlsx
              │  payload JSON único
dashboard/controle_linhas.html   ← HTML + CSS + JS + dados embutidos (Fluig)
```

## O que a automação faz

1. Copia as planilhas de telefonia e contatos da origem corporativa para `data/entrada/`, aguardando a sincronização do OneDrive.
2. Consulta e salva a base de colaboradores do SIGO (credenciais em `config/.env`).
3. Compara as bases em memória, priorizando chapa, CPF e nome normalizado, e grava a base atualizada uma única vez em `data/saidas/telefonia-neo.xlsx`.
4. Gera o dashboard self-contained `dashboard/controle_linhas.html` (HTML, CSS, JavaScript e payload JSON embutidos — nenhuma dependência de arquivos externos, pronto para publicação no Fluig).
5. Separa as linhas VERIFICAR por centro de custo e pode gerar rascunhos de cobrança (`--cobrancas`).
6. Aplica retenção automática: backups, históricos e logs com mais de 30 dias são removidos.

Regras especiais para estoque, frota, família e registros fora do SIGO ficam em `src/comparar_telefonia_sigo.py`. Casos sem conclusão segura permanecem com status VERIFICAR para validação operacional.

## Execução

O projeto é headless: não há menu interativo. O fluxo completo roda de ponta a ponta em cada execução.

```powershell
python src/pipeline.py
```

Flags opcionais:

| Flag | Efeito |
| --- | --- |
| `--sem-separar` | Não gera os arquivos VERIFICAR por centro de custo. |
| `--sem-copiar` | Usa as planilhas já existentes em `data/entrada/`. |
| `--cobrancas 31/12/2026` | Gera rascunhos de e-mail (EML) com o prazo informado. |
| `--empresa TIM\|VIVO` | Filtra a operadora das cobranças. |

Para execução manual rápida no Windows, `executar.bat` chama o mesmo pipeline.

## Automação diária (16:00)

O fluxo roda automaticamente pelo Agendador de Tarefas do Windows, todos os dias às **16:00**:

- Tarefa: **"Telefonia - Pipeline Diario 16h"** — executa `python.exe src\pipeline.py` direto na pasta do projeto (sem janela). O `executar.bat` não faz parte do agendamento; é apenas atalho manual.
- Se o computador estiver desligado às 16:00, a execução acontece assim que ele ligar (`StartWhenAvailable`).
- Pré-condição: `config/.env` com `SIGO_DOCUMENT` e `SIGO_PASSWORD` preenchidos (não há prompt interativo).
- Log de cada execução: `data/saidas/LOGS/pipeline.log`.

Para reinstalar a tarefa:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\instalar_agendamento.ps1
```

O script faz preflight das credenciais do SIGO e remove tarefas antigas.

## Configuração inicial

1. Instale o Python 3.14 (versão com as dependências instaladas).
2. Instale as dependências: `py -3.14 -m pip install -r requirements.txt`.
3. Copie `config/.env.example` para `config/.env` e informe `SIGO_DOCUMENT` e `SIGO_PASSWORD`.
4. Confirme que as planilhas de origem estão disponíveis e sincronizadas no OneDrive.

## Estrutura do projeto

```text
├── config/                        credenciais locais (.env), não versionadas
├── dashboard/
│   ├── assets/                    fontes de CSS e JS (reinjetados a cada execução)
│   ├── dados/                     JSON de auditoria e histórico do dashboard
│   └── controle_linhas.html       ARQUIVO ÚNICO: template + publicação (self-contained)
├── data/
│   ├── entrada/                   cópias de trabalho das planilhas de origem
│   └── saidas/                    base comparada, relatórios, logs e backups
├── scripts/
│   └── instalar_agendamento.ps1   tarefa agendada diária às 16:00
├── src/
│   ├── pipeline.py                orquestrador headless (ponto de entrada)
│   ├── baixar_base_sigo.py        consulta a API do SIGO
│   ├── comparar_telefonia_sigo.py regras de conciliação (chapa → CPF → nome)
│   ├── gerar_dashboard.py         payload JSON + HTML self-contained
│   ├── separar_por_centro_custo.py arquivos VERIFICAR por CDC/responsável
│   └── gerar_cobrancas.py         rascunhos de cobrança (EML/Outlook)
├── executar.bat                   wrapper manual do pipeline
└── requirements.txt
```

## Dashboard (controle_linhas.html)

Layout estilo Power BI, com barra lateral fixa e área central:

- **Barra lateral**: período (competência), seletor de área (Linhas / Aparelhos / Parcelamentos), filtros (Centro de Custo em destaque, operadora, busca textual).
- **Área central (Linhas)**: totalizador com custo e quantidade por status, cards de status clicáveis (filtram em tempo real) e abas **Linhas Detalhadas** (padrão), Por Centro de Custo e Gráficos.
- **Área central (Aparelhos)**: inventário patrimonial com cards de status compactos.
- **Área central (Parcelamentos)**: fechamento mensal com cards (pagando/pagos/termos) e filtros próprios.
- Modo claro/escuro com alternância no cabeçalho.

### Publicação no Fluig

Publique apenas `dashboard/controle_linhas.html`. Ele contém layout, CSS, JavaScript e dados embutidos (payload em `<script type="application/json" id="dados-fluig">`). A cada execução do pipeline, o gerador atualiza in-place os blocos marcados (`<!--CSS-CORE-->`, `<!--JS-CORE-->` e o payload) — para mudar o visual, edite `assets/style.css`/`assets/app.js` e reexecute o pipeline.

## Dados e segurança

- `config/.env` contém credenciais e nunca deve ser versionado.
- As planilhas incluem dados corporativos e possivelmente pessoais: limite acessos, habilite MFA e evite publicar logs, backups e credenciais.
- Antes de cancelar, transferir ou cobrar uma linha, valide o caso com a área responsável.
