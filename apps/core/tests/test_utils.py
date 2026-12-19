from datetime import date
from decimal import Decimal

import pytest

from apps.core.templatetags.brl import brl
from apps.core.utils import (
    add_months,
    due_date,
    format_month,
    index_to_month,
    month_index,
    month_label,
    normalize_money_input,
    parse_month,
)


@pytest.mark.parametrize(
    "year, month, delta, expected",
    [
        (2026, 12, 1, (2027, 1)),
        (2027, 1, -1, (2026, 12)),
        (2026, 1, 12, (2027, 1)),
        (2026, 1, 24, (2028, 1)),
        (2026, 11, 3, (2027, 2)),
        (2026, 3, -14, (2025, 1)),
        (2026, 6, 0, (2026, 6)),
    ],
)
def test_add_months_handles_year_boundaries(year, month, delta, expected):
    assert add_months(year, month, delta) == expected


def test_month_index_round_trip():
    assert index_to_month(month_index(2026, 12)) == (2026, 12)
    assert month_index(2027, 1) - month_index(2026, 12) == 1


@pytest.mark.parametrize(
    "value, expected",
    [
        ("2026-12", (2026, 12)),
        ("0001-01", (1, 1)),
        ("2027-02", (2027, 2)),
        (" 2026-07 ", (2026, 7)),
        (None, None),
        ("", None),
        ("2026-00", None),
        ("2026-13", None),
        ("2026-1", None),
        ("26-01", None),
        ("0000-01", None),
        ("abc", None),
        ("2026-12-01", None),
    ],
)
def test_parse_month(value, expected):
    assert parse_month(value) == expected


def test_format_and_labels():
    assert format_month(2026, 1) == "2026-01"
    assert format_month(2026, 12) == "2026-12"
    assert month_label(2026, 12) == "dezembro de 2026"
    assert month_label(2027, 1) == "janeiro de 2027"
    assert month_label(2026, 12, short=True) == "dez/2026"
    assert month_label(2027, 1, short=True) == "jan/2027"


@pytest.mark.parametrize(
    "year, month, due_day, expected",
    [
        (2027, 2, 31, date(2027, 2, 28)),
        (2028, 2, 31, date(2028, 2, 29)),  # bissexto
        (2026, 4, 31, date(2026, 4, 30)),
        (2026, 12, 12, date(2026, 12, 12)),
        (2026, 1, 1, date(2026, 1, 1)),
    ],
)
def test_due_date_clamps_to_last_day_of_month(year, month, due_day, expected):
    assert due_date(year, month, due_day) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("1.234,56", "1234.56"),
        ("1234,56", "1234.56"),
        ("1234.56", "1234.56"),
        ("R$ 1.234,56", "1234.56"),
        ("R$1234,56", "1234.56"),
        ("1.234", "1234"),
        ("1.234.567", "1234567"),
        ("-1.234,56", "-1234.56"),
        ("0,01", "0.01"),
        ("1,234.56", "1234.56"),
        ("", ""),
        ("   ", ""),
        ("abc", "abc"),
    ],
)
def test_normalize_money_input(raw, expected):
    assert normalize_money_input(raw) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (Decimal("1234.56"), "R$ 1.234,56"),
        (Decimal("0"), "R$ 0,00"),
        (None, "R$ 0,00"),
        ("", "R$ 0,00"),
        (Decimal("-50.5"), "-R$ 50,50"),
        ("100.00", "R$ 100,00"),
        (Decimal("33.34"), "R$ 33,34"),
        ("texto inválido", "R$ 0,00"),
    ],
)
def test_brl_template_filter(value, expected):
    assert brl(value) == expected
