"""Telegram bot entrypoint — runs as its own process, shares this backend.

    cd backend
    TELEGRAM_BOT_TOKEN=... python -m app.telegram_bot
    (or put TELEGRAM_BOT_TOKEN in backend/.env)

Uses long-polling, so no public webhook / port is needed. The bot token stays
backend-only (env), never in the repo. All farmer questions go through the same
conversation engine the website and IVR use.
"""
from __future__ import annotations

import logging

from .database import init_db
from .services import telegram


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # httpx logs full request URLs, which embed the bot token — keep the token
    # out of visible logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    init_db()
    telegram.run()


if __name__ == "__main__":
    main()
