# black-russia-monitor.
BLACK RUSSIA Telegram Bot
import os
import logging
import httpx

from telegram import (
    Update,
    ReplyKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")
API_URL = "https://api.blackrussia.online/servers.json"

logging.basicConfig(level=logging.INFO)

MENU = ReplyKeyboardMarkup(
    [
        ["📡 Онлайн серверов"],
        ["🎁 Игровые дропы"],
        ["🔔 Уведомления", "ℹ️ Помощь"],
    ],
    resize_keyboard=True
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔥 BLACK RUSSIA HELPER\n\n"
        "Добро пожаловать!\n"
        "Выбери нужную функцию в меню.",
        reply_markup=MENU
    )


async def get_servers():
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(API_URL)
        response.raise_for_status()
        data = response.json()

    if not isinstance(data, list):
        raise ValueError("Неожиданный формат данных")

    return data


async def online(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📡 Проверяю сервера...")

    try:
        servers = await get_servers()

        lines = ["📊 BLACK RUSSIA — ОНЛАЙН\n"]

        for server in servers:
            name = server.get("name", "Неизвестно")
            count = server.get("online", "?")
            maximum = server.get("maxonline", "?")

            lines.append(f"🟢 {name}: {count}/{maximum}")

        text = "\n".join(lines)

        if len(text) > 4000:
            text = text[:3900] + "\n\nСписок сокращён."

        await update.message.reply_text(text)

    except Exception as error:
        logging.exception("Ошибка получения онлайна")
        await update.message.reply_text(
            "❌ Не удалось получить онлайн.\n"
            "Попробуй немного позже."
        )


async def drops(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎁 МОНИТОРИНГ ИГРОВЫХ ДРОПОВ\n\n"
        "Модуль подготовлен, но источник игровых "
        "событий пока не подключён.\n\n"
        "Для автоматического обнаружения нужно "
        "получить доступ к достоверным данным игры."
    )


async def notifications(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔔 УВЕДОМЛЕНИЯ\n\n"
        "Настройка уведомлений будет доступна "
        "после подключения источника игровых дропов."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ КОМАНДЫ БОТА\n\n"
        "/start — главное меню\n"
        "/online — проверить онлайн\n"
        "/drops — мониторинг дропов\n"
        "/help — помощь"
    )


async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    if text == "📡 Онлайн серверов":
        await online(update, context)
    elif text == "🎁 Игровые дропы":
        await drops(update, context)
    elif text == "🔔 Уведомления":
        await notifications(update, context)
    elif text == "ℹ️ Помощь":
        await help_command(update, context)


def main():
    if not TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("online", online))
    app.add_handler(CommandHandler("drops", drops))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, menu_handler)
    )

    print("BLACK RUSSIA HELPER запущен!")
    app.run_polling()


if __name__ == "__main__":
    main()
