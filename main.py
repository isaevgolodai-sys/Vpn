import asyncio
import sqlite3
import random
import string
from datetime import datetime, timedelta
from functools import wraps

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# ========== КОНФИГ ==========
BOT_TOKEN = "7987312881:AAG_VZSZt_9tcsiQ2vuHJ2DAEv048KUE-24"  # замените
ADMIN_ID = 8795141293
CHANNEL_USERNAME = "@solomka_vpn"
CHANNEL_LINK = "https://t.me/solomka_vpn"

# ========== БАЗА ДАННЫХ ==========
def init_db():
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        balance INTEGER DEFAULT 0,
        banned_until TEXT,
        ban_reason TEXT,
        created_at TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS trial_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT,
        content TEXT,
        usage_count INTEGER DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS payment_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount INTEGER,
        payment_id TEXT,
        photo_id TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS support_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT,
        status TEXT DEFAULT 'open',
        created_at TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )""")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('welcome_photo', '')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('welcome_text', 'Добро пожаловать!')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('card_number', '0000 0000 0000 0000')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('card_holder', 'Ivan Ivanov')")
    conn.commit()
    conn.close()

# ========== ДЕКОРАТОРЫ ==========
def check_channel_subscription(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        try:
            member = await context.bot.get_chat_member(CHANNEL_USERNAME, user_id)
            if member.status in ['member', 'administrator', 'creator']:
                return await func(update, context, *args, **kwargs)
        except:
            pass
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("📢 Подписаться", url=CHANNEL_LINK)]])
        await update.message.reply_text(
            f"❌ Для доступа подпишитесь на канал: {CHANNEL_LINK}",
            reply_markup=keyboard
        )
    return wrapper

def check_ban(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        conn = sqlite3.connect("vpn_bot.db")
        c = conn.cursor()
        c.execute("SELECT banned_until, ban_reason FROM users WHERE user_id = ?", (user_id,))
        row = c.fetchone()
        conn.close()
        if row and row[0]:
            ban_until = datetime.fromisoformat(row[0])
            if ban_until > datetime.now():
                keyboard = InlineKeyboardMarkup([[
                    InlineKeyboardButton("📩 Связаться с поддержкой", url="https://t.me/Solomka_lgs")
                ]])
                await update.message.reply_text(
                    f"🚫 Вы заблокированы до {ban_until.strftime('%d.%m.%Y %H:%M')}\nПричина: {row[1]}",
                    reply_markup=keyboard
                )
                return
        return await func(update, context, *args, **kwargs)
    return wrapper

# ========== МЕНЮ (клавиатура внизу) ==========
def get_main_keyboard():
    return ReplyKeyboardMarkup([
        [KeyboardButton("🎁 Тестовый период"), KeyboardButton("💰 Пополнить")],
        [KeyboardButton("👤 Профиль"), KeyboardButton("📞 Поддержка")]
    ], resize_keyboard=True)

def get_admin_keyboard():
    return ReplyKeyboardMarkup([
        [KeyboardButton("📊 Статистика"), KeyboardButton("👥 Все пользователи")],
        [KeyboardButton("➕ Добавить пробный ключ"), KeyboardButton("🗑 Удалить пробный ключ")],
        [KeyboardButton("🖼 Сменить приветствие"), KeyboardButton("💳 Сменить реквизиты")],
        [KeyboardButton("📝 Запросы на оплату"), KeyboardButton("🎫 Апелляции")]
    ], resize_keyboard=True)

# ========== ОСНОВНЫЕ ФУНКЦИИ ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username or user.first_name
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, username, created_at) VALUES (?, ?, ?)",
              (user_id, username, datetime.now().isoformat()))
    conn.commit()
    conn.close()

    context.user_data['waiting_payment_amount'] = False

    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key = 'welcome_photo'")
    photo_row = c.fetchone()
    c.execute("SELECT value FROM settings WHERE key = 'welcome_text'")
    text_row = c.fetchone()
    conn.close()

    welcome_text = text_row[0] if text_row else f"👋 Привет, {username}!\nЛучший VPN бот для обхода блокировок."
    keyboard = get_main_keyboard()

    if photo_row and photo_row[0]:
        await update.message.reply_photo(photo=photo_row[0], caption=welcome_text, reply_markup=keyboard)
    else:
        await update.message.reply_text(welcome_text, reply_markup=keyboard)

@check_channel_subscription
@check_ban
async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    balance = c.fetchone()[0]
    conn.close()
    await update.message.reply_text(f"👤 Ваш профиль:\n💰 Баланс: {balance} RUB", reply_markup=get_main_keyboard())

@check_channel_subscription
@check_ban
async def test_period(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = ReplyKeyboardMarkup([
        [KeyboardButton("🟢 Пробный прокси"), KeyboardButton("🔐 Пробный VPN ключ")],
        [KeyboardButton("🔙 Назад")]
    ], resize_keyboard=True)
    await update.message.reply_text("Выберите что выдать:", reply_markup=keyboard)

async def give_trial(update: Update, context: ContextTypes.DEFAULT_TYPE, trial_type):
    user_id = update.effective_user.id
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT id, content FROM trial_items WHERE type = ?", (trial_type,))
    items = c.fetchall()
    if not items:
        await update.message.reply_text("❌ Нет доступных пробных ключей. Обратитесь к админу.")
        return
    item_id, content = items[0]
    c.execute("UPDATE trial_items SET usage_count = usage_count + 1 WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    await update.message.reply_text(f"✅ Вот ваш {trial_type}:\n`{content}`\n\nИспользуйте по инструкции.", parse_mode="Markdown", reply_markup=get_main_keyboard())

@check_channel_subscription
@check_ban
async def handle_test_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == "🟢 Пробный прокси":
        await give_trial(update, context, "proxy")
    elif text == "🔐 Пробный VPN ключ":
        await give_trial(update, context, "vpn")
    elif text == "🔙 Назад":
        await start(update, context)

@check_channel_subscription
@check_ban
async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get('waiting_payment_amount'):
        return
    await update.message.reply_text("💸 Введите сумму пополнения (от 50 RUB):")
    context.user_data['waiting_payment_amount'] = True

async def process_payment_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('waiting_payment_amount'):
        return
    try:
        amount = int(update.message.text)
        if amount < 50:
            await update.message.reply_text("❌ Минимальная сумма 50 RUB")
            return
        payment_id = f"solomka_VPN_{random.randint(100000, 999999)}"
        context.user_data['payment_amount'] = amount
        context.user_data['payment_id'] = payment_id

        conn = sqlite3.connect("vpn_bot.db")
        c = conn.cursor()
        c.execute("SELECT value FROM settings WHERE key = 'card_number'")
        card = c.fetchone()[0]
        c.execute("SELECT value FROM settings WHERE key = 'card_holder'")
        holder = c.fetchone()[0]
        conn.close()

        await update.message.reply_text(
            f"💳 Переведите {amount} RUB на карту:\n`{card}`\nВладелец: {holder}\n\n"
            f"‼️ В чеке ОБЯЗАТЕЛЬНО укажите ваш ID:\n`{payment_id}`\n\n"
            f"После оплаты пришлите скриншот чека с этим ID.",
            parse_mode="Markdown"
        )
        context.user_data['waiting_payment_screenshot'] = True
        context.user_data['waiting_payment_amount'] = False
    except:
        await update.message.reply_text("❌ Введите число")

async def process_payment_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('waiting_payment_screenshot'):
        return
    if not update.message.photo:
        await update.message.reply_text("❌ Пожалуйста, пришлите фото чека")
        return
    photo = update.message.photo[-1]
    amount = context.user_data.get('payment_amount')
    payment_id = context.user_data.get('payment_id')
    user_id = update.effective_user.id

    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("INSERT INTO payment_requests (user_id, amount, payment_id, photo_id, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
              (user_id, amount, payment_id, photo.file_id, 'pending', datetime.now().isoformat()))
    conn.commit()
    conn.close()

    await update.message.reply_text("✅ Заявка отправлена. Обработка до 10 минут.", reply_markup=get_main_keyboard())
    context.user_data['waiting_payment_screenshot'] = False

    # уведомление админу
    admin_keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Принять", callback_data=f"approve_pay_{payment_id}"),
        InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_pay_{payment_id}")
    ]])
    await context.bot.send_photo(chat_id=ADMIN_ID, photo=photo.file_id, caption=f"💰 Новая оплата\nСумма: {amount} RUB\nID: {payment_id}\nПользователь: {user_id}", reply_markup=admin_keyboard)

@check_channel_subscription
@check_ban
async def support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("📩 Связаться с админом", url="https://t.me/Solomka_lgs")]])
    await update.message.reply_text("По любым вопросам пишите администратору:", reply_markup=keyboard)

# ========== АДМИН ФУНКЦИИ ==========
async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    total_users = c.fetchone()[0]
    c.execute("SELECT SUM(balance) FROM users")
    total_balance = c.fetchone()[0] or 0
    conn.close()
    await update.message.reply_text(f"📊 Статистика:\n👥 Всего юзеров: {total_users}\n💰 Общий баланс: {total_balance} RUB")

async def admin_all_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT user_id, username FROM users")
    users = c.fetchall()
    conn.close()
    if not users:
        await update.message.reply_text("Нет пользователей")
        return
    text = "👥 Все пользователи:\n" + "\n".join([f"{uid} — {uname or 'без юзернейма'}" for uid, uname in users])
    await update.message.reply_text(text)

async def admin_add_trial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    context.user_data['waiting_trial'] = {'type': None, 'content': None}
    keyboard = ReplyKeyboardMarkup([["🔸 Прокси", "🔹 VPN ключ"]], resize_keyboard=True)
    await update.message.reply_text("Выберите тип пробного периода:", reply_markup=keyboard)

async def admin_handle_trial_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or not context.user_data.get('waiting_trial'):
        return
    text = update.message.text
    if text == "🔸 Прокси":
        context.user_data['waiting_trial']['type'] = 'proxy'
        await update.message.reply_text("Введите прокси (ip:port:login:pass или любой текст)")
    elif text == "🔹 VPN ключ":
        context.user_data['waiting_trial']['type'] = 'vpn'
        await update.message.reply_text("Введите VPN ключ/ссылку/конфиг")

async def admin_save_trial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or not context.user_data.get('waiting_trial'):
        return
    trial_data = context.user_data['waiting_trial']
    if trial_data['type']:
        trial_type = trial_data['type']
        content = update.message.text
        conn = sqlite3.connect("vpn_bot.db")
        c = conn.cursor()
        c.execute("INSERT INTO trial_items (type, content) VALUES (?, ?)", (trial_type, content))
        conn.commit()
        conn.close()
        await update.message.reply_text("✅ Пробный ключ добавлен", reply_markup=get_admin_keyboard())
        context.user_data.pop('waiting_trial')

async def admin_delete_trial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT id, type, content, usage_count FROM trial_items")
    items = c.fetchall()
    conn.close()
    if not items:
        await update.message.reply_text("Нет пробных ключей")
        return
    text = "🗑 Пробные ключи:\n" + "\n".join([f"ID {i[0]} — {i[1]} | использован {i[3]} раз: {i[2][:50]}" for i in items])
    await update.message.reply_text(text + "\n\nВведите ID ключа для удаления")
    context.user_data['waiting_delete_trial_id'] = True

async def admin_process_delete_trial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID and context.user_data.get('waiting_delete_trial_id'):
        return
    try:
        item_id = int(update.message.text)
        conn = sqlite3.connect("vpn_bot.db")
        c = conn.cursor()
        c.execute("DELETE FROM trial_items WHERE id = ?", (item_id,))
        conn.commit()
        conn.close()
        await update.message.reply_text("✅ Удалено")
        context.user_data.pop('waiting_delete_trial_id')
    except:
        await update.message.reply_text("❌ Ошибка")

async def admin_change_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    await update.message.reply_text("Пришлите новое приветственное ФОТО с подписью (caption).")
    context.user_data['waiting_welcome'] = True

async def admin_save_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID and context.user_data.get('waiting_welcome'):
        return
    if update.message.photo:
        photo = update.message.photo[-1].file_id
        caption = update.message.caption or "Добро пожаловать!"
        conn = sqlite3.connect("vpn_bot.db")
        c = conn.cursor()
        c.execute("UPDATE settings SET value = ? WHERE key = 'welcome_photo'", (photo,))
        c.execute("UPDATE settings SET value = ? WHERE key = 'welcome_text'", (caption,))
        conn.commit()
        conn.close()
        await update.message.reply_text("✅ Приветствие обновлено")
        context.user_data.pop('waiting_welcome')
    else:
        await update.message.reply_text("❌ Пришлите фото")

async def admin_change_payment_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    await update.message.reply_text("Введите новую карту и владельца через запятую:\nНапример: 1234 5678 9012 3456, Иван Иванов")
    context.user_data['waiting_payment_details'] = True

async def admin_save_payment_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID and context.user_data.get('waiting_payment_details'):
        return
    parts = update.message.text.split(',')
    if len(parts) == 2:
        card = parts[0].strip()
        holder = parts[1].strip()
        conn = sqlite3.connect("vpn_bot.db")
        c = conn.cursor()
        c.execute("UPDATE settings SET value = ? WHERE key = 'card_number'", (card,))
        c.execute("UPDATE settings SET value = ? WHERE key = 'card_holder'", (holder,))
        conn.commit()
        conn.close()
        await update.message.reply_text("✅ Реквизиты обновлены")
        context.user_data.pop('waiting_payment_details')
    else:
        await update.message.reply_text("❌ Формат: карта, владелец")

async def admin_approve_payment(update: Update, context: ContextTypes.DEFAULT_TYPE, payment_id):
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT user_id, amount FROM payment_requests WHERE payment_id = ? AND status = 'pending'", (payment_id,))
    req = c.fetchone()
    if not req:
        await update.callback_query.answer("Заявка не найдена")
        return
    user_id, amount = req
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
    c.execute("UPDATE payment_requests SET status = 'approved' WHERE payment_id = ?", (payment_id,))
    conn.commit()
    conn.close()
    await context.bot.send_message(user_id, f"✅ Пополнение {amount} RUB подтверждено!")
    await update.callback_query.message.edit_caption("✅ Одобрено")

async def admin_reject_payment(update: Update, context: ContextTypes.DEFAULT_TYPE, payment_id):
    conn = sqlite3.connect("vpn_bot.db")
    c = conn.cursor()
    c.execute("SELECT user_id FROM payment_requests WHERE payment_id = ?", (payment_id,))
    req = c.fetchone()
    if req:
        user_id = req[0]
        c.execute("UPDATE payment_requests SET status = 'rejected' WHERE payment_id = ?", (payment_id,))
        await context.bot.send_message(user_id, "❌ Ваша заявка на оплату отклонена. Проверьте данные.")
    conn.commit()
    conn.close()
    await update.callback_query.message.edit_caption("❌ Отклонено")

# ========== ОБРАБОТЧИКИ КОМАНД ==========
async def handle_admin_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    text = update.message.text
    if text == "📊 Статистика":
        await admin_stats(update, context)
    elif text == "👥 Все пользователи":
        await admin_all_users(update, context)
    elif text == "➕ Добавить пробный ключ":
        await admin_add_trial(update, context)
    elif text == "🗑 Удалить пробный ключ":
        await admin_delete_trial(update, context)
    elif text == "🖼 Сменить приветствие":
        await admin_change_welcome(update, context)
    elif text == "💳 Сменить реквизиты":
        await admin_change_payment_details(update, context)

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data.startswith("approve_pay_"):
        await admin_approve_payment(update, context, data.replace("approve_pay_", ""))
    elif data.startswith("reject_pay_"):
        await admin_reject_payment(update, context, data.replace("reject_pay_", ""))

# ========== ЗАПУСК ==========
def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Regex("^👤 Профиль$"), profile))
    app.add_handler(MessageHandler(filters.Regex("^🎁 Тестовый период$"), test_period))
    app.add_handler(MessageHandler(filters.Regex("^💰 Пополнить$"), balance))
    app.add_handler(MessageHandler(filters.Regex("^📞 Поддержка$"), support))
    app.add_handler(MessageHandler(filters.Regex("^(🟢 Пробный прокси|🔐 Пробный VPN ключ|🔙 Назад)$"), handle_test_buttons))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, process_payment_amount))
    app.add_handler(MessageHandler(filters.PHOTO, process_payment_screenshot))

    app.add_handler(MessageHandler(filters.Regex("^(📊 Статистика|👥 Все пользователи|➕ Добавить пробный ключ|🗑 Удалить пробный ключ|🖼 Сменить приветствие|💳 Сменить реквизиты)$"), handle_admin_text))
    app.add_handler(MessageHandler(filters.TEXT & filters.User(ADMIN_ID), admin_handle_trial_type))
    app.add_handler(MessageHandler(filters.TEXT & filters.User(ADMIN_ID), admin_save_trial))
    app.add_handler(MessageHandler(filters.TEXT & filters.User(ADMIN_ID), admin_process_delete_trial))
    app.add_handler(MessageHandler(filters.TEXT & filters.User(ADMIN_ID), admin_save_welcome))
    app.add_handler(MessageHandler(filters.TEXT & filters.User(ADMIN_ID), admin_save_payment_details))

    app.add_handler(CallbackQueryHandler(handle_callback))

    print("Бот запущен")
    app.run_polling()

if __name__ == "__main__":
    main()