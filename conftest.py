from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.cards.models import Card, Purchase

User = get_user_model()

PASSWORD = "SenhaForte#2026"


@pytest.fixture(autouse=True)
def fast_password_hasher(settings):
    """Hash rápido apenas nos testes; em produção valem os hashers padrão."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def user_a(db):
    return User.objects.create_user(
        username="alice", email="alice@example.com", password=PASSWORD
    )


@pytest.fixture
def user_b(db):
    return User.objects.create_user(
        username="bruno", email="bruno@example.com", password=PASSWORD
    )


@pytest.fixture
def card_a(user_a):
    return Card.objects.create(
        user=user_a,
        name="Nubank",
        brand=Card.Brand.MASTERCARD,
        last4="1234",
        credit_limit=Decimal("5000.00"),
        closing_day=5,
        due_day=12,
    )


@pytest.fixture
def card_b(user_b):
    return Card.objects.create(
        user=user_b,
        name="Cartão do Bruno",
        brand=Card.Brand.VISA,
        credit_limit=Decimal("8000.00"),
        closing_day=10,
        due_day=20,
    )


@pytest.fixture
def purchase_a(user_a, card_a):
    return Purchase.objects.create(
        user=user_a,
        card=card_a,
        description="Notebook",
        total_amount=Decimal("3000.00"),
        installments=10,
        first_installment_date=date(2026, 1, 1),
        category=Purchase.Category.EDUCATION,
    )


@pytest.fixture
def purchase_b(user_b, card_b):
    return Purchase.objects.create(
        user=user_b,
        card=card_b,
        description="Viagem sigilosa",
        total_amount=Decimal("5000.00"),
        installments=5,
        first_installment_date=date(2026, 1, 1),
        category=Purchase.Category.LEISURE,
    )
