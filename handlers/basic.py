from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from bot_settings import logger
from services.db import get_user_for_bot, get_last_transactions
from services.formatting import format_transactions_list

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    logger.info("HANDLE /start from %s (%s)", message.from_user.id, message.from_user.username)
    await message.answer(
        "Привет, Bro! Я FinControl Assistant.\n"
        "/add — добавить операцию (сумма, тип, категория, описание).\n"
        "/list — последние операции.\n"
        "/today — операции за сегодня.\n"
        "/week — операции за последние 7 дней.\n"
        "/category <имя> — операции по категории за последние 7 дней (например: /category еда)."
    )


@router.message(Command("list"))
async def cmd_list(message: Message):
    logger.info("HANDLE /list from %s (%s)", message.from_user.id, message.from_user.username)

    user = await get_user_for_bot(message.from_user.username)
    if not user:
        await message.answer("Ошибка: пользователь Albert не найден в системе.")
        return

    txns = await get_last_transactions(user=user, limit=5)
    logger.info("HANDLE /list: найдено %d операций", len(txns))

    text = format_transactions_list("📊 Последние операции:", txns)
    await message.answer(text)


@router.message()
async def debug_echo(message: Message):
    logger.info("DEBUG MESSAGE: from=%s (%s), text=%r",
                message.from_user.id, message.from_user.username, message.text)
    await message.answer(f"DEBUG: ты отправил: {message.text!r}")
