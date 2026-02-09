
from django.contrib import admin
from django.urls import path, include
from finance import views as finance_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', finance_views.dashboard, name='dashboard'),
    path('transactions/', include('finance.urls')),
    path('analytics/', finance_views.analytics_view, name='analytics'),
]
