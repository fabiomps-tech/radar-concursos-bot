"""Gerencia a seleção de links de afiliados por categoria de concurso."""

from __future__ import annotations

import json
import logging
import os
import unicodedata
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
AFILIADOS_FILE = BASE_DIR / "config" / "afiliados.json"


def _normalizar(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)
    )
    return sem_acento.strip().lower()


def carregar_mapa_afiliados(caminho: Path = AFILIADOS_FILE) -> Dict[str, Dict[str, str]]:
    """Lê config/afiliados.json de forma segura."""
    try:
        if not caminho.exists():
            return {}
        with caminho.open("r", encoding="utf-8") as f:
            dados = json.load(f)
        if isinstance(dados, dict):
            return dados
    except Exception as exc:
        logger.warning("Falha ao ler %s: %s", caminho, exc)
    return {}


def obter_oferta_afiliado(
    categoria: Optional[str] = None,
    fallback_url: Optional[str] = None,
) -> Optional[Dict[str, str]]:
    """
    Retorna {'titulo', 'cta', 'url'} para a categoria informada.
    Ordem de prioridade:
      1. URL específica da categoria em config/afiliados.json
      2. URL 'default' em config/afiliados.json
      3. fallback_url ou variável de ambiente AFFILIATE_LINK
    Retorna None se nenhuma URL estiver configurada.
    """
    mapa = carregar_mapa_afiliados()
    cat_norm = _normalizar(categoria or "")

    entrada_cat: Optional[Dict[str, str]] = None
    if cat_norm:
        for chave, valor in mapa.items():
            if _normalizar(chave) == cat_norm and isinstance(valor, dict):
                entrada_cat = valor
                break

    entrada_default = mapa.get("default") if isinstance(mapa.get("default"), dict) else {}
    env_url = (
        fallback_url
        if fallback_url is not None
        else os.getenv("AFFILIATE_LINK", "").strip()
    )

    # 1. URL específica da categoria
    if entrada_cat and (entrada_cat.get("url") or "").strip():
        return {
            "titulo": entrada_cat.get("titulo") or "Material preparatório recomendado",
            "cta": entrada_cat.get("cta") or "Conferir material",
            "url": entrada_cat["url"].strip(),
        }

    # 2. URL default do JSON ou AFFILIATE_LINK do ambiente
    url_geral = (entrada_default.get("url") or "").strip() or env_url
    if url_geral:
        base = entrada_cat or entrada_default
        return {
            "titulo": base.get("titulo") or "Comece a estudar hoje",
            "cta": base.get("cta") or "Confira o material preparatório recomendado",
            "url": url_geral,
        }

    return None
