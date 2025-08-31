# shop/management/commands/start_bot.py

import logging
from django.core.management.base import BaseCommand
from django.conf import settings
from telegram.ext import (
    Application,
    ConversationHandler,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest
from shop.bot import handlers

logger = logging.getLogger('bot_logs')

class Command(BaseCommand):
    help = 'Запускает телеграм-бота'

    def handle(self, *args, **options):
        """
        Основная функция, которая собирает и запускает приложение бота.
        """
        # --- НОВЫЙ БЛОК: СОЗДАНИЕ REQUEST С УВЕЛИЧЕННЫМИ ТАЙМ-АУТАМИ ---
        # Стандартные значения - 5.0 секунд, что слишком мало для long polling.
        # Мы ставим 20 секунд на чтение, этого более чем достаточно.
        request = HTTPXRequest(
            connect_timeout=20.0,
            read_timeout=20.0, 
            write_timeout=20.0,
            pool_timeout=20.0
        )
        # -----------------------------------------------------------------

        # --- ИЗМЕНЕНИЕ ЗДЕСЬ: передаем наш объект request в builder ---
        application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).request(request).build()

        # --- ConversationHandler для оформления заказа ---
        checkout_conv_handler = ConversationHandler(
            entry_points=[CallbackQueryHandler(handlers.start_checkout, pattern='^checkout$')],
            states={
                handlers.GETTING_NAME: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.get_name)
                ],
                handlers.GETTING_PHONE: [
                    MessageHandler(filters.CONTACT | (filters.TEXT & ~filters.COMMAND), handlers.get_phone)
                ],
                handlers.GETTING_ADDRESS: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.get_address)
                ],
                handlers.VERIFYING_DATA: [
                    CallbackQueryHandler(handlers.process_order, pattern='^confirm_order$'),
                    CallbackQueryHandler(handlers.cancel_checkout, pattern='^cancel_order$'),
                ],
            },
            fallbacks=[
                CommandHandler('start', handlers.start),
                CallbackQueryHandler(handlers.cancel_checkout, pattern='^cancel_order$'),
            ],
            per_message=False,
            allow_reentry=True
        )
        application.add_handler(checkout_conv_handler)
        
        # --- ConversationHandler для редактирования профиля ---
        edit_profile_conv_handler = ConversationHandler(
            entry_points=[CallbackQueryHandler(handlers.start_profile_edit, pattern='^edit_profile$')],
            states={
                handlers.CHOOSING_FIELD_TO_EDIT: [
                    CallbackQueryHandler(handlers.ask_for_new_phone, pattern='^edit_phone$'),
                    CallbackQueryHandler(handlers.ask_for_new_address, pattern='^edit_address$'),
                    CallbackQueryHandler(handlers.show_user_info, pattern='^show_profile_info$'),
                ],
                handlers.GETTING_NEW_PHONE: [
                    MessageHandler(filters.CONTACT | (filters.TEXT & ~filters.COMMAND), handlers.save_new_phone)
                ],
                handlers.GETTING_NEW_ADDRESS: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.save_new_address)
                ],
            },
            fallbacks=[
                CommandHandler('start', handlers.start),
                CallbackQueryHandler(handlers.show_user_info, pattern='^show_profile_info$'),
            ],
            per_message=False
        )
        application.add_handler(edit_profile_conv_handler)
        
        # --- Основные команды ---
        application.add_handler(CommandHandler('start', handlers.start))
        application.add_handler(CommandHandler('info', handlers.show_user_info))
        application.add_handler(CommandHandler('basket', handlers.show_cart_command))
        # --- ИЗМЕНЕНИЕ ЗДЕСЬ ---
        application.add_handler(CommandHandler('support', handlers.show_support_contacts))
        
        # --- Навигация по меню и каталогу ---
        application.add_handler(CallbackQueryHandler(handlers.start, pattern='^main_menu$'))
        application.add_handler(CallbackQueryHandler(handlers.show_catalog, pattern='^catalog$'))
        application.add_handler(CallbackQueryHandler(handlers.about_project, pattern='^about_project$'))
        application.add_handler(CallbackQueryHandler(handlers.show_user_info, pattern='^show_profile_info$'))

        # --- Просмотр товаров, принтов и историй ---
        application.add_handler(CallbackQueryHandler(handlers.show_heroine_card, pattern='^heroine_'))
        application.add_handler(CallbackQueryHandler(handlers.random_story, pattern='^random_story'))
        application.add_handler(CallbackQueryHandler(handlers.show_print_for_story, pattern='^show_print_|^iwant_'))

        # --- Добавление в корзину ---
        application.add_handler(CallbackQueryHandler(handlers.choose_size_for_cart, pattern='^add_to_cart_'))
        application.add_handler(CallbackQueryHandler(handlers.add_variant_to_cart, pattern='^add_variant_'))

        # --- Управление корзиной ---
        application.add_handler(CallbackQueryHandler(handlers.show_cart, pattern='^show_cart$'))
        application.add_handler(CallbackQueryHandler(handlers.remove_cart_item, pattern='^remove_item_'))

        # --- Обработка свободных сообщений для чата с админом ---
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_user_message))

        logger.info("Бот успешно запущен.")
        self.stdout.write(self.style.SUCCESS('Бот запущен!'))
        application.run_polling()