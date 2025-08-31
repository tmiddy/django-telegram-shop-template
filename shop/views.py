from django.shortcuts import render

# Create your views here.
# shop/views.py
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
import json
from yookassa.domain.notification import WebhookNotification
from .models import Order, Cart, CartItem, ProductVariant
from .services import send_telegram_notification # Эту функцию мы создадим
import logging

logger = logging.getLogger(__name__)

@csrf_exempt
def yookassa_webhook_view(request):
    if request.method == "POST":
        try:
            event_json = json.loads(request.body)
            notification_object = WebhookNotification(event_json)
            event = notification_object.event
            payment = notification_object.object

            if event == 'payment.succeeded':
                with transaction.atomic():
                    # Находим заказ и блокируем его для обновления
                    order = Order.objects.select_for_update().get(id=payment.metadata['order_id'])
                    
                    # Проверяем, что мы обрабатываем платеж только один раз
                    if order.status == Order.Status.PENDING:
                        order.status = Order.Status.PROCESSING
                        order.save()

                        # --- НОВАЯ ЛОГИКА: СПИСАНИЕ ТОВАРОВ И ОЧИСТКА КОРЗИНЫ ---
                        
                        # Блокируем строки вариантов для безопасного обновления
                        variants_in_order = [item.variant for item in order.items.all()]
                        ProductVariant.objects.select_for_update().filter(id__in=[v.id for v in variants_in_order])

                        # Повторно проверяем наличие и списываем товары
                        for item in order.items.all():
                            item.variant.refresh_from_db() # Обновляем данные из БД
                            if item.variant.quantity < item.quantity:
                                # Это критическая ситуация: товар купили, пока этот пользователь платил.
                                # Нужно обработать: сделать возврат, уведомить админа.
                                # Пока просто логируем ошибку.
                                logger.error(f"CRITICAL: Not enough stock for order {order.id}, variant {item.variant.id} after payment!")
                                # В реальном приложении здесь должен быть запущен процесс возврата денег.
                                continue # Пропускаем списание этого товара
                            
                            item.variant.quantity -= item.quantity
                            item.variant.save(update_fields=['quantity'])

                        # Очищаем корзину пользователя
                        Cart.objects.filter(user=order.user).delete()
                        
                        # -----------------------------------------------------------

                        send_telegram_notification(
                            user_id=order.user.chat_id, 
                            message=f"✅ Оплата по заказу №{order.id} прошла успешно! Готовим его к отправке."
                        )
            
            elif event == 'payment.canceled':
                with transaction.atomic():
                    order = Order.objects.select_for_update().get(id=payment.metadata['order_id'])
                    if order.status == Order.Status.PENDING:
                        order.status = Order.Status.CANCELED
                        order.save()

                        # Отправляем уведомление пользователю
                        send_telegram_notification(
                            user_id=order.user.chat_id, 
                            message=f"❌ Оплата по заказу №{order.id} была отменена."
                        )

        except json.JSONDecodeError:
            logger.error("Yookassa Webhook: Invalid JSON.")
            return HttpResponse(status=400)
        except Order.DoesNotExist:
             logger.error(f"Yookassa Webhook: Order with id={payment.metadata.get('order_id')} not found.")
             # Возвращаем 200, чтобы Юкасса не повторяла запрос
             return HttpResponse(status=200)
        except Exception as e:
            logger.error(f"Yookassa Webhook error: {e}")
            return HttpResponse(status=500)

    return HttpResponse(status=200)