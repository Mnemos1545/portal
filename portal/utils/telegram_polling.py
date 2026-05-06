import asyncio
import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    first_name = update.effective_user.first_name or "пользователь"
    username = update.effective_user.username

    await update.message.reply_text(
        f"👋 Привет, {first_name}!\n\n"
        f"🆔 Твой Telegram ID: <code>{chat_id}</code>\n\n"
        "Скопируй этот ID и вставь его в поле «Telegram Chat ID» в своём профиле на сайте, чтобы получать уведомления о событиях.",
        parse_mode='HTML'
    )
    logger.info(f"✅ Команда /start от @{username} (chat_id={chat_id})")


async def _run_polling_async(token: str):
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    logger.info("🤖 Telegram polling запущен")
    async with application:
        await application.start()
        await application.updater.start_polling(drop_pending_updates=True)
        await asyncio.Event().wait()


def run_polling(token: str):
    retry_delay = 5
    while True:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_run_polling_async(token))
            break
        except Exception as e:
            logger.error(f"❌ Ошибка Telegram polling: {e}")
            logger.info(f"🔄 Повтор через {retry_delay} сек...")
            loop.close()
            import time
            time.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 60)
        finally:
            if not loop.is_closed():
                loop.close()
