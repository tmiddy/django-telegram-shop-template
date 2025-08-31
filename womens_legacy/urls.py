from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from shop.views import yookassa_webhook_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('payments/yookassa/webhook/', yookassa_webhook_view, name='yookassa-webhook'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)