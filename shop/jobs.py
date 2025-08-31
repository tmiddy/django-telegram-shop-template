# shop/jobs.py

import logging
import telegram
from django.conf import settings
# Клавиатуры теперь будут создаваться динамически, если нужно
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from .models import TelegramUser, Mailing # <-- Добавили Mailing

logger = logging.getLogger(__name__)

def send_mailing_message(mailing_id: int):
    """
    Основная функция, которая выполняет рассылку по ID.
    """
    try:
        mailing = Mailing.objects.get(id=mailing_id, is_active=True)
        bot = telegram.Bot(token=settings.TELEGRAM_BOT_TOKEN)
        users = TelegramUser.objects.all()
        
        # Можно добавить логику для создания клавиатур на основе текста
        # Например, если в тексте есть [[Кнопка|callback_data]]
        # Но для простоты пока оставим одну стандартную кнопку
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("❤ Рассказать случайную историю", callback_data="random_story")]
        ])
        
        sent_count = 0
        blocked_count = 0
        
        for user in users:
            try:
                bot.send_message(
                    chat_id=user.chat_id,
                    text=mailing.text,
                    reply_markup=keyboard
                )
                sent_count += 1
            except telegram.error.Forbidden:
                blocked_count += 1
            except Exception as e:
                logger.error(f"Failed to send message to {user.chat_id} for mailing {mailing_id}: {e}")

        logger.info(f"Mailing '{mailing.name}' sent to {sent_count} users. {blocked_count} users blocked the bot.")

    except Mailing.DoesNotExist:
        logger.warning(f"Mailing with id={mailing_id} not found or not active. Skipping.")
    except Exception as e:
        logger.error(f"An error occurred in the mailing job for id={mailing_id}: {e}")