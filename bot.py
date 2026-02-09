
import os
import asyncio
import logging
from datetime import timedelta

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from asgiref.sync import sync_to_async
from django.utils import timezone
from django.db.models import Sum

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import ReplyKeyboardBuilder  # компактная клавиатура[web:21][web:25]

from finance.models import Transaction, UserProfile, Category

from dotenv import load_dotenv

load_dotenv()  # Загружаем переменные из .env

# ТВОЙ РАБОТАЮЩИЙ ТОКЕН
API_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN_HERE"  # Получи токен у @BotFather


logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()


class AddTransaction(StatesGroup):
    waiting_for_type = State()
    waiting_for_amount = State()
    waiting_for_category = State()


@sync_to_async
def get_profile(chat_id):
    return UserProfile.objects.select_related("user").filter(telegram_id=chat_id).first()


@sync_to_async
def get_report(user):
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)

    qs = Transaction.objects.filter(user=user, date__range=[week_ago, today])

    if not qs.exists():
        return "За последнюю неделю у тебя пока не было операций. Начни с добавления через сайт 💸"

    income = qs.filter(type="income").aggregate(total=Sum("amount"))["total"] or 0
    expense = qs.filter(type="expense").aggregate(total=Sum("amount"))["total"] or 0
    balance = income - expense

    return (
        "Недельный отчёт FinControl 📊\n\n"
        f"Период: {week_ago.strftime('%d.%m.%Y')} — {today.strftime('%d.%m.%Y')}\n\n"
        f"Доходы: {income:.0f} ₽\n"
        f"Расходы: {expense:.0f} ₽\n"
        f"Баланс: {balance:.0f} ₽\n"
    )


@sync_to_async
def get_categories(user, trans_type):
    return list(
        Category.objects.filter(owner=user, type=trans_type).values_list("name", flat=True)
    )


@sync_to_async
def create_transaction(user, trans_type, amount, category_name):
    category = Category.objects.filter(
        owner=user, name=category_name, type=trans_type
    ).first()
    if not category:
        category = Category.objects.create(
            owner=user, name=category_name, type=trans_type
        )

    Transaction.objects.create(
        user=user,
        type=trans_type,
        amount=amount,
        category=category,
        date=timezone.now().date(),
    )


@dp.message(CommandStart())
async def cmd_start(message: Message):
    profile = await get_profile(message.chat.id)

    if not profile:
        await message.answer(
            "Привет! Это бот FinControl 💰\n\n"
            f"Твой Telegram ID: <code>{message.chat.id}</code>\n\n"
            "Привяжи его на сайте в настройках профиля, потом пиши /report"
        )
    else:
        await message.answer(
            "Привет! Это FinControl бот 💰\n\n"
            "Основные команды:\n"
            "/add — добавить операцию\n"
            "/report — недельный отчёт\n\n"
            "Остальные команды сейчас отключены для упрощения."
        )


@dp.message(Command("report"))
async def cmd_report(message: Message):
    profile = await get_profile(message.chat.id)

    if not profile:
        await message.answer("Сначала привяжи Telegram на сайте. Пиши /start")
        return

    text = await get_report(profile.user)

    # Три маленькие кнопки, которые просто подставляют команды[web:19][web:21]
    builder = ReplyKeyboardBuilder()
    builder.button(text="/report")          # за неделю
    builder.button(text="/add")             # добавить операцию
    builder.button(text="/start")           # помощь
    builder.adjust(3)
    keyboard = builder.as_markup(resize_keyboard=True)

    await message.answer(text, reply_markup=keyboard)


@dp.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    profile = await get_profile(message.chat.id)

    if not profile:
        await message.answer("Сначала привяжи Telegram на сайте. Пиши /start")
        return

    await state.update_data(user=profile.user)

    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💰 Доход"), KeyboardButton(text="💸 Расход")],
            [KeyboardButton(text="❌ Отмена")],
        ],
        resize_keyboard=True,
    )

    await message.answer("Выбери тип операции:", reply_markup=keyboard)
    await state.set_state(AddTransaction.waiting_for_type)


@dp.message(AddTransaction.waiting_for_type, F.text.in_(["💰 Доход", "💸 Расход"]))
async def process_type(message: Message, state: FSMContext):
    trans_type = "income" if message.text == "💰 Доход" else "expense"
    await state.update_data(trans_type=trans_type)

    await message.answer(
        "Введи сумму (только число):", reply_markup=ReplyKeyboardRemove()
    )
    await state.set_state(AddTransaction.waiting_for_amount)


@dp.message(AddTransaction.waiting_for_amount)
async def process_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(",", "."))
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0. Попробуй ещё раз:")
            return
    except ValueError:
        await message.answer("❌ Это не число. Введи сумму (например: 1000):")
        return

    await state.update_data(amount=amount)

    data = await state.get_data()
    user = data["user"]
    trans_type = data["trans_type"]

    categories = await get_categories(user, trans_type)

    if categories:
        keyboard = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=cat)] for cat in categories[:10]]
            + [[KeyboardButton(text="❌ Отмена")]],
            resize_keyboard=True,
        )
        await message.answer("Выбери категорию или напиши свою:", reply_markup=keyboard)
    else:
        await message.answer(
            "Напиши название категории:", reply_markup=ReplyKeyboardRemove()
        )

    await state.set_state(AddTransaction.waiting_for_category)


@dp.message(AddTransaction.waiting_for_category)
async def process_category(message: Message, state: FSMContext):
    category_name = message.text.strip()

    if not category_name or category_name == "❌ Отмена":
        await state.clear()
        await message.answer(
            "❌ Добавление операции отменено", reply_markup=ReplyKeyboardRemove()
        )
        return

    data = await state.get_data()
    user = data["user"]
    trans_type = data["trans_type"]
    amount = data["amount"]

    await create_transaction(user, trans_type, amount, category_name)

    type_text = "Доход" if trans_type == "income" else "Расход"
    await message.answer(
        f"✅ {type_text} добавлен!\n\n"
        f"💰 Сумма: {amount:.0f} ₽\n"
        f"📁 Категория: {category_name}",
        reply_markup=ReplyKeyboardRemove(),
    )

    await state.clear()


@dp.message(StateFilter(AddTransaction), F.text == "❌ Отмена")
async def cancel_add(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "❌ Добавление операции отменено", reply_markup=ReplyKeyboardRemove()
    )


async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
