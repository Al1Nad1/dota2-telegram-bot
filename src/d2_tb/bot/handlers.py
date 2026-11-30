from telegram import Update
from telegram.ext import ContextTypes
from d2_tb.config import Config
from d2_tb.clients.opendota import OpenDotaClient
from d2_tb.rendering.scorecard import ScorecardRenderer
from d2_tb.storage.state import StateManager


def build_pro_caption(details: dict) -> str:
    league = (details.get("league") or {}).get("name") or "Tier 1 Tournament"
    rad = (details.get("radiant_team") or {}).get("name") or details.get("radiant_name") or "Radiant"
    dire = (details.get("dire_team") or {}).get("name") or details.get("dire_name") or "Dire"
    r_score = details.get("radiant_score", 0)
    d_score = details.get("dire_score", 0)
    winner = rad if details.get("radiant_win") else dire
    duration = int(details.get("duration", 0) or 0)
    return (
        f"🏆 {league}\n"
        f"⚔️ {rad} ({r_score}) vs ({d_score}) {dire}\n"
        f"✅ Winner: {winner} | ⏱ {duration // 60}:{duration % 60:02d}\n"
        f"🆔 Match {details.get('match_id', '')}"
    )


def build_personal_caption(details: dict, player_id: int) -> str:
    players = details.get("players", [])
    p = next((x for x in players if x.get("account_id") == int(player_id)), None)
    duration = int(details.get("duration", 0) or 0)
    dur_str = f"{duration // 60}:{duration % 60:02d}"
    mid = details.get("match_id", "")

    if not p:
        return f"🎮 Personal Match\n⏱ {dur_str} | 🆔 {mid}"

    is_rad = p.get("player_slot", 0) < 128
    won = (is_rad and details.get("radiant_win")) or (not is_rad and not details.get("radiant_win"))
    outcome = "🏆 VICTORY" if won else "💀 DEFEAT"
    return (
        f"{outcome}\n"
        f"⚔️ KDA: {p.get('kills', 0)}/{p.get('deaths', 0)}/{p.get('assists', 0)} "
        f"| 💰 GPM {p.get('gold_per_min', 0)} / XPM {p.get('xp_per_min', 0)}\n"
        f"⏱ {dur_str} | 🆔 Match {mid}"
    )


class BotHandlers:
    """Telegram command handlers for Tier 1 Pro & Personal Match tracking."""

    def __init__(self, state: StateManager, opendota: OpenDotaClient, renderer: ScorecardRenderer):
        self.state = state
        self.opendota = opendota
        self.renderer = renderer

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "🎮 Dota 2 Bot Online\n\n"
            "🏆 Tier 1 Pro Tracker:\n"
            "/pro_start - Auto-send finished Tier 1 matches\n"
            "/pro_stop - Stop Tier 1 alerts\n"
            "/pro_latest - Send latest Tier 1 match now\n"
            "/tournaments - List Liquipedia Tier 1 events\n"
            "/filter_team <name> - Filter by team\n"
            "/filter_tournament <name> - Filter by tournament\n"
            "/filters - View active filters\n"
            "/clear_filters - Reset all filters\n\n"
            "👤 Personal Tracker:\n"
            "/test - Latest personal match\n"
            "/monitor - Auto-track personal matches\n"
            "/stop_monitor - Stop personal match alerts"
        )

    async def pro_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        self.state.add_pro_chat(update.effective_message.chat_id)
        await update.message.reply_text(
            "✅ Subscribed to Tier 1 Tournament match results (checking every 60s).\n"
            "New matches finishing from now on will be sent here automatically.\n"
            "Use /pro_latest anytime to preview the most recent match."
        )

    async def pro_stop(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        self.state.remove_pro_chat(update.effective_message.chat_id)
        await update.message.reply_text("🛑 Unsubscribed from Tier 1 Tournament alerts.")

    async def pro_latest(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        await update.message.reply_text("🔍 Fetching latest Tier 1 match and rendering scorecard...")

        filters = self.state.get_filters()
        summary = await self.opendota.get_latest_tier1_match(
            tournament_filters=filters["tournaments"],
            team_filters=filters["teams"],
        )
        if not summary:
            await update.message.reply_text("No recent Tier 1 match found matching your current filters.")
            return

        details = await self.opendota.get_match_details(summary["match_id"])
        if not details:
            await update.message.reply_text(f"Failed to fetch details for match {summary['match_id']}.")
            return

        photo = await self.renderer.render_match(details)
        await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=build_pro_caption(details))

    async def list_tournaments(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        t1 = await self.opendota.liquipedia.get_tier1_tournaments(force_refresh=True)
        if not t1:
            await update.message.reply_text("Could not fetch Tier 1 tournaments from Liquipedia right now.")
            return
        lines = ["🏆 Liquipedia Tier 1 Tournaments:"] + [f"• {t['name']}" for t in t1[:20]]
        await update.message.reply_text("\n".join(lines))

    async def filter_team(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = " ".join(context.args).strip()
        if not query:
            await update.message.reply_text("Usage: /filter_team <team name>\nExample: /filter_team Liquid")
            return
        self.state.add_team_filter(query)
        await update.message.reply_text(f"✅ Added team filter: {query}")

    async def filter_tournament(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = " ".join(context.args).strip()
        if not query:
            await update.message.reply_text("Usage: /filter_tournament <name>\nExample: /filter_tournament BLAST")
            return
        self.state.add_tournament_filter(query)
        await update.message.reply_text(f"✅ Added tournament filter: {query}")

    async def show_filters(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        f = self.state.get_filters()
        teams = ", ".join(f["teams"]) if f["teams"] else "All teams"
        tournaments = ", ".join(f["tournaments"]) if f["tournaments"] else "All Tier 1 tournaments"
        await update.message.reply_text(f"🎯 Active Filters:\n• Tournaments: {tournaments}\n• Teams: {teams}")

    async def clear_filters(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        self.state.clear_filters()
        await update.message.reply_text("🧹 All filters cleared. Tracking all Tier 1 tournaments & teams.")

    async def personal_test(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
            await update.message.reply_text("TARGET_PLAYER_ID is not configured in .env.")
            return

        chat_id = update.effective_message.chat_id
        await update.message.reply_text("🔍 Fetching your latest match and rendering scorecard...")

        latest = await self.opendota.get_latest_personal_match(Config.PLAYER_ID)
        if not latest:
            await update.message.reply_text("Could not fetch match list (Connection Timeout or Busy).")
            return

        details = await self.opendota.get_match_details(latest["match_id"])
        if not details:
            await update.message.reply_text("Failed to get match details.")
            return

        pid = int(Config.PLAYER_ID)
        photo = await self.renderer.render_match(details, highlight_player_id=pid)
        await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=build_personal_caption(details, pid))

    async def start_monitoring(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
            await update.message.reply_text("TARGET_PLAYER_ID is not configured in .env.")
            return
        self.state.add_personal_chat(update.effective_message.chat_id)
        await update.message.reply_text(
            f"✅ Personal match monitoring started for player {Config.PLAYER_ID} (checking every {Config.POLL_INTERVAL}s).\n"
            "Use /test anytime to preview your latest match."
        )

    async def stop_monitoring(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        self.state.remove_personal_chat(update.effective_message.chat_id)
        await update.message.reply_text("🛑 Personal match monitoring stopped.")
