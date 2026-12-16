"""Reprocessa artigos em data/artigos.json que ficaram sem artigo_seo ou com dados incompletos."""

from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.coletor import NoticiaConcurso
from src.main import ARTIGOS_FILE, _configurar_saida_utf8, carregar_artigos, salvar_artigos
from src.processador import _criar_cliente, processar_noticia
from src.site_generator import DOCS_DIR, ESTADOS_DIR, AREAS_DIR, gerar_site_completo

logger = logging.getLogger(__name__)


def _limpar_hubs_antigos() -> None:
    """Remove páginas de hub antigas (ex: nao-informado.html) antes de regenerar o site."""
    for pasta in (ESTADOS_DIR, AREAS_DIR):
        if pasta.exists():
            for arquivo in pasta.glob("*.html"):
                try:
                    arquivo.unlink()
                except Exception as exc:
                    logger.warning("Não foi possível remover %s: %s", arquivo, exc)


def main() -> int:
    _configurar_saida_utf8()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    load_dotenv(BASE_DIR / ".env")

    artigos = carregar_artigos(ARTIGOS_FILE)
    if not artigos:
        logger.info("Nenhum artigo encontrado em %s.", ARTIGOS_FILE)
        return 0

    pendentes = [
        (i, a)
        for i, a in enumerate(artigos)
        if not (a.get("artigo_seo") or "").strip()
        or (a.get("estado") or "").strip() in ("", "Não informado")
    ]
    logger.info("Total de artigos: %d | Pendentes de enriquecimento SEO: %d", len(artigos), len(pendentes))

    client = _criar_cliente()
    atualizados = 0

    if pendentes and client is not None:
        for idx, (pos, art) in enumerate(pendentes, start=1):
            titulo = art.get("titulo", "")
            logger.info("[%d/%d] Enriquecendo: %s", idx, len(pendentes), titulo)
            noticia = NoticiaConcurso(
                titulo=titulo,
                link=art.get("link_fonte", ""),
                resumo_bruto=art.get("resumo_curto") or titulo,
                fonte=art.get("fonte") or "PCI Concursos",
                publicado_em=art.get("publicado_em", ""),
            )
            dados = processar_noticia(noticia, client=client)
            if dados:
                art["orgao"] = dados.get("orgao") or art.get("orgao", "Não informado")
                art["estado"] = dados.get("estado") or art.get("estado", "Não informado")
                art["salario"] = dados.get("salario") or art.get("salario", "Não informado")
                art["vagas"] = dados.get("vagas") or art.get("vagas", "Não informado")
                art["escolaridade"] = dados.get("escolaridade") or art.get("escolaridade", "Não informado")
                art["resumo_curto"] = dados.get("resumo_curto") or art.get("resumo_curto", titulo)
                art["artigo_seo"] = dados.get("artigo_seo") or art.get("artigo_seo", "")
                art["categoria"] = dados.get("categoria") or art.get("categoria", "Concursos")
                artigos[pos] = art
                atualizados += 1
                # Salva incrementalmente para não perder progresso em caso de interrupção
                salvar_artigos(artigos, ARTIGOS_FILE)
            else:
                logger.warning("Não foi possível enriquecer '%s' nesta tentativa.", titulo)
            time.sleep(0.5)

    _limpar_hubs_antigos()
    gerar_site_completo(artigos)
    logger.info(
        "Concluído! %d/%d artigo(s) enriquecidos com SEO e site reconstruído em %s.",
        atualizados,
        len(pendentes),
        DOCS_DIR,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
