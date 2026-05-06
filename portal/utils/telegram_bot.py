import requests
from flask import current_app
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TelegramBot:
    def __init__(self, token):
        self.token = token
        self.api_url = f"https://api.telegram.org/bot{token}"

    def send_message(self, chat_id, text, parse_mode='HTML'):
        """Отправляет сообщение пользователю"""
        if not chat_id:
            logger.warning("Chat ID не указан")
            return False

        url = f"{self.api_url}/sendMessage"
        payload = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': parse_mode
        }

        try:
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            logger.info(f"Сообщение отправлено в чат {chat_id}")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка отправки сообщения: {e}")
            return False

    def send_reminder(self, chat_id, event_title, event_datetime, event_location=None):
        """Отправляет напоминание о событии"""
        text = f"🔔 <b>Напоминание о событии!</b>\n\n"
        text += f"📌 <b>{event_title}</b>\n"
        text += f"🕐 {event_datetime.strftime('%d.%m.%Y %H:%M')}\n"
        if event_location:
            text += f"📍 {event_location}\n"
        text += f"\nНе пропустите!"

        return self.send_message(chat_id, text)

    def set_webhook(self, url):
        """Устанавливает вебхук для бота"""
        webhook_url = f"{self.api_url}/setWebhook"
        try:
            response = requests.post(webhook_url, json={'url': url})
            return response.json()
        except Exception as e:
            logger.error(f"Ошибка установки вебхука: {e}")
            return None


bot = None


def init_bot(app):
    """Инициализирует бота с токеном из конфига"""
    global bot
    token = app.config.get('TELEGRAM_BOT_TOKEN')
    if token and token != 'YOUR_BOT_TOKEN_HERE':
        bot = TelegramBot(token)
        logger.info("Telegram бот инициализирован")
    else:
        logger.warning("Telegram бот не инициализирован: токен не указан")
    return bot


def get_bot():
    """Возвращает глобальный экземпляр бота"""
    return bot