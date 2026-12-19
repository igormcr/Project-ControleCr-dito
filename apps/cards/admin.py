from django.contrib import admin

from .models import Card, Purchase


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "brand", "last4", "closing_day", "due_day", "is_active")
    list_filter = ("brand", "is_active")
    search_fields = ("name", "last4", "user__username")
    list_select_related = ("user",)


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = (
        "description",
        "user",
        "card",
        "total_amount",
        "installments",
        "first_installment_date",
        "category",
    )
    list_filter = ("category", "card__brand", "first_installment_date")
    search_fields = ("description", "user__username", "card__name")
    list_select_related = ("user", "card")
