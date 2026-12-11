"""Ponto de entrada principal que orquestra coleta, resumo via Gemini e envio ao Telegram."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv

# Permite executar tanto via `python src/main.py` quanto `python -m src.main`
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.coletor import coletar_todas_fontes
from src.processador import _criar_cliente, processar_noticia
from src.site_generator import DOCS_DIR, _site_url, gerar_site_completo, gerar_slug
from src.telegram_sender import enviar_mensagem_telegram, formatar_mensagem_html

DATA_FILE = BASE_DIR / "data" / "enviados.json"
ARTIGOS_FILE = BASE_DIR / "data" / "artigos.json"
MAX_ITENS_POR_EXECUCAO = 5
MAX_HISTORICO = 500
MAX_ARTIGOS_SITE = 200


def _configurar_saida_utf8() -> None:
    """Evita erros de encoding ao imprimir emojis em terminais Windows."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def carregar_enviados(caminho: Path = DATA_FILE) -> List[str]:
    """Carrega a lista de links já publicados em data/enviados.json."""
    try:
        if not caminho.exists():
            return []
        with caminho.open("r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, list):
            return [str(item) for item in dados if isinstance(item, str)]
        return []
    except Exception as exc:
        logging.warning("Erro ao ler %s (%s). Iniciando histórico vazio.", caminho, exc)
        return []


def salvar_enviados(links: List[str], caminho: Path = DATA_FILE) -> None:
    """Salva os links enviados mantendo apenas os últimos MAX_HISTORICO registros."""
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        # Mantém ordem e remove duplicados preservando os mais recentes no final
        unicos = list(dict.fromkeys(links))[-MAX_HISTORICO:]
        with caminho.open("w", encoding="utf-8") as arquivo:
            json.dump(unicos, arquivo, ensure_ascii=False, indent=2)
            arquivo.write("\n")
    except Exception as exc:
        logging.error("Falha ao salvar %s: %s", caminho, exc)


def carregar_artigos(caminho: Path = ARTIGOS_FILE) -> List[Dict[str, Any]]:
    """Carrega os artigos estruturados salvos para o site estático SEO."""
    try:
        if not caminho.exists():
            return []
        with caminho.open("r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, list):
            return [item for item in dados if isinstance(item, dict)]
        return []
    except Exception as exc:
        logging.warning("Erro ao ler %s (%s). Iniciando lista vazia.", caminho, exc)
        return []


def salvar_artigos(artigos: List[Dict[str, Any]], caminho: Path = ARTIGOS_FILE) -> None:
    """Salva os últimos MAX_ARTIGOS_SITE artigos em data/artigos.json."""
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        recentes = artigos[-MAX_ARTIGOS_SITE:]
        with caminho.open("w", encoding="utf-8") as arquivo:
            json.dump(recentes, arquivo, ensure_ascii=False, indent=2)
            arquivo.write("\n")
    except Exception as exc:
        logging.error("Falha ao salvar %s: %s", caminho, exc)


def _slug_unico(titulo: str, slugs_existentes: set[str]) -> str:
    base = gerar_slug(titulo)
    candidato = base
    contador = 2
    while candidato in slugs_existentes:
        candidato = f"{base}-{contador}"
        contador += 1
    slugs_existentes.add(candidato)
    return candidato


def executar_pipeline(dry_run: bool = False) -> int:
    """Executa o fluxo completo do Radar Concursos Bot."""
    load_dotenv(BASE_DIR / ".env")

    enviados = carregar_enviados()
    enviados_set = set(enviados)
    artigos = carregar_artigos()
    slugs_existentes = {str(a.get("slug", "")) for a in artigos}

    noticias = coletar_todas_fontes()

    novas_noticias = [n for n in noticias if n.link not in enviados_set]
    if not novas_noticias:
        logging.info("Nenhuma notícia nova encontrada nesta execução.")
        if not dry_run and not (DOCS_DIR / "index.html").exists():
            gerar_site_completo(artigos)
        return 0

    lote = novas_noticias[:MAX_ITENS_POR_EXECUCAO]
    logging.info(
        "Encontradas %d notícias novas. Processando lote de %d item(ns) (limite=%d).",
        len(novas_noticias),
        len(lote),
        MAX_ITENS_POR_EXECUCAO,
    )

    genai_client = _criar_cliente()
    publicados_nesta_rodada = 0
    hoje_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    site_base = _site_url()

    for idx, noticia in enumerate(lote, start=1):
        try:
            logging.info("[%d/%d] Processando: %s", idx, len(lote), noticia.titulo)
            dados_estruturados = processar_noticia(noticia, client=genai_client)
            mensagem_html = formatar_mensagem_html(noticia, dados_estruturados)
            slug = _slug_unico(noticia.titulo, slugs_existentes)
            url_pagina_seo = f"{site_base}/concursos/{slug}.html"

            if dry_run:
                modo = "GEMINI" if dados_estruturados else "FALLBACK"
                print(f"\n{'=' * 60}")
                print(f"[DRY-RUN {idx}/{len(lote)} | MODO: {modo}]")
                print(f"Fonte: {noticia.fonte}")
                print(f"Link:  {noticia.link}")
                print(f"SEO:   {url_pagina_seo}")
                if dados_estruturados:
                    print("JSON estruturado:")
                    print(json.dumps(dados_estruturados, ensure_ascii=False, indent=2))
                print("\nMensagem HTML gerada:")
                print(mensagem_html)
                print(f"{'=' * 60}")
                publicados_nesta_rodada += 1
                continue

            enviado = enviar_mensagem_telegram(
                mensagem_html=mensagem_html,
                url_materia=noticia.link,
                url_artigo_site=url_pagina_seo,
            )
            if enviado:
                enviados.append(noticia.link)
                enviados_set.add(noticia.link)
                artigos.append(
                    {
                        "slug": slug,
                        "titulo": noticia.titulo,
                        "link_fonte": noticia.link,
                        "fonte": noticia.fonte,
                        "publicado_em": hoje_iso,
                        "orgao": (dados_estruturados or {}).get("orgao", "Não informado"),
                        "estado": (dados_estruturados or {}).get("estado", "Não informado"),
                        "salario": (dados_estruturados or {}).get("salario", "Não informado"),
                        "vagas": (dados_estruturados or {}).get("vagas", "Não informado"),
                        "escolaridade": (dados_estruturados or {}).get("escolaridade", "Não informado"),
                        "resumo_curto": (dados_estruturados or {}).get("resumo_curto", noticia.resumo_bruto or noticia.titulo),
                        "artigo_seo": (dados_estruturados or {}).get("artigo_seo", ""),
                        "categoria": (dados_estruturados or {}).get("categoria", "Concursos"),
                    }
                )
                publicados_nesta_rodada += 1
                logging.info("Publicado com sucesso no Telegram: %s", noticia.link)
            else:
                logging.warning("Não foi possível enviar para o Telegram: %s", noticia.link)
        except Exception as exc:
            logging.error("Erro inesperado ao tratar '%s': %s", noticia.titulo, exc)

    if not dry_run and publicados_nesta_rodada > 0:
        salvar_enviados(enviados)
        salvar_artigos(artigos)
        gerar_site_completo(artigos)
        logging.info(
            "Histórico atualizado em %s (%d itens) e site SEO reconstruído em %s.",
            DATA_FILE,
            min(len(enviados), MAX_HISTORICO),
            DOCS_DIR,
        )
    elif dry_run:
        logging.info(
            "Dry-run finalizado: %d item(ns) processado(s). Nada foi enviado ao Telegram nem salvo em %s.",
            publicados_nesta_rodada,
            DATA_FILE,
        )

    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Radar Concursos Bot - monitor de editais para Telegram."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Executa coleta e formatação e imprime no terminal sem enviar ao Telegram.",
    )
    return parser.parse_args()


def main() -> int:
    _configurar_saida_utf8()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    args = parse_args()
    return executar_pipeline(dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
