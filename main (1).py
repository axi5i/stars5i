import asyncio
import logging
import os
import random
from datetime import datetime, timedelta
from dotenv import load_dotenv
from background import keep_alive
from database import (
    init_db, get_user_balance, add_user, update_balance, user_exists,
    add_referral, is_referral_awarded, mark_referral_awarded, get_referral_inviter, get_all_users,
    add_gift_request, add_star_input_request,
    get_top_users, get_user_rank, get_user_info,
    add_required_sub, remove_required_sub, get_active_required_subs,
    add_admin_task, remove_admin_task, get_active_admin_tasks,
    get_or_create_task, mark_task_completed, is_task_completed_today
)
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (Message, ReplyKeyboardMarkup, KeyboardButton,
                           ReplyKeyboardRemove, InlineKeyboardMarkup,
                           InlineKeyboardButton, CallbackQuery)
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

# Загрузить переменные из .env файла
load_dotenv()

# ============ НАСТРОЙКИ ============
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is not set")
ADMIN_ID = 5313369438
BOT_USERNAME = "zvezda5i_bot"
# Приватный канал для логирования
LOG_CHANNEL_ID = -1003667021274
# ====================================

# Инициализация базы данных
init_db()

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# Состояния
class GiftExchange(StatesGroup):
    choosing_tier = State()
    choosing_gift = State()


class EnterStarsFlow(StatesGroup):
    amount = State()


class HelpFlow(StatesGroup):
    message = State()


class AdminBroadcast(StatesGroup):
    message = State()


class AdminSupportReply(StatesGroup):
    message = State()


class AdminAddSponsor(StatesGroup):
    channel_name = State()
    duration = State()


class AdminRemoveSponsor(StatesGroup):
    channel_name = State()


class AdminAddPermanentSponsor(StatesGroup):
    channel_name = State()


# Клавиатуры
def sub_inline_kb():
    keyboard = []
    # Кнопка подписки на канал
    keyboard.append([
        InlineKeyboardButton(
            text="📢 Подписаться на канал",
            url="https://t.me/NasheedI5")
    ])
    
    # Кнопка проверки внизу
    keyboard.append([
        InlineKeyboardButton(text="проверить подписку ✅",
                             callback_data="check_subscription")
    ])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def main_menu():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🎯 Ежедневное Задание")],
        [KeyboardButton(text="📢 Пригласить"), KeyboardButton(text="⭐ Ввести")],
        [KeyboardButton(text="🎁 Обменять подарок"), KeyboardButton(text="👤 Ваш профиль")],
        [KeyboardButton(text="⭐ Рейтинг"), KeyboardButton(text="🆘 Помощь")]
    ],
                               resize_keyboard=True)


def back_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🔙 Назад в меню")]],
        resize_keyboard=True)


async def log_to_channel(text: str):
    """Логировать событие в приватный канал"""
    try:
        await bot.send_message(LOG_CHANNEL_ID, text, parse_mode="Markdown")
    except Exception as e:
        print(f"Ошибка логирования: {e}")


async def check_all_subs(user_id: int):
    """Проверка подписки на обязательные каналы"""
    required = get_active_required_subs()
    if not required:
        return True
    
    for channel_name in required:
        try:
            member = await bot.get_chat_member(channel_name, user_id)
            if member.status not in ["member", "administrator", "creator"]:
                return False
        except Exception:
            return False
    return True


# ===== START =====
@dp.message(Command("start"))
async def start_cmd(message: Message):
    args = message.text.split()
    uid = message.from_user.id
    full_name = message.from_user.full_name or "Пользователь"

    # Логируем вход
    await log_to_channel(f"👤 **Пользователь заходит:** [{full_name}](tg://user?id={uid})")

    # Обработка реферальной ссылки
    if len(args) > 1:
        try:
            inviter_id = int(args[1])
            if inviter_id != uid and not user_exists(uid):
                add_referral(uid, inviter_id)
        except ValueError:
            pass

    is_subscribed = await check_all_subs(uid)
    if is_subscribed:
        if not user_exists(uid):
            add_user(uid, full_name, 3)
            # Если пришел по рефералке и подписался
            inviter_id = get_referral_inviter(uid)
            if inviter_id and not is_referral_awarded(uid):
                update_balance(inviter_id, 1.5)
                mark_referral_awarded(uid)
                try:
                    inviter_name = get_user_info(inviter_id)[1] if get_user_info(inviter_id) else "Пользователь"
                    await bot.send_message(
                        inviter_id,
                        f"🎉 Вам начислено 1.5 ⭐ за приглашение нового Реферала!\n[{full_name}](tg://user?id={uid})",
                        parse_mode="Markdown")
                    await log_to_channel(
                        f"🎉 **Новый реферал!**\n"
                        f"Пригласил: [{inviter_name}](tg://user?id={inviter_id})\n"
                        f"Новый пользователь: [{full_name}](tg://user?id={uid})\n"
                        f"Начислено: 1.5 ⭐"
                    )
                except:
                    pass

        await message.answer(
            "Ассаламу алейкум 🤍\n\n"
            "Это бот «Халявная Звезда ⭐️»\n\n"
            "🔹 Получай звёзды за приглашения\n"
            "🔹 Обменивай звёзды на подарки 🎁\n"
            "🔹 Ежедневная Задания!\n\n"
            "✅ Подписка проверена! Добро пожаловать!",
            reply_markup=main_menu())
    else:
        # Если не подписан, показываем кнопки обязательных подписок
        required = get_active_required_subs()
        keyboard = []
        for channel_name in required:
            keyboard.append([InlineKeyboardButton(text=f"📢 Подписаться {channel_name}", url=f"https://t.me/{channel_name.replace('@', '')}")])
        
        keyboard.append([InlineKeyboardButton(text="проверить подписку ✅", callback_data="check_subscription")])
        markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
        
        await message.answer(
            "⚠️ Вы ещё не подписались на всех спонсоров.\n"
            "✅ Подпишитесь и нажмите «Проверить подписку» снова.",
            reply_markup=markup)


@dp.callback_query(F.data == "check_subscription")
async def process_check_sub(callback: CallbackQuery):
    uid = callback.from_user.id
    full_name = callback.from_user.full_name or "Пользователь"

    is_subscribed = await check_all_subs(uid)
    if not is_subscribed:
        await callback.answer("⚠️ Вы ещё не подписались на всех спонсоров.", show_alert=True)
        return

    if not user_exists(uid):
        add_user(uid, full_name, 3)
        inviter_id = get_referral_inviter(uid)
        if inviter_id and not is_referral_awarded(uid):
            update_balance(inviter_id, 1.5)
            mark_referral_awarded(uid)
            try:
                inviter_name = get_user_info(inviter_id)[1] if get_user_info(inviter_id) else "Пользователь"
                await bot.send_message(
                    inviter_id,
                    f"🎉 Вам начислено 1.5 ⭐ за приглашение нового Реферала!\n[{full_name}](tg://user?id={uid})",
                    parse_mode="Markdown")
                await log_to_channel(
                    f"🎉 **Новый реферал (через проверку)!**\n"
                    f"Пригласил: [{inviter_name}](tg://user?id={inviter_id})\n"
                    f"Новый пользователь: [{full_name}](tg://user?id={uid})\n"
                    f"Начислено: 1.5 ⭐"
                )
            except:
                pass
    
    await callback.message.delete()
    await bot.send_message(uid, "⭐ Все подписки пройдены!  \n🎯 Доступ к боту активирован.  \n▶️ Нажмите кнопки ниже, чтобы начать использовать функции.",
                           reply_markup=main_menu())
    await callback.answer()


# ===== ОБРАБОТКА ЛИШНЕГО ТЕКСТА =====
@dp.message(F.text, ~F.text.in_([
    "🎯 Ежедневное Задание", "📢 Пригласить", "⭐ Ввести", 
    "🎁 Обменять подарок", "👤 Ваш профиль", "⭐ Рейтинг", 
    "🆘 Помощь", "🔙 Назад в меню", "15 ⭐", "25 ⭐", "50 ⭐", "100 ⭐"
]))
async def unknown_message(message: Message, state: FSMContext):
    # Проверяем, не находимся ли мы в состоянии ввода данных
    current_state = await state.get_state()
    if current_state is not None:
        return

    # Логируем что пишет пользователь
    await log_to_channel(f"✉️ **Сообщение от** [{message.from_user.full_name}](tg://user?id={message.from_user.id}):\n{message.text}")

    await message.answer(
        "⚠️ Неверный ввод\n\n"
        "Бот не обрабатывает произвольный текст.\n"
        "Используйте кнопки ниже ⬇️",
        reply_markup=main_menu())


# ===== ПРОФИЛЬ =====
@dp.message(F.text == "👤 Ваш профиль")
async def profile(message: Message):
    uid = message.from_user.id
    balance = get_user_balance(uid)
    rank = get_user_rank(uid)
    await message.answer(f"👤 Ваш профиль\n\n"
                         f"⭐️ Звёзд: {balance}\n"
                         f"🏆 Ранг: #{rank}",
                         reply_markup=main_menu())
    
    await log_to_channel(f"👤 **Просмотр профиля:** [{message.from_user.full_name}](tg://user?id={uid})")


# ===== РЕЙТИНГ =====
@dp.message(F.text == "⭐ Рейтинг")
async def rating(message: Message):
    uid = message.from_user.id
    
    top_users = get_top_users(10)
    
    if not top_users:
        await message.answer("❌ Рейтинг пуст", reply_markup=main_menu())
        return
    
    text = "🏆 *ТОП-10 АКТИВНЫХ ПОЛЬЗОВАТЕЛЕЙ* 🏆\n\n"
    for i, (user_id, name, balance) in enumerate(top_users, 1):
        text += f"{i}. [{name}](tg://user?id={user_id}) — {balance} ⭐\n"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=main_menu())
    
    await log_to_channel(f"📊 **Просмотр рейтинга:** [{message.from_user.full_name}](tg://user?id={uid})")


# ===== ПРИГЛАСИТЬ =====
@dp.message(F.text == "📢 Пригласить")
async def invite(message: Message):
    uid = message.from_user.id
    
    ref_link = f"https://t.me/{BOT_USERNAME}?start={uid}"
    await message.answer(
        f"Ваша реферальная ссылка 🔗\n`{ref_link}`\n\n"
        "За каждого приглашённого друга вы получите 1.5 ⭐",
        parse_mode="Markdown",
        reply_markup=main_menu())
    
    await log_to_channel(f"🔗 **Просмотр реф. ссылки:** [{message.from_user.full_name}](tg://user?id={uid})")


# ===== ОБМЕН ПОДАРКОВ =====
GIFTS_DATA = {
    "15 ⭐": {
        "cost": 15,
        "items": ["💝", "🧸"]
    },
    "25 ⭐": {
        "cost": 25,
        "items": ["🌹", "🎁"]
    },
    "50 ⭐": {
        "cost": 50,
        "items": ["💐", "🎂", "🚀"]
    },
    "100 ⭐": {
        "cost": 100,
        "items": ["🏆", "💍", "💎"]
    }
}


@dp.message(F.text == "🎁 Обменять подарок")
async def start_exchange(message: Message, state: FSMContext):
    uid = message.from_user.id
    
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="15 ⭐"),
                   KeyboardButton(text="25 ⭐")],
                  [KeyboardButton(text="50 ⭐"),
                   KeyboardButton(text="100 ⭐")],
                  [KeyboardButton(text="🔙 Назад в меню")]],
        resize_keyboard=True)
    await message.answer("Выберите сумму звёзд для обмена:", reply_markup=kb)
    await state.set_state(GiftExchange.choosing_tier)


@dp.message(GiftExchange.choosing_tier)
async def choose_tier(message: Message, state: FSMContext):
    if message.text == "🔙 Назад в меню":
        await state.clear()
        await message.answer("Возвращаюсь...", reply_markup=main_menu())
        return

    if message.text not in GIFTS_DATA:
        await message.answer("❌ Выберите вариант из кнопок")
        return

    tier = GIFTS_DATA[message.text]
    uid = message.from_user.id
    balance = get_user_balance(uid)
    if balance < tier["cost"]:
        await message.answer("❌ Недостаточно ⭐ на балансе")
        return

    await state.update_data(cost=tier["cost"], tier_name=message.text)

    buttons = [[KeyboardButton(text=item)] for item in tier["items"]]
    buttons.append([KeyboardButton(text="🔙 Назад в меню")])

    kb = ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)
    await message.answer("Выберите подарок:", reply_markup=kb)
    await state.set_state(GiftExchange.choosing_gift)


@dp.message(GiftExchange.choosing_gift)
async def finalize_exchange(message: Message, state: FSMContext):
    if message.text == "🔙 Назад в меню":
        await state.clear()
        await message.answer("Возвращаюсь...", reply_markup=main_menu())
        return

    data = await state.get_data()
    cost = data['cost']
    gift_name = message.text
    uid = message.from_user.id

    update_balance(uid, -cost)
    add_gift_request(uid, gift_name, cost)

    await message.answer(
        f"✅ Ваша заявка отправлена админу на обмен подарка {gift_name}.\n"
        f"⏳ В течение 12ч вам отправим {gift_name}",
        reply_markup=main_menu())

    # Кнопка для админа
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Отправил ✅",
                             callback_data=f"gift_{uid}_{gift_name}")
    ]])

    try:
        await bot.send_message(ADMIN_ID, f"🎁 *Новая заявка на подарок!*\n"
                               f"Пользователь: [ссылка](tg://user?id={uid})\n"
                               f"Выбрал: {gift_name} (за {cost} ⭐)",
                               parse_mode="Markdown",
                               reply_markup=admin_kb)
    except Exception:
        pass

    await state.clear()


# ===== ЗАДАНИЕ ДНЯ =====
@dp.message(F.text == "🎯 Ежедневное Задание")
async def daily_task(message: Message):
    uid = message.from_user.id
    
    tasks = get_active_admin_tasks()
    
    if not tasks:
        await message.answer("❌ На данный момент заданий нет", reply_markup=main_menu())
        return
    
    # Берём первое активное задание
    task_db_id, channel_name = tasks[0]
    # Используем существующую логику FSM/DB для отслеживания выполнения
    # Для простоты привяжем к channel_name
    task_id = get_or_create_task(task_db_id, channel_name)
    
    if is_task_completed_today(uid, task_id):
        await message.answer(
            "✅ Вы уже выполнили задание на сегодня!\n\n"
            "Приходите завтра для нового задания 🌙",
            reply_markup=main_menu())
        return
    
    task_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📢 Подписаться", url=f"https://t.me/{channel_name.replace('@', '')}")
    ], [
        InlineKeyboardButton(text="✅ Выполнил задание", callback_data=f"check_task_{task_id}_{task_db_id}_{channel_name}")
    ]])
    
    await message.answer(
        f"🎯 *Задание на сегодня:*\n\n"
        f"Подпишитесь на канал: *{channel_name}*\n\n"
        f"После подписки нажмите кнопку ниже ⬇️",
        parse_mode="Markdown",
        reply_markup=task_kb)


@dp.callback_query(F.data.startswith("check_task_"))
async def check_task_completion(callback: CallbackQuery):
    _, task_id, sponsor_id, sponsor_name = callback.data.split("_", 3)
    task_id = int(task_id)
    sponsor_id = int(sponsor_id)
    uid = callback.from_user.id
    
    # Проверяем подписку на канал спонсора
    try:
        member = await bot.get_chat_member(sponsor_name, uid)
        if member.status not in ["member", "administrator", "creator"]:
            await callback.answer("❌ Вы не подписаны на канал спонсора!", show_alert=True)
            return
    except Exception:
        await callback.answer("❌ Ошибка проверки подписки", show_alert=True)
        return
    
    # Генерируем награду
    reward = generate_reward()
    
    # Отмечаем задание как выполненное
    mark_task_completed(uid, task_id)
    update_balance(uid, reward)
    
    await callback.message.delete()
    await callback.message.answer(
        f"🎉 *Спасибо за выполнение задания!*\n\n"
        f"✅ Вы подписались на {sponsor_name}\n"
        f"⭐ Вам начислено: *{reward}* звёзд\n\n"
        f"Приходите завтра для нового задания!",
        parse_mode="Markdown",
        reply_markup=main_menu())
    
    await callback.answer("✅ Задание выполнено!")


def generate_reward():
    """Генерировать случайную награду за задание"""
    rand = random.random()
    
    if rand < 0.01:  # 1% - 1 звезда
        return 1.0
    elif rand < 0.15:  # 14% - от 0.80 до 0.99
        return round(random.uniform(0.80, 0.99), 2)
    else:  # 85% - от 0.10 до 0.80
        return round(random.uniform(0.10, 0.80), 2)


# ===== АДМИН ПАНЕЛЬ (РАССЫЛКА) =====
@dp.message(Command("broadcast"))
async def start_broadcast(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(
        "Введите текст рекламы/сообщения для всех пользователей:",
        reply_markup=back_kb())
    await state.set_state(AdminBroadcast.message)


@dp.message(AdminBroadcast.message)
async def process_broadcast(message: Message, state: FSMContext):
    if message.text == "🔙 Назад в меню":
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu())
        return

    count = 0
    all_users = get_all_users()
    for user_id in all_users:
        try:
            await bot.send_message(user_id, message.text)
            count += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass

    await message.answer(
        f"✅ Рассылка завершена! Получили: {count} пользователей.",
        reply_markup=main_menu())
    await state.clear()


# ===== АДМИН КОМАНДЫ ДЛЯ ПОДПИСОК И ЗАДАНИЙ =====

def parse_duration(duration_str: str):
    """Парсинг строки времени в часы"""
    if not duration_str:
        return None
    try:
        val = int(duration_str[:-1])
        unit = duration_str[-1].lower()
        if unit == 'h': return val
        if unit == 'd': return val * 24
        if unit == 'w': return val * 24 * 7
        return int(duration_str) # Если просто число, считаем часы
    except:
        return None

@dp.message(Command("podpiska"))
async def admin_podpiska(message: Message):
    if message.from_user.id != ADMIN_ID: return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("❌ Формат: `/podpiska @канал [время]`\nПример: `/podpiska @chan 24h` или `/podpiska @chan 1w`", parse_mode="Markdown")
        return
    
    channel = args[1]
    duration = args[2] if len(args) > 2 else None
    hours = parse_duration(duration)
    
    if add_required_sub(channel, hours):
        await message.answer(f"✅ Канал {channel} добавлен в обязательные подписки" + (f" на {duration}" if duration else " навсегда"))
        await log_to_channel(f"🛠 **Админ добавил подписку:** {channel} ({duration or 'навсегда'})")
    else:
        await message.answer("❌ Ошибка при добавлении")

@dp.message(Command("delpodpiska"))
async def admin_del_podpiska(message: Message):
    if message.from_user.id != ADMIN_ID: return
    args = message.text.split()
    if len(args) < 2: return
    remove_required_sub(args[1])
    await message.answer(f"✅ Канал {args[1]} удален из подписок")
    await log_to_channel(f"🛠 **Админ удалил подписку:** {args[1]}")

@dp.message(Command("zadani"))
async def admin_zadani(message: Message):
    if message.from_user.id != ADMIN_ID: return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("❌ Формат: `/zadani @канал [время]`\nПример: `/zadani @chan 24h`", parse_mode="Markdown")
        return
    
    channel = args[1]
    duration = args[2] if len(args) > 2 else None
    hours = parse_duration(duration)
    
    if add_admin_task(channel, hours):
        await message.answer(f"✅ Задание на канал {channel} добавлено" + (f" на {duration}" if duration else ""))
        await log_to_channel(f"🛠 **Админ добавил задание:** {channel} ({duration or 'навсегда'})")
    else:
        await message.answer("❌ Ошибка при добавлении")

@dp.message(Command("delzadani"))
async def admin_del_zadani(message: Message):
    if message.from_user.id != ADMIN_ID: return
    args = message.text.split()
    if len(args) < 2: return
    remove_admin_task(args[1])
    await message.answer(f"✅ Задание {args[1]} удалено")
    await log_to_channel(f"🛠 **Админ удалил задание:** {args[1]}")


# ===== ПОМОЩЬ =====
@dp.message(F.text == "🆘 Помощь")
async def help_cmd(message: Message, state: FSMContext):
    await message.answer("Напишите вашу проблему, мы скоро её решим:",
                         reply_markup=back_kb())
    await state.set_state(HelpFlow.message)


@dp.message(HelpFlow.message)
async def process_help(message: Message, state: FSMContext):
    if message.text == "🔙 Назад в меню":
        await state.clear()
        await message.answer("Возвращаюсь...", reply_markup=main_menu())
        return

    uid = message.from_user.id

    # Уведомление админу
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Ответить 💬", callback_data=f"reply_{uid}")
    ]])

    try:
        await bot.send_message(ADMIN_ID, f"🆘 *Новое обращение в поддержку!*\n"
                               f"От: [ссылка](tg://user?id={uid})\n"
                               f"Сообщение: {message.text}",
                               parse_mode="Markdown",
                               reply_markup=admin_kb)
    except Exception:
        pass

    await message.answer(
        "✅ Ваше сообщение отправлено администратору. Ожидайте ответа.",
        reply_markup=main_menu())
    await state.clear()


# ===== ВВЕСТИ ЗВЁЗДЫ =====
@dp.message(F.text == "⭐ Ввести")
async def enter_stars(message: Message, state: FSMContext):
    uid = message.from_user.id
    balance = get_user_balance(uid)

    if balance < 50:
        await message.answer(
            f"❌ На вашем балансе недостаточно звёзд для ввода — минимальный ввод от 50⭐\n\n"
            f"Ваш баланс: {balance} ⭐",
            reply_markup=main_menu())
        return

    await message.answer(
        f"Ваш баланс: {balance} ⭐️\n"
        "Введите количество звезд для списания:",
        reply_markup=back_kb())
    await state.set_state(EnterStarsFlow.amount)


@dp.message(EnterStarsFlow.amount)
async def process_enter_amount(message: Message, state: FSMContext):
    if message.text == "🔙 Назад в меню":
        await state.clear()
        await message.answer("Возвращаюсь...", reply_markup=main_menu())
        return

    uid = message.from_user.id
    try:
        amount = float(message.text)
    except ValueError:
        await message.answer("❌ Пожалуйста, введите число!")
        return

    if amount < 50:
        await message.answer(
            "❌ Минимальный ввод от 50⭐. Попробуйте еще раз или нажмите Назад.")
        return

    balance = get_user_balance(uid)
    if amount > balance:
        await message.answer(
            f"❌ На вашем балансе недостаточно звёзд. Ваш баланс: {balance} ⭐")
        return

    update_balance(uid, -amount)
    add_star_input_request(uid, amount)

    await message.answer(
        f"✅ Ваша заявка отправлена админу на ввод {amount} ⭐.\n"
        f"⏳ В течение 24ч вам начислят {amount} ⭐.",
        reply_markup=main_menu())

    admin_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Оплатил ✅",
                             callback_data=f"pay_{uid}_{amount}")
    ]])

    try:
        await bot.send_message(ADMIN_ID, f"📥 *Новая заявка на ввод!*\n"
                               f"Пользователь: [ссылка](tg://user?id={uid})\n"
                               f"Сумма: {amount} ⭐",
                               parse_mode="Markdown",
                               reply_markup=admin_kb)
    except Exception:
        pass

    await state.clear()


# Обработка нажатий админом
@dp.callback_query(F.data.startswith("pay_"))
async def admin_pay_confirm(callback: CallbackQuery):
    _, uid, amount = callback.data.split("_")
    uid = int(uid)
    amount = float(amount)
    current_balance = get_user_balance(uid)
    try:
        await bot.send_message(
            uid, f"✅ Вы успешно ввели {amount} ⭐️\n"
            f"Остаток: {current_balance} ⭐️")
        await callback.answer("Пользователь уведомлен! ✅")
        await callback.message.edit_text(callback.message.text +
                                         "\n\n✅ ОПЛАЧЕНО",
                                         reply_markup=None)
    except Exception as e:
        await callback.answer(f"Ошибка уведомления: {e}", show_alert=True)


@dp.callback_query(F.data.startswith("gift_"))
async def admin_gift_sent_confirm(callback: CallbackQuery):
    _, uid, gift_name = callback.data.split("_")
    uid = int(uid)
    current_balance = get_user_balance(uid)
    try:
        await bot.send_message(
            uid, f"✅ Вы успешно обменяли ⭐ на {gift_name}\n"
            f"Остаток: {current_balance} ⭐️")
        await callback.answer("Пользователь уведомлен! ✅")
        await callback.message.edit_text(callback.message.text +
                                         "\n\n✅ ОТПРАВЛЕНО",
                                         reply_markup=None)
    except Exception as e:
        await callback.answer(f"Ошибка уведомления: {e}", show_alert=True)


# Обработка ответа админа на помощь
@dp.callback_query(F.data.startswith("reply_"))
async def admin_start_reply(callback: CallbackQuery, state: FSMContext):
    uid = int(callback.data.split("_")[1])
    await state.update_data(reply_to_uid=uid)
    await callback.message.answer(
        f"Введите ответ для пользователя [ID: {uid}]:", reply_markup=back_kb())
    await state.set_state(AdminSupportReply.message)
    await callback.answer()


@dp.message(AdminSupportReply.message)
async def process_admin_support_reply(message: Message, state: FSMContext):
    if message.text == "🔙 Назад в меню":
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu())
        return

    data = await state.get_data()
    user_id = data['reply_to_uid']

    try:
        await bot.send_message(
            user_id,
            f"✉️ *Ответ от администрации:*\n\n{message.text}",
            parse_mode="Markdown")
        await message.answer("✅ Ответ успешно отправлен пользователю!",
                             reply_markup=main_menu())
    except Exception as e:
        await message.answer(f"❌ Ошибка при отправке ответа: {e}",
                             reply_markup=main_menu())

    await state.clear()


# ===== ОБРАБОТКА СЛУЧАЙНОГО ТЕКСТА =====
@dp.message()
async def handle_invalid_input(message: Message):
    """Обработка всех остальных сообщений"""
    await message.answer(
        "⚠️ Неверный ввод\n\n"
        "Бот не обрабатывает произвольный текст.\n"
        "Используйте кнопки ниже ⬇️",
        reply_markup=main_menu())
    
    await log_to_channel(f"❌ **Неверный ввод:** [{message.from_user.full_name}](tg://user?id={message.from_user.id}) написал: `{message.text}`")


# ===== ЗАПУСК =====
async def main():
    print("🚀 BOT STARTED")
    keep_alive()  # Запускаем веб-сервер для "живучести"
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
