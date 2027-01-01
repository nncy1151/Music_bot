
"""Board ka look: bold caps headings, quote blocks, tables aur button grids (reference jaisa)."""
from pyrogram.types import InlineKeyboardButton as Btn
from pyrogram.types import InlineKeyboardMarkup

from .config import BOT_NAME, PREMIUM_EMOJI_ID, REPORT_URL, SUGGEST_URL, SUPPORT_URL, UPDATES_URL
from .helpers import esc
from .texts import CATEGORIES, CATEGORY_ORDER, HOWTO_STEPS, MODULES


def premium(fallback: str) -> str:
    """PREMIUM_EMOJI_ID set ho to premium custom emoji, warna normal emoji."""
    if PREMIUM_EMOJI_ID.isdigit():
        return f'<emoji id="{PREMIUM_EMOJI_ID}">{fallback}</emoji>'
    return fallback


def quote(html_text: str) -> str:
    return f"<blockquote>{html_text}</blockquote>"


def notice(icon: str, title: str, body: str = "") -> str:
    """Chhota card: icon + bold title, neeche blockquote mein body (body HTML ho sakti hai)."""
    text = f"{icon} <b>{esc(title)}</b>"
    if body:
        text += "\n" + quote(body)
    return text


def bar(pct: int, width: int = 12) -> str:
    filled = max(0, min(width, round(pct * width / 100)))
    return "█" * filled + "░" * (width - filled)


def progress_text(head: str, title: str, pct: int, note: str) -> str:
    """FETCHING / BUFFERING wala animated card (har edit par pct badhta hai)."""
    return f"<b>{esc(head)}</b> {esc(title)}\n<code>{bar(pct)}</code> {pct}%\n<i>{esc(note)}</i>"


def now_playing_text(title: str, duration: str, by: str, paused: bool = False) -> str:
    status = "PAUSED" if paused else "LIVE"
    body = (
        f"<b>TRACK</b>     {esc(title)}\n"
        f"<b>DURATION</b>  {esc(duration)}\n"
        f"<b>BY</b>        {by}"
    )
    return f"🎶 <b>NOW PLAYING</b>\n{quote(body)}\n<code>00:00 {'─' * 12} {status}</code>"


def np_markup(url: str, paused: bool, loop_on: bool) -> InlineKeyboardMarkup:
    rows = [
        [
            Btn("▶️ RESUME" if paused else "⏸ PAUSE", callback_data="mc:resume" if paused else "mc:pause"),
            Btn("⏭ SKIP", callback_data="mc:skip"),
        ],
        [
            Btn("⏹ STOP", callback_data="mc:stop"),
            Btn("🔁 LOOP ON" if loop_on else "🔁 LOOP OFF", callback_data="mc:loop"),
        ],
    ]
    if url.startswith("http"):
        rows.append([Btn("↗ OPEN SOURCE", url=url)])
    return InlineKeyboardMarkup(rows)


def vc_live_text(by: str) -> str:
    return "🔴 <b>VOICE CHAT LIVE</b>\n" + quote(f"<b>STARTED BY</b>  {by}\n<b>STATUS</b>      LIVE")


def welcome_group_text(group_title: str, adder: str) -> str:
    return (
        f"{premium('✅')} <b>THANKS FOR ADDING ME!</b>\n"
        f"<pre>FIELD      DETAILS\n"
        f"ADDED BY   {esc(adder)}\n"
        f"BOT        {esc(BOT_NAME)}\n"
        f"GROUP      {esc(group_title)}</pre>\n"
        "✨ Type /play to start lossless music and premium moderation!"
    )


def welcome_group_markup(username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [Btn("💬 SUPPORT", url=SUPPORT_URL), Btn("📢 UPDATES", url=UPDATES_URL)],
        [Btn("❔ COMMANDS AND HELP", url=f"https://t.me/{username}?start=help")],
    ])


def welcome_private_text(first_name: str) -> str:
    return (
        f"{premium('⚡')} <b>WELCOME · {esc(first_name)}</b>\n"
        "⚡ <b>YOUR ULTIMATE GROUP ASSISTANT</b>\n"
        f"{quote('<i>MUSIC × MODERATION × MANAGEMENT</i>')}\n"
        + quote(
            "🎶 <b>MUSIC:</b> STREAMING AND QUEUE\n"
            "🛡 <b>MODERATION:</b> AUTOMOD AND ADMIN TOOLS\n"
            "⚙️ <b>UTILITIES:</b> GROUP MANAGEMENT"
        )
        + "\n<pre>MODULE   FEATURES\n"
        "MUSIC    Play · Pause · Skip\n"
        "MOD      Ban · Mute · Warn\n"
        "GAMES    TTT · RPS</pre>\n"
        f"✨ <b>ONE BOT. DOUBLE POWER.</b> {esc(BOT_NAME)}"
    )


def welcome_private_markup(username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [Btn("➕ ADD ME IN GROUP", url=f"https://t.me/{username}?startgroup=true")],
        [Btn("📢 UPDATES", url=UPDATES_URL), Btn("💬 SUPPORT", url=SUPPORT_URL)],
        [Btn("🐞 REPORT BUG", url=REPORT_URL), Btn("💡 SUGGEST", url=SUGGEST_URL)],
        [Btn("❔ HELP AND COMMANDS", callback_data="help:home")],
    ])


def _grid(buttons, per_row: int = 2):
    return [buttons[i:i + per_row] for i in range(0, len(buttons), per_row)]


def help_home_text() -> str:
    return (
        "💡 <b>TIP:</b> Tap a category below, or send /help and a command name. "
        "Example: /help ban"
    )


def help_home_markup() -> InlineKeyboardMarkup:
    cats = [
        Btn(f"{CATEGORIES[k][1]} {CATEGORIES[k][0]}", callback_data=f"help:cat:{k}")
        for k in CATEGORY_ORDER
    ]
    return InlineKeyboardMarkup(_grid(cats) + [[Btn("✖ CLOSE", callback_data="help:close")]])


def category_text(cat: str) -> str:
    label, icon = CATEGORIES[cat]
    titles = [v[1] for v in MODULES.values() if v[0] == cat]
    return (
        f"{icon} <b>{label}</b>\n"
        + quote(" · ".join(titles))
        + "\n🐵 Select a module below to view its command table."
    )


def category_markup(cat: str) -> InlineKeyboardMarkup:
    mods = [
        Btn(f"{v[2]} {v[1]}", callback_data=f"help:mod:{k}")
        for k, v in MODULES.items() if v[0] == cat
    ]
    return InlineKeyboardMarkup(
        _grid(mods) + [[Btn("🏠 HOME", callback_data="help:home"), Btn("✖ CLOSE", callback_data="help:close")]]
    )


def module_text(key: str) -> str:
    cat, title, icon, rows, tip = MODULES[key]
    cat_label = CATEGORIES[cat][0]
    if key == "howto":
        body = "\n".join(f"{i}. {esc(step)}" for i, step in enumerate(HOWTO_STEPS, 1))
        return f"{icon} <b>{title}</b>\n" + quote(body)
    lines = "\n".join(f"• <code>{esc(usage)}</code>\n   {esc(desc)}" for usage, desc in rows)
    text = f"{icon} <b>{title}</b>  <i>({cat_label})</i>\n" + quote(f"<b>COMMAND · EXPLANATION</b>\n{lines}")
    if tip:
        text += "\n" + quote(f"💡 {esc(tip)}")
    return text


def module_markup(key: str) -> InlineKeyboardMarkup:
    cat = MODULES[key][0]
    return InlineKeyboardMarkup([
        [Btn("⬅️ BACK", callback_data=f"help:cat:{cat}"), Btn("✖ CLOSE", callback_data="help:close")],
        [Btn("🏠 HOME", callback_data="help:home")],
    ])


def command_detail(cmd: str):
    """'/help ban' ke liye ek command ki detail. Na mile to None."""
    for _key, (cat, title, icon, rows, _tip) in MODULES.items():
        for usage, desc in rows:
            if usage.split()[0].lstrip("/") == cmd:
                body = (
                    f"<b>USAGE</b>   <code>{esc(usage)}</code>\n"
                    f"<b>DOES</b>    {esc(desc)}\n"
                    f"<b>MODULE</b>  {esc(title)} ({esc(CATEGORIES[cat][0])})"
                )
                return f"{icon} <b>/{esc(cmd)}</b>\n" + quote(body)
    return None
