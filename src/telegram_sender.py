"""Módulo responsável por formatar e enviar mensagens HTML para o Telegram."""

from __future__ import annotations

import html
import logging
import os
from typing import Any, Dict, Optional

import requests

from urllib.parse import quote

from src.afiliados import obter_oferta_afiliado
from src.coletor import NoticiaConcurso

logger = logging.getLogger(__name__)

TELEGRAM_TIMEOUT = 15


def _esc(valor: Any, padrao: str = "Não informado") -> str:
    """Escapa texto para uso seguro com parse_mode=HTML no Telegram."""
    texto = str(valor).strip() if valor is not None else ""
    return html.escape(texto or padrao)


def formatar_mensagem_html(
    noticia: NoticiaConcurso,
    dados: Optional[Dict[str, Any]],
    affiliate_link: Optional[str] = None,
) -> str:
    """
    Monta a mensagem HTML para o Telegram.
    Se `dados` for None (fallback da API do Gemini), gera um alerta simplificado.
    Usa `config/afiliados.json` por categoria com fallback para `AFFILIATE_LINK`.
    """
    categoria_bruta = dados.get("categoria") if dados else None
    oferta = obter_oferta_afiliado(
        categoria=categoria_bruta,
        fallback_url=affiliate_link,
        src_tag="telegram",
    )
    link_noticia_esc = html.escape(noticia.link, quote=True)
    titulo_esc = _esc(noticia.titulo, padrao="Nova atualização de concurso")

    if dados:
        categoria = _esc(dados.get("categoria"), "Concursos")
        orgao = _esc(dados.get("orgao"))
        estado = _esc(dados.get("estado"))
        vagas = _esc(dados.get("vagas"))
        salario = _esc(dados.get("salario"))
        escolaridade = _esc(dados.get("escolaridade"))
        resumo = _esc(dados.get("resumo_curto"), noticia.titulo)

        linhas = [
            f"🚨 <b>NOVO EDITAL / ATUALIZAÇÃO | {categoria.upper()}</b>",
            "",
            f"🏛 <b>Órgão:</b> {orgao}",
            f"📍 <b>Estado:</b> {estado}",
            f"🎯 <b>Vagas:</b> {vagas}",
            f"💰 <b>Salário:</b> {salario}",
            f"🎓 <b>Escolaridade:</b> {escolaridade}",
            "",
            f"📝 <b>Resumo:</b> {resumo}",
            "",
            f"🔗 <a href=\"{link_noticia_esc}\">Ler matéria completa ({_esc(noticia.fonte)})</a>",
        ]
    else:
        # Modo fallback caso a API do Gemini falhe
        linhas = [
            "📢 <b>NOVA NOTÍCIA DE CONCURSO</b>",
            "",
            f"<b>{titulo_esc}</b>",
            "",
            f"🔗 <a href=\"{link_noticia_esc}\">Acessar matéria completa ({_esc(noticia.fonte)})</a>",
        ]

    if oferta and oferta.get("url"):
        link_afiliado_esc = html.escape(oferta["url"], quote=True)
        titulo_oferta = _esc(oferta.get("titulo"), "Comece a estudar hoje")
        cta_oferta = _esc(oferta.get("cta"), "Confira o material preparatório recomendado")
        linhas.extend(
            [
                "",
                "━━━━━━━━━━━━━━━━━━━━",
                f"📚 <b>{titulo_oferta}:</b> <a href=\"{link_afiliado_esc}\">{cta_oferta}</a>",
            ]
        )

    linhas.append("\n🔔 Alertas grátis 24h: @radar_concursos_brasil_br")
    return "\n".join(linhas)


def enviar_mensagem_telegram(
    mensagem_html: str,
    url_materia: str,
    bot_token: Optional[str] = None,
    chat_id: Optional[str] = None,
    url_artigo_site: Optional[str] = None,
) -> bool:
    """Envia a mensagem HTML formatada com botões inline (matéria, site SEO e compartilhar)."""
    token = (bot_token or os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
    destino = (chat_id or os.getenv("TELEGRAM_CHAT_ID", "")).strip()

    if not token or not destino:
        logger.error("TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID não configurados.")
        return False

    linha_primaria = [
        {
            "text": "📄 Abrir matéria completa",
            "url": url_materia,
        }
    ]
    if url_artigo_site:
        linha_primaria.append(
            {
                "text": "🌐 Ver no Radar Concursos",
                "url": url_artigo_site,
            }
        )

    url_compartilhar = url_artigo_site or url_materia
    texto_share = quote("🚨 Novo edital de concurso! Veja os detalhes e entre no @radar_concursos_brasil_br:")
    link_share = f"https://t.me/share/url?url={quote(url_compartilhar, safe='')}&text={texto_share}"

    teclado = [
        linha_primaria,
        [
            {
                "text": "📤 Compartilhar esta vaga",
                "url": link_share,
            }
        ],
    ]

    endpoint = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": destino,
        "text": mensagem_html,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
        "reply_markup": {
            "inline_keyboard": teclado
        },
    }

    try:
        resposta = requests.post(endpoint, json=payload, timeout=TELEGRAM_TIMEOUT)
        resposta.raise_for_status()
        corpo = resposta.json()
        if not corpo.get("ok"):
            logger.error("Telegram API retornou erro: %s", corpo)
            return False
        return True
    except Exception as exc:
        logger.error("Falha ao enviar mensagem ao Telegram: %s", exc)
        return False
