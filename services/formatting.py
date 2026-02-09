from decimal import Decimal

from finance.models import Transaction


def format_transactions_list(title: str, txns: list[Transaction]) -> str:
    if not txns:
        return f"{title}\nПока нет ни одной операции."

    lines = [title]
    total_expense = Decimal("0")
    total_income = Decimal("0")

    for t in txns:
        type_name = "Доход" if t.type == Transaction.INCOME else "Расход"
        date_str = t.date.strftime("%Y-%m-%d")
        desc = t.description or "—"
        lines.append(
            f"{date_str} | {type_name} | {t.category.name} | {t.amount} ₽ | {desc}"
        )
        if t.type == Transaction.EXPENSE:
            total_expense += t.amount
        else:
            total_income += t.amount

    lines.append("")
    lines.append(f"Итого доходов: {total_income} ₽")
    lines.append(f"Итого расходов: {total_expense} ₽")
    lines.append(f"Баланс: {total_income - total_expense} ₽")

    return "\n".join(lines)
