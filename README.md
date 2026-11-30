# Dota 2 Telegram Match Bot (D2-TB)

A Telegram bot that tracks **Tier 1 Dota 2 tournament matches** (via Liquipedia + OpenDota) and **personal matches**, automatically generating and sending a high-resolution Dota 2 post-match HUD scorecard image after every game.

## Features

- **Tier 1 Pro Tournament Tracker**
  - Identifies active Tier 1 tournaments from Liquipedia and polls OpenDota every 60 seconds for finished matches.
  - Supports filtering by **team** or **tournament** name.
  - Sends a scorecard right after each game in a series finishes.
- **Personal Match Tracker**
  - Monitors your `TARGET_PLAYER_ID` every 60 seconds and highlights your player card in gold.
- **Broadcast-Style Scorecard Image (`1280x740` @ 2x)**
  - Team logos, scores, tournament/mode badge, match duration, and `VICTORY` stamp.
  - All 10 players: level, hero portrait, net worth, LH/DN, GPM/XPM, 6 items, neutral item, and Aghanim's Scepter/Shard badges.
  - Live SVG minimap (remaining/destroyed towers & barracks) + Tower Damage.
  - Full Captain's Mode **Picks & Bans** draft order.
  - Total Gold bar, Hero Damage, and aligned K/D/A table.

---

## Telegram Commands

### Tier 1 Pro Tracker
- `/pro_start` — Subscribe chat to automatic Tier 1 match alerts
- `/pro_stop` — Unsubscribe from Tier 1 alerts
- `/pro_latest` — Fetch and render the latest Tier 1 match immediately
- `/tournaments` — List current Liquipedia Tier 1 tournaments
- `/filter_team <name>` — Only track matches with a specific team (e.g. `/filter_team Liquid`)
- `/filter_tournament <name>` — Only track a specific tournament (e.g. `/filter_tournament BLAST`)
- `/filters` — Show active filters
- `/clear_filters` — Reset all filters

### Personal Tracker
- `/test` — Render and send your latest personal match
- `/monitor` — Start automatic personal match tracking
- `/stop_monitor` — Stop personal match alerts

---

## Quick Start (Docker — Recommended)

1. **Clone the repository**
   ```bash
   git clone https://github.com/<your-username>/d2-tb.git
   cd d2-tb
   ```

2. **Create your `.env` file**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set:
   - `TELEGRAM_BOT_TOKEN` (from [@BotFather](https://t.me/BotFather))
   - `TARGET_PLAYER_ID` (your Dota 2 Friend ID / Steam32 ID, optional if you only want pro matches)

3. **Create an empty `state.json` and run with Docker Compose**
   ```bash
   touch state.json
   docker compose up -d --build
   ```

4. **Useful Docker commands**
   - View logs: `docker compose logs -f`
   - Stop bot: `docker compose down`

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

## License

MIT
