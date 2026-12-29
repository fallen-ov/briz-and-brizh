# Бриз & Бриж — Онлайн-ресторан на Flask

Веб-приложение ресторана морепродуктов **«Бриз & Бриж»** с интерактивным меню, корзиной, оформлением и отменой заказов, бронированием столиков, админ-панелью и встроенной защитой (CSRF-токены, Content-Security-Policy с nonce, `SameSite=Strict`, хеширование паролей `bcrypt`).

## Стек технологий
- **Backend:** Python 3.11+, Flask, Flask-Login
- **Database:** SQLAlchemy 2 + PostgreSQL (`psycopg2`, JSONB для состава заказов)
- **Security:** `bcrypt`, CSRF-проверка, CSP headers, `python-dotenv`
- **Frontend:** Jinja2 Templates, HTML5/CSS3 (морская палитра)

## Возможности
- Просмотр активного меню и карточек блюд
- Корзина на сессиях, оформление заказов и история заказов в личном кабинете
- Онлайн-бронирование столиков с контролем доступных мест по категориям (`1-2`, `3-4`, `4+`)
- Панель администратора (`Admin`): добавление, скрытие/активация и удаление позиций меню, управление бронями и список пользователей

## Быстрый старт

1. Создайте виртуальное окружение и установите зависимости:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Создайте файл `.env` из `.env.example`:
   ```bash
   cp .env.example .env
   ```
   Укажите `DATABASE_URL` (PostgreSQL) и `FLASK_SECRET_KEY`.

3. Инициализируйте таблицы БД и запустите сервер:
   ```bash
   cd online_restaurant
   python online_restaurant_db.py
   python online_restaurant.py
   ```
   Откройте `http://127.0.0.1:5000` в браузере.
