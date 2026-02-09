from decimal import Decimal, InvalidOperation

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext

from bot_settings import logger
from services.db import get_user_for_bot, get_categories_for_type, create_transaction

router = Router()


class AddTransactionStates(StatesGroup):
    amount = State()
    type = State()
    category = State()
    description = State()


@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    logger.info("HANDLE /add from %s (%s)", message.from_user.id, message.from_user.username)
    user = await get_user_for_bot(message.from_user.username)
    if not user:
        await message.answer("Ошибка: пользователь Albert не найден в системе.")
        return

    await state.update_data(user_id=user.id)
    await state.set_state(AddTransactionStates.amount)
    await message.answer("Введи сумму операции, например: 150.00")


@router.message(AddTransactionStates.amount)
async def process_amount(message: Message, state: FSMContext):
    logger.info("FSM amount from %s: %r", message.from_user.id, message.text)
    text = message.text.replace(",", ".").strip()
    try:
        amount = Decimal(text)
        if amount <= 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        await message.answer("Некорректная сумма. Введи положительное число, например: 150.00")
        return

    await state.update_data(amount=str(amount))
    await state.set_state(AddTransactionStates.type)
    await message.answer("Укажи тип операции: отправь слово 'доход' или 'расход'.")


@router.message(AddTransactionStates.type)
async def process_type(message: Message, state: FSMContext):
    logger.info("FSM type from %s: %r", message.from_user.id, message.text)
    text = message.text.lower().strip()

    from finance.models import Transaction  # локальный импорт, чтобы не плодить циклы

    if text == "доход":
        tx_type = Transaction.INCOME
    elif text == "расход":
        tx_type = Transaction.EXPENSE
    else:
        await message.answer("Не понял тип. Напиши 'доход' или 'расход'.")
        return

    await state.update_data(tx_type=tx_type)

    categories = await get_categories_for_type(tx_type)
    if not categories:
        await message.answer("Для этого типа пока нет категорий. Добавь их в админке Django.")
        await state.clear()
        return

    text_lines = ["Выбери категорию, отправив её номер:"]
    for idx, cat in enumerate(categories, start=1):
        text_lines.append(f"{idx}. {cat.name}")
    await state.update_data(category_ids=[c.id for c in categories])

    await state.set_state(AddTransactionStates.category)
    await message.answer("\n".join(text_lines))


@router.message(AddTransactionStates.category)
async def process_category(message: Message, state: FSMContext):
    logger.info("FSM category from %s: %r", message.from_user.id, message.text)
    data = await state.get_data()
    category_ids = data.get("category_ids", [])

    try:
        idx = int(message.text.strip())
    except ValueError:
        await message.answer("Отправь номер категории, например: 1")
        return

    if idx < 1 or idx > len(category_ids):
        await message.answer("Неверный номер. Попробуй ещё раз.")
        return

    category_id = category_ids[idx - 1]
    await state.update_data(category_id=category_id)

    await state.set_state(AddTransactionStates.description)
    await message.answer("Введи краткое описание операции (или '-' если без описания).")


@router.message(AddTransactionStates.description)
async def process_description(message: Message, state: FSMContext):
    logger.info("FSM description from %s: %r", message.from_user.id, message.text)
    description = message.text.strip()
    if description == "-":
        description = ""

    data = await state.get_data()

    user_id = data["user_id"]
    amount = Decimal(data["amount"])
    tx_type = data["tx_type"]
    category_id = data["category_id"]

    from django.contrib.auth import get_user_model
    User = get_user_model()

    from asgiref.sync import sync_to_async
    user = await sync_to_async(User.objects.get)(id=user_id)

    await create_transaction(user, amount, tx_type, category_id, description)

    await message.answer(
        f"Записал операцию:\n"
        f"Сумма: {amount} ₽\n"
        f"Тип: {'Доход' if tx_type == 'income' else 'Расход'}\n"
        f"Описание: {description or '—'}"
    )

    await state.clear()
