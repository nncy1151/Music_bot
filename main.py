"""Entry point: bot aur assistant start karta hai, '/' command menu set karta hai, aur chalta rehta hai."""
import asyncio
import logging

from pyrogram.errors import FloodWait
from pyrogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeDefault,
)

from bot import fun, games, general, moderation, music, protect  # noqa: F401  (import se handlers register hote hain)
from bot.clients import app, assistant, call
from bot.config import BOT_NAME
from bot.texts import COMMANDS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOG = logging.getLogger("musicbot")


async def start_with_retry() -> None:
    """Telegram login par FloodWait aaye to crash nahi karega, wait karke dobara try karega."""
    while True:
        try:
            await app.start()
            return
        except FloodWait as exc:
            wait = int(getattr(exc, "value", 60) or 60)
            LOG.warning("Telegram ne %s second ka wait manga. Wait ke baad dobara try karunga.", wait)
            await asyncio.sleep(wait + 5)


async def register_commands() -> None:
    """Group aur private dono mein '/' dabane par command list apne aap dikhegi."""
    commands = [BotCommand(name, desc) for name, desc in COMMANDS]
    for scope in (BotCommandScopeDefault(), BotCommandScopeAllGroupChats(), BotCommandScopeAllPrivateChats()):
        await app.set_bot_commands(commands, scope=scope)


async def run() -> None:
    await start_with_retry()
    if assistant is not None and call is not None:
        await assistant.start()
        await call.start()
    else:
        LOG.warning("STRING_SESSION nahi hai: voice chat band rahegi.")
    await register_commands()
    LOG.info("%s started as @%s", BOT_NAME, app.me.username)
    try:
        await asyncio.Event().wait()  # band hone tak chalta rahe
    finally:
        if assistant is not None:
            await assistant.stop()
        await app.stop()


if __name__ == "__main__":
    # Pyrogram aur PyTgCalls clients apna loop import ke time par pakadte hain.
    # asyncio.run() naya loop banata hai, isliye wahi loop use karte hain.
    loop = asyncio.get_event_loop()
    loop.run_until_complete(run())
