"""Gerador automático de site estático SEO (GitHub Pages) em docs/."""

from __future__ import annotations

import html
import json
import logging
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from src.afiliados import adicionar_rastreamento_url, obter_oferta_afiliado
from src.indexnow import INDEXNOW_KEY

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
CONCURSOS_DIR = DOCS_DIR / "concursos"
ESTADOS_DIR = DOCS_DIR / "estados"
AREAS_DIR = DOCS_DIR / "areas"
REVIEWS_DIR = DOCS_DIR / "reviews"

DEFAULT_SITE_URL = "https://fabiomps-tech.github.io/radar-concursos-bot"
TELEGRAM_CHANNEL_URL = "https://t.me/radar_concursos_brasil_br"
TELEGRAM_CHANNEL_HANDLE = "@radar_concursos_brasil_br"


def gerar_slug(texto: str, max_len: int = 75) -> str:
    """Converte título em slug amigável para URL SEO."""
    normalizado = unicodedata.normalize("NFKD", texto or "")
    ascii_str = normalizado.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_str).strip("-")
    slug = slug[:max_len].strip("-")
    return slug or "concurso-publico"


def _esc(valor: Any, padrao: str = "Não informado") -> str:
    txt = str(valor).strip() if valor is not None else ""
    return html.escape(txt or padrao)


def _site_url() -> str:
    return (os.getenv("SITE_BASE_URL", DEFAULT_SITE_URL).strip() or DEFAULT_SITE_URL).rstrip("/")


def _render_analytics_snippet() -> str:
    """Injeta Google Analytics 4 e/ou Cloudflare Web Analytics quando configurados via env/secrets."""
    blocos: List[str] = []

    ga_id = os.getenv("GA_MEASUREMENT_ID", "").strip()
    if ga_id:
        ga_esc = html.escape(ga_id, quote=True)
        blocos.append(
            f"""  <script async src="https://www.googletagmanager.com/gtag/js?id={ga_esc}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{ga_esc}');
    document.addEventListener('click', function(e) {{
      var a = e.target && e.target.closest ? e.target.closest('a') : null;
      if (!a) return;
      if (a.classList.contains('btn-affiliate')) {{
        gtag('event', 'affiliate_click', {{ event_category: 'monetizacao', event_label: a.href }});
      }} else if (a.classList.contains('cta-telegram') || a.classList.contains('btn-telegram')) {{
        gtag('event', 'telegram_click', {{ event_category: 'audiencia', event_label: a.href }});
      }}
    }});
  </script>"""
        )

    cf_token = os.getenv("CF_BEACON_TOKEN", "").strip()
    if cf_token:
        cf_esc = html.escape(cf_token, quote=True)
        blocos.append(
            f'  <script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{{"token": "{cf_esc}"}}\'></script>'
        )

    return ("\n" + "\n".join(blocos)) if blocos else ""


def _escrever_og_banner_e_indexnow() -> None:
    """Cria o banner social OG/Pinterest (SVG leve) e o arquivo de chave do IndexNow."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="#1e3a8a"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <rect x="70" y="70" width="290" height="46" rx="23" fill="#0ea5e9"/>
  <text x="215" y="100" fill="#ffffff" font-family="Arial, sans-serif" font-size="22" font-weight="bold" text-anchor="middle">ATUALIZADO A CADA 2H</text>
  <text x="70" y="230" fill="#ffffff" font-family="Arial, sans-serif" font-size="68" font-weight="bold">Radar Concursos</text>
  <text x="70" y="310" fill="#38bdf8" font-family="Arial, sans-serif" font-size="68" font-weight="bold">Brasil</text>
  <text x="70" y="395" fill="#cbd5e1" font-family="Arial, sans-serif" font-size="30">Novos editais, vagas, salários e escolaridade em todo o país.</text>
  <rect x="70" y="470" width="520" height="72" rx="36" fill="#0088cc"/>
  <text x="330" y="516" fill="#ffffff" font-family="Arial, sans-serif" font-size="28" font-weight="bold" text-anchor="middle">Telegram: @radar_concursos_brasil_br</text>
</svg>
"""
    (DOCS_DIR / "og-banner.svg").write_text(svg, encoding="utf-8")
    (DOCS_DIR / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")


def _escrever_css() -> None:
    css = """/* Radar Concursos Brasil - Tema Editorial Responsivo */
:root {
  --bg: #f8fafc;
  --surface: #ffffff;
  --text: #0f172a;
  --muted: #475569;
  --border: #e2e8f0;
  --primary: #1d4ed8;
  --primary-dark: #1e40af;
  --accent: #0ea5e9;
  --telegram: #0088cc;
  --green: #059669;
  --radius: 12px;
}

* { box-sizing: border-box; margin: 0; padding: 0; }

body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.6;
}

a { color: var(--primary); text-decoration: none; }
a:hover { text-decoration: underline; }

.container {
  max-width: 1020px;
  margin: 0 auto;
  padding: 0 20px;
}

header.topbar {
  background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
  color: #fff;
  padding: 28px 0 32px;
  margin-bottom: 28px;
}

header.topbar h1 {
  font-size: 1.9rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}

header.topbar h1 a { color: #fff; text-decoration: none; }

header.topbar p.subtitle {
  color: #cbd5e1;
  margin-top: 6px;
  font-size: 1rem;
}

.cta-telegram {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: var(--telegram);
  color: #fff !important;
  font-weight: 700;
  padding: 11px 18px;
  border-radius: 999px;
  margin-top: 16px;
  text-decoration: none !important;
  transition: transform .15s ease, opacity .15s ease;
}
.cta-telegram:hover { transform: translateY(-1px); opacity: .94; }

.filters {
  display: grid;
  grid-template-columns: 2fr 1fr 1fr;
  gap: 12px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  margin-bottom: 24px;
}

.filters input, .filters select {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 8px;
  font-size: 0.95rem;
  background: #fff;
  color: var(--text);
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 18px;
  margin-bottom: 40px;
}

.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  transition: box-shadow .15s ease, transform .15s ease;
}

.card:hover {
  box-shadow: 0 10px 25px -10px rgba(15, 23, 42, 0.15);
  transform: translateY(-2px);
}

.badges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.badge {
  font-size: 0.75rem;
  font-weight: 700;
  padding: 3px 9px;
  border-radius: 999px;
  background: #eff6ff;
  color: var(--primary-dark);
  text-transform: uppercase;
}

.badge.uf { background: #ecfdf5; color: #065f46; }

.card h2 {
  font-size: 1.1rem;
  line-height: 1.35;
}

.card h2 a { color: var(--text); }
.card h2 a:hover { color: var(--primary); }

.meta-list {
  list-style: none;
  font-size: 0.9rem;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.card-footer {
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.85rem;
}

.article-box {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 28px;
  margin-bottom: 24px;
}

.breadcrumb {
  font-size: 0.88rem;
  color: var(--muted);
  margin-bottom: 14px;
}

.article-box h1 {
  font-size: 1.75rem;
  line-height: 1.25;
  margin: 10px 0 18px;
}

.specs-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 12px;
  margin: 20px 0;
}

.spec-item {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px 14px;
}

.spec-item span.label {
  display: block;
  font-size: 0.76rem;
  text-transform: uppercase;
  color: var(--muted);
  font-weight: 700;
}

.spec-item strong {
  font-size: 0.98rem;
  color: var(--text);
}

.resumo-texto {
  font-size: 1.06rem;
  margin: 18px 0 24px;
  color: #1e293b;
}

.actions-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 16px;
}

.btn {
  display: inline-block;
  padding: 11px 18px;
  border-radius: 8px;
  font-weight: 700;
  text-decoration: none !important;
}

.btn-primary { background: var(--primary); color: #fff !important; }
.btn-primary:hover { background: var(--primary-dark); }
.btn-telegram { background: var(--telegram); color: #fff !important; }
.btn-affiliate { background: var(--green); color: #fff !important; }

.promo-box {
  background: linear-gradient(135deg, #ecfdf5 0%, #eff6ff 100%);
  border: 1px solid #bfdbfe;
  border-radius: var(--radius);
  padding: 20px;
  margin-top: 24px;
}

.promo-box h3 { font-size: 1.1rem; margin-bottom: 6px; }
.promo-box p { color: var(--muted); font-size: 0.94rem; margin-bottom: 12px; }

.related {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 22px;
  margin-bottom: 36px;
}

.related h2 { font-size: 1.15rem; margin-bottom: 12px; }
.related ul { padding-left: 18px; display: flex; flex-direction: column; gap: 8px; }

footer.site-footer {
  border-top: 1px solid var(--border);
  padding: 24px 0 36px;
  text-align: center;
  color: var(--muted);
  font-size: 0.88rem;
}

.empty-state {
  background: var(--surface);
  border: 1px dashed var(--border);
  border-radius: var(--radius);
  padding: 36px 20px;
  text-align: center;
  color: var(--muted);
  margin-bottom: 36px;
}

@media (max-width: 720px) {
  .filters { grid-template-columns: 1fr; }
  header.topbar h1 { font-size: 1.5rem; }
  .article-box { padding: 20px; }
}
"""
    (DOCS_DIR / "style.css").write_text(css, encoding="utf-8")


def _render_pagina_artigo(artigo: Dict[str, Any], recentes: List[Dict[str, Any]]) -> str:
    site_url = _site_url()
    slug = artigo["slug"]
    url_canonica = f"{site_url}/concursos/{slug}.html"

    titulo = _esc(artigo.get("titulo"), "Concurso Público")
    orgao = _esc(artigo.get("orgao"))
    estado = _esc(artigo.get("estado"))
    vagas = _esc(artigo.get("vagas"))
    salario = _esc(artigo.get("salario"))
    escolaridade = _esc(artigo.get("escolaridade"))
    categoria = _esc(artigo.get("categoria"), "Concursos")
    resumo = _esc(artigo.get("resumo_curto"), artigo.get("titulo", ""))
    fonte = _esc(artigo.get("fonte"), "Fonte Oficial")
    link_fonte = html.escape(artigo.get("link_fonte") or "#", quote=True)
    publicado_iso = _esc(artigo.get("publicado_em"), datetime.now(timezone.utc).strftime("%Y-%m-%d"))

    seo_title = f"{orgao} ({estado}): {vagas}, Salário {salario} | Radar Concursos"
    meta_desc = f"Edital e atualização: {artigo.get('titulo', '')}. Órgão: {artigo.get('orgao', '')}, Vagas: {artigo.get('vagas', '')}, Salário: {artigo.get('salario', '')}."
    meta_desc_esc = html.escape(meta_desc[:158], quote=True)

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "NewsArticle",
            "headline": artigo.get("titulo", ""),
            "datePublished": artigo.get("publicado_em") or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "description": meta_desc[:160],
            "author": {"@type": "Organization", "name": "Radar Concursos Brasil"},
            "publisher": {"@type": "Organization", "name": "Radar Concursos Brasil"},
            "mainEntityOfPage": url_canonica,
        },
        ensure_ascii=False,
    )

    oferta = obter_oferta_afiliado(artigo.get("categoria"), src_tag="site_artigo")
    if oferta:
        bloco_afiliado = f"""
      <div class="promo-box">
        <h3>📚 {_esc(oferta["titulo"])}</h3>
        <p>Prepare-se com foco na área <strong>{categoria}</strong> e aumente suas chances de aprovação.</p>
        <a class="btn btn-affiliate" href="{html.escape(oferta["url"], quote=True)}" target="_blank" rel="noopener sponsored">{_esc(oferta["cta"])} →</a>
      </div>
"""
    else:
        bloco_afiliado = f"""
      <div class="promo-box">
        <h3>🔔 Receba novos editais em tempo real no Telegram</h3>
        <p>Nosso robô monitora concursos públicos no Brasil a cada 2 horas e envia alertas resumidos gratuitamente no canal <strong>{TELEGRAM_CHANNEL_HANDLE}</strong>.</p>
        <a class="btn btn-telegram" href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">Entrar no canal grátis →</a>
      </div>
"""

    relacionados_html = ""
    outros = [r for r in recentes if r.get("slug") != slug][:6]
    if outros:
        itens_li = "\n".join(
            f'          <li><a href="{html.escape(r["slug"], quote=True)}.html">{_esc(r.get("titulo"))}</a> <small>({_esc(r.get("estado"))} · {_esc(r.get("categoria"), "Concursos")})</small></li>'
            for r in outros
        )
        relacionados_html = f"""
    <section class="related">
      <h2>Outros concursos recentes</h2>
      <ul>
{itens_li}
      </ul>
    </section>
"""

    faq_itens = [
        (
            f"Qual o salário do concurso {artigo.get('orgao', 'anunciado')}?",
            f"A remuneração informada para este edital é: {artigo.get('salario', 'Não informado')}. Confira o edital oficial no link da matéria para verificar adicionais e benefícios.",
        ),
        (
            f"Quantas vagas estão previstas no concurso {artigo.get('orgao', '')}?",
            f"O edital prevê {artigo.get('vagas', 'Não informado')} na área {artigo.get('categoria', 'Concursos')} ({artigo.get('estado', 'Brasil')}).",
        ),
        (
            "Qual a escolaridade exigida para participar?",
            f"O nível de escolaridade informado é: {artigo.get('escolaridade', 'Não informado')}.",
        ),
        (
            "Como receber alertas de novos concursos parecidos?",
            f"Entre gratuitamente no canal oficial do Radar Concursos Brasil no Telegram ({TELEGRAM_CHANNEL_HANDLE}) para receber novos editais a cada 2 horas.",
        ),
    ]

    faq_schema = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": pergunta,
                    "acceptedAnswer": {"@type": "Answer", "text": resposta},
                }
                for pergunta, resposta in faq_itens
            ],
        },
        ensure_ascii=False,
    )

    faq_html = "\n".join(
        f"""        <details style="margin:10px 0;padding:12px 14px;background:var(--bg);border:1px solid var(--border);border-radius:8px;">
          <summary style="cursor:pointer;font-weight:700;">{html.escape(p)}</summary>
          <p style="margin-top:8px;color:var(--muted);">{html.escape(r)}</p>
        </details>"""
        for p, r in faq_itens
    )

    uf_slug = gerar_slug(artigo.get("estado") or "nacional", max_len=20)
    area_slug = gerar_slug(artigo.get("categoria") or "concursos", max_len=30)
    og_image_url = f"{site_url}/og-banner.svg"

    artigo_seo_raw = (artigo.get("artigo_seo") or "").strip()
    if artigo_seo_raw:
        paragrafos = [p.strip() for p in artigo_seo_raw.split("\n") if p.strip()]
    else:
        paragrafos = [
            f"O concurso ou processo seletivo promovido por {artigo.get('orgao', 'este órgão')} ({artigo.get('estado', 'Brasil')}) representa uma excelente oportunidade para quem busca estabilidade na área {artigo.get('categoria', 'pública')}. As informações preliminares destacam {artigo.get('vagas', 'vagas previstas')} com remuneração de {artigo.get('salario', 'acordo com o edital')} e exigência de {artigo.get('escolaridade', 'escolaridade conforme o cargo')}.",
            f"Para aumentar suas chances de aprovação em editais da área {artigo.get('categoria', 'de concursos públicos')}, recomenda-se iniciar os estudos pelas disciplinas de maior peso — como Língua Portuguesa, Raciocínio Lógico, Informática e conhecimentos específicos do cargo — resolvendo questões recentes da banca organizadora e acompanhando o cronograma oficial no link da matéria.",
        ]
    corpo_artigo_html = "\n".join(
        f'      <p class="resumo-texto">{html.escape(p)}</p>' for p in paragrafos
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{seo_title}</title>
  <meta name="description" content="{meta_desc_esc}">
  <meta name="google-site-verification" content="TRA2swagJFm_AEaFS_9gH0sJFUzVpuoLsl7biK9So5g" />
  <link rel="canonical" href="{url_canonica}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{seo_title}">
  <meta property="og:description" content="{meta_desc_esc}">
  <meta property="og:url" content="{url_canonica}">
  <meta property="og:image" content="{og_image_url}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{seo_title}">
  <meta name="twitter:description" content="{meta_desc_esc}">
  <meta name="twitter:image" content="{og_image_url}">
  <link rel="alternate" type="application/rss+xml" title="Radar Concursos Brasil RSS" href="{site_url}/feed.xml">
  <link rel="stylesheet" href="../style.css">
  <script type="application/ld+json">{json_ld}</script>
  <script type="application/ld+json">{faq_schema}</script>{_render_analytics_snippet()}
</head>
<body>
  <header class="topbar">
    <div class="container">
      <h1><a href="../index.html">🚨 Radar Concursos Brasil</a></h1>
      <p class="subtitle">Monitoramento automático de novos editais e concursos públicos em todo o Brasil.</p>
      <a class="cta-telegram" href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">📲 Receber alertas no Telegram ({TELEGRAM_CHANNEL_HANDLE})</a>
    </div>
  </header>

  <main class="container">
    <article class="article-box">
      <div class="breadcrumb"><a href="../index.html">Início</a> › <a href="../areas/{area_slug}.html">{categoria}</a> › <a href="../estados/{uf_slug}.html">{estado}</a></div>
      <div class="badges">
        <span class="badge"><a href="../areas/{area_slug}.html" style="color:inherit;">{categoria}</a></span>
        <span class="badge uf"><a href="../estados/{uf_slug}.html" style="color:inherit;">{estado}</a></span>
      </div>
      <h1>{titulo}</h1>

      <div class="specs-grid">
        <div class="spec-item"><span class="label">Órgão</span><strong>{orgao}</strong></div>
        <div class="spec-item"><span class="label">Estado</span><strong>{estado}</strong></div>
        <div class="spec-item"><span class="label">Vagas</span><strong>{vagas}</strong></div>
        <div class="spec-item"><span class="label">Salário</span><strong>{salario}</strong></div>
        <div class="spec-item"><span class="label">Escolaridade</span><strong>{escolaridade}</strong></div>
        <div class="spec-item"><span class="label">Atualizado em</span><strong>{publicado_iso}</strong></div>
      </div>

      <p class="resumo-texto"><strong>Resumo rápido:</strong> {resumo}</p>
{corpo_artigo_html}

      <div class="actions-row">
        <a class="btn btn-primary" href="{link_fonte}" target="_blank" rel="noopener">📄 Ler matéria completa ({fonte})</a>
        <a class="btn btn-telegram" href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">📲 Entrar no canal do Telegram</a>
      </div>
{bloco_afiliado}
      <section style="margin-top:26px;">
        <h2 style="font-size:1.2rem;margin-bottom:10px;">Perguntas Frequentes sobre este concurso</h2>
{faq_html}
      </section>
    </article>
{relacionados_html}
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>Radar Concursos Brasil · Atualizado automaticamente a cada 2 horas · <a href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">{TELEGRAM_CHANNEL_HANDLE}</a> · <a href="../feed.xml">RSS</a></p>
    </div>
  </footer>
</body>
</html>
"""


REVIEWS_CURSOS = [
    {
        "slug": "reset-concursos-vale-a-pena",
        "nome": "RESET Concursos",
        "titulo_seo": "RESET Concursos Vale a Pena em 2026? Análise Completa para Carreiras Policiais",
        "meta_desc": "Veja se a mentoria RESET Concursos vale a pena para PM, PC, PF, PRF e Guarda Municipal. Para quem é indicada, como funciona na Hotmart e link oficial.",
        "categoria": "Carreiras Policiais",
        "hotlink": "https://go.hotmart.com/V108889209F",
        "cta": "Acessar página oficial do RESET Concursos →",
        "paragrafos": [
            "Quem estuda para concursos policiais — como Polícia Militar (PM), Polícia Civil (PC), Polícia Federal (PF), PRF e Guardas Municipais — costuma enfrentar o mesmo obstáculo: excesso de PDFs longos sem um cronograma claro do que priorizar até a data da prova.",
            "A mentoria RESET Concursos foi estruturada justamente para organizar a rotina de estudos com foco em carreiras policiais, trazendo direcionamento prático para quem está começando do zero ou já estuda há meses sem evoluir nos simulados.",
            "A inscrição é processada diretamente pela plataforma Hotmart, que oferece ambiente seguro de pagamento, acesso imediato após a confirmação e garantia legal prevista na página oficial do produtor. Antes de comprar, vale conferir o conteúdo programático atualizado e o prazo de acesso diretamente no site oficial."
        ],
        "para_quem": [
            "Candidatos focados em PM, PC, PF, PRF, Polícia Penal ou Guarda Municipal;",
            "Quem precisa de organização de ciclos de estudo e revisão dirigida;",
            "Quem quer parar de perder tempo montando cronograma do zero."
        ],
        "faq": [
            ("O RESET Concursos é vendido pela Hotmart?", "Sim. O acesso e o pagamento são gerenciados pela Hotmart, com liberação imediata após aprovação."),
            ("Serve para quem está começando do zero?", "Sim, a proposta da mentoria é justamente estruturar a base e o ritmo de estudos para carreiras policiais."),
            ("Onde vejo o valor atualizado e a garantia?", "Os valores, bônus e condições de garantia ficam sempre atualizados na página oficial do produtor na Hotmart.")
        ]
    },
    {
        "slug": "academia-de-portugues-vale-a-pena",
        "nome": "Academia de Português",
        "titulo_seo": "Academia de Português para Concursos Vale a Pena em 2026? Análise Completa",
        "meta_desc": "Descubra se a Academia de Português para Concursos vale a pena. Avaliação 4.9★ na Hotmart, para quais editais serve (Prefeituras, Tribunais, Bancos) e acesso oficial.",
        "categoria": "Língua Portuguesa",
        "hotlink": "https://go.hotmart.com/J108889360Q",
        "cta": "Acessar página oficial da Academia de Português →",
        "paragrafos": [
            "Em praticamente 100% dos concursos públicos no Brasil — de Prefeituras e cargos administrativos até Tribunais (como TJ-SP) e bancos — Língua Portuguesa é a disciplina com maior peso ou o principal critério de eliminação.",
            "A Academia de Português é um dos treinamentos mais bem avaliados na Hotmart (nota média 4.9★), voltado para descomplicar interpretação de texto, gramática aplicada e resolução de questões das principais bancas (FCC, FGV, Vunesp, Cebraspe e bancas municipais).",
            "Por ser uma matéria transversal, dominar Português aumenta sua pontuação em qualquer edital que você decidir prestar ao longo do ano. Todo o acesso é feito pela Hotmart com pagamento seguro e garantia conforme as regras exibidas na página oficial."
        ],
        "para_quem": [
            "Candidatos de Prefeituras, Tribunais, Bancos e áreas Administrativas;",
            "Quem trava em interpretação de texto, crase, concordância e sintaxe;",
            "Quem busca uma base sólida em Português que serve para múltiplos concursos."
        ],
        "faq": [
            ("A Academia de Português serve para bancas como Vunesp, FGV e Cebraspe?", "Sim, o domínio da gramática e interpretação aplicada ajuda a elevar o índice de acertos em qualquer banca organizadora."),
            ("Como funciona o acesso ao curso?", "A matrícula é feita pela Hotmart com acesso online imediato para assistir do computador ou celular."),
            ("Onde conferir o conteúdo completo e o preço atual?", "Basta clicar no botão oficial acima para ver a grade completa, depoimentos de alunos e condições atuais.")
        ]
    }
]


def _render_review_curso(review: Dict[str, Any]) -> str:
    site_url = _site_url()
    og_image_url = f"{site_url}/og-banner.svg"
    url_canonica = f"{site_url}/reviews/{review['slug']}.html"

    paragrafos_html = "\n".join(
        f'      <p class="resumo-texto">{html.escape(p)}</p>' for p in review["paragrafos"]
    )
    lista_para_quem = "\n".join(
        f"        <li>{html.escape(item)}</li>" for item in review["para_quem"]
    )
    faq_html = "\n".join(
        f"""        <details style="margin:10px 0;padding:12px 14px;background:var(--bg);border:1px solid var(--border);border-radius:8px;">
          <summary style="cursor:pointer;font-weight:700;">{html.escape(p)}</summary>
          <p style="margin-top:8px;color:var(--muted);">{html.escape(r)}</p>
        </details>"""
        for p, r in review["faq"]
    )
    faq_schema = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": p,
                    "acceptedAnswer": {"@type": "Answer", "text": r},
                }
                for p, r in review["faq"]
            ],
        },
        ensure_ascii=False,
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(review["titulo_seo"])} | Radar Concursos Brasil</title>
  <meta name="description" content="{html.escape(review["meta_desc"], quote=True)}">
  <meta name="google-site-verification" content="TRA2swagJFm_AEaFS_9gH0sJFUzVpuoLsl7biK9So5g" />
  <link rel="canonical" href="{url_canonica}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{html.escape(review["titulo_seo"])}">
  <meta property="og:description" content="{html.escape(review["meta_desc"], quote=True)}">
  <meta property="og:url" content="{url_canonica}">
  <meta property="og:image" content="{og_image_url}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="stylesheet" href="../style.css">
  <script type="application/ld+json">{faq_schema}</script>{_render_analytics_snippet()}
</head>
<body>
  <header class="topbar">
    <div class="container">
      <h1><a href="../index.html">🚨 Radar Concursos Brasil</a></h1>
      <p class="subtitle">Análises e guias de preparação para concursos públicos no Brasil.</p>
      <a class="cta-telegram" href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">📲 Receber alertas no Telegram ({TELEGRAM_CHANNEL_HANDLE})</a>
    </div>
  </header>

  <main class="container">
    <article class="article-box">
      <div class="breadcrumb"><a href="../index.html">Início</a> › <a href="../cursos.html">Cursos Recomendados</a> › {html.escape(review["nome"])}</div>
      <div class="badges">
        <span class="badge">{html.escape(review["categoria"])}</span>
        <span class="badge uf">Guia 2026</span>
      </div>
      <h1>{html.escape(review["titulo_seo"])}</h1>

{paragrafos_html}

      <h2 style="font-size:1.2rem;margin:20px 0 10px;">Para quem é indicado</h2>
      <ul style="padding-left:20px;margin-bottom:22px;color:#1e293b;display:flex;flex-direction:column;gap:6px;">
{lista_para_quem}
      </ul>

      <div class="promo-box">
        <h3>🎯 Quer conferir o conteúdo completo e o valor atualizado?</h3>
        <p>Acesse a página oficial na Hotmart para verificar grade de aulas, bônus e garantia. <em>(Link de parceiro afiliado — você não paga nada a mais por isso.)</em></p>
        <a class="btn btn-affiliate" href="{html.escape(adicionar_rastreamento_url(review["hotlink"], f"review_{review['slug'][:20]}"), quote=True)}" target="_blank" rel="noopener sponsored">{html.escape(review["cta"])}</a>
      </div>

      <section style="margin-top:26px;">
        <h2 style="font-size:1.2rem;margin-bottom:10px;">Perguntas Frequentes</h2>
{faq_html}
      </section>
    </article>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>Radar Concursos Brasil · <a href="../cursos.html">Ver todos os cursos</a> · <a href="../index.html">Editais abertos</a> · <a href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">{TELEGRAM_CHANNEL_HANDLE}</a></p>
    </div>
  </footer>
</body>
</html>
"""


def _render_pagina_cursos() -> str:
    """Gera página dedicada docs/cursos.html com vitrine dos cursos afiliados (Hotmart + Amazon)."""
    site_url = _site_url()
    og_image_url = f"{site_url}/og-banner.svg"
    url_canonica = f"{site_url}/cursos.html"

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Melhores Cursos e Materiais para Concursos Públicos (2026) | Radar Concursos Brasil</title>
  <meta name="description" content="Seleção dos melhores cursos preparatórios, mentorias e apostilas atualizadas para concursos públicos no Brasil em 2026.">
  <meta name="google-site-verification" content="TRA2swagJFm_AEaFS_9gH0sJFUzVpuoLsl7biK9So5g" />
  <link rel="canonical" href="{url_canonica}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="Melhores Cursos e Materiais para Concursos Públicos (2026)">
  <meta property="og:description" content="Preparatórios recomendados para Carreiras Policiais, Língua Portuguesa, Prefeituras, Tribunais e Saúde.">
  <meta property="og:url" content="{url_canonica}">
  <meta property="og:image" content="{og_image_url}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="stylesheet" href="style.css">{_render_analytics_snippet()}
</head>
<body>
  <header class="topbar">
    <div class="container">
      <h1><a href="index.html">🚨 Radar Concursos Brasil</a></h1>
      <p class="subtitle">Cursos preparatórios, mentorias e apostilas recomendadas para acelerar sua aprovação.</p>
      <div class="actions-row" style="margin-top:16px;">
        <a class="cta-telegram" style="margin-top:0;" href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">📲 Entrar no canal do Telegram ({TELEGRAM_CHANNEL_HANDLE})</a>
        <a class="btn btn-primary" href="index.html">📋 Ver editais abertos</a>
      </div>
    </div>
  </header>

  <main class="container">
    <div class="breadcrumb"><a href="index.html">Início</a> › Cursos e Materiais Recomendados</div>

    <section class="grid">
      <article class="card">
        <div class="badges">
          <span class="badge">Carreiras Policiais</span>
          <span class="badge uf">Mentoria</span>
        </div>
        <h2>RESET Concursos — Preparação para Carreiras Policiais</h2>
        <p style="color:var(--muted);font-size:0.95rem;">Mentoria estruturada focada em concursos policiais (PM, PC, PF, PRF e Guarda Municipal), com método direto para sair do zero até a aprovação. <a href="reviews/reset-concursos-vale-a-pena.html"><strong>Ler análise completa →</strong></a></p>
        <div class="card-footer">
          <span>Acesso imediato · Hotmart</span>
          <a class="btn btn-affiliate" style="padding:8px 14px;font-size:0.88rem;" href="https://go.hotmart.com/V108889209F?src=site_cursos" target="_blank" rel="noopener sponsored">Conhecer curso →</a>
        </div>
      </article>

      <article class="card">
        <div class="badges">
          <span class="badge">Todos os Concursos</span>
          <span class="badge uf">Nota 4.9★</span>
        </div>
        <h2>Academia de Português para Concursos</h2>
        <p style="color:var(--muted);font-size:0.95rem;">Língua Portuguesa cai em praticamente 100% dos editais (Prefeituras, Tribunais, Bancários e Administrativos). Curso completo focado em gabaritar a matéria que mais elimina candidatos. <a href="reviews/academia-de-portugues-vale-a-pena.html"><strong>Ler análise completa →</strong></a></p>
        <div class="card-footer">
          <span>Acesso imediato · Hotmart</span>
          <a class="btn btn-affiliate" style="padding:8px 14px;font-size:0.88rem;" href="https://go.hotmart.com/J108889360Q?src=site_cursos" target="_blank" rel="noopener sponsored">Conhecer curso →</a>
        </div>
      </article>

      <article class="card">
        <div class="badges">
          <span class="badge">Apostilas &amp; Livros</span>
          <span class="badge uf">Amazon Brasil</span>
        </div>
        <h2>Vade Mecum e Apostilas Atualizadas (2026)</h2>
        <p style="color:var(--muted);font-size:0.95rem;">Seleção das apostilas impressas e livros de questões comentadas mais bem avaliados na Amazon para Prefeituras, Saúde, Educação e Área Fiscal.</p>
        <div class="card-footer">
          <span>Entrega rápida · Amazon</span>
          <a class="btn btn-primary" style="padding:8px 14px;font-size:0.88rem;" href="https://www.amazon.com.br/s?k=apostila+concurso+publico+atualizada&tag=achadinhos731-20" target="_blank" rel="noopener sponsored">Ver na Amazon →</a>
        </div>
      </article>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>Radar Concursos Brasil · Links de parceiros afiliados · <a href="index.html">Editais abertos</a> · <a href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">{TELEGRAM_CHANNEL_HANDLE}</a></p>
    </div>
  </footer>
</body>
</html>
"""


def _render_index(artigos: List[Dict[str, Any]]) -> str:
    site_url = _site_url()
    estados = sorted({(a.get("estado") or "Não informado").strip() for a in artigos if a.get("estado")})
    categorias = sorted({(a.get("categoria") or "Outros").strip() for a in artigos if a.get("categoria")})

    opcoes_estados = "\n".join(
        f'        <option value="{html.escape(e, quote=True)}">{html.escape(e)}</option>'
        for e in estados
    )
    opcoes_categorias = "\n".join(
        f'        <option value="{html.escape(c, quote=True)}">{html.escape(c)}</option>'
        for c in categorias
    )

    if artigos:
        cards = []
        for a in artigos:
            slug = html.escape(a["slug"], quote=True)
            titulo = _esc(a.get("titulo"))
            orgao = _esc(a.get("orgao"))
            estado = _esc(a.get("estado"))
            vagas = _esc(a.get("vagas"))
            salario = _esc(a.get("salario"))
            categoria = _esc(a.get("categoria"), "Concursos")
            data_pub = _esc(a.get("publicado_em"), "")
            cards.append(
                f"""      <article class="card" data-estado="{html.escape(a.get('estado') or '', quote=True)}" data-categoria="{html.escape(a.get('categoria') or '', quote=True)}" data-busca="{html.escape((a.get('titulo','') + ' ' + a.get('orgao','') + ' ' + a.get('estado','')).lower(), quote=True)}">
        <div class="badges">
          <span class="badge">{categoria}</span>
          <span class="badge uf">{estado}</span>
        </div>
        <h2><a href="concursos/{slug}.html">{titulo}</a></h2>
        <ul class="meta-list">
          <li>🏛 <strong>Órgão:</strong> {orgao}</li>
          <li>🎯 <strong>Vagas:</strong> {vagas}</li>
          <li>💰 <strong>Salário:</strong> {salario}</li>
        </ul>
        <div class="card-footer">
          <span>{data_pub}</span>
          <a href="concursos/{slug}.html">Ver detalhes →</a>
        </div>
      </article>"""
            )
        grid_html = f'<section class="grid" id="lista-concursos">\n' + "\n".join(cards) + "\n    </section>"
    else:
        grid_html = """    <div class="empty-state">
      <h2>Monitoramento ativo!</h2>
      <p>Os próximos editais coletados pelo robô aparecerão automaticamente aqui e no nosso canal do Telegram.</p>
    </div>"""

    atualizado_em = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Radar Concursos Brasil — Novos Editais, Vagas e Salários Hoje</title>
  <meta name="description" content="Acompanhe os novos editais de concursos públicos no Brasil atualizados a cada 2 horas. Vagas, salários, escolaridade e alertas grátis no Telegram.">
  <meta name="google-site-verification" content="TRA2swagJFm_AEaFS_9gH0sJFUzVpuoLsl7biK9So5g" />
  <link rel="canonical" href="{site_url}/">
  <meta property="og:type" content="website">
  <meta property="og:title" content="Radar Concursos Brasil — Novos Editais e Vagas">
  <meta property="og:description" content="Monitoramento automático de concursos públicos no Brasil com alertas em tempo real no Telegram.">
  <meta property="og:url" content="{site_url}/">
  <link rel="stylesheet" href="style.css">{_render_analytics_snippet()}
</head>
<body>
  <header class="topbar">
    <div class="container">
      <h1>🚨 Radar Concursos Brasil</h1>
      <p class="subtitle">Novos editais, vagas e salários de concursos públicos no Brasil — atualizado automaticamente a cada 2 horas.</p>
      <div class="actions-row" style="margin-top:16px;">
        <a class="cta-telegram" style="margin-top:0;" href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">📲 Entrar no canal de alertas no Telegram ({TELEGRAM_CHANNEL_HANDLE})</a>
        <a class="btn btn-affiliate" href="cursos.html">📚 Cursos Recomendados (2026)</a>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="filters" aria-label="Filtros de concursos">
      <input type="search" id="filtro-busca" placeholder="Buscar por órgão, cargo, cidade ou estado...">
      <select id="filtro-estado">
        <option value="">Todos os estados</option>
{opcoes_estados}
      </select>
      <select id="filtro-categoria">
        <option value="">Todas as áreas</option>
{opcoes_categorias}
      </select>
    </section>

    {grid_html}
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>Radar Concursos Brasil · Última atualização: {atualizado_em} · <a href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">{TELEGRAM_CHANNEL_HANDLE}</a> · <a href="sitemap.xml">Sitemap</a></p>
    </div>
  </footer>

  <script>
    (function() {{
      const busca = document.getElementById('filtro-busca');
      const estado = document.getElementById('filtro-estado');
      const categoria = document.getElementById('filtro-categoria');
      const cards = Array.from(document.querySelectorAll('#lista-concursos .card'));

      function filtrar() {{
        const q = (busca.value || '').trim().toLowerCase();
        const uf = estado.value;
        const cat = categoria.value;
        cards.forEach(card => {{
          const matchQ = !q || (card.dataset.busca || '').includes(q);
          const matchUf = !uf || card.dataset.estado === uf;
          const matchCat = !cat || card.dataset.categoria === cat;
          card.style.display = (matchQ && matchUf && matchCat) ? '' : 'none';
        }});
      }}

      if (busca && estado && categoria) {{
        busca.addEventListener('input', filtrar);
        estado.addEventListener('change', filtrar);
        categoria.addEventListener('change', filtrar);
      }}
    }})();
  </script>
</body>
</html>
"""


def _render_hub(
    titulo_hub: str,
    descricao_hub: str,
    url_canonica: str,
    artigos_filtrados: List[Dict[str, Any]],
    categoria_oferta: str = "",
) -> str:
    site_url = _site_url()
    oferta = obter_oferta_afiliado(categoria_oferta or None, src_tag="site_hub")
    bloco_oferta = ""
    if oferta and oferta.get("url"):
        bloco_oferta = f"""
    <div class="promo-box" style="margin-bottom:24px;">
      <h3>📚 {_esc(oferta["titulo"])}</h3>
      <p>Prepare-se com materiais focados nos editais mais recentes.</p>
      <a class="btn btn-affiliate" href="{html.escape(oferta["url"], quote=True)}" target="_blank" rel="noopener sponsored">{_esc(oferta["cta"])} →</a>
    </div>
"""

    cards = []
    for a in artigos_filtrados:
        slug = html.escape(a["slug"], quote=True)
        cards.append(
            f"""      <article class="card">
        <div class="badges">
          <span class="badge">{_esc(a.get("categoria"), "Concursos")}</span>
          <span class="badge uf">{_esc(a.get("estado"))}</span>
        </div>
        <h2><a href="../concursos/{slug}.html">{_esc(a.get("titulo"))}</a></h2>
        <ul class="meta-list">
          <li>🏛 <strong>Órgão:</strong> {_esc(a.get("orgao"))}</li>
          <li>🎯 <strong>Vagas:</strong> {_esc(a.get("vagas"))}</li>
          <li>💰 <strong>Salário:</strong> {_esc(a.get("salario"))}</li>
        </ul>
        <div class="card-footer">
          <span>{_esc(a.get("publicado_em"), "")}</span>
          <a href="../concursos/{slug}.html">Ver detalhes →</a>
        </div>
      </article>"""
        )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(titulo_hub)} | Radar Concursos Brasil</title>
  <meta name="description" content="{html.escape(descricao_hub, quote=True)}">
  <meta name="google-site-verification" content="TRA2swagJFm_AEaFS_9gH0sJFUzVpuoLsl7biK9So5g" />
  <link rel="canonical" href="{url_canonica}">
  <link rel="alternate" type="application/rss+xml" title="Radar Concursos Brasil RSS" href="{site_url}/feed.xml">
  <link rel="stylesheet" href="../style.css">{_render_analytics_snippet()}
</head>
<body>
  <header class="topbar">
    <div class="container">
      <h1><a href="../index.html">🚨 Radar Concursos Brasil</a></h1>
      <p class="subtitle">{html.escape(titulo_hub)}</p>
      <a class="cta-telegram" href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">📲 Receber alertas no Telegram ({TELEGRAM_CHANNEL_HANDLE})</a>
    </div>
  </header>

  <main class="container">
    <div class="breadcrumb"><a href="../index.html">Início</a> › {html.escape(titulo_hub)}</div>
{bloco_oferta}
    <section class="grid">
{chr(10).join(cards)}
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>Radar Concursos Brasil · <a href="../index.html">Todos os concursos</a> · <a href="../feed.xml">RSS</a> · <a href="{TELEGRAM_CHANNEL_URL}" target="_blank" rel="noopener">{TELEGRAM_CHANNEL_HANDLE}</a></p>
    </div>
  </footer>
</body>
</html>
"""


def _escrever_rss(artigos: List[Dict[str, Any]]) -> None:
    """Gera docs/feed.xml (RSS 2.0) para Pinterest Business, Feedly e agregadores."""
    site_url = _site_url()
    agora_rfc = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")

    itens_xml = []
    for a in artigos[:50]:
        link = f"{site_url}/concursos/{a['slug']}.html"
        titulo = html.escape(a.get("titulo") or "Concurso Público")
        desc = html.escape(
            f"Órgão: {a.get('orgao', 'Não informado')} | Estado: {a.get('estado', 'Não informado')} | "
            f"Vagas: {a.get('vagas', 'Não informado')} | Salário: {a.get('salario', 'Não informado')}. "
            f"{a.get('resumo_curto', '')}"
        )
        cat = html.escape(a.get("categoria") or "Concursos")
        itens_xml.append(
            f"""    <item>
      <title>{titulo}</title>
      <link>{link}</link>
      <guid isPermaLink="true">{link}</guid>
      <category>{cat}</category>
      <description>{desc}</description>
    </item>"""
        )

    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Radar Concursos Brasil — Novos Editais e Vagas</title>
    <link>{site_url}/</link>
    <atom:link href="{site_url}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>Novos editais de concursos públicos no Brasil atualizados automaticamente a cada 2 horas.</description>
    <language>pt-BR</language>
    <lastBuildDate>{agora_rfc}</lastBuildDate>
{chr(10).join(itens_xml)}
  </channel>
</rss>
"""
    (DOCS_DIR / "feed.xml").write_text(rss, encoding="utf-8")


def _escrever_sitemap_e_robots(
    artigos: List[Dict[str, Any]],
    hub_urls: List[str],
) -> None:
    site_url = _site_url()
    hoje = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    urls = [
        f"  <url><loc>{site_url}/</loc><lastmod>{hoje}</lastmod><changefreq>hourly</changefreq><priority>1.0</priority></url>",
        f"  <url><loc>{site_url}/cursos.html</loc><lastmod>{hoje}</lastmod><changefreq>weekly</changefreq><priority>0.9</priority></url>",
    ]
    for rev in REVIEWS_CURSOS:
        urls.append(
            f"  <url><loc>{site_url}/reviews/{rev['slug']}.html</loc><lastmod>{hoje}</lastmod><changefreq>monthly</changefreq><priority>0.9</priority></url>"
        )
    for hub in hub_urls:
        urls.append(
            f"  <url><loc>{hub}</loc><lastmod>{hoje}</lastmod><changefreq>daily</changefreq><priority>0.9</priority></url>"
        )
    for a in artigos:
        slug = a["slug"]
        lastmod = a.get("publicado_em") or hoje
        urls.append(
            f"  <url><loc>{site_url}/concursos/{slug}.html</loc><lastmod>{lastmod}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>"
        )

    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    (DOCS_DIR / "sitemap.xml").write_text(sitemap, encoding="utf-8")

    robots = f"User-agent: *\nAllow: /\nSitemap: {site_url}/sitemap.xml\n"
    (DOCS_DIR / "robots.txt").write_text(robots, encoding="utf-8")


def gerar_site_completo(artigos: List[Dict[str, Any]]) -> None:
    """Reconstrói todo o site estático SEO (home, artigos, hubs por estado/área e RSS) em docs/."""
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    CONCURSOS_DIR.mkdir(parents=True, exist_ok=True)
    ESTADOS_DIR.mkdir(parents=True, exist_ok=True)
    AREAS_DIR.mkdir(parents=True, exist_ok=True)
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    ordenados = list(reversed(artigos))
    site_url = _site_url()

    _escrever_css()
    _escrever_og_banner_e_indexnow()
    (DOCS_DIR / "index.html").write_text(_render_index(ordenados), encoding="utf-8")
    (DOCS_DIR / "cursos.html").write_text(_render_pagina_cursos(), encoding="utf-8")
    for rev in REVIEWS_CURSOS:
        (REVIEWS_DIR / f"{rev['slug']}.html").write_text(_render_review_curso(rev), encoding="utf-8")

    por_estado: Dict[str, List[Dict[str, Any]]] = {}
    por_area: Dict[str, List[Dict[str, Any]]] = {}

    for artigo in ordenados:
        try:
            html_pagina = _render_pagina_artigo(artigo, ordenados)
            (CONCURSOS_DIR / f"{artigo['slug']}.html").write_text(html_pagina, encoding="utf-8")
            uf = (artigo.get("estado") or "Nacional").strip()
            cat = (artigo.get("categoria") or "Concursos").strip()
            por_estado.setdefault(uf, []).append(artigo)
            por_area.setdefault(cat, []).append(artigo)
        except Exception as exc:
            logger.warning("Erro ao gerar página SEO para '%s': %s", artigo.get("slug"), exc)

    hub_urls: List[str] = []
    for uf, lista in por_estado.items():
        uf_slug = gerar_slug(uf, max_len=20)
        url_hub = f"{site_url}/estados/{uf_slug}.html"
        hub_urls.append(url_hub)
        html_hub = _render_hub(
            titulo_hub=f"Concursos Abertos em {uf}",
            descricao_hub=f"Lista atualizada de editais e concursos públicos abertos em {uf}. Vagas, salários e alertas no Telegram.",
            url_canonica=url_hub,
            artigos_filtrados=lista,
        )
        (ESTADOS_DIR / f"{uf_slug}.html").write_text(html_hub, encoding="utf-8")

    for cat, lista in por_area.items():
        area_slug = gerar_slug(cat, max_len=30)
        url_hub = f"{site_url}/areas/{area_slug}.html"
        hub_urls.append(url_hub)
        html_hub = _render_hub(
            titulo_hub=f"Concursos na Área {cat}",
            descricao_hub=f"Editais e vagas recentes de concursos públicos na área {cat} em todo o Brasil.",
            url_canonica=url_hub,
            artigos_filtrados=lista,
            categoria_oferta=cat,
        )
        (AREAS_DIR / f"{area_slug}.html").write_text(html_hub, encoding="utf-8")

    _escrever_rss(ordenados)
    _escrever_sitemap_e_robots(ordenados, hub_urls)
    logger.info(
        "Site SEO gerado em %s (%d artigo(s), %d hub(s) de estado/área + feed.xml).",
        DOCS_DIR,
        len(ordenados),
        len(hub_urls),
    )
