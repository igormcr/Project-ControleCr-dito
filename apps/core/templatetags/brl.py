"""Filtro de template para exibir valores em reais no padrão brasileiro."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def brl(value):
    """Formata um valor monetário como 'R$ 1.234,56' (negativos: '-R$ ...')."""
    if value is None or value == "":
        value = Decimal("0.00")
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        amount = Decimal("0.00")

    formatted = f"{abs(amount):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    sign = "-" if amount < 0 else ""
    return f"{sign}R$ {formatted}"


@register.filter
def share_pct(value, total):
    """Percentual inteiro (0 a 100) de ``value`` em relação a ``total`` (barras de proporção)."""
    try:
        amount = Decimal(value if value is not None else "0")
        whole = Decimal(total if total is not None else "0")
    except (InvalidOperation, TypeError, ValueError):
        return 0
    if whole <= 0 or amount <= 0:
        return 0
    pct = (amount / whole * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return max(1, min(100, int(pct)))
