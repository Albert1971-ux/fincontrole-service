from django.contrib import admin
from .models import Category, Transaction


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'type', 'owner')
    list_filter = ('type', 'owner')
    search_fields = ('name',)
    exclude = ('owner',)  # скрываем поле owner в форме

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.owner = request.user  # при создании ставим текущего юзера
        super().save_model(request, obj, form, change)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'amount', 'type', 'category', 'date')
    list_filter = ('type', 'category', 'date', 'user')
    search_fields = ('description',)
