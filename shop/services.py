# shop/services.py

from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce
from .models import (
    TelegramUser, Heroine, Product, ProductVariant, Order, OrderItem,
    ProductImage, Cart, CartItem, Dialog, Message 
)
import random
import logging
from yookassa import Payment
import uuid
from .yookassa_client import get_yookassa_client
from telegram import Bot
from django.conf import settings  # <--- ДОБАВЬТЕ ЭТУ СТРОКУ
from telegram import Bot         # <--- И ЭТУ ТОЖЕ, если ее еще нет
import asyncio   
from decimal import Decimal 

logger = logging.getLogger('bot_logs')


# --- Пользователи ---

@sync_to_async
def get_or_create_user(chat_id: int, username: str, first_name: str) -> TelegramUser:
    user, _ = TelegramUser.objects.get_or_create(
        chat_id=chat_id,
        defaults={'username': username, 'first_name': first_name}
    )
    return user


@sync_to_async
def update_user_contact_info(user_id: int, phone: str | None = None, address: str | None = None):
    user = TelegramUser.objects.filter(chat_id=user_id).first()
    if user:
        if phone:
            user.phone_number = phone
        if address:
            user.address = address
        user.save()
    return user


# --- Каталог и Товары ---

@sync_to_async
def get_active_heroines_with_stock():
    return list(Heroine.objects.filter(is_active=True, product__variants__quantity__gt=0).distinct())


@sync_to_async
def get_images_for_product(product_id: int):
    return list(ProductImage.objects.filter(product_id=product_id))


@sync_to_async
def get_product_by_heroine_id(heroine_id: int) -> Product | None:
    return Product.objects.select_related('heroine').prefetch_related('images').filter(heroine_id=heroine_id).first()


@sync_to_async
def get_variants_for_product(product_id: int):
    # ИСПРАВЛЕНО: Добавлена глубокая загрузка product__heroine
    return list(
        ProductVariant.objects.select_related('product__heroine').filter(
            product_id=product_id,
            quantity__gt=0
        )
    )


@sync_to_async
def get_random_heroine(exclude_id: int | None = None):
    query = Heroine.objects.filter(is_active=True, product__variants__quantity__gt=0).distinct()
    if exclude_id:
        query = query.exclude(id=exclude_id)
    heroines_list = list(query)
    return random.choice(heroines_list) if heroines_list else None


# --- Корзина ---

@sync_to_async
def add_to_cart(user_id: int, variant_id: int, quantity: int = 1) -> tuple[bool, str]:
    """Добавляет товар в корзину. Возвращает (успех, сообщение)."""
    try:
        user = TelegramUser.objects.get(chat_id=user_id)
        cart, _ = Cart.objects.get_or_create(user=user)
        variant = ProductVariant.objects.get(id=variant_id)

        if variant.quantity < quantity:
            return False, f"К сожалению, на складе осталось только {variant.quantity} шт."

        item, created = CartItem.objects.get_or_create(cart=cart, variant=variant)

        total_needed = (item.quantity if not created else 0) + quantity

        if variant.quantity < total_needed:
            return False, f"Не можем добавить. На складе {variant.quantity} шт., а в корзине уже {item.quantity}."

        if not created:
            item.quantity += quantity
        else:
            item.quantity = quantity

        item.save()
        return True, "Добавлено в корзину!"
    except (TelegramUser.DoesNotExist, ProductVariant.DoesNotExist):
        return False, "Произошла ошибка. Попробуйте снова."


@sync_to_async
def get_cart_for_user(user_id: int) -> Cart | None:
    """
    Возвращает корзину пользователя со всеми товарами и
    предварительно рассчитанной общей стоимостью.
    ИСПРАВЛЕНО: Использует annotate для безопасного расчета total_price.
    """
    cart = Cart.objects.annotate(
        precalculated_total=Coalesce(
            Sum(
                F('items__quantity') * F('items__variant__price'),
                output_field=DecimalField()
            ),
            0.0,
            output_field=DecimalField()
        )
    ).prefetch_related(
        'items__variant__product__heroine'
    ).filter(user__chat_id=user_id).first()

    if cart:
        # Динамически добавляем атрибут total_price к объекту
        cart.total_price = cart.precalculated_total

    return cart


@sync_to_async
def remove_cart_item(item_id: int) -> bool:
    """Удаляет товар из корзины."""
    deleted_count, _ = CartItem.objects.filter(id=item_id).delete()
    return deleted_count > 0


# --- Заказы ---

@sync_to_async
@transaction.atomic # Транзакция все еще важна для целостности создания заказа
def create_order_from_cart(user_id: int, user_data: dict) -> tuple[Order | None, str | None, str | None]:
    """
    Создает заказ со статусом PENDING и инициирует платеж в ЮKassa.
    Не списывает товары и не очищает корзину.
    Возвращает: (объект_заказа, ссылка_на_оплату, сообщение_об_ошибке)
    """
    try:
        cart = Cart.objects.select_related('user').prefetch_related('items__variant__product').get(user__chat_id=user_id)
        if not cart.items.exists():
            return None, None, "Ваша корзина пуста."

        # Проверяем наличие всех товаров на складе ПЕРЕД созданием платежа
        for item in cart.items.all():
            if item.variant.quantity < item.quantity:
                # Используем .get_size_display() для человекочитаемого размера
                size_display = item.variant.get_size_display()
                return None, None, f"Упс! Футболка «{item.variant.product.name}» размера {size_display} закончилась, пока вы оформляли заказ."

        total_price = sum(item.quantity * item.variant.price for item in cart.items.all())

        order = Order.objects.create(
            user=cart.user,
            customer_name=user_data['name'],
            delivery_address=user_data['address'],
            phone_number=user_data['phone'],
            total_price=total_price,
            status=Order.Status.PENDING # Явно указываем статус
        )

        # Переносим товары из корзины в OrderItem, но не меняем сток
        for item in cart.items.all():
            OrderItem.objects.create(
                order=order,
                variant=item.variant,
                quantity=item.quantity,
                price_per_item=item.variant.price
            )

        get_yookassa_client()

        payment = Payment.create({
            "amount": {"value": str(order.total_amount), "currency": "RUB"},
            "confirmation": {"type": "redirect", "return_url": f"https://t.me/{settings.BOT_USERNAME}"},
            "capture": True,
            "description": f"Заказ №{order.id}",
            "metadata": {"order_id": order.id}
        }, uuid.uuid4())

        order.payment_id = payment.id
        order.save()
        
        # ВНИМАНИЕ: МЫ БОЛЬШЕ НЕ СПИСЫВАЕМ ТОВАРЫ И НЕ ОЧИЩАЕМ КОРЗИНУ ЗДЕСЬ

        return order, payment.confirmation.confirmation_url, None

    except Cart.DoesNotExist:
        return None, None, "Ваша корзина пуста."
    except Exception as e:
        logger.error(f"Error creating order for user {user_id}: {e}")
        return None, None, "Произошла непредвиденная ошибка при создании заказа."
    
@sync_to_async
def save_user_message(user_id: int, text: str) -> Dialog:
    """Сохраняет сообщение от пользователя и возвращает диалог."""
    user = TelegramUser.objects.get(chat_id=user_id)
    dialog, _ = Dialog.objects.get_or_create(user=user)
    
    Message.objects.create(
        dialog=dialog,
        text=text,
        is_from_user=True
    )
    
    dialog.has_unread_admin_messages = True
    dialog.save() # Обновит last_message_time
    
    return dialog

def send_telegram_notification(user_id: int, message: str):
    """Синхронная функция для отправки уведомлений из webhook."""
    try:
        bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
        asyncio.run(bot.send_message(chat_id=user_id, text=message))
    except Exception as e:
        logger.error(f"Failed to send notification to user {user_id}: {e}")
