import os
import json
import sqlite3
import socket
import struct
import asyncio
from datetime import time, datetime, timedelta
from zoneinfo import ZoneInfo

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

TOKEN = os.environ["BOT_TOKEN"]
DB = "bot.db"


def connect():
    return sqlite3.connect(DB)


def init_db():
    with connect() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            chat INTEGER PRIMARY KEY,
            tz TEXT DEFAULT 'Europe/Moscow',
            drops TEXT DEFAULT '[]'
        )
        """)
        c.execute("""
        CREATE TABLE IF NOT EXISTS servers (
            chat INTEGER,
            name TEXT,
            ip TEXT,
            port INTEGER,
            PRIMARY KEY(chat, name)
        )
        """)


def get_user(chat):
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO users(chat) VALUES(?)",
            (chat,)
        )
        return c.execute(
            "SELECT tz, drops FROM users WHERE chat=?",
            (chat,)
        ).fetchone()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    get_user(update.effective_chat.id)

    keyboard = [
        ["📊 Онлайн серверов", "🔔 Настроить дроп"],
        ["🖥 Мои серверы", "❓ Помощь"]
    ]

    await update.message.reply_text(
        "🖤 BLACK RUSSIA MONITOR\n\n"
        "Добро пожаловать!\n"
        "Выбери действие:",
        reply_markup=ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True
        )
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 Команды бота:\n\n"
        "/online — проверить онлайн\n"
        "/servers — мои серверы\n"
        "/addserver NAME IP PORT — добавить сервер\n"
        "/delserver NAME — удалить сервер\n"
        "/drop 12:00 16:00 20:00 — расписание дропа\n"
        "/timezone Europe/Moscow — часовой пояс"
    )


async def notify(context: ContextTypes.DEFAULT_TYPE):
    data = context.job.data
    await context.bot.send_message(
        chat_id=data["chat"],
        text=data["message"]
    )


def schedule_drops(app, chat, tz, drops):
    prefix = f"drop_{chat}_"

    for job in app.job_queue.jobs():
        if job.name and job.name.startswith(prefix):
            job.schedule_removal()

    zone = ZoneInfo(tz)

    for index, value in enumerate(drops):
        h, m = map(int, value.split(":"))
        target = datetime(2000, 1, 1, h, m)

        for minutes in (10, 5, 1, 0):
            moment = target - timedelta(minutes=minutes)

            message = (
                f"🎁 ДРОП BLACK RUSSIA!\n"
                f"До начала осталось {minutes} минут."
                if minutes else
                "🚀 ДРОП BLACK RUSSIA НАЧАЛСЯ!"
            )

            app.job_queue.run_daily(
                notify,
                time=time(
                    moment.hour,
                    moment.minute,
                    tzinfo=zone
                ),
                name=f"{prefix}{index}_{minutes}",
                data={
                    "chat": chat,
                    "message": message
                }
            )


async def drop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "Пример:\n/drop 12:00 16:00 20:00"
        )
        return

    try:
        for value in context.args:
            h, m = map(int, value.split(":"))
            if not (0 <= h < 24 and 0 <= m < 60):
                raise ValueError()
    except ValueError:
        await update.message.reply_text("❌ Неверный формат времени.")
        return

    tz, _ = get_user(chat)
    drops = context.args

    with connect() as c:
        c.execute(
            "UPDATE users SET drops=? WHERE chat=?",
            (json.dumps(drops), chat)
        )

    schedule_drops(context.application, chat, tz, drops)

    await update.message.reply_text(
        "✅ Расписание сохранено!\n\n" +
        "\n".join(drops)
    )


async def timezone_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "Пример: /timezone Europe/Moscow"
        )
        return

    tz = context.args[0]

    try:
        ZoneInfo(tz)
    except Exception:
        await update.message.reply_text("❌ Неверный часовой пояс.")
        return

    _, drops = get_user(chat)

    with connect() as c:
        c.execute(
            "UPDATE users SET tz=? WHERE chat=?",
            (tz, chat)
        )

    schedule_drops(
        context.application,
        chat,
        tz,
        json.loads(drops)
    )

    await update.message.reply_text("✅ Часовой пояс изменён!")


def samp_query(ip, port):
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(3)

        packet = (
            b"SAMP"
            + bytes(map(int, ip.split(".")))
            + struct.pack("<H", port)
            + b"i"
        )

        sock.sendto(packet, (ip, port))
        data, _ = sock.recvfrom(4096)
        sock.close()

        if len(data) < 6 or data[0:1] != b"i":
            return None

        players = struct.unpack_from("<H", data, 2)[0]
        maximum = struct.unpack_from("<H", data, 4)[0]

        return players, maximum

    except Exception:
        return None


async def online(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id

    with connect() as c:
        servers = c.execute(
            "SELECT name, ip, port FROM servers WHERE chat=?",
            (chat,)
        ).fetchall()

    if not servers:
        await update.message.reply_text(
            "Серверов пока нет.\n"
            "Добавь сервер командой:\n"
            "/addserver RED IP PORT"
        )
        return

    await update.message.reply_text("🔎 Проверяю серверы...")

    result = ["📊 BLACK RUSSIA ONLINE\n"]

    for name, ip, port in servers:
        data = await asyncio.to_thread(
            samp_query, ip, port
        )

        if data:
            result.append(
                f"🟢 {name}: {data[0]}/{data[1]}"
            )
        else:
            result.append(
                f"⚪ {name}: нет ответа"
            )

    await update.message.reply_text("\n".join(result))


async def addserver(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 3:
        await update.message.reply_text(
            "Пример:\n/addserver RED 127.0.0.1 7777"
        )
        return

    name, ip, port = context.args

    try:
        socket.inet_aton(ip)
        port = int(port)

        if not 1 <= port <= 65535:
            raise ValueError()

    except ValueError:
        await update.message.reply_text("❌ Неверный IP или порт.")
        return

    with connect() as c:
        c.execute(
            "INSERT OR REPLACE INTO servers VALUES(?,?,?,?)",
            (update.effective_chat.id, name.upper(), ip, port)
        )

    await update.message.reply_text(
        f"✅ Сервер {name.upper()} добавлен!"
    )


async def delserver(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "Пример: /delserver RED"
        )
        return

    with connect() as c:
        c.execute(
            "DELETE FROM servers WHERE chat=? AND name=?",
            (update.effective_chat.id, context.args[0].upper())
        )

    await update.message.reply_text("🗑 Сервер удалён.")


async def servers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with connect() as c:
        rows = c.execute(
            "SELECT name, ip, port FROM servers WHERE chat=?",
            (update.effective_chat.id,)
        ).fetchall()

    if not rows:
        await update.message.reply_text("Список серверов пуст.")
        return

    await update.message.reply_text(
        "\n".join(
            f"{name} — {ip}:{port}"
            for name, ip, port in rows
        )
    )


async def post_init(app):
    init_db()

    with connect() as c:
        users = c.execute(
            "SELECT chat, tz, drops FROM users"
        ).fetchall()

    for chat, tz, drops in users:
        try:
            schedule_drops(app, chat, tz, json.loads(drops))
        except Exception:
            pass


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    value = update.message.text

    if value == "📊 Онлайн серверов":
        await online(update, context)

    elif value == "🔔 Настроить дроп":
        await update.message.reply_text(
            "Установи время:\n"
            "/drop 12:00 16:00 20:00"
        )

    elif value == "🖥 Мои серверы":
        await servers(update, context)

    elif value == "❓ Помощь":
        await help_cmd(update, context)


def main():
    init_db()

    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("drop", drop))
    app.add_handler(CommandHandler("timezone", timezone_cmd))
    app.add_handler(CommandHandler("online", online))
    app.add_handler(CommandHandler("addserver", addserver))
    app.add_handler(CommandHandler("delserver", delserver))
    app.add_handler(CommandHandler("servers", servers))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            buttons
        )
    )

    app.run_polling()


if __name__ == "__main__":
    main()
