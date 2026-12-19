from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.cards.models import Card, Purchase
from apps.core.utils import add_months

User = get_user_model()


def create_purchase(user, card, description, total, installments, year, month, category="", day=1):
    return Purchase.objects.create(
        user=user,
        card=card,
        description=description,
        total_amount=Decimal(total),
        installments=installments,
        first_installment_date=date(year, month, day),
        category=category,
    )


def valid_purchase_post(card, **overrides):
    data = {
        "card": str(card.pk),
        "description": "Compra via formulário",
        "total_amount": "150,00",
        "installments": "3",
        "first_installment_date": "2026-12",
        "category": "lazer",
    }
    data.update(overrides)
    return data


# ---------------------------------------------------------------------------
# Autenticação obrigatória
# ---------------------------------------------------------------------------
def test_protected_pages_redirect_anonymous_to_login(client, card_b, purchase_b):
    urls = [
        reverse("core:dashboard"),
        reverse("core:monthly_report"),
        reverse("cards:card_list"),
        reverse("cards:card_create"),
        reverse("cards:card_update", args=[card_b.pk]),
        reverse("cards:card_delete", args=[card_b.pk]),
        reverse("cards:purchase_list"),
        reverse("cards:purchase_create"),
        reverse("cards:purchase_detail", args=[purchase_b.pk]),
        reverse("cards:purchase_update", args=[purchase_b.pk]),
        reverse("cards:purchase_delete", args=[purchase_b.pk]),
    ]

    for url in urls:
        response = client.get(url)
        assert response.status_code == 302, url
        assert response.url.startswith(f"/accounts/login/?next={url}"), url


def test_anonymous_cannot_delete_purchase_by_post(client, purchase_b):
    response = client.post(reverse("cards:purchase_delete", args=[purchase_b.pk]))

    assert response.status_code == 302
    assert response.url.startswith("/accounts/login/")
    assert Purchase.objects.filter(pk=purchase_b.pk).exists()


# ---------------------------------------------------------------------------
# Isolamento entre usuários (IDOR)
# ---------------------------------------------------------------------------
def test_user_cannot_view_edit_or_delete_purchase_of_another_user(
    client, user_a, card_a, card_b, purchase_b
):
    client.force_login(user_a)

    for url_name in ("cards:purchase_detail", "cards:purchase_update", "cards:purchase_delete"):
        response = client.get(reverse(url_name, args=[purchase_b.pk]))
        assert response.status_code == 404, url_name

    response = client.post(
        reverse("cards:purchase_update", args=[purchase_b.pk]),
        valid_purchase_post(card_a, description="Hackeada"),
    )
    assert response.status_code == 404

    response = client.post(reverse("cards:purchase_delete", args=[purchase_b.pk]))
    assert response.status_code == 404

    purchase_b.refresh_from_db()
    assert purchase_b.description == "Viagem sigilosa"
    assert purchase_b.total_amount == Decimal("5000.00")
    assert purchase_b.card_id == card_b.pk


def test_user_cannot_view_edit_or_delete_card_of_another_user(client, user_a, card_b, purchase_b):
    client.force_login(user_a)

    for url_name in ("cards:card_update", "cards:card_delete"):
        response = client.get(reverse(url_name, args=[card_b.pk]))
        assert response.status_code == 404, url_name

    card_data = {
        "name": "Cartão invadido",
        "brand": "visa",
        "last4": "",
        "credit_limit": "",
        "closing_day": "10",
        "due_day": "20",
        "is_active": "on",
    }
    response = client.post(reverse("cards:card_update", args=[card_b.pk]), card_data)
    assert response.status_code == 404

    response = client.post(reverse("cards:card_delete", args=[card_b.pk]))
    assert response.status_code == 404

    card_b.refresh_from_db()
    assert card_b.name == "Cartão do Bruno"
    assert Purchase.objects.filter(pk=purchase_b.pk).exists()


def test_card_list_shows_only_cards_of_logged_user(client, user_a, card_a, card_b):
    client.force_login(user_a)

    response = client.get(reverse("cards:card_list"))

    assert response.status_code == 200
    assert list(response.context["cards"]) == [card_a]
    body = response.content.decode()
    assert card_a.name in body
    assert card_b.name not in body


def test_purchase_list_shows_only_purchases_of_logged_user(client, user_a, purchase_a, purchase_b):
    client.force_login(user_a)

    response = client.get(reverse("cards:purchase_list"))

    assert response.status_code == 200
    assert list(response.context["purchases"]) == [purchase_a]
    body = response.content.decode()
    assert purchase_a.description in body
    assert purchase_b.description not in body


def test_cannot_create_purchase_using_card_of_another_user(client, user_a, card_b):
    client.force_login(user_a)

    response = client.post(
        reverse("cards:purchase_create"),
        valid_purchase_post(card_b, description="Tentativa com cartão alheio"),
    )

    assert response.status_code == 200
    assert "card" in response.context["form"].errors
    assert not Purchase.objects.filter(description="Tentativa com cartão alheio").exists()


def test_cannot_move_own_purchase_to_card_of_another_user(client, user_a, card_a, card_b, purchase_a):
    client.force_login(user_a)

    response = client.post(
        reverse("cards:purchase_update", args=[purchase_a.pk]),
        valid_purchase_post(card_b, description="Movida para cartão alheio"),
    )

    assert response.status_code == 200
    assert "card" in response.context["form"].errors

    purchase_a.refresh_from_db()
    assert purchase_a.card_id == card_a.pk
    assert purchase_a.description == "Notebook"


def test_cannot_create_purchase_on_inactive_card(client, user_a):
    client.force_login(user_a)
    inactive = Card.objects.create(
        user=user_a, name="Cartão inativo", closing_day=5, due_day=10, is_active=False
    )

    response = client.post(
        reverse("cards:purchase_create"),
        valid_purchase_post(inactive, description="Compra em cartão inativo"),
    )

    assert response.status_code == 200
    assert "card" in response.context["form"].errors
    assert not Purchase.objects.filter(description="Compra em cartão inativo").exists()


# ---------------------------------------------------------------------------
# Dashboard e relatório não vazam dados de outro usuário
# ---------------------------------------------------------------------------
def test_dashboard_shows_only_data_of_logged_user(client, user_a, user_b, card_a, card_b):
    Purchase.objects.filter(user__in=[user_a, user_b]).delete()

    today = timezone.localdate()
    next_year, next_month = add_months(today.year, today.month, 1)

    create_purchase(user_a, card_a, "Atual A", "100.00", 1, today.year, today.month)
    create_purchase(user_a, card_a, "Futura A", "90.00", 3, next_year, next_month)
    create_purchase(user_b, card_b, "Atual B", "500.00", 1, today.year, today.month)
    create_purchase(user_b, card_b, "Futura B", "700.00", 1, next_year, next_month)

    client.force_login(user_a)
    response = client.get(reverse("core:dashboard"))

    assert response.status_code == 200
    current = response.context["current"]
    assert current.total == Decimal("100.00")
    assert [(item.card_name, item.total) for item in current.by_card] == [
        ("Nubank", Decimal("100.00"))
    ]

    upcoming = response.context["upcoming"]
    assert len(upcoming) == 3
    assert upcoming[0]["year"] == next_year
    assert upcoming[0]["month"] == next_month
    assert upcoming[0]["total"] == Decimal("30.00")
    assert [item["card"].card_name for item in upcoming[0]["cards"]] == ["Nubank"]

    body = response.content.decode()
    assert "R$ 100,00" in body
    assert "R$ 30,00" in body
    assert "Cartão do Bruno" not in body
    assert "R$ 500,00" not in body
    assert "R$ 700,00" not in body
    assert "Atual B" not in body


def test_monthly_report_shows_only_data_of_logged_user(client, user_a, user_b, card_a, card_b):
    Purchase.objects.filter(user__in=[user_a, user_b]).delete()

    create_purchase(user_a, card_a, "Relatório A", "300.00", 3, 2026, 11, Purchase.Category.EDUCATION)
    create_purchase(user_b, card_b, "Relatório B", "900.00", 1, 2026, 11, Purchase.Category.LEISURE)

    client.force_login(user_a)
    response = client.get(reverse("core:monthly_report"), {"month": "2026-11"})

    assert response.status_code == 200
    breakdown = response.context["breakdown"]
    assert breakdown.total == Decimal("100.00")
    assert [(item.card_name, item.total) for item in breakdown.by_card] == [
        ("Nubank", Decimal("100.00"))
    ]
    assert [(item.label, item.total) for item in breakdown.by_category] == [
        ("Educação", Decimal("100.00"))
    ]

    months = response.context["months"]
    assert len(months) == 12
    assert months[10]["total"] == Decimal("100.00")  # novembro
    assert months[11]["total"] == Decimal("100.00")  # dezembro
    assert months[10]["is_selected"] is True
    assert response.context["year_total"] == Decimal("200.00")

    body = response.content.decode()
    assert "Relatório A" not in body  # o relatório agrega; não lista descrições
    assert "Cartão do Bruno" not in body
    assert "R$ 900,00" not in body


def test_monthly_report_invalid_month_falls_back_to_current_month(client, user_a, purchase_a):
    client.force_login(user_a)

    response = client.get(reverse("core:monthly_report"), {"month": "2026-13"})

    assert response.status_code == 200
    assert response.context["invalid_filter"] is True
    today = timezone.localdate()
    assert response.context["selected_year"] == today.year
    assert response.context["selected_month"] == today.month
    assert "inválido" in response.content.decode()


# ---------------------------------------------------------------------------
# Filtros da lista de compras
# ---------------------------------------------------------------------------
def test_purchase_filters_by_card_month_and_category(client, user_a, card_a, purchase_a, purchase_b):
    inter = Card.objects.create(user=user_a, name="Inter", closing_day=1, due_day=10)
    curso = create_purchase(user_a, card_a, "Curso de inglês", "300.00", 3, 2026, 11, Purchase.Category.EDUCATION)
    create_purchase(user_a, inter, "Ônibus", "150.00", 3, 2026, 12, Purchase.Category.TRANSPORT)

    client.force_login(user_a)
    response = client.get(
        reverse("cards:purchase_list"),
        {"card": card_a.pk, "month": "2026-12", "category": Purchase.Category.EDUCATION},
    )

    assert response.status_code == 200
    purchases = list(response.context["purchases"])
    assert [p.pk for p in purchases] == [curso.pk]
    assert purchases[0].installment_number == 2
    assert purchases[0].installment_amount == Decimal("100.00")
    assert response.context["total"] == Decimal("100.00")
    assert response.context["selected_card_id"] == card_a.pk
    assert response.context["selected_month_value"] == "2026-12"
    assert response.context["selected_category"] == Purchase.Category.EDUCATION

    body = response.content.decode()
    assert "Curso de inglês" in body
    assert "parcela 2/3" in body
    assert "R$ 100,00" in body
    assert "Ônibus" not in body
    assert purchase_b.description not in body


def test_purchase_list_ignores_card_filter_from_another_user(client, user_a, purchase_a, card_b, purchase_b):
    client.force_login(user_a)

    response = client.get(reverse("cards:purchase_list"), {"card": card_b.pk})

    assert response.status_code == 200
    purchases = list(response.context["purchases"])
    assert purchases == [purchase_a]
    assert response.context["selected_card_id"] is None
    assert purchase_b.description not in response.content.decode()


def test_purchase_list_invalid_month_is_ignored(client, user_a, purchase_a):
    client.force_login(user_a)

    response = client.get(reverse("cards:purchase_list"), {"month": "2026-13"})

    assert response.status_code == 200
    assert response.context["invalid_month"] is True
    assert response.context["selected_month_value"] == ""
    assert list(response.context["purchases"]) == [purchase_a]
    assert response.context["total"] == purchase_a.total_amount


def test_purchase_list_without_month_sums_purchase_totals(client, user_a, card_a, purchase_a):
    create_purchase(user_a, card_a, "Curso", "300.00", 3, 2026, 11)
    client.force_login(user_a)

    response = client.get(reverse("cards:purchase_list"))

    assert response.status_code == 200
    assert response.context["selected_month_value"] == ""
    assert response.context["total"] == Decimal("3300.00")
    assert "Parcela no mês" not in response.content.decode()


# ---------------------------------------------------------------------------
# CRUD e mensagens flash
# ---------------------------------------------------------------------------
def test_card_crud_flow_with_flash_messages(client, user_a):
    client.force_login(user_a)
    card_data = {
        "name": "Inter",
        "brand": "elo",
        "last4": "4321",
        "credit_limit": "3.000,00",
        "closing_day": "8",
        "due_day": "15",
        "is_active": "on",
    }

    response = client.post(reverse("cards:card_create"), card_data, follow=True)
    card = Card.objects.get(user=user_a, name="Inter")
    assert response.redirect_chain[-1][0] == reverse("cards:card_list")
    assert card.credit_limit == Decimal("3000.00")
    assert card.user == user_a
    assert "Cartão cadastrado com sucesso." in response.content.decode()

    response = client.post(
        reverse("cards:card_update", args=[card.pk]),
        {**card_data, "name": "Inter Black", "credit_limit": "8.000,00", "is_active": ""},
        follow=True,
    )
    card.refresh_from_db()
    assert response.redirect_chain[-1][0] == reverse("cards:card_list")
    assert card.name == "Inter Black"
    assert card.credit_limit == Decimal("8000.00")
    assert card.is_active is False
    assert "Cartão atualizado com sucesso." in response.content.decode()

    # GET na confirmação não exclui.
    response = client.get(reverse("cards:card_delete", args=[card.pk]))
    assert response.status_code == 200
    assert "Inter Black" in response.content.decode()
    assert Card.objects.filter(pk=card.pk).exists()

    response = client.post(reverse("cards:card_delete", args=[card.pk]), follow=True)
    assert response.redirect_chain[-1][0] == reverse("cards:card_list")
    assert not Card.objects.filter(pk=card.pk).exists()
    assert "Cartão excluído com sucesso." in response.content.decode()


def test_card_form_pages_render_and_show_localized_values(client, user_a, card_a):
    client.force_login(user_a)

    response = client.get(reverse("cards:card_create"))
    assert response.status_code == 200
    assert "Novo cartão" in response.content.decode()

    response = client.get(reverse("cards:card_update", args=[card_a.pk]))
    assert response.status_code == 200
    body = response.content.decode()
    assert "Editar cartão" in body
    assert 'value="5.000,00"' in body  # limite exibido no padrão brasileiro
    assert 'name="is_active"' in body


def test_card_delete_confirmation_mentions_cascade_singular_and_plural(client, user_a, card_a, purchase_a):
    client.force_login(user_a)

    response = client.get(reverse("cards:card_delete", args=[card_a.pk]))
    body = response.content.decode()
    assert response.status_code == 200
    assert "1 compra vinculada" in body
    assert "essa compra também será apagada" in body

    create_purchase(user_a, card_a, "Segunda compra", "50.00", 1, 2026, 12)
    response = client.get(reverse("cards:card_delete", args=[card_a.pk]))
    body = response.content.decode()
    assert "2 compras vinculadas" in body
    assert "essas compras também serão apagadas" in body


@pytest.mark.django_db
def test_purchase_form_warns_when_user_has_no_active_cards(client):
    user = User.objects.create_user(username="semcartao", password="Primavera#2026")
    client.force_login(user)

    response = client.get(reverse("cards:purchase_create"))

    assert response.status_code == 200
    assert "não tem cartões ativos" in response.content.decode()


def test_deleting_card_cascades_its_purchases(client, user_a, card_a, purchase_a, purchase_b):
    client.force_login(user_a)

    response = client.post(reverse("cards:card_delete", args=[card_a.pk]))

    assert response.status_code == 302
    assert not Purchase.objects.filter(pk=purchase_a.pk).exists()
    # A compra do outro usuário não é afetada.
    assert Purchase.objects.filter(pk=purchase_b.pk).exists()


def test_purchase_crud_flow_with_schedule_and_flash_messages(client, user_a, card_a, purchase_b):
    client.force_login(user_a)
    data = valid_purchase_post(
        card_a,
        description="Geladeira",
        total_amount="2.000,00",
        installments="4",
        first_installment_date="2026-11",
        category="moradia",
    )

    response = client.post(reverse("cards:purchase_create"), data, follow=True)
    purchase = Purchase.objects.get(description="Geladeira", user=user_a)
    assert purchase.card == card_a
    assert purchase.total_amount == Decimal("2000.00")
    assert purchase.first_installment_date == date(2026, 11, 1)
    assert response.redirect_chain[-1][0] == reverse("cards:purchase_detail", args=[purchase.pk])
    body = response.content.decode()
    assert "Compra cadastrada com sucesso." in body
    assert "R$ 500,00" in body
    assert "Novembro de 2026" in body
    assert [item.amount for item in response.context["schedule"]] == [Decimal("500.00")] * 4

    # A tela de edição exibe o mês no input type=month.
    response = client.get(reverse("cards:purchase_update", args=[purchase.pk]))
    assert response.status_code == 200
    assert 'value="2026-11"' in response.content.decode()

    edit_data = {
        **data,
        "description": "Geladeira frost",
        "total_amount": "1.000,00",
        "installments": "3",
        "first_installment_date": "2026-12",
    }
    response = client.post(
        reverse("cards:purchase_update", args=[purchase.pk]), edit_data, follow=True
    )
    purchase.refresh_from_db()
    assert response.redirect_chain[-1][0] == reverse("cards:purchase_detail", args=[purchase.pk])
    assert purchase.description == "Geladeira frost"
    assert purchase.total_amount == Decimal("1000.00")
    assert purchase.installments == 3
    assert purchase.first_installment_date == date(2026, 12, 1)
    assert "Compra atualizada com sucesso." in response.content.decode()
    assert [item.amount for item in response.context["schedule"]] == [
        Decimal("333.33"),
        Decimal("333.33"),
        Decimal("333.34"),
    ]

    response = client.get(reverse("cards:purchase_delete", args=[purchase.pk]))
    assert response.status_code == 200
    assert "Geladeira frost" in response.content.decode()
    assert Purchase.objects.filter(pk=purchase.pk).exists()

    response = client.post(reverse("cards:purchase_delete", args=[purchase.pk]), follow=True)
    assert response.redirect_chain[-1][0] == reverse("cards:purchase_list")
    assert not Purchase.objects.filter(pk=purchase.pk).exists()
    assert "Compra excluída com sucesso." in response.content.decode()


def test_purchase_detail_shows_full_schedule(client, user_a, card_a):
    purchase = create_purchase(
        user_a, card_a, "TV", "1000.00", 3, 2026, 11, Purchase.Category.LEISURE
    )
    client.force_login(user_a)

    response = client.get(reverse("cards:purchase_detail", args=[purchase.pk]))

    assert response.status_code == 200
    schedule = response.context["schedule"]
    assert [item.amount for item in schedule] == [
        Decimal("333.33"),
        Decimal("333.33"),
        Decimal("333.34"),
    ]
    assert [item.month for item in schedule] == [
        date(2026, 11, 1),
        date(2026, 12, 1),
        date(2027, 1, 1),
    ]
    assert response.context["schedule_total"] == Decimal("1000.00")
    body = response.content.decode()
    assert "R$ 333,34" in body
    assert "R$ 1.000,00" in body
    assert "Última parcela" in body
    assert "Janeiro de 2027" in body


def test_invalid_purchase_form_keeps_user_on_form(client, user_a, card_a):
    client.force_login(user_a)

    response = client.post(
        reverse("cards:purchase_create"),
        valid_purchase_post(card_a, total_amount="0,00", installments="0"),
    )

    assert response.status_code == 200
    form = response.context["form"]
    assert "total_amount" in form.errors
    assert "installments" in form.errors
    assert Purchase.objects.count() == 0
