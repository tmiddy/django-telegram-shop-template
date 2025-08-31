# shop/bot/keyboards.py

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from ..models import Product, Heroine


# --- Главное меню и каталог ---

def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Главное меню. Кнопка корзины убрана."""
    keyboard = [
        [InlineKeyboardButton("🔍 Посмотреть героинь", callback_data='catalog')],
        [InlineKeyboardButton("❤ Расскажи историю одной", callback_data='random_story')],
        [InlineKeyboardButton("ℹ Кто стоит за проектом?", callback_data='about_project')],
    ]
    return InlineKeyboardMarkup(keyboard)


def catalog_keyboard(heroines: list[Heroine]) -> InlineKeyboardMarkup:
    """Создает клавиатуру для каталога героинь."""
    keyboard = [[InlineKeyboardButton(f"{h.icon} {h.name}", callback_data=f"heroine_{h.id}")] for h in heroines]
    keyboard.append([InlineKeyboardButton("↺ Случайная героиня", callback_data='random_story')])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='main_menu')])
    return InlineKeyboardMarkup(keyboard)


def heroine_card_keyboard(product_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для карточки товара."""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить в корзину", callback_data=f"add_to_cart_{product_id}")],
        [InlineKeyboardButton("🛒 Показать корзину", callback_data='show_cart')],
        [InlineKeyboardButton("🔙 Назад к списку", callback_data='catalog')],
    ]
    return InlineKeyboardMarkup(keyboard)


def size_selection_keyboard(variants, product: Product) -> InlineKeyboardMarkup:
    """
    Клавиатура для выбора размера.
    ИСПРАВЛЕНО: Принимает объект product, а не product_id.
    """
    keyboard = [[InlineKeyboardButton(f"Размер: {v.get_size_display()} ({v.price} ₽)", callback_data=f"add_variant_{v.id}")] for v in variants]
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data=f'heroine_{product.heroine.id}')])
    return InlineKeyboardMarkup(keyboard)

def edit_profile_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для выбора поля для редактирования."""
    keyboard = [
        [InlineKeyboardButton("📞 Изменить телефон", callback_data="edit_phone")],
        [InlineKeyboardButton("🏠 Изменить адрес", callback_data="edit_address")],
        [InlineKeyboardButton("🔙 Назад в профиль", callback_data="show_profile_info")],
    ]
    return InlineKeyboardMarkup(keyboard)

def after_add_to_cart_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура после успешного добавления товара в корзину."""
    keyboard = [
        [InlineKeyboardButton("🛒 Перейти в корзину", callback_data="show_cart")],
        [InlineKeyboardButton("🛍 Продолжить покупки", callback_data="catalog")],
    ]
    return InlineKeyboardMarkup(keyboard)


# --- Клавиатуры корзины ---

def cart_view_keyboard(cart_items) -> InlineKeyboardMarkup:
    """Клавиатура для просмотра и управления корзиной."""
    keyboard = []
    for item in cart_items:
        keyboard.append([
            InlineKeyboardButton(
                f"❌ {item.variant.product.name} ({item.variant.size})",
                callback_data=f"remove_item_{item.id}"
            )
        ])
    if cart_items:
        keyboard.append([InlineKeyboardButton("✅ Оформить заказ", callback_data="checkout")])
    keyboard.append([InlineKeyboardButton("🔙 В каталог", callback_data="catalog")])
    return InlineKeyboardMarkup(keyboard)


# --- Клавиатуры оформления заказа ---

def verification_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для подтверждения или отмены заказа."""
    keyboard = [
        [InlineKeyboardButton("✅ Всё верно, подтверждаю", callback_data='confirm_order')],
        [InlineKeyboardButton("❌ Отменить", callback_data='cancel_order')],
    ]
    return InlineKeyboardMarkup(keyboard)


def phone_request_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура с кнопкой 'Поделиться номером'."""
    keyboard = [
        [KeyboardButton(text="📱 Поделиться номером", request_contact=True)],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)


# --- Остальные клавиатуры ---

def random_story_keyboard(heroine_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для случайной истории."""
    keyboard = [
        [InlineKeyboardButton("👕 Показать принт", callback_data=f"show_print_{heroine_id}")],
        [InlineKeyboardButton("➡ Следующая история", callback_data=f"random_story_{heroine_id}")],
        [InlineKeyboardButton("💬 Хочу такую", callback_data=f"iwant_{heroine_id}")],
        [InlineKeyboardButton("🔙 Назад в меню", callback_data="main_menu")],
    ]
    return InlineKeyboardMarkup(keyboard)


def print_view_keyboard(heroine_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для экрана 'Показать принт'."""
    keyboard = [
        [InlineKeyboardButton("💬 Хочу такую", callback_data=f"iwant_{heroine_id}")],
        [InlineKeyboardButton("🔙 Назад к списку", callback_data='catalog')]
    ]
    return InlineKeyboardMarkup(keyboard)


def i_want_this_keyboard(product_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для опции 'Хочу такую' из случайной истории."""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить в корзину", callback_data=f"add_to_cart_{product_id}")],
        [InlineKeyboardButton("↺ Ещё случайная история", callback_data="random_story")],
        [InlineKeyboardButton("🔙 Назад в меню", callback_data="main_menu")],
    ]
    return InlineKeyboardMarkup(keyboard)


def about_project_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для раздела 'О проекте'."""
    keyboard = [
        [InlineKeyboardButton("🔍 Посмотреть героинь", callback_data="catalog")],
        [InlineKeyboardButton("❤ Расскажи историю одной", callback_data="random_story")],
        [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")],
    ]
    return InlineKeyboardMarkup(keyboard)


def back_to_catalog_keyboard() -> InlineKeyboardMarkup:
    """Простая кнопка 'Назад к списку'."""
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад к списку", callback_data='catalog')]])