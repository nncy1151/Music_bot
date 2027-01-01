"""Games: Tic-Tac-Toe (2 players), Rock-Paper-Scissors, Truth or Dare aur leaderboard.
Board mein CLOSE button hai. Game khatam hone par board kuch seconds baad apne aap hat jata hai."""
import random

from pyrogram import enums, filters
from pyrogram.errors import RPCError
from pyrogram.types import InlineKeyboardButton as Btn
from pyrogram.types import InlineKeyboardMarkup

from . import store, ui
from .clients import app
from .helpers import delete_later, esc, mention, reply

HTML = enums.ParseMode.HTML
GAME_END_DELAY = 30  # game khatam hone ke baad board itne seconds mein hat jayega
WIN_LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
SYMBOL = {"X": "❌", "O": "⭕", None: "▫️"}
GAMES: dict = {}  # (chat_id, game_message_id) -> state
RPS_NAME = {"r": "✊ Rock", "p": "✋ Paper", "s": "✌️ Scissors"}
BEATS = {"r": "s", "p": "r", "s": "p"}  # key jo value ko harata hai
TRUTHS = [
    "What is your most embarrassing music taste?",
    "Who in this group would you trust with a secret?",
    "What is the last lie you told?",
    "What is your most played song this month?",
    "Have you ever left a group chat without saying anything?",
    "What is something you are scared to admit?",
    "Which group member is most likely to become famous?",
    "What is the silliest thing you have cried about?",
]
DARES = [
    "Send a voice note singing the first line of your favourite song.",
    "Type your next message using only emojis.",
    "Send 'I love this group' in capital letters.",
    "Send the most recent song you listened to.",
    "Compliment the group admin in one sentence.",
    "Write a two-line poem about the person who sent /tod.",
    "Change your display name to a funny one for 10 minutes.",
    "Send a sticker that describes your mood today.",
]


def _close_row():
    return [Btn("✖ CLOSE", callback_data="help:close")]


def _close_only() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([_close_row()])


def _tod_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [Btn("🗣 TRUTH", callback_data="tod:t"), Btn("🔥 DARE", callback_data="tod:d")],
        _close_row(),
    ])


def add_point(chat_id: int, user_id: int) -> None:
    points = store.get(chat_id, "points", {})
    key = str(user_id)
    points[key] = points.get(key, 0) + 1
    store.put(chat_id, "points", points)


def rps_outcome(user_move: str, bot_move: str) -> str:
    if user_move == bot_move:
        return "draw"
    return "win" if BEATS[user_move] == bot_move else "lose"


def winner_of(board):
    for a, b, c in WIN_LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    return None


def _board_markup(gid: int, board) -> InlineKeyboardMarkup:
    rows = []
    for r in range(3):
        rows.append([Btn(SYMBOL[board[r * 3 + c]], callback_data=f"ttt:{gid}:{r * 3 + c}") for c in range(3)])
    rows.append(_close_row())
    return InlineKeyboardMarkup(rows)


def _ttt_text(g, note: str) -> str:
    o_name = g["names"]["O"] or "waiting for player 2"
    return (
        "🎮 <b>TIC-TAC-TOE</b>\n"
        + ui.quote(f"❌ {g['names']['X']}  vs  ⭕ {o_name}")
        + f"\n{note}"
    )


# ---------- tic-tac-toe ----------

@app.on_message(filters.command("ttt") & filters.group)
async def ttt_cmd(_, m):
    g = {
        "board": [None] * 9,
        "turn": "X",
        "ids": {"X": m.from_user.id, "O": None},
        "names": {"X": mention(m.from_user), "O": None},
    }
    GAMES[(m.chat.id, m.id)] = g
    await reply(
        m,
        _ttt_text(g, "Tap a cell to play. The next person to tap joins as ⭕."),
        keep=True,
        reply_markup=_board_markup(m.id, g["board"]),
    )


@app.on_callback_query(filters.regex(r"^ttt:\d+:\d$"))
async def ttt_move(_, cq):
    _, gid, idx_text = cq.data.split(":")
    idx = int(idx_text)
    key = (cq.message.chat.id, int(gid))
    g = GAMES.get(key)
    if g is None:
        return await cq.answer("This game is over.", show_alert=True)
    uid = cq.from_user.id
    if uid == g["ids"]["X"]:
        mark = "X"
    elif g["ids"]["O"] in (None, uid):
        if g["ids"]["O"] is None:
            g["ids"]["O"] = uid
            g["names"]["O"] = mention(cq.from_user)
        mark = "O"
    else:
        return await cq.answer("This game is not yours.", show_alert=True)
    if mark != g["turn"]:
        return await cq.answer("Not your turn yet.")
    if g["board"][idx]:
        return await cq.answer("That cell is taken.")

    g["board"][idx] = mark
    win = winner_of(g["board"])
    try:
        if win or all(g["board"]):
            GAMES.pop(key, None)
            if win:
                add_point(key[0], g["ids"][win])
                note = f"🏆 Winner: {g['names'][win]}"
            else:
                note = "🤝 It is a draw!"
            await cq.message.edit_text(_ttt_text(g, note), parse_mode=HTML, reply_markup=_close_only())
            delete_later(cq.message, delay=GAME_END_DELAY)
        else:
            g["turn"] = "O" if mark == "X" else "X"
            turn_name = g["names"][g["turn"]] or "waiting for player 2"
            note = f"Turn: {SYMBOL[g['turn']]} {turn_name}"
            await cq.message.edit_text(
                _ttt_text(g, note), parse_mode=HTML, reply_markup=_board_markup(int(gid), g["board"])
            )
    except RPCError:
        pass
    await cq.answer()


# ---------- rock paper scissors ----------

@app.on_message(filters.command("rps") & filters.group)
async def rps_cmd(_, m):
    uid = m.from_user.id
    markup = InlineKeyboardMarkup([
        [
            Btn("✊ ROCK", callback_data=f"rps:{uid}:r"),
            Btn("✋ PAPER", callback_data=f"rps:{uid}:p"),
            Btn("✌️ SCISSORS", callback_data=f"rps:{uid}:s"),
        ],
        _close_row(),
    ])
    await reply(
        m,
        "✊✋✌️ <b>ROCK · PAPER · SCISSORS</b>\n" + ui.quote("Choose your move against the bot."),
        keep=True,
        reply_markup=markup,
    )


@app.on_callback_query(filters.regex(r"^rps:\d+:[rps]$"))
async def rps_play(_, cq):
    _, owner, choice = cq.data.split(":")
    if cq.from_user.id != int(owner):
        return await cq.answer("This game is not yours.", show_alert=True)
    bot_move = random.choice("rps")
    result = rps_outcome(choice, bot_move)
    if result == "win":
        add_point(cq.message.chat.id, cq.from_user.id)
    verdict = {"win": "🏆 You win!", "lose": "💀 The bot wins.", "draw": "🤝 Draw!"}[result]
    text = (
        "✊✋✌️ <b>ROCK · PAPER · SCISSORS</b>\n"
        + ui.quote(f"You: {RPS_NAME[choice]}\nBot: {RPS_NAME[bot_move]}")
        + f"\n<b>{verdict}</b>"
    )
    try:
        await cq.message.edit_text(text, parse_mode=HTML, reply_markup=_close_only())
        delete_later(cq.message, delay=GAME_END_DELAY)
    except RPCError:
        pass
    await cq.answer()


# ---------- truth or dare ----------

@app.on_message(filters.command("tod") & filters.group)
async def tod_cmd(_, m):
    await reply(m, "🎲 <b>TRUTH OR DARE</b>\n" + ui.quote("Pick one."), keep=True, reply_markup=_tod_markup())


@app.on_callback_query(filters.regex(r"^tod:[td]$"))
async def tod_pick(_, cq):
    kind = cq.data.split(":")[1]
    if kind == "t":
        text = "🗣 <b>TRUTH</b>\n" + ui.quote(esc(random.choice(TRUTHS)))
    else:
        text = "🔥 <b>DARE</b>\n" + ui.quote(esc(random.choice(DARES)))
    try:
        await cq.message.edit_text(text, parse_mode=HTML, reply_markup=_tod_markup())
    except RPCError:
        pass
    await cq.answer()


# ---------- leaderboard ----------

@app.on_message(filters.command("leaderboard") & filters.group)
async def leaderboard_cmd(_, m):
    points = store.get(m.chat.id, "points", {})
    if not points:
        return await reply(m, ui.notice("🏆", "No wins yet", "Play /ttt or /rps to get on the board."))
    top = sorted(points.items(), key=lambda kv: -kv[1])[:10]
    names = {}
    try:
        users = await app.get_users([int(uid) for uid, _ in top])
        if not isinstance(users, list):
            users = [users]
        names = {u.id: mention(u) for u in users}
    except RPCError:
        pass
    lines = [
        f"{i}. {names.get(int(uid), 'Player ' + uid)} · {pts} wins"
        for i, (uid, pts) in enumerate(top, 1)
    ]
    await reply(m, ui.notice("🏆", "Leaderboard", "\n".join(lines)), keep=True, reply_markup=_close_only())
