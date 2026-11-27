import asyncio
import logging
import os
from aiohttp import web
from aiogram import Bot, Dispatcher
from bot import router
from config import settings


async def health_check(request: web.Request) -> web.Response:
    # Ця сторінка потрібна, щоб Render і UptimeRobot бачили, що сервіс живий
    return web.Response(text="OK")


async def start_web_server() -> None:
    # Запускаємо простий вебсервер на порту, який дає Render (або 8080 на комп'ютері)
    app = web.Application()
    app.router.add_get("/", health_check)
    app.router.add_get("/health", health_check)

    port = int(os.getenv("PORT", "8080"))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings.validate()

    await start_web_server()

    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())