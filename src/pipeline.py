"""Pipeline headless do Controle de Linhas.

Executa de ponta a ponta, sem interação, em sequência fixa:

  1. Copia as planilhas de origem (OneDrive) para data/entrada/
  2. Baixa a base do SIGO
  3. Cruza telefonia x SIGO (grava data/saidas/telefonia-neo.xlsx)
  4. Gera o dashboard self-contained (dashboard/controle_linhas.html)
  5. Separa linhas VERIFICAR por centro de custo
  6. (Opcional) gera rascunhos de cobrança: --cobrancas DD/MM/AAAA [--empresa TIM|VIVO]
  7. Aplica retenção: apaga backups, históricos e logs com mais de 30 dias

Uso:
    python src/pipeline.py
    python src/pipeline.py --sem-separar
    python src/pipeline.py --cobrancas 31/12/2026 --empresa TIM
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

PASTA_SCRIPT = Path(__file__).resolve().parent
PASTA_PROJETO = PASTA_SCRIPT.parent
PASTA_SAIDAS = PASTA_PROJETO / "data" / "saidas"
PASTA_ENTRADA = PASTA_PROJETO / "data" / "entrada"
PASTA_LOGS = PASTA_SAIDAS / "LOGS"
LOG_PIPELINE = PASTA_LOGS / "pipeline.log"
DIAS_RETENCAO = 30

# Origem corporativa (sincronizada pelo OneDrive):
PASTA_TI = PASTA_PROJETO.parent.parent.parent
PASTA_ORIGEM = PASTA_TI / "Telefonia e Internet" / "TELEFONIA"
ARQUIVOS_ORIGEM = {
    "TELEFONIA.xlsx": "telefonia.xlsx",
    "CONTATO CDC.xlsx": "CONTATO CDC.xlsx",
}


def log(mensagem: str) -> None:
    linha = f"[{datetime.now():%d/%m/%Y %H:%M:%S}] {mensagem}"
    print(linha, flush=True)
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    with LOG_PIPELINE.open("a", encoding="utf-8") as arquivo:
        arquivo.write(linha + "\n")


def esperar_arquivo_pronto(caminho: Path, nome: str, tentativas: int = 20) -> None:
    """Aguarda o OneDrive disponibilizar o arquivo (tamanho estável)."""
    for _ in range(tentativas):
        if caminho.exists():
            primeira = caminho.stat().st_size
            time.sleep(10)
            segunda = caminho.stat().st_size if caminho.exists() else 0
            if segunda > 0 and segunda == primeira:
                return
        time.sleep(20)
    raise RuntimeError(f"Arquivo de origem não ficou disponível: {nome}")


def copiar_origem() -> None:
    PASTA_ENTRADA.mkdir(parents=True, exist_ok=True)
    for destino_nome, origem_nome in ARQUIVOS_ORIGEM.items():
        origem = PASTA_ORIGEM / origem_nome
        esperar_arquivo_pronto(origem, origem_nome)
        destino = PASTA_ENTRADA / destino_nome
        shutil.copy2(origem, destino)
        log(f"  Copiado: {origem_nome} -> data/entrada/{destino_nome}")


def executar_passo(nome: str, comando: list[str]) -> None:
    log(f"Etapa: {nome}")
    ambiente = os.environ.copy()
    ambiente["PYTHONIOENCODING"] = "utf-8"
    resultado = subprocess.run(
        comando,
        cwd=PASTA_PROJETO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=ambiente,
    )
    if resultado.stdout:
        for linha in resultado.stdout.strip().splitlines():
            log(f"  {linha}")
    if resultado.returncode != 0:
        for linha in (resultado.stderr or "").strip().splitlines()[-20:]:
            log(f"  ERRO: {linha}")
        raise RuntimeError(f"Etapa '{nome}' falhou com código {resultado.returncode}")


def aplicar_retencao() -> None:
    """Remove snapshots, backups e logs com mais de DIAS_RETENCAO dias."""
    corte = datetime.now() - timedelta(days=DIAS_RETENCAO)
    pastas = [
        PASTA_SAIDAS / "HISTORICO_SIGO",
        PASTA_SAIDAS / "BACKUPS",
        PASTA_LOGS,
        PASTA_PROJETO / "dashboard" / "dados",
    ]
    removidos = 0
    for pasta in pastas:
        if not pasta.exists():
            continue
        for arquivo in pasta.rglob("*"):
            if not arquivo.is_file():
                continue
            # Mantém o JSON de auditoria e o histórico do dashboard (limitados).
            if arquivo.name in {"dados_dashboard.json", "historico_dashboard.json", "pipeline.log"}:
                continue
            if arquivo.name in {"resultado_comparacao.txt", "resumo_separacao.txt"}:
                continue
            try:
                if datetime.fromtimestamp(arquivo.stat().st_mtime) < corte:
                    arquivo.unlink()
                    removidos += 1
            except OSError:
                continue
    log(f"Retenção aplicada: {removidos} arquivo(s) com mais de {DIAS_RETENCAO} dias removido(s)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sem-separar", action="store_true",
        help="Não gera os arquivos VERIFICAR por centro de custo.")
    parser.add_argument("--sem-copiar", action="store_true",
        help="Não recopia as planilhas de origem (usa data/entrada/ atual).")
    parser.add_argument("--cobrancas", metavar="PRAZO", default=None,
        help="Gera rascunhos de cobrança com o prazo informado (DD/MM/AAAA).")
    parser.add_argument("--empresa", choices=["TIM", "VIVO"], default=None,
        help="Filtro de operadora para as cobranças (padrão: ambas).")
    args = parser.parse_args()

    python = sys.executable
    inicio = datetime.now()
    log("=" * 60)
    log("Início do pipeline Controle de Linhas")

    passos: list[tuple[str, list[str]]] = []
    if not args.sem_copiar:
        passos.append(("copiar-origem", []))  # tratado inline abaixo
    passos.extend([
        ("baixar-sigo", [python, "src/baixar_base_sigo.py"]),
        ("comparar-telefonia-sigo", [python, "src/comparar_telefonia_sigo.py"]),
        ("gerar-dashboard", [python, "src/gerar_dashboard.py"]),
    ])
    if not args.sem_separar:
        passos.append(("separar-verificar", [python, "src/separar_por_centro_custo.py"]))

    try:
        for nome, comando in passos:
            if nome == "copiar-origem":
                log("Etapa: copiar-origem")
                copiar_origem()
            else:
                executar_passo(nome, comando)

        if args.cobrancas:
            comando = [
                python, "src/gerar_cobrancas.py",
                "--telefonia", str(PASTA_SAIDAS / "telefonia-neo.xlsx"),
                "--contatos", str(PASTA_ENTRADA / "CONTATO CDC.xlsx"),
                "--saida", str(PASTA_SAIDAS / "COBRANCA E-MAILS"),
                "--modo", "eml",
                "--prazo", args.cobrancas,
            ]
            if args.empresa:
                comando += ["--empresa", args.empresa]
            executar_passo("gerar-cobrancas", comando)

        aplicar_retencao()
    except Exception as erro:
        log(f"ERRO: {erro}")
        log("Pipeline interrompido.")
        return 1

    duracao = (datetime.now() - inicio).total_seconds()
    log(f"Pipeline concluído em {duracao:.0f}s. Dashboard: dashboard/controle_linhas.html")
    log("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
