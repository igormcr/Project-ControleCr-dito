"""Formulários de cartão e compra."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django import forms
from django.db.models import Q

from apps.core.forms import MoneyField

from .models import MAX_INSTALLMENTS, Card, Purchase


class CardForm(forms.ModelForm):
    """Cadastro/edição de cartão. O dono vem da view via ``user=``."""

    credit_limit = MoneyField(
        label="Limite de crédito (opcional)",
        required=False,
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(attrs={"placeholder": "Ex.: 5.000,00"}),
        help_text="Use vírgula para os centavos. Deixe em branco se não quiser informar.",
        error_messages={
            "invalid": "Informe um valor válido, como 5.000,00.",
            "min_value": "O limite deve ser maior que zero.",
        },
    )

    class Meta:
        model = Card
        fields = ("name", "brand", "last4", "credit_limit", "closing_day", "due_day", "is_active")
        labels = {
            "name": "Nome do cartão",
            "brand": "Bandeira",
            "last4": "4 últimos dígitos (opcional)",
            "closing_day": "Dia de fechamento",
            "due_day": "Dia de vencimento",
            "is_active": "Cartão ativo",
        }
        help_texts = {
            "name": "Ex.: Nubank, Inter, Cartão da loja.",
            "last4": "Opcional. Apenas números.",
            "closing_day": "Dia do mês em que a fatura fecha (1 a 31).",
            "due_day": "Dia do mês em que a fatura vence (1 a 31).",
            "is_active": "Cartões inativos continuam no histórico, mas não aparecem para novas compras.",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Ex.: Nubank", "autocomplete": "off"}
            ),
            "brand": forms.Select(attrs={"class": "form-select"}),
            "last4": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "inputmode": "numeric",
                    "maxlength": 4,
                    "pattern": "[0-9]{4}",
                    "placeholder": "Ex.: 1234",
                    "autocomplete": "off",
                }
            ),
            "closing_day": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 31}),
            "due_day": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 31}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.instance.user = user

    def save(self, commit=True):
        card = super().save(commit=False)
        card.user = self.user
        if commit:
            card.save()
            self.save_m2m()
        return card


class PurchaseForm(forms.ModelForm):
    """
    Cadastro/edição de compra.

    O queryset de cartões é sempre limitado aos cartões do usuário. Na
    criação, só cartões ativos; na edição, o cartão atual continua disponível
    mesmo que tenha sido desativado.
    """

    total_amount = MoneyField(
        label="Valor total",
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(attrs={"placeholder": "Ex.: 1.299,90"}),
        help_text="Valor total da compra, em reais. Ex.: 1.299,90.",
        error_messages={
            "invalid": "Informe um valor válido, como 1.299,90.",
            "min_value": "O valor total deve ser maior que zero.",
        },
    )
    installments = forms.IntegerField(
        label="Parcelas",
        min_value=1,
        max_value=MAX_INSTALLMENTS,
        initial=1,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": MAX_INSTALLMENTS, "step": 1}),
        help_text=f"De 1 a {MAX_INSTALLMENTS}x. O valor de cada parcela é calculado automaticamente.",
        error_messages={
            "invalid": "Informe um número inteiro de parcelas.",
            "min_value": "Informe pelo menos 1 parcela.",
            "max_value": f"Informe no máximo {MAX_INSTALLMENTS} parcelas.",
        },
    )
    first_installment_date = forms.DateField(
        label="Mês da 1ª parcela",
        input_formats=["%Y-%m"],
        widget=forms.DateInput(format="%Y-%m", attrs={"type": "month", "class": "form-control"}),
        help_text="Mês em que a primeira parcela entra na fatura.",
        error_messages={"invalid": "Informe um mês válido (ano e mês)."},
    )

    class Meta:
        model = Purchase
        fields = (
            "card",
            "description",
            "total_amount",
            "installments",
            "first_installment_date",
            "category",
        )
        labels = {
            "card": "Cartão",
            "description": "Descrição",
            "category": "Categoria (opcional)",
        }
        help_texts = {
            "description": "Ex.: Notebook, Supermercado, Consulta médica.",
        }
        widgets = {
            "card": forms.Select(attrs={"class": "form-select"}),
            "description": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Ex.: Supermercado", "autocomplete": "off"}
            ),
            "category": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.instance.user = user

        cards = Card.objects.filter(user=user)
        if self.instance.pk and self.instance.card_id:
            cards = cards.filter(Q(is_active=True) | Q(pk=self.instance.card_id))
        else:
            cards = cards.filter(is_active=True)

        self.fields["card"].queryset = cards.order_by("name", "pk")
        self.fields["card"].empty_label = "Selecione um cartão"
        self.fields["category"].choices = [("", "Sem categoria")] + [
            choice for choice in self.fields["category"].choices if choice[0] != ""
        ]

    def clean_first_installment_date(self):
        value: date = self.cleaned_data["first_installment_date"]
        return value.replace(day=1)

    def save(self, commit=True):
        purchase = super().save(commit=False)
        purchase.user = self.user
        if commit:
            purchase.save()
            self.save_m2m()
        return purchase
