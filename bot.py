import json
import os
from pathlib import Path

import telebot
from dotenv import load_dotenv
from telebot import types

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
PRICE = int(os.getenv("PRICE", "120"))
DELIVERY_PRICE = int(os.getenv("DELIVERY_PRICE", "250"))
PICKUP_ADDRESS = os.getenv(
    "PICKUP_ADDRESS", "г. Дом Влада Белоусова, кв. там где живет Влад"
)
CARD_BANK = os.getenv("CARD_BANK", "Т-Банк")
CARD_NUMBER = os.getenv("CARD_NUMBER", "2200 1545 0932 0528")
CARD_PHONE = os.getenv("CARD_PHONE", "+7 983 388 17 63")
CARD_HOLDER = os.getenv("CARD_HOLDER", "Киселев Евгений Витальевич")
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "@belkraiz")
SUPPORT_PHONE = os.getenv("SUPPORT_PHONE", "+79095001382")
TELEGRAM_PROXY = os.getenv("TELEGRAM_PROXY", "").strip()

if not BOT_TOKEN:
    raise SystemExit("В .env нет BOT_TOKEN. Скопируйте .env.example в .env и вставьте токен.")

if TELEGRAM_PROXY:
    telebot.apihelper.proxy = {"http": TELEGRAM_PROXY, "https": TELEGRAM_PROXY}

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

DATA_PATH = Path(__file__).with_name("orders.json")

# user_id -> {"step": str, "order": dict}
sessions: dict[int, dict] = {}
orders: dict[str, dict] = {}
next_id = 1


def load_orders() -> None:
    global orders, next_id
    if not DATA_PATH.exists():
        return
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    orders = {str(k): v for k, v in raw.get("orders", {}).items()}
    next_id = int(raw.get("next_id", 1))


def save_orders() -> None:
    DATA_PATH.write_text(
        json.dumps({"next_id": next_id, "orders": orders}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def money(value: int) -> str:
    return f"{value} ₽"


def welcome_text() -> str:
    return (
        "🌷 <b>БОТ ТЮЛЬПАНОВ</b> 🌷\n\n"
        "💰 <b>Цены:</b>\n"
        f"• Тюльпаны — {PRICE} ₽/шт\n"
        f"• Доставка — {DELIVERY_PRICE} ₽\n\n"
        "🚀 Нажмите /order чтобы заказать\n\n"
        "💡 При оплате нажмите на номер карты/телефона в сообщении, "
        "чтобы скопировать\n\n"
        f"📞 Поддержка: {SUPPORT_USERNAME} или {SUPPORT_PHONE}"
    )


def help_text() -> str:
    return (
        "<b>Команды</b>\n"
        "/start — главное меню\n"
        "/order — сделать заказ\n"
        "/myorder — мой последний заказ\n"
        "/cancel — отменить текущий заказ\n"
        "/help — помощь\n\n"
        f"Поддержка: {SUPPORT_USERNAME} или {SUPPORT_PHONE}"
    )


def remove_kb() -> types.ReplyKeyboardRemove:
    return types.ReplyKeyboardRemove()


def color_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("💗 Розовый", callback_data="color:розовый"),
        types.InlineKeyboardButton("❤️ Красный", callback_data="color:красный"),
    )
    return kb


def delivery_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("🏪 Самовывоз", callback_data="recv:pickup"),
        types.InlineKeyboardButton("🚚 Доставка", callback_data="recv:delivery"),
    )
    return kb


def pay_kb(total: int) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton(f"💰 Я оплатил {money(total)}", callback_data="paid"),
        types.InlineKeyboardButton("🚫 Отменить заказ", callback_data="cancel_order"),
    )
    return kb


def phone_kb() -> types.ReplyKeyboardMarkup:
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    kb.add(types.KeyboardButton("📱 Отправить номер", request_contact=True))
    return kb


def location_kb() -> types.ReplyKeyboardMarkup:
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    kb.add(types.KeyboardButton("📍 Отправить геолокацию", request_location=True))
    return kb


def admin_kb(order_id: str) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("✅ Норм", callback_data=f"adm:ok:{order_id}"),
        types.InlineKeyboardButton("❌ Не норм", callback_data=f"adm:bad:{order_id}"),
    )
    return kb


def order_total(order: dict) -> int:
    extra = DELIVERY_PRICE if order.get("receive") == "delivery" else 0
    return int(order["qty"]) * PRICE + extra


def order_lines(order: dict, with_user: bool = False) -> str:
    total = order_total(order)
    flowers = int(order["qty"]) * PRICE
    if order.get("receive") == "pickup":
        where = f"Самовывоз: {PICKUP_ADDRESS}"
    else:
        where = (
            f"Доставка: {order.get('address', '—')}\n"
            f"Подъезд и квартира: {order.get('details', '—')}"
        )
        if order.get("lat") is not None:
            where += (
                f"\nГеолокация: {order['lat']}, {order['lon']}"
            )
    text = (
        f"🌷 Цвет: {order.get('color', '—')}\n"
        f"📦 Количество: {order.get('qty', '—')} шт = {money(flowers)}\n"
        f"💵 Итого: <b>{money(total)}</b>\n"
        f"📞 Телефон: {order.get('phone', '—')}\n"
        f"📍 {where}\n"
        f"📅 Дата: {order.get('date', '—')}"
    )
    if with_user:
        username = order.get("username")
        who = f"@{username}" if username else "без username"
        text += f"\n👤 {who} (id <code>{order.get('user_id')}</code>)"
    return text


def start_order(chat_id: int) -> None:
    sessions[chat_id] = {"step": "color", "order": {"user_id": chat_id}}
    bot.send_message(chat_id, "🌷 Выберите цвет:", reply_markup=color_kb())


def ask_qty(chat_id: int, color: str) -> None:
    session = sessions.setdefault(chat_id, {"step": "qty", "order": {}})
    session["order"]["color"] = color
    session["step"] = "qty"
    bot.send_message(
        chat_id,
        f"🌷 Цвет: <b>{color}</b>\n\nВведите количество (шт):",
    )


def ask_phone(chat_id: int, qty: int) -> None:
    session = sessions[chat_id]
    session["order"]["qty"] = qty
    session["step"] = "phone"
    bot.send_message(chat_id, f"✅ {qty} шт = {money(qty * PRICE)}")
    bot.send_message(chat_id, "Введите телефон:", reply_markup=phone_kb())


def ask_receive(chat_id: int, phone: str) -> None:
    session = sessions[chat_id]
    session["order"]["phone"] = phone
    session["step"] = "receive"
    bot.send_message(chat_id, "Как получите заказ?", reply_markup=remove_kb())
    bot.send_message(chat_id, "Выберите способ:", reply_markup=delivery_kb())


def ask_date(chat_id: int) -> None:
    sessions[chat_id]["step"] = "date"
    bot.send_message(
        chat_id,
        "Введите дату (например: 8 марта):",
        reply_markup=remove_kb(),
    )


def send_payment(chat_id: int) -> None:
    order = sessions[chat_id]["order"]
    sessions[chat_id]["step"] = "pay"
    total = order_total(order)
    text = (
        "🧾 <b>Оплата</b>\n\n"
        f"К оплате: <b>{money(total)}</b>\n\n"
        f"🏦 {CARD_BANK}\n"
        f"💳 <code>{CARD_NUMBER}</code>\n"
        f"📞 <code>{CARD_PHONE}</code>\n"
        f"👤 {CARD_HOLDER}\n\n"
        "💡 Нажмите на номер карты/телефона выше, чтобы скопировать\n\n"
        "После оплаты нажмите кнопку ниже 👇"
    )
    bot.send_message(chat_id, text, reply_markup=pay_kb(total))


def cancel_session(chat_id: int, notify: bool = True) -> None:
    sessions.pop(chat_id, None)
    if notify:
        bot.send_message(
            chat_id,
            "❌ Заказ отменён. Нажмите /order для нового заказа",
            reply_markup=remove_kb(),
        )


def user_link(user: telebot.types.User) -> None:
    return None


def store_user(chat_id: int, user: telebot.types.User | None) -> None:
    if not user or chat_id not in sessions:
        return
    sessions[chat_id]["order"]["user_id"] = user.id
    sessions[chat_id]["order"]["username"] = user.username or ""
    name = " ".join(part for part in (user.first_name, user.last_name) if part)
    sessions[chat_id]["order"]["name"] = name


def create_order(chat_id: int) -> str:
    global next_id
    order_id = str(next_id)
    next_id += 1
    order = dict(sessions[chat_id]["order"])
    order["status"] = "waiting"
    order["id"] = order_id
    orders[order_id] = order
    save_orders()
    sessions[chat_id]["step"] = "done"
    sessions[chat_id]["order_id"] = order_id
    return order_id


def last_order_for(user_id: int) -> dict | None:
    found = [o for o in orders.values() if o.get("user_id") == user_id]
    if not found:
        return None
    return max(found, key=lambda o: int(o["id"]))


def status_label(status: str) -> str:
    return {
        "waiting": "⏳ ждёт проверки",
        "ok": "✅ принят",
        "bad": "❌ отклонён",
    }.get(status, status)


@bot.message_handler(commands=["start"])
def cmd_start(message: telebot.types.Message) -> None:
    bot.send_message(message.chat.id, welcome_text())


@bot.message_handler(commands=["help"])
def cmd_help(message: telebot.types.Message) -> None:
    bot.send_message(message.chat.id, help_text())


@bot.message_handler(commands=["order"])
def cmd_order(message: telebot.types.Message) -> None:
    start_order(message.chat.id)


@bot.message_handler(commands=["cancel"])
def cmd_cancel(message: telebot.types.Message) -> None:
    if message.chat.id not in sessions:
        bot.send_message(message.chat.id, "Сейчас нет активного заказа. Нажмите /order")
        return
    cancel_session(message.chat.id)


@bot.message_handler(commands=["myorder"])
def cmd_myorder(message: telebot.types.Message) -> None:
    order = last_order_for(message.from_user.id)
    if not order:
        bot.send_message(message.chat.id, "Заказов пока нет. Нажмите /order")
        return
    bot.send_message(
        message.chat.id,
        f"<b>Заказ #{order['id']}</b> — {status_label(order.get('status', ''))}\n\n"
        + order_lines(order),
    )


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("color:"))
def on_color(call: telebot.types.CallbackQuery) -> None:
    chat_id = call.message.chat.id
    if sessions.get(chat_id, {}).get("step") != "color":
        bot.answer_callback_query(call.id, "Нажмите /order, чтобы начать заказ")
        return
    store_user(chat_id, call.from_user)
    color = call.data.split(":", 1)[1]
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
    except telebot.apihelper.ApiTelegramException:
        pass
    ask_qty(chat_id, color)


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("recv:"))
def on_receive(call: telebot.types.CallbackQuery) -> None:
    chat_id = call.message.chat.id
    if sessions.get(chat_id, {}).get("step") != "receive":
        bot.answer_callback_query(call.id, "Этот шаг уже пройден")
        return
    kind = call.data.split(":", 1)[1]
    sessions[chat_id]["order"]["receive"] = kind
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
    except telebot.apihelper.ApiTelegramException:
        pass
    if kind == "pickup":
        bot.send_message(chat_id, f"✅ Самовывоз: {PICKUP_ADDRESS}")
        ask_date(chat_id)
        return
    sessions[chat_id]["step"] = "address"
    bot.send_message(chat_id, "🚚 Доставка выбрана")
    bot.send_message(
        chat_id,
        "📍 Отправьте геолокацию или введите адрес вручную:",
        reply_markup=location_kb(),
    )


@bot.callback_query_handler(func=lambda c: c.data == "paid")
def on_paid(call: telebot.types.CallbackQuery) -> None:
    chat_id = call.message.chat.id
    if sessions.get(chat_id, {}).get("step") != "pay":
        bot.answer_callback_query(call.id, "Сначала оформите заказ через /order")
        return
    sessions[chat_id]["step"] = "receipt"
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
    except telebot.apihelper.ApiTelegramException:
        pass
    bot.send_message(chat_id, "📎 Отправьте фото чека:")


@bot.callback_query_handler(func=lambda c: c.data == "cancel_order")
def on_cancel_btn(call: telebot.types.CallbackQuery) -> None:
    bot.answer_callback_query(call.id, "Заказ отменён")
    try:
        bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id, reply_markup=None
        )
    except telebot.apihelper.ApiTelegramException:
        pass
    cancel_session(call.message.chat.id)


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("adm:"))
def on_admin(call: telebot.types.CallbackQuery) -> None:
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Только для админа")
        return
    _, decision, order_id = call.data.split(":", 2)
    order = orders.get(order_id)
    if not order:
        bot.answer_callback_query(call.id, "Заявка не найдена")
        return
    if order.get("status") != "waiting":
        bot.answer_callback_query(call.id, "Уже проверено")
        return
    order["status"] = "ok" if decision == "ok" else "bad"
    save_orders()
    bot.answer_callback_query(call.id, "Готово")
    mark = "✅ Норм" if decision == "ok" else "❌ Не норм"
    try:
        bot.edit_message_caption(
            caption=(call.message.caption or "") + f"\n\n<b>Решение: {mark}</b>",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            parse_mode="HTML",
        )
    except telebot.apihelper.ApiTelegramException:
        bot.send_message(call.message.chat.id, f"Заявка #{order_id}: {mark}")
    user_id = order.get("user_id")
    if not user_id:
        return
    if decision == "ok":
        bot.send_message(
            user_id,
            f"✅ Заказ #{order_id} подтверждён. Скоро свяжемся с вами.\n\n"
            + order_lines(order),
        )
    else:
        bot.send_message(
            user_id,
            f"❌ Заказ #{order_id} не прошёл проверку. "
            "Пришлите другой чек через /order или напишите в поддержку: "
            f"{SUPPORT_USERNAME}",
        )


@bot.message_handler(content_types=["contact"])
def on_contact(message: telebot.types.Message) -> None:
    chat_id = message.chat.id
    if sessions.get(chat_id, {}).get("step") != "phone":
        return
    phone = message.contact.phone_number
    if not phone.startswith("+"):
        phone = "+" + phone
    store_user(chat_id, message.from_user)
    ask_receive(chat_id, phone)


@bot.message_handler(content_types=["location"])
def on_location(message: telebot.types.Message) -> None:
    chat_id = message.chat.id
    if sessions.get(chat_id, {}).get("step") != "address":
        return
    loc = message.location
    order = sessions[chat_id]["order"]
    order["lat"] = loc.latitude
    order["lon"] = loc.longitude
    order["address"] = f"https://maps.google.com/?q={loc.latitude},{loc.longitude}"
    sessions[chat_id]["step"] = "details"
    bot.send_message(chat_id, "📍 Геолокация получена!", reply_markup=remove_kb())
    bot.send_message(chat_id, "Теперь введите подъезд и квартиру:")


@bot.message_handler(content_types=["photo"])
def on_photo(message: telebot.types.Message) -> None:
    handle_receipt(message, message.photo[-1].file_id)


@bot.message_handler(content_types=["document"])
def on_document(message: telebot.types.Message) -> None:
    doc = message.document
    if not doc or not (doc.mime_type or "").startswith("image/"):
        chat_id = message.chat.id
        if sessions.get(chat_id, {}).get("step") == "receipt":
            bot.send_message(chat_id, "Нужно именно фото чека. Пришлите картинку.")
        return
    handle_receipt(message, doc.file_id)


def handle_receipt(message: telebot.types.Message, file_id: str) -> None:
    chat_id = message.chat.id
    if sessions.get(chat_id, {}).get("step") != "receipt":
        return
    store_user(chat_id, message.from_user)
    order_id = create_order(chat_id)
    order = orders[order_id]
    order["file_id"] = file_id
    save_orders()
    bot.send_message(
        chat_id,
        f"📨 Заявка #{order_id} отправлена. Админ проверит чек и напишет результат.",
    )
    if not ADMIN_ID:
        bot.send_message(chat_id, "Админ не указан в .env (ADMIN_ID), заявка сохранена локально.")
        return
    caption = f"🆕 <b>Заявка #{order_id}</b>\n\n" + order_lines(order, with_user=True)
    bot.send_photo(
        ADMIN_ID,
        file_id,
        caption=caption,
        reply_markup=admin_kb(order_id),
    )


@bot.message_handler(content_types=["text"])
def on_text(message: telebot.types.Message) -> None:
    chat_id = message.chat.id
    text = (message.text or "").strip()
    session = sessions.get(chat_id)
    if not session:
        bot.send_message(chat_id, "Нажмите /order, чтобы сделать заказ, или /help")
        return
    step = session["step"]
    store_user(chat_id, message.from_user)

    if step == "qty":
        if not text.isdigit() or int(text) < 1:
            bot.send_message(chat_id, "Введите количество числом, например: 50")
            return
        ask_phone(chat_id, int(text))
        return

    if step == "phone":
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) < 10:
            bot.send_message(chat_id, "Похоже, это не телефон. Пришлите номер или нажмите кнопку.")
            return
        phone = text if text.startswith("+") else "+" + digits
        ask_receive(chat_id, phone)
        return

    if step == "address":
        if len(text) < 5:
            bot.send_message(chat_id, "Напишите адрес подробнее или отправьте геолокацию.")
            return
        session["order"]["address"] = text
        session["step"] = "details"
        bot.send_message(chat_id, f"✅ Адрес: {text}", reply_markup=remove_kb())
        bot.send_message(chat_id, "Теперь введите подъезд и квартиру:")
        return

    if step == "details":
        if len(text) < 1:
            bot.send_message(chat_id, "Напишите подъезд и квартиру, например: Подъезд 4, кв 666")
            return
        session["order"]["details"] = text
        ask_date(chat_id)
        return

    if step == "date":
        if len(text) < 3:
            bot.send_message(chat_id, "Напишите дату, например: 8 марта")
            return
        session["order"]["date"] = text
        send_payment(chat_id)
        return

    if step == "receipt":
        bot.send_message(chat_id, "📎 Отправьте фото чека картинкой, не текстом.")
        return

    if step == "pay":
        bot.send_message(chat_id, "Нажмите «Я оплатил» под сообщением с реквизитами или /cancel")
        return

    if step == "color":
        bot.send_message(chat_id, "Выберите цвет кнопкой выше.")
        return

    if step == "receive":
        bot.send_message(chat_id, "Выберите самовывоз или доставку кнопкой выше.")
        return

    bot.send_message(chat_id, "Нажмите /order, чтобы сделать заказ.")


def main() -> None:
    load_orders()
    bot.set_my_commands(
        [
            types.BotCommand("start", "Главное меню"),
            types.BotCommand("order", "Сделать заказ"),
            types.BotCommand("myorder", "Мой последний заказ"),
            types.BotCommand("cancel", "Отменить заказ"),
            types.BotCommand("help", "Помощь"),
        ]
    )
    print("Бот запущен")
    bot.infinity_polling(skip_pending=True)


if __name__ == "__main__":
    main()
