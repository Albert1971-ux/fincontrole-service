
import plotly.graph_objects as go
from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import Transaction, Category, Advice, Anomaly, UserProfile, SavedReport
from .forms import TransactionForm, UserProfileForm, CategoryForm
from .utils import update_analysis, check_and_create_anomaly


@login_required
def dashboard(request):
    update_analysis(request.user)
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    qs = Transaction.objects.filter(user=request.user)

    today_qs = qs.filter(date=today)
    today_income = today_qs.filter(type=Transaction.INCOME).aggregate(Sum('amount'))['amount__sum'] or 0
    today_expense = today_qs.filter(type=Transaction.EXPENSE).aggregate(Sum('amount'))['amount__sum'] or 0
    today_balance = today_income - today_expense

    week_qs = qs.filter(date__gte=week_ago, date__lte=today)
    week_income = week_qs.filter(type=Transaction.INCOME).aggregate(Sum('amount'))['amount__sum'] or 0
    week_expense = week_qs.filter(type=Transaction.EXPENSE).aggregate(Sum('amount'))['amount__sum'] or 0
    week_balance = week_income - week_expense

    totals_by_category = (
        week_qs.values('category__name')
        .annotate(total_amount=Sum('amount'))
        .order_by('category__name')
    )

    advices = Advice.objects.filter(user=request.user, is_read=False).order_by('-created_at')[:3]
    anomalies = Anomaly.objects.filter(user=request.user, date=today).order_by('-id')

    context = {
        'today_income': today_income,
        'today_expense': today_expense,
        'today_balance': today_balance,
        'week_income': week_income,
        'week_expense': week_expense,
        'week_balance': week_balance,
        'totals_by_category': totals_by_category,
        'start_date': week_ago,
        'end_date': today,
        'advices': advices,
        'anomalies': anomalies,
    }
    return render(request, 'finance/dashboard.html', context)


@login_required
def transaction_list(request):
    qs = Transaction.objects.filter(user=request.user).order_by('-date')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    tx_type = request.GET.get('type')
    category_id = request.GET.get('category')

    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)
    if tx_type in (Transaction.INCOME, Transaction.EXPENSE):
        qs = qs.filter(type=tx_type)
    if category_id:
        qs = qs.filter(category_id=category_id)

    categories = Category.objects.filter(owner=request.user)

    context = {
        'transactions': qs,
        'categories': categories,
        'current_filters': {
            'date_from': date_from or '',
            'date_to': date_to or '',
            'type': tx_type or '',
            'category': category_id or '',
        }
    }
    return render(request, 'finance/transaction_list.html', context)


@login_required
def transaction_create(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            tx = form.save(commit=False)
            tx.user = request.user
            tx.save()
            check_and_create_anomaly(tx)  # Проверка на аномалии
            return redirect('finance:transaction_list')
    else:
        form = TransactionForm()
    return render(request, 'finance/transaction_form.html', {'form': form})


@login_required
def category_report(request):
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    qs = Transaction.objects.filter(user=request.user, date__gte=week_ago, date__lte=today)
    totals_by_category = qs.values('category__name').annotate(total_amount=Sum('amount')).order_by('category__name')
    total_income = qs.filter(type=Transaction.INCOME).aggregate(Sum('amount'))['amount__sum'] or 0
    total_expense = qs.filter(type=Transaction.EXPENSE).aggregate(Sum('amount'))['amount__sum'] or 0
    context = {
        'totals_by_category': totals_by_category,
        'total_income': total_income,
        'total_expense': total_expense,
        'balance': total_income - total_expense,
        'start_date': week_ago,
        'end_date': today,
    }
    return render(request, 'finance/category_report.html', context)


@login_required
def analytics_view(request):
    period = request.GET.get('period', 'week')
    today = timezone.now().date()
    if period == 'day':
        start_date = today
    elif period == 'month':
        start_date = today - timedelta(days=30)
    elif period == 'year':
        start_date = today - timedelta(days=365)
    else:
        start_date = today - timedelta(days=7)

    transactions = Transaction.objects.filter(user=request.user, date__gte=start_date, date__lte=today)
    expenses_data = transactions.filter(type=Transaction.EXPENSE)
    category_totals = expenses_data.values('category__name').annotate(total=Sum('amount')).order_by('-total')

    pie_chart_html = ""
    if category_totals:
        labels = [item['category__name'] for item in category_totals]
        values = [float(item['total']) for item in category_totals]
        fig_pie = go.Figure(data=[go.Pie(labels=labels, values=values, hole=0.3)])
        fig_pie.update_layout(title="Расходы по категориям", height=400)
        pie_chart_html = fig_pie.to_html(full_html=False, include_plotlyjs='cdn')

    daily_data = {(start_date + timedelta(days=i)): {'income': 0, 'expense': 0} for i in
                  range((today - start_date).days + 1)}
    for tx in transactions:
        if tx.date in daily_data:
            if tx.type == Transaction.INCOME:
                daily_data[tx.date]['income'] += float(tx.amount)
            else:
                daily_data[tx.date]['expense'] += float(tx.amount)

    dates = sorted(daily_data.keys())
    fig_line = go.Figure()
    fig_line.add_trace(
        go.Scatter(x=dates, y=[daily_data[d]['income'] for d in dates], name='Доходы', line=dict(color='#4ECDC4')))
    fig_line.add_trace(
        go.Scatter(x=dates, y=[daily_data[d]['expense'] for d in dates], name='Расходы', line=dict(color='#FF6B6B')))
    fig_line.update_layout(title="Динамика финансов", height=400)
    line_chart_html = fig_line.to_html(full_html=False, include_plotlyjs='cdn')

    total_income = transactions.filter(type=Transaction.INCOME).aggregate(Sum('amount'))['amount__sum'] or 0
    total_expense = transactions.filter(type=Transaction.EXPENSE).aggregate(Sum('amount'))['amount__sum'] or 0

    context = {
        'pie_chart': pie_chart_html, 'line_chart': line_chart_html, 'period': period,
        'start_date': start_date, 'end_date': today,
        'total_income': total_income, 'total_expense': total_expense, 'balance': total_income - total_expense,
    }
    return render(request, 'finance/analytics.html', context)


@login_required
def settings_view(request):
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    saved_reports = SavedReport.objects.filter(user=request.user).order_by('-created_at')

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('finance:settings')
    else:
        form = UserProfileForm(instance=profile)

    return render(request, 'finance/settings.html', {
        'form': form,
        'saved_reports': saved_reports
    })


@login_required
def export_transactions_csv(request):
    import csv
    from django.http import HttpResponse
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="transactions_{timezone.now().date()}.csv"'
    response.write(u'\ufeff'.encode('utf8'))
    writer = csv.writer(response)
    writer.writerow(['Дата', 'Тип', 'Категория', 'Сумма', 'Описание'])
    transactions = Transaction.objects.filter(user=request.user).order_by('-date')
    for tx in transactions:
        writer.writerow([tx.date, tx.get_type_display(), tx.category.name, tx.amount, tx.description])
    return response


@login_required
def category_list(request):
    categories = Category.objects.filter(owner=request.user).order_by('type', 'name')
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = form.save(commit=False)
            cat.owner = request.user
            cat.save()
            return redirect('finance:category_list')
    else:
        form = CategoryForm()
    return render(request, 'finance/category_list.html', {'categories': categories, 'form': form})


@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk, owner=request.user)
    if not category.transactions.exists():
        category.delete()
    return redirect('finance:category_list')


@login_required
def save_report(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        params = request.POST.get('params')
        if name and params:
            SavedReport.objects.create(
                user=request.user,
                name=name,
                url_params=params
            )
    return redirect('analytics')


@login_required
def delete_report(request, pk):
    report = get_object_or_404(SavedReport, pk=pk, user=request.user)
    report.delete()
    return redirect('finance:settings')
