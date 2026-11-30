import os
from dotenv import load_dotenv
import logging

load_dotenv()

class Config:
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

    # Clean the ID to prevent errors (optional if only using Tier 1 pro tracker)
    _raw_id = os.getenv("TARGET_PLAYER_ID", "")
    PLAYER_ID = str(_raw_id).strip().replace('"', '').replace("'", "")

    POLL_INTERVAL = 60
    PRO_POLL_INTERVAL = 60  # Check for finished Tier 1 matches every 60s

    if not TELEGRAM_TOKEN:
        raise ValueError("Missing TELEGRAM_BOT_TOKEN in .env")

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)
