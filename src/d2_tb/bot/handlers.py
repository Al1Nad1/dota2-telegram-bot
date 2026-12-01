from typing import Dict
from telegram import Update
from telegram.ext import ContextTypes
from d2_tb.config import Config
from d2_tb.clients.opendota import OpenDotaClient
from d2_tb.rendering.scorecard import ScorecardRenderer
from d2_tb.storage.state import StateManager
from d2_tb.bot.i18n import (
    t,
    build_main_keyboard,
    build_filters_inline_keyboard,
    match_button_action,
)


def build_pro_caption(details: dict, lang: str = "en") -> str:
    league = (details.get("league") or {}).get("name") or ("تورنمنت Tier 1" if lang == "fa" else "Tier 1 Tournament")
    rad = (details.get("radiant_team") or {}).get("name") or details.get("radiant_name") or "Radiant"
    dire = (details.get("dire_team") or {}).get("name") or details.get("dire_name") or "Dire"
    r_score = details.get("radiant_score", 0)
    d_score = details.get("dire_score", 0)
    winner = rad if details.get("radiant_win") else dire
    duration = int(details.get("duration", 0) or 0)
    dur_str = f"{duration // 60}:{duration % 60:02d}"
    mid = details.get("match_id", "")

    if lang == "fa":
        return (
            f"🏆 {league}\n"
            f"⚔️ {rad} ({r_score}) مقابل ({d_score}) {dire}\n"
            f"✅ برنده: {winner} | ⏱ {dur_str}\n"
            f"🆔 شناسه بازی: {mid}"
        )
    return (
        f"🏆 {league}\n"
        f"⚔️ {rad} ({r_score}) vs ({d_score}) {dire}\n"
        f"✅ Winner: {winner} | ⏱ {dur_str}\n"
        f"🆔 Match {mid}"
    )


def build_personal_caption(details: dict, player_id: int, lang: str = "en") -> str:
    players = details.get("players", [])
    p = next((x for x in players if x.get("account_id") == int(player_id)), None)
    duration = int(details.get("duration", 0) or 0)
    dur_str = f"{duration // 60}:{duration % 60:02d}"
    mid = details.get("match_id", "")

    if not p:
        return f"🎮 {'بازی شخصی' if lang == 'fa' else 'Personal Match'}\n⏱ {dur_str} | 🆔 {mid}"

    is_rad = p.get("player_slot", 0) < 128
    won = (is_rad and details.get("radiant_win")) or (not is_rad and not details.get("radiant_win"))
    k, d, a = p.get("kills", 0), p.get("deaths", 0), p.get("assists", 0)
    gpm, xpm = p.get("gold_per_min", 0), p.get("xp_per_min", 0)

    if lang == "fa":
        outcome = "🏆 پیروزی" if won else "💀 شکست"
        return (
            f"{outcome}\n"
            f"⚔️ آمار KDA: {k}/{d}/{a} | 💰 GPM {gpm} / XPM {xpm}\n"
            f"⏱ {dur_str} | 🆔 شناسه بازی: {mid}"
        )

    outcome = "🏆 VICTORY" if won else "💀 DEFEAT"
    return (
        f"{outcome}\n"
        f"⚔️ KDA: {k}/{d}/{a} | 💰 GPM {gpm} / XPM {xpm}\n"
        f"⏱ {dur_str} | 🆔 Match {mid}"
    )


class BotHandlers:
    """Telegram command, button-menu, and inline-callback handlers."""

    def __init__(self, state: StateManager, opendota: OpenDotaClient, renderer: ScorecardRenderer):
        self.state = state
        self.opendota = opendota
        self.renderer = renderer
        self._pending_input: Dict[int, str] = {}

    def _lang(self, chat_id: int) -> str:
        return self.state.get_chat_lang(chat_id)

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        await update.message.reply_text(
            t(lang, "welcome"),
            parse_mode="Markdown",
            reply_markup=build_main_keyboard(lang),
        )

    async def toggle_language(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        new_lang = "fa" if self._lang(chat_id) == "en" else "en"
        self.state.set_chat_lang(chat_id, new_lang)
        await update.message.reply_text(
            t(new_lang, "lang_changed"),
            parse_mode="Markdown",
            reply_markup=build_main_keyboard(new_lang),
        )

    async def pro_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        self.state.add_pro_chat(chat_id)
        await update.message.reply_text(t(lang, "pro_started"), reply_markup=build_main_keyboard(lang))

    async def pro_stop(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        self.state.remove_pro_chat(chat_id)
        await update.message.reply_text(t(lang, "pro_stopped"), reply_markup=build_main_keyboard(lang))

    async def pro_latest(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        await update.message.reply_text(t(lang, "pro_fetching"))

        filters = self.state.get_filters()
        summary = await self.opendota.get_latest_tier1_match(
            tournament_filters=filters["tournaments"],
            team_filters=filters["teams"],
        )
        if not summary:
            await update.message.reply_text(t(lang, "pro_none"))
            return

        details = await self.opendota.get_match_details(summary["match_id"])
        if not details:
            await update.message.reply_text(t(lang, "pro_fail", match_id=summary["match_id"]))
            return

        photo = await self.renderer.render_match(details)
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=build_pro_caption(details, lang),
            reply_markup=build_main_keyboard(lang),
        )

    async def list_tournaments(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        t1 = await self.opendota.liquipedia.get_tier1_tournaments(force_refresh=True)
        if not t1:
            await update.message.reply_text(t(lang, "tournaments_fail"))
            return
        lines = [t(lang, "tournaments_header")] + [f"• {item['name']}" for item in t1[:20]]
        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    async def filter_team(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        query = " ".join(context.args).strip()
        if not query:
            self._pending_input[chat_id] = "team"
            await update.message.reply_text(t(lang, "ask_team"), parse_mode="Markdown")
            return
        self.state.add_team_filter(query)
        await update.message.reply_text(t(lang, "added_team", query=query), parse_mode="Markdown")

    async def filter_tournament(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        query = " ".join(context.args).strip()
        if not query:
            self._pending_input[chat_id] = "tournament"
            await update.message.reply_text(t(lang, "ask_tournament"), parse_mode="Markdown")
            return
        self.state.add_tournament_filter(query)
        await update.message.reply_text(t(lang, "added_tournament", query=query), parse_mode="Markdown")

    async def show_filters(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        f = self.state.get_filters()
        teams = ", ".join(f["teams"]) if f["teams"] else t(lang, "all_teams")
        tournaments = ", ".join(f["tournaments"]) if f["tournaments"] else t(lang, "all_tournaments")
        await update.message.reply_text(
            t(lang, "filters_status", tournaments=tournaments, teams=teams),
            parse_mode="Markdown",
            reply_markup=build_filters_inline_keyboard(lang),
        )

    async def clear_filters(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        self.state.clear_filters()
        await update.message.reply_text(t(lang, "cleared_filters"))

    async def personal_test(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
            await update.message.reply_text(t(lang, "personal_no_id"))
            return

        await update.message.reply_text(t(lang, "personal_fetching"))
        latest = await self.opendota.get_latest_personal_match(Config.PLAYER_ID)
        if not latest:
            await update.message.reply_text(t(lang, "personal_conn_err"))
            return

        details = await self.opendota.get_match_details(latest["match_id"])
        if not details:
            await update.message.reply_text(t(lang, "personal_fail"))
            return

        pid = int(Config.PLAYER_ID)
        photo = await self.renderer.render_match(details, highlight_player_id=pid)
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=build_personal_caption(details, pid, lang),
            reply_markup=build_main_keyboard(lang),
        )

    async def start_monitoring(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        if not Config.PLAYER_ID or not Config.PLAYER_ID.isdigit():
            await update.message.reply_text(t(lang, "personal_no_id"))
            return
        self.state.add_personal_chat(chat_id)
        await update.message.reply_text(
            t(lang, "personal_started", player_id=Config.PLAYER_ID, interval=Config.POLL_INTERVAL),
            parse_mode="Markdown",
            reply_markup=build_main_keyboard(lang),
        )

    async def stop_monitoring(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        self.state.remove_personal_chat(chat_id)
        await update.message.reply_text(t(lang, "personal_stopped"), reply_markup=build_main_keyboard(lang))

    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        await query.answer()
        chat_id = query.message.chat_id
        lang = self._lang(chat_id)

        if query.data == "filter_add_team":
            self._pending_input[chat_id] = "team"
            await query.message.reply_text(t(lang, "ask_team"), parse_mode="Markdown")
        elif query.data == "filter_add_tournament":
            self._pending_input[chat_id] = "tournament"
            await query.message.reply_text(t(lang, "ask_tournament"), parse_mode="Markdown")
        elif query.data == "filter_clear":
            self.state.clear_filters()
            await query.message.reply_text(t(lang, "cleared_filters"))

    async def handle_text(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message or not update.message.text:
            return
        chat_id = update.effective_message.chat_id
        lang = self._lang(chat_id)
        text = update.message.text.strip()

        action = match_button_action(text)
        if action:
            self._pending_input.pop(chat_id, None)
            dispatch = {
                "pro_latest": self.pro_latest,
                "personal_latest": self.personal_test,
                "pro_start": self.pro_start,
                "personal_start": self.start_monitoring,
                "pro_stop": self.pro_stop,
                "personal_stop": self.stop_monitoring,
                "tournaments": self.list_tournaments,
                "filters": self.show_filters,
                "lang_switch": self.toggle_language,
                "help": self.start,
            }
            handler = dispatch.get(action)
            if handler:
                await handler(update, context)
            return

        pending = self._pending_input.pop(chat_id, None)
        if pending == "team":
            self.state.add_team_filter(text)
            await update.message.reply_text(t(lang, "added_team", query=text), parse_mode="Markdown")
            return
        if pending == "tournament":
            self.state.add_tournament_filter(text)
            await update.message.reply_text(t(lang, "added_tournament", query=text), parse_mode="Markdown")
            return

        await update.message.reply_text(t(lang, "unknown_input"), parse_mode="Markdown", reply_markup=build_main_keyboard(lang))
