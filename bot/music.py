"""Music: queue, voice chat playback (PyTgCalls + assistant), FETCHING/BUFFERING animation,
ek hi Now Playing card, aur chat saaf rakhne wale notices (kuch seconds baad apne aap hatte hain)."""
import asyncio
import logging
import os
import random
import time
from collections import deque
from dataclasses import dataclass

from pyrogram import enums, filters
from pyrogram.errors import RPCError, UserAlreadyParticipant, UserNotParticipant
from pytgcalls import filters as call_filters
from pytgcalls.exceptions import NoActiveGroupCall, NoAudioSourceFound
from pytgcalls.types import AudioQuality, MediaStream, StreamEnded
from yt_dlp import YoutubeDL

from . import store, ui
from .clients import app, assistant, call
from .config import COOKIES_FILE, DATA_DIR, MAX_SONG_SECONDS
from .helpers import (
    can_control_music,
    command_args,
    delete_later,
    delete_quiet,
    esc,
    fmt_time,
    is_group_admin,
    mention,
    reply,
)

LOG = logging.getLogger("music")
HTML = enums.ParseMode.HTML


@dataclass
class Track:
    title: str
    url: str
    duration: int
    requester: str


class ChatState:
    def __init__(self) -> None:
        self.tracks: deque = deque()  # pehla item = abhi chal raha gaana
        self.loop = 0
        self.playing = False
        self.paused = False
        self.started_at = 0.0
        self.np_msg = None  # sirf ek Now Playing card chalta hai


STATES: dict[int, ChatState] = {}


def state(chat_id: int) -> ChatState:
    return STATES.setdefault(chat_id, ChatState())


# ---------- yt-dlp (blocking, isliye thread mein chalta hai) ----------

def _opts() -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": "bestaudio/best",
        "default_search": "ytsearch1",
        "socket_timeout": 20,
    }
    if COOKIES_FILE.exists():
        opts["cookiefile"] = str(COOKIES_FILE)
    return opts


def lookup(query: str) -> dict:
    """Naam ya link se gaana dhoondhta hai. Full info leta hai, taaki video ID pakki mile."""
    with YoutubeDL(_opts()) as ydl:
        info = ydl.extract_info(query, download=False)
    if info.get("entries") is not None:
        entries = [e for e in info["entries"] if e]
        if not entries:
            raise ValueError("no results")
        info = entries[0]
    vid = info.get("id")
    if not vid:
        raise ValueError("no results")  # ID nahi mili, matlab YouTube ne khaali jawab diya
    url = info.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}"
    return {
        "title": info.get("title") or query,
        "url": url,
        "duration": int(info.get("duration") or 0),
    }


def stream_info(url: str) -> dict:
    with YoutubeDL(_opts()) as ydl:
        info = ydl.extract_info(url, download=False)
    if info.get("entries"):
        info = info["entries"][0]
    media = info.get("url")
    if not media and info.get("requested_formats"):
        media = info["requested_formats"][0]["url"]
    if not media:
        raise ValueError("no audio url")
    return {"url": media, "headers": info.get("http_headers") or {}}


def download_audio(url: str) -> tuple[str, str]:
    out_dir = DATA_DIR / "songs"
    out_dir.mkdir(parents=True, exist_ok=True)
    opts = _opts()
    opts.update({
        "outtmpl": str(out_dir / "%(id)s.%(ext)s"),
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
        ],
    })
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    return str(out_dir / f"{info['id']}.mp3"), info.get("title") or "song"


# ---------- assistant account (voice chat join) ----------

_assistant_id = None
_dialogs_loaded = False


async def _load_assistant_peers() -> None:
    """Assistant ka session memory mein hai. Restart ke baad group ki info nahi hoti,
    isliye ek baar saare dialogs load karte hain taaki group pehchana jaye."""
    global _dialogs_loaded
    if _dialogs_loaded:
        return
    try:
        async for _ in assistant.get_dialogs():
            pass
        _dialogs_loaded = True
    except Exception as exc:
        LOG.warning("assistant dialogs load failed: %s", exc)


async def _member_state(chat_id: int) -> str:
    """Returns: member, out, banned, ya unknown."""
    try:
        member = await assistant.get_chat_member(chat_id, _assistant_id)
    except UserNotParticipant:
        return "out"
    except RPCError as exc:
        LOG.warning("assistant member check failed: %s", exc)
        return "unknown"
    if member.status == enums.ChatMemberStatus.BANNED:
        return "banned"
    if member.status == enums.ChatMemberStatus.LEFT:
        return "out"
    return "member"


async def ensure_assistant(chat_id: int) -> tuple[bool, str]:
    """Returns (ok, reason). ok=True matlab assistant group mein hai ya join ho gaya."""
    global _assistant_id
    if _assistant_id is None:
        _assistant_id = (await assistant.get_me()).id
    await _load_assistant_peers()

    now = await _member_state(chat_id)
    if now == "member":
        return True, ""
    if now == "banned":
        return False, "The assistant account is banned in this group. Unban it in group settings, then try again."

    try:
        chat = await app.get_chat(chat_id)
    except RPCError as exc:
        return False, f"Bot cannot read this group: {exc}"

    if chat.username:
        target = chat.username
    else:
        try:
            # Yahan invite link ki string chahiye (.invite_link), pura object nahi
            target = (await app.export_chat_invite_link(chat_id)).invite_link
        except RPCError:
            return False, "Give the bot the 'Invite users via link' admin right. Then the assistant can join."

    try:
        await assistant.join_chat(target)
        return True, ""
    except UserAlreadyParticipant:
        return True, ""
    except RPCError as exc:
        text = str(exc).upper()
        if "INVITE_REQUEST_SENT" in text or "JOIN_REQUEST" in text:
            # Group mein join request maangi gayi hai. Bot ka auto-accept approve karega, thoda wait karo.
            await asyncio.sleep(5)
            if await _member_state(chat_id) == "member":
                return True, ""
            return False, "Join request sent. Approve the assistant in the group's join requests, or send /acceptall."
        if "BANNED" in text:
            return False, "The assistant account is banned in this group. Unban it, then try again."
        LOG.warning("assistant join failed: %s", exc)
        return False, f"Assistant could not join: {exc}"
    except Exception as exc:
        LOG.warning("assistant join failed: %s", exc)
        return False, "Assistant could not join. Check the Railway logs."


# ---------- message helpers ----------

def friendly_error(exc: Exception, title: str) -> str:
    """Raw link ya technical error ki jagah saaf card."""
    text = str(exc).lower()
    if isinstance(exc, NoActiveGroupCall):
        return ui.notice("⚠️", "Voice chat is off", "Start a voice chat in this group, then send /play again.")
    if isinstance(exc, NoAudioSourceFound):
        return ui.notice("❌", "No audio found", f"{esc(title)} has no playable audio. Try another track.")
    if str(exc) == "no results" or "truncated" in text:
        return ui.notice(
            "❌", "Nothing found",
            "YouTube gave no result. Try another name, or check the YOUTUBE_COOKIES setup in README.",
        )
    if "confirm you" in text or "not a bot" in text:
        return ui.notice("❌", "YouTube blocked this request", "Owner needs to set YOUTUBE_COOKIES. See README.")
    return ui.notice("❌", "Could not play", f"{esc(title)}. Check the name or link and try again.")


async def _show(chat_id, text, msg=None, markup=None, transient=False):
    """Bot ka message dikhata hai: given msg ko edit karke, nahi ho to naya bhejkar.
    transient=True matlab kuch seconds baad apne aap delete (error aur notices ke liye)."""
    sent = None
    if msg is not None:
        try:
            await msg.edit_text(text, parse_mode=HTML, reply_markup=markup, disable_web_page_preview=True)
            sent = msg
        except RPCError:
            sent = None
    if sent is None:
        sent = await app.send_message(
            chat_id, text, parse_mode=HTML, reply_markup=markup, disable_web_page_preview=True
        )
    if transient:
        delete_later(sent)
    return sent


async def _edit(msg, text: str) -> None:
    try:
        await msg.edit_text(text, parse_mode=HTML, disable_web_page_preview=True)
    except RPCError:
        pass


async def _animate(msg, head: str, title: str, task, note: str) -> None:
    """Progress bar 20 se 90 tak badhta hai. Har edit ke beech 2 second ka gap, taaki Telegram flood wait na de."""
    for pct in (20, 45, 70, 90):
        if task.done():
            break
        await _edit(msg, ui.progress_text(head, title, pct, note))
        await asyncio.sleep(2)


def _replace_np(st: ChatState, new_msg) -> None:
    """Purana Now Playing card hata kar naya rakhta hai. Ek hi card chalta hai."""
    old = st.np_msg
    st.np_msg = new_msg
    if old is not None and (new_msg is None or old.id != new_msg.id):
        delete_later(old, delay=0)


# ---------- playback ----------

async def _start_stream(chat_id: int, track: Track) -> None:
    info = await asyncio.to_thread(stream_info, track.url)
    stream = MediaStream(
        info["url"],
        audio_parameters=AudioQuality.HIGH,
        video_flags=MediaStream.Flags.IGNORE,
        headers=info["headers"] or None,
    )
    await call.play(chat_id, stream)


async def _advance(chat_id: int, drop_current: bool, msg=None, announce: bool = True) -> None:
    """Queue ka agla gaana chalata hai. drop_current=True matlab current gaana queue se hatao."""
    st = state(chat_id)
    if drop_current and st.tracks:
        st.tracks.popleft()
    while st.tracks:
        track = st.tracks[0]
        try:
            await _start_stream(chat_id, track)
        except Exception as exc:
            LOG.warning("play failed for %s: %s", track.title, exc)
            st.tracks.popleft()
            await _show(chat_id, friendly_error(exc, track.title), msg, transient=True)
            msg = None
            if isinstance(exc, NoActiveGroupCall):
                st.tracks.clear()
            continue
        st.playing, st.paused, st.started_at = True, False, time.time()
        if announce:
            card = ui.now_playing_text(track.title, fmt_time(track.duration), track.requester)
            sent = await _show(chat_id, card, msg, ui.np_markup(track.url, False, st.loop > 0))
            _replace_np(st, sent)
        elif msg is not None:
            delete_later(msg, delay=0)
        return
    st.playing, st.paused, st.loop = False, False, 0
    _replace_np(st, None)
    try:
        await call.leave_call(chat_id)
    except Exception:
        pass
    await _show(chat_id, ui.notice("✅", "Queue ended", "Left the voice chat."), msg, transient=True)


async def _stop(chat_id: int) -> None:
    st = state(chat_id)
    st.tracks.clear()
    st.playing, st.paused, st.loop = False, False, 0
    _replace_np(st, None)
    try:
        await call.leave_call(chat_id)
    except Exception:
        pass


async def _refresh_np(message, st: ChatState) -> None:
    """Now Playing card ke buttons ko current state ke hisaab se badalta hai."""
    if not st.tracks or message is None:
        return
    track = st.tracks[0]
    try:
        await message.edit_reply_markup(ui.np_markup(track.url, st.paused, st.loop > 0))
    except RPCError:
        pass


if call is not None:

    @call.on_update(call_filters.stream_end())
    async def _on_stream_end(_, update: StreamEnded):
        st = state(update.chat_id)
        if not st.playing or time.time() - st.started_at < 3:
            return  # purane stream ka spurious end event ignore karo
        repeat = st.loop > 0
        if repeat:
            st.loop -= 1
        await _advance(update.chat_id, drop_current=not repeat, announce=not repeat)


async def _guard(m) -> bool:
    """True return kare to command roko (voice chat off ho ya permission nahi)."""
    if call is None:
        await reply(m, ui.notice("⚠️", "Voice chat is off", "Owner has not set STRING_SESSION."))
        return True
    if not await can_control_music(m):
        await reply(m, ui.notice("🚫", "Admins only", "Only admins or auth users can control playback."))
        return True
    return False


# ---------- commands ----------

@app.on_message(filters.command(["play", "playforce"]) & filters.group)
async def play_cmd(_, m):
    force = m.command[0] == "playforce"
    query = command_args(m)
    if not query:
        return await reply(m, ui.notice("🎵", "What should I play?", "Send a song name or link.\nExample: /play tum hi ho"))
    if force and await _guard(m):
        return
    if call is None:
        return await reply(m, ui.notice("⚠️", "Voice chat is off", "Owner has not set STRING_SESSION."))

    chat_id = m.chat.id
    st = state(chat_id)
    # keep=True: command hat jayega, par ye status message gane ke card mein badal jayega
    status = await reply(m, ui.progress_text("⚡ FETCHING", query, 10, "Resolving ultra-fast stream..."), keep=True)
    task = asyncio.create_task(asyncio.to_thread(lookup, query))
    await _animate(status, "⚡ FETCHING", query, task, "Resolving ultra-fast stream...")
    try:
        meta = await task
    except Exception as exc:
        LOG.warning("lookup failed for %r: %s", query, exc)
        return await _show(chat_id, friendly_error(exc, query), status, transient=True)

    requester = mention(m.from_user) if m.from_user else "Admin"
    track = Track(meta["title"], meta["url"], meta["duration"], requester)

    if st.playing:
        if force:
            st.tracks.insert(1, track)  # agla gaana ye hoga
            st.loop = 0
            await _show(chat_id, ui.notice("⏭", "Playing next", esc(track.title)), status, transient=True)
            return await _advance(chat_id, drop_current=True)
        st.tracks.append(track)
        return await _show(
            chat_id,
            ui.notice("✅", f"Added to queue #{len(st.tracks) - 1}", esc(track.title)),
            status,
            transient=True,
        )

    await _show(chat_id, ui.progress_text("🔊 BUFFERING", track.title, 40, "Buffering lossless VC audio..."), status)
    ok, reason = await ensure_assistant(chat_id)
    if not ok:
        return await _show(
            chat_id,
            ui.notice("❌", "Assistant is not in this group", esc(reason)),
            status,
            transient=True,
        )
    await _show(chat_id, ui.progress_text("🔊 BUFFERING", track.title, 75, "Almost there..."), status)
    st.tracks.clear()
    if force:
        st.tracks.appendleft(track)
    else:
        st.tracks.append(track)
    await _advance(chat_id, drop_current=False, msg=status)


@app.on_message(filters.command("pause") & filters.group)
async def pause_cmd(_, m):
    if await _guard(m):
        return
    st = state(m.chat.id)
    if not st.playing or st.paused:
        return await reply(m, ui.notice("⏸", "Nothing to pause"))
    await call.pause(m.chat.id)
    st.paused = True
    await reply(m, ui.notice("⏸", "Paused"))


@app.on_message(filters.command("resume") & filters.group)
async def resume_cmd(_, m):
    if await _guard(m):
        return
    st = state(m.chat.id)
    if not st.paused:
        return await reply(m, ui.notice("▶️", "Nothing is paused"))
    await call.resume(m.chat.id)
    st.paused = False
    await reply(m, ui.notice("▶️", "Resumed"))


@app.on_message(filters.command("skip") & filters.group)
async def skip_cmd(_, m):
    if await _guard(m):
        return
    st = state(m.chat.id)
    if not st.playing:
        return await reply(m, ui.notice("⏭", "Nothing is playing"))
    st.loop = 0
    await _advance(m.chat.id, drop_current=True)


@app.on_message(filters.command(["stop", "end"]) & filters.group)
async def stop_cmd(_, m):
    if await _guard(m):
        return
    await _stop(m.chat.id)
    await reply(m, ui.notice("⏹", "Stopped", "Queue cleared and left the voice chat."))


@app.on_message(filters.command("queue") & filters.group)
async def queue_cmd(_, m):
    st = state(m.chat.id)
    if not st.tracks:
        return await reply(m, ui.notice("📭", "Queue is empty", "Send /play to add a song."), keep=True)
    first = st.tracks[0]
    label = "⏸ PAUSED" if st.paused else "▶️ PLAYING"
    lines = [f"<b>{label}</b>  {esc(first.title)}"]
    if st.loop:
        lines.append(f"🔁 Loop: {st.loop} more times")
    for idx, track in enumerate(list(st.tracks)[1:11], start=2):
        lines.append(f"{idx}. {esc(track.title)}")
    if len(st.tracks) > 11:
        lines.append(f"... and {len(st.tracks) - 11} more")
    await reply(m, ui.notice("📜", "Queue", "\n".join(lines)), keep=True)


@app.on_message(filters.command("loop") & filters.group)
async def loop_cmd(_, m):
    if await _guard(m):
        return
    arg = command_args(m).lower()
    st = state(m.chat.id)
    if arg in ("off", "0"):
        st.loop = 0
    elif arg.isdigit() and 1 <= int(arg) <= 10:
        st.loop = int(arg)
    else:
        return await reply(m, ui.notice("⚠️", "Usage", "/loop 3 (1 to 10)  or  /loop off"))
    await reply(m, ui.notice("🔁", f"Loop {'on: ' + str(st.loop) + ' times' if st.loop else 'off'}"))


@app.on_message(filters.command("shuffle") & filters.group)
async def shuffle_cmd(_, m):
    if await _guard(m):
        return
    st = state(m.chat.id)
    if len(st.tracks) < 3:
        return await reply(m, ui.notice("🔀", "Not enough songs", "Shuffle needs at least 2 songs after the current one."))
    rest = list(st.tracks)[1:]
    random.shuffle(rest)
    st.tracks = deque([st.tracks[0], *rest])
    await reply(m, ui.notice("🔀", "Queue shuffled"))


@app.on_message(filters.command("song"))
async def song_cmd(_, m):
    query = command_args(m)
    if not query:
        return await reply(m, ui.notice("🎵", "Usage", "/song name or link"))
    status = await reply(m, ui.progress_text("📥 DOWNLOADING", query, 20, "Fetching the audio..."), keep=True)
    path = None
    try:
        meta = await asyncio.to_thread(lookup, query)
        if meta["duration"] and meta["duration"] > MAX_SONG_SECONDS:
            return await _show(m.chat.id, ui.notice("❌", "Song is too long", "Try a shorter track."), status, transient=True)
        await _show(m.chat.id, ui.progress_text("📥 DOWNLOADING", meta["title"], 60, "Converting to mp3..."), status)
        path, title = await asyncio.to_thread(download_audio, meta["url"])
        await app.send_audio(m.chat.id, path, title=title, duration=meta["duration"], reply_to_message_id=m.id)
        await delete_quiet(status)
    except Exception as exc:
        LOG.warning("song failed for %r: %s", query, exc)
        await _show(m.chat.id, friendly_error(exc, query), status, transient=True)
    finally:
        if path and os.path.exists(path):
            os.remove(path)


# ---------- now playing buttons ----------

@app.on_callback_query(filters.regex(r"^mc:(pause|resume|skip|stop|loop)$"))
async def music_buttons(_, cq):
    chat_id = cq.message.chat.id
    allowed = await is_group_admin(chat_id, cq.from_user.id) or cq.from_user.id in store.get(chat_id, "auth", [])
    if not allowed:
        return await cq.answer("Only admins or auth users can control playback.", show_alert=True)
    if call is None:
        return await cq.answer("Voice chat is off.", show_alert=True)
    st = state(chat_id)
    action = cq.data.split(":")[1]
    if action in ("pause", "resume"):
        if not st.playing:
            return await cq.answer("Nothing is playing.")
        if action == "pause" and not st.paused:
            await call.pause(chat_id)
            st.paused = True
        elif action == "resume" and st.paused:
            await call.resume(chat_id)
            st.paused = False
        await cq.answer("Paused" if st.paused else "Playing")
        return await _refresh_np(cq.message, st)
    if action == "skip":
        await cq.answer("Skipping")
        st.loop = 0
        return await _advance(chat_id, drop_current=True)
    if action == "stop":
        await _stop(chat_id)  # Now Playing card bhi hat jayega
        return await cq.answer("Stopped")
    if action == "loop":
        st.loop = 0 if st.loop else 3
        await cq.answer("Loop on (3)" if st.loop else "Loop off")
        return await _refresh_np(cq.message, st)


# ---------- voice chat service cards ----------

@app.on_message(filters.group & filters.service, group=3)
async def voice_chat_events(_, m):
    by = mention(m.from_user) if m.from_user else "Unknown"
    if getattr(m, "video_chat_started", None):
        await _show(m.chat.id, ui.vc_live_text(by), transient=True)
    elif getattr(m, "video_chat_ended", None):
        await _stop(m.chat.id)
        await _show(m.chat.id, ui.notice("⚪", "Voice chat ended", "Queue cleared."), transient=True)
