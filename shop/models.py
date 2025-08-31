# shop/models.py

from django.db import models
from django.db.models import Sum, F
from django.core.validators import MinValueValidator, MaxValueValidator
from decimal import Decimal

class TelegramUser(models.Model):
    chat_id = models.BigIntegerField(unique=True, primary_key=True, verbose_name="ID чата")
    username = models.CharField(max_length=255, null=True, blank=True, verbose_name="Имя пользователя")
    first_name = models.CharField(max_length=255, null=True, blank=True, verbose_name="Имя")
    phone_number = models.CharField(max_length=20, null=True, blank=True, verbose_name="Номер телефона")
    address = models.TextField(null=True, blank=True, verbose_name="Последний адрес")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата регистрации")

    def __str__(self):
        return self.username or str(self.chat_id)

    class Meta:
        verbose_name = "Пользователь Telegram"
        verbose_name_plural = "Пользователи Telegram"


class Heroine(models.Model):
    name = models.CharField(max_length=100, verbose_name="Имя героини")
    icon = models.CharField(max_length=10, help_text="Эмодзи, например 🧪", verbose_name="Иконка")
    teaser = models.TextField(verbose_name="История-тизер")
    quote = models.CharField(max_length=255, verbose_name="Цитата для футболки")
    is_active = models.BooleanField(default=True, verbose_name="Активна в каталоге")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Героиня"
        verbose_name_plural = "Героини"


class Product(models.Model):
    heroine = models.OneToOneField('shop.Heroine', on_delete=models.CASCADE, verbose_name="Героиня")
    name = models.CharField(max_length=255, verbose_name="Название товара")
    description = models.TextField(blank=True, verbose_name="Описание")

    def __str__(self):
        return f"{self.name} «{self.heroine.name}»"

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"


class ProductImage(models.Model):
    product = models.ForeignKey('shop.Product', related_name='images', on_delete=models.CASCADE, verbose_name="Товар")
    image = models.ImageField(upload_to='products/', verbose_name="Изображение")

    def __str__(self):
        return f"Изображение для {self.product.name}"

    class Meta:
        verbose_name = "Изображение товара"


class ProductVariant(models.Model):
    SIZE_CHOICES = [
        ('XS', 'XS'), ('S', 'S'), ('M', 'M'),
        ('L', 'L'), ('XL', 'XL'), ('XXL', 'XXL'),
    ]
    product = models.ForeignKey('shop.Product', related_name='variants', on_delete=models.CASCADE, verbose_name="Товар")
    size = models.CharField(max_length=5, choices=SIZE_CHOICES, verbose_name="Размер")
    color = models.CharField(max_length=50, default="белый", verbose_name="Цвет")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=1790.00, verbose_name="Цена")
    quantity = models.PositiveIntegerField(default=0, verbose_name="Количество на складе")

    class Meta:
        verbose_name = "Вариант товара"
        verbose_name_plural = "Варианты товаров"
        unique_together = ('product', 'size', 'color')

    def __str__(self):
        return f"{self.product.name} ({self.get_size_display()}, {self.color})"


# --- МОДЕЛИ ДЛЯ КОРЗИНЫ ---

class Cart(models.Model):
    """Корзина пользователя."""
    user = models.OneToOneField(TelegramUser, on_delete=models.CASCADE, related_name='cart', verbose_name="Пользователь")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Корзина пользователя {self.user}"

    # ИСПРАВЛЕНО: @property total_price удалено,
    # так как его вычисление перенесено в сервисный слой
    # для асинхронной безопасности.

    class Meta:
        verbose_name = "Корзина"
        verbose_name_plural = "Корзины"


class CartItem(models.Model):
    """Элемент корзины (конкретный товар и его количество)."""
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items', verbose_name="Корзина")
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, verbose_name="Вариант товара")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Количество")

    def __str__(self):
        return f"{self.quantity} x {self.variant}"

    @property
    def item_total_price(self):
        return self.quantity * self.variant.price

    class Meta:
        verbose_name = "Товар в корзине"
        verbose_name_plural = "Товары в корзине"
        unique_together = ('cart', 'variant')


# --- ОБНОВЛЕННАЯ МОДЕЛЬ ЗАКАЗА ---

class Order(models.Model):
    """
    Модель для хранения информации о заказе, его статусе,
    данных для доставки и платежной информации.
    """
    # Внутренний класс для хранения и отображения статусов заказа
    class Status(models.TextChoices):
        PENDING = 'pending', 'Ожидает оплаты'
        PROCESSING = 'processing', 'В обработке'
        SHIPPED = 'shipped', 'Отправлен'
        COMPLETED = 'completed', 'Завершен'
        CANCELED = 'canceled', 'Отменен'
        FAILED = 'failed', 'Ошибка оплаты'

    user = models.ForeignKey(TelegramUser, on_delete=models.PROTECT, verbose_name="Пользователь")
    
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Статус заказа"
    )
    
    # --- Данные для доставки ---
    customer_name = models.CharField(max_length=255, verbose_name="Имя клиента")
    delivery_address = models.TextField(verbose_name="Адрес доставки")
    phone_number = models.CharField(max_length=20, verbose_name="Номер телефона")
    
    # КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: Используем Decimal('0.00') для значения по умолчанию
    shipping_cost = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00'), 
        verbose_name="Стоимость доставки"
    )
    track_number = models.CharField(max_length=50, null=True, blank=True, verbose_name="Трек-номер")

    # --- Данные для оплаты ---
    payment_id = models.CharField(
        max_length=100, 
        unique=True, 
        null=True, 
        blank=True, 
        verbose_name="ID платежа ЮKassa"
    )
    total_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Стоимость товаров")
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Итоговая сумма к оплате")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    
    def save(self, *args, **kwargs):
        """
        Переопределяем метод save для автоматического расчета
        итоговой суммы перед сохранением заказа в базу данных.
        """
        self.total_amount = self.total_price + self.shipping_cost
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Заказ №{self.id} от {self.user}"

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        # УЛУЧШЕНИЕ: Добавляем сортировку по умолчанию, чтобы новые заказы были вверху
        ordering = ['-created_at']


class OrderItem(models.Model):
    """Связывает заказ с конкретными купленными товарами."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    variant = models.ForeignKey(ProductVariant, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    price_per_item = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.quantity} x {self.variant.product.name} для заказа {self.order.id}"

class Dialog(models.Model):
    """Диалог с пользователем."""
    user = models.OneToOneField(TelegramUser, on_delete=models.CASCADE, verbose_name="Пользователь", related_name="dialog")
    has_unread_admin_messages = models.BooleanField(default=False, verbose_name="Непрочитанные сообщения")
    last_message_time = models.DateTimeField(auto_now=True, verbose_name="Время последнего сообщения")

    def __str__(self):
        return f"Диалог с {self.user}"

    class Meta:
        verbose_name = "Диалог"
        verbose_name_plural = "Диалоги"
        ordering = ['-last_message_time']


class Message(models.Model):
    """Сообщение в диалоге."""
    dialog = models.ForeignKey(Dialog, on_delete=models.CASCADE, related_name="messages", verbose_name="Диалог")
    text = models.TextField(verbose_name="Текст сообщения")
    is_from_user = models.BooleanField(verbose_name="От пользователя?")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")

    def __str__(self):
        return f"Сообщение от {'пользователя' if self.is_from_user else 'админа'} в {self.created_at:%Y-%m-%d %H:%M}"

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        ordering = ['created_at']

class SchedulerState(models.Model):
    """Простая модель для хранения состояния ключ-значение для планировщика."""
    key = models.CharField(max_length=100, primary_key=True)
    value = models.CharField(max_length=255)

    def __str__(self):
        return f"{self.key}: {self.value}"

    class Meta:
        verbose_name = "Состояние планировщика"
        verbose_name_plural = "Состояния планировщика"

class Mailing(models.Model):
    """Модель для настройки и управления рассылками."""
    
    name = models.CharField(max_length=100, unique=True, verbose_name="Название рассылки")
    text = models.TextField(verbose_name="Текст сообщения")
    
    # Интервал в днях
    min_days_interval = models.PositiveIntegerField(
        default=2,
        verbose_name="Мин. интервал (дней)",
        validators=[MinValueValidator(1)]
    )
    max_days_interval = models.PositiveIntegerField(
        default=5,
        verbose_name="Макс. интервал (дней)",
        validators=[MinValueValidator(1)]
    )

    # Временной промежуток для отправки
    start_time = models.TimeField(default='10:00', verbose_name="Начало отправки в (ЧЧ:ММ)")
    end_time = models.TimeField(default='20:00', verbose_name="Конец отправки в (ЧЧ:ММ)")

    is_active = models.BooleanField(default=True, verbose_name="Активна")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Рассылка"
        verbose_name_plural = "Рассылки"