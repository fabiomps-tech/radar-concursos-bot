# Radar Concursos Bot

Bot em Python 100% automatizado via **GitHub Actions** para monitorar novos editais e notícias de concursos públicos no Brasil (**PCI Concursos**), estruturar os dados e gerar artigos SEO com a API do **Google Gemini** (`gemini-3.5-flash-lite` com fallback para `gemini-4-hydrogen`), publicar alertas formatados em HTML no **Telegram** e manter um **site estático SEO no GitHub Pages** com notificação automática via **IndexNow**.

## Estrutura do Projeto

```text
radar-concursos-bot/
├── .github/workflows/radar.yml  # Automação a cada 2h + commit de data/ e docs/ + IndexNow
├── config/
│   └── afiliados.json           # Ofertas de afiliados por categoria (Hotmart + Amazon)
├── data/
│   ├── enviados.json            # Controle de duplicidade (mantém últimos 500 links)
│   └── artigos.json             # Base estruturada dos artigos SEO (mantém últimos 200)
├── docs/                        # Site estático SEO publicado no GitHub Pages
│   ├── index.html               # Home com filtros por busca, estado e área
│   ├── cursos.html              # Vitrine de cursos e materiais recomendados
│   ├── concursos/               # Páginas individuais com FAQPage + NewsArticle JSON-LD
│   ├── estados/                 # Hubs por UF
│   ├── areas/                   # Hubs por área
│   ├── reviews/                 # Páginas de review fundo de funil
│   ├── feed.xml                 # Feed RSS 2.0
│   ├── sitemap.xml              # Sitemap XML
│   └── robots.txt
├── src/
│   ├── coletor.py               # Coleta de editais recentes (PCI Concursos)
│   ├── processador.py           # Extração JSON + artigo SEO com Google Gemini
│   ├── afiliados.py             # Seleção de ofertas por categoria + rastreamento ?src= (Hotmart)
│   ├── telegram_sender.py       # Formatação HTML, botões inline e CTA de afiliado
│   ├── site_generator.py        # Gerador do site estático SEO + Analytics (GA4 / Cloudflare)
│   ├── indexnow.py              # Notificação rápida para Bing, DuckDuckGo e Yahoo
│   ├── reprocessar_seo.py       # Utilitário para enriquecer artigos sem texto SEO
│   └── main.py                  # Orquestração, limite de 5 itens/execução e --dry-run
├── .env.example
├── requirements.txt
└── README.md
```

## Como configurar os Secrets no GitHub

1. Acesse **Settings** > **Secrets and variables** > **Actions** no repositório.
2. Cadastre os secrets:
   - `GEMINI_API_KEY`: chave gerada no [Google AI Studio](https://aistudio.google.com/apikey).
   - `TELEGRAM_BOT_TOKEN`: token do bot criado via `@BotFather` no Telegram.
   - `TELEGRAM_CHAT_ID`: identificador do canal ou grupo (ex.: `@radar_concursos_brasil_br`).
   - `AFFILIATE_LINK` *(opcional)*: URL de fallback caso `config/afiliados.json` não tenha oferta.
   - `GA_MEASUREMENT_ID` *(opcional)*: ID do Google Analytics 4 (ex.: `G-XXXXXXXXXX`) — ativa medição de visitas e eventos de clique (`affiliate_click` e `telegram_click`).
   - `CF_BEACON_TOKEN` *(opcional)*: token gratuito do Cloudflare Web Analytics.
3. Em **Settings** > **Actions** > **General** > **Workflow permissions**, mantenha **Read and write permissions** habilitada para o commit automático de `data/` e `docs/`.

## Comandos Locais

```powershell
# Coleta e formata sem enviar ao Telegram e sem alterar data/
.\.venv\Scripts\python.exe src/main.py --dry-run

# Reprocessa artigos que ficaram sem artigo_seo e reconstrói docs/
.\.venv\Scripts\python.exe src/reprocessar_seo.py
```

## Rastreamento de Cliques (Hotmart)

Os links da Hotmart recebem automaticamente o parâmetro `?src=` conforme a origem do clique:
- `telegram`: posts no canal do Telegram
- `site_artigo`: páginas individuais de concursos
- `site_hub`: páginas de estado e área
- `site_cursos`: vitrine `cursos.html`
- `review_*`: páginas de review em `docs/reviews/`
