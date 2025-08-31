# shop/admin.py

from django.contrib import admin, messages
from django.urls import path, reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.html import format_html
from django.db.models import Sum, F
from django.conf import settings
import asyncio
import telegram

from .models import (
    TelegramUser, Heroine, Product, ProductVariant, Order, ProductImage,
    Cart, CartItem, OrderItem, Dialog, Message, Mailing # <-- Добавили Mailing
)


# --- Утилита для отправки сообщений из синхронного кода Django ---
def send_telegram_message(chat_id: int, text: str):
    """Синхронная обертка для отправки сообщения Telegram."""
    try:
        bot = telegram.Bot(token=settings.TELEGRAM_BOT_TOKEN)
        asyncio.run(bot.send_message(chat_id=chat_id, text=text))
        return True
    except Exception as e:
        print(f"Error sending telegram message to {chat_id}: {e}")
        return False


# --- Основные модели каталога и заказов ---

class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1

class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'heroine')
    inlines = [ProductImageInline, ProductVariantInline]
    search_fields = ('name', 'heroine__name')

@admin.register(Heroine)
class HeroineAdmin(admin.ModelAdmin):
    list_display = ('name', 'icon', 'is_active')
    list_filter = ('is_active',)

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('variant', 'quantity', 'price_per_item')
    can_delete = False

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'customer_name', 'total_price', 'created_at')
    readonly_fields = ('user', 'customer_name', 'delivery_address', 'phone_number', 'created_at', 'total_price')
    inlines = [OrderItemInline]
    search_fields = ('id', 'user__username', 'customer_name', 'phone_number')
    list_filter = ('created_at',)
    date_hierarchy = 'created_at'


# --- Модели коммуникаций ---

@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = ('chat_id', 'username', 'first_name', 'created_at', 'initiate_chat_link')
    search_fields = ('chat_id', 'username', 'first_name')
    readonly_fields = ('chat_id', 'username', 'first_name', 'phone_number', 'address', 'created_at')

    def initiate_chat_link(self, obj):
        url = reverse('admin:shop_telegramuser_start_chat', args=[obj.pk])
        return format_html('<a href="{}" class="button">Написать</a>', url)
    
    initiate_chat_link.short_description = "Связаться"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:user_id>/start_chat/',
                self.admin_site.admin_view(self.start_chat_view),
                name='shop_telegramuser_start_chat'
            ),
        ]
        return custom_urls + urls

    def start_chat_view(self, request, user_id):
        user = get_object_or_404(TelegramUser, pk=user_id)
        dialog, _ = Dialog.objects.get_or_create(user=user)
        chat_url = reverse('admin:shop_dialog_chat', args=[dialog.pk])
        return redirect(chat_url)

@admin.register(Dialog)
class DialogAdmin(admin.ModelAdmin):
    list_display = ('user', 'last_message_preview', 'last_message_time', 'unread_status', 'chat_link')
    list_filter = ('has_unread_admin_messages',)
    readonly_fields = ('user', 'last_message_time')
    search_fields = ('user__username', 'user__first_name')
    list_per_page = 20

    def last_message_preview(self, obj):
        last_msg = obj.messages.order_by('-created_at').first()
        if last_msg:
            prefix = '👤' if last_msg.is_from_user else '🤖'
            return f"{prefix} {last_msg.text[:50]}..."
        return "Нет сообщений"
    last_message_preview.short_description = "Последнее сообщение"

    def unread_status(self, obj):
        if obj.has_unread_admin_messages:
            return format_html('<span style="color: red; font-weight: bold;">● Новое</span>')
        return format_html('<span style="color: green;">✓ Прочитано</span>')
    unread_status.short_description = "Статус"
    unread_status.admin_order_field = 'has_unread_admin_messages'

    def chat_link(self, obj):
        url = reverse('admin:shop_dialog_chat', args=[obj.pk])
        return format_html('<a href="{}" class="button">Перейти к чату</a>', url)
    chat_link.short_description = "Действие"
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('<int:dialog_id>/chat/', self.admin_site.admin_view(self.chat_view), name='shop_dialog_chat'),
            # URL для редактирования и удаления сообщений
            path('message/<int:message_id>/edit/', self.admin_site.admin_view(self.edit_message_view), name='shop_message_edit'),
            path('message/<int:message_id>/delete/', self.admin_site.admin_view(self.delete_message_view), name='shop_message_delete'),
        ]
        return custom_urls + urls

    def chat_view(self, request, dialog_id):
        dialog = get_object_or_404(Dialog, pk=dialog_id)

        if request.method == 'POST':
            reply_text = request.POST.get('reply_text')
            if reply_text:
                Message.objects.create(dialog=dialog, text=reply_text, is_from_user=False)
                sent = send_telegram_message(dialog.user.chat_id, reply_text)
                if sent:
                    self.message_user(request, "Сообщение успешно отправлено.", level=messages.SUCCESS)
                else:
                    self.message_user(request, "Не удалось отправить сообщение в Telegram.", level=messages.ERROR)
                dialog.save() # Обновляет last_message_time
            return redirect(request.path_info)

        if dialog.has_unread_admin_messages:
            dialog.has_unread_admin_messages = False
            dialog.save(update_fields=['has_unread_admin_messages'])

        context = {
            **self.admin_site.each_context(request),
            'title': f"Чат с {dialog.user}",
            'dialog': dialog,
            'messages': dialog.messages.order_by('created_at'),
            'opts': self.model._meta,
        }
        return render(request, 'admin/shop/dialog/chat_view.html', context)
    
    def edit_message_view(self, request, message_id):
        # Редактировать можно только сообщения админа
        message = get_object_or_404(Message, pk=message_id, is_from_user=False)
        dialog_id = message.dialog.pk
        
        if request.method == 'POST':
            new_text = request.POST.get('text')
            if new_text:
                message.text = new_text
                message.save(update_fields=['text'])
                self.message_user(request, "Сообщение успешно обновлено.", level=messages.SUCCESS)
                return redirect(reverse('admin:shop_dialog_chat', args=[dialog_id]))
        
        context = {
            **self.admin_site.each_context(request),
            'title': f"Редактирование сообщения",
            'message_to_edit': message,
            'opts': self.model._meta,
        }
        return render(request, 'admin/shop/message/edit_form.html', context)

    def delete_message_view(self, request, message_id):
        message = get_object_or_404(Message, pk=message_id)
        dialog_id = message.dialog.pk
        
        if request.method == 'POST':
            message.delete()
            self.message_user(request, "Сообщение успешно удалено.", level=messages.SUCCESS)
            return redirect(reverse('admin:shop_dialog_chat', args=[dialog_id]))
        
        context = {
            **self.admin_site.each_context(request),
            'title': f"Подтверждение удаления",
            'message_to_delete': message,
            'opts': self.model._meta,
        }
        return render(request, 'admin/shop/message/delete_confirm.html', context)


# --- Остальные модели (Связанные данные) ---

class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ('variant', 'quantity', 'item_total_price')

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'created_at', 'calculated_total_price')
    inlines = [CartItemInline]
    readonly_fields = ('user', 'created_at')

    def calculated_total_price(self, obj):
        total = obj.items.aggregate(
            total=Sum(F('quantity') * F('variant__price'))
        )['total']
        return f"{total or 0.00} ₽"
    calculated_total_price.short_description = 'Итоговая стоимость'

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('items__variant')
    
@admin.register(Mailing)
class MailingAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'min_days_interval', 'max_days_interval', 'start_time', 'end_time')
    list_filter = ('is_active',)


# Регистрация остальных моделей
admin.site.register(ProductVariant)
admin.site.register(ProductImage)
admin.site.register(OrderItem)
admin.site.register(CartItem)
admin.site.register(Message)