"""Kalendarz i wyliczanie dat terminów — bez bazy danych."""

import datetime as dt

import pytest

from clients.models import Client
from obligations.calendar import (
    add_months, day_in_month, easter_sunday, is_working_day, next_working_day, statutory_holidays,
)
from obligations.models import ObligationTemplate
from obligations.services import candidate_periods, compute_due_date, generation_window

D = dt.date


@pytest.mark.parametrize("year,expected", [
    (2024, D(2024, 3, 31)), (2025, D(2025, 4, 20)), (2026, D(2026, 4, 5)),
    (2027, D(2027, 3, 28)), (2028, D(2028, 4, 16)), (2038, D(2038, 4, 25)),
])
def test_easter(year, expected):
    assert easter_sunday(year) == expected


def test_movable_holidays_2026():
    h = statutory_holidays(2026)
    assert D(2026, 4, 6) in h            # Poniedziałek Wielkanocny
    assert D(2026, 5, 24) in h           # Zielone Świątki (niedziela)
    assert D(2026, 6, 4) in h            # Boże Ciało
    assert len(h) == 14


def test_christmas_eve_is_day_off_from_2025():
    assert D(2024, 12, 24) not in statutory_holidays(2024)
    assert D(2025, 12, 24) in statutory_holidays(2025)


def test_working_days():
    assert is_working_day(D(2026, 11, 30))            # poniedziałek
    assert not is_working_day(D(2026, 11, 28))        # sobota
    assert not is_working_day(D(2026, 11, 11))        # święto w środę
    assert not is_working_day(D(2026, 11, 30), frozenset({D(2026, 11, 30)}))  # dzień wolny dodany ręcznie


def test_next_working_day_over_christmas_and_weekend():
    # 24–27.12.2026: czwartek (Wigilia), piątek, sobota, niedziela → poniedziałek 28.12
    assert next_working_day(D(2026, 12, 24)) == D(2026, 12, 28)
    # Wielkanoc 2026: niedziela + poniedziałek → wtorek
    assert next_working_day(D(2026, 4, 5)) == D(2026, 4, 7)


def test_month_helpers_and_leap_year():
    assert add_months(2026, 12, 1) == (2027, 1)
    assert add_months(2026, 11, 3) == (2027, 2)
    assert add_months(2027, 1, -1) == (2026, 12)
    assert day_in_month(2028, 2, 31) == D(2028, 2, 29)   # rok przestępny
    assert day_in_month(2027, 2, 30) == D(2027, 2, 28)
    assert day_in_month(2026, 4, 31) == D(2026, 4, 30)


def tpl(cycle, months_after, due_day, **extra):
    return ObligationTemplate(code="t", name="t", short_name="t", cycle=cycle, months_after=months_after,
                              due_day=due_day, **extra)


CALENDAR_CLIENT = Client(fiscal_year_end_month=12)


def test_monthly_saturday_and_sunday_shift():
    jpk = tpl("monthly", 1, 25)
    # za 12/2025 → 25.01.2026 niedziela → 26.01.2026
    assert compute_due_date(jpk, CALENDAR_CLIENT, 2025, 12) == (D(2026, 1, 25), D(2026, 1, 26))
    # ZUS 20: za 05/2026 → 20.06.2026 sobota → 22.06.2026
    zus = tpl("monthly", 1, 20)
    assert compute_due_date(zus, CALENDAR_CLIENT, 2026, 5)[1] == D(2026, 6, 22)


def test_no_shift_when_disabled():
    jpk = tpl("monthly", 1, 25, shift_to_working_day=False)
    assert compute_due_date(jpk, CALENDAR_CLIENT, 2025, 12) == (D(2026, 1, 25), D(2026, 1, 25))


def test_manual_day_off_shifts_deadline():
    jpk = tpl("monthly", 1, 25)
    # 25.11.2026 to środa; ręcznie dodany dzień wolny → 26.11.2026
    assert compute_due_date(jpk, CALENDAR_CLIENT, 2026, 10, days_off=frozenset({D(2026, 11, 25)}))[1] == D(2026, 11, 26)


def test_quarterly_across_year_end():
    v7k = tpl("quarterly", 1, 25)
    assert compute_due_date(v7k, CALENDAR_CLIENT, 2026, quarter=4)[0] == D(2027, 1, 25)
    assert compute_due_date(v7k, CALENDAR_CLIENT, 2026, quarter=1)[0] == D(2026, 4, 25)


def test_last_period_exception_lump_sum():
    lump = tpl("monthly", 1, 20, last_period_months_after=2, last_period_due_day=31)
    # za 11/2026 — zwykła reguła; za 12/2026 — koniec lutego 2027 (niedziela) → 01.03.2027
    assert compute_due_date(lump, CALENDAR_CLIENT, 2026, 11)[0] == D(2026, 12, 20)
    assert compute_due_date(lump, CALENDAR_CLIENT, 2026, 12) == (D(2027, 2, 28), D(2027, 3, 1))
    # w roku przestępnym — 29 lutego (wtorek)
    assert compute_due_date(lump, CALENDAR_CLIENT, 2027, 12) == (D(2028, 2, 29), D(2028, 2, 29))
    lump_q = tpl("quarterly", 1, 20, last_period_months_after=2, last_period_due_day=31)
    assert compute_due_date(lump_q, CALENDAR_CLIENT, 2026, quarter=3)[0] == D(2026, 10, 20)
    assert compute_due_date(lump_q, CALENDAR_CLIENT, 2026, quarter=4)[0] == D(2027, 2, 28)


def test_yearly_uses_fiscal_year_end():
    cit8 = tpl("yearly", 3, 31)
    assert compute_due_date(cit8, CALENDAR_CLIENT, 2026)[0] == D(2027, 3, 31)
    june_client = Client(fiscal_year_end_month=6)  # rok obrotowy 07/2025–06/2026
    assert compute_due_date(cit8, june_client, 2026)[0] == D(2026, 9, 30)
    pit36 = tpl("yearly", 4, 30)
    assert compute_due_date(pit36, CALENDAR_CLIENT, 2026) == (D(2027, 4, 30), D(2027, 4, 30))
    review = tpl("yearly", 0, 15)
    assert compute_due_date(review, CALENDAR_CLIENT, 2026)[0] == D(2026, 12, 15)


def test_generation_window_spans_year_end():
    assert generation_window(D(2026, 11, 29)) == (D(2026, 11, 1), D(2027, 1, 31))
    assert generation_window(D(2026, 12, 1)) == (D(2026, 12, 1), D(2027, 2, 28))
    assert generation_window(D(2027, 12, 31)) == (D(2027, 12, 1), D(2028, 2, 29))


def test_candidate_periods_cover_window():
    start, end = generation_window(D(2026, 11, 29))
    monthly = list(candidate_periods(tpl("monthly", 1, 25), start, end))
    assert (2026, 12, 0) in monthly and (2025, 1, 0) in monthly
    yearly = list(candidate_periods(tpl("yearly", 7, 15), start, end))
    assert (2026, 0, 0) in yearly
