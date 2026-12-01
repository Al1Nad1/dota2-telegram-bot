import time
from telegram.ext import ContextTypes
from d2_tb.config import Config, logger
from d2_tb.clients.opendota import OpenDotaClient
from d2_tb.rendering.scorecard import ScorecardRenderer
from d2_tb.storage.state import StateManager
from d2_tb.bot.handlers import build_pro_caption, build_personal_caption


class BackgroundJobs:
    """Periodic background polling jobs for Tier 1 pro & personal matches."""

    def __init__(self, state: StateManager, opendota: OpenDotaClient, renderer: ScorecardRenderer):
        self.state = state
        self.opendota = opendota
        self.renderer = renderer
        self.bot_start_time = int(time.time())

    async def check_pro_matches(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_ids = self.state.get_pro_chats()
        if not chat_ids:
            return

        filters = self.state.get_filters()
        recent = await self.opendota.get_recent_pro_matches()
        if not recent:
            return

        candidates = []
        for m in recent[:30]:
            mid = m.get("match_id")
            if not mid or self.state.is_pro_match_processed(mid):
                continue
            end_time = (m.get("start_time") or 0) + (m.get("duration") or 0)
            if end_time < self.bot_start_time:
                continue
            if await self.opendota.is_tier1_match(
                m, tournament_filters=filters["tournaments"], team_filters=filters["teams"]
            ):
                candidates.append(m)

        for m in reversed(candidates):
            mid = m["match_id"]
            logger.info(f"New Tier 1 match finished: {mid} ({m.get('league_name')})")
            details = await self.opendota.get_match_details(mid)
            if not details:
                continue
            try:
                photo = await self.renderer.render_match(details)
                for cid in chat_ids:
                    photo.seek(0)
                    lang = self.state.get_chat_lang(cid)
                    await context.bot.send_photo(chat_id=cid, photo=photo, caption=build_pro_caption(details, lang))
                self.state.mark_pro_match_processed(mid)
            except Exception as e:
                logger.error(f"Error rendering/sending pro match {mid}: {e}")

    async def check_personal_matches(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
            return
        chat_ids = self.state.get_personal_chats()
        if not chat_ids:
            return

        latest = await self.opendota.get_latest_personal_match(Config.PLAYER_ID)
        if not latest:
            return

        match_id = int(latest["match_id"])
        last_id = self.state.get_personal_last_match_id()
        if last_id is None:
            self.state.set_personal_last_match_id(match_id)
            logger.info(f"Initialized personal tracker: {match_id}")
            return

        if match_id != int(last_id):
            logger.info(f"New personal match: {match_id}")
            details = await self.opendota.get_match_details(match_id)
            if details:
                pid = int(Config.PLAYER_ID)
                photo = await self.renderer.render_match(details, highlight_player_id=pid)
                for cid in chat_ids:
                    photo.seek(0)
                    lang = self.state.get_chat_lang(cid)
                    await context.bot.send_photo(chat_id=cid, photo=photo, caption=build_personal_caption(details, pid, lang))
                self.state.set_personal_last_match_id(match_id)
