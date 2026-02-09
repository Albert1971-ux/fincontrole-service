from django.urls import path
from . import views

app_name = 'finance'

urlpatterns = [
    path('transactions/', views.transaction_list, name='transaction_list'),
    path('transactions/add/', views.transaction_create, name='transaction_create'),
    path('transactions/export/', views.export_transactions_csv, name='export_csv'),
    path('report/categories/', views.category_report, name='category_report'),
    path('analytics/', views.analytics_view, name='analytics'),
    path('settings/', views.settings_view, name='settings'),
    path('categories/', views.category_list, name='category_list'),
    path('categories/delete/<int:pk>/', views.category_delete, name='category_delete'),

    # Новое: избранные отчеты
    path('analytics/save/', views.save_report, name='save_report'),
    path('analytics/delete/<int:pk>/', views.delete_report, name='delete_report'),
]
