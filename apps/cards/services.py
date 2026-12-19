"""
Regras de negócio das compras parceladas.

Nenhuma parcela é persistida: tudo aqui é derivado de total_amount,
installments e first_installment_date. As funções recebem compras já
filtradas pelo usuário (a view é responsável pelo isolamento) e não
dependem de HTTP, o que facilita reutilizar em uma futura API.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, Decimal

from apps.core.utils import add_months, index_to_month, month_index, month_label, month_start

from .models import Purchase

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Installment:
    """Uma parcela derivada de uma compra."""

    number: int
    month: date  # sempre o dia 1º do mês de competência
    amount: Decimal
    is_last: bool

    @property
    def month_label(self) -> str:
        return month_label(self.month.year, self.month.month)


@dataclass(frozen=True)
class PurchaseAmount:
    """Uma compra e o valor da parcela dela em um mês específico."""

    purchase: Purchase
    installment_number: int
    amount: Decimal


@dataclass(frozen=True)
class CardTotal:
    card_id: int
    card_name: str
    card_last4: str
    due_day: int
    total: Decimal
    installment_count: int


@dataclass(frozen=True)
class CategoryTotal:
    category: str  # chave da choice ou "" (sem categoria)
    label: str
    total: Decimal
    installment_count: int


@dataclass(frozen=True)
class MonthlyBreakdown:
    year: int
    month: int
    total: Decimal
    by_card: list[CardTotal]
    by_category: list[CategoryTotal]
    items: list[PurchaseAmount]


def _base_and_last(total_amount, installments: int) -> tuple[Decimal, Decimal]:
    """
    Divide o total em parcelas mensais.

    As N-1 primeiras recebem a divisão truncada em centavos (ROUND_DOWN) e a
    última absorve a diferença, garantindo que a soma seja exatamente o total.
    Ex.: 100,00 em 3x -> 33,33 + 33,33 + 33,34.
    """
    if installments < 1:
        raise ValueError("installments deve ser maior ou igual a 1.")
    total = Decimal(total_amount).quantize(CENT)
    if total <= 0:
        raise ValueError("total_amount deve ser maior que zero.")

    base = (total / installments).quantize(CENT, rounding=ROUND_DOWN)
    last = total - base * (installments - 1)
    return base, last


def split_installment_amounts(total_amount, installments: int) -> list[Decimal]:
    """Retorna a lista de valores das parcelas (a última absorve os centavos)."""
    base, last = _base_and_last(total_amount, installments)
    return [base] * (installments - 1) + [last]


def installment_number_for_month(purchase: Purchase, year: int, month: int) -> int | None:
    """Número (1-based) da parcela que cai em (year, month), ou None."""
    start = month_index(
        purchase.first_installment_date.year, purchase.first_installment_date.month
    )
    offset = month_index(year, month) - start
    if offset < 0 or offset >= purchase.installments:
        return None
    return offset + 1


def amount_in_month(purchase: Purchase, year: int, month: int) -> Decimal | None:
    """Valor da parcela da compra no mês informado, ou None se não houver."""
    number = installment_number_for_month(purchase, year, month)
    if number is None:
        return None
    base, last = _base_and_last(purchase.total_amount, purchase.installments)
    return last if number == purchase.installments else base


def build_schedule(purchase: Purchase) -> list[Installment]:
    """Cronograma completo de parcelas da compra, em ordem."""
    amounts = split_installment_amounts(purchase.total_amount, purchase.installments)
    start_year = purchase.first_installment_date.year
    start_month = purchase.first_installment_date.month

    schedule: list[Installment] = []
    for number, amount in enumerate(amounts, start=1):
        year, month = add_months(start_year, start_month, number - 1)
        schedule.append(
            Installment(
                number=number,
                month=month_start(year, month),
                amount=amount,
                is_last=number == purchase.installments,
            )
        )
    return schedule


def purchases_in_month(
    purchases: Iterable[Purchase], year: int, month: int
) -> list[PurchaseAmount]:
    """Compras com parcela em (year, month), com número e valor da parcela."""
    target = month_index(year, month)
    items: list[PurchaseAmount] = []
    for purchase in purchases:
        start = month_index(
            purchase.first_installment_date.year, purchase.first_installment_date.month
        )
        offset = target - start
        if offset < 0 or offset >= purchase.installments:
            continue
        number = offset + 1
        base, last = _base_and_last(purchase.total_amount, purchase.installments)
        amount = last if number == purchase.installments else base
        items.append(
            PurchaseAmount(purchase=purchase, installment_number=number, amount=amount)
        )
    return items


def total_for_month(purchases: Iterable[Purchase], year: int, month: int) -> Decimal:
    """Quanto será pago no mês: soma das parcelas que caem em (year, month)."""
    items = purchases_in_month(purchases, year, month)
    return sum((item.amount for item in items), ZERO)


def monthly_totals(purchases: Sequence[Purchase], year: int) -> list[Decimal]:
    """Totais de janeiro a dezembro do ano informado (lista de 12 valores)."""
    return [total_for_month(purchases, year, month) for month in range(1, 13)]


def _category_label(category: str) -> str:
    if not category:
        return "Sem categoria"
    return Purchase.Category(category).label


def breakdown_for_month(
    purchases: Iterable[Purchase], year: int, month: int
) -> MonthlyBreakdown:
    """
    Resumo de um mês: total, totais por cartão e por categoria, e os itens.

    ``purchases`` deve ser uma coleção já restrita ao usuário.
    """
    items = purchases_in_month(purchases, year, month)

    card_totals: dict[int, dict] = {}
    category_totals: dict[str, Decimal] = {}
    category_counts: dict[str, int] = {}
    total = ZERO

    for item in items:
        purchase = item.purchase
        card = purchase.card
        total += item.amount

        card_data = card_totals.setdefault(
            card.pk,
            {
                "card_name": card.name,
                "card_last4": card.last4,
                "due_day": card.due_day,
                "total": ZERO,
                "count": 0,
            },
        )
        card_data["total"] += item.amount
        card_data["count"] += 1

        key = purchase.category or ""
        category_totals[key] = category_totals.get(key, ZERO) + item.amount
        category_counts[key] = category_counts.get(key, 0) + 1

    by_card = [
        CardTotal(
            card_id=card_id,
            card_name=data["card_name"],
            card_last4=data["card_last4"],
            due_day=data["due_day"],
            total=data["total"],
            installment_count=data["count"],
        )
        for card_id, data in card_totals.items()
    ]
    by_card.sort(key=lambda entry: (-entry.total, entry.card_name.casefold()))

    category_order = {value: index for index, value in enumerate(Purchase.Category.values)}
    by_category = [
        CategoryTotal(
            category=key,
            label=_category_label(key),
            total=category_total,
            installment_count=category_counts.get(key, 0),
        )
        for key, category_total in category_totals.items()
    ]
    by_category.sort(
        key=lambda entry: (-entry.total, category_order.get(entry.category, len(category_order)))
    )

    return MonthlyBreakdown(
        year=year,
        month=month,
        total=total,
        by_card=by_card,
        by_category=by_category,
        items=items,
    )
