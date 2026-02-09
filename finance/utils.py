from datetime import timedelta
from django.utils import timezone
from django.db.models import Avg, Sum
from .models import Transaction, Anomaly, Advice, Category


def check_and_create_anomaly(transaction):
    """
    Проверяет транзакцию на аномальность и создаёт запись Anomaly если нужно.
    Аномалия = расход превышает средний по категории за 30 дней в 1.5+ раз.
    """
    if transaction.type != 'expense':
        return  # Проверяем только расходы

    # Считаем среднюю сумму по категории за последние 30 дней (исключая текущую транзакцию)
    thirty_days_ago = timezone.now().date() - timedelta(days=30)

    avg_data = Transaction.objects.filter(
        user=transaction.user,
        category=transaction.category,
        type='expense',
        date__gte=thirty_days_ago
    ).exclude(id=transaction.id).aggregate(Avg('amount'))

    avg_amount = avg_data['amount__avg']

    # Если нет истории трат по категории или сумма не превышает порог - всё ок
    if not avg_amount or transaction.amount <= avg_amount * 1.5:
        return

    # Создаём аномалию
    Anomaly.objects.create(
        user=transaction.user,
        category=transaction.category,
        amount=transaction.amount,
        date=transaction.date,
        description=f"⚠️ Необычная трата! Обычно в категории «{transaction.category.name}» вы тратите около {avg_amount:.0f} ₽, а сейчас потратили {transaction.amount:.0f} ₽ (превышение в {transaction.amount / avg_amount:.1f}x раз)."
    )


def generate_advice(user):
    """
    Генерирует персонализированные советы на основе анализа трат пользователя.
    Создаёт не более 1 совета в день.
    """
    today = timezone.now().date()

    # Проверяем, был ли уже совет сегодня
    if Advice.objects.filter(user=user, created_at__date=today).exists():
        return  # Не спамим советами

    # Анализируем траты за последние 7 и 14 дней
    week_ago = today - timedelta(days=7)
    two_weeks_ago = today - timedelta(days=14)

    # Расходы за последнюю неделю
    current_week_expenses = Transaction.objects.filter(
        user=user,
        type='expense',
        date__gte=week_ago,
        date__lte=today
    ).aggregate(total=Sum('amount'))['total'] or 0

    # Расходы за предыдущую неделю
    prev_week_expenses = Transaction.objects.filter(
        user=user,
        type='expense',
        date__gte=two_weeks_ago,
        date__lt=week_ago
    ).aggregate(total=Sum('amount'))['total'] or 0

    # Совет 1: Рост общих расходов
    if prev_week_expenses > 0 and current_week_expenses > prev_week_expenses * 1.3:
        growth = ((current_week_expenses - prev_week_expenses) / prev_week_expenses) * 100
        Advice.objects.create(
            user=user,
            text=f"📊 Расходы за последнюю неделю выросли на {growth:.0f}% по сравнению с предыдущей ({current_week_expenses:.0f} ₽ против {prev_week_expenses:.0f} ₽). Рекомендуем проверить крупные траты."
        )
        return

    # Совет 2: Анализ категорий с наибольшими тратами
    category_stats = Transaction.objects.filter(
        user=user,
        type='expense',
        date__gte=week_ago,
        date__lte=today
    ).values('category__name').annotate(total=Sum('amount')).order_by('-total')

    if category_stats.exists():
        top_category = category_stats[0]
        category_name = top_category['category__name']
        category_total = top_category['total']

        if current_week_expenses > 0:
            percentage = (category_total / current_week_expenses) * 100

            if percentage > 40:
                Advice.objects.create(
                    user=user,
                    text=f"💡 Категория «{category_name}» занимает {percentage:.0f}% всех расходов за неделю ({category_total:.0f} ₽). Возможно, стоит оптимизировать траты в этой области."
                )
                return

    # Совет 3: Проверка бюджета
    profile = user.profile
    if profile.monthly_budget > 0:
        month_start = today.replace(day=1)
        month_expenses = Transaction.objects.filter(
            user=user,
            type='expense',
            date__gte=month_start,
            date__lte=today
        ).aggregate(total=Sum('amount'))['total'] or 0

        budget_used = (month_expenses / profile.monthly_budget) * 100

        if budget_used > 80:
            Advice.objects.create(
                user=user,
                text=f"⚠️ Вы использовали {budget_used:.0f}% месячного бюджета ({month_expenses:.0f} ₽ из {profile.monthly_budget:.0f} ₽). Будьте внимательны с тратами до конца месяца!"
            )
            return
        elif budget_used > 50 and budget_used <= 80:
            Advice.objects.create(
                user=user,
                text=f"📌 Вы использовали {budget_used:.0f}% месячного бюджета. Всё идёт по плану, продолжайте в том же духе!"
            )
            return

    # Совет 4: Позитивный (если всё хорошо)
    if current_week_expenses > 0 and prev_week_expenses > 0 and current_week_expenses < prev_week_expenses:
        savings = prev_week_expenses - current_week_expenses
        Advice.objects.create(
            user=user,
            text=f"🎉 Отличная работа! На этой неделе вы потратили на {savings:.0f} ₽ меньше, чем на прошлой. Так держать!"
        )


def update_analysis(user):
    """Обновляет аналитику для пользователя: генерирует советы"""
    generate_advice(user)
