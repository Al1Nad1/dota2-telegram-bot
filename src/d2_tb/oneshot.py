import asyncio
import os
import time
from telegram import Bot
from d2_tb.config import Config, logger
from d2_tb.clients.opendota import OpenDotaClient
from d2_tb.rendering.scorecard import ScorecardRenderer
from d2_tb.storage.state import StateManager
from d2_tb.bot.handlers import build_pro_caption, build_personal_caption

# Alert on pro matches finished within the last 40 minutes (covers 30-min cron + buffer)
RECENT_WINDOW_SECONDS = 2400


async def run_oneshot() -> None:
    chat_id_raw = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not chat_id_raw:
        raise ValueError("Missing TELEGRAM_CHAT_ID environment variable for oneshot mode.")
    chat_id = int(chat_id_raw)

    # Optional comma-separated filters from environment/secrets
    env_tournaments = [x.strip() for x in os.getenv("TOURNAMENT_FILTERS", "").split(",") if x.strip()]
    env_teams = [x.strip() for x in os.getenv("TEAM_FILTERS", "").split(",") if x.strip()]

    state = StateManager()
    opendota = OpenDotaClient()
    renderer = ScorecardRenderer()
    bot = Bot(token=Config.TELEGRAM_TOKEN)

    try:
        filters = state.get_filters()
        tournament_filters = env_tournaments or filters["tournaments"]
        team_filters = env_teams or filters["teams"]

        # 1. Check Tier 1 Pro Matches
        now = int(time.time())
        recent = await opendota.get_recent_pro_matches()
        candidates = []
        for m in recent[:30]:
            mid = m.get("match_id")
            if not mid or state.is_pro_match_processed(mid):
                continue
            end_time = (m.get("start_time") or 0) + (m.get("duration") or 0)
            if end_time < (now - RECENT_WINDOW_SECONDS):
                continue
            if await opendota.is_tier1_match(
                m, tournament_filters=tournament_filters, team_filters=team_filters
            ):
                candidates.append(m)

        for m in reversed(candidates):
            mid = m["match_id"]
            logger.info(f"[Oneshot] Rendering Tier 1 match {mid}...")
            details = await opendota.get_match_details(mid)
            if not details:
                continue
            photo = await renderer.render_match(details)
            await bot.send_photo(chat_id=chat_id, photo=photo, caption=build_pro_caption(details))
            state.mark_pro_match_processed(mid)

        # 2. Check Personal Match
        if Config.PLAYER_ID and Config.PLAYER_ID.isdigit():
            latest = await opendota.get_latest_personal_match(Config.PLAYER_ID)
            if latest:
                mid = int(latest["match_id"])
                last_id = state.get_personal_last_match_id()
                if last_id is None:
                    state.set_personal_last_match_id(mid)
                    logger.info(f"[Oneshot] Initialized personal last_match_id={mid}")
                elif mid != int(last_id):
                    logger.info(f"[Oneshot] Rendering personal match {mid}...")
                    details = await opendota.get_match_details(mid)
                    if details:
                        pid = int(Config.PLAYER_ID)
                        photo = await renderer.render_match(details, highlight_player_id=pid)
                        await bot.send_photo(
                            chat_id=chat_id,
                            photo=photo,
                            caption=build_personal_caption(details, pid),
                        )
                        state.set_personal_last_match_id(mid)

        logger.info("[Oneshot] Check complete.")
    finally:
        await renderer.close()
        await opendota.close()


def main() -> None:
    asyncio.run(run_oneshot())


if __name__ == "__main__":
    main()
