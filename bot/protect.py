
"""Protection: links/stickers lock, abuse aur blacklist filter, nightmode, welcome,
auto-accept aur pending join requests. Filter ki warning kuch seconds baad hat jati hai."""
import re

from pyrogram import enums, filters
from pyrogram.errors import RPCError
from pyrogram.types import ChatPermissions

from . import store, ui
from .clients import app
from .helpers import (
    command_args,
    delete_later,
    esc,
    has_bad_word,
    has_link,
    is_approved,
    is_command,
    is_sender_admin,
    mention,
    need_admin,
    reply,
)
from .moderation import add_warning

HTML = enums.ParseMode.HTML
LOCK_TYPES = ("links", "stickers")
FULL_PERMS = ChatPermissions(
    can_send_messages=True,
    can_send_media_messages=True,
    can_send_other_messages=True,
    can_send_polls=True,
    can_add_web_page_previews=True,
    can_invite_users=True,
)
MUTE_ALL = ChatPermissions(can_send_messages=False)


def _has_word(text: str, words) -> bool:
    low = (text or "").lower()
    return any(re.search(rf"\b{re.escape(w)}\b", low) for w in words)


@app.on_message(filters.command(["lock", "unlock"]) & filters.group)
async def lock_cmd(_, m):
    if not await need_admin(m):
        return
    kind = command_args(m).lower()
    if kind not in LOCK_TYPES:
        return await reply(m, ui.notice("⚠️", "Usage", "/lock links  or  /lock stickers"))
    locks = store.get(m.chat.id, "locks", {})
    locks[kind] = m.command[0] == "lock"
    store.put(m.chat.id, "locks", locks)
    icon, word = ("🔒", "locked") if locks[kind] else ("🔓", "unlocked")
    await reply(m, ui.notice(icon, f"{kind.capitalize()} {word}"))


@app.on_message(filters.command("locks") & filters.group)
async def locks_cmd(_, m):
    locks = store.get(m.chat.id, "locks", {})
    rows = [f"{'🔒' if locks.get(k) else '🔓'} <b>{k}</b>: {'on' if locks.get(k) else 'off'}" for k in LOCK_TYPES]
    rows.append(f"🛡 <b>abuse</b>: {'on' if store.get(m.chat.id, 'abuse', True) else 'off'}")
    rows.append(f"📥 <b>autoaccept</b>: {'on' if store.get(m.chat.id, 'autoaccept', True) else 'off'}")
    rows.append(f"🌙 <b>nightmode</b>: {'on' if store.get(m.chat.id, 'nightmode', False) else 'off'}")
    rows.append(f"👋 <b>welcome</b>: {'on' if store.get(m.chat.id, 'welcome', False) else 'off'}")
    await reply(m, ui.notice("🔐", "Protection status", "\n".join(rows)), keep=True)


@app.on_message(filters.command(["abuse", "autoaccept"]) & filters.group)
async def toggle_cmd(_, m):
    if not await need_admin(m):
        return
    key = m.command[0]
    arg = command_args(m).lower()
    if arg not in ("on", "off"):
        return await reply(m, ui.notice("⚠️", "Usage", f"/{key} on  or  /{key} off"))
    store.put(m.chat.id, key, arg == "on")
    await reply(m, ui.notice("✅", f"{key} is {arg}"))


# ---------- blacklist ----------

@app.on_message(filters.command("blacklist") & filters.group)
async def blacklist_list(_, m):
    words = store.get(m.chat.id, "blacklist", [])
    stickers = store.get(m.chat.id, "blsticker", [])
    body = (
        f"<b>WORDS</b>     {', '.join(esc(w) for w in words) or 'none'}\n"
        f"<b>STICKERS</b>  {len(stickers)} blacklisted"
    )
    await reply(m, ui.notice("⛔", "Blacklist", body), keep=True)


@app.on_message(filters.command(["addblacklist", "unblacklist"]) & filters.group)
async def blacklist_words(_, m):
    if not await need_admin(m):
        return
    words_in = command_args(m).replace(",", " ").lower().split()
    if not words_in:
        return await reply(m, ui.notice("⚠️", "Usage", "/addblacklist word1 word2"))
    words = store.get(m.chat.id, "blacklist", [])
    if m.command[0] == "addblacklist":
        added = [w for w in words_in if w not in words]
        words.extend(added)
        text = ", ".join(esc(w) for w in added) or "Already in the blacklist"
        store.put(m.chat.id, "blacklist", words)
        return await reply(m, ui.notice("⛔", "Added", text))
    removed = [w for w in words_in if w in words]
    for w in removed:
        words.remove(w)
    store.put(m.chat.id, "blacklist", words)
    await reply(m, ui.notice("✅", "Removed", ", ".join(esc(w) for w in removed) or "Not in the blacklist"))


@app.on_message(filters.command(["addblsticker", "unblsticker"]) & filters.group)
async def blacklist_sticker(_, m):
    if not await need_admin(m):
        return
    target = m.reply_to_message
    if not target or not target.sticker:
        return await reply(m, ui.notice("⚠️", "Reply to a sticker", "Reply to the sticker, then send the command."))
    uid = target.sticker.file_unique_id
    stickers = store.get(m.chat.id, "blsticker", [])
    if m.command[0] == "addblsticker":
        if uid not in stickers:
            stickers.append(uid)
        text = "Sticker blacklisted."
    else:
        if uid in stickers:
            stickers.remove(uid)
        text = "Sticker removed from the blacklist."
    store.put(m.chat.id, "blsticker", stickers)
    await reply(m, ui.notice("⛔", text))


# ---------- nightmode aur welcome ----------

@app.on_message(filters.command("nightmode") & filters.group)
async def nightmode_cmd(_, m):
    if not await need_admin(m):
        return
    arg = command_args(m).lower()
    if arg not in ("on", "off"):
        return await reply(m, ui.notice("⚠️", "Usage", "/nightmode on  or  /nightmode off"))
    try:
        await app.set_chat_permissions(m.chat.id, MUTE_ALL if arg == "on" else FULL_PERMS)
    except RPCError as exc:
        return await reply(m, ui.notice("❌", "Could not change permissions", esc(exc)))
    store.put(m.chat.id, "nightmode", arg == "on")
    icon, text = ("🌙", "Night mode on. Only admins can send messages.") if arg == "on" else ("☀️", "Night mode off.")
    await reply(m, ui.notice(icon, text))


@app.on_message(filters.command("welcome") & filters.group)
async def welcome_cmd(_, m):
    if not await need_admin(m):
        return
    arg = command_args(m).lower()
    if arg not in ("on", "off"):
        return await reply(m, ui.notice("⚠️", "Usage", "/welcome on  or  /welcome off"))
    store.put(m.chat.id, "welcome", arg == "on")
    await reply(m, ui.notice("👋", f"Welcome message is {arg}"))


@app.on_message(filters.command("setwelcome") & filters.group)
async def setwelcome_cmd(_, m):
    if not await need_admin(m):
        return
    text = command_args(m)
    if not text:
        return await reply(m, ui.notice("⚠️", "Usage", "/setwelcome Hello {name}, welcome to {chat}!"))
    store.put(m.chat.id, "welcome_text", text)
    await reply(m, ui.notice("✅", "Welcome text saved"))


@app.on_message(filters.new_chat_members & filters.group, group=2)
async def new_member_welcome(_, m):
    if not store.get(m.chat.id, "welcome", False):
        return
    template = store.get(m.chat.id, "welcome_text") or "👋 Welcome {name} to {chat}!"
    for user in m.new_chat_members[:5]:
        if user.is_bot:
            continue
        text = esc(template).replace("{name}", mention(user)).replace("{chat}", esc(m.chat.title))
        await app.send_message(m.chat.id, text, parse_mode=HTML, disable_web_page_preview=True)


# ---------- filters (group=1) ----------

@app.on_message(filters.group & ~filters.service, group=1)
async def guard(_, m):
    """Har group message check karta hai. Commands skip hote hain. Admins aur approved users par filter nahi."""
    if is_command(m) or not m.from_user or m.from_user.is_bot:
        return
    chat_id = m.chat.id
    locks = store.get(chat_id, "locks", {})
    text = m.text or m.caption or ""
    if locks.get("links") and has_link(m):
        reason = "links"
    elif locks.get("stickers") and m.sticker:
        reason = "stickers"
    elif m.sticker and m.sticker.file_unique_id in store.get(chat_id, "blsticker", []):
        reason = "blacklisted sticker"
    elif _has_word(text, store.get(chat_id, "blacklist", [])):
        reason = "blacklisted word"
    elif store.get(chat_id, "abuse", True) and has_bad_word(text):
        reason = "abuse"
    else:
        return
    if is_approved(chat_id, m.from_user.id) or await is_sender_admin(m):
        return
    try:
        await m.delete()
    except RPCError:
        return
    if reason == "abuse":
        try:
            warning = await add_warning(chat_id, m.from_user, "abuse")
            sent = await app.send_message(chat_id, warning, parse_mode=HTML)
            delete_later(sent)
        except RPCError:
            pass


# ---------- join requests ----------

@app.on_chat_join_request()
async def join_request(_, req):
    chat_id = req.chat.id
    if store.get(chat_id, "autoaccept", True):
        try:
            await req.approve()
        except RPCError:
            pass
        return
    pending = store.get(chat_id, "pending", [])
    if req.from_user.id not in pending:
        pending.append(req.from_user.id)
        store.put(chat_id, "pending", pending)


@app.on_message(filters.command("acceptall") & filters.group)
async def acceptall_cmd(_, m):
    if not await need_admin(m):
        return
    pending = store.get(m.chat.id, "pending", [])
    done = 0
    for user_id in pending:
        try:
            await app.approve_chat_join_request(m.chat.id, user_id)
            done += 1
        except RPCError:
            pass
    store.put(m.chat.id, "pending", [])
    await reply(m, ui.notice("✅", "Join requests approved", f"{done} of {len(pending)} approved."))
