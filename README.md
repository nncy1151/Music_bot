# Music Bot

Telegram group mein music aur moderation ke liye bot. Group mein "/" dabane par commands dikhte hain, aur /help par poora board.

## Setup

1. Railway > Variables mein ye set karo: `BOT_TOKEN`, `API_ID`, `API_HASH`, `STRING_SESSION`, `OWNER_ID`, `SUPPORT_URL`, `UPDATES_URL`, `DIRECTORY_URL`, `REPORT_URL`, `SUGGEST_URL`.
2. BotFather mein `/setjoingroups` bhejo aur bot ko Enable karo.
3. Bot ko group mein admin banao. Assistant account ko group mein add karo. Voice chat on karo.

## Use

- Group mein `/play gaane ka naam` likho.
- `/help` dabao, categories aur commands dikhenge.

## Problems

- Voice chat nahi chal rahi: assistant account group mein hona chahiye, aur voice chat on hona chahiye.
- YouTube "not a bot" error: `YOUTUBE_COOKIES_B64` variable set karo.
