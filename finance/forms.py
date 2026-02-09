
from django import forms
from .models import Transaction, Category, UserProfile

class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['amount', 'date', 'type', 'category', 'description']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'type': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'type']
        labels = {
            'name': 'Название категории',
            'type': 'Тип (Доход/Расход)'
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Например: Здоровье'}),
            'type': forms.Select(attrs={'class': 'form-select'}),
        }

class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['telegram_id', 'monthly_budget']
        labels = {
            'telegram_id': 'Ваш Telegram ID',
            'monthly_budget': 'Месячный бюджет (лимит), ₽'
        }
        widgets = {
            'telegram_id': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'ID из @userinfobot'}),
            'monthly_budget': forms.NumberInput(attrs={'class': 'form-control'}),
        }
