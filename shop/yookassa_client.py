# shop/yookassa_client.py
from django.conf import settings
from yookassa import Configuration

def get_yookassa_client():
    """Инициализирует и возвращает клиент ЮKassa."""
    Configuration.account_id = settings.YOOKASSA_SHOP_ID
    Configuration.secret_key = settings.YOOKASSA_SECRET_KEY
    return Configuration