# Dota 2 Telegram Match Bot (D2-TB)

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)
![Playwright](https://img.shields.io/badge/Renderer-Playwright%20Chromium-2EAD33?logo=playwright&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram-Bot%20API-26A5E4?logo=telegram&logoColor=white)

A self-hostable Telegram bot that tracks **Tier 1 Dota 2 tournament matches** (via Liquipedia + OpenDota) and **personal matches**, automatically generating and sending a high-resolution Dota 2 broadcast-style post-match HUD scorecard after every game.

<p align="center">
  <img src="docs/preview.png" alt="Dota 2 Post-Match Scorecard Preview" width="100%" />
</p>

---

## Architecture

```mermaid
flowchart LR
    LP["Liquipedia API<br/>(Tier 1 Tournaments)"] --> PRO["Pro Match Tracker<br/>(60s Poll)"]
    OD["OpenDota API<br/>(/proMatches & /matches)"] --> PRO
    OD --> PER["Personal Tracker<br/>(60s Poll)"]
    PRO --> REN["Scorecard Renderer<br/>(Jinja2 + Playwright)"]
    PER --> REN
    REN --> TG["Telegram Bot<br/>(Scorecard PNG + Stats)"]
    ST[("state.json<br/>Subscriptions & Filters")] <--> PRO
    ST <--> PER
```

### Project Structure

```text
dota2-telegram-bot/
├── src/d2_tb/
│   ├── main.py                  # Application bootstrap & wiring
│   ├── config.py                # Environment & path configuration
│   ├── bot/
│   │   ├── handlers.py          # Telegram command handlers & captions
│   │   └── jobs.py              # 60s background polling jobs
│   ├── clients/
│   │   ├── liquipedia.py        # Liquipedia Tier 1 tournament API client
│   │   └── opendota.py          # OpenDota API client (pro & personal)
│   ├── rendering/
│   │   ├── assets.py            # Hero & item asset downloader/cache
│   │   ├── scorecard.py         # Persistent-browser Playwright renderer
│   │   └── templates/
│   │       └── scorecard.html   # Broadcast-style HUD HTML/CSS template
│   └── storage/
│       └── state.py             # Persistent JSON state manager
├── tests/
│   └── test_core.py             # Unit tests
├── docs/
│   └── preview.png              # Scorecard preview image
├── bot.py                       # Root convenience entrypoint
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── requirements.txt
```

---

## Features

| Feature | Details |
| :--- | :--- |
| **Tier 1 Pro Tracker** | Pulls active Tier 1 events from Liquipedia and polls OpenDota every **60s** so results arrive right after the Ancient falls. |
| **Team & Tournament Filters** | Subscribe to all Tier 1 games or filter by specific teams and tournaments. |
| **Personal Match Tracker** | Tracks your Steam32 `TARGET_PLAYER_ID` every **60s** and highlights your player card in gold. |
| **Broadcast HUD Scorecard** | `1280x740` @ 2x PNG with team logos, kill scores, duration, 10 player cards (items, neutral, Scepter/Shard, GPM/XPM, net worth, LH/DN), live SVG minimap + Tower Damage, ordered **Picks & Bans**, Total Gold bar, and aligned **Hero Damage + K/D/A**. |
| **Persistent State** | Stores subscriptions, filters, and processed match IDs in `state.json` so restarts never resend old matches. |

---

## Telegram Commands

### Tier 1 Pro Tournament Tracker
| Command | Description |
| :--- | :--- |
| `/pro_start` | Subscribe this chat to automatic Tier 1 match scorecards |
| `/pro_stop` | Unsubscribe from Tier 1 alerts |
| `/pro_latest` | Render and send the latest Tier 1 match immediately |
| `/tournaments` | List current Tier 1 tournaments from Liquipedia |
| `/filter_team <name>` | Filter matches by team (e.g. `/filter_team Liquid`) |
| `/filter_tournament <name>` | Filter matches by tournament (e.g. `/filter_tournament BLAST`) |
| `/filters` | View active team and tournament filters |
| `/clear_filters` | Reset all filters |

### Personal Match Tracker
| Command | Description |
| :--- | :--- |
| `/test` | Render and send your latest personal match |
| `/monitor` | Start automatic personal match tracking |
| `/stop_monitor` | Stop personal match alerts |

---

## Quick Start (Docker — Recommended)

1. **Clone the repository**
   ```bash
   git clone https://github.com/Al1Nad1/dota2-telegram-bot.git
   cd dota2-telegram-bot
   ```

2. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and fill in:
   - `TELEGRAM_BOT_TOKEN` — Create a bot via [@BotFather](https://t.me/BotFather)
   - `TARGET_PLAYER_ID` — Your Dota 2 Friend ID / Steam32 ID *(optional if only using Pro Tracker)*

3. **Create `state.json` and start the container**
   ```bash
   touch state.json
   docker compose up -d --build
   ```

4. **Manage the bot**
   ```bash
   docker compose logs -f   # View live logs
   docker compose down      # Stop the bot
   ```

### Updating to New Releases
When new features are pushed to this repository:
```bash
git pull origin main
docker compose up -d --build
```

---

## Free 24/7 Hosting via GitHub Actions (No Server / No Credit Card)

This repo includes [`.github/workflows/check_matches.yml`](.github/workflows/check_matches.yml), which checks for finished Tier 1 & personal matches every **5 minutes** for free on GitHub's runners:

1. Fork or clone this repository to your GitHub account.
2. Go to **Settings → Secrets and variables → Actions → New repository secret** and add:
   - `TELEGRAM_BOT_TOKEN` — Your bot token from [@BotFather](https://t.me/BotFather)
   - `TELEGRAM_CHAT_ID` — Your Telegram chat/user ID (get it from [@userinfobot](https://t.me/userinfobot))
   - `TARGET_PLAYER_ID` *(optional)* — Your Dota 2 Friend ID / Steam32 ID
   - `TEAM_FILTERS` *(optional)* — Comma-separated team names (e.g. `Liquid,Spirit`)
   - `TOURNAMENT_FILTERS` *(optional)* — Comma-separated tournament names (e.g. `BLAST,DreamLeague`)
3. Go to the **Actions** tab, enable workflows, and click **Run workflow** to test immediately.

*(You can migrate to Docker/VPS anytime later by disabling the workflow and running `docker compose up -d --build`.)*

---

## Local Python Setup (Without Docker)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env
# Edit .env with your token and player ID
python bot.py
```

---

## Roadmap

- [ ] Track multiple personal Steam32 IDs via Telegram commands
- [ ] Live Bo3/Bo5 series score tracking on pro match cards
- [ ] Optional hero/item stat comparison overlays

## License

MIT
