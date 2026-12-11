"""Módulo responsável por coletar notícias e editais de concursos públicos."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List
from urllib.parse import urljoin

import feedparser
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 15
USER_AGENT = (
    "Mozilla/5.0 (compatible; RadarConcursosBot/1.0; "
    "+https://github.com/radar-concursos-bot)"
)

FONTES_RSS: List[dict] = []

PCI_PAGINAS = [
    ("PCI Concursos", "https://www.pciconcursos.com.br/noticias/"),
    ("PCI Concursos Últimas", "https://www.pciconcursos.com.br/ultimas/"),
]

ANOS_ANTIGOS_BLOQUEADOS = ("/2017/", "/2018/", "/2019/", "/2020/", "/2021/", "/2022/", "/2023/", "/2024/")

PALAVRAS_CHAVE_CONCURSO = (
    "concurso",
    "edital",
    "processo seletivo",
    "seleção",
    "selecao",
    "vagas",
    "inscrições",
    "inscricoes",
    "certame",
    "banca",
    "prova",
    "salário",
    "salario",
)


@dataclass
class NoticiaConcurso:
    """Representa um item coletado de uma fonte de concursos."""

    titulo: str
    link: str
    resumo_bruto: str
    fonte: str
    publicado_em: str = ""


def _limpar_html(texto_html: str) -> str:
    """Remove tags HTML e normaliza espaços em branco."""
    if not texto_html:
        return ""
    soup = BeautifulSoup(texto_html, "html.parser")
    texto = soup.get_text(separator=" ", strip=True)
    return " ".join(texto.split())


def _eh_relevante_para_concursos(titulo: str, resumo: str) -> bool:
    """Filtra itens de feeds genéricos (ex: G1) para priorizar concursos e editais."""
    conteudo = f"{titulo} {resumo}".lower()
    return any(palavra in conteudo for palavra in PALAVRAS_CHAVE_CONCURSO)


def coletar_rss(nome_fonte: str, url_feed: str) -> List[NoticiaConcurso]:
    """Coleta itens de um feed RSS usando requests + feedparser + BeautifulSoup."""
    itens: List[NoticiaConcurso] = []
    try:
        resposta = requests.get(
            url_feed,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        resposta.raise_for_status()

        feed = feedparser.parse(resposta.content)
        if not feed.entries:
            logger.warning("Nenhum item encontrado no feed %s (%s).", nome_fonte, url_feed)
            return itens

        for entry in feed.entries:
            try:
                titulo = _limpar_html(getattr(entry, "title", ""))
                link = (getattr(entry, "link", "") or "").strip()
                resumo_raw = (
                    getattr(entry, "summary", "")
                    or getattr(entry, "description", "")
                    or ""
                )
                resumo_limpo = _limpar_html(resumo_raw)
                publicado_em = (getattr(entry, "published", "") or "").strip()

                if not titulo or not link:
                    continue

                if "G1" in nome_fonte and not _eh_relevante_para_concursos(titulo, resumo_limpo):
                    continue

                itens.append(
                    NoticiaConcurso(
                        titulo=titulo,
                        link=link,
                        resumo_bruto=resumo_limpo[:1200],
                        fonte=nome_fonte,
                        publicado_em=publicado_em,
                    )
                )
            except Exception as exc:
                logger.warning("Erro ao processar entrada do feed %s: %s", nome_fonte, exc)
    except Exception as exc:
        logger.warning("Falha ao coletar RSS '%s' (%s): %s", nome_fonte, url_feed, exc)

    return itens


def coletar_pci_noticias() -> List[NoticiaConcurso]:
    """Coleta notícias recentes diretamente das páginas do PCI Concursos via BeautifulSoup."""
    itens: List[NoticiaConcurso] = []
    links_vistos: set[str] = set()

    for nome_fonte, url_pagina in PCI_PAGINAS:
        try:
            resposta = requests.get(
                url_pagina,
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
            )
            resposta.raise_for_status()

            soup = BeautifulSoup(resposta.text, "html.parser")

            for ancora in soup.select("a[href*='/noticias/']"):
                try:
                    href = (ancora.get("href") or "").strip()
                    titulo = " ".join(ancora.get_text(" ", strip=True).split())
                    if not href or not titulo or len(titulo) < 20:
                        continue

                    link_completo = urljoin(url_pagina, href)
                    if link_completo.rstrip("/") == url_pagina.rstrip("/"):
                        continue
                    if any(ano in link_completo for ano in ANOS_ANTIGOS_BLOQUEADOS):
                        continue
                    if link_completo in links_vistos:
                        continue
                    links_vistos.add(link_completo)

                    resumo = ""
                    if ancora.parent:
                        texto_pai = " ".join(ancora.parent.get_text(" ", strip=True).split())
                        if len(texto_pai) > len(titulo):
                            resumo = texto_pai

                    itens.append(
                        NoticiaConcurso(
                            titulo=titulo,
                            link=link_completo,
                            resumo_bruto=(resumo or titulo)[:1200],
                            fonte=nome_fonte,
                        )
                    )
                    if len(itens) >= 40:
                        return itens
                except Exception as exc:
                    logger.warning("Erro ao extrair item de %s: %s", nome_fonte, exc)
        except Exception as exc:
            logger.warning("Falha ao coletar %s (%s): %s", nome_fonte, url_pagina, exc)

    return itens


def coletar_todas_fontes() -> List[NoticiaConcurso]:
    """Coleta e consolida itens de todas as fontes configuradas, sem links duplicados."""
    consolidados: List[NoticiaConcurso] = []
    links_vistos: set[str] = set()

    # Prioriza PCI Concursos (notícias recentes e específicas de concursos)
    itens_pci = coletar_pci_noticias()
    for item in itens_pci:
        if item.link not in links_vistos:
            links_vistos.add(item.link)
            consolidados.append(item)

    for fonte in FONTES_RSS:
        itens_rss = coletar_rss(fonte["nome"], fonte["url"])
        for item in itens_rss:
            if item.link not in links_vistos:
                links_vistos.add(item.link)
                consolidados.append(item)

    logger.info("Total de itens únicos coletados: %d", len(consolidados))
    return consolidados
