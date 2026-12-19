"""Views do core: dashboard, relatório mensal e autenticação."""
from __future__ import annotations

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, TemplateView

from apps.cards.models import Card, Purchase
from apps.cards.services import breakdown_for_month
from apps.core.forms import LoginForm, SignupForm
from apps.core.utils import (
    add_months,
    due_date,
    format_month,
    month_label,
    parse_month,
)


class SignupView(CreateView):
    """Cadastro público. Após criar a conta, direciona para o login."""

    form_class = SignupForm
    template_name = "accounts/signup.html"
    success_url = reverse_lazy("core:login")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("core:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Conta criada com sucesso. Faça login para continuar.")
        return response


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class LogoutView(auth_views.LogoutView):
    """Logout via POST. A mensagem é adicionada depois para sobreviver ao flush da sessão."""

    next_page = reverse_lazy("core:login")

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.info(request, "Você saiu da sua conta.")
        return response


class DashboardView(LoginRequiredMixin, TemplateView):
    """Total do mês atual, total por cartão e as próximas três faturas."""

    template_name = "core/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        year, month = today.year, today.month

        purchases = list(
            Purchase.objects.filter(user=self.request.user).select_related("card")
        )
        current = breakdown_for_month(purchases, year, month)

        upcoming = []
        for offset in (1, 2, 3):
            u_year, u_month = add_months(year, month, offset)
            breakdown = breakdown_for_month(purchases, u_year, u_month)
            upcoming.append(
                {
                    "year": u_year,
                    "month": u_month,
                    "label": month_label(u_year, u_month),
                    "total": breakdown.total,
                    "cards": [
                        {
                            "card": card_total,
                            "due_date": due_date(u_year, u_month, card_total.due_day),
                        }
                        for card_total in breakdown.by_card
                    ],
                }
            )

        context.update(
            {
                "current_year": year,
                "current_month": month,
                "current_label": month_label(year, month),
                "current": current,
                "upcoming": upcoming,
                "has_cards": Card.objects.filter(user=self.request.user).exists(),
            }
        )
        return context


class MonthlyReportView(LoginRequiredMixin, TemplateView):
    """
    Relatório mensal com seletor de mês (?month=YYYY-MM).

    Mostra o total do mês escolhido por cartão e por categoria, além dos
    totais dos 12 meses do ano escolhido.
    """

    template_name = "core/monthly_report.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()

        raw_month = self.request.GET.get("month")
        parsed = parse_month(raw_month)
        invalid_filter = bool(raw_month and parsed is None)
        if parsed:
            year, month = parsed
        else:
            year, month = today.year, today.month

        purchases = list(
            Purchase.objects.filter(user=self.request.user).select_related("card")
        )
        selected = breakdown_for_month(purchases, year, month)

        months = []
        for m in range(1, 13):
            breakdown = breakdown_for_month(purchases, year, m)
            months.append(
                {
                    "year": year,
                    "month": m,
                    "value": format_month(year, m),
                    "label": month_label(year, m, short=True),
                    "total": breakdown.total,
                    "is_selected": m == month,
                }
            )
        year_total = sum((item["total"] for item in months), Decimal("0.00"))
        max_month_total = max((item["total"] for item in months), default=Decimal("0.00"))
        for item in months:
            item["bar"] = (
                max(1, round(item["total"] * 100 / max_month_total))
                if max_month_total and item["total"] > 0
                else 0
            )

        prev_year, prev_month = add_months(year, month, -1)
        next_year, next_month = add_months(year, month, 1)

        context.update(
            {
                "selected_year": year,
                "selected_month": month,
                "selected_value": format_month(year, month),
                "selected_label": month_label(year, month),
                "breakdown": selected,
                "months": months,
                "year_total": year_total,
                "invalid_filter": invalid_filter,
                "prev_value": format_month(prev_year, prev_month),
                "prev_label": month_label(prev_year, prev_month),
                "next_value": format_month(next_year, next_month),
                "next_label": month_label(next_year, next_month),
                "prev_year_value": format_month(year - 1, month),
                "next_year_value": format_month(year + 1, month),
                "prev_year": year - 1,
                "next_year": year + 1,
            }
        )
        return context
