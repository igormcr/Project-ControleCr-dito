from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.cards.forms import CardForm, PurchaseForm
from apps.cards.models import MAX_INSTALLMENTS, Card, Purchase


def card_form_data(**overrides):
    data = {
        "name": "Inter",
        "brand": Card.Brand.ELO,
        "last4": "9876",
        "credit_limit": "5.000,00",
        "closing_day": "3",
        "due_day": "10",
        "is_active": "on",
    }
    data.update(overrides)
    return data


def purchase_form_data(card, **overrides):
    data = {
        "card": str(card.pk),
        "description": "TV",
        "total_amount": "1.299,90",
        "installments": "3",
        "first_installment_date": "2026-12",
        "category": Purchase.Category.LEISURE,
    }
    data.update(overrides)
    return data


def unsaved_purchase(user, card, **overrides):
    data = {
        "user": user,
        "card": card,
        "description": "Compra teste",
        "total_amount": Decimal("100.00"),
        "installments": 3,
        "first_installment_date": date(2026, 12, 1),
        "category": Purchase.Category.OTHER,
    }
    data.update(overrides)
    return Purchase(**data)


# ---------------------------------------------------------------------------
# Validações do modelo Card
# ---------------------------------------------------------------------------
def valid_card(user, **overrides):
    data = {
        "user": user,
        "name": "Cartão teste",
        "brand": Card.Brand.VISA,
        "closing_day": 10,
        "due_day": 20,
    }
    data.update(overrides)
    return Card(**data)


@pytest.mark.parametrize(
    "field, value",
    [("closing_day", 0), ("closing_day", 32), ("due_day", 0), ("due_day", 32)],
)
def test_card_rejects_days_out_of_range(user_a, field, value):
    card = valid_card(user_a, **{field: value})

    with pytest.raises(ValidationError) as exc_info:
        card.full_clean()

    assert field in exc_info.value.message_dict


@pytest.mark.parametrize("closing_day, due_day", [(1, 1), (31, 31), (1, 31), (31, 1)])
def test_card_accepts_boundary_days(user_a, closing_day, due_day):
    valid_card(user_a, closing_day=closing_day, due_day=due_day).full_clean()


@pytest.mark.parametrize("last4", ["12a4", "123", "12345", " 123"])
def test_card_rejects_invalid_last4(user_a, last4):
    card = valid_card(user_a, last4=last4)

    with pytest.raises(ValidationError) as exc_info:
        card.full_clean()

    assert "last4" in exc_info.value.message_dict


@pytest.mark.parametrize("last4", ["", "0000", "1234"])
def test_card_accepts_valid_last4(user_a, last4):
    valid_card(user_a, last4=last4).full_clean()


@pytest.mark.parametrize("credit_limit", [Decimal("0.00"), Decimal("-10.00")])
def test_card_rejects_non_positive_credit_limit(user_a, credit_limit):
    card = valid_card(user_a, credit_limit=credit_limit)

    with pytest.raises(ValidationError) as exc_info:
        card.full_clean()

    assert "credit_limit" in exc_info.value.message_dict


def test_card_database_constraint_rejects_closing_day_out_of_range(user_a):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Card.objects.create(user=user_a, name="Inválido", closing_day=32, due_day=10)


# ---------------------------------------------------------------------------
# Validações do modelo Purchase
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("installments", [0, -1, MAX_INSTALLMENTS + 1])
def test_purchase_rejects_invalid_installments(user_a, card_a, installments):
    purchase = unsaved_purchase(user_a, card_a, installments=installments)

    with pytest.raises(ValidationError) as exc_info:
        purchase.full_clean()

    assert "installments" in exc_info.value.message_dict


@pytest.mark.parametrize("installments", [1, 2, MAX_INSTALLMENTS])
def test_purchase_accepts_valid_installments(user_a, card_a, installments):
    unsaved_purchase(user_a, card_a, installments=installments).full_clean()


@pytest.mark.parametrize("total_amount", [Decimal("0.00"), Decimal("-0.01")])
def test_purchase_rejects_non_positive_amount(user_a, card_a, total_amount):
    purchase = unsaved_purchase(user_a, card_a, total_amount=total_amount)

    with pytest.raises(ValidationError) as exc_info:
        purchase.full_clean()

    assert "total_amount" in exc_info.value.message_dict


@pytest.mark.parametrize("total_amount, installments", [(Decimal("0.00"), 1), (Decimal("100.00"), 0)])
def test_purchase_database_constraints(user_a, card_a, total_amount, installments):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Purchase.objects.create(
                user=user_a,
                card=card_a,
                description="Inválida",
                total_amount=total_amount,
                installments=installments,
                first_installment_date=date(2026, 12, 1),
            )


def test_purchase_rejects_card_from_another_user(user_a, card_b):
    purchase = unsaved_purchase(user_a, card_b)

    with pytest.raises(ValidationError) as exc_info:
        purchase.full_clean()

    assert "card" in exc_info.value.message_dict
    assert "não pertence" in exc_info.value.message_dict["card"][0]


def test_purchase_save_normalizes_first_installment_date_to_day_one(user_a, card_a):
    purchase = unsaved_purchase(user_a, card_a, first_installment_date=date(2026, 12, 15))
    purchase.save()

    purchase.refresh_from_db()
    assert purchase.first_installment_date == date(2026, 12, 1)


# ---------------------------------------------------------------------------
# CardForm
# ---------------------------------------------------------------------------
def test_card_form_valid_saves_localized_values_and_owner(user_b):
    form = CardForm(data=card_form_data(), user=user_b)

    assert form.is_valid(), form.errors
    card = form.save()

    assert card.pk is not None
    assert card.user == user_b
    assert card.name == "Inter"
    assert card.brand == Card.Brand.ELO
    assert card.last4 == "9876"
    assert card.credit_limit == Decimal("5000.00")
    assert card.closing_day == 3
    assert card.due_day == 10
    assert card.is_active is True


def test_card_form_optional_fields_can_be_blank(user_b):
    form = CardForm(data=card_form_data(last4="", credit_limit="", is_active=""), user=user_b)

    assert form.is_valid(), form.errors
    card = form.save()

    assert card.last4 == ""
    assert card.credit_limit is None
    assert card.is_active is False


@pytest.mark.parametrize(
    "overrides, invalid_field",
    [
        ({"closing_day": "0"}, "closing_day"),
        ({"closing_day": "32"}, "closing_day"),
        ({"due_day": "0"}, "due_day"),
        ({"due_day": "32"}, "due_day"),
        ({"last4": "12ab"}, "last4"),
        ({"credit_limit": "abc"}, "credit_limit"),
        ({"credit_limit": "0,00"}, "credit_limit"),
        ({"name": ""}, "name"),
        ({"brand": "inexistente"}, "brand"),
    ],
)
def test_card_form_rejects_invalid_data(user_b, overrides, invalid_field):
    form = CardForm(data=card_form_data(**overrides), user=user_b)

    assert not form.is_valid()
    assert invalid_field in form.errors


def test_card_form_edit_keeps_owner(user_b, card_b):
    form = CardForm(data=card_form_data(name="Renomeado"), user=user_b, instance=card_b)

    assert form.is_valid(), form.errors
    card = form.save()

    assert card.pk == card_b.pk
    assert card.user == user_b
    assert card.name == "Renomeado"


# ---------------------------------------------------------------------------
# PurchaseForm
# ---------------------------------------------------------------------------
def test_purchase_form_valid_saves_owner_and_normalizes_month(user_a, card_a):
    form = PurchaseForm(data=purchase_form_data(card_a), user=user_a)

    assert form.is_valid(), form.errors
    assert form.cleaned_data["total_amount"] == Decimal("1299.90")
    assert form.cleaned_data["installments"] == 3
    assert form.cleaned_data["first_installment_date"] == date(2026, 12, 1)

    purchase = form.save()
    assert purchase.pk is not None
    assert purchase.user == user_a
    assert purchase.card == card_a
    assert purchase.total_amount == Decimal("1299.90")
    assert purchase.installments == 3
    assert purchase.first_installment_date == date(2026, 12, 1)
    assert purchase.category == Purchase.Category.LEISURE


@pytest.mark.parametrize("raw", ["1299.90", "1299,90", "1.299,90", "R$ 1.299,90", "1299,9"])
def test_purchase_form_accepts_common_money_formats(user_a, card_a, raw):
    form = PurchaseForm(data=purchase_form_data(card_a, total_amount=raw), user=user_a)

    assert form.is_valid(), form.errors
    assert form.cleaned_data["total_amount"] == Decimal("1299.90")


def test_purchase_form_accepts_single_installment_and_blank_category(user_a, card_a):
    data = purchase_form_data(card_a, installments="1", category="")
    form = PurchaseForm(data=data, user=user_a)

    assert form.is_valid(), form.errors
    purchase = form.save()
    assert purchase.installments == 1
    assert purchase.category == ""


@pytest.mark.parametrize(
    "field, value",
    [
        ("total_amount", "0"),
        ("total_amount", "-10,00"),
        ("total_amount", "abc"),
        ("total_amount", "1.234.567.890,00"),  # passa de max_digits=10
        ("total_amount", "10,999"),  # mais de 2 casas decimais
        ("installments", "0"),
        ("installments", "-1"),
        ("installments", "1.5"),
        ("installments", "abc"),
        ("installments", str(MAX_INSTALLMENTS + 1)),
        ("first_installment_date", "2026-13"),
        ("first_installment_date", "2026-12-15"),
    ],
)
def test_purchase_form_rejects_invalid_values(user_a, card_a, field, value):
    form = PurchaseForm(data=purchase_form_data(card_a, **{field: value}), user=user_a)

    assert not form.is_valid()
    assert field in form.errors


def test_purchase_form_card_choices_only_active_cards_of_the_user(user_a, card_a, card_b):
    inactive = Card.objects.create(
        user=user_a, name="Antigo", closing_day=5, due_day=10, is_active=False
    )

    form = PurchaseForm(user=user_a)
    ids = set(form.fields["card"].queryset.values_list("pk", flat=True))

    assert ids == {card_a.pk}
    assert inactive.pk not in ids
    assert card_b.pk not in ids


def test_purchase_form_rejects_card_from_another_user(user_a, card_b):
    form = PurchaseForm(data=purchase_form_data(card_b), user=user_a)

    assert not form.is_valid()
    assert "card" in form.errors
    assert Purchase.objects.count() == 0


def test_purchase_form_edit_allows_current_inactive_card_but_not_others(user_a, card_a, card_b):
    inactive = Card.objects.create(
        user=user_a, name="Antigo", closing_day=5, due_day=10, is_active=False
    )
    purchase = Purchase.objects.create(
        user=user_a,
        card=inactive,
        description="Compra antiga",
        total_amount=Decimal("50.00"),
        installments=1,
        first_installment_date=date(2026, 12, 1),
    )

    form = PurchaseForm(user=user_a, instance=purchase)
    ids = set(form.fields["card"].queryset.values_list("pk", flat=True))
    assert ids == {inactive.pk, card_a.pk}
    assert card_b.pk not in ids

    # Trocar para um cartão de outro usuário é rejeitado e nada é alterado.
    posted = PurchaseForm(data=purchase_form_data(card_b), user=user_a, instance=purchase)
    assert not posted.is_valid()
    assert "card" in posted.errors

    purchase.refresh_from_db()
    assert purchase.card_id == inactive.pk
    assert purchase.description == "Compra antiga"


def test_purchase_form_edit_updates_own_purchase(user_a, card_a, purchase_a):
    data = purchase_form_data(
        card_a,
        description="Notebook atualizado",
        total_amount="2.500,00",
        installments="5",
        first_installment_date="2027-01",
        category=Purchase.Category.OTHER,
    )
    form = PurchaseForm(data=data, user=user_a, instance=purchase_a)

    assert form.is_valid(), form.errors
    purchase = form.save()

    assert purchase.pk == purchase_a.pk
    assert purchase.user == user_a
    assert purchase.description == "Notebook atualizado"
    assert purchase.total_amount == Decimal("2500.00")
    assert purchase.installments == 5
    assert purchase.first_installment_date == date(2027, 1, 1)
    assert purchase.category == Purchase.Category.OTHER
