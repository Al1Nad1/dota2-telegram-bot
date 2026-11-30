import logging
import os
from pathlib import Path
from dotenv import load_dotenv

# Project root is two levels up from src/d2_tb/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

    # Optional Steam32 ID for personal match tracking
    _raw_id = os.getenv("TARGET_PLAYER_ID", "")
    PLAYER_ID = str(_raw_id).strip().replace('"', "").replace("'", "")

    POLL_INTERVAL = 60
    PRO_POLL_INTERVAL = 60

    ASSETS_DIR = PROJECT_ROOT / "assets"
    STATE_FILE = PROJECT_ROOT / "state.json"

    if not TELEGRAM_TOKEN:
        raise ValueError("Missing TELEGRAM_BOT_TOKEN in .env")


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("d2_tb")
