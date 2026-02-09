from datetime import date, timedelta
from aiogram import Router
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, CommandObject
from aiogram.utils.keyboard import InlineKeyboardBuilder
import logging

from services.db import (
    get_user_for_bot,
    get_transactions_for_period,
    get_transactions_by_category_for_period,
)
from services.formatting import format_transactions_list

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("report"))
async def cmd_report(message: Message):
    logger.info("HANDLE /report from %s (%s)", message.from_user.id, message.from_user.username)

    user = await get_user_for_bot(message.from_user.username)
    if not user:
        await message.answer("Ошибка: пользователь не найден в системе.")
        return

    # Создаём кнопки
    builder = InlineKeyboardBuilder()
    builder.button(text="📆 Сегодня", callback_data="report_today")
    builder.button(text="📅 Неделя", callback_data="report_week")
    builder.button(text="➕ Добавить трату", callback_data="add_expense")
    builder.adjust(2, 1)  # 2 кнопки в первом ряду, 1 во втором

    await message.answer(
        "📊 <b>Отчёты FinControl</b>\n\n"
        "Выберите период для просмотра операций:",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )


# Обработчики кнопок
@router.callback_query(lambda c: c.data == "report_today")
async def callback_report_today(callback: CallbackQuery):
    await callback.answer()  # Убираем "часики" на кнопке

    user = await get_user_for_bot(callback.from_user.username)
    if not user:
        await callback.message.answer("Ошибка: пользователь не найден.")
        return

    today = date.today()
    txns = await get_transactions_for_period(user, start=today, end=today)
    text = format_transactions_list("📆 Операции за сегодня:", txns)
    await callback.message.answer(text)


@router.callback_query(lambda c: c.data == "report_week")
async def callback_report_week(callback: CallbackQuery):
    await callback.answer()

    user = await get_user_for_bot(callback.from_user.username)
    if not user:
        await callback.message.answer("Ошибка: пользователь не найден.")
        return

    end = date.today()
    start = end - timedelta(days=6)
    txns = await get_transactions_for_period(user, start=start, end=end)
    text = format_transactions_list("📅 Операции за последние 7 дней:", txns)
    await callback.message.answer(text)


@router.callback_query(lambda c: c.data == "add_expense")
async def callback_add_expense(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        "➕ Для добавления операции используйте команду:\n"
        "/add\n\n"
        "Или добавьте через веб-интерфейс."
    )


@router.message(Command("today"))
async def cmd_today(message: Message):
    logger.info("HANDLE /today from %s (%s)", message.from_user.id, message.from_user.username)

    user = await get_user_for_bot(message.from_user.username)
    if not user:
        await message.answer("Ошибка: пользователь не найден в системе.")
        return

    today = date.today()
    txns = await get_transactions_for_period(user, start=today, end=today)
    logger.info("HANDLE /today: найдено %d операций", len(txns))

    text = format_transactions_list("📆 Операции за сегодня:", txns)
    await message.answer(text)


@router.message(Command("week"))
async def cmd_week(message: Message):
    logger.info("HANDLE /week from %s (%s)", message.from_user.id, message.from_user.username)

    user = await get_user_for_bot(message.from_user.username)
    if not user:
        await message.answer("Ошибка: пользователь не найден в системе.")
        return

    end = date.today()
    start = end - timedelta(days=6)
    txns = await get_transactions_for_period(user, start=start, end=end)
    logger.info("HANDLE /week: найдено %d операций", len(txns))

    text = format_transactions_list("📅 Операции за последние 7 дней:", txns)
    await message.answer(text)


@router.message(Command("category"))
async def cmd_category(message: Message, command: CommandObject):
    logger.info("HANDLE /category from %s (%s), args=%r",
                message.from_user.id, message.from_user.username, command.args)

    user = await get_user_for_bot(message.from_user.username)
    if not user:
        await message.answer("Ошибка: пользователь не найден в системе.")
        return

    if not command.args:
        await message.answer("Укажи название категории, например: /category еда")
        return

    category_query = command.args.strip().lower()
    end = date.today()
    start = end - timedelta(days=6)

    txns = await get_transactions_by_category_for_period(user, category_query, start, end)
    logger.info("HANDLE /category %r: найдено %d операций", category_query, len(txns))

    title = f"📂 Операции по категории «{category_query}» за последние 7 дней:"
    text = format_transactions_list(title, txns)
    await message.answer(text)
