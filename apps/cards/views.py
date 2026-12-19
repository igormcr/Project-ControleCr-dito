"""Views de cartões e compras (CBVs com querysets sempre filtrados pelo usuário)."""
from __future__ import annotations

from decimal import Decimal

from django.contrib import messages
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.mixins import OwnerQuerysetMixin
from apps.core.utils import format_month, month_label, parse_month

from .forms import CardForm, PurchaseForm
from .models import Card, Purchase
from .services import breakdown_for_month, build_schedule, purchases_in_month


# ---------------------------------------------------------------------------
# Cartões
# ---------------------------------------------------------------------------
class CardListView(OwnerQuerysetMixin, ListView):
    model = Card
    template_name = "cards/card_list.html"
    context_object_name = "cards"


class CardCreateView(OwnerQuerysetMixin, CreateView):
    model = Card
    form_class = CardForm
    template_name = "cards/card_form.html"
    success_url = reverse_lazy("cards:card_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Cartão cadastrado com sucesso.")
        return response


class CardUpdateView(OwnerQuerysetMixin, UpdateView):
    model = Card
    form_class = CardForm
    template_name = "cards/card_form.html"
    success_url = reverse_lazy("cards:card_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Cartão atualizado com sucesso.")
        return response


class CardDeleteView(OwnerQuerysetMixin, DeleteView):
    model = Card
    template_name = "cards/card_confirm_delete.html"
    context_object_name = "card"
    success_url = reverse_lazy("cards:card_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Cartão excluído com sucesso.")
        return response


# ---------------------------------------------------------------------------
# Compras
# ---------------------------------------------------------------------------
class PurchaseListView(OwnerQuerysetMixin, ListView):
    """
    Lista compras com filtros por cartão, mês e categoria.

    O filtro de mês usa o mês de competência: entram as compras que têm
    alguma parcela naquele mês, e cada linha mostra o valor da parcela.
    """

    model = Purchase
    template_name = "cards/purchase_list.html"
    context_object_name = "purchases"

    def get_filters(self) -> dict:
        if hasattr(self, "_filters"):
            return self._filters

        params = self.request.GET

        card = None
        raw_card = params.get("card", "").strip()
        if raw_card.isdigit():
            # Se o id não for de um cartão do usuário, o filtro é ignorado.
            card = Card.objects.filter(pk=int(raw_card), user=self.request.user).first()

        raw_month = params.get("month", "").strip()
        month = parse_month(raw_month)

        category = params.get("category", "").strip()
        if category not in Purchase.Category.values:
            category = ""

        self._filters = {
            "card": card,
            "month": month,
            "category": category,
            "raw_month": raw_month,
        }
        return self._filters

    def get_queryset(self):
        filters = self.get_filters()
        queryset = super().get_queryset().select_related("card")

        if filters["card"]:
            queryset = queryset.filter(card=filters["card"])
        if filters["category"]:
            queryset = queryset.filter(category=filters["category"])

        purchases = list(queryset)
        if filters["month"]:
            year, month = filters["month"]
            items = purchases_in_month(purchases, year, month)
            for item in items:
                item.purchase.installment_number = item.installment_number
                item.purchase.installment_amount = item.amount
            purchases = [item.purchase for item in items]
        return purchases

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filters = self.get_filters()
        purchases = list(context["purchases"])
        month = filters["month"]

        if month:
            total = sum((p.installment_amount for p in purchases), Decimal("0.00"))
            total_label = f"Total em {month_label(*month)} (filtros aplicados)"
        else:
            total = sum((p.total_amount for p in purchases), Decimal("0.00"))
            total_label = "Total das compras (filtros aplicados)"

        context.update(
            {
                "cards": Card.objects.filter(user=self.request.user).order_by("name", "pk"),
                "categories": Purchase.Category.choices,
                "selected_card_id": filters["card"].pk if filters["card"] else None,
                "selected_month_value": format_month(*month) if month else "",
                "selected_month_label": month_label(*month) if month else "",
                "selected_category": filters["category"],
                "has_filters": bool(filters["card"] or month or filters["category"]),
                "invalid_month": bool(filters["raw_month"] and not month),
                "total": total,
                "total_label": total_label,
            }
        )
        return context


class PurchaseDetailView(OwnerQuerysetMixin, DetailView):
    model = Purchase
    template_name = "cards/purchase_detail.html"
    context_object_name = "purchase"

    def get_queryset(self):
        return super().get_queryset().select_related("card")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        schedule = build_schedule(self.object)
        context.update(
            {
                "schedule": schedule,
                "schedule_total": sum((item.amount for item in schedule), Decimal("0.00")),
            }
        )
        return context


class PurchaseCreateView(OwnerQuerysetMixin, CreateView):
    model = Purchase
    form_class = PurchaseForm
    template_name = "cards/purchase_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_success_url(self):
        return reverse("cards:purchase_detail", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Compra cadastrada com sucesso. Confira o cronograma de parcelas.")
        return response


class PurchaseUpdateView(OwnerQuerysetMixin, UpdateView):
    model = Purchase
    form_class = PurchaseForm
    template_name = "cards/purchase_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_success_url(self):
        return reverse("cards:purchase_detail", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Compra atualizada com sucesso.")
        return response


class PurchaseDeleteView(OwnerQuerysetMixin, DeleteView):
    model = Purchase
    template_name = "cards/purchase_confirm_delete.html"
    context_object_name = "purchase"
    success_url = reverse_lazy("cards:purchase_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Compra excluída com sucesso.")
        return response
