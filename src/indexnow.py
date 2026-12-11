"""Notifica buscadores (Bing, DuckDuckGo, Yahoo, Yandex) via protocolo IndexNow."""

from __future__ import annotations

import logging
from typing import List
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)

# Chave pública do protocolo IndexNow (também publicada em docs/<INDEXNOW_KEY>.txt)
INDEXNOW_KEY = "a4f9c2e871b34d609e5f1a8c3b7d2041"
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
TIMEOUT = 15


def notificar_indexnow(site_base_url: str, urls: List[str]) -> bool:
    """Envia lista de URLs novas/atualizadas para o IndexNow para indexação rápida."""
    urls_validas = [u.strip() for u in urls if u and u.strip()]
    if not urls_validas:
        return False

    base = site_base_url.rstrip("/")
    host = urlparse(base).netloc
    key_location = f"{base}/{INDEXNOW_KEY}.txt"

    payload = {
        "host": host,
        "key": INDEXNOW_KEY,
        "keyLocation": key_location,
        "urlList": urls_validas[:100],
    }

    try:
        resp = requests.post(
            INDEXNOW_ENDPOINT,
            json=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=TIMEOUT,
        )
        if resp.status_code in (200, 202):
            logger.info(
                "IndexNow aceitou %d URL(s) com status HTTP %d.",
                len(urls_validas[:100]),
                resp.status_code,
            )
            return True
        logger.warning(
            "IndexNow retornou HTTP %d: %s",
            resp.status_code,
            resp.text[:300],
        )
        return False
    except Exception as exc:
        logger.warning("Falha ao notificar IndexNow: %s", exc)
        return False
