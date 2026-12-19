from datetime import date
from decimal import Decimal

import pytest

from apps.cards.models import Card, Purchase
from apps.cards.services import (
    amount_in_month,
    breakdown_for_month,
    build_schedule,
    installment_number_for_month,
    monthly_totals,
    purchases_in_month,
    split_installment_amounts,
    total_for_month,
)


def make_purchase(user, card, description, total, installments, first_month, category="", day=1):
    return Purchase.objects.create(
        user=user,
        card=card,
        description=description,
        total_amount=Decimal(total),
        installments=installments,
        first_installment_date=date(*first_month, day),
        category=category,
    )


# ---------------------------------------------------------------------------
# Divisão das parcelas
# ---------------------------------------------------------------------------
def test_split_three_installments_puts_cents_on_last():
    assert split_installment_amounts(Decimal("100.00"), 3) == [
        Decimal("33.33"),
        Decimal("33.33"),
        Decimal("33.34"),
    ]


def test_split_single_installment_is_total():
    assert split_installment_amounts(Decimal("199.90"), 1) == [Decimal("199.90")]


def test_split_exact_division_has_equal_installments():
    assert split_installment_amounts(Decimal("120.00"), 4) == [Decimal("30.00")] * 4


@pytest.mark.parametrize(
    "total, installments",
    [
        ("0.05", 3),
        ("999.99", 7),
        ("10.00", 6),
        ("0.01", 2),
        ("1234.56", 12),
        ("100.00", 3),
    ],
)
def test_split_preserves_total_and_last_absorbs_remainder(total, installments):
    amounts = split_installment_amounts(Decimal(total), installments)

    assert len(amounts) == installments
    assert sum(amounts) == Decimal(total)
    assert all(amount >= 0 for amount in amounts)
    base = amounts[0]
    assert all(amount == base for amount in amounts[:-1])
    assert amounts[-1] == Decimal(total) - base * (installments - 1)


@pytest.mark.parametrize("total, installments", [("100.00", 0), ("100.00", -1), ("0.00", 3), ("-1.00", 2)])
def test_split_rejects_invalid_input(total, installments):
    with pytest.raises(ValueError):
        split_installment_amounts(Decimal(total), installments)


# ---------------------------------------------------------------------------
# Cronograma e consulta por mês
# ---------------------------------------------------------------------------
def test_schedule_lists_every_installment(purchase_a):
    schedule = build_schedule(purchase_a)

    assert len(schedule) == 10
    assert [item.number for item in schedule] == list(range(1, 11))
    assert schedule[0].month == date(2026, 1, 1)
    assert schedule[-1].month == date(2026, 10, 1)
    assert all(item.amount == Decimal("300.00") for item in schedule)
    assert [item.is_last for item in schedule] == [False] * 9 + [True]


def test_schedule_crosses_year_boundary_and_absorbs_cents(user_a, card_a):
    purchase = make_purchase(user_a, card_a, "Presente", "100.00", 3, (2026, 11), day=15)

    # O modelo normaliza a data para o dia 1º do mês.
    assert purchase.first_installment_date == date(2026, 11, 1)

    schedule = build_schedule(purchase)
    assert [item.month for item in schedule] == [
        date(2026, 11, 1),
        date(2026, 12, 1),
        date(2027, 1, 1),
    ]
    assert [item.amount for item in schedule] == [
        Decimal("33.33"),
        Decimal("33.33"),
        Decimal("33.34"),
    ]
    assert [item.month_label for item in schedule] == [
        "novembro de 2026",
        "dezembro de 2026",
        "janeiro de 2027",
    ]
    assert schedule[-1].is_last is True


def test_amount_and_number_in_each_month(user_a, card_a):
    purchase = make_purchase(user_a, card_a, "Presente", "100.00", 3, (2026, 11), day=15)

    assert installment_number_for_month(purchase, 2026, 11) == 1
    assert amount_in_month(purchase, 2026, 11) == Decimal("33.33")
    assert installment_number_for_month(purchase, 2026, 12) == 2
    assert amount_in_month(purchase, 2026, 12) == Decimal("33.33")
    assert installment_number_for_month(purchase, 2027, 1) == 3
    assert amount_in_month(purchase, 2027, 1) == Decimal("33.34")

    assert installment_number_for_month(purchase, 2026, 10) is None
    assert amount_in_month(purchase, 2026, 10) is None
    assert installment_number_for_month(purchase, 2027, 2) is None
    assert amount_in_month(purchase, 2027, 2) is None


@pytest.fixture
def cenario(user_a, card_a):
    """Quatro compras com cartões, categorias e meses de início diferentes."""
    inter = Card.objects.create(
        user=user_a,
        name="Inter",
        brand=Card.Brand.ELO,
        closing_day=1,
        due_day=10,
    )
    purchases = [
        make_purchase(user_a, card_a, "Notebook2", "100.00", 3, (2026, 11), Purchase.Category.EDUCATION, day=10),
        make_purchase(user_a, inter, "Passagem", "200.00", 2, (2026, 11), Purchase.Category.TRANSPORT),
        make_purchase(user_a, card_a, "Mercado", "90.00", 2, (2026, 12), Purchase.Category.FOOD, day=5),
        make_purchase(user_a, card_a, "Farmácia", "60.00", 1, (2026, 12), "", day=20),
    ]
    return {"inter": inter, "purchases": purchases}


def test_purchases_in_month_returns_number_and_amount(cenario):
    purchases = cenario["purchases"]

    novembro = purchases_in_month(purchases, 2026, 11)
    assert [(item.purchase.description, item.installment_number, item.amount) for item in novembro] == [
        ("Notebook2", 1, Decimal("33.33")),
        ("Passagem", 1, Decimal("100.00")),
    ]

    dezembro = purchases_in_month(purchases, 2026, 12)
    assert [(item.purchase.description, item.installment_number, item.amount) for item in dezembro] == [
        ("Notebook2", 2, Decimal("33.33")),
        ("Passagem", 2, Decimal("100.00")),
        ("Mercado", 1, Decimal("45.00")),
        ("Farmácia", 1, Decimal("60.00")),
    ]

    janeiro_2027 = purchases_in_month(purchases, 2027, 1)
    assert [(item.purchase.description, item.installment_number, item.amount) for item in janeiro_2027] == [
        ("Notebook2", 3, Decimal("33.34")),
        ("Mercado", 2, Decimal("45.00")),
    ]

    assert purchases_in_month(purchases, 2027, 2) == []


def test_total_for_month(cenario):
    purchases = cenario["purchases"]

    assert total_for_month(purchases, 2026, 11) == Decimal("133.33")
    assert total_for_month(purchases, 2026, 12) == Decimal("238.33")
    assert total_for_month(purchases, 2027, 1) == Decimal("78.34")
    assert total_for_month(purchases, 2027, 2) == Decimal("0.00")
    assert total_for_month([], 2026, 11) == Decimal("0.00")


def test_monthly_totals_for_year(cenario):
    purchases = cenario["purchases"]

    totais_2026 = monthly_totals(purchases, 2026)
    assert len(totais_2026) == 12
    assert totais_2026[:10] == [Decimal("0.00")] * 10
    assert totais_2026[10] == Decimal("133.33")  # novembro
    assert totais_2026[11] == Decimal("238.33")  # dezembro

    totais_2027 = monthly_totals(purchases, 2027)
    assert totais_2027[0] == Decimal("78.34")  # janeiro
    assert totais_2027[1:] == [Decimal("0.00")] * 11


# ---------------------------------------------------------------------------
# Agregações do dashboard e do relatório
# ---------------------------------------------------------------------------
def test_breakdown_november_by_card_and_category(cenario):
    breakdown = breakdown_for_month(cenario["purchases"], 2026, 11)

    assert breakdown.total == Decimal("133.33")
    assert [
        (item.card_name, item.total, item.installment_count) for item in breakdown.by_card
    ] == [
        ("Inter", Decimal("100.00"), 1),
        ("Nubank", Decimal("33.33"), 1),
    ]
    assert [
        (item.category, item.label, item.total, item.installment_count)
        for item in breakdown.by_category
    ] == [
        ("transporte", "Transporte", Decimal("100.00"), 1),
        ("educacao", "Educação", Decimal("33.33"), 1),
    ]
    assert len(breakdown.items) == 2


def test_breakdown_december_orders_by_total_and_includes_no_category(cenario):
    breakdown = breakdown_for_month(cenario["purchases"], 2026, 12)

    assert breakdown.total == Decimal("238.33")
    assert [
        (item.card_name, item.card_last4, item.due_day, item.total, item.installment_count)
        for item in breakdown.by_card
    ] == [
        ("Nubank", "1234", 12, Decimal("138.33"), 3),
        ("Inter", "", 10, Decimal("100.00"), 1),
    ]
    assert [
        (item.label, item.total, item.installment_count) for item in breakdown.by_category
    ] == [
        ("Transporte", Decimal("100.00"), 1),
        ("Sem categoria", Decimal("60.00"), 1),
        ("Alimentação", Decimal("45.00"), 1),
        ("Educação", Decimal("33.33"), 1),
    ]


def test_breakdown_empty_month(cenario):
    breakdown = breakdown_for_month(cenario["purchases"], 2027, 2)

    assert breakdown.total == Decimal("0.00")
    assert breakdown.by_card == []
    assert breakdown.by_category == []
    assert breakdown.items == []
