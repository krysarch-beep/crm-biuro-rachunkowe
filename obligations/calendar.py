"""Kalendarz dni wolnych i operacje na datach (bez dostępu do bazy — łatwe do testowania).

Dni ustawowo wolne w Polsce (ustawa o dniach wolnych od pracy) — lista do weryfikacji przez
właściciela przy zmianach przepisów. Wigilia (24 grudnia) jest dniem wolnym od 2025 r.
"""

import calendar
import datetime
from functools import lru_cache

Date = datetime.date


def easter_sunday(year: int) -> Date:
    """Niedziela Wielkanocna (algorytm Meeusa/Jonesa/Butchera dla kalendarza gregoriańskiego)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741 — nazwa z oryginalnego algorytmu
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return Date(year, month, day + 1)


@lru_cache(maxsize=64)
def statutory_holidays(year: int) -> dict:
    """{data: nazwa} — święta ustawowe w danym roku."""
    easter = easter_sunday(year)
    days = {
        Date(year, 1, 1): "Nowy Rok",
        Date(year, 1, 6): "Trzech Króli",
        easter: "Wielkanoc",
        easter + datetime.timedelta(days=1): "Poniedziałek Wielkanocny",
        Date(year, 5, 1): "Święto Pracy",
        Date(year, 5, 3): "Święto Konstytucji 3 Maja",
        easter + datetime.timedelta(days=49): "Zielone Świątki",
        easter + datetime.timedelta(days=60): "Boże Ciało",
        Date(year, 8, 15): "Wniebowzięcie NMP",
        Date(year, 11, 1): "Wszystkich Świętych",
        Date(year, 11, 11): "Narodowe Święto Niepodległości",
        Date(year, 12, 25): "Boże Narodzenie (pierwszy dzień)",
        Date(year, 12, 26): "Boże Narodzenie (drugi dzień)",
    }
    if year >= 2025:
        days[Date(year, 12, 24)] = "Wigilia Bożego Narodzenia"
    return dict(sorted(days.items()))


def is_working_day(day: Date, extra_days_off=frozenset()) -> bool:
    return day.weekday() < 5 and day not in statutory_holidays(day.year) and day not in extra_days_off


def next_working_day(day: Date, extra_days_off=frozenset()) -> Date:
    """Ten sam dzień, jeśli roboczy; inaczej najbliższy następny dzień roboczy."""
    while not is_working_day(day, extra_days_off):
        day += datetime.timedelta(days=1)
    return day


def add_months(year: int, month: int, months: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + months
    return index // 12, index % 12 + 1


def day_in_month(year: int, month: int, day: int) -> Date:
    """Dzień miesiąca z „przycięciem” do jego długości (31 → ostatni dzień, 30 lutego → 28/29)."""
    return Date(year, month, min(day, calendar.monthrange(year, month)[1]))


def month_last_day(year: int, month: int) -> Date:
    return day_in_month(year, month, 31)
