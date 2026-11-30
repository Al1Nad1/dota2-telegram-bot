import asyncio
import logging
import time
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from config import Config, logger
from dota_client import DotaClient
from pro_client import ProMatchClient
from scorecard_renderer import ScorecardRenderer
from state_manager import StateManager

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)

state = StateManager()
pro_client = ProMatchClient()
dota_client = DotaClient()
scorecard_renderer = ScorecardRenderer()
bot_start_time = int(time.time())


def _build_pro_caption(details: dict) -> str:
    league = (details.get("league") or {}).get("name") or "Tier 1 Tournament"
    rad = (details.get("radiant_team") or {}).get("name") or details.get("radiant_name") or "Radiant"
    dire = (details.get("dire_team") or {}).get("name") or details.get("dire_name") or "Dire"
    r_score = details.get("radiant_score", 0)
    d_score = details.get("dire_score", 0)
    winner = rad if details.get("radiant_win") else dire
    duration = int(details.get("duration", 0) or 0)
    dur_str = f"{duration // 60}:{duration % 60:02d}"
    mid = details.get("match_id", "")
    return (
        f"🏆 {league}\n"
        f"⚔️ {rad} ({r_score}) vs ({d_score}) {dire}\n"
        f"✅ Winner: {winner} | ⏱ {dur_str}\n"
        f"🆔 Match {mid}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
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
    await update.message.reply_text(text)


# --- BRANCH 1: TIER 1 PRO TOURNAMENT TRACKER ---

async def pro_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_message.chat_id
    state.add_pro_chat(chat_id)
    await update.message.reply_text(
        "✅ Subscribed to Tier 1 Tournament match results (checking every 60s).\n"
        "New matches finishing from now on will be sent here automatically.\n"
        "Use /pro_latest anytime to preview the most recent match."
    )


async def pro_stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_message.chat_id
    state.remove_pro_chat(chat_id)
    await update.message.reply_text("🛑 Unsubscribed from Tier 1 Tournament alerts.")


async def pro_latest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_message.chat_id
    await update.message.reply_text("🔍 Fetching latest Tier 1 match and rendering scorecard...")

    filters = state.get_filters()
    match_summary = await pro_client.get_latest_tier1_match(
        tournament_filters=filters["tournaments"],
        team_filters=filters["teams"],
    )
    if not match_summary:
        await update.message.reply_text("No recent Tier 1 match found matching your current filters.")
        return

    match_id = match_summary["match_id"]
    details = await pro_client.get_match_details(match_id)
    if not details:
        await update.message.reply_text(f"Failed to fetch details for match {match_id}.")
        return

    photo = await scorecard_renderer.render_match(details)
    await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=_build_pro_caption(details))


async def list_tournaments(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t1 = await pro_client.liquipedia.get_tier1_tournaments(force_refresh=True)
    if not t1:
        await update.message.reply_text("Could not fetch Tier 1 tournaments from Liquipedia right now.")
        return
    lines = ["🏆 Liquipedia Tier 1 Tournaments:"]
    for t in t1[:20]:
        lines.append(f"• {t['name']}")
    await update.message.reply_text("\n".join(lines))


async def filter_team(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = " ".join(context.args).strip()
    if not query:
        await update.message.reply_text("Usage: /filter_team <team name>\nExample: /filter_team Liquid")
        return
    state.add_team_filter(query)
    await update.message.reply_text(f"✅ Added team filter: {query}")


async def filter_tournament(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = " ".join(context.args).strip()
    if not query:
        await update.message.reply_text("Usage: /filter_tournament <name>\nExample: /filter_tournament BLAST")
        return
    state.add_tournament_filter(query)
    await update.message.reply_text(f"✅ Added tournament filter: {query}")


async def show_filters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    f = state.get_filters()
    teams = ", ".join(f["teams"]) if f["teams"] else "All teams"
    tournaments = ", ".join(f["tournaments"]) if f["tournaments"] else "All Tier 1 tournaments"
    await update.message.reply_text(
        f"🎯 Active Filters:\n• Tournaments: {tournaments}\n• Teams: {teams}"
    )


async def clear_filters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state.clear_filters()
    await update.message.reply_text("🧹 All filters cleared. Tracking all Tier 1 tournaments & teams.")


async def check_pro_matches(context: ContextTypes.DEFAULT_TYPE):
    chat_ids = state.get_pro_chats()
    if not chat_ids:
        return

    filters = state.get_filters()
    recent = await pro_client.get_recent_pro_matches()
    if not recent:
        return

    # Process oldest-to-newest among matches that ended after bot startup
    candidates = []
    for m in recent[:30]:
        mid = m.get("match_id")
        if not mid or state.is_pro_match_processed(mid):
            continue
        end_time = (m.get("start_time") or 0) + (m.get("duration") or 0)
        if end_time < bot_start_time:
            continue
        if await pro_client.is_tier1_match(
            m,
            tournament_filters=filters["tournaments"],
            team_filters=filters["teams"],
        ):
            candidates.append(m)

    for m in reversed(candidates):
        mid = m["match_id"]
        logger.info(f"New Tier 1 match finished: {mid} ({m.get('league_name')})")
        details = await pro_client.get_match_details(mid)
        if not details:
            continue
        try:
            photo = await scorecard_renderer.render_match(details)
            caption = _build_pro_caption(details)
            for cid in chat_ids:
                photo.seek(0)
                await context.bot.send_photo(chat_id=cid, photo=photo, caption=caption)
            state.mark_pro_match_processed(mid)
        except Exception as e:
            logger.error(f"Error rendering/sending pro match {mid}: {e}")


# --- BRANCH 2: PERSONAL MATCH TRACKER ---

def _build_personal_caption(details: dict, player_id: int) -> str:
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
    k, d, a = p.get("kills", 0), p.get("deaths", 0), p.get("assists", 0)
    gpm, xpm = p.get("gold_per_min", 0), p.get("xp_per_min", 0)
    return (
        f"{outcome}\n"
        f"⚔️ KDA: {k}/{d}/{a} | 💰 GPM {gpm} / XPM {xpm}\n"
        f"⏱ {dur_str} | 🆔 Match {mid}"
    )


async def manual_test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
        await update.message.reply_text("TARGET_PLAYER_ID is not configured in .env.")
        return

    chat_id = update.effective_message.chat_id
    await update.message.reply_text("🔍 Fetching your latest match and rendering scorecard...")

    latest = await dota_client.get_latest_match(Config.PLAYER_ID)
    if not latest:
        await update.message.reply_text("Could not fetch match list (Connection Timeout or Busy).")
        return

    match_id = latest['match_id']
    full_details = await dota_client.get_match_details(match_id)
    if full_details:
        pid = int(Config.PLAYER_ID)
        photo = await scorecard_renderer.render_match(full_details, highlight_player_id=pid)
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=_build_personal_caption(full_details, pid),
        )
    else:
        await update.message.reply_text("Failed to get match details.")


async def check_matches(context: ContextTypes.DEFAULT_TYPE):
    if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
        return

    chat_ids = state.get_personal_chats()
    if not chat_ids:
        return

    latest = await dota_client.get_latest_match(Config.PLAYER_ID)
    if not latest:
        return

    match_id = int(latest['match_id'])
    last_id = state.get_personal_last_match_id()
    if last_id is None:
        state.set_personal_last_match_id(match_id)
        logger.info(f"Initialized personal tracker: {match_id}")
        return

    if match_id != int(last_id):
        logger.info(f"New personal match: {match_id}")
        full_details = await dota_client.get_match_details(match_id)
        if full_details:
            pid = int(Config.PLAYER_ID)
            photo = await scorecard_renderer.render_match(full_details, highlight_player_id=pid)
            caption = _build_personal_caption(full_details, pid)
            for cid in chat_ids:
                photo.seek(0)
                await context.bot.send_photo(chat_id=cid, photo=photo, caption=caption)
            state.set_personal_last_match_id(match_id)


async def start_monitoring(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
        await update.message.reply_text("TARGET_PLAYER_ID is not configured in .env.")
        return
    chat_id = update.effective_message.chat_id
    state.add_personal_chat(chat_id)
    await update.message.reply_text(
        f"✅ Personal match monitoring started for player {Config.PLAYER_ID} (checking every {Config.POLL_INTERVAL}s).\n"
        "Use /test anytime to preview your latest match."
    )


async def stop_monitoring(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_message.chat_id
    state.remove_personal_chat(chat_id)
    await update.message.reply_text("🛑 Personal match monitoring stopped.")


async def main():
    application = Application.builder().token(Config.TELEGRAM_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", start))

    # Branch 1: Pro Tier 1 commands
    application.add_handler(CommandHandler("pro_start", pro_start))
    application.add_handler(CommandHandler("pro_stop", pro_stop))
    application.add_handler(CommandHandler("pro_latest", pro_latest))
    application.add_handler(CommandHandler("tournaments", list_tournaments))
    application.add_handler(CommandHandler("filter_team", filter_team))
    application.add_handler(CommandHandler("filter_tournament", filter_tournament))
    application.add_handler(CommandHandler("filters", show_filters))
    application.add_handler(CommandHandler("clear_filters", clear_filters))

    # Branch 2: Personal commands
    application.add_handler(CommandHandler("test", manual_test))
    application.add_handler(CommandHandler("monitor", start_monitoring))
    application.add_handler(CommandHandler("stop_monitor", stop_monitoring))

    # Global background jobs
    application.job_queue.run_repeating(check_pro_matches, interval=Config.PRO_POLL_INTERVAL, first=15)
    application.job_queue.run_repeating(check_matches, interval=Config.POLL_INTERVAL, first=20)

    await application.initialize()
    await application.start()
    await application.updater.start_polling()

    logger.info("D2-TB Bot started successfully.")
    stop_event = asyncio.Event()
    try:
        await stop_event.wait()
    except asyncio.CancelledError:
        pass
    finally:
        await application.updater.stop()
        await application.stop()
        await application.shutdown()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
