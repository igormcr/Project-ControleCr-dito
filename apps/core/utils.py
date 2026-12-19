"""Utilitários de meses e de entrada monetária (pt-BR)."""
from __future__ import annotations

import calendar
import re
from datetime import date

MONTH_NAMES = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)

MONTH_NAMES_SHORT = (
    "jan",
    "fev",
    "mar",
    "abr",
    "mai",
    "jun",
    "jul",
    "ago",
    "set",
    "out",
    "nov",
    "dez",
)

_MONTH_PARSE_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_THOUSANDS_RE = re.compile(r"^\d{1,3}(\.\d{3})+$")


def month_index(year: int, month: int) -> int:
    """Índice absoluto do mês, usado para comparar competências."""
    return year * 12 + (month - 1)


def index_to_month(index: int) -> tuple[int, int]:
    year, zero_based_month = divmod(index, 12)
    return year, zero_based_month + 1


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    """Retorna (ano, mês) somando ``delta`` meses, inclusive negativo."""
    return index_to_month(month_index(year, month) + delta)


def month_start(year: int, month: int) -> date:
    return date(year, month, 1)


def month_label(year: int, month: int, short: bool = False) -> str:
    """Rótulo legível: 'dezembro de 2026' ou 'dez/2026'."""
    if short:
        return f"{MONTH_NAMES_SHORT[month - 1]}/{year}"
    return f"{MONTH_NAMES[month - 1]} de {year}"


def format_month(year: int, month: int) -> str:
    """Formato usado em inputs type=month e query strings: YYYY-MM."""
    return f"{year:04d}-{month:02d}"


def parse_month(value: str | None) -> tuple[int, int] | None:
    """Converte 'YYYY-MM' em (ano, mês); retorna None se inválido."""
    if not value:
        return None
    match = _MONTH_PARSE_RE.fullmatch(value.strip())
    if not match:
        return None
    year = int(match.group(1))
    if year < 1:
        return None
    return year, int(match.group(2))


def due_date(year: int, month: int, due_day: int) -> date:
    """Data de vencimento no mês, limitada ao último dia disponível."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(due_day, last_day))


def normalize_money_input(value: str) -> str:
    """
    Normaliza um valor monetário digitado por alguém no Brasil para o formato
    que o DecimalField do Django entende (ponto como separador decimal).

    Aceita '1.234,56', '1234,56', '1234.56', 'R$ 1.234,56' e '1.234'.
    """
    text = value.strip().replace("R$", "").replace(" ", "")
    if not text:
        return text

    negative = text.startswith("-")
    if negative:
        text = text[1:]

    if "," in text and "." in text:
        # O separador que aparece por último é o decimal.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1 or _THOUSANDS_RE.fullmatch(text):
        # Apenas pontos no padrão de milhar (ex.: 1.234 ou 1.234.567).
        text = text.replace(".", "")

    return ("-" if negative else "") + text
