from django.shortcuts import render

# Create your views here.
# shop/views.py
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
import json
from yookassa.domain.notification import WebhookNotification
from .models import Order, Cart, CartItem, ProductVariant
from .services import send_telegram_notification 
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
                    
                    order = Order.objects.select_for_update().get(id=payment.metadata['order_id'])
                    
                    
                    if order.status == Order.Status.PENDING:
                        order.status = Order.Status.PROCESSING
                        order.save()

                        # --- НОВАЯ ЛОГИКА: СПИСАНИЕ ТОВАРОВ И ОЧИСТКА КОРЗИНЫ ---
                        
                        
                        variants_in_order = [item.variant for item in order.items.all()]
                        ProductVariant.objects.select_for_update().filter(id__in=[v.id for v in variants_in_order])

                        
                        for item in order.items.all():
                            item.variant.refresh_from_db() # Обновляем данные из БД
                            if item.variant.quantity < item.quantity:
                                
                                logger.error(f"CRITICAL: Not enough stock for order {order.id}, variant {item.variant.id} after payment!")
                                
                                continue 
                            
                            item.variant.quantity -= item.quantity
                            item.variant.save(update_fields=['quantity'])

                        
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

                        
                        send_telegram_notification(
                            user_id=order.user.chat_id, 
                            message=f"❌ Оплата по заказу №{order.id} была отменена."
                        )

        except json.JSONDecodeError:
            logger.error("Yookassa Webhook: Invalid JSON.")
            return HttpResponse(status=400)
        except Order.DoesNotExist:
             logger.error(f"Yookassa Webhook: Order with id={payment.metadata.get('order_id')} not found.")
             
             return HttpResponse(status=200)
        except Exception as e:
            logger.error(f"Yookassa Webhook error: {e}")
            return HttpResponse(status=500)

    return HttpResponse(status=200)