from typing import Dict, Any
from telegram import ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton

BUTTONS: Dict[str, Dict[str, str]] = {
    "en": {
        "pro_latest": "🏆 Latest Pro Match",
        "personal_latest": "🎮 My Latest Match",
        "pro_start": "▶️ Start Pro Alerts",
        "personal_start": "▶️ Start My Alerts",
        "pro_stop": "⏹ Stop Pro Alerts",
        "personal_stop": "⏹ Stop My Alerts",
        "tournaments": "📅 Tier 1 Tournaments",
        "filters": "🎯 Filters",
        "lang_switch": "🌐 فارسی / English",
        "help": "ℹ️ Help",
    },
    "fa": {
        "pro_latest": "🏆 آخرین بازی پرو",
        "personal_latest": "🎮 آخرین بازی من",
        "pro_start": "▶️ شروع اعلان پرو",
        "personal_start": "▶️ شروع اعلان من",
        "pro_stop": "⏹ توقف اعلان پرو",
        "personal_stop": "⏹ توقف اعلان من",
        "tournaments": "📅 تورنمنت‌های Tier 1",
        "filters": "🎯 فیلترها",
        "lang_switch": "🌐 فارسی / English",
        "help": "ℹ️ راهنما",
    },
}

TEXTS: Dict[str, Dict[str, str]] = {
    "en": {
        "welcome": (
            "🎮 *Dota 2 Bot Online*\n\n"
            "Use the menu buttons below (or slash commands) to get Tier 1 pro matches and your personal match scorecards.\n"
            "You can switch between **English** and **فارسی** anytime using `🌐 فارسی / English`."
        ),
        "lang_changed": "🌐 Language switched to **English**.",
        "pro_started": "✅ Subscribed to Tier 1 Tournament alerts (every 60s). New finished matches will be sent automatically.",
        "pro_stopped": "🛑 Unsubscribed from Tier 1 Tournament alerts.",
        "pro_fetching": "🔍 Fetching latest Tier 1 match and rendering scorecard...",
        "pro_none": "No recent Tier 1 match found matching your current filters.",
        "pro_fail": "Failed to fetch details for match {match_id}.",
        "tournaments_fail": "Could not fetch Tier 1 tournaments from Liquipedia right now.",
        "tournaments_header": "🏆 *Liquipedia Tier 1 Tournaments:*",
        "filters_status": "🎯 *Active Filters:*\n• Tournaments: {tournaments}\n• Teams: {teams}",
        "all_teams": "All teams",
        "all_tournaments": "All Tier 1 tournaments",
        "btn_add_team": "➕ Filter Team",
        "btn_add_tournament": "➕ Filter Tournament",
        "btn_clear_filters": "🧹 Clear Filters",
        "ask_team": "✍️ Send the **team name** you want to filter (e.g. `Liquid`):",
        "ask_tournament": "✍️ Send the **tournament name** you want to filter (e.g. `BLAST`):",
        "added_team": "✅ Added team filter: `{query}`",
        "added_tournament": "✅ Added tournament filter: `{query}`",
        "cleared_filters": "🧹 All filters cleared. Tracking all Tier 1 tournaments & teams.",
        "personal_no_id": "TARGET_PLAYER_ID is not configured in .env.",
        "personal_fetching": "🔍 Fetching your latest match and rendering scorecard...",
        "personal_conn_err": "Could not fetch match list (Connection Timeout or Busy).",
        "personal_fail": "Failed to get match details.",
        "personal_started": "✅ Personal match monitoring started for player `{player_id}` (every {interval}s).",
        "personal_stopped": "🛑 Personal match monitoring stopped.",
        "unknown_input": "Please use the menu buttons below or tap `ℹ️ Help`.",
    },
    "fa": {
        "welcome": (
            "🎮 *ربات دوتا ۲ آماده است*\n\n"
            "از دکمه‌های منوی پایین (یا دستورات اسلش) برای دریافت نتایج تورنمنت‌های Tier 1 و بازی‌های شخصی خودتان استفاده کنید.\n"
            "هر زمان خواستید می‌توانید زبان را با `🌐 فارسی / English` تغییر دهید."
        ),
        "lang_changed": "🌐 زبان ربات به **فارسی** تغییر کرد.",
        "pro_started": "✅ اعلان خودکار مسابقات Tier 1 فعال شد (بررسی هر ۶۰ ثانیه). بازی‌های جدید به محض پایان ارسال می‌شوند.",
        "pro_stopped": "🛑 اعلان خودکار مسابقات Tier 1 متوقف شد.",
        "pro_fetching": "🔍 در حال دریافت آخرین بازی Tier 1 و ساخت تصویر...",
        "pro_none": "هیچ بازی Tier 1 جدیدی مطابق فیلترهای شما پیدا نشد.",
        "pro_fail": "دریافت جزئیات بازی {match_id} ناموفق بود.",
        "tournaments_fail": "دریافت لیست تورنمنت‌های Tier 1 از Liquipedia انجام نشد.",
        "tournaments_header": "🏆 *تورنمنت‌های Tier 1 در Liquipedia:*",
        "filters_status": "🎯 *فیلترهای فعال:*\n• تورنمنت‌ها: {tournaments}\n• تیم‌ها: {teams}",
        "all_teams": "همه تیم‌ها",
        "all_tournaments": "همه تورنمنت‌های Tier 1",
        "btn_add_team": "➕ افزودن فیلتر تیم",
        "btn_add_tournament": "➕ افزودن فیلتر تورنمنت",
        "btn_clear_filters": "🧹 پاک کردن فیلترها",
        "ask_team": "✍️ نام **تیم** مورد نظر را بنویسید (مثلاً `Liquid`):",
        "ask_tournament": "✍️ نام **تورنمنت** مورد نظر را بنویسید (مثلاً `BLAST`):",
        "added_team": "✅ فیلتر تیم اضافه شد: `{query}`",
        "added_tournament": "✅ فیلتر تورنمنت اضافه شد: `{query}`",
        "cleared_filters": "🧹 تمام فیلترها پاک شدند. همه تیم‌ها و تورنمنت‌های Tier 1 دنبال می‌شوند.",
        "personal_no_id": "شناسه TARGET_PLAYER_ID در فایل .env تنظیم نشده است.",
        "personal_fetching": "🔍 در حال دریافت آخرین بازی شما و ساخت تصویر...",
        "personal_conn_err": "دریافت لیست بازی‌ها ناموفق بود (تایم‌اوت یا شلوغی سرور).",
        "personal_fail": "دریافت جزئیات بازی ناموفق بود.",
        "personal_started": "✅ پایش خودکار بازی‌های شخصی برای شناسه `{player_id}` فعال شد (هر {interval} ثانیه).",
        "personal_stopped": "🛑 پایش خودکار بازی‌های شخصی متوقف شد.",
        "unknown_input": "لطفاً از دکمه‌های منوی پایین استفاده کنید یا `ℹ️ راهنما` را بزنید.",
    },
}


def t(lang: str, key: str, **kwargs: Any) -> str:
    locale = lang if lang in TEXTS else "en"
    template = TEXTS[locale].get(key, TEXTS["en"].get(key, key))
    return template.format(**kwargs) if kwargs else template


def build_main_keyboard(lang: str) -> ReplyKeyboardMarkup:
    b = BUTTONS[lang if lang in BUTTONS else "en"]
    keyboard = [
        [b["pro_latest"], b["personal_latest"]],
        [b["pro_start"], b["personal_start"]],
        [b["pro_stop"], b["personal_stop"]],
        [b["tournaments"], b["filters"]],
        [b["lang_switch"], b["help"]],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, is_persistent=True)


def build_filters_inline_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(t(lang, "btn_add_team"), callback_data="filter_add_team"),
            InlineKeyboardButton(t(lang, "btn_add_tournament"), callback_data="filter_add_tournament"),
        ],
        [InlineKeyboardButton(t(lang, "btn_clear_filters"), callback_data="filter_clear")],
    ])


def match_button_action(text: str) -> str:
    """Maps either an English or Persian keyboard button label to an internal action key."""
    clean = (text or "").strip()
    for locale_buttons in BUTTONS.values():
        for action, label in locale_buttons.items():
            if clean == label:
                return action
    return ""
