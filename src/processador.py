"""Módulo responsável por estruturar notícias de concursos via Google Gemini API."""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, Optional

from google import genai
from pydantic import BaseModel, Field

from src.coletor import NoticiaConcurso

logger = logging.getLogger(__name__)

# Modelo padrão rápido e estável (com fallback para gemini-4-hydrogen).
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
FALLBACK_GEMINI_MODEL = "gemini-4-hydrogen"
GEMINI_TIMEOUT_MS = 45_000
GEMINI_TIMEOUT_SEC = 45.0
MAX_TENTATIVAS_POR_MODELO = 2

SYSTEM_INSTRUCTION = (
    "Você é um assistente especializado em concursos públicos no Brasil. "
    "Analise o título e o resumo fornecidos e extraia os dados estruturados em português. "
    "Quando alguma informação não estiver explícita no texto, preencha com 'Não informado'. "
    "Seja objetivo, preciso e não invente valores."
)


class EditalEstruturado(BaseModel):
    """Schema JSON estruturado retornado pelo Gemini para cada notícia."""

    orgao: str = Field(
        description="Nome do órgão, prefeitura, tribunal, banco ou instituição do concurso."
    )
    estado: str = Field(
        description="Sigla da UF (ex: SP, RJ, DF) ou 'Nacional' se abrangência nacional."
    )
    salario: str = Field(
        description="Faixa salarial ou remuneração informada (ex: 'Até R$ 8.500,00' ou 'Não informado')."
    )
    vagas: str = Field(
        description="Quantidade de vagas ou cadastro reserva (ex: '150 vagas + CR' ou 'Não informado')."
    )
    escolaridade: str = Field(
        description="Nível de escolaridade exigido (ex: 'Nível Médio', 'Nível Superior', 'Fundamental/Médio/Superior')."
    )
    resumo_curto: str = Field(
        description="Resumo direto de 1 a 2 frases destacando o ponto mais importante da notícia (para Telegram)."
    )
    artigo_seo: str = Field(
        description=(
            "Artigo informativo original em português com 3 parágrafos separados por linha em branco "
            "(220 a 360 palavras) otimizado para SEO no Google: "
            "Parágrafo 1: contexto do concurso e relevância do órgão; "
            "Parágrafo 2: panorama de vagas, remuneração, escolaridade e etapas comuns; "
            "Parágrafo 3: dicas práticas de preparação e disciplinas mais cobradas nessa área."
        )
    )
    categoria: str = Field(
        description="Categoria do concurso (ex: 'Policial', 'Tribunais', 'Fiscal', 'Saúde', 'Educação', 'Administrativo', 'Bancário', 'Prefeituras', 'Outros')."
    )


def _criar_cliente() -> Optional[genai.Client]:
    """Cria o cliente oficial google-genai com timeout curto e sem longos retries."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        logger.warning("GEMINI_API_KEY não configurada; usando modo fallback.")
        return None
    return genai.Client(
        api_key=api_key,
        http_options={
            "timeout": GEMINI_TIMEOUT_MS,
            "retry_options": {"attempts": 1},
        },
    )


def processar_noticia(
    noticia: NoticiaConcurso,
    client: Optional[genai.Client] = None,
) -> Optional[Dict[str, Any]]:
    """
    Envia título e resumo para a API do Gemini e retorna um dicionário estruturado.
    Tenta o modelo padrão e, se houver indisponibilidade/rate limit, tenta o modelo
    secundário rápido antes de acionar o fallback simplificado do Telegram.
    """
    genai_client = client or _criar_cliente()
    if genai_client is None:
        return None

    modelo_primario = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    modelos = [modelo_primario]
    if FALLBACK_GEMINI_MODEL not in modelos:
        modelos.append(FALLBACK_GEMINI_MODEL)

    prompt = (
        f"Fonte: {noticia.fonte}\n"
        f"Título: {noticia.titulo}\n"
        f"Resumo: {noticia.resumo_bruto or 'Sem resumo adicional.'}\n"
        f"Link: {noticia.link}"
    )

    for modelo in modelos:
        for tentativa in range(1, MAX_TENTATIVAS_POR_MODELO + 1):
            try:
                interaction = genai_client.interactions.create(
                    model=modelo,
                    system_instruction=SYSTEM_INSTRUCTION,
                    input=prompt,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": EditalEstruturado.model_json_schema(),
                    },
                    store=False,
                    timeout=GEMINI_TIMEOUT_SEC,
                )

                texto_json = interaction.output_text
                if not texto_json:
                    logger.warning("Gemini (%s) retornou resposta vazia para: %s", modelo, noticia.titulo)
                    continue

                dados = EditalEstruturado.model_validate_json(texto_json)
                return dados.model_dump()
            except Exception as exc:
                logger.warning(
                    "Falha no Gemini modelo '%s' (tentativa %d/%d) para '%s': %s",
                    modelo,
                    tentativa,
                    MAX_TENTATIVAS_POR_MODELO,
                    noticia.titulo,
                    exc,
                )
                if tentativa < MAX_TENTATIVAS_POR_MODELO:
                    time.sleep(3)

    logger.error("Todos os modelos Gemini falharam para '%s'; acionando fallback.", noticia.titulo)
    return None
