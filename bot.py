import os
import sqlite3
import requests
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

# Состояния FSM для оформления заказа (стр. 13 методички)
BOUQUET, PHONE, ADDRESS = range(3)

# Меню бота (кнопки по методичке + тематика цветов)
MAIN_KEYBOARD = [
    ["💐 Каталог и цены", "🚚 Доставка и адрес"],
    ["📝 Оформить заказ", "🌤 Погода для доставки"],
    ["ℹ️ О сайте", "📞 Контакт"],
    ["❓ Помощь", "❌ Закрыть"],
]

def get_keyboard():
    return ReplyKeyboardMarkup(MAIN_KEYBOARD, resize_keyboard=True)

# Инициализация базы данных SQLite (стр. 13 методички)
def init_db():
    conn = sqlite3.connect("orders.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            bouquet TEXT,
            phone TEXT,
            address TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_order(user_id, username, bouquet, phone, address):
    conn = sqlite3.connect("orders.db")
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO orders (user_id, username, bouquet, phone, address, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, username, bouquet, phone, address, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()

# /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌸 Добро пожаловать в цветочный магазин!\n"
        "Выберите действие на кнопках ниже или отправьте /help.",
        reply_markup=get_keyboard()
    )

# /help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❓ Помощь:\n"
        "• «Каталог и цены» — список букетов.\n"
        "• «Доставка и адрес» — условия доставки.\n"
        "• «Оформить заказ» — пошаговая форма заказа.\n"
        "• «Погода для доставки» — проверка погоды перед отправкой цветов.\n"
        "• «О сайте» — информация о магазине.\n"
        "• «Контакт» — наши контакты.\n"
        "Для отмены заказа в процессе отправьте /cancel."
    )

# Обработка кнопок и фраз (стр. 9–10, 12 методички)
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    if "Каталог и цены" in text or "цены" in text.lower():
        await update.message.reply_text(
            "💐 Каталог и цены:\n"
            "• Розы (15 шт.) — 2500 ₽\n"
            "• Тюльпаны (25 шт.) — 1900 ₽\n"
            "• Авторский букет «Нежность» — 3200 ₽\n"
            "• Корзина «Сюрприз» — 4500 ₽\n\n"
            "Чтобы заказать — нажмите «📝 Оформить заказ»."
        )

    elif "Доставка и адрес" in text or "адрес" in text.lower() or "доставка" in text.lower():
        await update.message.reply_text(
            "🚚 Доставка и адрес:\n"
            "• Доставка по городу — от 300 ₽.\n"
            "• Бесплатно при заказе от 3000 ₽.\n"
            "• Работаем ежедневно с 09:00 до 21:00.\n"
            "• Срочная доставка за 2 часа — +500 ₽.\n"
            "Адрес магазина: ул. Академика Киренского, д. 10ст1."
        )

    elif "Погода для доставки" in text:
        # Внешний API через requests (стр. 12–13 методички)
        try:
            url = "https://api.open-meteo.com/v1/forecast?latitude=56.0184&longitude=92.8672&current_weather=true"
            response = requests.get(url, timeout=5)
            data = response.json()
            temp = data["current_weather"]["temperature"]
            wind = data["current_weather"]["windspeed"]
            advice = "Цветы лучше упаковать в защитную плёнку." if temp < 5 else "Погода благоприятна для доставки цветов."
            await update.message.reply_text(
                f"🌤 Погода для доставки (Красноярск):\n"
                f"Температура: {temp}°C\n"
                f"Ветер: {wind} км/ч\n"
                f"💡 Совет: {advice}"
            )
        except Exception:
            await update.message.reply_text(
                "🌤 Не удалось получить погоду (нет интернета или API недоступен). "
                "Перед доставкой проверьте погоду вручную."
            )

    elif "О сайте" in text:
        await update.message.reply_text(
            "ℹ️ О сайте:\n"
            "Наш магазин занимается продажей и доставкой свежих цветов.\n"
            "Выполнил студент группы УБ24-10Б — Ботулу Туйгун."
        )

    elif "Контакт" in text:
        await update.message.reply_text(
            "📞 Контакт:\n"
            "Телефон: +7 (983) 150-18-31\n"
            "E-mail: iamclownless@gmail.com\n"
            "Telegram: @iamclownless"
        )

    elif "Помощь" in text:
        await help_command(update, context)

    elif "Закрыть" in text:
        await update.message.reply_text(
            "Меню закрыто. Чтобы открыть снова — отправьте /start.",
            reply_markup=ReplyKeyboardRemove()
        )

    else:
        # Базовый echo из методички + подсказка по теме
        await update.message.reply_text(
            f"Вы сказали: {text}\n\n"
            "Я понимаю кнопки меню по доставке цветов. Отправьте /start, чтобы открыть меню."
        )

# --- FSM / ConversationHandler: оформление заказа (стр. 13 методички) ---

async def order_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📝 Оформление заказа.\n"
        "Шаг 1 из 3: напишите, какой букет вы хотите (например: «Розы 15 шт.»).\n"
        "Для отмены отправьте /cancel.",
        reply_markup=ReplyKeyboardRemove()
    )
    return BOUQUET

async def order_bouquet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["bouquet"] = update.message.text
    await update.message.reply_text(
        "Шаг 2 из 3: укажите ваш номер телефона."
    )
    return PHONE

async def order_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["phone"] = update.message.text
    await update.message.reply_text(
        "Шаг 3 из 3: укажите адрес доставки и удобное время."
    )
    return ADDRESS

async def order_address(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["address"] = update.message.text
    user = update.effective_user
    save_order(
        user.id,
        user.username or user.first_name,
        context.user_data["bouquet"],
        context.user_data["phone"],
        context.user_data["address"]
    )
    await update.message.reply_text(
        "✅ Заказ сохранён!\n"
        f"Букет: {context.user_data['bouquet']}\n"
        f"Телефон: {context.user_data['phone']}\n"
        f"Адрес: {context.user_data['address']}\n\n"
        "Мы свяжемся с вами для подтверждения.",
        reply_markup=get_keyboard()
    )
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Оформление заказа отменено.",
        reply_markup=get_keyboard()
    )
    return ConversationHandler.END


if __name__ == "__main__":
    init_db()

    # Токен берём из переменной среды (стр. 12 методички), а если её нет — можно временно вписать строкой
    token = os.environ.get("BOT_TOKEN", "9174653884:AAHZc-SHu_Rea8iqGMKOJr_uCmh_qRy67BY")

    app = ApplicationBuilder().token(token).build()

    # Сценарий FSM для заказа
    order_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("Оформить заказ"), order_start)],
        states={
            BOUQUET: [MessageHandler(filters.TEXT & ~filters.COMMAND, order_bouquet)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, order_phone)],
            ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, order_address)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(order_conv)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Бот цветочного магазина запущен...")
    app.run_polling()