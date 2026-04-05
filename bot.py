"""
bot.py — Точка входа. Запускай: python bot.py

Структура:
  bot.py
  config.py
  database.py
  keyboards.py
  states.py
  filters.py
  middleware/
    album.py       ← сборка медиа-альбомов
  handlers/
    user.py
    admin.py
"""

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from redis.asyncio import Redis
from migrate_sqlite_to_postgres import migrate

from config import BOT_TOKEN, ADMIN_CHAT_ID, ADMIN_IDS, ALBUM_LATENCY
from database import init_db
from middleware.album import AlbumMiddleware
from handlers import user as user_handlers
from handlers import admin as admin_handlers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    # ── Проверка конфига ──
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN не задан в .env!")
    if not ADMIN_CHAT_ID:
        raise ValueError("ADMIN_CHAT_ID не задан в .env!")
    if not ADMIN_IDS:
        logger.warning("ADMIN_IDS не заданы — /export работать не будет!")

    # ── Инициализация БД (с автомиграцией) ──
    await init_db()
    logger.info("База данных инициализирована / мигрирована.")

    # ── Миграция данных из SQLite в PostgreSQL (если есть) ──
    logger.info("🔄 Checking for SQLite data to migrate...")
    try:
        await migrate()
        logger.info("✅ Migration check complete")
    except Exception as exc:
        logger.error("Migration failed, continuing without it: %s", exc)

    # ── Redis Storage для FSM ──
    redis_url = os.getenv("REDIS_URL")
    if redis_url:
        try:
            redis = Redis.from_url(redis_url, socket_connect_timeout=5, socket_timeout=5, decode_responses=True)
            storage = RedisStorage(redis=redis)
            logger.info("✅ Redis storage initialized")
        except Exception as exc:
            logger.warning("Redis failed, falling back to MemoryStorage: %s", exc)
            storage = MemoryStorage()
            redis = None
    else:
        logger.warning("REDIS_URL not set, using MemoryStorage")
        storage = MemoryStorage()
        redis = None

    # ── Бот и диспетчер ──
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    logger.info("✅ Bot instance created")
    dp = Dispatcher(storage=storage)
    logger.info("✅ Dispatcher created")

    # ── Middleware: Album (регистрируем ТОЛЬКО на Message) ──
    dp.message.middleware(AlbumMiddleware(latency=ALBUM_LATENCY))
    logger.info("✅ Middleware registered")

    # ── Роутеры (admin первым — чтобы /export не перехватил user-хэндлер) ──
    dp.include_router(admin_handlers.router)
    dp.include_router(user_handlers.router)
    logger.info("✅ Routers registered")

    logger.info("🚀 Starting polling...")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        if redis:
            await redis.close()
        await bot.session.close()
        logger.info("Бот остановлен.")


if __name__ == "__main__":
    asyncio.run(main())
