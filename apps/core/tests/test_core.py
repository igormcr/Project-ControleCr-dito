import calendar
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.cards.models import Card, Purchase
from apps.core.utils import add_months, due_date, format_month, month_label

User = get_user_model()
PASSWORD = "SenhaForte#2026"


def create_purchase(user, card, description, total, installments, year, month, category=""):
    return Purchase.objects.create(
        user=user,
        card=card,
        description=description,
        total_amount=Decimal(total),
        installments=installments,
        first_installment_date=date(year, month, 1),
        category=category,
    )


# ---------------------------------------------------------------------------
# Cadastro, login e logout
# ---------------------------------------------------------------------------
def test_signup_page_is_public(client):
    response = client.get("/accounts/signup/")

    assert response.status_code == 200
    assert "Criar conta" in response.content.decode()


def test_login_page_is_public(client):
    response = client.get("/accounts/login/")

    assert response.status_code == 200
    assert "Entrar na sua conta" in response.content.decode()


@pytest.mark.django_db
def test_signup_creates_user_redirects_to_login_and_allows_login(client):
    data = {
        "username": "carla",
        "email": "carla@example.com",
        "password1": "Primavera#2026",
        "password2": "Primavera#2026",
    }

    response = client.post("/accounts/signup/", data, follow=True)
    assert response.redirect_chain[-1][0] == "/accounts/login/"
    assert "Conta criada com sucesso" in response.content.decode()

    user = User.objects.get(username="carla")
    assert user.email == "carla@example.com"
    assert user.check_password("Primavera#2026")
    assert user.is_active is True

    response = client.post("/accounts/login/", {"username": "carla", "password": "Primavera#2026"})
    assert response.status_code == 302
    assert response.url == "/"


def test_signup_rejects_weak_password_mismatch_and_duplicate_username(client, user_a):
    weak = {"username": "novo", "password1": "123", "password2": "123"}
    response = client.post("/accounts/signup/", weak)
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not User.objects.filter(username="novo").exists()

    mismatch = {"username": "novo", "password1": "Primavera#2026", "password2": "Outra#2026"}
    response = client.post("/accounts/signup/", mismatch)
    assert response.status_code == 200
    assert "password2" in response.context["form"].errors
    assert not User.objects.filter(username="novo").exists()

    duplicate = {"username": "alice", "password1": "Primavera#2026", "password2": "Primavera#2026"}
    response = client.post("/accounts/signup/", duplicate)
    assert response.status_code == 200
    assert "username" in response.context["form"].errors
    assert User.objects.filter(username="alice").count() == 1


def test_login_redirects_to_dashboard(client, user_a):
    response = client.post("/accounts/login/", {"username": "alice", "password": PASSWORD})

    assert response.status_code == 302
    assert response.url == "/"

    response = client.get("/")
    assert response.status_code == 200
    assert "Resumo de" in response.content.decode()


def test_login_with_wrong_password_does_not_authenticate(client, user_a):
    response = client.post("/accounts/login/", {"username": "alice", "password": "senha-errada"})

    assert response.status_code == 200
    assert response.context["form"].errors
    assert "_auth_user_id" not in client.session


def test_logout_requires_post(client, user_a):
    client.force_login(user_a)

    response = client.get("/accounts/logout/")
    assert response.status_code == 405
    assert "_auth_user_id" in client.session


def test_logout_via_post_clears_session_and_shows_message(client, user_a):
    client.force_login(user_a)

    response = client.post("/accounts/logout/", follow=True)

    assert response.redirect_chain[-1][0] == "/accounts/login/"
    assert "_auth_user_id" not in client.session
    assert "Você saiu da sua conta." in response.content.decode()

    response = client.get("/")
    assert response.status_code == 302
    assert response.url.startswith("/accounts/login/")


def test_authenticated_user_is_redirected_away_from_login_and_signup(client, user_a):
    client.force_login(user_a)

    assert client.get("/accounts/login/").status_code == 302
    response = client.get("/accounts/signup/")
    assert response.status_code == 302
    assert response.url == "/"


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_dashboard_empty_state_for_new_user(client):
    user = User.objects.create_user(username="vazio", password="Primavera#2026")
    client.force_login(user)

    response = client.get("/")

    assert response.status_code == 200
    assert response.context["current"].total == Decimal("0.00")
    assert response.context["current"].by_card == []
    assert [month["total"] for month in response.context["upcoming"]] == [Decimal("0.00")] * 3
    assert response.context["has_cards"] is False
    assert "Nenhuma parcela prevista" in response.content.decode()


def test_dashboard_current_month_by_card_and_upcoming_invoices(client, user_a, card_a):
    Purchase.objects.filter(user=user_a).delete()
    today = timezone.localdate()
    next_year, next_month = add_months(today.year, today.month, 1)
    third_year, third_month = add_months(today.year, today.month, 3)

    create_purchase(user_a, card_a, "Celular", "300.00", 3, today.year, today.month, Purchase.Category.LEISURE)
    create_purchase(user_a, card_a, "Curso", "400.00", 4, today.year, today.month, Purchase.Category.EDUCATION)

    client.force_login(user_a)
    response = client.get("/")

    assert response.status_code == 200
    current = response.context["current"]
    assert current.total == Decimal("200.00")
    assert [(item.card_name, item.total, item.installment_count) for item in current.by_card] == [
        ("Nubank", Decimal("200.00"), 2)
    ]

    upcoming = response.context["upcoming"]
    assert [(item["year"], item["month"], item["total"]) for item in upcoming] == [
        (next_year, next_month, Decimal("200.00")),
        (*add_months(today.year, today.month, 2), Decimal("200.00")),
        (third_year, third_month, Decimal("100.00")),
    ]

    first_invoice = upcoming[0]
    assert first_invoice["label"] == month_label(next_year, next_month)
    assert len(first_invoice["cards"]) == 1
    assert first_invoice["cards"][0]["card"].card_name == "Nubank"
    assert first_invoice["cards"][0]["due_date"] == due_date(next_year, next_month, card_a.due_day)

    body = response.content.decode()
    assert "R$ 200,00" in body
    assert month_label(today.year, today.month).capitalize() in body


def test_dashboard_uses_local_date_and_handles_due_day_31(client, user_a):
    """Cartão com vencimento no dia 31 é exibido no último dia do mês curto."""
    card = Card.objects.create(
        user=user_a, name="Vence 31", closing_day=1, due_day=31
    )
    Purchase.objects.filter(user=user_a).delete()

    today = timezone.localdate()
    next_year, next_month = add_months(today.year, today.month, 1)
    create_purchase(user_a, card, "Compra futura", "50.00", 2, next_year, next_month)

    client.force_login(user_a)
    response = client.get("/")
    invoice_card = response.context["upcoming"][0]["cards"][0]

    # O dia exibido nunca passa do último dia do mês.
    last_day = calendar.monthrange(next_year, next_month)[1]
    assert invoice_card["due_date"] == date(next_year, next_month, last_day)
    assert invoice_card["due_date"] == due_date(next_year, next_month, 31)


# ---------------------------------------------------------------------------
# Relatório mensal
# ---------------------------------------------------------------------------
def test_monthly_report_wiring_by_card_and_category(client, user_a, card_a):
    Purchase.objects.filter(user=user_a).delete()
    inter = Card.objects.create(user=user_a, name="Inter", closing_day=1, due_day=10)

    create_purchase(user_a, card_a, "Notebook", "300.00", 3, 2026, 11, Purchase.Category.EDUCATION)
    create_purchase(user_a, inter, "Mercado", "200.00", 2, 2026, 12, Purchase.Category.FOOD)

    client.force_login(user_a)
    response = client.get("/reports/monthly/", {"month": "2026-12"})

    assert response.status_code == 200
    breakdown = response.context["breakdown"]
    assert response.context["selected_value"] == "2026-12"
    assert response.context["selected_label"] == "dezembro de 2026"
    assert breakdown.total == Decimal("200.00")
    assert [(item.card_name, item.total) for item in breakdown.by_card] == [
        ("Inter", Decimal("100.00")),
        ("Nubank", Decimal("100.00")),
    ]
    assert [(item.label, item.total) for item in breakdown.by_category] == [
        ("Alimentação", Decimal("100.00")),
        ("Educação", Decimal("100.00")),
    ]

    months = response.context["months"]
    assert months[10]["value"] == "2026-11"
    assert months[10]["total"] == Decimal("100.00")
    assert months[11]["total"] == Decimal("200.00")
    assert months[11]["is_selected"] is True
    assert all(item["total"] == Decimal("0.00") for item in months[:10])
    assert response.context["year_total"] == Decimal("300.00")

    body = response.content.decode()
    assert "R$ 300,00" in body
    assert "Total em dezembro de 2026" in body


def test_monthly_report_without_month_uses_current_month(client, user_a, card_a):
    Purchase.objects.filter(user=user_a).delete()
    today = timezone.localdate()
    create_purchase(user_a, card_a, "Compra atual", "80.00", 1, today.year, today.month)

    client.force_login(user_a)
    response = client.get("/reports/monthly/")

    assert response.status_code == 200
    assert response.context["invalid_filter"] is False
    assert response.context["selected_value"] == format_month(today.year, today.month)
    assert response.context["breakdown"].total == Decimal("80.00")
