# Telegram Shop Bot Template (RU/EN)

---

### 🇷🇺 Русский

Шаблон Telegram-бота для интернет-магазина, построенный на Django и `python-telegram-bot`. Включает в себя каталог товаров, корзину, интеграцию с платежной системой ЮKassa и удобный чат с администратором через админ-панель Django.

#### ✨ Основные возможности

*   **Каталог товаров**: Просмотр товаров с фотографиями и описаниями.
*   **Корзина**: Добавление товаров, просмотр содержимого, удаление позиций.
*   **Оформление заказа**: Пошаговый сбор данных от пользователя (имя, телефон, адрес).
*   **Интеграция с ЮKassa**: Автоматическое создание платежной ссылки после подтверждения заказа.
*   **Чат с админом**: Пользователи могут писать сообщения боту, которые приходят в админ-панель Django, откуда администратор может ответить.
*   **Планировщик рассылок**: Гибкая настройка автоматических рассылок пользователям через админ-панель.
*   **Сохранение данных**: Адрес и телефон пользователя сохраняются для будущих заказов.
*   **Асинхронность**: Проект использует асинхронные функции для взаимодействия с Telegram API.

#### 🛠️ Стек технологий

*   **Бэкенд**: Django 5.x
*   **Telegram API**: `python-telegram-bot`
*   **Платежи**: ЮKassa API
*   **Планировщик задач**: `APScheduler`
*   **Веб-сервер (для продакшена)**: Gunicorn + Nginx (рекомендуется)
*   **База данных**: SQLite (для разработки), PostgreSQL (рекомендуется для продакшена)

#### 🚀 Установка и запуск

1.  **Клонируйте репозиторий (или используйте как шаблон):**
    ```bash
    git clone https://github.com/your-username/your-repo-name.git
    cd your-repo-name
    ```

2.  **Создайте и активируйте виртуальное окружение:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # Для Windows: venv\Scripts\activate
    ```

3.  **Установите зависимости:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Настройте переменные окружения:**
    Скопируйте `.env.example` в `.env` и заполните своими данными.
    ```bash
    cp .env.example .env
    ```
    Вам понадобятся:
    *   `TELEGRAM_BOT_TOKEN` — токен вашего бота от [@BotFather](https://t.me/BotFather).
    *   `BOT_USERNAME` — имя пользователя вашего бота (без @).
    *   `ADMIN_CHAT_ID` — ваш Telegram Chat ID для получения уведомлений.
    *   `YOOKASSA_SHOP_ID` и `YOOKASSA_SECRET_KEY` — ключи от вашего магазина в [ЮKassa](https://yookassa.ru/).
    *   `SITE_URL` — публичный URL вашего сайта (например, `https://yourdomain.com`).

5.  **Примените миграции:**
    ```bash
    python manage.py migrate
    ```

6.  **Создайте суперпользователя для доступа к админ-панели:**
    ```bash
    python manage.py createsuperuser
    ```

7.  **Запустите Django-сервер:**
    ```bash
    python manage.py runserver
    ```

8.  **В отдельном терминале запустите бота:**
    ```bash
    python manage.py start_bot
    ```

---

### 🇬🇧 English

A Telegram bot template for an online store, built with Django and `python-telegram-bot`. It features a product catalog, a shopping cart, integration with the YooKassa payment system, and a convenient admin chat via the Django admin panel.

#### ✨ Key Features

*   **Product Catalog**: Browse products with photos and descriptions.
*   **Shopping Cart**: Add items, view cart contents, and remove items.
*   **Checkout Process**: Step-by-step collection of user data (name, phone, address).
*   **YooKassa Integration**: Automatic generation of a payment link after order confirmation.
*   **Admin Chat**: Users can send messages to the bot, which appear in the Django admin panel, where an admin can reply.
*   **Mailing Scheduler**: Flexible configuration of automated mailings to users through the admin panel.
*   **Data Persistence**: User's address and phone number are saved for future orders.
*   **Asynchronous**: The project utilizes async functions for interacting with the Telegram API.

#### 🛠️ Tech Stack

*   **Backend**: Django 5.x
*   **Telegram API**: `python-telegram-bot`
*   **Payments**: YooKassa API
*   **Task Scheduler**: `APScheduler`
*   **Web Server (for production)**: Gunicorn + Nginx (recommended)
*   **Database**: SQLite (for development), PostgreSQL (recommended for production)

#### 🚀 Setup and Launch

1.  **Clone the repository (or use it as a template):**
    ```bash
    git clone https://github.com/your-username/your-repo-name.git
    cd your-repo-name
    ```

2.  **Create and activate a virtual environment:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # For Windows: venv\Scripts\activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configure environment variables:**
    Copy `.env.example` to `.env` and fill in your credentials.
    ```bash
    cp .env.example .env
    ```
    You will need:
    *   `TELEGRAM_BOT_TOKEN` — your bot's token from [@BotFather](https://t.me/BotFather).
    *   `BOT_USERNAME` - your bot's username (without @).
    *   `ADMIN_CHAT_ID` — your personal Telegram Chat ID to receive notifications.
    *   `YOOKASSA_SHOP_ID` and `YOOKASSA_SECRET_KEY` — keys from your [YooKassa](https://yookassa.ru/) shop.
    *   `SITE_URL` — the public URL of your website (e.g., `https://yourdomain.com`).

5.  **Apply migrations:**
    ```bash
    python manage.py migrate
    ```

6.  **Create a superuser to access the admin panel:**
    ```bash
    python manage.py createsuperuser
    ```

7.  **Run the Django server:**
    ```bash
    python manage.py runserver
    ```

8.  **In a separate terminal, launch the bot:**
    ```bash
    python manage.py start_bot
    ```