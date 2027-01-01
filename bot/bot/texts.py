"""Board ka data: categories, modules aur command tables.
Menu (/ ke neeche), help aur buttons sab isi file se banate hain. Naya command add karna ho to yahin row add karo."""

CATEGORIES = {
    "moderation": ("MODERATION", "🛡"),
    "music": ("MUSIC", "🎵"),
    "games": ("GAMES", "🎮"),
    "tools": ("TOOLS AND AI", "🧰"),
    "guide": ("GUIDE", "📘"),
    "sudo": ("SUDO", "👑"),
}
CATEGORY_ORDER = ["moderation", "music", "games", "tools", "guide", "sudo"]

# key: (category, title, emoji, rows[(usage, explanation)], tip)
MODULES = {
    # ---------- MUSIC ----------
    "streaming": ("music", "STREAMING", "📡", [
        ("/play <song/link>", "Streams audio in voice chat"),
        ("/playforce <song/link>", "Force plays a track right now"),
        ("/song <name/link>", "Downloads the song as an mp3 file"),
    ], "/play adds to the queue. Admins can use /playforce to play at once."),
    "playback": ("music", "PLAYBACK", "⏯", [
        ("/pause", "Pauses the current track"),
        ("/resume", "Resumes the paused track"),
        ("/skip", "Plays the next track in the queue"),
        ("/stop", "Stops playback and clears the queue"),
        ("/end", "Same as /stop"),
        ("/loop <1-10>", "Repeats the active track N times"),
        ("/loop off", "Turns looping off"),
    ], "Admins and auth users control playback. The Now Playing buttons do the same."),
    "queue": ("music", "QUEUE & PLAYLIST", "📜", [
        ("/queue", "Shows the current queue"),
        ("/shuffle", "Shuffles the queue, keeps the current track"),
    ], "The queue stays until you /stop or the list ends."),
    "assistants": ("music", "ASSISTANTS", "🤖", [
        ("/auth <reply/@user>", "Gives music control to a user"),
        ("/unauth <reply/@user>", "Removes music control"),
        ("/authusers", "Lists users with music control"),
    ], "Admins always have music control."),
    # ---------- MODERATION ----------
    "ban": ("moderation", "BAN", "🚫", [
        ("/ban <reply/@user>", "Bans a user from the group"),
        ("/tban <reply/@user> <time>", "Temporary ban, e.g. /tban @user 2h"),
        ("/unban <reply/@user>", "Removes a ban"),
        ("/banme", "Bans yourself. Admins cannot use this"),
    ], "Time units: s, m, h, d, w. Example: 30m, 2h, 1d."),
    "kick": ("moderation", "KICK", "👢", [
        ("/kick <reply/@user>", "Removes the user, they can rejoin"),
        ("/kickme", "Removes yourself. Admins cannot use this"),
    ], "Kick removes the member but does not ban them."),
    "mute": ("moderation", "MUTE", "🔇", [
        ("/mute <reply/@user>", "Stops a user from sending messages"),
        ("/tmute <reply/@user> <time>", "Timed mute, e.g. /tmute @user 30m"),
        ("/unmute <reply/@user>", "Lets the user send messages again"),
    ], "Time units: s, m, h, d, w."),
    "purge": ("moderation", "PURGE", "🧹", [
        ("/purge (reply)", "Deletes messages from the replied one to this command"),
        ("/del (reply)", "Deletes the replied message"),
    ], "Reply first, then send /purge."),
    "promote": ("moderation", "PROMOTE", "👑", [
        ("/promote <reply/@user>", "Makes the user an admin"),
        ("/addadmin <reply/@user>", "Same as /promote"),
        ("/demote <reply/@user>", "Removes admin rights"),
    ], "The bot needs the Add new admins right."),
    "pin": ("moderation", "PIN", "📌", [
        ("/pin (reply)", "Pins the replied message"),
        ("/pin silent (reply)", "Pins without notification"),
        ("/unpin (reply)", "Unpins the replied message, or the latest pin"),
    ], ""),
    "locks": ("moderation", "LOCKS", "🔒", [
        ("/lock <links/stickers>", "Deletes links or stickers from members"),
        ("/unlock <links/stickers>", "Turns a lock off"),
        ("/locks", "Shows all lock and protection status"),
        ("/abuse <on/off>", "Deletes gaali and gives a warning"),
        ("/autoaccept <on/off>", "Accepts join requests automatically"),
    ], "Admins and approved users are never filtered."),
    "blacklist": ("moderation", "BLACKLIST", "⛔", [
        ("/blacklist", "Shows blacklisted words and stickers"),
        ("/addblacklist <word>", "Adds words, space separated"),
        ("/unblacklist <word>", "Removes words"),
        ("/addblsticker (reply)", "Blacklists the replied sticker"),
        ("/unblsticker (reply)", "Removes a sticker from the blacklist"),
    ], "Blacklisted words and stickers are deleted for everyone except admins."),
    "warns": ("moderation", "WARNS", "⚠️", [
        ("/warn <reply/@user> <reason>", "Gives a warning, 3 warnings means a ban"),
        ("/unwarn <reply/@user>", "Clears all warnings"),
        ("/warnings <reply/@user>", "Shows the warning count"),
    ], ""),
    "welcome": ("moderation", "WELCOME", "👋", [
        ("/welcome <on/off>", "Welcomes new members"),
        ("/setwelcome <text>", "Sets the welcome text. {name} and {chat} work"),
    ], ""),
    "nightmode": ("moderation", "NIGHTMODE", "🌙", [
        ("/nightmode <on/off>", "Only admins can send messages"),
    ], "Turn it on at night, off in the morning."),
    "approve": ("moderation", "APPROVE", "✅", [
        ("/approve <reply/@user>", "Approved users skip link and abuse filters"),
        ("/unapprove <reply/@user>", "Removes approval"),
        ("/approved", "Lists approved users"),
        ("/acceptall", "Approves all pending join requests"),
    ], ""),
    "cleanup": ("moderation", "CLEANUP", "🧽", [
        ("/zombies", "Counts deleted accounts in the group"),
        ("/clearzombies", "Removes deleted accounts"),
    ], ""),
    # ---------- GAMES ----------
    "arcade": ("games", "ARCADE", "🕹", [
        ("/ttt", "Tic-Tac-Toe. First player is X, the next tapper is O"),
        ("/rps", "Rock-Paper-Scissors against the bot"),
        ("/tod", "Truth or Dare, random question"),
    ], ""),
    "leaderboard": ("games", "LEADERBOARD", "🏆", [
        ("/leaderboard", "Top players by wins"),
    ], "Wins in /ttt and /rps count here."),
    # ---------- TOOLS AND AI ----------
    "utilities": ("tools", "UTILITIES", "🧰", [
        ("/tts <text>", "Text to voice message. /tts hi namaste for Hindi"),
        ("/font <text>", "Fancy bold and mono text"),
        ("/givelink", "Shows the group invite link (admin)"),
        ("/groupinfo", "Group name, members and link"),
        ("/info <reply/@user>", "User details"),
        ("/id", "User and chat IDs"),
        ("/feedback <text>", "Sends feedback to the owner"),
        ("/version", "Bot version"),
    ], ""),
    "fun": ("tools", "FUN AND TAGS", "🎉", [
        ("/tagall <text>", "Tags members in batches (admin)"),
        ("/stoptag", "Stops tagging (admin)"),
        ("/praise (reply)", "Praises a user"),
        ("/roast (reply)", "Friendly roast"),
        ("/react <emoji> (reply)", "Reacts to the replied message"),
        ("/superreact <emoji> (reply)", "Big reaction"),
    ], ""),
    "rules": ("tools", "RULES", "📜", [
        ("/rules", "Shows group rules"),
        ("/setrules <text>", "Sets group rules (admin)"),
        ("/clearrules", "Clears group rules (admin)"),
    ], ""),
    "status": ("tools", "STATUS", "📊", [
        ("/ping", "Speed and uptime"),
        ("/stats", "Bot stats"),
    ], ""),
    # ---------- GUIDE ----------
    "start": ("guide", "START AND HELP", "🚀", [
        ("/start", "Welcome card with buttons"),
        ("/help", "Opens the help board"),
        ("/help <cmd>", "Explains one command, e.g. /help ban"),
    ], "Tap a category in the help board, or use /help with a command name."),
    "howto": ("guide", "HOW TO USE", "📘", [], ""),
    # ---------- SUDO ----------
    "broadcast": ("sudo", "BROADCAST", "📢", [
        ("/broadcast <text>", "Owner only. Sends the message to all groups"),
    ], "Only the bot owner can use this."),
}

HOWTO_STEPS = [
    "Add the bot to your group. The welcome card comes automatically.",
    "Make the bot admin with: Delete messages, Ban users, Invite users via link, Manage video chat. Add new admins is needed only for /promote.",
    "Add the assistant account to the group. It joins the voice chat for music.",
    "Start a voice chat in the group.",
    "Send /play and a song name. The bot shows FETCHING, BUFFERING, then NOW PLAYING with buttons.",
    "Admins (and auth users) control playback with the buttons or with /pause, /skip, /stop.",
    "Not sure about a command? Send /help and the command name, e.g. /help ban.",
]


def _derive_commands():
    """Menu ki command list: har module ki rows se, bina duplicate ke."""
    seen, out = set(), []
    for _cat, _title, _icon, rows, _tip in MODULES.values():
        for usage, desc in rows:
            name = usage.split()[0].lstrip("/")
            if name not in seen:
                seen.add(name)
                out.append((name, desc))
    return out


COMMANDS = _derive_commands()
