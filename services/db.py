from datetime import date, timedelta
from decimal import Decimal

from asgiref.sync import sync_to_async

from django.contrib.auth import get_user_model
from finance.models import Transaction, Category

User = get_user_model()


# ===== ПОЛЬЗОВАТЕЛЬ ДЛЯ БОТА =====

@sync_to_async
def get_user_for_bot(telegram_username: str | None):
    """
    MVP: работаем на одного пользователя по ТЗ.
    Берём Django-пользователя с username='Albert'.
    """
    return User.objects.filter(username="Albert").first()


# ===== КАТЕГОРИИ =====

@sync_to_async
def get_categories_for_type(tx_type: str):
    allowed_names = ["еда", "Транспорт", "развлечения"]
    return list(
        Category.objects.filter(
            type=tx_type,
            name__in=allowed_names,
        )
    )


# ===== ОПЕРАЦИИ (CREATE) =====

@sync_to_async
def create_transaction_sync(user, amount: Decimal, tx_type: str, category_id: int, description: str):
    category = Category.objects.get(id=category_id)
    return Transaction.objects.create(
        user=user,
        amount=amount,
        date=date.today(),
        type=tx_type,
        category=category,
        description=description,
    )


async def create_transaction(user, amount: Decimal, tx_type: str, category_id: int, description: str):
    await create_transaction_sync(user, amount, tx_type, category_id, description)


# ===== ОПЕРАЦИИ (READ) =====

@sync_to_async
def get_last_transactions_sync(user, limit: int = 5):
    qs = (
        Transaction.objects
        .filter(user=user)
        .select_related("category")
        .order_by("-date", "-id")[:limit]
    )
    return list(qs)


async def get_last_transactions(user, limit: int = 5):
    return await get_last_transactions_sync(user, limit)


@sync_to_async
def get_transactions_for_period_sync(user, start: date, end: date):
    qs = (
        Transaction.objects
        .filter(user=user, date__range=(start, end))
        .select_related("category")
        .order_by("-date", "-id")
    )
    return list(qs)


async def get_transactions_for_period(user, start: date, end: date):
    return await get_transactions_for_period_sync(user, start, end)


@sync_to_async
def get_transactions_by_category_for_period_sync(user, category_query: str, start: date, end: date):
    """
    Ищем операции по категории:
    - по имени категории в нижнем регистре (алиасы),
    - плюс фоллбэк по вхождению строки.
    """
    q = category_query.strip().lower()

    aliases = {
        "еда": "еда",
        "food": "еда",
        "транспорт": "Транспорт",
        "transport": "Транспорт",
        "развлечения": "развлечения",
        "fun": "развлечения",
    }
    target_name = aliases.get(q, None)

    qs = Transaction.objects.filter(user=user, date__range=(start, end)).select_related("category")

    if target_name:
        qs = qs.filter(category__name__iexact=target_name)
    else:
        qs = qs.extra(
            where=["LOWER(finance_category.name) LIKE %s"],
            params=[f"%{q}%"],
        )

    qs = qs.order_by("-date", "-id")
    return list(qs)


async def get_transactions_by_category_for_period(user, category_query: str, start: date, end: date):
    return await get_transactions_by_category_for_period_sync(user, category_query, start, end)
