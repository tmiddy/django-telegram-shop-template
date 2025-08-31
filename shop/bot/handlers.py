# shop/bot/handlers.py

import logging
from telegram import Update, InputMediaPhoto, error, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler
from .. import services
from . import keyboards
from ..models import Order
from django.conf import settings
import re
from html import escape

logger = logging.getLogger('bot_logs')

# Состояния для диалогов
# ConversationHandler для оформления заказа
GETTING_NAME, GETTING_PHONE, GETTING_ADDRESS, VERIFYING_DATA = range(4)
# ConversationHandler для изменения данных
CHOOSING_FIELD_TO_EDIT, GETTING_NEW_PHONE, GETTING_NEW_ADDRESS = range(4, 7)


# --- ОСНОВНЫЕ ХЕНДЛЕРЫ МЕНЮ ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обрабатывает команду /start и нажатие кнопок 'Назад в меню'.
    При возврате в меню по кнопке - редактирует сообщение.
    """
    user = update.effective_user
    
    album_ids = context.user_data.pop('album_message_ids', None)
    if album_ids:
        try:
            await context.bot.delete_messages(
                chat_id=update.effective_chat.id,
                message_ids=album_ids
            )
        except error.BadRequest as e:
            logger.warning(f"Could not delete album on return to menu: {e}")

    text = (
        "Привет! 👋\n"
        "Ты попала в «Женское Наследие» — проект про тех, чьи имена история пыталась забыть.\n\n"
        "Хочешь выбрать свою героиню?"
    )
    reply_markup = keyboards.main_menu_keyboard()

    if update.callback_query:
        query = update.callback_query
        await query.answer()
        try:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup
            )
        except error.BadRequest as e:
             if "message to edit not found" in str(e).lower():
                 await context.bot.send_message(chat_id=query.message.chat.id, text=text, reply_markup=reply_markup)
             else:
                 # Логируем другие возможные ошибки, но не "роняем" бота
                 logger.warning(f"Error editing message on start: {e}")

    else: 
        await update.message.reply_text("...", reply_markup=ReplyKeyboardRemove())
        await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=update.message.message_id + 1)
        await update.message.reply_text(text=text, reply_markup=reply_markup)

    await services.get_or_create_user(
        chat_id=user.id, username=user.username, first_name=user.first_name
    )
    return ConversationHandler.END


# --- КОМАНДЫ ПОЛЬЗОВАТЕЛЯ И ПРОФИЛЬ ---

async def show_user_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает информацию о пользователе, включая сохраненные данные."""
    user = update.effective_user
    
    db_user = await services.get_or_create_user(
        chat_id=user.id,
        username=user.username,
        first_name=user.first_name
    )
    
    text = (
        f"<b>Твой профиль:</b>\n\n"
        f"<b>Имя:</b> {escape(db_user.first_name or user.full_name)}\n"
        f"<b>ID:</b> <code>{db_user.chat_id}</code>\n"
    )

    if db_user.phone_number:
        text += f"<b>📞 Сохраненный телефон:</b> {escape(db_user.phone_number)}\n"
    
    if db_user.address:
        text += f"<b>🏠 Сохраненный адрес:</b> {escape(db_user.address)}\n"
        
    text += "\nЭти данные используются для автозаполнения при оформлении заказа."
        
    keyboard = [
        [InlineKeyboardButton("📝 Изменить данные", callback_data="edit_profile")],
        [InlineKeyboardButton("🔙 Назад в меню", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='HTML')
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode='HTML')
    
    return ConversationHandler.END


async def show_cart_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает команду /basket и вызывает основной обработчик корзины."""
    await show_cart(update, context)


async def show_support_contacts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет контакты поддержки."""
    text = (
        "<b>Служба поддержки</b>\n\n"
        "По вопросам товара обращаться: @T_middy\n"
        "По техническим вопросам обращаться: @T_middy\n\n"
        "Или просто напишите ваш вопрос прямо в этот чат, и мы вам ответим!"
    )
    
    reply_markup = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Назад в меню", callback_data="main_menu")
    ]])
    
    await update.message.reply_text(text, reply_markup=reply_markup, parse_mode='HTML')


async def show_catalog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    album_ids = context.user_data.pop('album_message_ids', None)
    if album_ids:
        try:
            await context.bot.delete_messages(chat_id=query.message.chat.id, message_ids=album_ids)
        except error.BadRequest as e:
            logger.warning(f"Error deleting album messages (might be old): {e}")

    heroines = await services.get_active_heroines_with_stock()
    text = "Выбирай — и я покажу футболку 👇" if heroines else "К сожалению, все футболки закончились."
    reply_markup = keyboards.catalog_keyboard(heroines)
    
    await query.edit_message_text(text=text, reply_markup=reply_markup)


async def show_heroine_card(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    try:
        await query.delete_message()
    except error.BadRequest as e:
        logger.warning(f"Could not delete message in show_heroine_card: {e}")

    heroine_id = int(query.data.split('_')[-1])
    product = await services.get_product_by_heroine_id(heroine_id)
    if not product:
        await context.bot.send_message(
            chat_id=query.message.chat.id, 
            text="Произошла ошибка, товар не найден.", 
            reply_markup=keyboards.back_to_catalog_keyboard()
        )
        return

    context.user_data.pop('album_message_ids', None)
    images = await services.get_images_for_product(product.id)
    caption = f"🎽 <b>{product.name} «{product.heroine.name}»</b>\n\n{product.description}"
    reply_markup = keyboards.heroine_card_keyboard(product.id)
    
    photo_files = [open(img.image.path, 'rb') for img in images]

    if not photo_files:
        await context.bot.send_message(chat_id=query.message.chat.id, text=caption, reply_markup=reply_markup, parse_mode='HTML')
    elif len(photo_files) == 1:
        await context.bot.send_photo(chat_id=query.message.chat.id, photo=photo_files[0], caption=caption, reply_markup=reply_markup, parse_mode='HTML')
    else:
        media_group = [InputMediaPhoto(media=pf) for pf in photo_files]
        sent_messages = await context.bot.send_media_group(chat_id=query.message.chat.id, media=media_group)
        context.user_data['album_message_ids'] = [m.message_id for m in sent_messages]
        await context.bot.send_message(chat_id=query.message.chat.id, text=caption, reply_markup=reply_markup, parse_mode='HTML')
    
    for pf in photo_files:
        pf.close()


# --- Логика случайных историй и "О проекте" ---

async def random_story(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    exclude_id = None
    if query.data and query.data.startswith('random_story_'):
        exclude_id = int(query.data.split('_')[-1])

    heroine = await services.get_random_heroine(exclude_id=exclude_id)

    if not heroine:
        await query.edit_message_text(
            "Кажется, я рассказала уже все истории, или героини закончились!",
            reply_markup=keyboards.back_to_catalog_keyboard()
        )
        return

    text = f"<b>{heroine.name}</b>\n\n{heroine.teaser}"
    reply_markup = keyboards.random_story_keyboard(heroine.id)
    
    album_ids = context.user_data.pop('album_message_ids', None)
    if album_ids:
        try:
            await context.bot.delete_messages(chat_id=query.message.chat.id, message_ids=album_ids)
        except error.BadRequest as e:
            logger.warning(f"Error deleting old messages for random story: {e}")
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='HTML')


async def show_print_for_story(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    try:
        await query.delete_message()
    except error.BadRequest as e:
        logger.warning(f"Could not delete message in show_print_for_story: {e}")

    heroine_id = int(query.data.split('_')[-1])
    product = await services.get_product_by_heroine_id(heroine_id)
    
    if not product:
        await context.bot.send_message(
            chat_id=query.message.chat.id,
            text="Не могу найти товар для этой героини.",
            reply_markup=keyboards.main_menu_keyboard()
        )
        return
        
    images = await services.get_images_for_product(product.id)
    photo_files = [open(img.image.path, 'rb') for img in images]
    
    if photo_files:
        if len(photo_files) == 1:
            sent_messages = [await context.bot.send_photo(chat_id=query.message.chat.id, photo=photo_files[0])]
        else:
            media_group = [InputMediaPhoto(media=pf) for pf in photo_files]
            sent_messages = await context.bot.send_media_group(chat_id=query.message.chat.id, media=media_group)
        context.user_data['album_message_ids'] = [m.message_id for m in sent_messages]
    
    for pf in photo_files:
        pf.close()

    text = (
        f"<b>{product.name} «{product.heroine.name}»</b>\n\n"
        f"{product.description}\n\n"
        f"<i>«{product.heroine.quote}»</i>"
    )
    
    reply_markup = keyboards.i_want_this_keyboard(product.id)
    
    await context.bot.send_message(
        chat_id=query.message.chat.id,
        text=text,
        reply_markup=reply_markup,
        parse_mode='HTML'
    )


async def about_project(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(text="Мерч Марии Беляевой", reply_markup=keyboards.about_project_keyboard())


# --- ЛОГИКА КОРЗИНЫ ---

async def choose_size_for_cart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    product_id = int(query.data.split('_')[-1])

    variants = await services.get_variants_for_product(product_id)
    if not variants:
        await query.edit_message_text("Упс, все футболки этой модели закончились!", reply_markup=keyboards.back_to_catalog_keyboard())
        return

    product_obj = variants[0].product
    text = "Выберите размер:"
    reply_markup = keyboards.size_selection_keyboard(variants, product_obj)

    try:
        await query.edit_message_text(text=text, reply_markup=reply_markup)
    except error.BadRequest as e:
        if "message to edit not found" in str(e).lower():
            await context.bot.send_message(chat_id=query.message.chat.id, text=text, reply_markup=reply_markup)
        else:
            raise e


async def add_variant_to_cart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    variant_id = int(query.data.split('_')[-1])
    
    success, message = await services.add_to_cart(user_id=update.effective_user.id, variant_id=variant_id)
    
    await query.edit_message_text(
        text=message,
        reply_markup=keyboards.after_add_to_cart_keyboard()
    )


async def show_cart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query:
        await query.answer()

    album_ids = context.user_data.pop('album_message_ids', None)
    if album_ids:
        try:
            await context.bot.delete_messages(
                chat_id=update.effective_chat.id,
                message_ids=album_ids
            )
        except error.BadRequest as e:
            logger.warning(f"Could not delete album messages when showing cart: {e}")

    cart = await services.get_cart_for_user(update.effective_user.id)
    
    cart_items = cart.items.all() if cart else []

    if not cart_items:
        text = "Твоя корзина пуста."
        reply_markup = keyboards.back_to_catalog_keyboard()
    else:
        text = "Твоя корзина:\n\n"
        for item in cart_items:
            text += f"• {item.variant.product.name} ({item.variant.get_size_display()}) - {item.quantity} шт. x {item.variant.price} ₽\n"
        text += f"\n<b>Итого:</b> {cart.total_price} ₽"
        reply_markup = keyboards.cart_view_keyboard(cart_items)

    edit_or_send = query.edit_message_text if query and query.message else update.message.reply_text
    
    try:
        await edit_or_send(text, reply_markup=reply_markup, parse_mode='HTML')
    except error.BadRequest as e:
        if "message is not modified" in str(e).lower():
            pass
        elif "message to edit not found" in str(e).lower() and query:
             await query.message.reply_text(text, reply_markup=reply_markup, parse_mode='HTML')
        else:
             await context.bot.send_message(chat_id=update.effective_chat.id, text=text, reply_markup=reply_markup, parse_mode='HTML')


async def remove_cart_item(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer(text="Удаляем...")
    item_id = int(query.data.split('_')[-1])
    await services.remove_cart_item(item_id)
    await show_cart(update, context)


# --- CONVERSATIONHANDLER ДЛЯ ОФОРМЛЕНИЯ ЗАКАЗА ---
async def start_checkout(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    cart = await services.get_cart_for_user(update.effective_user.id)
    if not cart or not cart.items.exists():
        await query.edit_message_text("Ваша корзина пуста. Нечего оформлять.", reply_markup=keyboards.back_to_catalog_keyboard())
        return ConversationHandler.END
    user_db = await services.get_or_create_user(update.effective_user.id, "", "")
    default_name = user_db.first_name or ""
    await query.edit_message_text(f"Начинаем оформление.\n\nВведите ваше имя для доставки (или отправьте '{default_name}', если оно верное).")
    return GETTING_NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['name'] = update.message.text
    await update.message.reply_text("Спасибо! Теперь ваш номер телефона для связи.", reply_markup=keyboards.phone_request_keyboard())
    return GETTING_PHONE

async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    phone = update.message.contact.phone_number if update.message.contact else update.message.text
    context.user_data['phone'] = phone
    await update.message.reply_text("Отлично. И последний шаг: введите полный адрес доставки (город, улица, дом, квартира, индекс).", reply_markup=ReplyKeyboardRemove())
    return GETTING_ADDRESS

async def get_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['address'] = update.message.text
    user_data = context.user_data
    cart = await services.get_cart_for_user(update.effective_user.id)
    text = (
        "Пожалуйста, проверьте ваш заказ:\n\n"
        f"👤 <b>Имя:</b> {user_data['name']}\n"
        f"📞 <b>Телефон:</b> {user_data['phone']}\n"
        f"🏠 <b>Адрес:</b> {user_data['address']}\n\n"
        f"<b>Сумма заказа:</b> {cart.total_price} ₽\n\n"
        "Всё верно?"
    )
    await update.message.reply_text(text, reply_markup=keyboards.verification_keyboard(), parse_mode='HTML')
    return VERIFYING_DATA

async def process_order(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("Создаем ваш заказ и ссылку на оплату, минуточку...")

    order, payment_url, error_message = await services.create_order_from_cart(
        user_id=update.effective_user.id, 
        user_data=context.user_data
    )
    
    if error_message:
        await query.edit_message_text(
            text=error_message,
            reply_markup=keyboards.back_to_catalog_keyboard()
        )
        context.user_data.clear()
        return ConversationHandler.END

    if order and payment_url:
        text = (
            f"❤️ Спасибо, ваш заказ №{order.id} на сумму {order.total_amount} ₽ успешно создан!\n\n"
            "Нажмите кнопку ниже, чтобы перейти к безопасной оплате."
        )
        # Нужна новая клавиатура для оплаты
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("💳 Оплатить заказ", url=payment_url)
        ]])
        await query.edit_message_text(text=text, reply_markup=keyboard)
        
        # Сохраняем контактные данные пользователя
        await services.update_user_contact_info(
            update.effective_user.id, 
            phone=context.user_data['phone'], 
            address=context.user_data['address']
        )
    else:
        await query.edit_message_text(
            "Произошла неизвестная ошибка. Попробуйте еще раз.", 
            reply_markup=keyboards.back_to_catalog_keyboard()
        )

    context.user_data.clear()
    return ConversationHandler.END

async def cancel_checkout(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("Оформление заказа отменено.")
    context.user_data.clear()
    await start(update, context)
    return ConversationHandler.END


# --- CONVERSATIONHANDLER ДЛЯ РЕДАКТИРОВАНИЯ ПРОФИЛЯ ---

async def start_profile_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начало редактирования профиля. Показывает кнопки выбора поля."""
    query = update.callback_query
    await query.answer()
    text = "Что вы хотите изменить?"
    await query.edit_message_text(text, reply_markup=keyboards.edit_profile_keyboard())
    return CHOOSING_FIELD_TO_EDIT


async def ask_for_new_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Запрашивает новый номер телефона."""
    query = update.callback_query
    await query.answer()
    
    try:
        await query.delete_message()
    except error.BadRequest as e:
        logger.warning(f"Could not delete message in ask_for_new_phone: {e}")

    await context.bot.send_message(
        chat_id=query.message.chat.id,
        text="Введите новый номер телефона или нажмите кнопку, чтобы поделиться контактом.",
        reply_markup=keyboards.phone_request_keyboard()
    )
    return GETTING_NEW_PHONE


async def ask_for_new_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Запрашивает новый адрес."""
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("Введите ваш новый полный адрес доставки (город, улица, дом, квартира, индекс).")
    return GETTING_NEW_ADDRESS


async def save_new_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет новый телефон и возвращает в профиль."""
    phone = update.message.contact.phone_number if update.message.contact else update.message.text
    await services.update_user_contact_info(user_id=update.effective_user.id, phone=phone)
    
    await update.message.reply_text("Телефон успешно обновлен!", reply_markup=ReplyKeyboardRemove())
    
    await show_user_info(update, context)
    return ConversationHandler.END


async def save_new_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет новый адрес и возвращает в профиль."""
    address = update.message.text
    await services.update_user_contact_info(user_id=update.effective_user.id, address=address)
    
    await update.message.reply_text("Адрес успешно обновлен!")
    
    await show_user_info(update, context)
    return ConversationHandler.END


# --- ХЕНДЛЕРЫ ДЛЯ ЧАТА В АДМИНКЕ ---
async def handle_user_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user.id == settings.ADMIN_CHAT_ID or not update.message or not update.message.text:
        return
    dialog = await services.save_user_message(user.id, update.message.text)
    user_full_name = escape(user.full_name)
    user_message_preview = escape(update.message.text[:500])
    notification_text = (
        f"💬 <b>Новое сообщение от {user_full_name}</b> (@{user.username or 'N/A'})\n\n"
        f"<code>{user_message_preview}</code>\n\n"
        f"👇 Нажмите, чтобы ответить в админ-панели."
    )
    admin_chat_url = f"http://0.0.0.0:8000/admin/shop/dialog/{dialog.id}/chat/" #remove
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✍️ Ответить в админке", url=admin_chat_url)
    ]])
    try:
        await context.bot.send_message(
            chat_id=settings.ADMIN_CHAT_ID,
            text=notification_text,
            reply_markup=keyboard,
            parse_mode='HTML'
        )
        logger.info(f"Sent chat notification to admin for user {user.id}")
    except Exception as e:
        logger.error(f"Failed to send chat notification to admin: {e}")