# Radar Concursos Bot

Bot em Python 100% automatizado via **GitHub Actions** para monitorar novos editais e notícias de concursos públicos no Brasil (G1 Concursos e PCI Concursos), estruturar os dados com a API do **Google Gemini** (`gemini-4-hydrogen`) e publicar resumos formatados em HTML no **Telegram**.

## Estrutura do Projeto

```text
radar-concursos-bot/
├── .github/workflows/radar.yml  # Automação a cada 2h + commit do histórico
├── data/enviados.json           # Controle de duplicidade (mantém últimos 500 links)
├── src/
│   ├── coletor.py               # Coleta via RSS (feedparser) e HTML (BeautifulSoup)
│   ├── processador.py           # Extração estruturada em JSON com Google Gemini
│   ├── telegram_sender.py       # Formatação HTML, botão da matéria e rodapé afiliado
│   └── main.py                  # Orquestração, limite de 5 itens/execução e --dry-run
├── .env.example
├── requirements.txt
└── README.md
```

## Como configurar os Secrets no GitHub

1. Crie um repositório no GitHub e envie os arquivos deste projeto.
2. No repositório, acesse **Settings** > **Secrets and variables** > **Actions**.
3. Clique em **New repository secret** e cadastre as variáveis abaixo:
   - `GEMINI_API_KEY`: sua chave gerada no [Google AI Studio](https://aistudio.google.com/apikey).
   - `TELEGRAM_BOT_TOKEN`: token do seu bot criado via `@BotFather` no Telegram.
   - `TELEGRAM_CHAT_ID`: identificador do canal ou grupo (ex.: `@meu_canal` ou `-1001234567890`). Lembre-se de adicionar o bot como administrador do canal.
   - `AFFILIATE_LINK` *(opcional)*: URL do seu link de afiliado exibido no rodapé das mensagens.
4. Em **Settings** > **Actions** > **General** > **Workflow permissions**, confirme que a permissão de leitura e escrita (**Read and write permissions**) está habilitada para que o workflow faça commit automático de `data/enviados.json`.
5. Para testar imediatamente, abra a aba **Actions** > **Radar Concursos Bot** > **Run workflow**.

## Teste Local (`--dry-run`)

```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env  # opcional para testar com GEMINI_API_KEY real

# Coleta e formata sem enviar ao Telegram e sem alterar data/enviados.json
python src/main.py --dry-run
```

> **Fallback automático:** caso a `GEMINI_API_KEY` não esteja configurada ou ocorra erro na API do Gemini, o bot envia um alerta simplificado contendo apenas o título e o link da matéria, garantindo que a execução continue sem interrupções.
