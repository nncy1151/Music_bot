"""Start, help board, welcome card, tools, rules aur broadcast.
Board (help, welcome card) chat mein rehta hai jab tak CLOSE na dabao.
Normal command ka reply kuch seconds baad apne aap hat jata hai."""
import asyncio
import time

from gtts import gTTS
from gtts.lang import tts_langs
from pyrogram import enums, filters
from pyrogram.errors import RPCError
from pyrogram.types import InlineKeyboardButton as Btn
from pyrogram.types import InlineKeyboardMarkup

from . import store, ui
from .clients import app
from .config import DATA_DIR, OWNER_ID
from .helpers import command_args, delete_later, esc, mention, need_admin, reply, target_user
from .music import STATES

HTML = enums.ParseMode.HTML
START_TIME = time.time()


def uptime() -> str:
    secs = int(time.time() - START_TIME)
    hours, rem = divmod(secs, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours}h {minutes}m {seconds}s"


def close_only() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[Btn("✖ CLOSE", callback_data="help:close")]])


def with_close(markup: InlineKeyboardMarkup) -> InlineKeyboardMarkup:
    """Kisi bhi board ke neeche CLOSE button jodta hai."""
    rows = list(markup.inline_keyboard) + [[Btn("✖ CLOSE", callback_data="help:close")]]
    return InlineKeyboardMarkup(rows)


async def send_group_card(chat_id: int, title: str, adder: str) -> None:
    await app.send_message(
        chat_id,
        ui.welcome_group_text(title or "this group", adder),
        reply_markup=with_close(ui.welcome_group_markup(app.me.username)),
        parse_mode=HTML,
        disable_web_page_preview=True,
    )


# ---------- start aur welcome ----------

@app.on_message(filters.command("start") & filters.private)
async def start_private(_, m):
    if len(m.command) > 1 and m.command[1] == "help":
        return await reply(m, ui.help_home_text(), keep=True, reply_markup=ui.help_home_markup())
    name = m.from_user.first_name if m.from_user else "there"
    await reply(
        m,
        ui.welcome_private_text(name),
        keep=True,
        reply_markup=with_close(ui.welcome_private_markup(app.me.username)),
    )


@app.on_message(filters.command("start") & filters.group)
async def start_group(_, m):
    adder = m.from_user.first_name if m.from_user else "Admin"
    delete_later(m)  # /start ka command hat jayega, card rahega
    await send_group_card(m.chat.id, m.chat.title, adder)


@app.on_message(filters.new_chat_members)
async def bot_added(_, m):
    """Bot group mein add hote hi welcome card apne aap aata hai."""
    if any(user.id == app.me.id for user in m.new_chat_members):
        adder = m.from_user.first_name if m.from_user else "Admin"
        await send_group_card(m.chat.id, m.chat.title, adder)


# ---------- help board ----------

@app.on_message(filters.command("help"))
async def help_cmd(_, m):
    arg = command_args(m).strip().lstrip("/").lower()
    if arg:
        text = ui.command_detail(arg.split()[0])
        if text:
            return await reply(m, text, keep=True, reply_markup=close_only())
        return await reply(m, ui.notice("❔", "Command not found", f"/{esc(arg)} is not in the list. Try /help."))
    await reply(m, ui.help_home_text(), keep=True, reply_markup=ui.help_home_markup())


@app.on_callback_query(filters.regex(r"^help:"))
async def help_callback(_, cq):
    parts = cq.data.split(":")
    action = parts[1]
    if action == "close":
        try:
            await cq.message.delete()
        except RPCError:
            pass
        return await cq.answer()
    if action == "home":
        text, markup = ui.help_home_text(), ui.help_home_markup()
    elif action == "cat" and len(parts) == 3 and parts[2] in ui.CATEGORIES:
        text, markup = ui.category_text(parts[2]), ui.category_markup(parts[2])
    elif action == "mod" and len(parts) == 3 and parts[2] in ui.MODULES:
        text, markup = ui.module_text(parts[2]), ui.module_markup(parts[2])
    else:
        return await cq.answer()
    try:
        await cq.message.edit_text(text, parse_mode=HTML, reply_markup=markup, disable_web_page_preview=True)
    except RPCError:
        pass
    await cq.answer()


# ---------- status aur info ----------

@app.on_message(filters.command("ping"))
async def ping_cmd(_, m):
    t0 = time.time()
    sent = await reply(m, "🏓 Pong...")
    ms = (time.time() - t0) * 1000
    await sent.edit_text(ui.notice("🏓", "Pong", f"Speed: {ms:.0f} ms\nUptime: {uptime()}"), parse_mode=HTML)


@app.on_message(filters.command("stats"))
async def stats_cmd(_, m):
    active = sum(1 for st in STATES.values() if st.playing)
    queued = sum(len(st.tracks) for st in STATES.values())
    body = f"Uptime: {uptime()}\nChats: {store.chat_count()}\nActive streams: {active}\nSongs in queue: {queued}"
    await reply(m, ui.notice("📊", "Bot stats", body))


@app.on_message(filters.command("id"))
async def id_cmd(_, m):
    user = m.reply_to_message.from_user if m.reply_to_message and m.reply_to_message.from_user else m.from_user
    user_id = user.id if user else "N/A"
    await reply(m, ui.notice("🆔", "IDs", f"User: <code>{user_id}</code>\nChat: <code>{m.chat.id}</code>"))


@app.on_message(filters.command("info"))
async def info_cmd(_, m):
    user, _rest = await target_user(m)
    if user is None:
        user = m.from_user
    if user is None:
        return
    username = f"@{user.username}" if user.username else "none"
    body = (
        f"<b>NAME</b>      {mention(user)}\n"
        f"<b>ID</b>        <code>{user.id}</code>\n"
        f"<b>USERNAME</b>  {esc(username)}\n"
        f"<b>BOT</b>       {'yes' if user.is_bot else 'no'}\n"
        f"<b>PREMIUM</b>   {'yes' if getattr(user, 'is_premium', False) else 'no'}"
    )
    await reply(m, ui.notice("👤", "User info", body))


@app.on_message(filters.command("groupinfo") & filters.group)
async def groupinfo_cmd(_, m):
    chat = await app.get_chat(m.chat.id)
    link = f"@{chat.username}" if chat.username else "private group"
    body = (
        f"<b>NAME</b>     {esc(chat.title)}\n"
        f"<b>MEMBERS</b>  {chat.members_count or 'unknown'}\n"
        f"<b>LINK</b>     {esc(link)}\n"
        f"<b>ID</b>       <code>{chat.id}</code>"
    )
    await reply(m, ui.notice("🏷", "Group info", body))


@app.on_message(filters.command("givelink") & filters.group)
async def givelink_cmd(_, m):
    if not await need_admin(m):
        return
    try:
        link = await app.export_chat_invite_link(m.chat.id)
    except RPCError as exc:
        return await reply(m, ui.notice("❌", "Could not create link", esc(exc)))
    await reply(m, ui.notice("🔗", "Group invite link", esc(link.invite_link)), keep=True, reply_markup=close_only())


@app.on_message(filters.command("version"))
async def version_cmd(_, m):
    await reply(m, ui.notice("🤖", "Bot version", "Board 2.0\nPyrogram 2.0.106 · PyTgCalls 2.2.0"))


@app.on_message(filters.command("feedback"))
async def feedback_cmd(_, m):
    text = command_args(m)
    if not text:
        return await reply(m, ui.notice("⚠️", "Usage", "/feedback your message"))
    if not OWNER_ID:
        return await reply(m, ui.notice("⚠️", "Owner not set", "Feedback could not be sent."))
    who = mention(m.from_user) if m.from_user else "Anonymous"
    await app.send_message(OWNER_ID, f"📝 <b>Feedback</b> from {who} (chat {m.chat.id}):\n{esc(text)}", parse_mode=HTML)
    await reply(m, ui.notice("🙏", "Thanks!", "Your feedback was sent to the owner."))


@app.on_message(filters.command("broadcast"))
async def broadcast_cmd(_, m):
    if not m.from_user or m.from_user.id != OWNER_ID:
        return  # owner ke alawa koi ise nahi chala sakta
    text = command_args(m)
    if not text:
        return await reply(m, ui.notice("⚠️", "Usage", "/broadcast your message"))
    sent = failed = 0
    for chat_id in store.chat_ids():
        try:
            await app.send_message(chat_id, esc(text), parse_mode=HTML)
            sent += 1
        except RPCError:
            failed += 1
        await asyncio.sleep(0.5)
    await reply(m, ui.notice("📢", "Broadcast done", f"Sent: {sent}\nFailed: {failed}"))


# ---------- tts aur font ----------

BOLD_UP, BOLD_LOW = 0x1D400, 0x1D41A
MONO_UP, MONO_LOW = 0x1D670, 0x1D68A


def _map_font(text: str, up: int, low: int) -> str:
    out = []
    for ch in text:
        if "A" <= ch <= "Z":
            out.append(chr(up + ord(ch) - ord("A")))
        elif "a" <= ch <= "z":
            out.append(chr(low + ord(ch) - ord("a")))
        else:
            out.append(ch)
    return "".join(out)


@app.on_message(filters.command("font"))
async def font_cmd(_, m):
    text = command_args(m)
    if not text:
        return await reply(m, ui.notice("⚠️", "Usage", "/font your text"))
    bold = esc(_map_font(text, BOLD_UP, BOLD_LOW))
    mono = esc(_map_font(text, MONO_UP, MONO_LOW))
    await reply(m, ui.notice("🔤", "Fonts", f"Bold: {bold}\nMono: {mono}"))


@app.on_message(filters.command("tts"))
async def tts_cmd(_, m):
    args = command_args(m)
    if not args:
        return await reply(m, ui.notice("⚠️", "Usage", "/tts your text  or  /tts hi namaste"))
    lang = "en"
    first, _, rest = args.partition(" ")
    if rest and first.lower() in tts_langs():
        lang, args = first.lower(), rest
    status = await reply(m, ui.progress_text("🎙 VOICE", "making voice", 40, "Generating audio..."), keep=True)
    path = DATA_DIR / f"tts_{m.chat.id}_{m.id}.mp3"
    try:
        await asyncio.to_thread(lambda: gTTS(args, lang=lang).save(str(path)))
        await app.send_audio(m.chat.id, str(path), title="TTS", reply_to_message_id=m.id)
        await status.delete()
    except Exception as exc:
        await status.edit_text(ui.notice("❌", "Voice failed", esc(exc)[:300]), parse_mode=HTML)
        delete_later(status)
    finally:
        if path.exists():
            path.unlink()


# ---------- rules ----------

@app.on_message(filters.command("rules") & filters.group)
async def rules_cmd(_, m):
    rules = store.get(m.chat.id, "rules", "")
    if rules:
        await reply(m, ui.notice("📜", "Group rules", esc(rules)), keep=True, reply_markup=close_only())
    else:
        await reply(m, ui.notice("📜", "No rules yet", "Admins can set them with /setrules."))


@app.on_message(filters.command("setrules") & filters.group)
async def setrules_cmd(_, m):
    if not await need_admin(m):
        return
    text = command_args(m)
    if not text:
        return await reply(m, ui.notice("⚠️", "Usage", "/setrules your rules text"))
    store.put(m.chat.id, "rules", text)
    await reply(m, ui.notice("✅", "Rules saved"))


@app.on_message(filters.command("clearrules") & filters.group)
async def clearrules_cmd(_, m):
    if not await need_admin(m):
        return
    store.put(m.chat.id, "rules", "")
    await reply(m, ui.notice("🗑", "Rules cleared"))
