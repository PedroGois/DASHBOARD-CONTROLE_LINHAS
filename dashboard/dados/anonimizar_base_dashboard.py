"""Anonimiza os dados pessoais e identificadores do Dashboard de Telefonia.

Cria backups datados antes de alterar dados_dashboard.json e dados_dashboard.js.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import datetime
from pathlib import Path


SITUACOES_PUBLICAS = {"FROTA", "FAMILIA", "FORA SIGO"}
CHAVES_LISTA = ("dados", "aparelhos", "parcelamentos")


def novo(mapa: dict[str, str], original: object, rotulo: str) -> str | None:
    if original is None or str(original).strip() == "":
        return original
    chave = str(original).strip()
    if chave.startswith(f"{rotulo} "):
        return chave
    if chave not in mapa:
        mapa[chave] = f"{rotulo} Fictício {len(mapa) + 1:03d}"
    return mapa[chave]


def anonimizar_centro(registro: dict, centros: dict[tuple[str, str], int]) -> None:
    """Substitui o CDC, preservando o vínculo entre linhas e aparelhos."""
    codigo = str(registro.get("codCdc") or "").strip()
    descricao = str(registro.get("cdc") or "").strip()
    if not codigo and not descricao:
        return

    chave = (codigo, descricao)
    indice = centros.setdefault(chave, len(centros) + 1)
    registro["codCdc"] = f"CDC-FICT-{indice:03d}"
    registro["cdc"] = f"Centro de Custo Fictício {indice:03d}"


def anonimizar_identificador(
    mapa: dict[str, str],
    original: object,
    *,
    preservar_situacao: bool = False,
) -> str | None:
    """Anonimiza CPF, chapa e identificadores, mantendo marcadores do processo."""
    if preservar_situacao and str(original or "").strip().upper() in SITUACOES_PUBLICAS:
        return str(original).strip().upper()
    return novo(mapa, original, "Identificador Fictício")


def anonimizar(base: dict, mapas: dict[str, dict]) -> None:
    """Anonimiza todos os registros sem quebrar os vínculos entre as listas."""
    dados = base["dados"]
    aparelhos = base["aparelhos"]
    parcelamentos = base["parcelamentos"]
    nomes = mapas["nomes"]
    linhas = mapas["linhas"]
    identificadores = mapas["identificadores"]
    patrimonios = mapas["patrimonios"]
    series = mapas["series"]
    imeis = mapas["imeis"]
    contas = mapas["contas"]
    empresas = mapas["empresas"]
    centros = mapas["centros"]

    for registro in dados:
        registro["nome"] = novo(nomes, registro.get("nome"), "Pessoa")
        registro["linha"] = novo(linhas, registro.get("linha"), "Linha")
        registro["cpf"] = anonimizar_identificador(identificadores, registro.get("cpf"))
        registro["chapaCpf"] = anonimizar_identificador(
            identificadores,
            registro.get("chapaCpf"),
            preservar_situacao=True,
        )
        anonimizar_centro(registro, centros)

    for aparelho in aparelhos:
        aparelho["nome"] = novo(nomes, aparelho.get("nome"), "Pessoa")
        aparelho["linha"] = novo(linhas, aparelho.get("linha"), "Linha")
        aparelho["chapa"] = anonimizar_identificador(identificadores, aparelho.get("chapa"))
        aparelho["patrimonio"] = novo(patrimonios, aparelho.get("patrimonio"), "Patrimônio Fictício")
        aparelho["serie"] = novo(series, aparelho.get("serie"), "Série Fictícia")
        aparelho["imei"] = novo(imeis, aparelho.get("imei"), "IMEI Fictício")
        anonimizar_centro(aparelho, centros)

    for parcelamento in parcelamentos:
        parcelamento["nome"] = novo(nomes, parcelamento.get("nome"), "Pessoa")
        parcelamento["linha"] = novo(linhas, parcelamento.get("linha"), "Linha")
        parcelamento["chapa"] = anonimizar_identificador(
            identificadores,
            parcelamento.get("chapa"),
        )
        parcelamento["serie"] = novo(series, parcelamento.get("serie"), "Série Fictícia")
        parcelamento["conta"] = novo(contas, parcelamento.get("conta"), "Conta Fictícia")
        parcelamento["empresa"] = novo(empresas, parcelamento.get("empresa"), "Empresa Fictícia")
        anonimizar_centro(parcelamento, centros)


def salvar_com_backup(
    arquivo: Path,
    conteudo: str,
    sufixo: str,
    pasta_backup: Path,
) -> None:
    pasta_backup.mkdir(parents=True, exist_ok=True)
    backup = pasta_backup / f"{arquivo.stem}.backup-{sufixo}{arquivo.suffix}"
    shutil.copy2(arquivo, backup)
    arquivo.write_text(conteudo, encoding="utf-8", newline="\n")
    print(f"Backup: {backup.name}")
    print(f"Anonimizado: {arquivo.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Anonimiza a base de dados do Dashboard.")
    parser.add_argument(
        "pasta",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parent,
        help="Pasta que contém os dados do Dashboard",
    )
    args = parser.parse_args()

    json_path = args.pasta / "dados_dashboard.json"
    data_json_path = args.pasta.parent / "data.json"
    html_path = args.pasta.parent / "controle_linhas.html"
    js_path = args.pasta / "dados_dashboard.js"
    if not json_path.is_file():
        parser.error(f"Arquivo não encontrado: {json_path}")

    json_paths = [json_path]
    if data_json_path.is_file():
        json_paths.append(data_json_path)

    bases = []
    compactos = {}
    for caminho in json_paths:
        texto_original = caminho.read_text(encoding="utf-8")
        compactos[caminho] = caminho == json_path or "\n" not in texto_original
        base = json.loads(texto_original)
        for chave in CHAVES_LISTA:
            if not isinstance(base.get(chave), list):
                parser.error(f"O campo '{chave}' não foi encontrado ou não é uma lista em {caminho}.")
        bases.append((caminho, base))

    mapas = {
        "nomes": {},
        "linhas": {},
        "identificadores": {},
        "patrimonios": {},
        "series": {},
        "imeis": {},
        "contas": {},
        "empresas": {},
        "centros": {},
    }
    for _, base in bases:
        anonimizar(base, mapas)

    textos = {}
    for caminho, base in bases:
        if compactos[caminho]:
            textos[caminho] = json.dumps(
                base,
                ensure_ascii=False,
                separators=(",", ":"),
            )
        else:
            textos[caminho] = json.dumps(base, ensure_ascii=False, indent=2) + "\n"
    base_principal = bases[0][1]
    payload_html = json.dumps(base_principal, ensure_ascii=False, separators=(",", ":"))
    html_original = None
    if html_path.is_file():
        html_original = html_path.read_text(encoding="utf-8")
        marcador = r'<script type="application/json" id="dados-fluig">.*?</script>'
        if not re.search(marcador, html_original, flags=re.DOTALL):
            parser.error(f"Payload 'dados-fluig' não encontrado em {html_path}.")
        html_atualizado = re.sub(
            marcador,
            lambda _: (
                '<script type="application/json" id="dados-fluig">'
                + payload_html.replace("</", "<\\/")
                + "</script>"
            ),
            html_original,
            count=1,
            flags=re.DOTALL,
        )

    sufixo = datetime.now().strftime("%Y%m%d-%H%M%S")
    pasta_backup = args.pasta.parent.parent / "data" / "saidas" / "BACKUPS" / "dashboard"
    for caminho, _ in bases:
        salvar_com_backup(caminho, textos[caminho], sufixo, pasta_backup)
    if html_original is not None:
        salvar_com_backup(html_path, html_atualizado, sufixo, pasta_backup)
    if js_path.is_file():
        texto_js = "window.DADOS_TELEFONIA = " + textos[json_path]
        salvar_com_backup(js_path, texto_js, sufixo, pasta_backup)


if __name__ == "__main__":
    main()
