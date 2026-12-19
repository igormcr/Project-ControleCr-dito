"""Filtro de template para exibir valores em reais no padrão brasileiro."""
from decimal import Decimal, InvalidOperation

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
